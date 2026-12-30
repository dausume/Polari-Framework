"""
@module motors.custom.campaign_srm

Axial 6/4 SRM pilot adapter (task 2026-12-15). Campaign exp:srm-6-4-pilot (motors/motor_campaign_seed).

Design choices (role design), everything else fixed:
  radii        baseline 18-34 mm | wide 22.5-42.5 mm (active geometry; the adapter / NEMA face is a SEPARATE mount
               check, never a change of the active radii)
  teeth        A: tooth 32 deg / segment 36 deg (the seeded proportion) | B: tooth 30 deg / segment 32 deg (wider coil
               window, still self-starting: beta_s >= the 30 deg stroke)
  steel        mild-sheet-0.5-radial-normal | m400-50a-0.5-radial-normal (material_recipe; both screening recipes)
  scale        1.0 | 1.25: every machine length x scale (radii, tooth / segment axial, back disc) except the air
               gap, lamination gauge and case wall; arcs unchanged; turns re-fit (review item 10, scope interpreted)
  wire_awg     24 | 22: magnet wire gauge; the winding re-fits the same window (AWG 22: fewer, thicker turns -> lower
               inductance and back-EMF per amp, the cure tried for the 1.25x voltage limit). Absent = the fixed AWG 24.
  former       pla (default, the extreme-budget family) | any coil-former material with a cited conductivity in
               axf_thermal and a cited service limit in motor_families (srm-7). Thermal only; an electrically
               CONDUCTIVE former (aluminium) must be slit and lined, and neither the liner's thermal resistance
               nor the loss induced in the former is modelled: such a design's rating is an UPPER bound (limit note).
  insulation   absent = nominal bought magnet wire | a winding_insulation entry (srm-7): a WIRE COAT changes only
               the wire's outer diameter (fewer turns) and must have a thermal class at or above the winding limit;
               a SPOOL-EMBEDDED entry is bare wire in a spool whose matrix is both former and fill (potting /
               former choices are then set by it), with the turn separation an adjustable, uncited value.
  turns        optional: turns per coil, at most what the window takes (default: the full window). The
               turn-count search (srm_turn_search) sweeps it with the wire gauge.
  stack        1 (default) | n units ganged face to face on one shaft (srm-7). Per-unit results; each unit's
               lumped cooling surface shrinks to its rim plus a 1/n share of the two end faces. Stack torque =
               n x the unit torque. Shaft, bearings and the n drivers are not designed here.
  potting      air (wound, nothing between turns) | epoxy (832C, k 0.3) | alumina-epoxy-31 (k 0.98, pourable)
               (axf_thermal MATERIALS, cited k; thermal only - the magnetic map is shared by the three). A potted coil
               cannot be rewound or repaired: a tradeoff, recorded, not scored.
Family (campaign fixed_json 'family', srm-7): a MotorFamilyDefinition name (motor_families). It sets the hard
winding limit t_winding_max_c and gates the coil-stack materials: every former / potting needs a cited service
limit at or above the family limit, and none may be on the family's forbidden list. No family = the pilot's rule
(PLA former, the fixed t_winding_max_c).
Fixed (campaign fixed_json): 6/4 three-phase double stator, asymmetric half-bridge driver at 24 V and 3 A, load
torque, natural convection h 10, allowable winding 50 C (PLA formers), smooth contact-wound (a 0.2 mm FDM groove does
not resolve AWG 22-24), nominal enamel (labelled). The winding of each geometry is its real fit
(winding_process.fit) - turns are never a free knob.
Conditions: speed 1500 / 3000 rpm, supply 21.6 / 24 V (-10 % sag), ambient 25 / 40 C.

Screen (per design, FEM ~1 min): aligned / unaligned psi(i) up to 1.3 x the rated current (axf_srm, cached), the
card's rating, validity edges, inertia and mass; then at every corner the drive in time (srm_drive_sim) with the
REFERENCE control policy (turn-on 3 deg before pole overlap, turn-off at 35 % of the overlap ramp before alignment,
chopping at the current whose copper loss fills the corner's thermal allowance, capped by the driver), on the
TWO-POSITION map (screening). Refine (finalists, ~3 min): the intermediate-angle FEM map psi(phi, i) at 7 angles x 5
currents, the same run on that map, timestep convergence, iron loss from the waveform.
Reported: usable torque at speed (mean at the worst corner), ripple, current build-up (rise time vs dwell), decay
(the tail past alignment), winding copper loss vs allowance, steel eddy loss and tooth hysteresis W (separately; hysteresis only inside the
grade's open fit domain, else missing), winding hot spot (refine only: lumped surface h A + coil / former / half-tooth
conduction, copper at R(T_hot); a margin, and a limit above t_winding_max_c), inertia and acceleration margin, validity: a speed beyond the eddy
penetration edge is a TRUNCATED regime (no solved successor), scored 0 and named.
"""
import json
import math
import sys

NAME, VERSION = 'srm-6-4', 'srm-7'
MM = 1e-3
RADII = {'baseline': (18.0, 34.0), 'wide': (22.5, 42.5)}
TEETH = {'A': (32.0, 36.0), 'B': (30.0, 32.0)}
SCALES = (1.0, 1.15, 1.25, 1.35, 1.4, 1.5, 1.55, 1.6, 1.7, 1.8, 2.0)       # 1.5 and 2.0: the scaling study (2026-12-17); the pilot sweeps 1.0 / 1.25
WIRE_AWGS = (18, 20, 22, 24)         # 18 and 20 for scaled-up windows (2026-12-17)
SCALED_MM = ('tooth_axial_mm', 'back_disc_mm', 'segment_axial_mm')     # plus the radii (gap / wall / gauge fixed)
NEMA_FACE_MM = {'NEMA 17': 42.3, 'NEMA 23': 56.4, 'NEMA 34': 86.0, 'NEMA 42': 110.0}
BASE = 'axf-srm-6s4r-lam05-mild'
FIXED = dict(bus_v=24.0, driver_i_max_a=3.0, driver_topology='asymmetric-half-bridge', driver_phases=3,
             load_torque_nm=0.010, h_w_m2k=10.0, chop_band_rel=0.05, t_winding_max_c=50.0, wire_awg=24, process='smooth-contact-wound',
             max_case_od_mm=100.0, case_wall_mm=6.0, intended_control='srm-angle-commutation-current-chop')
CONTROLS = ({'radii': 'baseline', 'teeth': 'A', 'steel': 'mild-sheet-0.5-radial-normal', 'potting': 'air',
             'scale': 1.0, 'wire_awg': 24},)
