"""
@module motors.custom.axf_srm

Arc axf (axf-5): the magnet-free axial-flux switched-reluctance motor (topology 'axial-dual-stator', kind
'axial-flux-reluctance') as a model that writes a motor card (MotorModelEntry) drive sizing can read.

Machine: two steel stator discs, each with Ns wedge teeth (m phases, Ns / m teeth per phase per stator) wound with
one coil per tooth; between them a ring of Nr steel rotor segments held in a non-magnetic (printed) disc. A phase's
flux crosses the top gap, the rotor segment and the bottom gap axially and returns through the stator back discs to
the same phase's teeth of opposite polarity. No magnet: torque comes only from the segment being pulled into line.

Model (MODEL_REF):
- FIELD: the saturating planar FEM engine (materialsScience.engines.fem_planar_magnetostatic_nl) on the machine
  unrolled at the mean radius into an (x, y) section, depth = the radial tooth length. The box is one full
  circumference centred on the excited A+ tooth, with both ends through the middle of the A- tooth. At the aligned
  and unaligned rotor positions the field is mirror-symmetric about those planes, so flux lies along them and the
  engine's A = 0 box edges are exact there (no periodic boundary needed). Intermediate rotor positions break the
  symmetry and are not solved.
- TORQUE: flux linkage psi(i) of one phase at the aligned and unaligned positions over a current sweep; the mean
  torque of a stroke is the co-energy between the two curves over the stroke angle (eq-axf-srm-mean-torque).
  That is the ideal flat-topped-current value at low speed; the peak static torque is higher and not computed.
- WINDING: turns from the coil-side window at the inner radius (the narrowest slot), mean turn length around the
  tooth, copper resistance at 20 C and hot.
- RATING: one phase conducts at a time, so copper loss = I^2 R at a flat-topped current; rated current from what
  the stated cooling area sheds with the winding at its limit (as axf-2).
- CURVE (arc mrg, D-mrg-3): full torque up to the LOWEST regime edge, where it ends: eddy penetration of the
  thickest solid steel part (eq-axf-penetration-frequency), flat-topped current (eq-axf-flat-top-speed), or the base
  speed (eq-axf-srm-base-speed). The single-pulse row is kept for a successor model, not used on the card.
- CHECKS: the SRM arc rules (as M1: beta_s >= stroke, beta_r >= beta_s, beta_s + beta_r <= rotor pole pitch);
  steel flux density in the back disc and teeth; no shorted-winding braking and no unpowered holding.
"""
import json
import math

import numpy as np

from motors.custom.axf_equations import eq

MM = 1e-3
MODEL_REF = 'axf-srm-dual-stator-v1'
TOPOLOGY = 'axial-dual-stator'
KIND = 'axial-flux-reluctance'
VALIDITY = ('MODEL, NOT MEASURED. 2-D section at the mean radius (no radial variation of tooth or segment arc, no '
            'end-turn or radial fringing field); aligned and unaligned positions only (the static torque curve between '
            'them is not solved, so the card torque is the stroke MEAN at a flat-topped current, peak higher); steel '
            'B-H as named (frohlich-* are MODEL curves, initial permeability assumed); losses = copper + classical '
            'eddy estimate + hysteresis where the grade has open coefficients (no excess loss, no converter loss), '
            'so efficiency is an upper bound; the speed '
            'fall-off above base speed is an estimate; cooling coefficient assumed.')
GAPS_ALWAYS = [
    'model, not measured: no torque, speed or efficiency test of this design exists',
    'magnet-free: no unpowered holding and NO shorted-winding braking; a lift needs a separate limiter or brake '
    '(eddy disc, self-locking screw, latch)',
    'torque is the stroke mean at a flat-topped current; the peak static torque is higher and the torque ripple '
    'is not modelled',
    'losses: copper + a classical eddy estimate + hysteresis (cited grades only, else flagged unknown); excess '
    'steel loss is not modelled',
    'needs an SRM converter (asymmetric half bridge per phase) and position sensing; a stepper driver will not run it',
]


def _loads(t, d):
    try:
        return json.loads(t) if isinstance(t, str) and t else (t or d)
    except ValueError:
        return d


