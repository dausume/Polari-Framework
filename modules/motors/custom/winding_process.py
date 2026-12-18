"""
@module motors.custom.winding_process

ONE winding-fit interface for every motor / actuator campaign (task 2026-12-15). Inputs are what a builder has:

  usable     the window the copper may occupy after the former: {'build_m' (depth away from the former surface),
             'traverse_m' (length along it), and the turn path: 'former_perimeter_m' (a rectangular tooth / core,
             corners rounded by the build) or 'former_radius_m' (a round bobbin)}, optional 'lead_length_m' per end
  process    a key of PROCESSES (how the turns are laid: grooved printed former, smooth contact-wound, future resin)
  stock      {'awg': n} or {'wire_d_mm': d}, the measured spool's bare diameter
  enamel     measured enamel OD (mm) of THAT spool; without it the nominal grade build is used and labelled nominal

and it derives - never takes as inputs - the fit, the maximum turns, the layers, end-turn and lead clearance,
conductor length, resistance (20 C and hot) and copper mass. A requested turn count is checked against the physical
maximum; a fill or turn count given independently never overrides the fit (a stated fill is ignored and reported).

Processes are kept distinct (a groove is not a smooth former): their pitch rules and their status (available here or
future / unverified) travel with every result. The groove rule reuses the solenoid FDM spool rule
(materialsScience.solenoid_spool_fdm.groove: a groove needs >= 4 printed layers across the wire OD).
"""
import math

from motors.custom.motor_winding import ALPHA_CU, AWG_DIAMETER_MM, ENAMEL_BUILD_MM, RHO_CU_20C

RHO_CU_MASS = 8960.0          # kg/m3 copper (as motor_winding)
VERSION = 'wfp-1'

PROCESSES = {
    'fdm-voron-0.2-grooved': dict(
        title='Voron FDM former, 0.2 mm layers, printed helical groove for the first layer',
        status='available', layer_m=0.0002, groove=True, packing='orthocyclic',
        wall_tol_m=0.0002,
        basis='first layer seated in the printed groove at pitch = enamel OD; later layers nest in the valleys '
              '(orthocyclic, radial pitch OD sqrt(3)/2, every second layer one turn fewer). Window shrinks by one '
              'layer height per printed face (dimensional tolerance KNOB, unmeasured).'),
    'smooth-contact-wound': dict(
        title='smooth former, turns wound in contact (hand / lathe, no groove)',
        status='available', layer_m=None, groove=False, packing='layered',
        wall_tol_m=0.0,
        basis='square stacking (pitch = enamel OD both ways): the conservative hand-wound packing; a beginner '
              'rarely holds orthocyclic nesting without a groove (to be measured by the paired cold-fit campaign)'),
    'resin-uv-grooved': dict(
        title='resin (UV) printed former with a groove (FUTURE: no resin printer qualified here)',
        status='future-unverified', layer_m=0.00005, groove=True, packing='orthocyclic',
        wall_tol_m=0.00005,
        basis='as the FDM groove at a 0.05 mm layer (resin band cited in arc mrg); the printer, resin and its '
              'creep / heat limit are NOT qualified: screening only'),
}


def wire(stock, enamel_od_mm=None, od_add_mm=None, od_basis=None):
    """-> dict(bare_d_m, od_m, enamel_basis) or raises ValueError"""
    if stock.get('wire_d_mm'):
        d = float(stock['wire_d_mm']) * 1e-3
        label = '%.3f mm' % (d * 1e3)
    elif stock.get('awg') is not None:
        awg = int(stock['awg'])
        if awg not in AWG_DIAMETER_MM:
            raise ValueError('AWG %s not tabulated' % awg)
        d = AWG_DIAMETER_MM[awg] * 1e-3
        label = 'AWG %d' % awg
    else:
        raise ValueError('stock needs awg or wire_d_mm')
    if od_add_mm is not None:                 # a named insulation (winding_insulation): coat build or spool spacing
        od, basis = d + float(od_add_mm) * 1e-3, od_basis or 'stated +%.4f mm on the bare diameter' % float(od_add_mm)
    elif enamel_od_mm:
        od, basis = float(enamel_od_mm) * 1e-3, 'measured enamel OD %.4f mm' % float(enamel_od_mm)
        if od <= d:
            raise ValueError('measured enamel OD %.4f mm is not larger than the bare %.4f mm' % (od * 1e3, d * 1e3))
    else:
        od, basis = d + ENAMEL_BUILD_MM * 1e-3, 'NOMINAL enamel build %.3f mm (not measured on this spool)' % (
            ENAMEL_BUILD_MM)
    return dict(bare_d_m=d, od_m=od, enamel_basis=basis, label=label, measured=bool(enamel_od_mm))


