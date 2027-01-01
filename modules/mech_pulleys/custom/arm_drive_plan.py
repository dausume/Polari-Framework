"""
@module mech_pulleys.custom.arm_drive_plan

Arc mpl (mpl-10): every drive unit of an arm picked for a task in one pass. The task gives each joint its duty
(mech-arm-task-duty: hold at rest, rated, peak); the unit solve (motors-own-drive-unit-solve) is asked for each joint
with the fewest motors that keep the margin the rule row asks; joints are taken from the far end to the base, and a
unit that rides on the arm goes into the weight the joints before it are asked to carry.
"""
import json
from fractions import Fraction
from math import gcd

from mech_pulleys.custom import arm_samples as A

HEAT, GEARS, DRIVER = 'mdi-heat-motor-case', 'mdi-shaft-motor-gearbox', 'mdi-electrical-driver-motor'


def whole_ratio(stages):
    """the reduction of ring-fixed planetary stages as two whole numbers: each stage (sun + ring) / sun"""
    num = den = 1
    for st in stages:
        num, den = num * (st['sun_teeth'] + st['ring_teeth']), den * st['sun_teeth']
    g = gcd(num, den)
    return [num // g, den // g]


def judge(res, least):
    """one unit answer against the margin asked -> (ok, least margin found, what fell short)"""
    short, margins = [], []
    for i in res['couplings']['interconnects']:
        if i['kind'] not in (HEAT, GEARS, DRIVER):
            continue
        for x in i['items']:
            if x.get('given') is None or x.get('needed') is None:
                if i['kind'] == HEAT:           # a torque the motor's model cannot answer is a shortfall;
                    short.append('%s: not known' % x['quantity'])
                continue                        # a speed or current nobody asked for is not
            if i['kind'] == HEAT and x['needed'] > 0:
                m = x['given'] / x['needed']
                margins.append(m)
                if m < least:
                    short.append('%s: holds %.3g of what is asked, %.3g wanted' % (x['quantity'], m, least))
            elif x['status'] != 'ok':
                short.append('%s: gives %.4g, needs %.4g' % (x['quantity'], x['given'], x['needed']))
    return not short and bool(margins), (min(margins) if margins else None), short


def speed_limit(res, hold_nm, units, drum=1.0):
    """the fastest the joint turns while the unit still carries the joint's hold torque without end: the motor
    curve through the reduction and the gear loss -> rad/s at the joint | None"""
    ratio, eff = res['gearbox']['ratio'] * drum, res['gearbox'].get('efficiency') or 1.0   # a cord drum's turns too
    need = hold_nm / units / ratio / eff
    fast = [p['speed_rad_s'] for p in res['motor']['curve'] if (p['continuous_torque_nm'] or 0.0) >= need]
    return max(fast) / ratio if fast else None


def own_inertia(res, units=1, drum=1.0):
    """what the unit's own rotors and gears add at the joint: (the gang's rotors + gears at the input) x (reduction x
    drum turns per joint turn) squared, for every unit on the joint -> kg m2 | None when the rotor's inertia is
    not known"""
    jr = res['motor'].get('rotor_inertia_kg_m2')       # of the whole gang: the engine has added its motors
    if jr is None:
        return None
    return units * (jr + (res['gearbox'].get('inertia_at_input_kg_m2') or 0.0)) * (
        res['gearbox']['ratio'] * drum) ** 2


def ratio_with_own_inertia(res, duty, units, drum, speed_up, steps, loop=1.0):
    """the gear reduction that leaves the most margin once the unit must speed up its own rotors: more reduction
    gives more torque at the joint but the rotors' share grows with its square. Scanned over `steps` reductions
    from the rule's own downwards, with the motor curve, the hold at rest and the gear efficiency of the unit the
    rule gave -> (reduction, least margin there) | (None, None)"""
    from motors.custom.motor_engine_card import _interp
    M, G = res['motor'], res['gearbox']
    jr = M.get('rotor_inertia_kg_m2')                  # of the whole gang
    if jr is None:
        return None, None
    curve = [(p['speed_rad_s'], p['continuous_torque_nm'] or 0.0) for p in M['curve']]
    most = max(t for _w, t in curve)
    hold = (M.get('hold') or {}).get('hold_torque_worst_nm')
    eff, jm = G.get('efficiency') or 1.0, jr + (G.get('inertia_at_input_kg_m2') or 0.0)
    best = (None, None)
    for k in range(steps):
        R = G['ratio'] * (1.0 / steps) ** (k / float(steps - 1)) if steps > 1 else G['ratio']
        margins = []
        for p in duty:
            T = p.get('output_torque_nm')
            if T is None:
                continue
            w = p.get('output_speed_rad_s')
            if w == 0:
                have = hold
            elif w is None:
                have, T = most, (T + units * jm * (R * drum) ** 2 * speed_up) * loop   # what the loop asks
            else:
                wm = w * R * drum
                have = _interp(curve, wm) if curve[0][0] <= wm <= curve[-1][0] else (
                    min(hold, curve[0][1]) if hold is not None and wm < curve[0][0] else None)
            if have is None:
                margins = None
                break
            margins.append(have * R * drum * eff * units / T)
        if margins and (best[1] is None or min(margins) > best[1]):
            best = (R, min(margins))
    return best


def whole_mass(bare_kg, motors, K):
    """what a unit weighs on a scale: the drive box counts magnetic parts, copper and gears only; plates, rods, shaft, bearings, joint end and boards are added by the rule's knob"""
    a = K.get('unit_adds_kg')
    whole = bare_kg if bare_kg is None or not a else bare_kg + a['any'] + a['each_motor'] * motors
    return dict(mass_kg=whole, bare_mass_kg=bare_kg)


def one_joint(manager, solve, K, E, request, duty, kept, extra, speed_up_rad_s2=None):
    """the fewest motors that keep the margin, gears looked for in each space in turn -> (entry of the plan, tried).
    speed_up_rad_s2: how fast the task speeds the joint up. A unit must also speed up its OWN rotors and gears,
    which through a large reduction outweigh the arm. The rule's reduction does not know that, so the reduction is
    chosen again with it counted (ratio_with_own_inertia), the torque to speed the unit up added to the peak asked,
    and the unit solved at that reduction; once more if the gears found changed the figure"""
    tried, best = [], None
    loop = float(K.get('loop_peak_factor') or 1.0)
    units = E.get('units') or 1
    drum = float(extra.get('drum_turns_per_joint_turn') or 1.0)

    def run(d, reduction=''):
        r = solve(manager, request=request, motor_design=K['motor_design'], motor_count=n,
                  gang_cooling=K['gang_cooling'], bus_v=K['supply_v'], fatigue_margin=K['fatigue_margin'],
                  units_on_joint=units, duty=json.dumps(d), gear_space=space, reduction=reduction,
                  motor_runs=kept or '', gang_rotor_stagger=K.get('gang_rotor_stagger') or '', **extra)
        if r.get('ok'):
            r.setdefault('motor_count', n)
        return r

    def with_own(own, j_own):
        return [dict(p, output_torque_nm=(p['output_torque_nm'] + own) * loop,
                     basis=(p.get('basis') or '') + '; + %.3g N m to speed up the unit\'s own rotors and gears '
                           '(%.3g kg m2 at the joint) at %.3g rad/s2; x %.3g for what a position loop asks above '
                           'the move itself' % (own, j_own, speed_up_rad_s2, loop))
                if p['point'] == 'peak' and p.get('output_torque_nm') is not None else p for p in duty]
    for n in K['motor_counts']:
        for space in K['gear_spaces']:
            d0 = with_own(0.0, 0.0) if loop != 1.0 and speed_up_rad_s2 is not None else duty
            d, own, res = duty, None, run(d0)
            asked = (res.get('reduction') or {}).get('reduction_asked')
            for _down in range(int(K.get('own_ratio_steps_down') or 0)):
                # the rule's own reduction may be one this gear space makes no set at (teeth, face widths) while it
                # makes one a little lower: that is not "this many motors cannot"
                if res.get('ok') or not asked or 'no gearbox' not in str(res.get('refusal')):
                    break
                asked *= K['own_ratio_step_down']
                res = run(d0, reduction=asked)
            capped = str(((res.get('reduction') or {}).get('chosen_by')) or '').startswith('the most')
            rounds = int(K.get('own_inertia_rounds') or 0)
            if res.get('ok') and speed_up_rad_s2 is not None and rounds and own_inertia(res, units, drum) is not None:
                R, _m = ratio_with_own_inertia(res, duty, units, drum, speed_up_rad_s2,
                                               int(K.get('own_inertia_ratio_steps') or 1), loop)
                if R < res['gearbox']['ratio'] * 0.999:
                    capped = False          # the reduction wanted lies inside what this space makes
                for _round in range(rounds):
                    j_own = own_inertia(res, units, drum)
                    was, own = own, j_own * speed_up_rad_s2 * (R / res['gearbox']['ratio']) ** 2 if _round == 0 \
                        else j_own * speed_up_rad_s2
                    if was is not None and abs(own - was) <= 0.02 * max(own, 1e-9):
                        break
                    d = with_own(own, j_own)
                    nxt = run(d, reduction=R)
                    for _down in range(int(K.get('own_ratio_steps_down') or 0) if _round == 0 else 0):
                        # the gear space may make no set at exactly this reduction (teeth, face widths): a little
                        # less reduction asks less of the unit's own inertia, so step down until one is found
                        if nxt.get('ok') or 'no gearbox' not in str(nxt.get('refusal')):
                            break
                        R *= K['own_ratio_step_down']
                        own = j_own * speed_up_rad_s2 * (R / res['gearbox']['ratio']) ** 2
                        d = with_own(own, j_own)
                        nxt = run(d, reduction=R)
                    if not nxt.get('ok'):
                        res = nxt
                        break
                    res = nxt
                if res.get('ok'):
                    j_own = own_inertia(res, units, drum)
                    own = j_own * speed_up_rad_s2
            if not res.get('ok'):
                tried.append(dict(motors=n, gear_space=space, refusal=res.get('refusal')))
                continue
            ok, least, short = judge(res, K['least_margin'])
            if speed_up_rad_s2 is not None and own is None and rounds:
                ok = False
                short = short + ['the torque to speed up the unit\'s own rotors: not known (no rotor inertia)']
            res['own_inertia_torque_nm'], res['duty_solved'] = own, d
            tried.append(dict(motors=n, gear_space=space, least_margin=least, short=short,
                              own_inertia_torque_nm=own, reduction=res['gearbox']['ratio']))
            if ok or best is None or (least or 0.0) > (best[3] or 0.0):
                best = (n, space, res, least, short)     # short of the margin: the closest so far is kept
            if ok or not capped:
                break       # this space made the reduction wanted: a space of more stages would only add loss
        if best is not None and not best[4]:
            break
    if best is None:
        return None, tried
    n, space, res, least, short = best
    hold = next((p['output_torque_nm'] for p in duty if p.get('output_speed_rad_s') == 0), None)
    return dict(motors=n, gear_space=space, met=not short, least_margin=least, short=short,
                own_inertia_torque_nm=res.get('own_inertia_torque_nm'), duty_solved=res.get('duty_solved'),
                reduction=res['gearbox']['ratio'], reduction_whole=whole_ratio(res['gearbox']['stages']),
                stages=[[s['sun_teeth'], s['planet_teeth'], s['ring_teeth'], s['planets']]
                        for s in res['gearbox']['stages']],
                gear_efficiency=res['gearbox'].get('efficiency'),
                length_mm=res['box']['overall']['length_mm'], across_mm=res['box']['overall']['across_mm'],
                **whole_mass(next((x['given'] / 1000.0 for i in res['couplings']['interconnects']
                                   for x in i['items'] if x['quantity'] == 'mass_g'), None), n, K),
                electrical={k: v for k, v in (res.get('electrical') or {}).items() if k != 'basis'},
                speed_limit_rad_s=None if hold is None else speed_limit(res, hold, E.get('units') or 1, drum),
                open=[dict(interconnect=i['kind'], status=i['status'], why=i.get('why'))
                      for i in res['couplings']['interconnects']
                      if i['kind'] not in (HEAT, GEARS, DRIVER) and i['status'] != 'ok'],
                hold=(res['motor'].get('hold') or {}).get('hold_torque_worst_nm'),
                hold_copper_w=(res['motor'].get('hold') or {}).get('copper_loss_w'),
                motor_torque_given={x['quantity'].rsplit(' at ', 1)[-1]: x['given'] for i in
                                    res['couplings']['interconnects'] if i['kind'] == HEAT for x in i['items']},
                rotor_inertia_kg_m2=res['motor'].get('rotor_inertia_kg_m2'),
                gear_inertia_at_input_kg_m2=res['gearbox'].get('inertia_at_input_kg_m2')), tried


NOT_STATED = dict(
    direction='which way the motor turns against the joint is set when the unit is laid out at the joint: not done',
    viscous_nm_s_per_rad='no friction model of the unit beyond tooth sliding loss; needs a measured unit',
    coulomb_nm='no friction model of the unit beyond tooth sliding loss; needs a measured unit',
    backlash_rad='the gear check gives no backlash; needs tolerances of the made gears',
    stiffness_nm_per_rad='no stiffness model of teeth, shafts and case',
    command='the unit\'s driver is not designed; a reluctance motor\'s torque is set by a current loop with '
            'commutation by rotor angle, not by a duty figure',
    encoder='where the unit\'s sensor sits is not designed (the generator names an encoder row only)',
    supply_w_peak='peak draw and driver loss are not modelled',
    peak_seconds='the peak here is what the motors hold without end at their best speed: short-time rating not '
                 'modelled, so no time limit applies and none is gained',
    rest_rule='every torque here is held without end, so nothing makes the unit rest; a short-time rating would')


def at_rest(p, drum=1.0):
    """what the physics says of a planned unit standing still: facts for whoever decides what a drive does when its
    host goes silent, not that decision"""
    eff = p.get('gear_efficiency')
    asked = next((d['output_torque_nm'] for d in p['duty'] if d.get('output_speed_rad_s') == 0), None)
    runs_back = None if eff is None else eff > 0.5
    return dict(
        host_silent=None, host_silent_why='a safety decision, not made here',
        brake=False, gear_efficiency=eff, runs_back=runs_back,
        gear_efficiency_driven_back=eff,
        driven_back_basis='the tooth sliding loss model is the same share of the power whichever side drives: one '
                          'figure both ways; bearings, seals and churning are not modelled',
        holds_without_power=None if runs_back is None else not runs_back,
        why='a reluctance motor gives no torque without current and the unit has no brake; a gear set runs back '
            'when its efficiency driven forward is above one half (the loss cannot hold the load), so with no '
            'current the joint falls under its load' if runs_back else
            'gear efficiency not known' if runs_back is None else
            'the gear set\'s efficiency is under one half: it does not run back',
        standing_torque_band=None if eff is None else dict(
            least_share_of_load=eff, most_share_of_load=1.0 / eff,
            meaning='standing still, the torque the motors are commanded (seen at the joint without loss) lies '
                    'between the load x efficiency (the gears\' loss helps hold, after lowering) and the load / '
                    'efficiency (after raising); tooth sliding loss only, bearings and seals not modelled'),
        brake_on_motor_shaft_nm=None if eff is None or asked is None else asked / p['units'] / p['reduction'] / drum,
        brake_meaning='what a brake on a unit\'s motor shaft would have to hold for the task\'s torque at rest, '
                      'with no help counted from the gears\' loss; no brake is designed',
        heat_holding_at_the_limit_w=p.get('hold_copper_w'),
        heat_meaning='copper loss of all the unit\'s motors holding the most they can at rest, without end')


def joint_drive(p, K, entry, joint, plan_name, arm):
    """one planned joint as a MechArmJointDrive row's values. Torques are at the JOINT, of all its units together"""
    rho = Fraction(entry.get('drum_turns_per_joint_turn') or 1).limit_denominator(1000) if \
        p['mounting'] == 'by-cord' else Fraction(1)
    num, den = p['reduction_whole'][0] * rho.numerator, p['reduction_whole'][1] * rho.denominator
    g = gcd(num, den)
    out_per_motor = p['reduction'] * (p.get('gear_efficiency') or 1.0) * float(rho) * p['units']
    T = {k: v * out_per_motor for k, v in p['motor_torque_given'].items() if v is not None}
    rated = next((d for d in p['duty'] if d['point'] == 'rated'), {})
    peak = next((d for d in p['duty'] if d['point'] == 'peak'), {})
    Jr, Jg = p.get('rotor_inertia_kg_m2'), p.get('gear_inertia_at_input_kg_m2')
    why = dict(NOT_STATED)
    inertia = None
    if Jr is None or Jg is None:
        why['reflected_inertia_kg_m2'] = 'the %s reports no inertia' % ('motor run' if Jr is None else 'gear set')
    else:
        inertia = (Jr + Jg) * (p['reduction'] * float(rho)) ** 2 * p['units']      # Jr is the gang's
    com = None
    if p['mounting'] == 'on-joint' and entry.get('shaft_end_from_joint_mm') is not None:
        ax = [float(x) for x in joint['axis']]
        n = sum(x * x for x in ax) ** 0.5
        off = (entry['shaft_end_from_joint_mm'] + p['length_mm'] / 2.0) / 1e3
        com = [x / n * off for x in ax]
    else:
        why['com_m'] = 'the unit does not ride on the arm (%s): it sits at the base, placed by a drive bay' % p['mounting']
    if T.get('hold') is None:
        why['hold_torque_nm'] = 'the task stated no point at rest, or the motor has no model at rest'
    if p['speed_limit_rad_s'] is None:
        why['speed_limit_rad_s'] = 'no simulated speed carries the hold torque'
    return dict(
        name='majd-%s-%s' % (plan_name, p['joint']), plan_ref=plan_name, arm_ref=arm, joint_ref=p['joint'],
        mounting=p['mounting'], units=p['units'], drive_unit_ref='', motor_design_ref=K['motor_design'],
        motors_per_unit=p['motors'], reduction_num=num // g, reduction_den=den // g, direction=None,
        hold_torque_nm=T.get('hold'), rated_torque_nm=T.get('rated'), rated_speed_rad_s=rated.get('output_speed_rad_s'),
        peak_torque_nm=T.get('peak'), peak_seconds=None,
        speed_limit_rad_s=p['speed_limit_rad_s'],
        reflected_inertia_kg_m2=inertia, viscous_nm_s_per_rad=None, coulomb_nm=None, backlash_rad=None,
        stiffness_nm_per_rad=None,
        command_json=json.dumps(dict(command_kind=None, command_full_scale=None, output_nm_at_full_scale=None,
                                     inner_loop_hz=None)),
        encoder_json=json.dumps(dict(part=None, variant=None, shaft=None, turns_num=None, turns_den=None,
                                     direction=None, zero=None, zero_survives_power_cut=None)),
        supply_v=K['supply_v'],
        supply_w_continuous=None if p['electrical'].get('most_continuous_input_w') is None else
        p['electrical']['most_continuous_input_w'] * p['units'], supply_w_peak=None,
        mass_kg=p['mass_kg'], bare_mass_kg=p.get('bare_mass_kg'), com_m_json=json.dumps(com),
        box_json=json.dumps(dict(length_mm=p['length_mm'], across_mm=p['across_mm'])),
        rest_rule_json=json.dumps(at_rest(p, float(rho))),
        asked_json=json.dumps(dict(duty=p['duty'], least_margin=p['least_margin'], wanted=K['least_margin'],
                                   cords_passing=p.get('cords_passing') or [], peak_asked_seconds=peak.get('seconds'))),
        not_stated_json=json.dumps(why), status='met' if p['met'] else 'not-met',
        basis='MODEL, SIMULATED motors: mech-arm-drive-plan %s; torques at the joint of %d unit(s) together, the '
              'gear loss of turning charged also at rest' % (plan_name, p['units']),
        is_prior=False, provenance_id='mpl-10')


def write_joint_drives(manager, rows):
    from mech_pulleys.objects.variation.MechArmJointDrive import MechArmJointDrive
    done = {}
    for vals in rows:
        r = next((x for x in manager.objectTables.get('MechArmJointDrive', {}).values() if x.name == vals['name']), None)
        if r is None:
            MechArmJointDrive(manager=manager, **vals)
            done[vals['name']] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            done[vals['name']] = 'updated'
    return done



def plan_far_to_base(manager, arm, entries, task_duty, solve, K, requests, kept):
    """the plan: joints from the far end to the base -> (per joint, entries as solved)"""
    order = [j['name'] for j in A.chain(arm)[0]]
    E = [dict(e) for e in entries]
    out, solved = [], []                # only units already picked are weighed: they sit beyond the joint in hand
    for e in sorted(E, key=lambda e: -order.index(e['joint'])):
        req = (requests.get(e['joint']) or {}).get(e['mounting'])
        if not req:
            out.append(dict(joint=e['joint'], mounting=e['mounting'], met=False,
                            why='no drive request stands for this joint mounted this way (rule requests)'))
            continue
        td = task_duty([x for x in E if x['joint'] in solved])
        if not td.get('ok'):
            return None, None, td.get('refusal')
        mine = next(j for j in td['joints'] if j['joint'] == e['joint'])
        extra = {}
        if e['mounting'] == 'by-cord':
            extra = dict(drum_turns_per_joint_turn=e.get('drum_turns_per_joint_turn') or '',
                         drum_turns=e.get('drum_turns') or '')
        passing = [dict(name='cord of %s passing, %.3g of its peak' % (c['joint'], c['share']),
                        torque_nm=c['share'] * max(p['output_torque_nm'] for p in next(
                            j for j in td['joints'] if j['joint'] == c['joint'])['duty'] if p.get('output_torque_nm')))
                   for c in e.get('cords_passing') or []]
        if passing:
            extra['carried_loads'] = json.dumps(passing)
        up = (mine['accelerate_nm'] / mine['inertia_kg_m2']
              if mine.get('accelerate_nm') is not None and mine.get('inertia_kg_m2') else None)
        got, tried = one_joint(manager, solve, K, e, req, mine['duty'], kept, extra, speed_up_rad_s2=up)
        row = dict(joint=e['joint'], mounting=e['mounting'], units=e.get('units') or 1, request=req,
                   duty=mine['duty'], cords_passing=passing, tried=tried)
        if got is None:
            out.append(dict(row, met=False, why='no motor count tried gives a unit'))
            continue
        out.append(dict(row, **got))
        solved.append(e['joint'])
        e.update(motors=got['motors'], mass_kg=got['mass_kg'], length_mm=got['length_mm'],
                 across_mm=got['across_mm'], box='planned-%d' % got['motors'],
                 rated_shaft_w=got['electrical'].get('rated_shaft_w'),
                 most_continuous_input_w=got['electrical'].get('most_continuous_input_w'))
    out.sort(key=lambda r: order.index(r['joint']))
    return out, E, None


def arm_drive_plan(manager=None, arm='', task='', rule='', arrangement='', joints='', payload_kg='', carried='',
                   motor_runs='', knobs='', task_knobs='', save_as='', **_):
    """analysis mech-arm-drive-plan"""
    from mech_pulleys.custom import arm_task as AT
    from motors.custom import drive_unit_solve as DS
    Rl = A.row(manager, 'MechArmDrivePlanRule', rule) if rule else next(
        (x for x in A.rows(manager, 'MechArmDrivePlanRule') if x.get('is_default')), None)
    if Rl is None or Rl.get('status') != 'built':
        return dict(ok=False, refusal='no built MechArmDrivePlanRule %r' % rule)
    K = {k: v['default'] for k, v in A._j(Rl['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s: not knobs of %s (%s)' % (unknown, Rl['name'], sorted(K)))
    K.update(extra)
    saved = A.row(manager, 'MechArmDriveArrangement', arrangement) if arrangement else None
    if arrangement and saved is None:
        return dict(ok=False, refusal='no MechArmDriveArrangement %r' % arrangement)
    entries = A._j(joints) if joints else (A._j(saved['joints_json']) if saved else None)
    if not entries:
        return dict(ok=False, refusal='give an arrangement row or joints: which joints are driven and how mounted')
    arm = arm or (saved or {}).get('arm_ref') or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    kept = (A._j(motor_runs) if isinstance(motor_runs, str) else motor_runs) if motor_runs else K.get('motor_runs')

    def task_duty(E):
        return AT.arm_task_duty(manager, arm=arm, task=task, joints=json.dumps(E) if E else '', payload_kg=payload_kg,
                                carried=carried, knobs=task_knobs)

    per, E, why = A.call(Rl['plan_ref'])(manager, row, entries, task_duty, DS.solve, K,
                                         A._j(Rl['requests_json']), kept)
    if why:
        return dict(ok=False, refusal=why)
    done = [p for p in per if p.get('motors')]
    by_joint = {j['name']: j for j in A.chain(row)[0]}
    drives = [joint_drive(p, K, next(e for e in E if e['joint'] == p['joint']), by_joint[p['joint']],
                          save_as or 'unsaved', arm) for p in done]
    riding = [e for e in E if e['mounting'] == 'on-joint']
    out = dict(ok=True, arm=arm, rule=Rl['name'], knobs=K, task=task or 'the default task', met=all(p.get('met') for p in per),
               joints=per, arrangement=E, joint_drives=drives,
               totals=dict(motors=sum(p['motors'] * p['units'] for p in done),
                           units=sum(p['units'] for p in done),
                           drive_mass_kg=sum((p['mass_kg'] or 0.0) * p['units'] for p in done),
                           riding_on_the_arm_kg=sum((e.get('mass_kg') or 0.0) * (e.get('units') or 1) for e in riding),
                           supply_at_least_w=sum((p['electrical'].get('rated_shaft_w') or 0.0) * p['units'] for p in done),
                           supply_at_most_continuous_w=None if any(
                               p['electrical'].get('most_continuous_input_w') is None for p in done) else sum(
                               p['electrical']['most_continuous_input_w'] * p['units'] for p in done),
                           supply_not_known_for=[p['joint'] for p in done
                                                 if p['electrical'].get('most_continuous_input_w') is None]),
               not_driven=[j['name'] for j in A.chain(row)[0] if j['name'] not in {e['joint'] for e in E}],
               basis='MODEL: mech-arm-task-duty for each joint, motors-own-drive-unit-solve for each unit, the fewest '
                     'motors of %s that keep %.3g of what is asked at every duty point; SIMULATED motors'
                     % (K['motor_counts'], K['least_margin']),
               not_modelled=A._j(Rl['not_modelled_json']))
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        from mech_pulleys.custom import arm_arrangement as AR
        w = AR.arrangement_loads(manager, arm=arm, joints=json.dumps(E), payload_kg=payload_kg, carried=carried,
                                 save_as=save_as)
        out['written'] = dict(arrangement=w.get('written') if w.get('ok') else 'not written: %s' % w.get('refusal'),
                              joint_drives=write_joint_drives(manager, drives))
    return out


def move_time(torque_nm, speed_limit_rad_s, own_inertia_kg_m2, angle_rad, load_torque_nm, load_inertia_kg_m2):
    """the least time one joint takes over an angle against a load, speeding up and slowing down at what its torque
    leaves after the load (the load taken as opposing all the way: the slow side), never above its speed limit.
    -> dict(seconds, speeding_up_rad_s2, top_speed_rad_s, reaches_speed_limit) | dict(refusal)"""
    spare = torque_nm - abs(load_torque_nm)
    if spare <= 0:
        return dict(refusal='the load %.4g N m leaves nothing of %.4g N m to speed up with' % (load_torque_nm, torque_nm))
    a = spare / (own_inertia_kg_m2 + load_inertia_kg_m2)
    ang = abs(angle_rad)
    v_tri = (a * ang) ** 0.5                     # top speed of a move that never cruises
    if speed_limit_rad_s is None or v_tri <= speed_limit_rad_s:
        return dict(seconds=2.0 * (ang / a) ** 0.5, speeding_up_rad_s2=a, top_speed_rad_s=v_tri,
                    reaches_speed_limit=False)
    v = speed_limit_rad_s
    return dict(seconds=ang / v + v / a, speeding_up_rad_s2=a, top_speed_rad_s=v, reaches_speed_limit=True)


def joint_move_time(manager=None, drive='', angle_rad='', load_torque_nm='', load_inertia_kg_m2='', seconds_wanted='',
                    **_):
    """analysis mech-arm-joint-move-time: can a planned joint drive (MechArmJointDrive row) make a move in time?
    Uses the row's hold torque (what its motors give without end at rest and at low speed: the low side), its speed
    limit and its own inertia at the joint. load_torque_nm: the most the load puts on the joint during the move;
    load_inertia_kg_m2: what the joint turns beyond its own drive."""
    d = A.row(manager, 'MechArmJointDrive', drive)
    if d is None:
        return dict(ok=False, refusal='no MechArmJointDrive %r' % drive)
    need = dict(angle_rad=angle_rad, load_torque_nm=load_torque_nm, load_inertia_kg_m2=load_inertia_kg_m2)
    missing = sorted(k for k, v in need.items() if v in ('', None))
    if missing:
        return dict(ok=False, refusal='not stated: %s' % missing)
    unknown = [k for k in ('hold_torque_nm', 'reflected_inertia_kg_m2') if d.get(k) in (None, '')]
    if unknown:
        return dict(ok=False, refusal='%s holds no %s: %s' % (drive, unknown, A._j(d.get('not_stated_json')) or {}))
    lim = d.get('speed_limit_rad_s')
    m = move_time(float(d['hold_torque_nm']), None if lim in (None, '') else float(lim),
                  float(d['reflected_inertia_kg_m2']), float(angle_rad), float(load_torque_nm),
                  float(load_inertia_kg_m2))
    if m.get('refusal'):
        return dict(ok=False, refusal=m['refusal'])
    want = None if seconds_wanted in ('', None) else float(seconds_wanted)
    return dict(ok=True, drive=drive, joint=d.get('joint_ref'), **m,
                in_time=None if want is None else m['seconds'] <= want, seconds_wanted=want,
                own_share_of_inertia=float(d['reflected_inertia_kg_m2']) / (
                    float(d['reflected_inertia_kg_m2']) + float(load_inertia_kg_m2)),
                basis='MODEL: a speed-up, a cruise at the speed limit if reached, a slow-down, all at the hold '
                      'torque less the load; the load opposing all the way. SIMULATED motors behind the row',
                not_modelled=['torque above the continuous figure for a short time', 'the other joints\' moves '
                              'changing the load on the way', 'jerk limits and the controller\'s lag'])


def drive_envelope(manager=None, rule='', hold_torque_nm='', load_inertia_kg_m2='', speeds_rad_s='', motor_runs='',
                   gear_efficiency='', knobs='', **_):
    """analysis mech-arm-drive-envelope: what one joint's unit CAN do, before any gear set is looked for. For each
    motor count of the rule and each top speed asked: the reduction that leaves the most speeding-up, and that
    speeding-up, with the rule's margin kept at rest (hold_torque_nm), at the top speed (the same torque, turning)
    and while speeding up (the unit's own rotors counted, the gears' inertia not). The quick way to see whether a
    task's speeds and times are within reach of a motor at all, and where more motors stop helping.
    gear_efficiency: stated by the caller (a planned unit's, or a guess named as one)."""
    from motors.custom import motor_engine as ME
    from motors.custom.motor_engine_card import own_conditions, _interp
    Rl = A.row(manager, 'MechArmDrivePlanRule', rule) if rule else next(
        (x for x in A.rows(manager, 'MechArmDrivePlanRule') if x.get('is_default')), None)
    if Rl is None:
        return dict(ok=False, refusal='no MechArmDrivePlanRule %r' % rule)
    K = {k: v['default'] for k, v in A._j(Rl['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    if sorted(set(extra) - set(K)):
        return dict(ok=False, refusal='unknown knobs %s' % sorted(set(extra) - set(K)))
    K.update(extra)
    need = dict(hold_torque_nm=hold_torque_nm, load_inertia_kg_m2=load_inertia_kg_m2, speeds_rad_s=speeds_rad_s,
                gear_efficiency=gear_efficiency)
    missing = sorted(k for k, v in need.items() if v in ('', None))
    if missing:
        return dict(ok=False, refusal='not stated: %s' % missing)
    T, Jl, eff = float(hold_torque_nm), float(load_inertia_kg_m2), float(gear_efficiency)
    speeds = [float(x) for x in A._j(speeds_rad_s)] if isinstance(speeds_rad_s, str) else list(speeds_rad_s)
    kept = (A._j(motor_runs) if isinstance(motor_runs, str) else motor_runs) or K.get('motor_runs') or None
    m = K['least_margin']
    out = []
    for n in K['motor_counts']:
        motor, _ask, why = ME.open_gang(manager, K['motor_design'], own_conditions(K['supply_v']), n,
                                        K['gang_cooling'], None, detail='drive', kept=kept,
                                        stagger=K.get('gang_rotor_stagger') or 'alike')
        if why:
            return dict(ok=False, refusal=why)
        hold, jr = (motor.get('hold') or {}).get('hold_torque_worst_nm'), motor.get('rotor_inertia_kg_m2')
        if hold is None or jr is None:
            return dict(ok=False, refusal='the motor run holds no %s' % ('answer at rest' if hold is None else
                                                                          'rotor inertia'))
        curve = [(p['speed_rad_s'], p['continuous_torque_nm'] or 0.0) for p in motor['curve']]
        most = max(t for _w, t in curve)
        r_hold = m * T / (hold * eff)                 # the least reduction that holds the joint at rest
        row = []
        for w in speeds:
            best = None
            r_top = curve[-1][0] / w                  # the most reduction the top speed allows
            for k in range(200):
                R = r_hold * (r_top / r_hold) ** (k / 199.0) if r_top > r_hold else None
                if R is None:
                    break
                wm = w * R
                t_w = _interp(curve, wm) if wm >= curve[0][0] else min(hold, curve[0][1])
                if t_w * R * eff < m * T:
                    continue
                a = (most * R * eff / m - T) / (Jl + jr * R * R)      # speeding up from rest at the margin
                if best is None or a > best[1]:
                    best = (R, a)
            row.append(dict(top_speed_rad_s=w, reduction=None if best is None else best[0],
                            speeding_up_rad_s2=None if best is None else best[1],
                            seconds_to_top_speed=None if best is None or best[1] <= 0 else w / best[1],
                            why=None if best is not None else
                            'no reduction both holds the joint at rest and reaches this speed'))
        out.append(dict(motors=n, hold_at_rest_per_gang_nm=hold, rotor_inertia_kg_m2=jr,
                        least_reduction_to_hold=r_hold, by_speed=row))
    return dict(ok=True, rule=Rl['name'], motor_design=K['motor_design'], supply_v=K['supply_v'],
                least_margin=m, hold_torque_nm=T, load_inertia_kg_m2=Jl, gear_efficiency=eff, counts=out,
                basis='MODEL, SIMULATED motors: the gang\'s continuous curve and hold at rest through an ideal '
                      'reduction of the stated efficiency; speeding up at the gang\'s most continuous torque from '
                      'rest against the hold torque, with the rule\'s margin on every torque',
                not_modelled=['the gear sets that exist near a reduction and their own inertia',
                              'torque above the continuous figure for a short time', 'the fall of torque with '
                              'speed while speeding up (the most continuous torque is used: the high side)'])


def step_check(drives, steps, margin):
    """a list of plan steps against planned joint drives. drives: {joint: MechArmJointDrive row}. steps: [{step,
    seconds, joints: {joint: {angle_rad, load_torque_nm, load_inertia_kg_m2, end_hold_torque_nm}}}]. Per joint of a
    step: 'ok' | 'cannot-hold' (what it must hold at the end x margin is over its hold at rest) | 'too-slow' (its
    least time is over the step's) | 'cannot-move' (the load leaves no torque) | 'not-driven' (no drive row) |
    'not-stated' (a figure the check needs is missing, named)"""
    out = []
    for st in steps:
        res = {}
        for jn, q in (st.get('joints') or {}).items():
            d = drives.get(jn)
            if d is None:
                res[jn] = dict(status='not-driven', why='the plan holds no drive for %s' % jn)
                continue
            miss = [k for k in ('hold_torque_nm', 'reflected_inertia_kg_m2') if d.get(k) in (None, '')]
            if miss:
                res[jn] = dict(status='not-stated', why='the drive row holds no %s' % miss)
                continue
            r = dict(status='ok', hold_torque_nm=float(d['hold_torque_nm']))
            eh = q.get('end_hold_torque_nm')
            if eh is not None:
                r['hold_margin'] = float(d['hold_torque_nm']) / abs(eh) if eh else None
                lim_w = (A._j(d.get('rest_rule_json')) or {}).get('heat_holding_at_the_limit_w')
                # a reluctance motor below saturation: torque and copper loss both go with current squared, so
                # the heat of holding goes with the torque held
                r['standing_heat_w'] = None if lim_w is None else lim_w * abs(eh) / float(d['hold_torque_nm'])
                if abs(eh) * margin > float(d['hold_torque_nm']):
                    r.update(status='cannot-hold', why='holds %.4g N m at rest; %.4g x %.3g asked'
                                                       % (float(d['hold_torque_nm']), abs(eh), margin))
            if q.get('angle_rad'):
                need = [k for k in ('load_torque_nm', 'load_inertia_kg_m2') if q.get(k) is None]
                if need or st.get('seconds') is None:
                    r.update(status='not-stated', why='the step states no %s' % (need or ['seconds']))
                else:
                    lim = d.get('speed_limit_rad_s')
                    m = move_time(float(d['hold_torque_nm']) / margin, None if lim in (None, '') else float(lim),
                                  float(d['reflected_inertia_kg_m2']), q['angle_rad'], q['load_torque_nm'],
                                  q['load_inertia_kg_m2'])
                    if m.get('refusal'):
                        if r['status'] == 'ok':
                            r.update(status='cannot-move', why=m['refusal'])
                    else:
                        r.update(least_seconds=m['seconds'], top_speed_rad_s=m['top_speed_rad_s'],
                                 reaches_speed_limit=m['reaches_speed_limit'])
                        if m['seconds'] > st['seconds'] * (1 + 1e-9) and r['status'] == 'ok':
                            r.update(status='too-slow', why='least time %.3g s, the step gives %.3g s'
                                                            % (m['seconds'], st['seconds']))
            v = q.get('peak_speed_rad_s')
            if v is not None:
                # a halt in mid-move: the drive stands at its peak until the joint has stopped (the movement side's
                # runs, 2026-12-30), so the angle run on is the turning energy over the peak torque
                pk = d.get('peak_torque_nm')
                r['run_on_rad'] = None if pk in (None, '') else float(v) ** 2 * (
                    float(d['reflected_inertia_kg_m2']) + float(q.get('load_inertia_kg_m2') or 0.0)) / (
                    2.0 * float(pk))
            res[jn] = r
        worst = [j for j, r in res.items() if r['status'] != 'ok']
        heats = [r.get('standing_heat_w') for r in res.values() if 'standing_heat_w' in r]
        out.append(dict(step=st.get('step'), seconds=st.get('seconds'), ok=not worst, not_ok=worst, joints=res,
                        standing_heat_w=None if not heats or any(h is None for h in heats) or len(heats) < sum(
                            1 for q in (st.get('joints') or {}).values() if q.get('end_hold_torque_nm') is not None)
                        else sum(heats),
                        least_seconds=max([r['least_seconds'] for r in res.values() if r.get('least_seconds')]
                                          or [None], key=lambda x: x or 0.0)))
    return out


def plan_step_check(manager=None, plan='', steps='', least_margin='', rule='', **_):
    """analysis mech-arm-plan-step-check: the movement side's plan steps against the drives planned for the arm.
    plan: the plan_ref of MechArmJointDrive rows (the save_as of mech-arm-drive-plan). steps: JSON as step_check.
    least_margin: default the plan rule's. Every torque is the continuous one, with the margin: the low side."""
    rows = [r for r in A.rows(manager, 'MechArmJointDrive') if r.get('plan_ref') == plan]
    if not plan or not rows:
        return dict(ok=False, refusal='no MechArmJointDrive rows of plan %r' % plan)
    try:
        S_ = A._j(steps) if isinstance(steps, str) else steps
    except ValueError as e:
        return dict(ok=False, refusal='steps is not JSON: %s' % e)
    if not isinstance(S_, list) or not S_:
        return dict(ok=False, refusal='steps not stated: [{step, seconds, joints: {joint: {angle_rad, '
                                      'load_torque_nm, load_inertia_kg_m2, end_hold_torque_nm}}}]')
    m = least_margin
    if m in ('', None):
        Rl = A.row(manager, 'MechArmDrivePlanRule', rule) if rule else next(
            (x for x in A.rows(manager, 'MechArmDrivePlanRule') if x.get('is_default')), None)
        if Rl is None:
            return dict(ok=False, refusal='no margin stated and no MechArmDrivePlanRule %r' % rule)
        m = A._j(Rl['parameters_json'])['least_margin']['default']
    res = step_check({r['joint_ref']: r for r in rows}, S_, float(m))
    return dict(ok=True, plan=plan, least_margin=float(m), all_ok=all(s['ok'] for s in res), steps=res,
                seconds_least_in_all=sum(s['least_seconds'] or 0.0 for s in res),
                basis='MODEL: each joint alone, at its drive row\'s hold torque over the margin less the load, its '
                      'own inertia counted, never above its speed limit; SIMULATED motors behind the rows',
                run_on_basis='for a joint whose step states peak_speed_rad_s: speed squared x (the drive\'s inertia + '
                             'the load\'s) / (2 x the row\'s peak torque); weight helping or hindering the stop is '
                             'not in it',
                standing_heat_basis='copper loss of holding taken in proportion to the torque held (torque and '
                                    'loss both with current squared, below saturation); driver loss not in it',
                not_modelled=['joints loading each other while they move together', 'torque above the continuous '
                              'figure for a short time', 'the controller\'s lag and jerk limits', 'the supply '
                              'when several joints speed up at once'])