FEM_REFINE = 4
MAP_ANGLES_DEG = (0.0, 7.5, 15.0, 22.5, 30.0, 37.5, 45.0)
MAP_FRACTIONS = (0.2, 0.45, 0.7, 1.0, 1.3)
_CACHE = {}


def _radial(P):
    return (P or {}).get('_topology') == 'radial'


def _geo(P):
    """the geometry the campaign reads (axial key names); a radial design gets campaign_rsrm.view"""
    if _radial(P):
        from motors.custom import campaign_rsrm as CR
        return CR.view(P)
    from motors.custom import axf_srm as S
    return S.geometry(P)


def _flux_fn(P):
    from motors.custom import axf_srm as S, rsrm as RS
    return RS.flux_linkage if _radial(P) else S.flux_linkage


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def _base_params():
    from motors.axial_flux_seed import SEED_AXF_DESIGNS
    return json.loads(next(d for d in SEED_AXF_DESIGNS if d['name'] == BASE)['params_json'])


def with_defaults(design, fixed):
    """srx-6: a narrow campaign holds some design choices at one value: its fixed_json 'design_defaults' fills the
    keys the swept design does not name (a swept key always wins)"""
    return dict((fixed or {}).get('design_defaults') or {}, **(design or {}))


def chop_ref_cap(fx):
    """the highest chop reference the driver can hold: hysteresis chopping lets the current reach i_ref x (1 +
    chop_band_rel), so a reference at the driver cap overshoots it every cycle (srx-6 36 V overshoot probe,
    2026-12-26: peaks 3.17 A at a 3.0 A cap, 36-58 % of samples over). The reference is capped so the band top
    sits at the driver cap."""
    return float(fx['driver_i_max_a']) / (1.0 + float(fx['chop_band_rel']))


def fixed_for(fixed):
    """the adapter's fixed values under the campaign's: a named family sets the hard winding limit"""
    from motors.custom import motor_families as MF
    fx = dict(FIXED, **(fixed or {}))
    fam = MF.family(fx.get('family'))
    if fam:
        fx['t_winding_max_c'] = float(fam['t_winding_max_c'])
    return fx


def stack_of(design):
    """(potting, former) materials of the design's coil stack; a spool-embedded insulation sets both"""
    from motors.custom import winding_insulation as WI
    ent = WI.INSULATIONS.get(design.get('insulation') or '') or {}
    if ent.get('route') == 'spool-embedded':
        return ent['matrix'], ent['matrix']
    return design.get('potting', 'air'), design.get('former')


def awg_of(design, fixed):
    """The design's wire gauge (design choice since srm-6), else the experiment's fixed gauge."""
    return int(design.get('wire_awg', dict(FIXED, **(fixed or {}))['wire_awg']))


def params_for(design, turns, fixed):
    from motors.custom import material_recipe as MR
    P = _base_params()
    k = float(design.get('scale', 1.0))
    ri, ro = (k * r for r in RADII[design['radii']])
    ts, tr = TEETH[design['teeth']]
    rec = MR.recipe(design['steel'])
    # review item 10 (1.25x geometry, scope interpreted): every machine length x k EXCEPT the air gap (set by the
    # build tolerance), the lamination gauge and the case wall; arcs unchanged; the winding re-fits the window
    for key in SCALED_MM:
        P[key] = k * float(P[key])
    P.update(tooth_ri_mm=ri, tooth_ro_mm=ro, tooth_arc_deg=ts, segment_arc_deg=tr, coil_turns=int(turns),
             wire_awg=awg_of(design, fixed), steel_bh=rec['bh'], t_winding_max_c=fixed['t_winding_max_c'],
             h_w_m2k=fixed['h_w_m2k'], stator_d_mm=2 * ro + 2 * fixed['case_wall_mm'],
             steel_lamination_mm=rec['lamination']['gauge_mm'],
             steel_stacking_factor=rec['lamination']['stack_factor'])
    from motors.custom import motor_families as MF
    cons = (MF.family(fixed.get('family')) or {}).get('constraints', {})
    if cons.get('body_density_kg_m3'):                     # a non-PLA family: hub mass at its body material
        P['body_density_kg_m3'] = float(cons['body_density_kg_m3'])
    P.pop('fill', None)
    if rec.get('mu_ri'):
        P['steel_mu_ri'] = rec['mu_ri']
    else:
        P.pop('steel_mu_ri', None)
    return P