def fit(usable, process, stock, enamel_od_mm=None, requested_turns=None, t_hot_c=None, od_add_mm=None,
        od_basis=None, **ignored):
    """THE shared fit. -> dict(ok, buildable, max_turns, turns, layers, ..., refusal?) - see the module doc"""
    pr = PROCESSES.get(process)
    if pr is None:
        return dict(ok=False, buildable=False, refusal='unknown winding process %r (one of %s)' % (
            process, sorted(PROCESSES)))
    try:
        w = wire(stock, enamel_od_mm, od_add_mm, od_basis)
    except ValueError as exc:
        return dict(ok=False, buildable=False, refusal=str(exc))
    od, d = w['od_m'], w['bare_d_m']
    notes = []
    if 'fill' in ignored or 'coil_turns' in ignored:
        notes.append('ignored %s: fill and turns are DERIVED from the window, never inputs' % sorted(
            k for k in ignored if k in ('fill', 'coil_turns')))
    groove = None
    if pr['groove']:
        from materialsScience.solenoid_spool_fdm import GROOVE_MIN_LAYERS
        layers_per_od = od / pr['layer_m']
        groove = dict(layers_across_od=round(layers_per_od, 2), min_layers=GROOVE_MIN_LAYERS,
                      resolved=layers_per_od >= GROOVE_MIN_LAYERS)
        if not groove['resolved']:
            return dict(ok=True, buildable=False, process=process, wire=w, groove=groove,
                        refusal='the %s groove is not resolved for %.3f mm OD: %.2f printed layers across it (needs '
                                '>= %g)' % (process, od * 1e3, layers_per_od, GROOVE_MIN_LAYERS))
    build = float(usable['build_m']) - pr['wall_tol_m']
    trav = float(usable['traverse_m']) - 2 * pr['wall_tol_m']
    # lead clearance: the start lead runs out along a flange across the layers -> one OD of traverse kept free
    lead_allow = od
    n_full = int(math.floor((trav - lead_allow) / od + 1e-9))
    if n_full < 1 or build < od:
        return dict(ok=True, buildable=False, process=process, wire=w, groove=groove,
                    refusal='the window %.2f x %.2f mm (after process tolerance and lead allowance) takes no turn of '
                            '%.3f mm OD' % (build * 1e3, trav * 1e3, od * 1e3))
    pitch_r = od * (math.sqrt(3) / 2 if pr['packing'] == 'orthocyclic' else 1.0)
    n_layers = 1 + int(math.floor((build - od) / pitch_r + 1e-9))
    caps = [n_full - (1 if (pr['packing'] == 'orthocyclic' and k % 2 == 1) else 0) for k in range(n_layers)]
    max_turns = sum(caps)
    turns = int(requested_turns) if requested_turns else max_turns
    if turns > max_turns:
        return dict(ok=True, buildable=False, process=process, wire=w, groove=groove, max_turns=max_turns,
                    requested_turns=turns,
                    refusal='%d requested turns do not fit: %s gives at most %d (%d layers of <= %d) in this window'
                            % (turns, process, max_turns, n_layers, n_full))
    used_layers, left = 0, turns
    for c in caps:
        if left <= 0:
            break
        left -= c
        used_layers += 1
    build_used = od + (used_layers - 1) * pitch_r
    if usable.get('former_perimeter_m'):
        p0 = float(usable['former_perimeter_m'])
        mlt = p0 + math.pi * build_used                 # rectangular former, corners rounded by the build
    elif usable.get('former_radius_m'):
        mlt = 2 * math.pi * (float(usable['former_radius_m']) + build_used / 2)
    else:
        return dict(ok=False, buildable=False, refusal='usable needs former_perimeter_m or former_radius_m')
    leads = 2 * float(usable.get('lead_length_m', 0.10))
    length = turns * mlt + leads
    a = math.pi * d * d / 4
    r20 = RHO_CU_20C * length / a
    out = dict(ok=True, buildable=True, process=process, process_status=pr['status'], process_basis=pr['basis'],
               wire=w, groove=groove, max_turns=max_turns, turns=turns, layers=used_layers,
               turns_per_full_layer=n_full, build_used_m=build_used, build_free_m=build - build_used,
               end_turn_clearance_m=build - build_used,
               lead_allowance_m=lead_allow, mean_turn_m=mlt, conductor_length_m=length, lead_length_m=leads,
               r_20c_ohm=r20, copper_mass_kg=length * a * RHO_CU_MASS,
               fill_window=turns * a / (float(usable['build_m']) * float(usable['traverse_m'])),
               qualification='screening' if (pr['status'] != 'available' or not w['measured']) else 'measured-stock',
               notes=notes + ([] if w['measured'] else ['enamel OD is nominal: measure the spool before a qualified '
                                                         'ranking']), version=VERSION)
    if t_hot_c is not None:
        out['r_hot_ohm'] = r20 * (1 + ALPHA_CU * (float(t_hot_c) - 20.0))
        out['t_hot_c'] = float(t_hot_c)
    return out
