"""
@module motors.custom.clock_build

Arc cjg: the hand-buildable clocks as complete assemblies with their jigs and fixtures, the feasibility of building
them by hand (one person, or an assembly microfactory), and how long they run on one cell through the no-microcontroller
drive. It composes rows and analyses that already exist and adds only the composition:

  train        gears.custom.gear_kinematics.solve_train on the printable trains (motors.clock_build_data): the
               seconds arbor at 1 rpm, the minute at 1/60, the hour at 1/720, checked against time
  layout       arbor positions from the solved centre distances (m (z1 + z2) / 2 + shifts), searched over angles so
               every wheel clears every arbor it does not mesh with (same-plane tip circles, foreign arbors); the plate
               outline, pillar and drill-jig hole positions follow
  drivability  each hand's gravity imbalance m g r_cg (mass from its shape x the cited PLA density) back through the
               solved ratios and the spur efficiency prior's LOW end, against the motor's largest stepping torque at
               its worst campaign corner (campaign_lavet.screen, re-run here)
  motor        the campaign pick's gates and its eight corners (campaign_lavet), wire length, winding time where a
               rate is stated
  power        clock_power.battery_life on the pick's coil through its drive row, at both crystal pulse options
  life         part life (fatigue) for the parts that have rows (campaign_lavet.part_life); printed PLA parts are a
               named gap (the PLA rows hold no creep modulus or fatigue data: shelf_checks.creep_line is 'invalid')
  steps        the tree and steps, every jig fit / remove paired around the step it aligns; hands per step against two
  feasibility  per actor: the machines each process needs that the actor lacks, and the route that closes it
  rows         RoutingDefinition per unit + RoutingOperation / MechAssemblyOperation per step (the shelf / swa form),
               tool_refs naming the jig strategy and the machine class

@consumers the motors-clock-build analysis, motors.clock_build_selftest
"""
import itertools
import json
import math

from motors import clock_build_data as D

G = 9.80665
PLA_DENSITY = 1230.0
PLA_DENSITY_BASIS = ('cited: mech.custom.material_printing, pla density 1230 kg/m3 (eSun PLA+ technical data sheet, '
                     'GB/T 1033)')
ARBOR_D_MM = 1.5
CLEAR_MM = 1.0
CLEAR_BASIS = 'knob: 1 mm running clearance between a tip circle and a foreign part (about 5 x the FDM band)'
SPUR_ETA_LOW = 0.96
SPUR_ETA_BASIS = ('prior: the spur GearTypeDefinition band 0.96-0.99, LOW end; no printed-gear mesh efficiency is '
                  'cited, and pivot friction in printed plate holes is not modelled (a named gap)')


# ---- managers -------------------------------------------------------------------------------------------------------

def _ns(rows):
    import types
    return {r['name']: types.SimpleNamespace(**r) for r in rows}


def gear_manager():
    import types
    from gears.gear_seed import SEED_GEAR_TYPES
    return types.SimpleNamespace(objectTables={
        'GearTypeDefinition': _ns(SEED_GEAR_TYPES), 'GearTrainDefinition': _ns(D.SEED_TRAINS),
        'GearDefinition': _ns(D.SEED_GEARS), 'GearMeshDefinition': _ns(D.SEED_MESHES),
        'ShaftNodeDefinition': _ns(D.SEED_SHAFTS)})


# ---- train ----------------------------------------------------------------------------------------------------------

def trains():
    from gears.custom.gear_kinematics import solve_train
    mgr = gear_manager()
    mv = solve_train(mgr, D.LT)
    mw = solve_train(mgr, D.MW, input_speed_rpm=None)
    out = dict(ok=bool(mv.get('ok', True)) and bool(mw.get('ok', True)), movement=mv, motion=mw)
    sp = {s['shaft']: s for s in (mv.get('shafts') or [])} if isinstance(mv.get('shafts'), list) else \
        (mv.get('shafts') or {})
    out['shaft_rpm'] = {k: (v.get('speedRpm') if isinstance(v, dict) else None) for k, v in sp.items()}
    return out


def _speeds(res):
    sh = res.get('shafts') or res.get('shaftResults') or {}
    if isinstance(sh, list):
        return {s.get('shaft'): abs(float(s.get('speedRpm', 0.0))) for s in sh}
    return {k: abs(float(v.get('speedRpm', 0.0))) for k, v in sh.items()}


