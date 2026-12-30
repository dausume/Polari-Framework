"""
@module motors.custom.rsrm

Arc srx (Dustin 2026-12-20 / 2026-12-22: "ensuring we have both radial and axial variants for the switch
reluctance"): the RADIAL switched-reluctance motor on the same footing as the axial one (motors.custom.axf_srm). The
card pipeline is axf_srm.srm_card itself (winding fit, resistance, thermal rating, co-energy torque, regime edges,
eddy / hysteresis estimates, waveform curve, MotorModelEntry); this module supplies the radial machine's geometry and
its field section, so the two topologies are scored the same way.

Machine (topology 'radial-dual-salient', kind 'switched-reluctance'): one laminated stator ring with Ns teeth
pointing inward, one coil per tooth; a salient rotor of Nr poles inside it; steel shaft taken as non-magnetic air
(conservative: it carries little flux). Bases: US3956678 (Byrne, founding SRM patent, expired), US5545938 (winding
layout, expired), NASA Pillay SRM basics (public domain) - MotorBaseSource rows.

Field: the saturating planar engine in its log-polar mode (fem_planar_magnetostatic_nl, coords='log-polar',
periodic theta): the r-theta cross-section of the WHOLE machine, exact for radial-sided (wedge) teeth and poles,
any rotor angle. Phase A's coils carry the current; the depth is the stack length.
Geometry (all radii from the design params):
    r_sh  shaft            r_rr  rotor pole root     r_ro  rotor OD / 2
    r_sb  stator bore = r_ro + gap                   r_sy  slot bottom = r_so - stator yoke      r_so  stator OD / 2
Coil side: the half slot beside each tooth, from r_sb + clearance to r_sy - clearance, its angular width at the
coil's mean radius less a clearance each side; window = the sector area.
"""
import math

MM = 1e-3
TOPOLOGY = 'radial-dual-salient'
KIND = 'switched-reluctance'
MODEL_REF = 'rsrm-radial-v1'
VALIDITY = ('MODEL, NOT MEASURED. 2-D r-theta section of the whole machine (log-polar planar FEM, exact for '
            'radial-sided teeth and rotor poles; real parallel-sided teeth are drawn as wedges of the same arc at the '
            'bore); no end-turn or axial fringing field (stack infinitely long); aligned and unaligned positions for the '
            'card (intermediate angles are solvable: torque_band); steel B-H as named; losses = copper + classical '
            'eddy estimate + hysteresis where the grade has open coefficients (no excess loss, no converter loss), so '
            'efficiency is an upper bound; cooling coefficient assumed over the outer cylinder and end faces.')
NEED = ('stator_teeth', 'rotor_poles', 'phases', 'stator_od_mm', 'stator_yoke_mm', 'rotor_od_mm', 'rotor_pole_depth_mm',
        'shaft_d_mm', 'gap_mm', 'stack_mm', 'tooth_arc_deg', 'rotor_arc_deg')
R_REF_FRAC = 0.5                                  # inner box edge at half the shaft radius (inside the air shaft)
OUTER_AIR_FRAC = 0.15                             # outer air beyond the stator, a fraction of the stator radius
GAP_LAYERS = 6                                    # air sub-layers in the gap: mesh lines for the torque band


