"""
@module jig_generation.custom.unit_placement

The unit-placement datum (strategy jig:unit-placement-datum): a flat datum plate with two locating holes per grid
node, so each folded unit drops onto a round pin and a slotted pin (the 3-2-1 pin-and-slot pattern) at a position
that comes from the grid, not from the chain of units (D-msj-4, joining survey §2.3). Own design. MathShape boxes and
cylinders like the other jig generators, named by the hash of the generator version, the knob set and the geometry.

Frame: the grid lies in the xy plane, plate top at z = 0, node (i, j) at (i px, j py) measured from the plate centre
so the grid is centred. The round hole of each node sits at the node; the slot sits at +slot_offset along x, long in
x (it takes up pitch and thermal growth, the round pin fixes x and y).

Checks:
  chain     what the same units would accumulate if each registered on its neighbour: worst case n e and
            root-sum-square sqrt(n) e along the longest straight run of n joints (survey §2.3, [I]). Shown, not scored:
            it is the alternative the grid avoids.
  grid      per unit: hole position tolerance (knob: the machine that drills the plate) + the pin's radial
            clearance in its hole + the thermal mismatch at the farthest node from the centre,
            |alpha_plate - alpha_unit| dT r_max. Must be <= the allowed placement error (the input, default the
            joint-tab-slot slip fit, assumed and stated).
  thermal   unknown when either CTE row is missing: the mismatch is then not bounded. A CTE range takes the worst
            pairing of the bounds.
  moisture  a wood plate or wood units: unknown. The Wood Handbook (ch. 4) says moisture movement exceeds thermal
            expansion unless the wood is very dry; moisture movement is not held.
  slot      the slot's free length >= 2 x (the thermal mismatch over one pitch + the hole tolerance).
Not covered (named): plate flatness, pin wear, unit-to-unit joining loads on the pins, out-of-plane (z) placement.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import UNIT_PLACEMENT, UNIT_PLACEMENT_VERSION
from jig_generation.objects.jig._shared import VERDICTS, loads


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:UNIT-PLACEMENT@' + UNIT_PLACEMENT_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(UNIT_PLACEMENT, **k), 'live JigKnobSet row'
    return dict(UNIT_PLACEMENT), 'seed knob set'


def _worst(vs):
    vs = list(vs)
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def chain_error(n, e):
    """accumulated placement error along n joints of error e each: worst case and root-sum-square (survey §2.3)."""
    return dict(worst_mm=n * e, rss_mm=math.sqrt(n) * e)


def plywood_moisture(manager, species, f90):
    """In-plane moisture movement of a cross-ply plywood from its rotary veneer plies (L-T plane): per 1 % MC, along
    and across the face grain, [low, high] over the longitudinal coefficient's range. Iso-strain plies (Poisson
    coupling ignored, [I]): alpha = (E_L a_L f0 + E_T a_T f90) / (E_L f0 + E_T f90), f90 the cross-ply thickness
    fraction (stated). -> {ok, per_pct_mc [low, high] of the worse direction, along, across, model, sources}."""
    if manager is None:
        return dict(ok=False, error='no manager')
    from materialsScience import material_view as mv
    if not 0.0 < f90 < 1.0:
        return dict(ok=False, error='cross_ply_fraction must be between 0 and 1')
    got, src = {}, []
    for key, prop, d, cond in (('aL', 'moistureExpansion', 'L', 'moisture-6-14'),
                               ('aT', 'moistureExpansion', 'T', 'moisture-6-14'),
                               ('EL', 'youngsModulus', 'L', ''), ('ET', 'youngsModulus', 'T', '')):
        v = mv.value(manager, species, prop, direction=d, condition=cond)
        if not v or v.get('direction') != d or (v.get('condition') or '') != cond:
            return dict(ok=False, error='%s holds no %s:%s%s' % (species, prop, d, ' @' + cond if cond else ''))
        got[key] = (float(v['low']), float(v['high'])) if v.get('low') is not None and 'high' in v else \
            (float(v['value']), float(v['value']))
        src.append('%s %s:%s (%s)' % (species, prop, d, v.get('source', '')))
    EL, ET, aT = got['EL'][0], got['ET'][0], got['aT'][0]

    def a(f0_, f90_, aL):
        return (EL * aL * f0_ + ET * aT * f90_) / (EL * f0_ + ET * f90_)
    along = [a(1 - f90, f90, x) for x in got['aL']]
    across = [a(f90, 1 - f90, x) for x in got['aL']]
    worse = across if max(across) >= max(along) else along
    return dict(ok=True, per_pct_mc=[min(worse), max(worse)], along=along, across=across, sources=src,
                model='iso-strain cross-ply rule of mixtures (Poisson ignored) [I], plies in the L-T plane')


@read_only
def unit_placement(manager=None, units_x=None, units_y=None, pitch_x_mm=None, pitch_y_mm=None, per_joint_error_mm=None,
                   allowed_error_mm=None, unit_material='', datum_material='', delta_T_K=None):
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    from mech.custom.beam_strategy_study import Ledger
    from material_origami.custom.origami_checks import _rows as origami_rows
    from materialsScience import material_view as mv
    nx, ny = int(_num(units_x) or 0), int(_num(units_y) or 1)
    px, py = _num(pitch_x_mm), _num(pitch_y_mm)
    if nx < 1 or ny < 1 or not px or px <= 0:
        return dict(ok=False, error='units_x (>= 1) and pitch_x_mm (positive) are required')
    if ny > 1 and (not py or py <= 0):
        return dict(ok=False, error='pitch_y_mm is required when units_y > 1')
    py = py or px
    k, k_src = _knobs(manager)
    led = Ledger()
    assumed = [n for n, v in (('allowed_error_mm', allowed_error_mm), ('datum_material', datum_material),
                              ('delta_T_K', delta_T_K)) if v in (None, '')]
    dmat = datum_material or k['datum_material']
    dT = _num(delta_T_K)
    if dT is None:
        dT = k['delta_T_K']
    allowed = _num(allowed_error_mm)
    allowed_src = 'input'
    if allowed is None:
        jt = next((r for r in origami_rows(manager, 'OrigamiJointType') if _g(r, 'name') == 'joint-tab-slot'), None)
        allowed = _num(loads(_g(jt, 'geometry_rules_json', '{}'), {}).get('slip_fit_mm')) if jt is not None else None
        allowed_src = 'joint-tab-slot slip_fit_mm (assumed)'
    checks = {}
    # the chain the grid avoids
    e = _num(per_joint_error_mm)
    n = max(nx, ny) - 1
    if e is None:
        checks['chain'] = dict(verdict='passes', shown_only=True, reason='no per-joint error given: nothing compared',
                               joints=n)
    else:
        ce = chain_error(n, e)
        checks['chain'] = dict(verdict='passes', shown_only=True, joints=n, per_joint_mm=e,
                               worst_mm=round(ce['worst_mm'], 3), rss_mm=round(ce['rss_mm'], 3),
                               model='worst case n e, RSS sqrt(n) e along the longest straight run [I]')
    # thermal mismatch at the farthest node
    def cte(ref):
        if not ref:
            return None, 'not given'
        try:
            h = mv.value(manager, ref, 'thermalExpansion') if manager else None
        except KeyError as x:
            return None, str(x)
        if not h or h.get('value') is None:
            return None, '%s holds no thermalExpansion' % ref
        if 'low' in h:                                      # a range: both bounds, the worst pairing is taken below
            return (float(h['low']), float(h['high'])), h.get('basis') or ''
        return (float(h['value']), float(h['value'])), h.get('basis') or ''
    a_d, d_src = cte(dmat)
    a_u, u_src = cte(unit_material)
    r_max = math.hypot((nx - 1) * px / 2.0, (ny - 1) * py / 2.0)
    if a_d is not None and a_u is not None:
        da = max(abs(x - y) for x in a_d for y in a_u)       # worst pairing of the bounds
    if a_d is None or a_u is None:
        checks['thermal'] = dict(verdict='unknown', reason='; '.join(x for x, a in ((d_src, a_d), (u_src, a_u))
                                                                     if a is None), r_max_mm=round(r_max, 1),
                                 delta_T_K=dT)
        th, th_pitch = None, None
    else:
        th = da * dT * r_max
        th_pitch = da * dT * px
        checks['thermal'] = dict(verdict='passes', mismatch_mm=round(th, 4), r_max_mm=round(r_max, 1), delta_T_K=dT,
                                 alpha_datum=list(a_d), alpha_unit=list(a_u), alpha_difference=da,   # [low, high]
                                 sources=[d_src, u_src])
    # wood moves with moisture more than with temperature (Wood Handbook ch. 4). A plywood datum plate: its in-plane
    # movement from its plies (ch. 13 Table 13-5 coefficients, stated cross-ply rule); wood units: not bounded.
    wood = [m for m in (dmat, unit_material) if m and 'wood' in str(_g(mv.resolve(manager, m), 'tags_json', '')
                                                                    if manager else '')]
    mo = None
    if wood:
        checks['moisture'] = dict(verdict='unknown', materials=wood,
                                  reason='Wood Handbook FPL-GTR-282 ch. 4: unless very dry (<= 3-4 %% MC), moisture-'
                                         'driven shrinkage or swelling exceeds thermal expansion, even along the '
                                         'grain; moisture movement of %s is not held, so the placement error is not '
                                         'bounded' % ', '.join(wood))
        if wood == [dmat] and 'plywood' in str(dmat):
            pm = plywood_moisture(manager, k['plate_ply_species'], k['cross_ply_fraction'])
            if pm.get('ok'):
                mo = pm['per_pct_mc'][1] * k['delta_MC_pct'] * r_max            # the worse in-plane direction, high
                checks['moisture'] = dict(verdict='passes', movement_mm=round(mo, 4), r_max_mm=round(r_max, 1),
                                          delta_MC_pct=k['delta_MC_pct'], per_pct_mc=pm['per_pct_mc'],
                                          ply_species=k['plate_ply_species'],
                                          cross_ply_fraction=k['cross_ply_fraction'], model=pm['model'],
                                          valid='6-14 % MC (the Table 13-5 range); units: metal, no moisture movement',
                                          sources=pm['sources'])
            else:
                checks['moisture']['reason'] += '; plies: ' + pm['error']
    # the grid error per unit
    hole_tol, clr = k['hole_position_tol_mm'], k['pin_clearance_mm']
    grid = hole_tol + clr / 2.0 + (th or 0.0) + (mo or 0.0)
    bounded = th is not None and ('moisture' not in checks or mo is not None)
    if allowed is None:
        checks['grid'] = dict(verdict='unknown', reason='no allowed placement error (input, or the joint-tab-slot row)')
    else:
        checks['grid'] = dict(verdict=('passes' if grid <= allowed else 'fails') if bounded else
                              ('fails' if grid > allowed else 'unknown'),
                              per_unit_mm=round(grid, 4), allowed_mm=allowed, allowed_source=allowed_src,
                              parts=dict(hole_position_tol_mm=hole_tol, pin_radial_clearance_mm=clr / 2.0,
                                         thermal_mm=None if th is None else round(th, 4),
                                         moisture_mm=None if mo is None else round(mo, 4)),
                              note='independent of the number of units (the grid does not accumulate)'
                                   + ('' if th is not None else '; thermal not bounded')
                                   + ('' if 'moisture' not in checks or mo is not None else '; moisture not bounded'))
    free = k['slot_length_mm'] - k['pin_dia_mm']
    need = 2.0 * ((th_pitch or 0.0) + hole_tol)
    checks['slot'] = dict(verdict=('passes' if free >= need else 'fails') if th_pitch is not None else
                          ('fails' if free < need else 'unknown'), free_mm=round(free, 3), needed_mm=round(need, 4))
    # geometry
    m, t = k['margin_mm'], k['plate_t_mm']
    X = (nx - 1) * px + k['slot_offset_mm'] + 2 * m
    Y = (ny - 1) * py + 2 * m
    x0, y0 = -(nx - 1) * px / 2.0 - k['slot_offset_mm'] / 2.0, -(ny - 1) * py / 2.0
    hd = k['pin_dia_mm'] + k['pin_clearance_mm']
    nodes = [(round(x0 + i * px, 4), round(y0 + j * py, 4)) for j in range(ny) for i in range(nx)]
    plate = [([round(-X / 2, 4), round(-Y / 2, 4), -t], [round(X / 2, 4), round(Y / 2, 4), 0.0])]
    so, sl = k['slot_offset_mm'], k['slot_length_mm']
    tools = []
    for (x, y) in nodes:
        tools.append(dict(kind='cylinder', r=round(hd / 2, 4), h=t + 2, origin=[x, y, -t - 1], axis=[0, 0, 1]))
        tools.append(dict(kind='box', size=[round(sl, 4), round(hd, 4), t + 2],
                          origin=[round(x + so - sl / 2, 4), round(y - hd / 2, 4), -t - 1]))
    geo = dict(plate=plate, nodes=nodes, hd=hd, so=so, sl=sl)
    hs = sha(dict(v=UNIT_PLACEMENT_VERSION, k=k, geo=geo))[:12]
    parts = dict(datum_plate=dict(spec=dict(kind='cut', base=dict(kind='csg', rows=_rows('up-plate-%s' % hs, plate),
                                                                 shape_ref='up-plate-%s' % hs), tool=_fuse(tools)),
                                  quantity=1, material=dmat),
                 pins=dict(spec=dict(kind='cylinder', r=k['pin_dia_mm'] / 2.0, h=k['pin_length_mm']),
                           quantity=2 * len(nodes), bought='dowel pin %g mm (ISO 2338 or 8734); one round, one in the '
                                                           'slot per unit' % k['pin_dia_mm']))
    verdict = _worst(c['verdict'] for c in checks.values())
    return dict(ok=True, design='jig:%s' % hs, strategy='jig:unit-placement-datum',
                knob_set='knobs:UNIT-PLACEMENT@' + UNIT_PLACEMENT_VERSION, knob_source=k_src,
                generator_version=UNIT_PLACEMENT_VERSION, parts=parts, assumed_defaults=assumed,
                design_json=dict(plate_mm=[round(X, 1), round(Y, 1), t], nodes=len(nodes), node_xy_mm=nodes,
                                 hole_dia_mm=hd, slot_mm=[sl, hd], slot_offset_mm=so),
                routes=dict(hand=dict(route='drop each unit onto its pin and slot', verdict='passes'),
                            machine=dict(route='gantry placement onto the same pins (not designed)', verdict='unknown',
                                         why='gantry not designed; the node positions are the targets')),
                checks=checks, verdict=verdict, grade=led.grade(), ledger=led.gaps(),
                not_covered=['plate flatness', 'pin wear', 'joining loads on the pins', 'out-of-plane placement'])
