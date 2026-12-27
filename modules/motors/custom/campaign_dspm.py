"""
@module motors.custom.campaign_dspm

Arc srx-6 piece 2 (Dustin 2026-12-22): the HYBRID (doubly-salient PM) half of the two purpose campaigns, on the same
stators as the pure-SRM pair (exp:srm-axial-torque, exp:srm-radial-speed), so each hybrid row reads against its SRM
row. "Try the hybrids and see where their best performances realistically are first": no torque floor and no speed
cap are set; only the hard failure limits stay (the winding hot spot through the stator rating, demagnetisation).

  exp:dspm-axial-torque   magnet length 6 | 12 mm x active radii baseline | wide x AWG 24 | 22
                          conditions speed 300 / 600 rpm; score = torque at speed (worst corner)
  exp:dspm-radial-speed   magnet sintered | bonded ferrite x steel mild | M400 x AWG 24 | 22
                          no speed condition; score = the speed the card's model reaches (min of the back-EMF base
                          speed, the steel eddy edge and the steel-loss thermal edge), reported with the torque there

  exp:srm-radial-speed    (Dustin 2026-12-22: "SRM that are speed focused, and see what their best is") the PURE SRM
                          speed campaign on this adapter with fixed_json hybrid False: the same card-level reach
                          (srm_card's valid speed: base speed and the steel validity edges), no magnet, no cap

The stator, rotor and winding are the SRM adapter's own (campaign_srm / campaign_rsrm gates: real winding fit, held
choices from fixed_json design_defaults); the magnet is added in the slots behind the yoke (radial) or the back discs
(axial). Magnet arc = its tangential length at the yoke mean radius (radial) or the coil mean radius (axial), the
rule of the seeded DSPM rows. One card per design (dspm_card: the planar FEM torque map with and without the magnets,
so the SRM reference is the same stator by the same method), at the campaign's single stated supply and ambient
(fixed_json supply_v, ambient_c: the pilots' worst corner, 21.6 V and 40 C).

Model limits (the card's): mean torque over a pitch, ideal bipolar commutation, no current-rise or field-weakening
simulation, steel loss an upper estimate, linear recoil magnets at room-temperature remanence (no thermal derating),
copper only in the rating. A demagnetising design is scored and kept (keep every variant), with its margin negative.
"""
import json
import math
import sys

from motors.custom import campaign_srm as A

NAME, VERSION = 'dspm-purpose', 'srx-6c'
MM = 1e-3
_CACHE = {}
MAGNETS = ('opt-sintered-hexaferrite', 'opt-bonded-hexaferrite-geopolymer', 'opt-fe16n2-sps-bulk')


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def _radial(fixed):
    return (fixed or {}).get('machine') == 'radial'


def _base(fixed):
    if _radial(fixed):
        from motors.custom import campaign_rsrm as CR
        return CR
    return A


def magnet_arc_deg(P, length_mm, radial):
    """the arc a magnet of the stated tangential length takes at the radius the seeded DSPM rows use"""
    if radial:
        from motors.custom import rsrm as RS
        g = RS.geometry(P)
        r = (g['r_sy'] + g['r_so']) / 2
    else:
        from motors.custom import axf_srm as S
        r = S.geometry(P)['rm']
    return math.degrees(length_mm * MM / r), r


def hybrid(fixed):
    return (fixed or {}).get('hybrid', True) is not False