def geometry(P):
    ns, nr, m = int(P['stator_teeth']), int(P['rotor_poles']), int(P['phases'])
    r_so = float(P['stator_od_mm']) * MM / 2
    r_sy = r_so - float(P['stator_yoke_mm']) * MM
    r_ro = float(P['rotor_od_mm']) * MM / 2
    gap = float(P['gap_mm']) * MM
    r_sb = r_ro + gap
    r_rr = r_ro - float(P['rotor_pole_depth_mm']) * MM
    r_sh = float(P['shaft_d_mm']) * MM / 2
    L = float(P['stack_mm']) * MM
    bs, br = math.radians(float(P['tooth_arc_deg'])), math.radians(float(P['rotor_arc_deg']))
    clear = float(P.get('coil_clearance_mm', 0.5)) * MM
    g = dict(ns=ns, nr=nr, m=m, r_so=r_so, r_sy=r_sy, r_sb=r_sb, r_ro=r_ro, r_rr=r_rr, r_sh=r_sh, gap=gap, L=L,
             bs=bs, br=br, clear=clear, stators=1)
    g['ok'] = r_sh < r_rr < r_ro < r_sb < r_sy < r_so
    c0, c1 = r_sb + clear, r_sy - clear
    rc = (c0 + c1) / 2
    slot = 2 * math.pi / ns - bs                   # slot angle between teeth
    dth = max(slot / 2 - 1.5 * clear / rc, 0.0)    # one coil side's angle: half the slot, clearance at the tooth and
    g.update(coil_r0=c0, coil_r1=c1, coil_rm=rc, coil_dtheta=dth, coil_clear_theta=clear / rc,
             cw=dth * rc, ch=max(c1 - c0, 0.0), window=dth * (c1 * c1 - c0 * c0) / 2 if c1 > c0 else 0.0)
    # mean turn: two stack lengths + two tooth widths at the coil's mean radius + the end-turn bends round the side
    g['mlt'] = 2 * L + 2 * bs * rc + math.pi * g['cw']
    g['r_out'] = r_so
    g['body_len'] = L + 2 * g['cw']                # end turns stand out of the stack by about one coil-side width
    g['cooling_area'] = 2 * math.pi * r_so * g['body_len'] + 2 * math.pi * r_so * r_so
    g['parts'] = {'stator teeth (arc width at the bore)': bs * r_sb, 'stator yoke': r_so - r_sy,
                  'rotor poles (arc width at the OD)': br * r_ro, 'rotor core': r_rr - r_sh}
    v_teeth = ns * bs / 2 * (r_sy ** 2 - r_sb ** 2) * L
    v_yoke = math.pi * (r_so ** 2 - r_sy ** 2) * L
    v_poles = nr * br / 2 * (r_ro ** 2 - r_rr ** 2) * L
    v_core = math.pi * (r_rr ** 2 - r_sh ** 2) * L
    g.update(v_steel=v_teeth + v_yoke + v_poles + v_core, v_rotor=v_poles + v_core,
             rotor_J_per_density=L * (math.pi * (r_rr ** 4 - r_sh ** 4) / 2 + nr * br * (r_ro ** 4 - r_rr ** 4) / 4))
    return g


def _x(g, r):
    return math.log(r / (R_REF_FRAC * g['r_sh']))


def core_props(manager, ref):
    """a LINEAR, cast or pressed soft-magnetic core (srx-5: M1's geopolymer-ferrite route on the radial card) from its
    MagneticMaterialOption row: mu_r (required), saturation B, density, resistivity (each None when not held)"""
    from motors.custom.dspm import material_row_props
    props, why = material_row_props(manager, ref)
    if props is None:
        return None, why

    def v(k):
        e = props.get(k)
        return float(e['value']) if isinstance(e, dict) and e.get('value') is not None else None
    from motors.custom.dspm import material_section
    out = dict(ref=ref, section=material_section(manager, ref), mu_r=v('mu_r_eff'), b_sat=v('b_sat_t'), density=v('density_kg_m3'),
               rho=v('resistivity_ohm_m'), basis={k: (props.get(k) or {}).get('provenance') for k in
                                                  ('mu_r_eff', 'b_sat_t', 'density_kg_m3', 'resistivity_ohm_m')})
    if out['mu_r'] is None:
        return None, '%s holds no mu_r_eff' % ref
    return out, None


def wrap(lo, width):
    two = 2 * math.pi
    lo %= two
    hi = lo + width
    return [(lo, hi)] if hi <= two + 1e-15 else [(lo, two), (0.0, hi - two)]


def section(g, aligned, iron, phi=None):
    """regions + coils (unit turns) of the whole machine in log-polar (x = ln(r / r_ref), y = theta); phase A+ at
    theta = pi; phi (rad, mechanical, from aligned) places the rotor, None = the aligned / unaligned flag"""
    from motors.custom.axf_srm import phase_layout
    ns, nr = g['ns'], g['nr']
    two = 2 * math.pi
    X = lambda r: _x(g, r)  # noqa: E731
    regs, names = [], []
    regs.append(dict(iron, x0=X(g['r_sy']), x1=X(g['r_so']), y0=0.0, y1=two))
    names.append('stator-yoke')                     # FIRST: flux_linkage reports its mean B as the "back" field
    for k in range(GAP_LAYERS):
        a = X(g['r_ro']) + (X(g['r_sb']) - X(g['r_ro'])) * k / GAP_LAYERS
        b = X(g['r_ro']) + (X(g['r_sb']) - X(g['r_ro'])) * (k + 1) / GAP_LAYERS
        regs.append(dict(x0=a, x1=b, y0=0.0, y1=two, mu_r=1.0))
        names.append('gap-%d' % k)
    for j in range(ns):
        tc = math.pi + j * two / ns
        for lo, hi in wrap(tc - g['bs'] / 2, g['bs']):
            regs.append(dict(iron, x0=X(g['r_sb']), x1=X(g['r_sy']), y0=lo, y1=hi))
            names.append('stator-tooth-%d' % j)
    regs.append(dict(iron, x0=X(g['r_sh']), x1=X(g['r_rr']), y0=0.0, y1=two))
    names.append('rotor-core')
    off = (0.0 if aligned else math.pi / nr) if phi is None else float(phi)
    for k in range(nr):
        rc = math.pi + off + k * two / nr
        for lo, hi in wrap(rc - g['br'] / 2, g['br']):
            regs.append(dict(iron, x0=X(g['r_rr']), x1=X(g['r_ro']), y0=lo, y1=hi))
            names.append('rotor-pole-%d' % k)
    coils = []
    c_th, dth = g['coil_clear_theta'], g['coil_dtheta']
    x0, x1 = X(g['coil_r0']), X(g['coil_r1'])
    for j, pol in phase_layout(ns, g['m']):
        tc = math.pi + j * two / ns
        # the side before the tooth (lower theta) carries +polarity, the side after it -polarity (as axf_srm)
        for start, sgn in ((tc - g['bs'] / 2 - c_th - dth, float(pol)), (tc + g['bs'] / 2 + c_th, -float(pol))):
            for lo, hi in wrap(start, dth):
                coils.append(dict(x0=x0, x1=x1, y0=lo, y1=hi, sign=sgn, frac=(hi - lo) / dth))
    width = X(g['r_so'] * (1 + OUTER_AIR_FRAC))
    return dict(width=width, height=two, depth=g['L'], regions=regs, coils=coils, names=names,
                r_ref=R_REF_FRAC * g['r_sh'], torque_band=(X(g['r_ro']) + 1e-9, X(g['r_sb']) - 1e-9))