def gates(design, fixed):
    from motors.custom import axf_srm as S, material_recipe as MR, winding_process as W
    design = with_defaults(design, fixed)
    fx = fixed_for(fixed)
    out, der = [], {}
    if design.get('radii') not in RADII or design.get('teeth') not in TEETH or \
            design.get('potting', 'air') not in POTTING or float(design.get('scale', 1.0)) not in SCALES or \
            awg_of(design, fixed) not in WIRE_AWGS:
        return [_gate('design', False, 'unknown choice %s' % design)], der
    try:
        ok_st = 1 <= int(design.get('stack', 1)) <= 12 and float(design.get('stack', 1)) == int(design.get('stack', 1))
    except (TypeError, ValueError):
        ok_st = False
    if not ok_st:
        return [_gate('design', False, 'stack must be a whole number of units 1..12, got %r' % design.get('stack'))], der
    sup = S.topology_support(6, 4, 3)
    out.append(_gate('topology', sup is None, sup or 'verified 6/4 three-phase layout (axf_srm.topology_support: the '
                                                     'phase-A teeth align together; coil accounting checked)'))
    ts, tr = TEETH[design['teeth']]
    rules = S.arc_rules(ts, tr, 3, 4)
    bad = [r['rule'] for r in rules if not r['holds']]
    out.append(_gate('arc rules', not bad, 'fail: %s' % bad if bad else 'self-starting, arcs fit the pole pitch'))
    P0 = params_for(design, 1, fx)
    g = S.geometry(P0)
    if g['cw'] <= 0.5 * MM or g['ch'] <= 0:
        out.append(_gate('geometry', False, 'coil side %.2f x %.2f mm' % (g['cw'] / MM, g['ch'] / MM)))
        return out, der
    out.append(_gate('geometry', True, 'coil side %.2f x %.2f mm at the inner radius' % (g['cw'] / MM, g['ch'] / MM)))
    per = 2 * (g['bs'] * g['rm'] + g['depth'])                     # tooth perimeter at the mean radius
    from motors.custom import winding_insulation as WI
    ins = WI.resolve(design.get('insulation'), awg_of(design, fx))
    out.append(_gate('insulation', ins['ok'], ins.get('why') or ins.get('od_basis') or
                     'nominal bought magnet wire (class not stated)'))
    if not ins['ok']:
        return out, der
    wf = W.fit(dict(build_m=g['cw'], traverse_m=g['ch'], former_perimeter_m=per, lead_length_m=0.15),
               fx['process'], {'awg': awg_of(design, fx)}, enamel_od_mm=fx.get('enamel_od_mm'),
               t_hot_c=fx['t_winding_max_c'], od_add_mm=ins['od_add_mm'], od_basis=ins['od_basis'],
               requested_turns=design.get('turns'))
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or
                     '%d turns / coil, %d layers, %s' % (wf['turns'], wf['layers'], wf['wire']['enamel_basis'])))
    if not wf.get('buildable'):
        return out, der
    od = 2 * float(design.get('scale', 1.0)) * RADII[design['radii']][1] + 2 * fx['case_wall_mm']
    face = next((k for k, v in NEMA_FACE_MM.items() if v >= od), None)
    out.append(_gate('mount / clearance', od <= fx['max_case_od_mm'],
                     'case OD %.1f mm vs %.0f mm envelope; adapter class %s (separate from the active geometry)'
                     % (od, fx['max_case_od_mm'], face or 'none fits')))
    rec = MR.recipe(design['steel'])
    q = MR.qualify(rec) if rec else dict(status='not-local', why=['unknown recipe'])
    out.append(_gate('sourcing', q['status'] != 'not-local',
                     '%s (%s)%s' % (rec['availability'] if rec else '?', q['status'],
                                    '; commercial order: not locally reproducible' if rec and
                                    rec['availability'] == 'commercial-order' else '')))
    law, why = MR.region_law(rec, 'axial') if rec else (None, 'no recipe')
    out.append(_gate('material orientation', law is not None, why or 'sheet normal radial: axial and '
                                                                    'circumferential flux run along the sheets'))
    ok_drv = fx['driver_topology'] == 'asymmetric-half-bridge' and fx['driver_phases'] >= 3
    out.append(_gate('controller requirement', ok_drv,
                     'SRM needs unipolar phase current with +V / 0 / -V per phase (asymmetric half-bridge, one per '
                     'phase) and a rotor angle; driver %s x %d phases' % (fx['driver_topology'], fx['driver_phases'])))
    from motors.custom import axf_thermal as TH
    # spool-embedded insulation: the spool's matrix IS the fill between turns and the former (winding_insulation)
    pot = ins.get('potting') or design.get('potting', 'air')
    try:
        k_pot = TH.k_of(pot)
        out.append(_gate('potting', True, '%s (k %.3g W/m K)' % (POTTING.get(pot, pot + ' (the spool matrix)'), k_pot)))
    except TH.Unknown as exc:
        out.append(_gate('potting', False, 'potting conductivity unknown: %s' % exc))
    from motors.custom import motor_families as MF
    frm = ins.get('former') or design.get('former', HOT_SPOT_STACK['former'])
    try:
        out.append(_gate('former', True, '%s (k %.3g W/m K)' % (frm, TH.k_of(frm))))
    except TH.Unknown as exc:
        out.append(_gate('former', False, 'former conductivity unknown: %s' % exc))
    fam = MF.check(fx.get('family'), dict(former=frm, potting=pot), fx['t_winding_max_c'],
                   structural_potting=ins['route'] == 'spool-embedded')
    out += [_gate(x['gate'], x['ok'], x['why']) for x in fam['gates']]
    if ins['route'] == 'wire-coat':
        ok_cls = ins['thermal_class_c'] >= fx['t_winding_max_c']
        out.append(_gate('wire enamel class', ok_cls, '%s: thermal class %g C %s the %g C winding limit' % (
            ins['name'], ins['thermal_class_c'], '>=' if ok_cls else 'is below', fx['t_winding_max_c'])))
    fam['notes'] = list(fam['notes']) + list(ins.get('notes') or [])
    der.update(params=params_for(design, wf['turns'], fx), mount_adapter=face, case_od_mm=od,
               qualification=q, recipe=design['steel'], potting=pot, former=frm, family=fam['family'],
               insulation=dict(ins),
               family_notes=fam['notes'],
               serviceability='rewindable' if pot == 'air' else 'potted: not rewindable')
    return out, der


class _Mgr:
    def __init__(self, P):
        import types
        radial = _radial(P)
        row = types.SimpleNamespace(name='_campaign', params_json=json.dumps(P),
                                    topology='radial-dual-salient' if radial else 'axial-dual-stator',
                                    motor_kind='switched-reluctance' if radial else 'axial-flux-reluctance')
        self.objectTables = {'MotorDesignDefinition': {'_campaign': row}}


def _card(P, bus_v, ambient_c, full=False):
    """the full card once per design (25 C, nominal bus: inertia, mass, inductances, validity edges); each corner
    takes the RATING ONLY at its ambient (no FEM) and keeps the full card's fixed properties"""
    from motors.custom import axf_srm as S
    Q = dict(P, t_ambient_c=float(ambient_c))
    key = json.dumps([Q, bus_v, full], sort_keys=True)
    if key not in _CACHE:
        if full:
            _CACHE[key] = S.srm_card(_Mgr(Q), '_campaign', bus_v=bus_v)
        else:
            base = _card(P, FIXED['bus_v'], 25.0, full=True)
            if base.get('error'):
                return base
            rt = S.srm_card(_Mgr(Q), '_campaign', bus_v=bus_v, rating_only=True)
            if rt.get('error'):
                return rt
            w = rt['winding']
            _CACHE[key] = dict(base, rated_current_a=rt['rated_current_a'],
                               phase_resistance_ohm_hot=w['r_phase_hot_ohm'],
                               allowed_copper_loss_w=rt['rated_current_a'] ** 2 * w['r_phase_hot_ohm'],
                               t_ambient_c=float(ambient_c), bus_v=bus_v)
    return _CACHE[key]