def gates(design, fixed):
    from motors.custom.dspm import magnet_props
    design = A.with_defaults(design, fixed)
    radial = _radial(fixed)
    srm = {k: v for k, v in design.items() if k not in ('magnet', 'magnet_mm')}
    out, der = _base(fixed).gates(srm, fixed)
    if not all(g['ok'] for g in out) or 'params' not in der or not hybrid(fixed):
        return out, der
    mag_ref = design.get('magnet', MAGNETS[0])
    mag, why = magnet_props(None, mag_ref)
    out.append(_gate('magnet material', mag is not None, why or '%s: Br %.3g T, mu_rec %.3g' % (
        mag_ref, mag['br'], mag['mu_r'])))
    if mag is None:
        return out, der
    L = float(design.get('magnet_mm', 6.0))
    P = dict(der['params'])
    arc, r = magnet_arc_deg(P, L, radial)
    slot = 360.0 / int(P.get('stator_teeth', 6)) - float(P['tooth_arc_deg'])
    out.append(_gate('magnet fits the slot', arc < slot, '%.0f mm magnet = %.1f deg at r %.1f mm vs the %.1f deg slot'
                     % (L, arc, r / MM, slot)))
    P.update(magnet_material=mag_ref, magnet_arc_deg=round(arc, 3),
             magnet_arc_basis='srx-6: tangential magnet length %.1f mm at r %.1f mm' % (L, r / MM))
    der.update(params=P, magnet=mag_ref, magnet_mm=L)
    return out, der


class _Mgr:
    def __init__(self, P, radial, bus_v, ambient_c):
        import types
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
        row = types.SimpleNamespace(name='_campaign', params_json=json.dumps(P),
                                    topology='radial-dspm' if radial else 'axial-dspm', motor_kind='doubly-salient-pm',
                                    drive_json=json.dumps({'bus_v': bus_v, 't_ambient_c': ambient_c}))
        self.objectTables = {'MotorDesignDefinition': {'_campaign': row},
                             'MagneticMaterialOption': {r['name']: types.SimpleNamespace(**r)
                                                        for r in SEED_MATERIAL_OPTIONS}}


class _SrmMgr(_Mgr):
    def __init__(self, P, radial, bus_v, ambient_c):
        super().__init__(P, radial, bus_v, ambient_c)
        row = self.objectTables['MotorDesignDefinition']['_campaign']
        row.topology = 'radial-dual-salient' if radial else 'axial-dual-stator'
        row.motor_kind = 'switched-reluctance' if radial else 'axial-flux-reluctance'


def card(der, fixed, numeric=None):
    from motors.custom.dspm import dspm_card
    from motors.custom.axf_srm import srm_card
    radial = _radial(fixed)
    bus, amb = float(fixed.get('supply_v', 21.6)), float(fixed.get('ambient_c', 40.0))
    refine = int((numeric or {}).get('fem_refine', fixed.get('fem_refine', 3)))
    P = dict(der['params'], t_ambient_c=amb)
    key = json.dumps([P, radial, bus, amb, refine, hybrid(fixed)], sort_keys=True)
    if key not in _CACHE:
        if hybrid(fixed):
            _CACHE[key] = dspm_card(_Mgr(P, radial, bus, amb), '_campaign', bus_v=bus, refine=refine)
        else:
            _CACHE[key] = srm_card(_SrmMgr(P, radial, bus, amb), '_campaign', bus_v=bus)  # its own refine, as the SRM pilots
    return _CACHE[key]


def _srm_screen(c, fixed, corner):
    """the pure SRM at the same card level: speed reach (radial) or torque at speed (axial), no floor, no cap"""
    v_rpm = c['valid_speed_max_rps'] * 60.0
    edges = (c.get('checks') or {}).get('validity_edges') or []
    lim = min(edges, key=lambda e: e.get('edge_rps') if e.get('edge_rps') is not None else 1e18) if edges else {}
    if lim and lim.get('edge_rps') is not None and lim['edge_rps'] > c['valid_speed_max_rps'] + 1e-9:
        lim = {}                                       # no steel edge binds: the base speed sets the reach
    common = dict(holding_torque_nm=c['holding_torque_nm'], valid_speed_max_rpm=round(v_rpm, 1),
                  base_speed_rpm=round(c['base_speed_rps'] * 60.0, 1), speed_edge=lim.get('regime', 'base speed'),
                  turns_per_coil=c['turns_per_coil'], rated_current_a=c['rated_current_a'], mass_kg=c['mass_kg'],
                  rotor_inertia_g_cm2=c['rotor_inertia_g_cm2'], curve=c['curve'], gaps=c.get('gaps', []),
                  evidence='simulated')
    if _radial(fixed):
        return dict(ok=True, score=round(v_rpm, 1), margins={}, limits=[common['speed_edge']],
                    torque_at_half_reach_nm=round(torque_at(c, v_rpm / 2), 6),
                    score_basis='the speed the SRM card reaches (rpm), no cap', **common)
    rpm = float(corner.get('speed_rpm', 300.0))
    T = torque_at(c, rpm)
    return dict(ok=True, score=round(T, 6), margins={}, limits=[], torque_at_speed_nm=round(T, 6), speed_rpm=rpm,
                score_basis='torque at speed from the SRM card curve, no floor', **common)