def timekeeping(tr):
    """the solved speeds against true time: 1 rpm seconds, 1/60 minute, 1/720 hour (12 h per turn)"""
    mv, mw = _speeds(tr['movement']), _speeds(tr['motion'])
    want = {'h1-second': 1.0, 'h1-minute': 1.0 / 60.0}
    checks = []
    for s, w in want.items():
        got = mv.get(s)
        checks.append(dict(check='%s turns at %.6g rpm' % (s, w), ok=got is not None and abs(got - w) < 1e-12 * max(w, 1),
                           got=got))
    ratio_mw = (mw.get('h1-cannon') or 0) / (mw.get('h1-hour') or 1e-300)
    checks.append(dict(check='motion work 12:1 (hour hand once in 12 h)', ok=abs(ratio_mw - 12.0) < 1e-9,
                       got=ratio_mw))
    return checks


# ---- layout ---------------------------------------------------------------------------------------------------------

def _g(name):
    return next(g for g in D.SEED_GEARS if g['name'] == name)


def tip_r(name):
    g = _g(name)
    x = D.SHIFTS.get(name, 0.0)
    return g['module_mm'] * (g['teeth'] / 2.0 + 1.0 + x)


def pitch_r(name):
    g = _g(name)
    return g['module_mm'] * g['teeth'] / 2.0


def centre_distance(a, b):
    """m (z1 + z2) / 2 + m (x1 + x2) (the shifts here sum to zero per pair, so this is the plain value)"""
    ga, gb = _g(a), _g(b)
    return ga['module_mm'] * (ga['teeth'] + gb['teeth']) / 2.0 + ga['module_mm'] * (
        D.SHIFTS.get(a, 0.0) + D.SHIFTS.get(b, 0.0))


#: the movement as (arbor, [(gear, plane)]); mesh k is in plane k
ARBORS = [('h1-rotor', [('h1-rotor-pinion', 0)]),
          ('h1-arbor-a', [('h1-wheel-a', 0), ('h1-pinion-a', 1)]),
          ('h1-second', [('h1-second-wheel', 1), ('h1-second-pinion', 2)]),
          ('h1-arbor-b', [('h1-wheel-b', 2), ('h1-pinion-b', 3)]),
          ('h1-minute', [('h1-minute-wheel', 3)])]
CHAIN = [('h1-rotor', 'h1-arbor-a', 'h1-rotor-pinion', 'h1-wheel-a'),
         ('h1-arbor-a', 'h1-second', 'h1-pinion-a', 'h1-second-wheel'),
         ('h1-second', 'h1-arbor-b', 'h1-second-pinion', 'h1-wheel-b'),
         ('h1-arbor-b', 'h1-minute', 'h1-pinion-b', 'h1-minute-wheel')]


def _clears(pos):
    """every gear clears every arbor it is not on, and every same-plane gear it does not mesh with"""
    gears = [(arb, g, pl) for arb, gl in ARBORS for g, pl in gl]
    meshing = {frozenset((c[2], c[3])) for c in CHAIN}
    worst = None
    for arb, g, pl in gears:
        for other in pos:
            if other == arb:
                continue
            d = math.dist(pos[arb], pos[other])
            m = d - (tip_r(g) + ARBOR_D_MM / 2 + CLEAR_MM)
            worst = m if worst is None else min(worst, m)
            if m < 0:
                return False, worst, '%s (tip r %.1f) hits the %s arbor' % (g, tip_r(g), other)
    for (a1, g1, p1), (a2, g2, p2) in itertools.combinations(gears, 2):
        if a1 == a2 or p1 != p2 or frozenset((g1, g2)) in meshing:
            continue
        d = math.dist(pos[a1], pos[a2])
        m = d - (tip_r(g1) + tip_r(g2) + CLEAR_MM)
        worst = min(worst, m)
        if m < 0:
            return False, worst, '%s and %s overlap in plane %d' % (g1, g2, p1)
    return True, worst, ''