def _psi_table(P, i_top, angles_deg=None, fractions=(0.1, 0.25, 0.45, 0.7, 1.0, 1.3)):
    """psi on a current grid up to i_top (x the fractions) at aligned / unaligned, or at intermediate angles"""
    from materialsScience.engines.bh_curves import CURVES
    g = _geo(P)
    fl = _flux_fn(P)
    bh = P['steel_bh']
    iron = dict(bh=bh, mu_ri=float(P.get('steel_mu_ri') or 1000.0)) if (CURVES.get(bh) or {}).get('kind') == \
        'frohlich' else dict(bh=bh)
    if P.get('steel_stacking_factor'):
        iron['stack'] = float(P['steel_stacking_factor'])
    N = int(P['coil_turns'])
    cur = [0.0] + [f * i_top for f in fractions]
    rows = []
    poss = [None] if angles_deg is None else list(angles_deg)
    for a in (poss if angles_deg is not None else ('aligned', 'unaligned')):
        row = [0.0]
        for i_ in cur[1:]:
            if angles_deg is None:
                r, err = fl(g, N, i_, a == 'aligned', iron, FEM_REFINE)
            else:
                r, err = fl(g, N, i_, True, iron, FEM_REFINE, phi=math.radians(a))
            if err:
                return None, err
            row.append(r['psi'])
        rows.append(row)
    return dict(currents=cur, psi=rows, geometry=g), None


_AT_TABLES = {}


def _shared_psi_table(P, i_top, angles_deg=None, fractions=MAP_FRACTIONS):
    """the flux map of ONE iron geometry reused across windings (opt-in: fixed share_flux_map, the turn-count
    search). The planar solve depends on the winding only through ampere-turns (the coil side is the window; J =
    N i / area) and psi = N x (flux per turn at N i) - exact in this model. A table solved for one winding serves
    another whose top ampere-turns sit within 60..100 % of it; otherwise a new table is solved."""
    Q = {k: v for k, v in P.items() if k not in ('coil_turns', 'wire_awg')}
    gk = json.dumps([_geo(P), Q.get('steel_bh'), Q.get('steel_mu_ri'), Q.get('steel_stacking_factor'),
                     list(angles_deg or ()), list(fractions)], sort_keys=True)
    N = int(P['coil_turns'])
    need = N * float(i_top)
    for at_top, n0, tab in _AT_TABLES.get(gk, []):
        if 0.6 * at_top <= need <= at_top * 1.0001:
            k = N / float(n0)
            return dict(currents=[c / k for c in tab['currents']], psi=[[k * p for p in row] for row in tab['psi']],
                        geometry=tab['geometry'], shared_from_turns=n0), None
    tab, err = _psi_table(P, i_top, angles_deg=angles_deg, fractions=fractions)
    if err:
        return None, err
    _AT_TABLES.setdefault(gk, []).append((need, N, tab))
    return tab, None


def _policy(g):
    """the REFERENCE control policy (same rule for every candidate): on 3 deg before pole overlap, off at 35 % of
    the overlap ramp before alignment"""
    flat = math.degrees(g['br'] - g['bs']) / 2
    ramp = math.degrees(g['bs'])
    return -(flat + ramp) - 3.0, -(flat + 0.35 * ramp)


def _angles_ok(on, off, nr):
    """a commutation pair the drive can run: on after the previous half pitch (no wrap into the last stroke),
    off before alignment, at least 1 deg of dwell"""
    return on > -180.0 / nr + 1e-6 and off <= 0.0 and off - on >= 1.0


def grid_search(spec, value):
    """the angle grid search both machines share (srx-6): from the reference pair (0, 0), coordinate passes (on,
    then off, fixed spec passes), then a pattern search on the grid - the 8 neighbours of the best pair until none
    is better (the one-axis passes miss a ridge that needs both angles to move together; the selftest holds such a
    case). value(a_on, a_off) -> the judged torque, or None for a pair refused or failed. Returns the best pair."""
    adv_on = [float(x) for x in spec['on_advance_deg']]
    adv_off = [float(x) for x in spec['off_advance_deg']]
    memo = {}

    def v(k):
        if k not in memo:
            memo[k] = value(*k)
        return memo[k]

    def better(k, b):
        return v(k) is not None and v(k) > (v(b) if v(b) is not None else -1e18) * (1 + 1e-6)
    best = (0.0, 0.0)
    v(best)
    for _ in range(int(spec.get('passes', 2))):
        moved = False
        for axis in (0, 1):
            for a in (adv_on if axis == 0 else adv_off):
                k = (a, best[1]) if axis == 0 else (best[0], a)
                if better(k, best):
                    best, moved = k, True
        if not moved:
            break
    so, sf = sorted(adv_on), sorted(adv_off)
    while True:
        if best[0] not in so or best[1] not in sf:
            break
        io, jf = so.index(best[0]), sf.index(best[1])
        nb = [(so[io + di], sf[jf + dj]) for di in (-1, 0, 1) for dj in (-1, 0, 1)
              if (di or dj) and 0 <= io + di < len(so) and 0 <= jf + dj < len(sf)]
        top = max(nb, key=lambda k: v(k) if v(k) is not None else -1e18)
        if better(top, best):
            best = top
        else:
            break
    return best


def _angle_search(fmap, card, g, P, design, corner, fixed, fidelity):
    """srx-6 (Dustin 2026-12-23, "start on the code": commutation angles). The turn-on / turn-off angles chosen
    PER CORNER, as a controller's speed table would hold them: a coordinate search over advances from the
    reference policy (_policy), on then off, repeated, then a grid pattern search (grid_search). The grid is the campaign's (fixed angle_search:
    on_advance_deg, off_advance_deg, passes - seed rows, no defaults here). Each pair is judged by its torque AFTER
    the winding hot-spot derate (the same _hot_spot_derate the reference runs take): a longer dwell adds copper
    heat, so a pair that wins at the mean rating can lose at the hot spot (seen on the radial leader at 5400 rpm,
    2026-12-23). Returns (run, i_ref, on, off, policy, (steel loss, hot spot, derate))."""
    spec = fixed['angle_search']
    on0, off0 = _policy(fmap_geo(P))
    seen = {}

    def run(a_on, a_off):
        k = (a_on, a_off)
        if k not in seen:
            on, off = on0 - a_on, off0 - a_off
            if not _angles_ok(on, off, fmap.nr):
                seen[k] = None
            else:
                r, i_ref, on, off = _corner_run(fmap, card, P, corner, fixed, fidelity, on, off)
                rpm = float(corner.get('speed_rpm', 3000.0))
                r, i_ref, sl, hs, dr = _hot_spot_derate(fmap, card, g, P, design, corner, fixed, rpm, on, off, i_ref)
                seen[k] = (r, i_ref, on, off, (sl, hs, dr))
        return seen[k]

    def t(k):
        r = seen.get(k)
        return r[0]['T_mean_nm'] if r and r[4][2]['ok'] else None

    best = grid_search(spec, lambda a, b: (run(a, b), t((a, b)))[1])
    r, i_ref, on, off, thermal = seen[best]
    tried = [dict(on_advance_deg=k[0], off_advance_deg=k[1], torque_nm=t(k),
                  i_a=round(seen[k][1], 4) if seen[k] else None) for k in sorted(seen)]
    return r, i_ref, on, off, dict(kind='searched', on_advance_deg=best[0], off_advance_deg=best[1],
                                   reference=dict(theta_on_deg=round(on0, 2), theta_off_deg=round(off0, 2)),
                                   reference_torque_nm=t((0.0, 0.0)), tried=tried,
                                   basis='per-corner coordinate search over the campaign angle grid, each pair '
                                         'judged after the winding hot-spot derate'), thermal