def torque_at(c, rpm):
    """the card's torque-speed curve at a speed (linear between its points); 0 beyond its valid end"""
    rps = rpm / 60.0
    cv = c['curve']
    if rps > cv[-1]['speed_rps'] + 1e-12:
        return 0.0
    for a, b in zip(cv, cv[1:]):
        if a['speed_rps'] <= rps <= b['speed_rps']:
            f = (rps - a['speed_rps']) / (b['speed_rps'] - a['speed_rps']) if b['speed_rps'] > a['speed_rps'] else 0
            return a['torque_nm'] + f * (b['torque_nm'] - a['torque_nm'])
    return cv[0]['torque_nm']


def limited(c, der, design, fixed):
    """srx-6b (Dustin 2026-12-23, "a thorough search ... for both SRM and Hybrid"): the hybrid card under the SAME
    hard limits the pure-SRM drive runs carry. The card's current at each speed (copper + steel filling the MEAN
    rating) is capped at the driver current (fixed driver_i_max_a) and then lowered until the winding HOT SPOT
    (campaign_srm.hot_spot: the same lumped surface + coil / former / half-tooth conduction, the design's potting and
    former) is at or below the family limit; torque is taken in proportion to current, as the card does. The steel
    loss is held at the card's rated-field value (an upper estimate below rated current). Still no current-rise
    simulation: the curve stays an UPPER estimate at speed. Copper loss uses the card's own I^2 R_hot convention."""
    fx = A.fixed_for(fixed)
    P = der['params']
    amb = float(fixed.get('ambient_c', 40.0))
    sc = A._card(P, float(fixed.get('supply_v', 21.6)), amb)
    if sc.get('error'):
        return dict(c, error='hot-spot card: %s' % sc['error'])
    g = A.fmap_geo(P)
    pot, frm = A.stack_of(design)
    t_max = float(sc['t_winding_max_c'])
    R, i_cap = float(c['phase_resistance_ohm_hot']), float(fx['driver_i_max_a'])
    out, binds = [], set()
    for p in c['curve']:
        i_w = float(p.get('current_a') or 0.0)
        if i_w <= 0 or p['torque_nm'] <= 0:
            out.append(dict(p, torque_nm=0.0, current_a=0.0, limited_by='none left'))
            continue
        i, why = i_w, 'card rating'
        if i > i_cap:
            i, why = i_cap, 'driver cap %.1f A' % i_cap
        pfe = float(p.get('eddy_w') or 0.0) + float(p.get('hysteresis_w') or 0.0)

        def hot(x):
            return A.hot_spot(sc, g, P, amb, x * x * R, pfe, pot, frm, design.get('stack', 1))
        hs = hot(i)
        if hs['hot_spot_c'] > t_max:
            if hot(0.0)['hot_spot_c'] > t_max:
                i, why, hs = 0.0, 'hot spot over %.0f C at any current (steel loss alone)' % t_max, hot(0.0)
            else:                                     # bisect: steel loss does not scale with i, so no i^2 shortcut
                lo, hi = 0.0, i
                for _ in range(40):
                    mid = (lo + hi) / 2
                    if hot(mid)['hot_spot_c'] <= t_max:
                        lo = mid
                    else:
                        hi = mid
                i, why = lo, 'hot spot %.0f C' % t_max
                hs = hot(i)
        binds.add(why)
        out.append(dict(p, torque_nm=round(p['torque_nm'] * i / i_w, 6), current_a=round(i, 4),
                        hot_spot_c=hs['hot_spot_c'], limited_by=why))
    return dict(c, curve=out, curve_card=c['curve'], limits_applied=sorted(binds),
                limit_basis='srx-6b: driver cap + winding hot spot (campaign_srm.hot_spot), as the pure-SRM runs')


