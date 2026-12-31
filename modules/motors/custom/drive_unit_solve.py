"""
@module motors.custom.drive_unit_solve

Arc mdg (Dustin 2026-12-28: "a complete model we can use to solve the shoulder-case first"; "Mechanical Drivers made
from our own custom motors"; ganging inside one drive unit). A WHOLE drive unit for a request, built from one of our
own motor designs. It adds no physics: it joins the three engines and hands the result to the couplings check.

  motor     motors.custom.motor_engine.open_gang: the motors of the unit asked as one motor
  ratio     the generator row's rule (the gang's speed of most continuous power over the rated output speed)
  gearbox   mech_gearbox.custom.gearbox.size at the largest torque of the duty, the smallest candidate checked in full
  sensing   the generator row's encoder row; its absolute range is checked at the new reduction
  check     motors.custom.drive_couplings.evaluate: every interconnect ok / not-met / unknown

How a unit is built is a MechanicalDriveUnitGenerator row (model_ref, knobs, interconnects); another way is another
row. The unit comes back as the fields of a MechanicalDriveUnitDefinition and is written as one when save_as is given.

@consumers motors.drive_interconnect_seed (analysis motors-own-drive-unit-solve)
"""
import importlib
import json

from motors.custom import spm_radial as S

PROV = 'mdg-4'


def _known(*v):
    return all(x is not None for x in v)


def ratio_most_power(curve, duty, rated, K):
    """the reduction that puts the rated point at the motor speed of most continuous shaft power"""
    best = max(curve, key=lambda c: c[0] * c[1])
    return best[0] / rated['output_speed_rad_s'], 'the motor speed of most continuous power, %.4g rad/s' % best[0]


def ratio_best_worst_point(curve, duty, rated, K):
    """the reduction that leaves the largest margin at the WORST point of the duty (ideal gearing): a point with a
    speed takes the continuous torque at that motor speed, a point without one the most the motor holds at any
    speed. More reduction helps the torque-only points and costs the fast ones; this is where they balance."""
    from motors.custom.motor_engine_card import _interp
    top = max(t for _w, t in curve)
    lo, hi, n = curve[0][0] / rated['output_speed_rad_s'], curve[-1][0] / rated['output_speed_rad_s'], int(
        K['ratio_scan_steps'])
    best = None
    for i in range(n + 1):
        r = lo + (hi - lo) * i / n
        worst = None
        for p in duty:
            if not p.get('output_torque_nm'):
                continue
            w = p.get('output_speed_rad_s')
            have = top if w is None else K.get('hold_torque_nm') or 0.0 if w == 0 else (_interp(curve, w * r) or 0.0)
            m = have * r / p['output_torque_nm']
            worst = m if worst is None else min(worst, m)
        if worst is not None and (best is None or worst > best[0]):
            best = (worst, r)
    return best[1], 'the largest margin at the worst duty point, %.3g, over %d reductions from %.4g to %.4g' % (
        best[0], n + 1, lo, hi)