def _corner_run(fmap, card, P, corner, fixed, fidelity, on=None, off=None):
    from motors.custom import srm_drive_sim as D
    rpm = float(corner.get('speed_rpm', 3000.0))
    v = float(corner.get('supply_v', fixed['bus_v']))
    R = card['phase_resistance_ohm_hot']
    p_allow = card['allowed_copper_loss_w']
    if on is None:
        on, off = _policy(fmap_geo(P))
    i_ref = min(card['rated_current_a'], chop_ref_cap(fixed))
    r = None
    for _ in range(3):                                   # scale the chop level to the thermal allowance
        r = D.simulate(fmap, R, v, rpm, 3, on, off, i_ref, dt=2e-6, periods=4,
                       i_limit=min(1.25 * i_ref, fixed['driver_i_max_a']), band=float(fixed['chop_band_rel']))
        if r['p_cu_w'] <= p_allow * 1.01:
            break
        i_ref *= math.sqrt(p_allow / r['p_cu_w']) * 0.99
    return r, i_ref, on, off


def fmap_geo(P):
    return _geo(P)


#: the as-built coil thermal stack (both winding processes wind on a printed former); potting is the design choice
HOT_SPOT_STACK = dict(potting='air', former='pla', former_wall_mm=0.5)
POTTING = {'air': 'none: wound, air between turns (rewindable)',
           'epoxy': 'MG Chemicals 832C class potting epoxy, k 0.3 (cited in axf_thermal); not rewindable',
           'epoxy-832ht': 'MG Chemicals 832HT high-temperature potting epoxy, k 0.3, service to 225 C, Tg 89 C '
                          '(cited in axf_thermal / motor_families); not rewindable',
           'alumina-epoxy-31': 'alumina-filled epoxy ~31 vol %, k 0.98 (CC BY papers in axf_thermal); pourable, '
                               'vacuum degassing advised; not rewindable'}
ALPHA_CU = 0.00393


def hysteresis_teeth(P, rec, f_e, b_peak, tooth_volume_total):
    """tooth hysteresis W only where the grade has open coefficients AND the point sits inside their fit domain;
    otherwise W is None with the reason (missing / extrapolated / domain-not-stated), never 0. A recipe with no
    credited anneal counts as cut steel (x ANNEAL_FACTOR). The SRM tooth flux is unipolar: a symmetric-loop
    Steinmetz term at B_peak over-states it (conservative). The back disc is separate: back_disc_loss."""
    from materialsScience.engines.steel_losses import hysteresis_domain, hysteresis_w, ANNEAL_FACTOR
    status = hysteresis_domain(P['steel_bh'], f_e, b_peak)
    annealed = 'none' not in str((rec or {}).get('heat_treatment', 'none')).lower()
    out = dict(status=status, f_hz=round(f_e, 3), tooth_b_peak_t=round(b_peak, 4), annealed=annealed,
               back_disc='see steel_loss.back_disc (flux balance)',
               note='symmetric-loop Steinmetz at the unipolar tooth B peak: an over-estimate')
    if status != 'in-fit-domain':
        out.update(teeth_w=None, why='W only inside the open fit domain (%s)' % status)
        return out
    w = hysteresis_w(P['steel_bh'], f_e, [(b_peak, tooth_volume_total)], annealed=annealed)
    out.update(teeth_w=w, anneal_factor=1.0 if annealed else ANNEAL_FACTOR)
    return out


def stack_cooling_factor(card, n):
    """share of ONE unit's lumped cooling surface left when n units are ganged face to face on one shaft: every
    unit keeps its rim, the stack keeps only its two outer end faces (touching faces shed nothing - conservative;
    spacers with air between units are not modelled). The card's area is 2 pi r^2 + 2 pi r L."""
    n = max(int(n or 1), 1)
    if n == 1:
        return 1.0
    r, L = float(card['outer_diameter_mm']) / 2.0, float(card['body_length_mm'])
    return (L + r / n) / (L + r)


def gang_of(design):
    """what the heat model is told about a unit's neighbours: {'faces', 'gap_mm'} for a unit in a SPACED gang (design
    choice 'gang'), else the count of a touching stack (design choice 'stack', 1 = alone)"""
    return design.get('gang') or design.get('stack', 1)


def spaced_h_a(card, gang, h_a_alone, ambient_c, surface_c):
    """one unit's lumped h A (W/K) when `faces` of its two end faces look at a neighbour across an air gap
    (Dustin 2026-12-28: a gang as compact as possible "while accounting for cooling differences" - an end unit has one
    such face, a middle unit two). The card's h is one value over rim and both faces; a facing face keeps only what a
    still-air channel between two warm vertical plates carries (thermal_schematics h_fin_channel_vertical: Bar-Cohen
    & Rohsenow, plate height = the case diameter), never more than the free face. Left out, stated: radiation out of
    the gap (none credited), the shaft crossing the gap, air warmed by the unit below when the shaft is vertical."""
    from thermal_schematics.objects.thermal._data import h_fin_channel_vertical
    r, L = float(card['outer_diameter_mm']) / 2.0 * MM, float(card['body_length_mm']) * MM
    a_rim, a_face = 2 * math.pi * r * L, math.pi * r * r
    h0 = h_a_alone / (a_rim + 2 * a_face)
    k, s = int(gang['faces']), float(gang['gap_mm']) * MM
    h_ch = min(h_fin_channel_vertical(ambient_c, max(surface_c, ambient_c + 0.1), 2 * r, s), h0) if s > 0 else 0.0
    return h0 * (a_rim + (2 - k) * a_face) + k * a_face * h_ch, dict(
        faces=k, gap_mm=float(gang['gap_mm']), h_free_w_m2k=round(h0, 3), h_facing_w_m2k=round(h_ch, 3))