def screen(design, der, fixed, corner, numeric):
    c = card(der, fixed, numeric)
    if c.get('error'):
        return dict(ok=False, error='card refused: %s' % c['error'])
    if not hybrid(fixed):
        return _srm_screen(c, fixed, corner)
    if fixed.get('drive_sim'):
        return drive_screen(design, der, fixed, corner, numeric)
    c = limited(c, der, A.with_defaults(design, fixed), fixed)
    if c.get('error'):
        return dict(ok=False, error=c['error'])
    dm = c['demag']
    margins = {}
    if dm.get('margin') is not None:
        margins['demagnetisation'] = round(dm['margin'] - 0.1, 4)      # the card's 0.9 Hc rule: < 0 = fails
    v_rpm = c['valid_speed_max_rps'] * 60.0
    edge = min((('back-EMF base speed', c['base_speed_rps']), ('steel eddy edge', c['eddy_edge_rps']),
                ('steel-loss thermal edge', c['thermal_edge_rps'])), key=lambda e: e[1] if e[1] else 1e18)
    common = dict(holding_torque_nm=c['holding_torque_nm'], srm_reference_nm=c['srm_reference']['mean_nm'],
                  hybrid_gain=c['srm_reference']['gain'], valid_speed_max_rpm=round(v_rpm, 1),
                  speed_edge=edge[0], back_emf_v_s_rad=c['back_emf_v_s_rad'], turns_per_coil=c['turns_per_coil'],
                  rated_current_a=c['rated_current_a'], mass_kg=c['mass_kg'], demag=dm,
                  magnet=c['magnet'], curve=c['curve'], gaps=c['gaps'], evidence='simulated')
    common['limits_applied'] = c['limits_applied']
    if _radial(fixed):
        mid = torque_at(c, v_rpm / 2)
        return dict(ok=True, score=round(v_rpm, 1), margins=margins, limits=[edge[0]] + c['limits_applied'],
                    torque_at_half_reach_nm=round(mid, 6), score_basis='the speed the card reaches (rpm), no cap',
                    **common)
    rpm = float(corner.get('speed_rpm', 300.0))
    T = torque_at(c, rpm)
    return dict(ok=True, score=round(T, 6), margins=margins, limits=list(c['limits_applied']),
                torque_at_speed_nm=round(T, 6), speed_rpm=rpm,
                score_basis='torque at speed from the card\'s curve under the driver cap and hot spot, no floor',
                **common)


def machine(der, fixed):
    """the hybrid's FEM inputs as dspm_card builds them: (g, P, magnet, turns, rated current, iron, rating), or an
    error string"""
    from motors.custom import axf_srm as SR
    from motors.custom.dspm import magnet_props
    bus, amb = float(fixed.get('supply_v', 21.6)), float(fixed.get('ambient_c', 40.0))
    P = dict(der['params'], t_ambient_c=amb)
    m = _Mgr(P, _radial(fixed), bus, amb)
    rt = SR.srm_card(m, '_campaign', bus_v=bus, rating_only=True)
    if 'error' in rt:
        return 'stator rating: %s' % rt['error']
    mag, why = magnet_props(m, P['magnet_material'])
    if mag is None:
        return 'magnet: %s' % why
    return rt['geometry'], P, mag, rt['turns'], rt['rated_current_a'], rt['iron'], rt