def layout(step_deg=15):
    """arbor positions: rotor at the origin, each next arbor at its centre distance and a searched angle; the
    smallest bounding box whose layout clears; the minute arbor becomes the dial centre"""
    best = None
    angles = [math.radians(a) for a in range(0, 360, step_deg)]
    for combo in itertools.product(angles, repeat=len(CHAIN)):
        pos = {'h1-rotor': (0.0, 0.0)}
        for (a, b, ga, gb), th in zip(CHAIN, combo):
            cd = centre_distance(ga, gb)
            pos[b] = (pos[a][0] + cd * math.cos(th), pos[a][1] + cd * math.sin(th))
        ok, worst, _ = _clears(pos)
        if not ok:
            continue
        ext = [(p[0] - r, p[1] - r, p[0] + r, p[1] + r) for arb, gl in ARBORS for g, _pl in gl
               for p, r in ((pos[arb], tip_r(g)),)]
        x0, y0 = min(e[0] for e in ext), min(e[1] for e in ext)
        x1, y1 = max(e[2] for e in ext), max(e[3] for e in ext)
        area = (x1 - x0) * (y1 - y0)
        if best is None or area < best[0] - 1e-9:
            best = (area, pos, (x0, y0, x1, y1), worst)
    if best is None:
        return dict(ok=False, refusal='no angle set clears every wheel at %d-degree steps' % step_deg)
    area, pos, (x0, y0, x1, y1), worst = best
    cx, cy = pos['h1-minute']
    rel = {k: (round(v[0] - cx, 3), round(v[1] - cy, 3)) for k, v in pos.items()}
    margin = 6.0
    plate = dict(x0=round(x0 - cx - margin, 2), y0=round(y0 - cy - margin, 2), x1=round(x1 - cx + margin, 2),
                 y1=round(y1 - cy + margin, 2))
    inset = 4.0
    pillars = [(plate['x0'] + inset, plate['y0'] + inset), (plate['x1'] - inset, plate['y0'] + inset),
               (plate['x0'] + inset, plate['y1'] - inset), (plate['x1'] - inset, plate['y1'] - inset)]
    stud = None
    cd_mw = centre_distance('h1-cannon-pinion', 'h1-motion-wheel')
    for a in range(0, 360, step_deg):
        p = (cd_mw * math.cos(math.radians(a)), cd_mw * math.sin(math.radians(a)))
        if all(math.dist(p, q) > tip_r('h1-motion-wheel') + ARBOR_D_MM / 2 + CLEAR_MM for k, q in rel.items()
               if k != 'h1-minute'):
            stud = (round(p[0], 3), round(p[1], 3))
            break
    return dict(ok=True, arbor_xy_mm=rel, origin='the minute arbor (dial centre)', plate_mm=plate,
                plate_size_mm=(round(plate['x1'] - plate['x0'], 1), round(plate['y1'] - plate['y0'], 1)),
                pillar_xy_mm=[(round(a, 2), round(b, 2)) for a, b in pillars], motion_stud_xy_mm=stud,
                worst_clearance_mm=round(worst, 3), clearance_basis=CLEAR_BASIS,
                centre_distances_mm={'%s-%s' % (c[2], c[3]): centre_distance(c[2], c[3]) for c in CHAIN})


# ---- hands ----------------------------------------------------------------------------------------------------------

def hand_facts(part):
    s = part['shape']
    L, t, w, th = s['length_mm'], s['tail_mm'], s['width_mm'], s['thickness_mm']
    mass = w * th * (L + t) * 1e-9 * PLA_DENSITY
    r_cg = (L * L - t * t) / (2.0 * (L + t))
    return dict(mass_kg=mass, r_cg_mm=r_cg, imbalance_nm=mass * G * r_cg * 1e-3)


def drivability(parts, t_motor_nm, counterweighted=('seconds-hand',)):
    by = {p['name']: p for p in parts}
    eta = SPUR_ETA_LOW
    rows = []
    # (hand, ratio from the rotor, meshes between)
    path = {'seconds-hand': (30.0, 2), 'minute-hand': (1800.0, 4), 'hour-hand': (1800.0 * 12.0, 6)}
    total = 0.0
    for h, (ratio, meshes) in path.items():
        if h not in by:
            continue
        f = hand_facts(by[h])
        imb = f['imbalance_nm']
        if h in counterweighted:
            imb_bal = 0.0
            cw = dict(counterweight_mass_kg=f['mass_kg'] * f['r_cg_mm'] / by['seconds-counterweight']['shape']['r_mm'],
                      r_mm=by['seconds-counterweight']['shape']['r_mm'])
        else:
            imb_bal, cw = imb, None
        at_rotor = imb_bal / ratio / eta ** meshes
        at_rotor_bare = imb / ratio / eta ** meshes
        total += at_rotor
        rows.append(dict(hand=h, mass_g=round(f['mass_kg'] * 1e3, 4), r_cg_mm=round(f['r_cg_mm'], 2),
                         imbalance_nm=imb, ratio=ratio, meshes=meshes, at_rotor_nm=at_rotor,
                         at_rotor_without_counterweight_nm=at_rotor_bare, counterweight=cw))
    return dict(hands=rows, total_at_rotor_nm=total, motor_max_nm=t_motor_nm,
                margin=(t_motor_nm / total - 1.0) if total > 0 else None,
                ok=t_motor_nm > total, eta=eta, eta_basis=SPUR_ETA_BASIS, density_basis=PLA_DENSITY_BASIS,
                not_covered=['pivot friction of steel arbors in printed holes', 'printed tooth friction',
                             'oil (none: printed pivots run dry)'])