def gang_planetary(manager, R, G, K, motor_design, count, cooling, bus, reduction=None, gap_mm=None, margin=None,
                   kept=None):
    from motors.custom import motor_engine as ME, drive_couplings as DC
    from motors.custom.motor_engine_card import own_conditions
    from mech_gearbox.custom import gearbox as GB
    cooling = cooling or K['gang_cooling']
    motor, ask, why = ME.open_gang(manager, motor_design, own_conditions(bus), count, cooling, gap_mm,
                                   detail=K['detail'], kept=kept, stagger=K.get('gang_rotor_stagger') or 'alike')
    if why:
        return dict(ok=False, refusal=why)
    duty = S._j(R['duty_json'])
    rated = next((p for p in duty if p.get('output_speed_rad_s') and p.get('output_torque_nm') and not p.get('seconds')),
                 None)
    if rated is None:
        return dict(ok=False, refusal='%s states no continuous point with a speed: nothing to set the reduction by'
                                      % R['name'])
    if any(p.get('output_speed_rad_s') == 0 and p.get('output_torque_nm') for p in duty):
        hold = motor.get('hold') or {}
        if not hold.get('ok'):
            return dict(ok=False, motor=motor, refusal='the duty holds a point at rest and %s' % (
                'the motor\'s model at rest refuses: %s' % hold['refusal'] if hold.get('refusal') else
                'this kind of motor has no model at rest (its generator names no hold_ref)'))
        K = dict(K, hold_torque_nm=hold['hold_torque_worst_nm'])
    live = [p for p in motor['curve'] if p['continuous_torque_nm']]
    if not live:
        return dict(ok=False, refusal='the motor holds no torque at any simulated speed', motor=motor)
    from motors.custom.motor_engine_card import _interp
    curve = [(p['speed_rad_s'], p['continuous_torque_nm'] or 0.0) for p in motor['curve']]
    mod, fn = K['ratio_ref'].split(':')
    if reduction:
        ratio, ratio_why = float(reduction), 'asked'
    else:
        ratio, ratio_why = getattr(importlib.import_module(mod), fn)(curve, duty, rated, K)
        most, _w = GB.reach(manager, K['gear_space'])
        if most and ratio > most * (1.0 - K['ratio_tol']):
            # a slow task asks more reduction than the gear space's teeth make: take the most it makes. The motors
            # then turn slower than their best speed at the rated point, and the margins are judged there
            ratio, ratio_why = most * (1.0 - K['ratio_tol']), (
                'the most %s makes (%.4g : 1); the rule asked more (%s)' % (K['gear_space'], most, ratio_why))
    capped = ratio_why.startswith('the most')
    for _step in range(1 + (int(K.get('ratio_steps_down') or 0) if capped else 0)):
        # capped at what the teeth make: the strongest sets sit below that, so step the reduction down until
        # one is strong enough. A reduction the rule chose or the caller asked is never stepped
        w_m = ratio * rated['output_speed_rad_s']
        best = dict(speed_rad_s=w_m, continuous_torque_nm=_interp(curve, w_m) or 0.0)
        need_w = rated['output_torque_nm'] * rated['output_speed_rad_s']
        have_w = best['continuous_torque_nm'] * best['speed_rad_s']
        t_big = max(p['output_torque_nm'] for p in duty if p.get('output_torque_nm'))
        if margin:                            # one fatigue margin asked for gears and shafts alike
            R = dict(R, limits_json=json.dumps(dict(S._j(R.get('limits_json')), min_bending_margin=margin,
                                                    basis='asked of this solve')))
            K = dict(K, box=dict(K['box'], shaft_margin=margin))
        margin = S._j(R.get('limits_json')).get('min_bending_margin') or 1.0
        pick, eff, sz = None, 1.0, None
        low = ratio * (1.0 - K['ratio_tol'])  # the gear set found may be this much under the reduction asked: sized for it
        for _ in range(2):                    # sized once without loss, then for the torque the loss adds
            sz = GB.size(manager, ratio, t_big / low / eff, best['speed_rad_s'], ratio_tol=K['ratio_tol'],
                         min_margin=margin, material=K['gear_material'], lubricant=K['lubricant'], space=K['gear_space'])
            if not sz.get('ok'):
                return dict(ok=False, refusal=sz.get('refusal'), motor=motor)
            pick = next((r for r in sz['rows'] if r['status'] == 'ok'), None)
            if pick is None:
                break
            eff = pick['efficiency']
        if pick is not None:
            break
        ratio *= K.get('ratio_step_down') or 1.0
    heat = [(p['speed_rad_s'], p['heat_w']) for p in motor['curve'] if p.get('heat_w') is not None]
    heat_there = _interp(heat, w_m) if len(heat) == len(motor['curve']) and heat else None
    electrical = dict(
        supply_v=bus, rated_shaft_w=need_w / eff if pick is not None else None, gang_heat_at_rating_w=heat_there,
        most_continuous_input_w=None if heat_there is None else have_w + heat_there,
        basis='rated_shaft_w = the rated point\'s power over the gear efficiency: what the motors must put out, no '
              'motor or driver loss, so the LEAST the unit draws there. most_continuous_input_w = the gang\'s shaft '
              'power at its continuous rating at that speed + the heat the simulation gives there: the MOST it can '
              'take continuously. Peak draw and driver loss are not modelled')
    summary = dict(reduction_asked=ratio, motor_speed_rad_s=best['speed_rad_s'],
                   gang_torque_there_nm=best['continuous_torque_nm'], rated_power_needed_w=need_w,
                   gang_power_there_w=have_w, power_margin_ideal=have_w / need_w,
                   sized_for_output_torque_nm=t_big, rule=K['ratio_ref'], chosen_by=ratio_why)
    if pick is None:
        return dict(ok=False, motor=motor, reduction=summary, gearbox_counts=sz['counts'],
                    refusal='no gearbox in %s makes %.4g : 1 at %.4g N m input: %s' % (
                        K['gear_space'], ratio, t_big / ratio / eff,
                        '; '.join(sorted({r['why'] for r in sz['rows'] if r.get('why')})[:4])))
    from motors.custom import drive_box
    d, m = motor['dims'].get('outer_d_mm'), motor['masses'].get('active_kg')
    box = drive_box.box(manager, motor, pick, duty, K)
    if not box.get('ok'):
        return dict(ok=False, refusal=box.get('refusal'), motor=motor, reduction=summary)
    name = 'mdu-own-%s-x%d' % (motor_design, count)
    U = dict(
        name=name, display_name='%d x %s, %.4g : 1 planetary, for %s' % (count, motor_design, pick['ratio'], R['name']),
        description='Solved by %s: %s' % (G['name'], G['description']),
        motor_design_ref=motor_design, motor_count=count, motor_gang_cooling=cooling if count > 1 else '',
        motor_gang_gap_mm=motor['dims'].get('gap_mm') if count > 1 else None,
        gearbox_ref='', encoder_ref=K['encoder_ref'], request_ref=R['name'],
        gear_stages_json=json.dumps(pick['stages']), encoder_json='{}',
        electronics_json=json.dumps(dict(
            supply_v=bus, drivers=count, driver_i_max_a_peak=motor['limits'].get('driver_i_max_a_peak'),
            motor_detail=K['detail'], bus=None, basis='%s; the driver boards are not designed' % K['driver']['basis'])),
        envelope_json=json.dumps(dict(
            diameter_mm=box['overall']['across_mm'], length_mm=box['overall']['length_mm'],
            mass_g=1000.0 * (m + pick['mass_kg']) if _known(m, pick.get('mass_kg')) else None,
            output_shaft_d_mm=box['output_shaft']['d_mm'],
            basis='the laid-out box (motors.custom.drive_box): %s; mass = motors and gear stages only. None = a '
                  'part does not state it' % box['overall']['basis'])),
        materials_json='[]', measured_json='[]', source_json=json.dumps({'generator': G['name']}),
        thermal_json=json.dumps(dict(own_conditions(bus)['thermal'], case_d_mm=d, heat_path='own model')),
        is_reference_only=bool(motor['materials'].get('reference_only')), is_prior=False, provenance_id=PROV,
        notes='MODEL, nothing built. Left out: ' + '; '.join(S._j(G['gaps_json'])))
    links = [dict(name='%s/%s' % (name, i['kind_ref']), display_name='%s of %s' % (i['kind_ref'], name), unit_ref=name,
                  kind_ref=i['kind_ref'], arrangement=i['arrangement'], basis=G['name'], interface_ref='',
                  is_prior=False, provenance_id=PROV) for i in S._j(G['interconnects_json'])]
    res = DC.evaluate(manager, U, R, motor, ask, links)
    if not res.get('ok'):
        return dict(res, motor=motor, reduction=summary)
    return dict(ok=True, status=res['status'], unit=U, box=box, interconnect_rows=links, reduction=summary,
                electrical=electrical,
                gearbox=dict({k: pick.get(k) for k in ('ratio', 'ratio_error', 'outer_d_mm', 'length_mm', 'mass_kg',
                                                       'inertia_at_input_kg_m2',
                                                       'efficiency', 'min_bending_margin', 'weakest')},
                             stages=pick['stages'], candidates=sz['counts'], gaps=sz['gaps']),
                motor=motor, couplings=res, gaps=S._j(G['gaps_json']),
                basis='MODEL. %s; %s' % (G['basis'], motor['basis']))