def hot_spot(card, g, P, corner_ambient_c, p_cu_w, p_fe_w, potting='air', former=None, stack_n=1, coils_heated=None):
    """steady winding hot spot = lumped surface rise (the card's own h A, now carrying copper + the KNOWN steel
    loss) + conduction from the coil centre through the coil (homogenised wire in air, cooled on its tooth face
    only), the printed former wall and half the tooth height (axf_thermal formulas and cited k). Copper loss is
    re-scaled to R(T_hot) until it settles (regulated chop current: P ~ R). Conservative: slot faces not cooled.
    coils_heated: the copper loss sits in this many coils only (a rotor held still: one phase carries it all)
    instead of being shared by all of them."""
    from motors.custom import axf_thermal as TH
    t_max = float(card['t_winding_max_c'])
    t_card = float(card.get('t_ambient_c', corner_ambient_c))
    spaced = stack_n if isinstance(stack_n, dict) else None
    hA1 = card['allowed_copper_loss_w'] / max(t_max - t_card, 1e-9)
    hA = hA1 if spaced else hA1 * stack_cooling_factor(card, stack_n)
    gang_note = None
    d = float(card['wire_d_mm']) * MM
    N = int(card['turns_per_coil'])
    phi = N * math.pi * d * d / 4 / (g['cw'] * g['ch'])
    stack = dict(HOT_SPOT_STACK, potting=potting, former=former or HOT_SPOT_STACK['former'])
    kw = TH.k_winding(TH.k_of(stack['potting']), phi)
    kf = TH.k_of(stack['former'])
    ks, _ = TH.steel_k(P)
    ws = g['bs'] * g['rm']
    A_c = 2 * (ws + g['depth']) * g['ch']
    r_int = (g['cw'] / (2 * kw * A_c) + HOT_SPOT_STACK['former_wall_mm'] * MM / (kf * A_c)
             + g['ht'] / (2 * ks * ws * g['depth']))
    n_coils = g.get('n_coils', 2 * g['ns'])             # axial: both stators; radial (campaign_rsrm.view): one ring
    p_fe = p_fe_w or 0.0
    t_hot, p_cu = t_max, p_cu_w
    for _ in range(30):
        p_cu = p_cu_w * (1 + ALPHA_CU * (t_hot - 20.0)) / (1 + ALPHA_CU * (t_max - 20.0))
        if spaced:                                   # the facing faces' h follows the surface temperature
            hA, gang_note = spaced_h_a(card, spaced, hA1, corner_ambient_c,
                                       corner_ambient_c + (p_cu + p_fe) / hA)
        surf = corner_ambient_c + (p_cu + p_fe) / hA
        new = surf + p_cu / (coils_heated or n_coils) * r_int
        if abs(new - t_hot) < 0.01:
            t_hot = new
            break
        t_hot = new
    return dict(status='derived', hot_spot_c=round(t_hot, 2), surface_c=round(surf, 2), limit_c=t_max,
                copper_loss_at_hot_w=round(p_cu, 4), steel_loss_in_w=round(p_fe, 4),
                r_coil_to_tooth_k_w=round(r_int, 3), copper_share=round(phi, 3), k_winding=round(kw, 4),
                stack=stack, h_a_w_k=round(hA, 4), **({'gang': dict(gang_note, share_of_alone=round(hA / hA1, 4))}
                                                       if gang_note else {}),
                basis='lumped surface (card h A) + coil / former / half-tooth conduction per coil (axf_thermal); '
                      'slot faces and radiation not credited')


def back_disc_loss(sl, g, P, rec, f_e, m=3):
    """back-disc steel loss by FLUX BALANCE from the simulated tooth waveform: a phase's tooth flux returns through
    the disc to the opposite-polarity teeth, half each way round, so the disc section (tb x radial depth) carries
    B_disc = k B_tooth with k = (tooth arc width) / (2 tb), and every disc section carries every phase's pulse.
    Eddy: the tooth's per-volume eddy loss x k^2 x m over the disc annulus under the teeth (both discs). Hysteresis:
    one MAJOR loop per electrical period (the section's flux reverses once a period as the phases pass), Steinmetz
    at B_disc peak and the tooth frequency, only inside the grade's open fit domain (else None, not 0). Not added
    (UNDER-estimates, stated): the minor loops of the m pulses, and phase overlap during commutation."""
    from materialsScience.engines.steel_losses import hysteresis_domain, hysteresis_w
    k = g['bs'] * g['rm'] / (2 * g['tb'])
    v_t = g['bs'] * g['rm'] * g['depth'] * g['ht'] * g.get('n_coils', 2 * g['ns'])
    v_d = g['v_return'] if 'v_return' in g else 2 * math.pi * (g['ro'] ** 2 - g['ri'] ** 2) * g['tb']
    b_pk = k * float(sl.get('tooth_b_peak_t') or 0.0)
    eddy = (sl.get('eddy_w') or 0.0) / v_t * k * k * m * v_d if sl.get('status') == 'derived' else None
    f_d = f_e
    status = hysteresis_domain(P['steel_bh'], f_d, b_pk)
    annealed = 'none' not in str((rec or {}).get('heat_treatment', 'none')).lower()
    hyst = hysteresis_w(P['steel_bh'], f_d, [(b_pk, v_d)], annealed=annealed) if status == 'in-fit-domain' else None
    return dict(status='derived' if eddy is not None else 'missing', k_flux=round(k, 4), b_peak_t=round(b_pk, 4),
                f_hz=round(f_d, 3), volume_m3=v_d, eddy_w=eddy, hysteresis_status=status, hysteresis_w=hyst,
                basis='flux balance from the tooth B(t) (half the phase flux each way round the disc); disc annulus '
                      'under the teeth; one major loop per period; minor loops and commutation overlap not added (under)')