# ---- motor, power, life -------------------------------------------------------------------------------------------

def lavet_motor(pick=None):
    from motors.custom import campaign_lavet as L
    pick = pick or D.LAVET_PICK
    d = dict(pick['design'])
    g, der = L.gates(d, {})
    out = dict(design=d, gates=g, gates_ok=all(x['ok'] for x in g), name=pick['name'], why=pick['why'])
    if not out['gates_ok']:
        return out
    corners = []
    for v in (3.0, 3.4):
        for amb in (20.0, 40.0):
            for load in (5e-8, 1e-6):
                r = L.screen(d, der, {}, dict(supply_v=v, ambient_c=amb, load_torque_nm=load), None)
                corners.append(dict(corner=dict(supply_v=v, ambient_c=amb, load_torque_nm=load),
                                    steps=r['steps_taken'], max_load_nm=r['max_load_torque_nm'],
                                    life_years=r.get('life_years'), energy_from_cell_j=r.get(
                                        'energy_per_step_from_cell_j'), coil_v=r.get('coil_v')))
    wf = der['winding']
    perim = 4 * (math.sqrt(float(der['params']['overlap_area_m2'])) + 2 * 0.6e-3)
    mean_turn = perim + 4 * wf['build_used_m']
    out.update(corners=corners, all_step=all(c['steps'] == 4 for c in corners),
               worst_max_load_nm=min(c['max_load_nm'] for c in corners), turns=wf['turns'],
               r20_ohm=wf['r_20c_ohm'], wire_length_m=round(wf['turns'] * mean_turn, 2),
               wire_length_basis='derived: turns x mean turn (the square former perimeter + 4 x the build used, the '
                                 'centre of the winding; the leads add the fixed lead length)',
               coil_outer_mm=der['coil_outer_mm'])
    return out


def winding_time(turns, jig=D.JIG_WIND):
    t = jig['time']
    return dict(hand_min=round(turns / (t['turns_per_crank'] * t['crank_rpm_hand']), 1),
                machine_min=round(turns / t['winder_rpm_machine'], 1), basis=t['basis'])


def power(motor, cell='cell:er14505-bobbin'):
    from motors.custom import clock_power as CP
    out = {}
    for pm in (15.625, 7.8125):
        r = CP.battery_life(None, cell, motor['design']['driver'], motor['r20_ohm'], pulse_ms=pm)
        out['%g ms' % pm] = dict(life_years={k: c['life_years'] for k, c in r['corners'].items()},
                                 mean_current_ua={k: c['mean_current_ua'] for k, c in r['corners'].items()},
                                 worst_years=r['worst_life_years'], gates_ok=r['all_gates_pass'], bound=r['bound'],
                                 validated=(pm == 15.625 and 'pulse length not validated (quasi-static)') or
                                 'pulse length not validated; a jumper option on the drive (Q9)')
    return out


def part_lives(parts):
    from motors.custom import campaign_lavet as L
    out = []
    for p in parts:
        if p.get('life'):
            r = L.part_life(p['life']['part'], p['material'], p['life']['years'])
            out.append(dict(part=p['name'], material=p['material'], fatigue_sf=r.get('fatigueSafetyFactor'),
                            required=r.get('requiredSafetyFactor'), passes=r.get('passes')))
        elif p['material'] == 'pla':
            out.append(dict(part=p['name'], material='pla', passes=None,
                            gap='printed PLA: the material rows hold no creep modulus and no fatigue data '
                                '(shelf_checks.creep_line reads "invalid"), so sustained-load life is unproven'))
    return out


# ---- steps, jigs, feasibility --------------------------------------------------------------------------------------