def go_sides(sec):
    """one go side per coil (a wrapped side counts once)"""
    return sum(c['frac'] for c in sec['coils'] if c['sign'] > 0)


_FEM_CACHE = {}


def flux_linkage(g, turns, current, aligned, iron, refine=4, phi=None, torque=False):
    import json
    key = (tuple(sorted((k, round(float(v), 12)) for k, v in g.items() if isinstance(v, (int, float)))), int(turns),
           round(float(current), 9), bool(aligned), json.dumps(iron, sort_keys=True), int(refine),
           None if phi is None else round(float(phi), 9), bool(torque))
    if key in _FEM_CACHE:
        return _FEM_CACHE[key]
    out = _flux_linkage(g, turns, current, aligned, iron, refine, phi, torque)
    if out[1] is None:
        if len(_FEM_CACHE) > 4000:
            _FEM_CACHE.clear()
        _FEM_CACHE[key] = out
    return out


def _flux_linkage(g, turns, current, aligned, iron, refine, phi, torque):
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl
    s = section(g, aligned, iron, phi)
    coils = [dict(c, turns=turns * c['frac']) for c in s['coils']]
    r = solve_planar_magnetostatic_nl(s['width'], s['height'], s['depth'], coils=coils, regions=s['regions'],
                                      turns=turns, current=current, refine=max(int(refine), 1) * 4,
                                      coords='log-polar', r_ref=s['r_ref'], periodic_y=True,
                                      torque_band=s['torque_band'] if torque else None)
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    rm = r.get('regionMeanBT') or []
    def vol(q):                                    # the sector's physical volume
        return g['L'] * (math.exp(2 * q['x1']) - math.exp(2 * q['x0'])) / 2 * (q['y1'] - q['y0']) * s['r_ref'] ** 2
    steel = [(b, q) for b, q in zip(rm, s['regions']) if b is not None and (q.get('bh') or q.get('mu_r', 1.0) != 1.0)]
    b2v = sum(float(b) ** 2 * vol(q) for b, q in steel)
    bvol = [(float(b), vol(q)) for b, q in steel]
    return dict(psi=abs(float(r['fluxLinkageWb'])), peak_b=r.get('peakBT'), b2v=b2v, bvol=bvol,
                back_disc_b=round(float(rm[0]), 3) if rm else None, newton=r.get('newtonIterations'),
                torque_nm=r.get('torqueNm'), elements=r.get('elements')), None


def rsrm_card(manager, design='', bus_v='', h_w_m2k='', write='yes', curve_model='', **_):
    """analysis motors-rsrm-card: one radial SRM design's model card (and its MotorModelEntry row), through the
    axial pipeline (blank parameters restored)"""
    from motors.custom import axf_srm as SR
    card = SR.srm_card(manager, design or 'rsrm-6s4r-lam05-mild', bus_v=bus_v or None, h_w_m2k=h_w_m2k or None,
                       curve_model=curve_model or None)
    if 'error' in card:
        return card
    card['status'] = 'model-not-measured'
    if str(write or 'yes').lower() in ('yes', 'true', '1') and manager is not None:
        card['row'], card['row_action'] = SR.write_srm_entry(manager, card)
    return card