def _thermal_pass(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref):
    """one recorded run at chop level i_ref -> tooth eddy + hysteresis -> winding hot spot"""
    from motors.custom import srm_drive_sim as D, material_recipe as MR
    v = float(corner.get('supply_v', fx['bus_v']))
    rr = D.simulate(fmap, card['phase_resistance_ohm_hot'], v, rpm, 3, on, off, i_ref, dt=2e-6, periods=4,
                    i_limit=min(1.25 * i_ref, fx['driver_i_max_a']), band=float(fx['chop_band_rel']), record=True)
    lam = P.get('steel_lamination_mm', 0) * MM
    rho = card['checks']['steel']['resistivity_ohm_m']
    a_t = g['bs'] * g['rm'] * g['depth']
    sl = D.iron_loss_from_waveform(fmap, rr['trace'], card['turns_per_coil'], card['coils_per_phase'], a_t,
                                   a_t * g['ht'], lam, rho, 2 * math.pi / 12, 3)
    hy = hysteresis_teeth(P, MR.recipe(design['steel']), rpm / 60.0 * g['nr'], sl.get('tooth_b_peak_t', 0.0),
                          a_t * g['ht'] * g.get('n_coils', 2 * g['ns']))
    sl['hysteresis'] = hy
    bd = back_disc_loss(sl, g, P, MR.recipe(design['steel']), rpm / 60.0 * g['nr'])
    sl['back_disc'] = bd
    p_fe = ((sl.get('eddy_w') or 0.0) + (hy.get('teeth_w') or 0.0) + (bd.get('eddy_w') or 0.0)
            + (bd.get('hysteresis_w') or 0.0))
    sl['known_total_w'] = p_fe
    sl['complete'] = (sl.get('status') == 'derived' and hy.get('teeth_w') is not None
                      and bd.get('eddy_w') is not None and bd.get('hysteresis_w') is not None)
    pot_, frm_ = stack_of(design)
    hs = hot_spot(card, g, P, float(corner.get('ambient_c', 25.0)), rr['p_cu_w'], p_fe, pot_, frm_,
                  gang_of(design))
    if not sl['complete']:
        hs['note'] = 'steel loss partly missing (teeth %s, back disc %s): the hot spot is a LOWER bound' % (
            hy['status'], bd['hysteresis_status'])
    rr.pop('trace', None)
    return rr, sl, hs


def _hot_spot_solve(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref):
    """opt-in (fixed rate_by_hot_spot; the scaling / gang / turn studies, 2026-12-17): the chop level is SOLVED so
    the winding hot spot sits at the limit, in both directions, bracketed. The step-down loop below assumes loss ~
    i^2 and only ever lowers the level: (a) a voltage-limited phase barely responds to the chop level, so eight
    steps can end ABOVE the limit; (b) a first guess scaled to the lumped copper allowance can sit well below the
    limit and is never raised. Upper bound: the solved flux map (1.3 x the 25 C rating, less the 6 % chop band)
    and the driver. A level whose hot spot still exceeds the limit is never returned as passing."""
    from motors.custom.srm_operating_envelope import _solve_current
    t_max = float(card['t_winding_max_c'])
    t_amb = float(corner.get('ambient_c', 25.0))
    i_cap = min(1.3 * _card(P, fx['bus_v'], 25.0, full=True)['rated_current_a'] / 1.06, chop_ref_cap(fx))
    seen = []

    def at(i):
        rr, sl, hs = _thermal_pass(fmap, card, g, P, design, corner, fx, rpm, on, off, i)
        seen.append((i, rr, sl, hs))
        return max(t_max - t_amb, 1e-9) / max(hs['hot_spot_c'] - t_amb, 1e-9), (rr, i, sl, hs)

    best = _solve_current(at, i_ref, i_cap, tol=1.02, steps=12)
    ok = best is not None
    if not ok:                                   # nothing passed: report the coolest level tried, flagged
        i_b, rr, sl, hs = min(seen, key=lambda x: x[3]['hot_spot_c'])
        best = (rr, i_b, sl, hs)
    rr, i_s, sl, hs = best
    rec = dict(mean_rated_i_a=round(i_ref, 4), mean_rated_hot_spot_c=seen[0][3]['hot_spot_c'], i_a=round(i_s, 4),
               hot_spot_c=hs['hot_spot_c'], derated=i_s < i_ref * 0.999, raised=i_s > i_ref * 1.001,
               iterations=len(seen), ok=bool(ok and hs['hot_spot_c'] <= t_max), basis='hot spot solved (bracketed)')
    return rr, i_s, sl, hs, rec


def _hot_spot_derate(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref):
    """long-term limits are hard: lower the chop level until the winding HOT SPOT (not the mean) is at or below
    t_winding_max_c, then judge torque there. Returns (run, i_ref, steel_loss, hot_spot, derate record)."""
    t_max = float(card['t_winding_max_c'])
    t_amb = float(corner.get('ambient_c', 25.0))
    i0 = i_ref
    if fx.get('rate_by_hot_spot'):
        return _hot_spot_solve(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref)
    rr, sl, hs = _thermal_pass(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref)
    first = hs['hot_spot_c']
    steps = 0
    while hs['hot_spot_c'] > t_max and steps < 8:
        # rise ~ copper loss ~ i^2 (the steel share is small and also falls with i)
        i_ref *= math.sqrt(max(t_max - t_amb, 1e-9) / max(hs['hot_spot_c'] - t_amb, 1e-9)) * 0.998
        rr, sl, hs = _thermal_pass(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref)
        steps += 1
    rec = dict(mean_rated_i_a=round(i0, 4), mean_rated_hot_spot_c=first, i_a=round(i_ref, 4),
               hot_spot_c=hs['hot_spot_c'], derated=i_ref < i0 * 0.999, iterations=steps,
               ok=bool(hs['hot_spot_c'] <= t_max))
    return rr, i_ref, sl, hs, rec