def step_checks(steps, jigs, units):
    ids = {j['id'] for j in jigs}
    unit_ids = {u[0] for u in units}
    out = []
    open_jigs = {}
    for i, s in enumerate(steps):
        if s['unit'] not in unit_ids:
            out.append(dict(check='step %d names a known unit' % (i + 1), ok=False, why=s['unit']))
        if s['fixture'] and s['fixture'] not in ids:
            out.append(dict(check='step %d names a known jig' % (i + 1), ok=False, why=s['fixture']))
        if s['kind'] == 'jig-fit':
            open_jigs[s['fixture']] = i
        elif s['kind'] == 'jig-remove':
            if s['fixture'] not in open_jigs:
                out.append(dict(check='step %d removes a jig that was fitted' % (i + 1), ok=False, why=s['fixture']))
            open_jigs.pop(s['fixture'], None)
        if s['hands'] > 2:
            out.append(dict(check='step %d: one person (two hands)' % (i + 1), ok=False, why=s['hands']))
    out.append(dict(check='every fitted jig is removed (one fit step before and one remove step after)',
                    ok=not open_jigs, why=sorted(open_jigs)))
    for j in jigs:
        out.append(dict(check='jig %s has a hand route, a machine route and a mount' % j['id'],
                        ok=bool(j['hand'] and j['machine'] and j['mount'])))
    used = {s['fixture'] for s in steps if s['fixture']}
    out.append(dict(check='every jig is used by a step', ok=used >= ids, why=sorted(ids - used)))
    return out


def feasibility(steps, parts, actors=None, machines=None):
    """per actor: the machines a step or a made part needs that the actor lacks (each a route), skills, hands;
    actors / machines default to the clock builds' (srx-7 passes the motor builds')"""
    actors, machines = actors or D.ACTORS, machines or D.MACHINES
    out = {}
    for actor, a in actors.items():
        missing = {}
        for s in steps:
            m = s['machine']
            if m and m not in a['has']:
                missing.setdefault(m, []).append(s['title'])
        for p in parts:
            if p['route'] == 'made' and p['machine'] and p['machine'] not in a['has']:
                missing.setdefault(p['machine'], []).append('make ' + p['name'])
        routes = []
        for m, what in missing.items():
            routes.append(dict(machine=m, machine_is=machines.get(m, m), needed_for=sorted(set(what)),
                               closes_by=['use a shared %s (a makerspace, pottery studio or the microfactory)' % m,
                                          'buy the part it makes where one is sold'] if m == 'kiln-cone-10' else
                               ['use a shared %s' % m]))
        skills = sorted({s['skill'] for s in steps if s['skill'] != 'basic'})
        jig_steps = sum(1 for s in steps if s['kind'] in ('jig-fit', 'jig-remove'))
        out[actor] = dict(display=a['display'], basis=a['basis'], verdict='viable-now' if not missing else
                          'viable-after-steps', missing_machines=routes, skills=skills,
                          two_hand_steps=sum(1 for s in steps if s['hands'] == 2), steps=len(steps),
                          jig_steps=jig_steps, time='not cited: no step time row exists; the winding time derives '
                                                     'from the stated winder rate')
    return out


def bom(parts, motor=None):
    rows = []
    for p in parts:
        r = dict(part=p['name'], display=p['display'], route=p['route'], qty=p['qty'], material=p['material'],
                 process=p['process'], machine=p['machine'])
        if p['name'] == 'magnet-wire' and motor:
            r['length_m'] = motor.get('wire_length_m')
        rows.append(r)
    return rows


# ---- rows -------------------------------------------------------------------------------------------------------------

def _hash(x):
    import hashlib
    return hashlib.sha1(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:10]