def flux_table(der, fixed, i_top, spec, refine_=3, solve_fn=None):
    """srx-6c: the FULL-PITCH, MULTI-CURRENT flux map the step-by-step hybrid drive needs (the card solves only
    0, +I, -I). Phase A alone at rotor angles over one rotor pitch (spec map_step_deg) and currents +/- the spec's
    current_fractions x i_top plus 0: psi_A(phi, i) (magnet + coil), the band torque T_A(phi, i), and the
    zero-current machine torque (the cogging, every magnet present). Grid from the campaign row (fixed drive_sim),
    no defaults here. Returns (table, None) or (None, why); the table is plain lists so a caller can store it."""
    from motors.custom import dspm as DS, dspm_axial as AX
    mc = machine(der, fixed)
    if isinstance(mc, str):
        return None, mc
    g, P, mag, N, _, iron, _ = mc
    fn = solve_fn or (DS.solve if _radial(fixed) else AX.solve)
    pitch = 2 * math.pi / g['nr']
    n = int(round(math.degrees(pitch) / float(spec['map_step_deg'])))
    phis = [pitch * k / n for k in range(n)]
    fr = sorted(float(f) for f in spec['current_fractions'])
    currents = [-f * i_top for f in reversed(fr)] + [0.0] + [f * i_top for f in fr]
    psi, tq = [], []
    for ph in phis:
        rp, rt = [], []
        for i in currents:
            r, err = fn(g, P, mag, N, i, ph, iron, refine_)
            if err:
                return None, 'solve at %.1f deg, %.3g A: %s' % (math.degrees(ph), i, err)
            rp.append(r['psi'])
            rt.append(r['torque'])
        psi.append(rp)
        tq.append(rt)
    i0 = currents.index(0.0)
    return dict(phis=phis, currents=currents, psi=psi, torque=tq, t_cog=[row[i0] for row in tq], nr=g['nr'],
                turns=N, i_top_a=i_top, refine=refine_, step_deg=float(spec['map_step_deg']),
                basis='phase A alone (phases superposed, as the card); psi and band torque at every grid point; '
                      'cogging = the zero-current machine torque'), None


def fmap_of(tab):
    """the drive simulation's map from a flux table, with the map's own consistency check: the band torque of
    phase A less the cogging against the co-energy torque d/dphi integral psi di' (the sim's), at the top current"""
    from motors.custom.dspm_drive_sim import PMFluxMap
    fm = PMFluxMap(tab['phis'], tab['currents'], tab['psi'], tab['t_cog'], tab['nr'])
    j = len(tab['currents']) - 1
    i = tab['currents'][j]
    band = [row[j] - c for row, c in zip(tab['torque'], tab['t_cog'])]
    coen = [fm.torque_phase(ph, i) for ph in tab['phis']]
    rms = math.sqrt(sum(b * b for b in band) / len(band)) or 1e-15
    fm.check = dict(at_current_a=i, band_mean_nm=sum(band) / len(band), coenergy_mean_nm=sum(coen) / len(coen),
                    rms_diff_over_rms=math.sqrt(sum((b - c) ** 2 for b, c in zip(band, coen)) / len(band)) / rms,
                    basis='Arkkio / band torque (FEM) vs co-energy torque from the psi map (the sim\'s), phase A')
    return fm


def steel_loss_at(c, rpm):
    """the card's steel-loss estimate at a speed: eddy ~ w^2 and hysteresis ~ w scaled from the card curve's last
    point (the aligned, rated-current field with the magnet bias counted as alternating: an UPPER estimate)"""
    pts = [p for p in c.get('curve_card') or c['curve'] if p['speed_rps'] > 0]
    if not pts:
        return 0.0, 0.0
    q = pts[-1]
    x = rpm / 60.0 / q['speed_rps']
    return float(q.get('eddy_w') or 0.0) * x * x, float(q.get('hysteresis_w') or 0.0) * x