def _evaluate(design, der, fixed, corner, fidelity):
    from motors.custom import srm_drive_sim as D
    fx = fixed_for(fixed)
    P = der['params']
    card = _card(P, float(corner.get('supply_v', fx['bus_v'])), float(corner.get('ambient_c', 25.0)))
    if card.get('error'):
        return dict(ok=False, error='card refused: %s' % card['error'])
    g = fmap_geo(P)
    base = _card(P, fx['bus_v'], 25.0, full=True)
    i_top = base['rated_current_a']
    key = ('map', fidelity, json.dumps(P, sort_keys=True))
    if key not in _CACHE:
        if fidelity == 'screen':
            tab, err = _psi_table(P, i_top)
            if err:
                return dict(ok=False, error='FEM refused: %s' % err)
            _CACHE[key] = D.two_position_map(tab['currents'], tab['psi'][0], tab['psi'][1], g['bs'], g['br'], 4)
        else:
            tab, err = (_shared_psi_table if fx.get('share_flux_map') else _psi_table)(
                P, i_top, angles_deg=MAP_ANGLES_DEG, fractions=MAP_FRACTIONS)
            if err:
                return dict(ok=False, error='FEM map refused: %s' % err)
            _CACHE[key] = D.FluxMap([math.radians(a) for a in MAP_ANGLES_DEG], tab['currents'], tab['psi'], 4,
                                    'fem-map')
    fmap = _CACHE[key]
    rpm = float(corner.get('speed_rpm', 3000.0))
    if fx.get('angle_search'):
        r, i_ref, on, off, pol, thermal = _angle_search(fmap, card, g, P, design, corner, fx, fidelity)
    else:
        r, i_ref, on, off = _corner_run(fmap, card, P, corner, fx, fidelity)
        pol = dict(kind='reference')
        # long-term limits are hard: screen AND refine rate the chop level by the winding hot spot
        r, i_ref, sl_ref, hs_ref, derate = _hot_spot_derate(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref)
        thermal = (sl_ref, hs_ref, derate)
    T_load = float(corner.get('load_torque_nm', fx['load_torque_nm']))
    edges = card['checks']['validity_edges']
    eddy_edge = next((e['edge_rps'] for e in edges if e['regime'].startswith('eddy')), None)
    limits = []
    truncated = eddy_edge is not None and rpm / 60.0 > eddy_edge
    if truncated:
        limits.append('beyond the eddy-penetration edge (%.3g rps < %.0f rps): TRUNCATED regime, no solved '
                      'successor - scored 0' % (eddy_edge, rpm / 60.0))
    if i_ref < min(card['rated_current_a'], chop_ref_cap(fx)) * 0.999 and not (thermal and thermal[2]['derated']):
        limits.append('thermal: chop level reduced to %.3f A to keep copper loss within %.2f W' % (
            i_ref, card['allowed_copper_loss_w']))
    if card['rated_current_a'] > fx['driver_i_max_a']:
        limits.append('driver current cap %.1f A below the thermal rating' % fx['driver_i_max_a'])
    if r['out_of_domain']:
        limits.append('inverse flux lookup left the solved current range %d times (max +%.0f %%): not qualified'
                      % (r['out_of_domain'], 100 * r['domain_excess_max']))
    if r['current_limit_misses']:
        limits.append('current above the limit in %d samples' % r['current_limit_misses'])
    J = card['rotor_inertia_g_cm2'] * 1e-7
    omega = 2 * math.pi * rpm / 60.0
    dwell = math.radians(off - on) / omega
    l_u = card['unaligned_inductance_mh'] * 1e-3
    rise = l_u * i_ref / max(float(corner.get('supply_v', fx['bus_v'])) - card['phase_resistance_ohm_hot'] * i_ref,
                             1e-9)
    usable = r['T_mean_nm'] if not truncated and r['out_of_domain'] == 0 else 0.0
    res = dict(ok=True, score=usable, fidelity=fidelity, map_kind=fmap.kind,
               margins=dict(torque=round(r['T_mean_nm'] / T_load - 1.0, 4)),
               limits=limits, torque_mean_nm=r['T_mean_nm'], usable_torque_nm=usable,
               ripple_pp_over_mean=r['ripple_pp_over_mean'], i_ref_a=i_ref, i_peak_a=r['i_peak_a'],
               policy=dict(pol, theta_on_deg=round(on, 2), theta_off_deg=round(off, 2)),
               current_rise_s=rise, dwell_s=dwell, rise_over_dwell=rise / dwell if dwell > 0 else None,
               copper_loss_w=r['p_cu_w'], allowed_copper_loss_w=card['allowed_copper_loss_w'],
                              inertia_kg_m2=J, accel_margin_rad_s2=(r['T_mean_nm'] - T_load) / J if J else None,
               energy_closure_rel=r['energy_closure_rel'], periodic=r['periodic'], out_of_domain=r['out_of_domain'],
               validity_edges=edges, truncated_regime=truncated, rated_current_a=card['rated_current_a'],
               turns_per_coil=card['turns_per_coil'], phase_r_hot_ohm=card['phase_resistance_ohm_hot'],
               mass_kg=card['mass_kg'], body_length_mm=card.get('body_length_mm'), case_od_mm=der['case_od_mm'], mount_adapter=der['mount_adapter'],
               evidence='simulated', qualification=der['qualification']['status'])
    sl, hs, derate = thermal
    res['steel_loss'] = sl
    res['hot_spot'] = hs
    res['hot_spot_c'] = hs['hot_spot_c']
    res['hot_spot_derate'] = derate
    t_max = float(card['t_winding_max_c'])
    t_amb = float(corner.get('ambient_c', 25.0))
    # a derated chop level sits AT the limit by construction: its cost shows in the torque margin, so the hot-spot
    # margin is reported only as free headroom (not derated) or as a breach (still over after derating)
    if not derate['derated'] or not derate['ok']:
        res['margins']['hot_spot'] = round((t_max - hs['hot_spot_c']) / max(t_max - t_amb, 1e-9), 4)
    if derate['derated']:
        res['limits'].append('hot spot: chop level %.3f -> %.3f A (mean rating put the hot spot at %.1f C, '
                             'limit %.0f C)' % (derate['mean_rated_i_a'], derate['i_a'],
                                                derate['mean_rated_hot_spot_c'], t_max))
    if not derate['ok']:
        res['limits'].append('winding hot spot %.1f C still above the %.0f C limit after derating'
                             % (hs['hot_spot_c'], t_max))
    for n in der.get('family_notes') or []:
        res['limits'].append(n)
    res['family'] = der.get('family')
    n_st = int(design.get('stack', 1) or 1)
    if n_st > 1:                      # ganged units on one shaft: per-unit torque above, the stack's here
        res['stack_n'] = n_st
        res['stack_torque_nm'] = n_st * usable
        res['stack_cooling_factor'] = round(stack_cooling_factor(card, n_st), 4)
        res['limits'].append('gang of %d on one shaft: each unit keeps %.0f %% of its cooling surface (touching '
                             'faces shed nothing); needs %d drivers or one rated %d x the phase current; rotors '
                             'clocked together' % (n_st, 100 * stack_cooling_factor(card, n_st), n_st, n_st))
    if fidelity == 'refine':
        r1, r2, conv = D.converged(fmap, card['phase_resistance_ohm_hot'], float(corner.get('supply_v', fx['bus_v'])),
                                   rpm, 3, on, off, i_ref, dt=2e-6, periods=4,
                                   i_limit=min(1.25 * i_ref, fx['driver_i_max_a']), band=float(fx['chop_band_rel']))
        res['timestep'] = conv
        res['stroke_consistency'] = fmap.stroke_check()
        if not conv['converged']:
            res['limits'].append('timestep not converged (%.2g %% torque)' % (100 * conv['torque_rel']))
        res['map_solved'] = fmap.solved
    return res


def screen(design, der, fixed, corner, numeric):
    design = with_defaults(design, fixed)
    return _evaluate(design, der, fixed, corner, 'screen')


def refine(design, der, fixed, corner, numeric):
    design = with_defaults(design, fixed)
    return _evaluate(design, der, fixed, corner, 'refine')


ADAPTER = sys.modules[__name__]