def write_rows(manager, build, units, steps, prefix='clock-build', prov=None, arc='cjg',
               orientation='back plate down'):
    from composition.routing_basis import RoutingDefinition, RoutingOperation
    from mech.custom.part_route import _put_row
    from mech.mech_route_basis import MechAssemblyOperation
    from mech.custom.assembly_steps import routing_name
    asm = '%s:%s' % (prefix, build)
    prov = prov or D.PROV
    h = {u[0]: _hash([u, [s for s in steps if s['unit'] == u[0]]]) for u in units}
    rn = {u[0]: routing_name(asm, u[0], h[u[0]]) for u in units}
    for uid, kind, parent, bodies, base in units:
        _put_row(manager, RoutingDefinition, dict(
            name=rn[uid], display_name='Assembly steps of %s / %s' % (asm, uid), variant_ref=asm, per_unit='assembly',
            is_prior=True, provenance_id=prov,
            notes=json.dumps(dict(unit=uid, kind=kind, parent=parent, bodies=bodies, base=base,
                                  children=[rn[u[0]] for u in units if u[2] == uid], hash=h[uid], arc=arc),
                             sort_keys=True)))
    ops = []
    for i, s in enumerate(steps):
        on = '%s/%03d-%s' % (rn[s['unit']], i + 1, s['kind'])
        tools = (['jig:' + s['fixture']] if s['fixture'] else []) + ([s['machine']] if s['machine'] else [])
        _put_row(manager, RoutingOperation, dict(
            name=on, display_name='%d. %s' % (i + 1, s['title']), routing_ref=rn[s['unit']], sequence=i + 1,
            kind={'prepare': 'prepare', 'inspect': 'inspect'}.get(s['kind'], 'join'), summary=s['text'],
            capability_rung_ref='', purpose_class='physics', join_inputs_json='[]', join_output_node_ref=s['unit'],
            join_method={'fasten': 'screw', 'place-unit': 'set-subassembly'}.get(s['kind'], s['kind']),
            tool_use_json=json.dumps(dict(method=s['kind'], tool_refs=tools, process=s['process'],
                                          optional=s['optional'], workholding=s['fixture'] or 'the bench')),
            is_prior=True, provenance_id=prov,
            notes='Planned %s operation (arc %s); executor: %d hand(s), skill %s' % (prefix, arc, s['hands'],
                                                                                     s['skill'])))
        _put_row(manager, MechAssemblyOperation, dict(
            name=on, routing_operation_ref=on, build_orientation=orientation,
            insertion_path_json='{}', camera_json='',
            checks_json=json.dumps({'level': 'planned', 'grade': 'provisional',
                                    'executor': {'hands': s['hands'], 'needs_fixture': [s['fixture']] if s['fixture']
                                                 else [], 'skill': s['skill'], 'machine': s['machine']}},
                                   sort_keys=True),
            proof_ref='', is_prior=True, provenance_id=prov, notes=arc))
        ops.append(on)
    return dict(routings=list(rn.values()), operations=ops)


# ---- the build report ----------------------------------------------------------------------------------------------

def lavet_build(manager=None, write=False, pick=None):
    tr = trains()
    tk = timekeeping(tr)
    lay = layout()
    motor = lavet_motor(pick)
    out = dict(ok=True, build='cjg-lavet-h1', drive='no microcontroller (%s)' % D.LAVET_PICK['design']['driver'],
               train=dict(timekeeping=tk, ok=all(c['ok'] for c in tk)), layout=lay, motor=motor)
    if motor['gates_ok']:
        out['drivability'] = drivability(D.LAVET_PARTS, motor['worst_max_load_nm'])
        out['power'] = power(motor)
        out['winding_time_min'] = winding_time(motor['turns'])
    out['part_life'] = part_lives(D.LAVET_PARTS)
    out['steps'] = [dict(seq=i + 1, **s) for i, s in enumerate(D.LAVET_STEPS)]
    out['step_checks'] = step_checks(D.LAVET_STEPS, D.LAVET_JIGS, D.LAVET_UNITS)
    out['jigs'] = D.LAVET_JIGS
    out['bom'] = bom(D.LAVET_PARTS, motor)
    out['feasibility'] = feasibility(D.LAVET_STEPS, D.LAVET_PARTS)
    out['gaps'] = sorted({g for j in D.LAVET_JIGS for g in j['checks'] if g.startswith('GAP')} |
                         {p['gap'] for p in out['part_life'] if p.get('gap')} |
                         set(out.get('drivability', {}).get('not_covered', [])))
    out['verdict'] = dict(
        train=out['train']['ok'], layout=lay.get('ok'), motor_steps_all_corners=motor.get('all_step'),
        hands_drivable=out.get('drivability', {}).get('ok'),
        jigs_paired=all(c['ok'] for c in out['step_checks']))
    out['ok'] = all(v is True for v in out['verdict'].values())
    out['evidence'] = 'simulated / derived; nothing built or measured'
    if write and manager is not None:
        out['rows'] = write_rows(manager, 'cjg-lavet-h1', D.LAVET_UNITS, D.LAVET_STEPS)
    return out


def clock_build(manager=None, clock='lavet', write=''):
    """the motors-clock-build analysis (blank parameters restored)"""
    w = str(write).strip().lower() in ('1', 'true', 'yes')
    if (clock or 'lavet') == 'lavet':
        return lavet_build(manager, write=w)
    if clock == 'solenoid':
        from motors.custom.clock_build_solenoid import solenoid_build
        return solenoid_build(manager, write=w)
    return dict(ok=False, refusal='clock must be lavet or solenoid')