def _pair_ok(fm, a_on, a_off):
    """a bipolar pair the bridge can run: turn-off no later than the next window's turn-on (no overlap of the two
    signs: a_off >= a_on) and both windows at least 1 deg long"""
    ws = fm.windows()
    if ws is None:
        return False
    rise, fall = (math.degrees(x) for x in ws)
    pitch = math.degrees(fm.pitch)
    span = (fall - rise) % pitch                   # the positive window; the negative one is the rest of the pitch
    return a_off >= a_on and min(span, pitch - span) - a_off + a_on >= 1.0


def drive_run(fm, c, der, design, fixed, corner, a_on, a_off):
    """one corner on the step-by-step drive: chop level from the card rating under the driver cap, scaled to the
    copper allowance, then lowered until the winding hot spot (campaign_srm.hot_spot, the steel loss of
    steel_loss_at) is at or below the family limit, as the pure-SRM runs (_corner_run, _hot_spot_derate)"""
    from motors.custom import dspm_drive_sim as DD
    spec = fixed['drive_sim']
    fx = A.fixed_for(fixed)
    P = der['params']
    amb = float(corner.get('ambient_c', fixed.get('ambient_c', 40.0)))
    v = float(corner.get('supply_v', fixed.get('supply_v', 21.6)))
    rpm = float(corner['speed_rpm'])
    sc = A._card(P, v, amb)
    g = A.fmap_geo(P)
    pot, frm = A.stack_of(design)
    t_max = float(sc['t_winding_max_c'])
    R, cap = float(c['phase_resistance_ohm_hot']), float(fx['driver_i_max_a'])
    p_allow = float(c['rated_current_a']) ** 2 * R
    pe, ph = steel_loss_at(c, rpm)

    def sim(i):
        return DD.simulate(fm, R, v, rpm, 3, a_on, a_off, i, dt=float(spec['dt_s']), periods=int(spec['periods']),
                           i_limit=min(1.25 * i, cap), band=float(fx['chop_band_rel']))
    i_ref = min(float(c['rated_current_a']), A.chop_ref_cap(fx))
    r = sim(i_ref)
    for _ in range(3):
        if r.get('ok') is False or r['p_cu_w'] <= p_allow * 1.01:
            break
        i_ref *= math.sqrt(p_allow / r['p_cu_w']) * 0.99
        r = sim(i_ref)
    if r.get('ok') is False:
        return r, i_ref, None, dict(ok=False, why=r.get('error'))

    def hot(rr):
        return A.hot_spot(sc, g, P, amb, rr['p_cu_w'], pe + ph, pot, frm, design.get('stack', 1))
    i0, hs = i_ref, hot(r)
    first, steps = hs['hot_spot_c'], 0
    if hs['hot_spot_c'] > t_max:
        # bracketed bisection on the chop level (steel loss does not fall with current, so an i^2 step-down
        # creeps and can stop above the limit - seen on the radial S1 finalist, 2026-12-24); the low end is a
        # zero-current hot spot (steel alone) checked without a run
        h0 = A.hot_spot(sc, g, P, amb, 0.0, pe + ph, pot, frm, design.get('stack', 1))['hot_spot_c']
        if h0 > t_max:
            r0 = dict(r, T_mean_nm=0.0)
            return r0, 0.0, hot(dict(p_cu_w=0.0)), dict(
                mean_rated_i_a=round(i0, 4), mean_rated_hot_spot_c=first, i_a=0.0, hot_spot_c=h0, derated=True,
                iterations=0, ok=False, why='steel loss alone puts the hot spot over the limit',
                steel_w=dict(eddy=pe, hysteresis=ph))
        lo, hi, best = 0.0, i_ref, None
        for _ in range(int(spec['derate_bisections'])):
            mid = (lo + hi) / 2
            rm = sim(mid)
            hm = hot(rm)
            steps += 1
            if hm['hot_spot_c'] <= t_max:
                lo, best = mid, (rm, mid, hm)
            else:
                hi = mid
        if best is None:
            rm = sim(lo) if lo > 0 else dict(r, T_mean_nm=0.0, p_cu_w=0.0)
            best = (rm, lo, hot(rm))
        r, i_ref, hs = best
    rec = dict(mean_rated_i_a=round(i0, 4), mean_rated_hot_spot_c=first, i_a=round(i_ref, 4),
               hot_spot_c=hs['hot_spot_c'], derated=i_ref < i0 * 0.999, iterations=steps,
               ok=bool(hs['hot_spot_c'] <= t_max), steel_w=dict(eddy=pe, hysteresis=ph))
    return r, i_ref, hs, rec