def _write(manager, cls_name, vals):
    mod = importlib.import_module('motors.objects.drive_unit.' + cls_name)
    row = next((r for r in manager.objectTables.get(cls_name, {}).values() if r.name == vals['name']), None)
    if row is None:
        getattr(mod, cls_name)(manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(row, k, v)
    return 'updated'


def at_the_drum(manager, R, asked='', turns=''):
    """a request whose mounting carries the motion by cord is solved for the DRUM: the joint's torque over, and its
    speed and range times, the joint pulley radius / drum radius. -> (request for the unit, what was done | None |
    a refusal string). No loss in the cord: stated."""
    env = S._j(R.get('envelope_json'))
    M = S.named(manager, 'MechanicalDriveMounting', env.get('mounting')) if env.get('mounting') else None
    if M is None or M.get('transmission') != 'cord':
        return R, None
    rho = float(asked) if asked not in ('', None) else (env.get('cord') or {}).get('drum_turns_per_joint_turn')
    if not rho or rho <= 0:
        return R, '%s is cord-connected and states no drum turns per joint turn: give drum_turns_per_joint_turn' % R['name']
    duty = [dict(p, output_torque_nm=None if p.get('output_torque_nm') is None else p['output_torque_nm'] / rho,
                 output_speed_rad_s=None if p.get('output_speed_rad_s') is None else p['output_speed_rad_s'] * rho,
                 basis='%s; AT THE DRUM: torque / %.4g, speed x %.4g, no cord loss' % (p.get('basis', ''), rho, rho))
            for p in S._j(R['duty_json'])]
    pos = S._j(R.get('position_json'))
    if turns not in ('', None):
        # the drum also follows every bend the cords pass: the laid-out system's own figure (mech-pulley-route)
        pos = dict(pos, absolute_output_turns=float(turns), basis='drum turns over every sampled pose, as given')
    elif pos.get('absolute_output_turns') is not None:
        pos = dict(pos, absolute_output_turns=pos['absolute_output_turns'] * rho,
                   basis='%s; at the drum x %.4g. The drum also follows the bends the cords pass: give drum_turns '
                         'from mech-pulley-route' % (pos.get('basis', ''), rho))
    return (dict(R, duty_json=json.dumps(duty), position_json=json.dumps(pos)),
            dict(drum_turns_per_joint_turn=rho, joint_duty=S._j(R['duty_json']), drum_duty=duty,
                 not_modelled=['cord and pulley loss', 'cord stretch', 'cord strength']))


def with_passed_cords(manager, R, loads=''):
    """cords that pass this joint on their way to joints further along load it: each puts (its share) x (the torque
    of the joint it drives) on this one. loads: JSON [{request, share}], the share from mech-pulley-route / search
    (idler radius over joint pulley radius for a bend passed). Added to every duty point of the same name, all at
    once and all the same way: the worst case, stated. -> (request for the unit, what was added | None | refusal)"""
    if loads in ('', None):
        return R, None
    rows = S._j(loads) if isinstance(loads, str) else loads
    duty, added = [dict(p) for p in S._j(R['duty_json'])], []
    for L in rows:
        O = S.named(manager, 'MechanicalDriveRequest', L.get('request'))
        if O is None or L.get('share') is None:
            return R, 'passed_cord_loads: no MechanicalDriveRequest %r, or no share' % L.get('request')
        theirs = {p['point']: p.get('output_torque_nm') for p in S._j(O['duty_json'])}
        for p in duty:
            t = theirs.get(p['point'])
            if t is None or p.get('output_torque_nm') is None:
                return R, 'passed_cord_loads: %s states no torque at the %r point' % (O['name'], p['point'])
            p['output_torque_nm'] += float(L['share']) * t
            added.append(dict(point=p['point'], request=O['name'], share=float(L['share']), added_nm=float(L['share']) * t))
    for p in duty:
        p['basis'] = '%s; PLUS the cords passing this joint, all at once and the same way: +%.3g N m' % (
            p.get('basis', ''), sum(a['added_nm'] for a in added if a['point'] == p['point']))
    return dict(R, duty_json=json.dumps(duty)), dict(added=added, duty=duty, basis='worst case: every passing cord '
                                                     'drive at the same duty point at once, loads adding')


def with_carried(R, loads=''):
    """weight the joint carries beyond what its request counted (drive units riding on the arm past it): each load's
    torque is added to EVERY duty point, since weight is there at rest and in motion alike. loads: JSON [{name,
    torque_nm}], the torque from the arm sampled with those masses (mech-arm-arrangement-loads): the most the added
    weight puts on this joint at any pose, taken together with the request's own worst. -> like with_passed_cords"""
    if loads in ('', None):
        return R, None
    rows = S._j(loads) if isinstance(loads, str) else loads
    if any(L.get('torque_nm') is None for L in rows):
        return R, 'carried_loads: every load needs torque_nm'
    more = sum(abs(float(L['torque_nm'])) for L in rows)
    duty = [dict(p, output_torque_nm=None if p.get('output_torque_nm') is None else p['output_torque_nm'] + more,
                 basis='%s; PLUS weight carried beyond the request: +%.3g N m' % (p.get('basis', ''), more))
            for p in S._j(R['duty_json'])]
    return dict(R, duty_json=json.dumps(duty)), dict(added=rows, added_nm=more, duty=duty,
                                                     basis='worst case: the added weight at its worst pose, on top '
                                                           'of every duty point')


def one_of_several(R, n=''):
    """n equal units drive the one joint, each from its own side (two halves balanced about the joint before it):
    this unit is solved for 1 / n of every duty torque at the joint's own speed and range. Equal sharing is ASSUMED:
    it needs the units' drivers to share torque, and two gear trains of unequal stiffness do not share evenly."""
    if n in ('', None) or int(n) == 1:
        return R, None
    n = int(n)
    if n < 1:
        return R, 'units_on_joint must be 1 or more'
    duty = [dict(p, output_torque_nm=None if p.get('output_torque_nm') is None else p['output_torque_nm'] / n,
                 basis='%s; ONE OF %d equal units on the joint: torque / %d' % (p.get('basis', ''), n, n))
            for p in S._j(R['duty_json'])]
    return dict(R, duty_json=json.dumps(duty)), dict(
        units=n, duty=duty, assumed='equal sharing between the units',
        not_modelled=['how the units\' drivers share torque', 'unequal stiffness of the gear trains',
                      'the joint\'s structure between the units'])


def solve(manager=None, request='', motor_design='', motor_count='', gang_cooling='', bus_v='', generator='',
          reduction='', gang_gap_mm='', fatigue_margin='', save_as='', drum_turns_per_joint_turn='', drum_turns='',
          passed_cord_loads='', units_on_joint='', carried_loads='', duty='', gear_space='', motor_runs='',
          gang_rotor_stagger='', **_):
    """analysis motors-own-drive-unit-solve"""
    R = S.named(manager, 'MechanicalDriveRequest', request or 'mdr-own-arm-shoulder-on-base')
    if R is None:
        return dict(ok=False, refusal='no MechanicalDriveRequest %r' % request)
    task_duty = None
    if duty not in ('', None):
        # the duty of a task (mech-arm-task-duty) in place of the request's own, which holds the fitted actuator's
        task_duty = S._j(duty) if isinstance(duty, str) else duty
        if not isinstance(task_duty, list) or not all(isinstance(p, dict) and p.get('point') for p in task_duty):
            return dict(ok=False, refusal='duty: a list of duty points [{point, output_torque_nm, output_speed_rad_s, seconds}]')
        R = dict(R, duty_json=json.dumps(task_duty))
    R, cord = at_the_drum(manager, R, drum_turns_per_joint_turn, drum_turns)
    if isinstance(cord, str):
        return dict(ok=False, refusal=cord)
    R, passed = with_passed_cords(manager, R, passed_cord_loads)
    if isinstance(passed, str):
        return dict(ok=False, refusal=passed)
    R, carried = with_carried(R, carried_loads)
    if isinstance(carried, str):
        return dict(ok=False, refusal=carried)
    R, shared = one_of_several(R, units_on_joint)
    if isinstance(shared, str):
        return dict(ok=False, refusal=shared)
    G = S.named(manager, 'MechanicalDriveUnitGenerator', generator or 'mdug-gang-planetary-vernier')
    if G is None or G['status'] != 'built':
        return dict(ok=False, refusal='no built MechanicalDriveUnitGenerator %r' % generator)
    if not motor_design:
        return dict(ok=False, refusal='name the motor design the unit is built from (motor_design)')
    bus = float(bus_v) if bus_v else S._j(R.get('supply_json')).get('bus_v')
    if not bus:
        return dict(ok=False, refusal='%s leaves the supply open: give bus_v' % R['name'])
    K = {k: v['default'] for k, v in S._j(G['parameters_json']).items()}
    kept = (S._j(motor_runs) if isinstance(motor_runs, str) else motor_runs) if motor_runs else None
    if kept is not None and not isinstance(kept, dict):
        return dict(ok=False, refusal='motor_runs: {place: kept run}, places alone | end | middle')
    if gear_space:
        K['gear_space'] = gear_space
    if gang_rotor_stagger:
        K['gang_rotor_stagger'] = gang_rotor_stagger
    mod, fn = G['model_ref'].split(':')
    out = getattr(importlib.import_module(mod), fn)(manager, R, G, K, motor_design, int(motor_count or 1),
                                                    gang_cooling or '', bus, float(reduction) if reduction else None,
                                                    float(gang_gap_mm) if gang_gap_mm not in ('', None) else None,
                                                    float(fatigue_margin) if fatigue_margin else None,
                                                    **({'kept': kept} if kept else {}))
    out.update(request=R['name'], generator=G['name'], bus_v=bus)
    if cord:
        out['cord'] = cord
    if passed:
        out['passed_cord_loads'] = passed
    if task_duty:
        out['duty_given'] = task_duty
    if carried:
        out['carried_loads'] = carried
    if shared:
        out['units_on_joint'] = shared
    if save_as and out.get('ok'):
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        U = dict(out['unit'], name=save_as)
        out['written'] = {save_as: _write(manager, 'MechanicalDriveUnitDefinition', U)}
        for r in out['interconnect_rows']:
            r = dict(r, name='%s/%s' % (save_as, r['kind_ref']), unit_ref=save_as)
            out['written'][r['name']] = _write(manager, 'MechanicalDriveInterconnect', r)
    return out