def _g(r, k, d=None):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _named(manager, cls, name):
    for r in ((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values():
        if _g(r, 'name') == name:
            return r
    return None


def _num(v, d=None):
    try:
        return float(v) if v not in (None, '') else d
    except (TypeError, ValueError):
        return d


def arc_rules(beta_s_deg, beta_r_deg, phases, rotor_poles):
    """the three switched-reluctance arc feasibility rules (same rules as M1's arc_rule_report)"""
    stroke = round(360.0 / (phases * rotor_poles), 6)
    pitch = round(360.0 / rotor_poles, 6)
    beta_s_deg, beta_r_deg = round(beta_s_deg, 6), round(beta_r_deg, 6)
    return [dict(rule='beta_s >= stroke angle', value_deg=beta_s_deg, limit_deg=stroke, holds=beta_s_deg >= stroke),
            dict(rule='beta_r >= beta_s', value_deg=beta_r_deg, limit_deg=beta_s_deg, holds=beta_r_deg >= beta_s_deg),
            dict(rule='beta_s + beta_r <= rotor pole pitch', value_deg=beta_s_deg + beta_r_deg, limit_deg=pitch,
                 holds=beta_s_deg + beta_r_deg <= pitch)]


def phase_layout(ns, m, phase=0):
    """THE winding layout every path reads (review 2026-12-15 item 2): the teeth of one phase and their polarity,
    on ONE stator. Phase k owns teeth j = k, k + m, k + 2m ...; polarity alternates along them so flux returns
    through the back discs. Both stators carry the same layout, so a phase has 2 x len(layout) coils."""
    return [(j, 1 if (j // m) % 2 == 0 else -1) for j in range(ns) if j % m == phase]


def topology_support(ns, nr, m):
    """None when the 2-D section can represent this tooth / pole count, else why not. The section solves phase A
    at its aligned and unaligned positions, so every phase-A tooth must face a rotor pole at the same time."""
    if ns % (2 * m):
        return '%d stator teeth do not give each of %d phases an opposite-polarity pair' % (ns, m)
    if (nr * m) % ns:
        return ('%d/%d with %d phases: the phase-A teeth (every %g deg) are not a whole number of rotor pole '
                'pitches (%g deg) apart, so they do not align together; the 2-D section cannot represent it' % (
                    ns, nr, m, 360.0 * m / ns, 360.0 / nr))
    return None


def geometry(P):
    ns, nr, m = int(P['stator_teeth']), int(P['rotor_segments']), int(P['phases'])
    ri, ro = float(P['tooth_ri_mm']) * MM, float(P['tooth_ro_mm']) * MM
    rm = (ri + ro) / 2
    g = dict(ns=ns, nr=nr, m=m, ri=ri, ro=ro, rm=rm, L=2 * math.pi * rm, depth=ro - ri,
             bs=math.radians(float(P['tooth_arc_deg'])), br=math.radians(float(P['segment_arc_deg'])),
             ht=float(P['tooth_axial_mm']) * MM, tb=float(P['back_disc_mm']) * MM, gap=float(P['gap_mm']) * MM,
             tr=float(P['segment_axial_mm']) * MM, clear=float(P.get('coil_clearance_mm', 0.5)) * MM,
             margin=float(P.get('air_margin_mm', 4.0)) * MM)
    # coil side: half the slot at the INNER radius (the narrowest point), less clearance each side
    slot_ri = 2 * math.pi * ri / ns - g['bs'] * ri
    g['cw'] = max(slot_ri / 2 - g['clear'], 0.0)
    g['ch'] = max(g['ht'] - g['clear'], 0.0)
    return g


def _section(g, aligned, iron, phi=None):
    """regions + coils (unit turns) of the unrolled ring centred on the A+ tooth. phi (rad, mechanical, from
    aligned) places the rotor at an intermediate angle (task 2026-12-15: the finalists' co-energy map); None = the
    aligned / unaligned flag as before."""
    L, ns, nr = g['L'], g['ns'], g['nr']
    ws, wr = g['bs'] * g['rm'], g['br'] * g['rm']
    y0 = g['margin']
    yb_lo, yt_lo = y0, y0 + g['tb']                      # bottom back disc, bottom teeth start
    yt_hi = yt_lo + g['ht']
    yr0 = yt_hi + g['gap']
    yr1 = yr0 + g['tr']
    yu0 = yr1 + g['gap']                                 # top teeth start
    yu1 = yu0 + g['ht']
    yb_hi = yu1 + g['tb']
    H = yb_hi + g['margin']
    regs = [dict(iron, x0=0.0, x1=L, y0=yb_lo, y1=yt_lo), dict(iron, x0=0.0, x1=L, y0=yu1, y1=yb_hi)]
    names = ['stator-back-disc-lower', 'stator-back-disc-upper']
    xc0 = L / 2
    teeth = [xc0 + j * L / ns for j in range(-(ns // 2), ns // 2 + 1)]
    for xc in teeth:
        a, b = max(xc - ws / 2, 0.0), min(xc + ws / 2, L)
        if b > a:
            regs.append(dict(iron, x0=a, x1=b, y0=yt_lo, y1=yt_hi))
            regs.append(dict(iron, x0=a, x1=b, y0=yu0, y1=yu1))
            names += ['stator-tooth-lower-%d' % len(names), 'stator-tooth-upper-%d' % (len(names) + 1)]
    off = (0.0 if aligned else L / nr / 2) if phi is None else float(phi) * g['rm']
    for k in range(-nr, nr + 1):
        xc = xc0 + off + k * L / nr
        a, b = max(xc - wr / 2, 0.0), min(xc + wr / 2, L)
        if b > a:
            regs.append(dict(iron, x0=a, x1=b, y0=yr0, y1=yr1))
            names.append('rotor-segment-%d' % len(names))
    coils = []
    cw, ch, c0 = g['cw'], g['ch'], g['clear']
    for (ylo, yhi) in ((yt_lo, yt_lo + ch), (yu1 - ch, yu1)):
        # every phase-A tooth of the shared layout (A+ at the centre); a tooth's left coil side carries +polarity,
        # its right side -polarity. The tooth half a turn away sits on the section ends: its right side at the left
        # end, its left side at the right end.
        for j, pol in phase_layout(ns, g['m']):
            xo = ((j / ns + 0.5) % 1.0 - 0.5) * L                  # offset from the centre, in [-L/2, L/2)
            if abs(abs(xo) - L / 2) < 1e-12 * L:
                coils.append(dict(x0=ws / 2 + c0, x1=ws / 2 + c0 + cw, y0=ylo, y1=yhi, sign=-pol))
                coils.append(dict(x0=L - ws / 2 - c0 - cw, x1=L - ws / 2 - c0, y0=ylo, y1=yhi, sign=float(pol)))
            else:
                xc = xc0 + xo
                coils.append(dict(x0=xc - ws / 2 - c0 - cw, x1=xc - ws / 2 - c0, y0=ylo, y1=yhi, sign=float(pol)))
                coils.append(dict(x0=xc + ws / 2 + c0, x1=xc + ws / 2 + c0 + cw, y0=ylo, y1=yhi, sign=-float(pol)))
    return dict(width=L, height=H, depth=g['depth'], regions=regs, coils=coils, names=names)


_FEM_CACHE = {}


def flux_linkage(g, turns, current, aligned, iron, refine=4, phi=None):
    """one magnetostatic solve; cached by (geometry, turns, current, position, steel, refine) so a variant sweep's
    thermal variants of one magnetic design reuse it (mrg-3v)"""
    key = (tuple(sorted((k, round(float(v), 12)) for k, v in g.items())), int(turns), round(float(current), 9),
           bool(aligned), json.dumps(iron, sort_keys=True), int(refine),
           None if phi is None else round(float(phi), 9))
    if key in _FEM_CACHE:
        return _FEM_CACHE[key]
    out = _flux_linkage(g, turns, current, aligned, iron, refine, phi)
    if out[1] is None:
        if len(_FEM_CACHE) > 4000:
            _FEM_CACHE.clear()
        _FEM_CACHE[key] = out
    return out


def _flux_linkage(g, turns, current, aligned, iron, refine=4, phi=None):
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl
    s = _section(g, aligned, iron, phi)
    coils = [dict(c, turns=turns) for c in s['coils']]
    r = solve_planar_magnetostatic_nl(s['width'], s['height'], s['depth'], coils=coils, regions=s['regions'],
                                      turns=turns, current=current, refine=refine,
                                      mesh_focus={'cell_m': 0.5 * MM})
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    rm = r.get('regionMeanBT') or []
    # sum of (region-mean B)^2 x region volume over the steel: the eddy-loss estimate's field term (mrg-3b)
    b2v = sum(float(b) ** 2 * (q['x1'] - q['x0']) * (q['y1'] - q['y0']) * s['depth']
              for b, q in zip(rm, s['regions']) if b is not None)
    # (region-mean B, region volume) per steel region: the hysteresis term (mrg-3h)
    bvol = [(float(b), (q['x1'] - q['x0']) * (q['y1'] - q['y0']) * s['depth'])
            for b, q in zip(rm, s['regions']) if b is not None]
    return dict(psi=abs(float(r['fluxLinkageWb'])), peak_b=r.get('peakBT'), b2v=b2v, bvol=bvol,
                back_disc_b=round(float(rm[0]), 3) if rm else None, newton=r.get('newtonIterations')), None


def _machine(g, wind, current_a, aligned):
    """the whole machine as the design defines it (arc mfv, mfv-10): every tooth on both stators with its phase,
    polarity and coil, the rotor segments at this position. The 2-D solve carries phase A only (the energised
    phase); the other phases' coils are the design's coils, drawn so the machine reads as a machine, not solved."""
    ns, nr, m = int(g['ns']), int(g['nr']), int(g['m'])
    pitch = 2 * math.pi / ns
    teeth = []
    pols = {j: pol for k in range(m) for j, pol in phase_layout(ns, m, k)}
    for j in range(ns):
        ph = 'ABCDEFGH'[j % m]
        pol = pols[j]
        teeth.append(dict(index=j, theta_c=(math.pi + j * pitch) % (2 * math.pi), phase=ph, polarity=pol,
                          energised=ph == 'A', current_a=current_a if ph == 'A' else 0.0))
    off = 0.0 if aligned else math.pi / nr
    rotor = [dict(index=k, theta_c=(math.pi + off + k * 2 * math.pi / nr) % (2 * math.pi)) for k in range(nr)]
    return dict(kind='axial-flux switched reluctance, double stator, rotor between', phases=m, stator_teeth=ns,
                rotor_poles=nr, r_inner_m=g['ri'], r_outer_m=g['ro'], r_mean_m=g['rm'], tooth_arc_rad=g['bs'],
                rotor_arc_rad=g['br'], coil=dict(width_m=g['cw'], height_m=g['ch'], clearance_m=g['clear'],
                                                 turns=wind['turns'], layers=wind['layers'],
                                                 turns_per_layer=wind['turns_per_layer'],
                                                 wire_d_m=wind['wire_d_m'], wire_D_m=wind['wire_D_m']),
                teeth=teeth, rotor=rotor, theta_zero='theta = x / r_mean of the section frame; phase A+ at pi',
                drawn_not_solved='phases other than A: coils drawn from the design, carrying no current here')


def _electric(man, pts, tris, arrs, sec, g, wind, bus_v, current_a):
    """electric fields of the phase-A winding in the section (arc mfv, mfv-10), appended to the field result:
      E_wire_z  (V/m)  the field driving the current along the wire, rho(T_max) I / A_wire, in copper cells; signed
                       like J (DC: uniform across each wire, no skin or proximity effect)
      p_cu      (W/m^3) copper loss density smeared over the coil window: fill x rho J_wire^2
      V_wind    (V)    winding potential at the TURN-ON edge (the worst insulation stress in normal running): the full
                       bus across the phase, the 4 coils in series (lower A+, lower A-, upper A+, upper A-), equal
                       volts per turn, layer winding outward from the tooth with alternating direction; both sides of
                       one turn share its potential
    Labelled as models: the winding order and the turn layout are assumed, not measured."""
    import numpy as np
    from materialsScience import field_results as FR
    P = np.asarray(pts, float)[:, :2]
    T = np.asarray(tris, np.int64)
    c = P[T].mean(axis=1)
    N, n_l, n_t = int(wind['turns']), int(wind['layers']), int(wind['turns_per_layer'])
    rho = wind['rho_20c_ohm_m'] * (1 + wind['alpha_cu'] * (wind['t_max_c'] - 20.0))
    a_w = math.pi * wind['wire_d_m'] ** 2 / 4
    j_w = current_a / a_w
    e = np.zeros(len(T))
    pcu = np.zeros(len(T))
    v = np.full(len(T), np.nan)
    L, ws = g['L'], g['bs'] * g['rm']
    n_coils = int(wind['coils_per_phase'])
    v_turn = float(bus_v) / (n_coils * N)
    coils = sec['coils']
    mid = sec['height'] / 2
    for b in coils:
        inside = (c[:, 0] >= b['x0']) & (c[:, 0] <= b['x1']) & (c[:, 1] >= b['y0']) & (c[:, 1] <= b['y1'])
        if not inside.any():
            continue
        xm = (b['x0'] + b['x1']) / 2
        # which tooth this side wraps: A+ at L/2, A- at the ends (x = 0 / L); is the side left or right of it
        if abs(xm - L / 2) < L / 4:
            tooth, right = 'A+', xm > L / 2
        else:
            tooth, right = 'A-', xm < L / 2
        upper = (b['y0'] + b['y1']) / 2 > mid
        k_coil = (2 if upper else 0) + (1 if tooth == 'A-' else 0)
        w, h = b['x1'] - b['x0'], b['y1'] - b['y0']
        dx = (c[inside, 0] - b['x0']) if right else (b['x1'] - c[inside, 0])        # distance from the tooth side
        layer = np.clip((dx / w * n_l).astype(int), 0, n_l - 1)
        t = np.clip(((c[inside, 1] - b['y0']) / h * n_t).astype(int), 0, n_t - 1)
        k = layer * n_t + np.where(layer % 2 == 0, t, n_t - 1 - t)
        k = np.clip(k, 0, N - 1)
        v[inside] = (k_coil * N + k + 0.5) * v_turn
        sgn = np.sign(b['sign'])
        e[inside] = sgn * rho * j_w
        pcu[inside] = wind['copper_fill'] * rho * j_w ** 2
    arrs['E_wire_z_V_m'] = e
    arrs['p_cu_W_m3'] = pcu
    arrs['V_wind_V'] = np.where(np.isnan(v), 0.0, v)
    arrs['in_winding'] = (~np.isnan(v)).astype(np.int32)
    man['fields'] += [
        FR.field('E_wire_z_V_m', 'V/m', 'cell', description='electric field along the wire driving the current, '
                 'rho(T_max) I / A_wire (DC: uniform across the wire; no skin / proximity effect)'),
        FR.field('p_cu_W_m3', 'W/m^3', 'cell', description='copper (I^2 R) loss density smeared over the coil '
                 'window: fill x rho J_wire^2'),
        FR.field('V_wind_V', 'V', 'cell', description='MODEL: winding potential at the turn-on edge, full bus across '
                 'the phase, 4 coils in series, equal volts per turn, layer winding (order assumed); 0 outside'),
        FR.field('in_winding', '1', 'cell', description='1 inside the phase-A coil windows (V_wind defined)')]
    adj = 2 * n_t * v_turn
    man['electric'] = dict(bus_v=float(bus_v), current_a=current_a, rho_ohm_m=rho, t_c=wind['t_max_c'],
                           e_wire_v_m=rho * j_w, volts_per_turn=v_turn,
                           max_adjacent_layer_v=adj, insulation_gap_m=wind['wire_D_m'] - wind['wire_d_m'],
                           max_layer_field_v_m=adj / max(wind['wire_D_m'] - wind['wire_d_m'], 1e-9),
                           assumptions='turn-on edge, 4 coils in series, equal volts per turn, layer winding '
                                       'alternating, order lower A+, lower A-, upper A+, upper A-')
    man['labels'].append('electric: V_wind is a MODEL at the turn-on edge (winding order and turn layout assumed)')


#: resistivity status per grade: cited (a published value for this grade / class), measured (a measurement of this
#: material), derived (an empirical formula: US 5,643,370 Eq. 1 with Mn, Cr, Cu, Ni taken 0)
RHO_STATUS = {'M400-50A': 'cited', 'frohlich-iron': 'cited', 'frohlich-fe-pure': 'measured',
              'frohlich-fesi-1': 'derived', 'frohlich-fesi-3': 'derived', 'frohlich-fesi-6.5': 'derived'}


def material_record(P, bh, rho_fe, mu_r, k_stack, lam, annealed, hspec, h_status, thermal):
    """THE steel as the card used it (review 2026-12-15 item 4): grade + processing state, and every property with
    its value, status (measured | cited | derived | model | proxy | extrapolated | missing | design-param), source and
    fit domain. A missing property is listed as missing, never filled."""
    from materialsScience.engines.bh_curves import CURVES
    cv = CURVES.get(bh) or {}
    k_rec = ((thermal or {}).get('network') or {}).get('k_steel_record')
    if k_rec is None:
        try:
            from motors.custom.axf_thermal import steel_k, Unknown
            k_rec = steel_k(P)[1]
        except Unknown as exc:
            k_rec = dict(status='missing', note=str(exc))
    rho_param = bool(_num(P.get('steel_resistivity_ohm_m')))
    return dict(
        grade=bh, material=cv.get('material', bh),
        processing=dict(lamination_mm=lam, stacking_factor=k_stack or 1.0,
                        stack_direction='sheet normal radial: flux and heat run along the sheets',
                        annealed=annealed, form='laminated' if lam else 'solid'),
        properties=dict(
            bh_curve=dict(status='model' if cv.get('kind') == 'frohlich' else 'cited',
                          source=cv.get('source'), licence=cv.get('licence'), labels=cv.get('labels') or [],
                          note=None if cv.get('kind') != 'frohlich' else
                          'Frohlich-Kennelly form; initial mu_r %g %s' % (
                              mu_r, 'design param' if _num(P.get('steel_mu_ri')) else 'curve default')),
            resistivity=dict(value_ohm_m=rho_fe, status='design-param' if rho_param else RHO_STATUS.get(bh, 'missing'),
                source='design param steel_resistivity_ohm_m' if rho_param else cv.get('resistivity_source',
                                                                                        cv.get('source'))),
            thermal_conductivity=k_rec,
            hysteresis=dict(status=h_status, k_h=hspec.get('k_h'), alpha=hspec.get('alpha'),
                            fit_domain=hspec.get('range'), source=hspec.get('source'),
                            anneal_factor=1.0 if annealed else 2.0),
            classical_eddy=dict(status='derived', note='thin-sheet formula from resistivity and thickness'),
            excess_loss=dict(status='missing', note='not modelled for any grade'),
        ))


def _rev(obj):
    import hashlib
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=repr).encode()).hexdigest()[:16]


def field_study_inputs(manager, design_name, rate, current_a, aligned, refine):
    """the full input record of one SRM field solve (review 2026-12-15 item 3): its hash is the result's identity"""
    from materialsScience.engines.bh_curves import CURVES
    d = _named(manager, 'MotorDesignDefinition', design_name)
    g = rate['geometry']
    try:
        from importlib.metadata import version
        skfem = version('scikit-fem')
    except Exception:                                        # noqa: BLE001
        skfem = 'unknown'
    bh = rate['iron'].get('bh')
    return dict(design=design_name,
                design_revision=_rev(dict(topology=_g(d, 'topology'), params=_loads(_g(d, 'params_json'), {}),
                                          drive=_loads(_g(d, 'drive_json'), {}))),
                position='aligned' if aligned else 'unaligned',
                rotor_angle_deg=0.0 if aligned else round(180.0 / int(g['nr']), 9),
                current_a=round(float(current_a), 9), turns=int(rate['turns']),
                coils_per_phase=int(rate['winding']['coils_per_phase']),
                materials=dict(iron=rate['iron'], bh_curve=bh, bh_dataset_revision=_rev(CURVES.get(bh))),
                solver=dict(engine='fem_planar_magnetostatic_nl', library='scikit-fem', version=skfem),
                mesh=dict(refine=int(refine), focus_cell_m=0.5 * MM))


def srm_field_result_name(manager, design_name, position='aligned', current_a=None, refine=4):
    """the unique FieldResultSet name the default (rated-current) study of this design and position gets, without
    solving it: consumers look results up by identity, not by display name"""
    from materialsScience import field_results as FR
    rate = srm_card(manager, design_name, refine=refine, rating_only=True)
    if rate.get('error'):
        raise ValueError(rate['error'])
    cur = rate['rated_current_a'] if current_a in (None, '') else float(current_a)
    inp = field_study_inputs(manager, design_name, rate, cur, position == 'aligned', refine)
    return '%s-field-%s--%s' % (design_name, position, FR.run_identity(inp))


def srm_field_study(manager, design_name, current_a=None, out_dir='', write=True, refine=4):
    """Field results for the motor field views (arc mfv, mfv-2): the phase-A section solved with include_field at
    the aligned and unaligned rotor positions, at current_a (default: the card's rated current), each written as a
    polari-field-result VTU + manifest + FieldResultSet row with A_z, B, |B|, H, mu_r, J_z and named regions
    (back discs, teeth, rotor segments, coil, air). The frame is the unrolled ring (x circumferential at the mean
    radius, y axial), labelled when wrapped. -> {'ok', 'results': [{position, name, vtu, peak_b, ...}]}"""
    from materialsScience import field_results as FR
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl
    rate = srm_card(manager, design_name, refine=refine, rating_only=True)
    if rate.get('error'):
        return {'ok': False, 'error': rate['error']}
    g, iron, N = rate['geometry'], rate['iron'], int(rate['turns'])
    if current_a in (None, ''):
        current_a = rate['rated_current_a']
    ring = FR.unrolled_ring_frame(g['rm'], g['ri'], g['ro'], g['L'],
                                  poles=g.get('nr'))
    out = []
    for aligned in (True, False):
        sec = _section(g, aligned, iron)
        coils = [dict(c, turns=N) for c in sec['coils']]
        r = solve_planar_magnetostatic_nl(sec['width'], sec['height'], sec['depth'], coils=coils,
                                          regions=sec['regions'], turns=N, current=float(current_a), refine=refine,
                                          mesh_focus={'cell_m': 0.5 * MM}, include_field=True)
        if not r.get('ok'):
            return {'ok': False, 'error': r.get('error', 'solve refused')}
        regions = {-2: {'name': 'air', 'part_ref': ''}, -1: {'name': 'phase-A-coil', 'part_ref': 'coil'}}
        for i, nm in enumerate(sec['names']):
            regions[i] = {'name': nm, 'part_ref': nm.rsplit('-', 1)[0] if nm[-1].isdigit() else nm}
        pos = 'aligned' if aligned else 'unaligned'
        display = '%s-field-%s' % (design_name or 'srm', pos)
        man, pts, tris, arrs = FR.from_magnetostatic_2d_nl(
            r, display, model_ref=design_name, step=0 if aligned else 1, regions=regions, frame=ring,
            labels=['rotor %s with phase A' % pos, 'I = %.3f A, %d turns' % (float(current_a), N)])
        man['inputs'] = field_study_inputs(manager, design_name, rate, current_a, aligned, refine)
        FR.identify(man)
        name = man['name']
        man['machine'] = dict(_machine(g, rate['winding'], float(current_a), aligned), materials=rate['materials'])
        _electric(man, pts, tris, arrs, sec, g, rate['winding'], rate['bus_v'], float(current_a))
        rec = dict(position=pos, name=name, display_name=display, run_id=man['run_id'], peak_b_t=round(float(r['peakBT']), 3),
                   flux_linkage_wb=float(r['fluxLinkageWb']), cells=int(len(tris)))
        if write:
            res = FR.write_field_result(out_dir or FR.results_dir(), man, pts, tris, arrs)
            if not res.get('ok'):
                return {'ok': False, 'error': res.get('error')}
            if manager is not None:
                FR.save_row(manager, name, res['row'])
            rec.update(vtu=res['vtu'], manifest=res['manifest_path'])
        else:
            rec.update(manifest=man, arrays=arrs, points=pts, cells_array=tris)
        out.append(rec)
    return {'ok': True, 'design': design_name, 'current_a': float(current_a), 'results': out}


def _coenergy(i, psi):
    w, out = 0.0, [0.0]
    for k in range(1, len(i)):
        w += 0.5 * (psi[k] + psi[k - 1]) * (i[k] - i[k - 1])
        out.append(w)
    return out


def _fast_angles(fm):
    """a coarser turn-on / turn-off grid for sweeps (mrg-3v): 3 advances x 3 dwells"""
    pitch = fm.geo['pitch']
    start = -(fm.geo['flat_half'] + fm.geo['ramp'])
    return [(start - a, start - a + d) for a in np.radians([0, 8, 18]) for d in np.radians([26, 32, 40])
            if start - a + d < pitch / 2]


def P_rating_only(d):
    return bool(_loads(_g(d, 'params_json'), {}).get('_rating_only'))


def srm_card(manager, design_name, bus_v=None, h_w_m2k=None, refine=4, curve_model=None, rating_only=False):
    d = _named(manager, 'MotorDesignDefinition', design_name)
    if d is None:
        return dict(error='no MotorDesignDefinition %r' % design_name)
    from motors.custom import rsrm as RS
    radial = _g(d, 'topology') in (RS.TOPOLOGY, 'radial-dspm')
    if _g(d, 'topology') in ('radial-dspm', 'axial-dspm') and not (rating_only or P_rating_only(d)):
        return dict(error='%s is a DSPM (magnets in the stator): its card is motors-dspm-card; the SRM card serves '
                          'only its stator rating' % design_name)
    if _g(d, 'topology') not in (TOPOLOGY, RS.TOPOLOGY, 'radial-dspm', 'axial-dspm'):
        return dict(error='%s is %r, not %s or %s' % (design_name, _g(d, 'topology'), TOPOLOGY, RS.TOPOLOGY))
    P, D = _loads(_g(d, 'params_json'), {}), _loads(_g(d, 'drive_json'), {})
    need = RS.NEED if radial else ('stator_teeth', 'rotor_segments', 'phases', 'tooth_ri_mm', 'tooth_ro_mm',
                                   'tooth_arc_deg', 'segment_arc_deg', 'tooth_axial_mm', 'back_disc_mm', 'gap_mm',
                                   'segment_axial_mm')
    miss = [k for k in need if k not in P]
    if miss:
        return dict(error='design params missing %s (not an %s SRM design?)' % (miss, 'srx radial' if radial
                                                                               else 'axf-5'))
    g = RS.geometry(P) if radial else geometry(P)
    if radial and not g['ok']:
        return dict(error='radial geometry does not close: shaft < rotor root < rotor OD < bore < slot bottom < '
                          'stator OD must hold')
    fl_fn = RS.flux_linkage if radial else flux_linkage
    m, ns, nr = g['m'], g['ns'], g['nr']
    why = topology_support(ns, nr, m)
    if why:
        return dict(error=why)
    rules = arc_rules(math.degrees(g['bs']), math.degrees(g['br']), m, nr)
    gaps = list(GAPS_ALWAYS)
    if not all(r_['holds'] for r_ in rules):
        return dict(error='SRM arc rules fail: %s' % [r_['rule'] for r_ in rules if not r_['holds']], rules=rules)
    if g['cw'] <= 0.5 * MM:
        return dict(error='no room for coils: the slot at the inner radius leaves %.2f mm per coil side' % (
            g['cw'] / MM))
    bh = P.get('steel_bh', 'frohlich-iron')
    from materialsScience.engines.bh_curves import CURVES as _CV
    iron = dict(bh=bh, mu_ri=float(P.get('steel_mu_ri') or 1000.0)) if (_CV.get(bh) or {}).get('kind') == 'frohlich' \
        else dict(bh=bh)
    # arc mrg (mrg-3): a laminated stack, sheets oriented so the in-plane flux runs ALONG them (normal = radial: a
    # tape-wound stator, radially stacked segment strips), homogenised by the stacking factor
    k_stack = _num(P.get('steel_stacking_factor'))
    lam = _num(P.get('steel_lamination_mm'))
    if lam and not k_stack:
        return dict(error='laminated steel needs steel_stacking_factor (the share of the stack that is steel)')
    if k_stack:
        iron['stack'] = k_stack
    # srx-5: a LINEAR core (cast / pressed soft-magnetic composite, M1's route) named by its material row replaces
    # the steel: constant mu_r, no B-H curve, no laminations; its saturation B bounds where the linear model holds
    core = None
    if P.get('core_material'):
        core, why = RS.core_props(manager, P['core_material'])
        if core is None:
            return dict(error='core: %s' % why)
        if lam or k_stack:
            return dict(error='a cast core (core_material) has no laminations or stacking factor')
        iron, bh = dict(mu_r=core['mu_r']), P['core_material']

    # winding
    from motors.custom.motor_winding import ALPHA_CU, AWG_DIAMETER_MM, ENAMEL_BUILD_MM, RHO_CU_20C
    dw = float(P['wire_d_mm']) * MM if P.get('wire_d_mm') else AWG_DIAMETER_MM[int(P.get('wire_awg', 24))] * MM
    # enamel OD: measured when the design states it, else bare + grade build
    Dw = float(P['enamel_od_mm']) * MM if P.get('enamel_od_mm') else \
        dw + float(P.get('enamel_build_mm', ENAMEL_BUILD_MM)) * MM
    window = g['window'] if radial else g['cw'] * g['ch']
    fill = float(P.get('fill', 0.5))
    N = int(P['coil_turns']) if P.get('coil_turns') else math.floor(eq('eq-axf-coil-turns', manager, f=fill,
                                                                         W=window, D=Dw))
    if N < 1:
        return dict(error='no turns fit the %.2f mm^2 coil window' % (window / MM / MM))
    # DOES THE COPPER FIT the actual coil window (review item 2: stated turns were never checked)
    from motors.custom.motor_winding import winding_fit
    wfit = winding_fit(N, Dw, window, what='%d turns of %.3f mm enamel OD in the %.2f mm^2 coil window' % (
        N, Dw / MM, window / MM / MM))
    if not wfit['buildable']:
        return dict(error='winding does not fit: %s' % wfit['note'], winding_fit=wfit)
    if radial:
        mlt = g['mlt']
        coils_per_phase = len(phase_layout(ns, m))            # one stator ring
    else:
        ws_rm = g['bs'] * g['rm']
        mlt = 2 * (ws_rm + g['depth']) + math.pi * g['cw']
        coils_per_phase = 2 * len(phase_layout(ns, m))     # both stators; the FEM section draws the same coils
    t_amb = float(D.get('t_ambient_c', P.get('t_ambient_c', 25.0)))
    t_max = float(P.get('t_winding_max_c', 50.0))
    Acu = math.pi * dw * dw / 4
    # pms-4: the winding conductor is a material row when the design names one (conductor_material), else the
    # IACS copper constants as before
    s_cu, a_cu, d_cu, cond = 1.0 / RHO_CU_20C, ALPHA_CU, 8960.0, None
    if P.get('conductor_material'):
        from motors.custom.motor_winding import conductor_props
        cond, why = conductor_props(manager, P['conductor_material'])
        if cond is None:
            return dict(error='conductor: %s' % why)
        s_cu, a_cu, d_cu = cond['sigma_20c_s_m'], cond['tcr_per_k'], cond['density_kg_m3']
    R20 = coils_per_phase * eq('eq-axf-wire-resistance', manager, a=a_cu, T=20.0, L=N * mlt, s=s_cu, A=Acu)
    Rhot = coils_per_phase * eq('eq-axf-wire-resistance', manager, a=a_cu, T=t_max, L=N * mlt, s=s_cu, A=Acu)

    # rating: one phase on at a time (flat-topped), loss I^2 R
    hc = _num(h_w_m2k) or float(P.get('h_w_m2k', 10.0))
    if radial:
        rs, body_axial = g['r_out'], g['body_len']
        area = _num(P.get('cooling_area_m2')) or g['cooling_area']
    else:
        rs = float(P.get('stator_d_mm', 2 * g['ro'] / MM + 10)) * MM / 2
        body_axial = 2 * (g['tb'] + g['ht'] + g['gap']) + g['tr']
        area = _num(P.get('cooling_area_m2')) or (2 * math.pi * rs * rs + 2 * math.pi * rs * body_axial)
    Pallow = eq('eq-axf-convective-heat', manager, h=hc, A=area, T=t_max - t_amb)
    thermal = None
    if P.get('thermal_path') and radial:
        return dict(error='thermal_path (the conduction network to finned sinks) is built for the axial machine '
                          'only; the radial card uses the lumped surface')
    if P.get('thermal_path'):
        # arc mrg (mrg-3t, D-mrg-16): conduction network to finned sinks + fan replaces the lumped surface
        from motors.custom import axf_thermal as TH
        phi = N * Acu / window
        try:
            Pallow, net = TH.srm_allowed_loss(g, P, P['thermal_path'], t_max - t_amb, phi)
            p_off, net_off = TH.srm_allowed_loss(g, P, P['thermal_path'], t_max - t_amb, phi, fan=False)
        except TH.Unknown as exc:
            return dict(error='thermal path unknown: %s' % exc)
        thermal = dict(network=net, lumped_allowed_loss_w=round(eq('eq-axf-convective-heat', manager, h=hc, A=area,
                                                                       T=t_max - t_amb), 3),
                       fan_failed_allowed_loss_w=round(p_off, 3), fan_failed_current_a=round(math.sqrt(p_off / Rhot), 4),
                       fan_failed=net_off, sources=TH.sources(P['thermal_path']),
                       guard='fan is a wear part: a winding temperature sensor must cut the current to the '
                             'fan-failed rating (D-mrg-16)')
    Irated = math.sqrt(Pallow / Rhot)
    if rating_only or P.get('_rating_only'):
        # variant-sweep pre-pass (mrg-3v) and field studies (mfv-2): the rating and the inputs a solve needs, no FEM
        n_l = max(1, int(g['cw'] // Dw))                         # layers across the coil side
        winding = dict(turns=N, wire_d_m=dw, wire_D_m=Dw, layers=n_l, turns_per_layer=int(math.ceil(N / n_l)),
                       coils_per_phase=coils_per_phase, mlt_m=mlt, rho_20c_ohm_m=1.0 / s_cu, alpha_cu=a_cu,
                       conductor=cond['ref'] if cond else 'IACS copper (constants)',
                       t_max_c=t_max, r_phase_20c_ohm=R20, r_phase_hot_ohm=Rhot,
                       copper_fill=N * Acu / window, fit=wfit['fit'], wound_fill=wfit['fill'])
        sname = {'frohlich-iron': 'low-carbon (mild) steel', 'frohlich-fe-pure': 'pure iron',
                 'frohlich-fesi-1': '1 % Si steel', 'frohlich-fesi-3': '3 % Si steel',
                 'frohlich-fesi-6.5': '6.5 % Si steel'}.get(str(P.get('steel_bh')), str(P.get('steel_bh') or 'steel'))
        lam = P.get('steel_lamination_mm')
        steel = '%s, %s' % (sname, ('%g mm laminations' % float(lam)) if lam else 'solid')
        materials = dict(stator=steel, rotor=steel, coil='enamelled copper wire %s, %d turns per coil' % (
            ('AWG %d' % int(P['wire_awg'])) if P.get('wire_awg') else '%.2f mm' % (dw / MM), N))
        return dict(rated_current_a=Irated, turns=N, iron=iron, geometry=g, winding=winding, materials=materials,
                    bus_v=_num(bus_v) or float(D.get('bus_v', 24.0)))

    # field: psi(i) aligned and unaligned; the section has the whole phase (coils_per_phase coils of N turns in
    # series, from phase_layout: 4 for 6/4, 8 for 12/8)
    # a variant sweep (mrg-3v) solves every thermal variant of one magnetic design on ONE current grid up to
    # fem_current_max_a, so the cached solves are shared; the card's own values are interpolated at its Irated
    n_sec = round(RS.go_sides(RS.section(g, True, iron))) if radial else \
        sum(1 for c in _section(g, True, iron)['coils'] if c['sign'] > 0)   # one go side per coil
    if n_sec != coils_per_phase:
        return dict(error='winding accounting mismatch: resistance counts %d coils per phase, the field section '
                          'draws %d' % (coils_per_phase, n_sec))
    i_fem = max(Irated, _num(P.get('fem_current_max_a')) or 0.0)
    fr = [0.2, 0.4, 0.6, 0.8, 1.0] if i_fem <= Irated else [0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0]
    cur = [0.0] + [f * i_fem for f in fr]
    psi_a, psi_u, infos = [0.0], [0.0], []
    for i_ in cur[1:]:
        a, err = fl_fn(g, N, i_, True, iron, refine)
        if err:
            return dict(error='aligned solve: %s' % err)
        u, err = fl_fn(g, N, i_, False, iron, refine)
        if err:
            return dict(error='unaligned solve: %s' % err)
        psi_a.append(a['psi'])
        psi_u.append(u['psi'])
        infos.append((i_, dict(aligned=a, unaligned=u)))
    # the solve at (or just above) the rated current carries the field values the card reports
    info = next(x for (c_, x) in infos if c_ >= Irated * (1 - 1e-9))
    cur_r = [c_ for c_ in cur if c_ < Irated * (1 - 1e-9)] + [Irated]
    pa_r = [float(np.interp(c_, cur, psi_a)) for c_ in cur_r]
    pu_r = [float(np.interp(c_, cur, psi_u)) for c_ in cur_r]
    Wa, Wu = _coenergy(cur_r, pa_r), _coenergy(cur_r, pu_r)
    e = eq('eq-axf-srm-stroke-angle', manager, m=m, N=nr)
    T = eq('eq-axf-srm-mean-torque', manager, A=Wa[-1], U=Wu[-1], e=e)
    La, Lu = psi_a[1] / cur[1], psi_u[1] / cur[1]
    sat = (pa_r[-1] / Irated) / La

    # curve
    bus = _num(bus_v) or float(D.get('bus_v', 24.0))
    wb = eq('eq-axf-srm-base-speed', manager, V=bus, I=Irated, R=Rhot, e=e, q=pa_r[-1])

    # regime edges (arc mrg, D-mrg-3): the card holds only while the steel is fully penetrated and the current is
    # flat-topped; the curve ENDS at the lower edge (no zero point), so drive sizing never reads past it
    from materialsScience.engines.bh_curves import CURVES, BHCurve
    if core:
        rho_fe, mu_r = core['rho'], core['mu_r']             # rho None: the row holds no resistivity
    else:
        rho_fe = float(P.get('steel_resistivity_ohm_m', 0.0) or 0.0) or float(CURVES[bh]['resistivity_ohm_m'])
        # the SHEET's permeability sets its skin depth (the stacking factor does not enter inside one sheet)
        mu_r = float(P.get('steel_mu_ri', 0.0) or 0.0) or BHCurve(bh).mu_ri
    parts = dict(g['parts']) if radial else {'stator teeth (arc width)': g['bs'] * g['rm'], 'back discs': g['tb'],
                                             'rotor segments': min(g['br'] * g['rm'], g['tr'])}
    if lam:
        parts = {'laminations': lam * MM}
    t_thick = max(parts.values())
    thick_part = max(parts, key=parts.get)
    if rho_fe is None:
        # the core's resistivity is not held: no eddy edge can be stated (dropped below; a gap says so)
        f_pen = float('inf')
    else:
        f_pen = eq('eq-axf-penetration-frequency', manager, r=rho_fe, u=4e-7 * math.pi * mu_r, t=t_thick)
    w_pen = 2 * math.pi * f_pen / nr
    k_ft = float(P.get('flat_top_time_constants', 3.0))
    w_ft = eq('eq-axf-flat-top-speed', manager, e=e, R=Rhot, k=k_ft, L=La)
    edges = [dict(regime='eddy penetration (t / 2 delta <= 1)', part=thick_part, thickness_mm=round(t_thick / MM, 2),
                  edge_rps=round(w_pen / (2 * math.pi), 4), beyond='laminate the steel, or a transient eddy model '
                                                                       '(gap: not built)', basis='first principles; '
                  'steel resistivity %s ohm m, mu_r %g assumed' % ('%.3g' % rho_fe if rho_fe else 'unknown', mu_r)),
             dict(regime='flat-topped current (stroke >= %g L/R)' % k_ft, edge_rps=round(w_ft / (2 * math.pi), 4),
                  beyond='SRM current-waveform simulation (gap: not built)', basis='knob k = %g' % k_ft),
             dict(regime='voltage (base speed)', edge_rps=round(wb / (2 * math.pi), 4),
                  beyond='single-pulse operation (estimate eq-axf-srm-single-pulse-torque)', basis='Faraday')]
    cm = curve_model or P.get('curve_model', 'flat-top')
    if rho_fe is None:
        # srx-5: a core with no held resistivity has no eddy edge and no eddy estimate (unknown, not zero)
        edges = edges[1:]
        gaps.append('EDDY UNKNOWN: the core row %s holds no resistivity, so neither the eddy penetration edge nor '
                    'the eddy loss is stated; the curve ends at the flat-top / base-speed edge' % bh)
        if cm == 'waveform':
            cm = 'flat-top'
            gaps.append('the waveform curve model needs the eddy edge: flat-top used')
    if cm == 'waveform':
        # mrg-3b: the current-waveform simulation replaces the flat-top and base-speed edges (it simulates current
        # rise, regulation and single-pulse operation); the curve ends only at the eddy edge
        for e_ in edges[1:]:
            e_['status'] = 'applied: current-waveform simulation (mrg-3b) replaces this edge'
        w_valid = w_pen
        lim = edges[0]
    else:
        w_valid = min(w_pen, w_ft, wb)
        lim = min(edges, key=lambda x: x['edge_rps'])
    pc = Irated * Irated * Rhot
    # classical eddy loss (mrg-3): valid below the penetration edge, which is where the curve stops. UPPER BOUND: the
    # FEM peak flux density over the whole steel volume (k x the stack volume for laminations), thickness = the
    # thickest part (or the sheet), flux frequency = the phase pulse rate N_r x rev/s taken as a sinusoid
    v_steel = (g['v_steel'] if radial else
               (2 * ns * g['bs'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['ht']
                + 2 * math.pi * (g['ro'] ** 2 - max(g['ri'] - 3 * MM, 0) ** 2) * g['tb']
                + nr * g['br'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['tr'])) * (k_stack or 1.0)
    b_pk = float(info['aligned']['peak_b'])
    # eddy ESTIMATE (mrg-3b): each phase's excitation pulses its steel at N_r x rev/s; region-mean B (homogenised
    # stack B / k in the sheets) -> m x sum pi^2 B_r^2 f^2 t^2 / 6 rho V_r. Below the peak-B upper bound; region-mean B
    # understates local B^2, so it is an estimate, not a bound. Hysteresis follows (mrg-3h).
    b2v_sheet = float(info['aligned'].get('b2v') or 0.0) / (k_stack or 1.0)

    def eddy_est(f_w):
        if rho_fe is None:
            return 0.0                       # unknown (EDDY UNKNOWN gap), never shown as a known zero
        return m * math.pi ** 2 * f_w ** 2 * t_thick ** 2 / (6 * rho_fe) * b2v_sheet

    # hysteresis (mrg-3h): k_h f B^alpha per kg in the SHEET (B / k, steel volume k V), m phases, cited grades only;
    # an unknown grade leaves the loss total a LOWER bound and the curve an UPPER bound (never zero-filled)
    from materialsScience.engines.steel_losses import hysteresis_spec, hysteresis_w, ANNEAL_FACTOR, ANNEAL_SOURCE
    kk = k_stack or 1.0
    annealed = str(P.get('steel_annealed', 'yes')).lower() not in ('no', 'false', '0')
    hspec = hysteresis_spec(bh)
    bvol_sheet = [(b / kk, v * kk) for b, v in (info['aligned'].get('bvol') or [])]
    h_known = hspec.get('status') != 'unknown' and bool(bvol_sheet)

    def hyst_est(f_w):
        if not h_known or f_w <= 0:
            return 0.0
        return m * hysteresis_w(bh, f_w, bvol_sheet, annealed)
    if not h_known:
        gaps.append('HYSTERESIS UNKNOWN for steel %s (%s): the loss total is a lower bound and the curve and '
                    'thermal end are UPPER bounds' % (bh, hspec.get('source', '')[:90]))
    from materialsScience.engines.steel_losses import hysteresis_domain
    b_sheet_max = max([b for b, _v in bvol_sheet] or [0.0])

    def h_dom(f_w):
        return hysteresis_domain(bh, f_w, b_sheet_max)
    pts = []
    wave = None
    if cm == 'waveform' and b2v_sheet > 0:
        # the speed where the eddy estimate alone uses the whole thermal allowance: no curve beyond it
        # eddy (a f^2) + hysteresis (b f) = the allowance
        a_e = m * math.pi ** 2 * t_thick ** 2 * b2v_sheet / (6 * rho_fe)
        b_h = hyst_est(1.0)
        f_end = (-b_h + math.sqrt(b_h * b_h + 4 * a_e * Pallow)) / (2 * a_e)
        w_th = 2 * math.pi * f_end / nr
        if w_th < w_valid:
            edges.append(dict(regime='thermal (steel eddy %s loss = the whole cooling allowance)' % (
                '+ hysteresis' if h_known else '(hysteresis unknown)'),
                              edge_rps=round(w_th / (2 * math.pi), 4), beyond='thinner laminations, higher-'
                              'resistivity steel or more cooling', basis='eddy estimate (region-mean B)'))
            w_valid = w_th
            lim = edges[-1]
    if cm == 'waveform':
        from motors.custom.axf_srm_waveform import FluxModel, rate_at_speed
        fm = FluxModel(cur, psi_a, psi_u, g['bs'], g['br'], nr)
        wave = []
    for k in range(9):
        w = w_valid * k / 8
        f_w = nr * w / (2 * math.pi)
        pe_up = eq('eq-axf-lamination-eddy-loss', manager, B=b_pk, f=f_w, t=t_thick, r=rho_fe) * v_steel \
            if rho_fe is not None else 0.0
        pe = eddy_est(f_w)
        ph = hyst_est(f_w)
        Tw, extra = T, {}
        if wave is not None:
            # steel eddy heat shares the thermal path: copper gets what is left (conservative: the steel is nearer
            # the sink than the coil hot spot)
            p_cu = Pallow - pe - ph
            if p_cu <= 0.02 * Pallow:
                gaps.append('THERMAL: at %.3g rev/s the estimated eddy loss %.2f W uses the whole thermal allowance '
                            '%.2f W; the curve ends there' % (w / (2 * math.pi), pe, Pallow))
                break
            b_ = rate_at_speed(fm, Rhot, bus, max(w, 2 * math.pi * 0.05), m, p_cu, Irated,
                               angles=_fast_angles(fm) if P.get('waveform_grid') == 'fast' else None,
                               steps=240 if P.get('waveform_grid') == 'fast' else 360)
            if b_ is None:
                break
            Tw = b_['torque_nm']
            extra = dict(i_ref_a=round(b_['i_ref_a'], 4), on_deg=round(b_['phi_on_deg'], 1),
                         off_deg=round(b_['phi_off_deg'], 1), copper_loss_w=round(b_['loss_w'], 3))
            wave.append(dict(speed_rps=round(w / (2 * math.pi), 4), energy_balance=round(b_['energy_balance'], 4),
                             **extra))
        eff = Tw * w / (Tw * w + extra.get('copper_loss_w', pc) + pe + ph) if w > 0 else 0.0
        # a missing loss term is never a zero: the efficiency is then an UPPER bound (review item 4)
        pts.append(dict(speed_rps=round(w / (2 * math.pi), 5), torque_nm=round(Tw, 6), out_w=round(Tw * w, 4),
                        eddy_loss_w_est=round(pe, 4), eddy_loss_w_upper=round(pe_up, 4),
                        hysteresis_loss_w=round(ph, 4) if h_known else None, hysteresis_status=h_dom(f_w),
                        efficiency=round(eff, 4), efficiency_basis='upper bound: hysteresis missing, excess loss '
                        'not modelled' if not h_known else 'excess loss not modelled', **extra))
    f_top = nr * w_valid / (2 * math.pi)
    h_top = h_dom(f_top)
    if h_top == 'extrapolated':
        gaps.append('HYSTERESIS EXTRAPOLATED for %s: evaluated to %.0f Hz and %.2f T in the sheet, past its fit '
                    'domain (%s); those loss values are flagged, not cited' % (bh, f_top, b_sheet_max,
                                                                             hspec.get('range')))
    gaps.append('VALID ONLY TO %.3g rev/s (%s): the curve ends there; faster needs %s' % (
        w_valid / (2 * math.pi), lim['regime'] + (' in the ' + lim['part'] if lim.get('part') else ''),
        lim['beyond']))

    # steel flux density: aligned tooth and back disc at rated current
    bsat = 2.0
    bdisc = info['aligned']['back_disc_b']
    checks = dict(arc_rules=rules, validity_edges=edges, valid_speed_max_rps=round(w_valid / (2 * math.pi), 4), aligned_inductance_mh=round(La * 1e3, 4), unaligned_inductance_mh=round(Lu * 1e3, 4),
                  inductance_ratio=round(La / Lu, 3) if Lu else None,
                  aligned_saturation_ratio=round(sat, 3), psi_aligned_wb=[round(x, 6) for x in psi_a],
                  psi_unaligned_wb=[round(x, 6) for x in psi_u], currents_a=[round(x, 4) for x in cur],
                  coenergy_aligned_j=round(Wa[-1], 6), coenergy_unaligned_j=round(Wu[-1], 6),
                  back_disc_mean_b_t=bdisc, peak_b_t=info['aligned']['peak_b'],
                  stroke_angle_deg=round(math.degrees(e), 4), coil_side_mm=[round(g['cw'] / MM, 3),
                                                                            round(g['ch'] / MM, 3)],
                  fill=round(N * math.pi * Dw * Dw / 4 / window, 3), winding_fit=wfit['fit'], steel_curve=bh,
                  holds_unpowered=False, shorted_winding_braking=False, thermal=thermal,
                  curve_model=cm if cm == 'waveform' else 'flat-top (stroke-mean co-energy at constant current)',
                  waveform=None if wave is None else dict(
                      points=wave, model='trapezoidal overlap profile between the FEM aligned / unaligned psi(i); '
                                         'asymmetric half bridge +/-V_bus, ideal (average) current regulation, no '
                                         'switch drops; angles searched per speed; RMS copper loss = the thermal '
                                         'allowance', gaps=['fringing rounds the overlap profile (intermediate-'
                                                            'position FEM not solved)', 'chopping ripple and '
                                                            'converter losses not modelled', 'torque ripple '
                                                            'not reported']),
                  steel=dict(curve=bh, section=core['section'] if core else None, stacking_factor=k_stack or 1.0, lamination_mm=lam, resistivity_ohm_m=rho_fe,
                             sheet_mu_r=round(mu_r, 1), volume_cm3=round(v_steel * 1e6, 3),
                             eddy_loss_at_edge_w_est=pts[-1]['eddy_loss_w_est'],
                             eddy_loss_at_edge_w_upper=pts[-1]['eddy_loss_w_upper'],
                             hysteresis=dict(status=hspec.get('status'), source=hspec.get('source'),
                                             annealed=annealed, k_h=hspec.get('k_h'), alpha=hspec.get('alpha'),
                                             anneal_factor=1.0 if annealed else ANNEAL_FACTOR,
                                             anneal_source=None if annealed else ANNEAL_SOURCE,
                                             loss_at_edge_w=pts[-1].get('hysteresis_loss_w'),
                                             bounds='none' if h_known else 'curve is an UPPER bound',
                                             fit_domain=hspec.get('range'), evaluated_f_max_hz=round(f_top, 2),
                                             evaluated_b_sheet_max_t=round(b_sheet_max, 3),
                                             domain_status=h_top),
                             record=material_record(P, bh, rho_fe, mu_r, k_stack, lam, annealed, hspec, h_top,
                                                    thermal),
                             eddy_basis='classical thin-sheet loss pi^2 B^2 f^2 t^2 / 6 rho at N_r x rev/s per '
                                        'phase pulse: ESTIMATE from FEM region-mean B (m x sum over regions); UPPER '
                                        'bound from the peak B over all steel; hysteresis k_h f B^alpha per grade '
                                        '(cited grades only); excess loss NOT modelled'))
    if bdisc and bdisc > 0.8 * bsat:
        gaps.append('back disc mean flux density %.2f T is near saturation' % bdisc)
    if sat < 0.7:
        gaps.append('the aligned magnetic circuit saturates at rated current (inductance falls to %.0f %%)' % (
            100 * sat))

    # mass, inertia
    rho_fe = float(core['density']) if core and core.get('density') else 7850.0
    if core and not core.get('density'):
        gaps.append('core density not held: mass taken at steel density (an upper bound for a composite)')
    m_cu = coils_per_phase * m * N * mlt * Acu * d_cu
    if core and core.get('b_sat') and b_pk > core['b_sat']:
        # a linear core past its saturation B: the linear model over-states flux and torque there. In a linear
        # circuit B and psi scale with i and torque with i^2, so the current where the peak B reaches B_sat is exact
        # in this model; the card's torque at rated current is then an UPPER bound
        i_s = Irated * core['b_sat'] / b_pk
        gaps.append('LINEAR CORE PAST SATURATION: peak B %.3f T > the core row\'s B_sat %.3f T at rated current; the '
                    'linear model holds to %.3f A (torque there %.4g N m, x (i/I)^2); the rated torque is an UPPER '
                    'bound' % (b_pk, core['b_sat'], i_s, T * (i_s / Irated) ** 2))
    elif core and not core.get('b_sat'):
        gaps.append('core saturation B not held: the linear model\'s range is unchecked')
    if radial:
        # steel volume x density (the stacking factor thins a laminated stack's steel), rotor of steel only
        mass = rho_fe * g['v_steel'] * (k_stack or 1.0) + m_cu
        J = rho_fe * (k_stack or 1.0) * g['rotor_J_per_density']
    else:
        v_teeth = 2 * ns * g['bs'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['ht']
        v_disc = 2 * math.pi * (g['ro'] ** 2 - max(g['ri'] - 3 * MM, 0) ** 2) * g['tb']
        v_seg = nr * g['br'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['tr']
        rho_body = float(P.get('body_density_kg_m3', 1240.0))
        m_hub = math.pi * g['ro'] ** 2 * g['tr'] * 0.4 * rho_body
        mass = rho_fe * (v_teeth + v_disc + v_seg) + m_cu + m_hub
        m_seg = rho_fe * v_seg
        J = m_seg * (g['ro'] ** 2 + g['ri'] ** 2) / 2 + 0.5 * m_hub * g['ro'] ** 2
    gaps.append('mass excludes shaft, bearings, casing, fasteners and leads')
    step = math.degrees(e)
    return dict(design=design_name, model_ref=RS.MODEL_REF if radial else MODEL_REF,
                validity=RS.VALIDITY if radial else VALIDITY, topology=RS.TOPOLOGY if radial else TOPOLOGY,
                motor_kind=RS.KIND if radial else KIND,
                force_principle='reluctance', phases=m, stator_teeth=ns, rotor_segments=nr, turns_per_coil=N,
                coils_per_phase=coils_per_phase, wire_d_mm=round(dw / MM, 4), mean_turn_mm=round(mlt / MM, 2),
                phase_resistance_ohm_20c=round(R20, 4), phase_resistance_ohm_hot=round(Rhot, 4),
                phase_inductance_mh=round(La * 1e3, 4), aligned_inductance_mh=round(La * 1e3, 4),
                unaligned_inductance_mh=round(Lu * 1e3, 4), rated_current_a=round(Irated, 4),
                allowed_copper_loss_w=round(Pallow, 3), holding_torque_nm=round(T, 5),
                holding_condition='one phase at rated DC current: MEAN static torque over the stroke (peak higher); '
                                  'nothing unpowered',
                torque_constant_nm_a=0.0, bus_v=bus, base_speed_rps=round(wb / (2 * math.pi), 3),
                valid_speed_max_rps=round(w_valid / (2 * math.pi), 4),
                t_winding_max_c=t_max, t_ambient_c=t_amb, step_angle_deg=round(step, 4), detent_torque_nm=0.0,
                rotor_inertia_g_cm2=round(J * 1e7, 3), mass_kg=round(mass, 4),
                body_length_mm=round(body_axial / MM, 2), outer_diameter_mm=round(2 * rs / MM, 1),
                curve=pts, checks=checks, basis=dict(cooling='h %g W/m2K over %.4f m2' % (hc, area),
                                                     turns='fill %g of the %s coil window' % (
                                                         fill, 'half-slot sector' if radial else 'inner-radius')
                                                     if not P.get('coil_turns') else 'design param',
                                                     field='saturating planar FEM%s, refine %d' % (
                                                         ' (log-polar r-theta section)' if radial else '', refine)),
                gaps=gaps)


def write_srm_entry(manager, card, label=''):
    from motors.objects.motor_card.MotorModelEntry import MotorModelEntry
    radial = card.get('topology') == 'radial-dual-salient'
    name = ('rsrm-model-' + card['design'].replace('rsrm-', '', 1)) if radial else \
        'axf-model-' + card['design'].replace('axf-', '', 1)
    vals = dict(display_name=label or ('%s (model, not measured)' % card['design']), design_ref=card['design'],
                topology=card.get('topology', TOPOLOGY), motor_kind=card.get('motor_kind', KIND),
                status=card.get('status', 'model-not-measured'), model_ref=card.get('model_ref', MODEL_REF), body_length_mm=card['body_length_mm'], outer_diameter_mm=card['outer_diameter_mm'],
                step_angle_deg=card['step_angle_deg'], phases=card['phases'],
                connection='%d tooth coils in series per phase' % card['coils_per_phase'],
                rated_current_a=card['rated_current_a'], phase_resistance_ohm=card['phase_resistance_ohm_20c'],
                phase_inductance_mh=card['phase_inductance_mh'], holding_torque_nm=card['holding_torque_nm'],
                holding_condition=card['holding_condition'], detent_torque_nm=0.0, torque_constant_nm_a=0.0,
                rotor_inertia_g_cm2=card['rotor_inertia_g_cm2'], mass_kg=card['mass_kg'],
                rated_voltage_v=card['bus_v'], max_temp_rise_c=-1.0, ambient_range_c='',
                torque_speed_json=json.dumps([{'speed_rps': q['speed_rps'], 'torque_nm': q['torque_nm']}
                                              for q in card['curve']]),
                torque_speed_conditions=(
                    'bus %g V, asymmetric half-bridge SRM converter, current-waveform simulation (mrg-3b): angles '
                    'and regulated current per speed at the thermal copper-loss allowance, winding hot; curve ends at '
                    'the model validity edge %g rev/s' if card['checks'].get('curve_model') == 'waveform' else
                    'bus %g V, asymmetric half-bridge SRM converter, one phase at a time, flat-topped rated current, '
                    'winding hot; curve ends at the model validity edge %g rev/s') % (
                    card['bus_v'], card['valid_speed_max_rps']),
                curve_current_a=card['rated_current_a'], validity=card['validity'],
                checks_json=json.dumps(card['checks'], default=float), basis_json=json.dumps(card['basis']),
                gaps_json=json.dumps(card['gaps']), is_prior=False, provenance_id='srx-1' if radial else 'axf-5',
                notes=('measured comparison: %s' % json.dumps(card['measured'])) if card.get('measured') else
                'computed by motors-axf-srm-card; plan tests with motors-axf-test-plan')
    table = manager.objectTables.get('MotorModelEntry', {})
    row = next((r for r in table.values() if getattr(r, 'name', '') == name), None)
    if row is None:
        MotorModelEntry(name=name, manager=manager, **vals)
        return name, 'created'
    for k_, v in vals.items():
        setattr(row, k_, v)
    return name, 'updated'


def axf_srm_card(manager, design='', bus_v='', h_w_m2k='', write='yes', curve_model='', **_):
    """analysis motors-axf-srm-card: one axial-flux SRM design's model card (and its MotorModelEntry row)"""
    card = srm_card(manager, design or 'axf-srm-6s4r-steel', bus_v=bus_v or None, h_w_m2k=h_w_m2k or None,
                    curve_model=curve_model or None)
    if 'error' in card:
        return card
    from motors.custom.axf_tests import compare_measured
    card['status'], card['measured'] = compare_measured(manager, card)
    if str(write or 'yes').lower() in ('yes', 'true', '1'):
        card['row'], card['row_action'] = write_srm_entry(manager, card)
    return card


def axf_srm_field_study(manager, design='', current_a='', write='yes', **_):
    """analysis entry: field results (A_z, B, |B|, H, mu_r, J_z, named regions) for the motor field views (mfv-2)"""
    if not design:
        return {'error': 'pass design (an axial-flux SRM MotorDesignDefinition)'}
    r = srm_field_study(manager, design, current_a=None if current_a in ('', None) else float(current_a),
                        write=str(write).lower() in ('yes', 'true', '1'))
    if not r.get('ok'):
        return {'error': r.get('error')}
    for x in r['results']:
        for k in ('arrays', 'points', 'cells_array', 'manifest'):
            if not isinstance(x.get(k), str):
                x.pop(k, None)
    return r