def drive_screen(design, der, fixed, corner, numeric=None):
    """srx-6c (Dustin 2026-12-23, "yes" to a step-by-step hybrid drive sim; 2026-12-24 "please work on them"):
    the hybrid judged like the pure SRM - torque at the corner speed from the time simulation (dspm_drive_sim) on the
    full-pitch FEM map, under the driver cap and the winding hot spot, with the commutation advances searched per
    corner when fixed angle_search_hybrid is given (campaign_srm.grid_search; else the magnet-flux reference
    windows). Usable torque is 0 past the steel eddy edge (truncated regime), when the inverse lookup leaves the
    solved map, or when the magnet back-EMF exceeds the supply (past the field-weakening edge: not qualified)."""
    design = A.with_defaults(design, fixed)
    if 'speed_rpm' not in corner:
        return dict(ok=False, error='the drive screen needs a corner speed_rpm')
    c = card(der, fixed, numeric)
    if c.get('error'):
        return dict(ok=False, error='card refused: %s' % c['error'])
    c = limited(c, der, design, fixed)
    if c.get('error'):
        return dict(ok=False, error=c['error'])
    spec = fixed['drive_sim']
    i_top = float(spec['current_top_factor']) * min(float(c['rated_current_a']),
                                                     float(A.fixed_for(fixed)['driver_i_max_a']))
    key = ('drive-map', json.dumps([der['params'], _radial(fixed), spec, i_top], sort_keys=True))
    if key not in _CACHE:
        tab, err = flux_table(der, fixed, i_top, spec, int((numeric or {}).get('fem_refine', 3)))
        if err:
            return dict(ok=False, error='flux map refused: %s' % err)
        _CACHE[key] = (tab, fmap_of(tab))
    tab, fm = _CACHE[key]
    rpm = float(corner['speed_rpm'])
    runs = {}

    def run(a, b):
        if (a, b) not in runs:
            runs[(a, b)] = drive_run(fm, c, der, design, fixed, corner, a, b) if _pair_ok(fm, a, b) else None
        return runs[(a, b)]

    def t(k):
        x = runs.get(k)
        return x[0]['T_mean_nm'] if x and x[0].get('ok') is not False and x[3]['ok'] else None
    ang = fixed.get('angle_search_hybrid')
    if ang:
        best = A.grid_search(ang, lambda a, b: (run(a, b), t((a, b)))[1])
    else:
        best = (0.0, 0.0)
        run(*best)
    if runs.get(best) is None or runs[best][0].get('ok') is False:
        return dict(ok=False, error='drive run refused: %s' % ((runs.get(best) or [{}])[0] or {}).get('error'))
    r, i_ref, hs, rec = runs[best]
    limits = list(c['limits_applied'])
    truncated = rpm / 60.0 > float(c['eddy_edge_rps'])
    if truncated:
        limits.append('beyond the steel eddy edge (%.4g rps): TRUNCATED regime - scored 0' % c['eddy_edge_rps'])
    if r['out_of_domain']:
        limits.append('inverse flux lookup left the solved map %d times (max +%.0f %%): not qualified' % (
            r['out_of_domain'], 100 * r['domain_excess_max']))
    if r['emf_over_bus']:
        limits.append('magnet back-EMF above the %.1f V supply in %d samples: past the field-weakening edge, not '
                      'qualified' % (float(corner.get('supply_v', fixed.get('supply_v', 21.6))), r['emf_over_bus']))
    if not rec['ok']:
        limits.append('winding hot spot %.1f C still above the limit after derating%s' % (
            rec['hot_spot_c'], ' (%s)' % rec['why'] if rec.get('why') else ''))
    if rec['derated']:
        limits.append('hot spot: chop level %.3f -> %.3f A' % (rec['mean_rated_i_a'], rec['i_a']))
    usable = r['T_mean_nm'] if not (truncated or r['out_of_domain'] or r['emf_over_bus'] or not rec['ok']) else 0.0
    dm = c['demag']
    margins = {}
    if dm.get('margin') is not None:
        margins['demagnetisation'] = round(dm['margin'] - 0.1, 4)
    tried = [dict(on_advance_deg=k[0], off_advance_deg=k[1], torque_nm=t(k)) for k in sorted(runs)]
    res = dict(ok=True, score=round(usable, 6), usable_torque_nm=round(usable, 6), torque_mean_nm=r['T_mean_nm'],
               speed_rpm=rpm, margins=margins, limits=limits, i_ref_a=i_ref, i_peak_a=r['i_peak_a'],
               copper_loss_w=r['p_cu_w'], hot_spot_c=rec['hot_spot_c'], hot_spot_derate=rec,
               ripple_pp_over_mean=r['ripple_pp_over_mean'], energy_closure_rel=r['energy_closure_rel'],
               periodic=r['periodic'], out_of_domain=r['out_of_domain'], emf_over_bus=r['emf_over_bus'],
               windows_deg=r['windows_deg'], cogging_mean_removed_nm=r['cogging_mean_removed_nm'],
               policy=dict(kind='searched' if ang else 'reference', on_advance_deg=best[0], off_advance_deg=best[1],
                           reference_torque_nm=t((0.0, 0.0)), tried=tried,
                           basis='advances (deg mechanical, + = earlier) from the magnet-flux zero crossings'),
               card_torque_at_speed_nm=round(torque_at(c, rpm), 6), map_check=fm.check,
               map_solved=dict(points=len(tab['phis']) * len(tab['currents']), step_deg=tab['step_deg'],
                               currents_a=[round(x, 4) for x in tab['currents']], refine=tab['refine']),
               turns_per_coil=c['turns_per_coil'], rated_current_a=c['rated_current_a'], mass_kg=c['mass_kg'],
               demag=dm, magnet=c['magnet'], evidence='simulated',
               score_basis='mean torque at the corner speed from the step-by-step hybrid drive (dds-1) on the '
                           'full-pitch FEM map, driver cap + winding hot spot')
    if (numeric or {}).get('timestep_check'):
        from motors.custom import dspm_drive_sim as DD
        R = float(c['phase_resistance_ohm_hot'])
        _, _, conv = DD.converged(fm, R, float(corner.get('supply_v', fixed.get('supply_v', 21.6))), rpm, 3,
                                  best[0], best[1], i_ref, dt=float(spec['dt_s']), periods=int(spec['periods']),
                                  i_limit=min(1.25 * i_ref, float(A.fixed_for(fixed)['driver_i_max_a'])),
                                  band=float(A.fixed_for(fixed)['chop_band_rel']))
        res['timestep'] = conv
        if not conv['converged']:
            res['limits'].append('timestep not converged (%.2g %% torque)' % (100 * conv['torque_rel']))
    return res


def refine(design, der, fixed, corner, numeric):
    return screen(design, der, fixed, corner, dict(numeric or {}, fem_refine=4))


ADAPTER = sys.modules[__name__]
