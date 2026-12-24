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

NAME, VERSION = 'dspm-purpose', 'srx-6b'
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


def refine(design, der, fixed, corner, numeric):
    return screen(design, der, fixed, corner, dict(numeric or {}, fem_refine=4))


ADAPTER = sys.modules[__name__]
