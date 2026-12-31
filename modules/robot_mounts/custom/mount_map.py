"""
@module robot_mounts.custom.mount_map

What a mount does to motion and torque between a drive unit's output shaft and an arm's axis, from the mount's own
stated numbers. Angles in rad, lengths in m, forces in N, torques in N m.

  drive-at-joint   the shaft IS the axis:            theta = dir * (q - q0)
  switched         one unit shared by several joints through a selector, one joint at a time:
                       theta = dir * ratio * (q - q0) while this joint is the one connected; every other joint of
                   the unit is held by its own lock. What matters beyond the ratio is the lock (does it hold
                   without power, how much, at which places) and the order a change of joint is done in.
  cable-box        one cable, taken as not stretching for the kinematics:
                       r_d * dir * theta = r_j * q + sum over crossed axes k of (sign_k * r_k * q_k)
                   so the unit's shaft turns r_j / r_d times per turn of its axis, and also turns when a crossed
                   axis moves (the coupling). For an arm, theta = M q with one row per mount; the axes follow from
                   the shafts by solving that system.
                   The cable's stretch is kept apart as a stiffness at the axis: a run of free length L and axial
                   stiffness E A resists the joint turning against a held shaft with r_j^2 * E A / L (N m/rad); two
                   pretensioned runs give twice that while both stay taut, which is up to a torque of
                   2 * pretension * r_j at the axis.

Not modelled, and said in every answer: cable creep and friction in a sheath, pulley and bearing compliance, the
change of free length as crossed axes move, a cable leaving its groove. Unknown stays None with words; nothing is 0
by default.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VARIANTS = {'drive-at-joint': 'JointMechanicalDriveMount', 'cable-box': 'RoboticCableBoxJointMount',
            'switched': 'RoboticSwitchedJointMount'}
SELECTORS = ('dog-clutch', 'friction-clutch', 'differential-brake')
#: lock kind -> what it cannot do, in words ('' = nothing to say)
LOCKS = {'non-backdrivable': '', 'spring-brake': '', 'dog-lock': '', 'ratchet': 'holds in one direction only',
         'none': 'nothing holds this joint while the unit is connected elsewhere'}
NOT_MODELLED = ('cable creep and sheath friction', 'pulley and bearing compliance',
                'the change of cable free length as crossed axes move')


#: number fields whose default is None. Such a field gets a TEXT column, so after a restart 1.5 comes back as '1.5' (found by econ on a live boot, 2026-12-31): read here, it is a number again. The selftest holds this list
#: against the classes
FLOATS = frozenset(('arm_half_mass_kg', 'head_half_mass_kg', 'mass_kg', 'spindle_ratio', 'drive_pulley_radius_m', 'joint_pulley_radius_m', 'cable_length_m', 'zero_offset_rad', 'ratio', 'dog_mean_radius_m', 'dog_radial_width_m',
                    'ground_engagement_m', 'ground_tooth_thickness_m', 'ground_flank_angle_deg', 'drive_engagement_m', 'drive_tooth_thickness_m', 'drive_flank_angle_deg', 'stroke_m', 'spring_preload_n', 'spring_rate_n_per_m',
                    'actuator_force_n', 'actuator_stroke_m', 'actuator_travel_time_s', 'load_sharing_fraction', 'safety_factor'))
WHOLES = frozenset(('routing_pulleys', 'engage_positions', 'lock_positions'))


def _g(row, key, default=None):
    v = row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)
    if isinstance(v, str) and (key in FLOATS or key in WHOLES):
        try:
            n = float(v)
            return int(n) if key in WHOLES and n == int(n) else n
        except (ValueError, OverflowError):
            return None if v.strip() in ('', 'None') else v        # other words stay, and are refused where they are read
    return v


def fields(row):
    """a row's fields as a dict, its numbers read as _g reads them"""
    return {k: _g(row, k) for k in (row if isinstance(row, dict) else vars(row)) if not k.startswith('_')}


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _pos(what, v):
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise ValueError('%s is not stated (a number above 0); it is not assumed' % what)
    return float(v)


def _number_or_words(what, v, words):
    """A stated number above 0, or exactly the words that say it is left out. -> float or None."""
    if isinstance(v, str):
        if v.strip() == words:
            return None
        try:
            v = float(v)
        except ValueError:
            v = None
    if v is None or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        raise ValueError("%s: state a number above 0, or the words '%s'" % (what, words))
    return float(v)


def read(manager, mount_name):
    """A RoboticJointMount and its variant row -> dict(name, arm, axis, drive_unit, variant, direction, zero_offset_rad,
    binding, source, detail={the variant row's fields})."""
    m = next((r for r in _rows(manager, 'RoboticJointMount') if _g(r, 'name') == mount_name), None)
    if m is None:
        raise ValueError("no RoboticJointMount named '%s'" % mount_name)
    for f in ('axis_ref', 'drive_unit_ref', 'source'):
        if not _g(m, f):
            raise ValueError("mount '%s' does not state its %s" % (mount_name, f))
    variant = _g(m, 'variant')
    if variant not in VARIANTS:
        raise ValueError("mount '%s': variant %r; it is one of %s" % (mount_name, variant, ', '.join(sorted(VARIANTS))))
    if _g(m, 'direction') not in (1, -1):
        raise ValueError("mount '%s' does not state its direction (+1 or -1): which way the axis moves for a positive "
                         "turn of the output shaft" % mount_name)
    rows = [r for r in _rows(manager, VARIANTS[variant]) if _g(r, 'mount_ref') == mount_name]
    if len(rows) != 1:
        raise ValueError("mount '%s' (%s) has %d %s rows; it needs exactly one" % (mount_name, variant, len(rows), VARIANTS[variant]))
    d = rows[0]
    if not _g(d, 'source'):
        raise ValueError("the %s of mount '%s' states no source" % (VARIANTS[variant], mount_name))
    z = _g(m, 'zero_offset_rad')
    detail = fields(d)
    return dict(name=mount_name, arm=_g(m, 'arm_ref') or '', axis=_g(m, 'axis_ref'), drive_unit=_g(m, 'drive_unit_ref'),
                unit_instance=_g(m, 'drive_unit_instance') or '',
                variant=variant, direction=int(_g(m, 'direction')), zero_offset_rad=None if z is None else float(z),
                binding=_g(m, 'binding_ref') or '', source=_g(m, 'source'), detail=detail)


def transmission(mount):
    """What lies between the unit's output shaft and its axis.
    -> dict(ratio: shaft rad per axis rad (unsigned), direction, coupling {axis: shaft rad per rad of that axis,
            signed as the shaft sees it}, stiffness_at_axis_nm_per_rad or None, taut_torque_limit_nm or None,
            efficiency or None, mass_rides_on, unknown [words], not_modelled [words])"""
    d, name = mount['detail'], mount['name']
    if mount['variant'] == 'drive-at-joint':
        if not d.get('body_on') or not d.get('output_on'):
            raise ValueError("mount '%s': state body_on and output_on (the link the unit's body is fixed to, and the "
                             "link its shaft turns)" % name)
        if d.get('carries_link_load') not in ('yes', 'no', '', None):
            raise ValueError("mount '%s': carries_link_load is yes, no, or left empty (not stated)" % name)
        unknown = [] if d.get('carries_link_load') else ['whether the unit\'s output bearing carries the link load']
        return dict(ratio=1.0, direction=mount['direction'], coupling={}, stiffness_at_axis_nm_per_rad=None,
                    stiffness_words='nothing is transmitted: the shaft is the axis (the gearbox\'s own stiffness belongs '
                                    'to the drive unit)',
                    taut_torque_limit_nm=None, efficiency=1.0, mass_rides_on=d['body_on'], unknown=unknown, not_modelled=[])
    if mount['variant'] == 'switched':
        return _switched(mount)
    if not d.get('box_on'):
        raise ValueError("mount '%s': state box_on (where the cable box is fixed)" % name)
    rd = _pos("mount '%s': drive_pulley_radius_m" % name, d.get('drive_pulley_radius_m'))
    rj = _pos("mount '%s': joint_pulley_radius_m" % name, d.get('joint_pulley_radius_m'))
    runs = d.get('cable_runs')
    if runs not in (1, 2):
        raise ValueError("mount '%s': cable_runs is 1 (one cable pulls, something else returns the joint) or 2 (two "
                         "cables against each other)" % name)
    try:
        passes = json.loads(d.get('passes_json') or '[]')
    except ValueError:
        raise ValueError("mount '%s': passes_json is not JSON" % name)
    coupling = {}
    for p in passes:
        if not isinstance(p, dict) or not p.get('axis_ref') or p.get('sign') not in (1, -1):
            raise ValueError("mount '%s': each crossed axis is {\"axis_ref\": ..., \"radius_m\": ..., \"sign\": 1 or -1}" % name)
        if p['axis_ref'] == mount['axis'] or p['axis_ref'] in coupling:
            raise ValueError("mount '%s': crossed axis '%s' is its own axis or is listed twice" % (name, p['axis_ref']))
        coupling[p['axis_ref']] = mount['direction'] * p['sign'] * _pos("mount '%s': radius_m at crossed axis '%s'"
                                                                       % (name, p['axis_ref']), p.get('radius_m')) / rd
    unknown = []
    ea = _number_or_words("mount '%s': cable_stiffness_n" % name, d.get('cable_stiffness_n'), 'not modelled')
    stiff = None
    if ea is None:
        unknown.append('the cable\'s stretch (cable_stiffness_n says not modelled)')
    else:
        stiff = runs * rj * rj * ea / _pos("mount '%s': cable_length_m" % name, d.get('cable_length_m'))
    taut = None
    if runs == 2:
        t0 = _number_or_words("mount '%s': pretension_n" % name, d.get('pretension_n'), 'not stated')
        if t0 is None:
            unknown.append('the torque up to which both runs stay taut (pretension_n not stated)')
        else:
            taut = 2.0 * t0 * rj
    n = d.get('routing_pulleys')
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("mount '%s': routing_pulleys is not stated (a whole number, 0 for none)" % name)
    eff = 1.0
    if n:
        e = _number_or_words("mount '%s': efficiency_per_pulley" % name, d.get('efficiency_per_pulley'), 'not modelled')
        if e is None:
            eff = None
            unknown.append('the loss at %d routing pulleys (efficiency_per_pulley says not modelled)' % n)
        elif e > 1.0:
            raise ValueError("mount '%s': efficiency_per_pulley is at most 1" % name)
        else:
            eff = e ** n
    return dict(ratio=rj / rd, direction=mount['direction'], coupling=coupling, stiffness_at_axis_nm_per_rad=stiff,
                stiffness_words='' if stiff is not None else 'not modelled',
                taut_torque_limit_nm=taut, efficiency=eff, mass_rides_on=d['box_on'], unknown=unknown,
                not_modelled=list(NOT_MODELLED))


def _count(what, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise ValueError('%s is not stated (a whole number, 1 or more)' % what)
    return v


def _switched(mount):
    d, name = mount['detail'], mount['name']
    if not mount['unit_instance']:
        raise ValueError("mount '%s' is switched but its RoboticJointMount names no drive_unit_instance (the one "
                         "physical unit it shares)" % name)
    if not d.get('box_on'):
        raise ValueError("mount '%s': state box_on (where the unit and its selector are fixed)" % name)
    sel, lock = d.get('selector_kind'), d.get('lock_kind')
    if sel not in SELECTORS:
        raise ValueError("mount '%s': selector_kind %r; it is one of %s" % (name, sel, ', '.join(SELECTORS)))
    if lock not in LOCKS:
        raise ValueError("mount '%s': lock_kind %r; it is one of %s (none is a statement too)" % (name, lock, ', '.join(sorted(LOCKS))))
    output = _count("mount '%s': output (its place on the selector)" % name, d.get('output'))
    ratio = _pos("mount '%s': ratio" % name, d.get('ratio'))
    unknown, hazards = [], []
    eff = _number_or_words("mount '%s': efficiency" % name, d.get('efficiency'), 'not modelled')
    if eff is None:
        unknown.append('the loss through the selector (efficiency says not modelled)')
    elif eff > 1.0:
        raise ValueError("mount '%s': efficiency is at most 1" % name)
    engage_pitch = None
    if sel == 'dog-clutch':                         # the unit's shaft must stand at a tooth to engage
        engage_pitch = 2.0 * math.pi / _count("mount '%s': engage_positions (a dog clutch's places per turn)" % name,
                                              d.get('engage_positions')) / ratio
    elif d.get('engage_positions') is not None:
        raise ValueError("mount '%s': engage_positions belongs to a dog clutch; a %s has none" % (name, sel))
    lock_pitch = None
    if lock == 'dog-lock':
        lock_pitch = 2.0 * math.pi / _count("mount '%s': lock_positions (a dog lock's places per turn of the axis)" % name,
                                            d.get('lock_positions'))
    elif d.get('lock_positions') is not None:
        raise ValueError("mount '%s': lock_positions belongs to a dog lock; a %s has none" % (name, lock))
    holds, hold_torque = None, None
    if lock == 'none':
        hazards.append('axis %s has no lock: it is free whenever the unit is connected to another joint' % mount['axis'])
    else:
        if d.get('lock_holds_without_power') not in ('yes', 'no'):
            raise ValueError("mount '%s': state lock_holds_without_power (yes or no)" % name)
        holds = d['lock_holds_without_power'] == 'yes'
        if not holds:
            hazards.append('the lock of axis %s lets go without power' % mount['axis'])
        if LOCKS[lock]:
            hazards.append('the lock of axis %s %s' % (mount['axis'], LOCKS[lock]))
        hold_torque = _number_or_words("mount '%s': lock_holding_torque_nm" % name, d.get('lock_holding_torque_nm'), 'not stated')
        if hold_torque is None:
            unknown.append('how much torque the lock of axis %s holds (not stated)' % mount['axis'])
    if sel == 'friction-clutch':
        hazards.append('a friction clutch can slip: the unit\'s own encoder does not give axis %s\'s position' % mount['axis'])
    shift = _number_or_words("mount '%s': shift_time_s" % name, d.get('shift_time_s'), 'not stated')
    if shift is None:
        unknown.append('how long a change of joint takes (shift_time_s not stated)')
    return dict(ratio=ratio, direction=mount['direction'], coupling={}, stiffness_at_axis_nm_per_rad=None,
                stiffness_words='not modelled', taut_torque_limit_nm=None, efficiency=eff, mass_rides_on=d['box_on'],
                unknown=unknown, not_modelled=['backlash and wind-up of the selector', 'wear of clutch and lock faces'],
                switched=dict(unit_instance=mount['unit_instance'], selector=sel, output=output, lock=lock,
                              lock_holds_without_power=holds, lock_holding_torque_nm=hold_torque,
                              engage_pitch_at_axis_rad=engage_pitch, lock_pitch_at_axis_rad=lock_pitch,
                              shift_time_s=shift, hazards=hazards))


#: one change of joint, in the only safe order (from the joint the unit is on, to the next)
def switch_steps(from_axis, to_axis):
    steps = []
    if from_axis:
        steps += [('lock', from_axis), ('confirm-locked', from_axis), ('unload-unit', from_axis), ('disengage', from_axis)]
    # the unit takes the joint's load BEFORE its lock lets go: a lock released onto an unloaded unit drops the joint
    steps += [('align', to_axis), ('engage', to_axis), ('confirm-engaged', to_axis), ('hold-with-unit', to_axis),
              ('release-lock', to_axis)]
    return steps


def shared_units(mounts):
    """{unit instance: [mounts sharing it]}, checked: all switched, one selector kind, one place where they sit,
    each on its own output, more than one of them."""
    groups = {}
    for m in mounts:
        if m['variant'] == 'switched':
            groups.setdefault(m['unit_instance'] or '(no instance stated: %s)' % m['name'], []).append(m)
    for m in mounts:
        if m['variant'] != 'switched' and m['unit_instance'] and m['unit_instance'] in groups:
            raise ValueError("mount '%s' (%s) names drive unit '%s', which is shared through a selector: a unit behind a "
                             "selector cannot also be fixed to an axis" % (m['name'], m['variant'], m['unit_instance']))
    for inst, ms in groups.items():
        ts = [transmission(m)['switched'] for m in ms]
        if len({m['drive_unit'] for m in ms}) != 1:
            raise ValueError("the mounts sharing drive unit '%s' name different drive unit rows" % inst)
        if len({t['selector'] for t in ts}) != 1:
            raise ValueError("the mounts sharing drive unit '%s' state different selector kinds" % inst)
        if len({m['detail'].get('box_on') for m in ms}) != 1:
            raise ValueError("the mounts sharing drive unit '%s' place it on different links" % inst)
        outs = [t['output'] for t in ts]
        if len(set(outs)) != len(outs):
            raise ValueError("two mounts sharing drive unit '%s' sit on the same selector output" % inst)
    return groups


def shared_plan(group, moves, engaged='', max_speed_rad_s=None, loads=None):
    """The joints of one shared unit moved one after another. moves: [(axis, by_rad)] in order.
    -> dict(steps [(what, axis[, by_rad])], shifts, time_s or None, rest {axis: (pitch, worst error) | None},
            hazards [words], unknown [words])"""
    by_axis = {m['axis']: (m, transmission(m)) for m in group}
    hazards, unknown, steps, shifts, time, on = [], [], [], 0, 0.0, engaged or ''
    if on and on not in by_axis:
        raise ValueError("axis '%s' is not one of this unit's (%s)" % (on, ', '.join(sorted(by_axis))))
    for _m, t in by_axis.values():
        hazards += t['switched']['hazards']
    for axis, load in sorted((loads or {}).items()):
        if axis not in by_axis:
            raise ValueError("a load is given for axis '%s', which is not one of this unit's" % axis)
        hold = by_axis[axis][1]['switched']['lock_holding_torque_nm']
        if hold is not None and abs(float(load)) > hold:
            hazards.append('the lock of axis %s holds %g N m; its load is %g N m' % (axis, hold, abs(float(load))))
    for axis, by in moves:
        if axis not in by_axis:
            raise ValueError("a move names axis '%s', which is not one of this unit's (%s)" % (axis, ', '.join(sorted(by_axis))))
        t = by_axis[axis][1]
        if axis != on:
            steps += switch_steps(on, axis)
            shifts += 1
            if t['switched']['shift_time_s'] is None:
                time = None
            elif time is not None:
                time += t['switched']['shift_time_s']
            on = axis
        steps.append(('move', axis, float(by)))
        if max_speed_rad_s is None:
            time = None
        elif time is not None:
            time += abs(float(by)) * t['ratio'] / _pos('max_speed_rad_s', max_speed_rad_s)
    if time is None:
        unknown.append('the time: a shift time or the unit\'s speed is not stated')
    rest = {}
    for axis, (_m, t) in sorted(by_axis.items()):
        pitches = [p for p in (t['switched']['engage_pitch_at_axis_rad'], t['switched']['lock_pitch_at_axis_rad']) if p]
        # a toothed lock or clutch lets the axis rest only on its pitch: at worst half a pitch from where it is wanted
        rest[axis] = None if not pitches else dict(pitch_rad=max(pitches), worst_error_rad=max(pitches) / 2.0)
    return dict(steps=steps, shifts=shifts, time_s=time, ends_on=on, rest=rest, hazards=sorted(set(hazards)),
                unknown=unknown, one_at_a_time=True)


def at_axis(trans, rated_torque_nm=None, max_speed_rad_s=None):
    """A drive unit's figures at its output shaft, seen at the axis (the axis alone moving). A figure not given, or a
    loss not modelled, gives None: never a number that only looks like one."""
    out = dict(torque_nm=None, speed_rad_s=None, torque_within_taut_limit=None)
    if rated_torque_nm is not None and trans['efficiency'] is not None:
        out['torque_nm'] = _pos('rated_torque_nm', rated_torque_nm) * trans['ratio'] * trans['efficiency']
        if trans['taut_torque_limit_nm'] is not None:
            out['torque_within_taut_limit'] = out['torque_nm'] <= trans['taut_torque_limit_nm']
    if max_speed_rad_s is not None:
        out['speed_rad_s'] = _pos('max_speed_rad_s', max_speed_rad_s) / trans['ratio']
    return out


def _solve(a, b):
    """a x = b by Gauss elimination with partial pivoting (the arm's few axes)."""
    n = len(a)
    m = [list(map(float, a[i])) + [float(b[i])] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError('the mounts do not fix every axis: the shafts\' angles leave one combination of axes free')
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def arm_map(mounts):
    """The mounts of one arm together -> dict(axes, matrix M with shafts = M (q - q0), to_shafts(q), to_axes(shafts),
    zero_known). Each axis has exactly one mount; a crossed axis must be an axis of this arm."""
    axes = [m['axis'] for m in mounts]
    if len(set(axes)) != len(axes):
        raise ValueError('an axis is driven by more than one mount: %s' % sorted(a for a in set(axes) if axes.count(a) > 1))
    trans = [transmission(m) for m in mounts]
    shared = shared_units(mounts)
    index = {a: i for i, a in enumerate(axes)}
    M = [[0.0] * len(axes) for _ in axes]
    for i, t in enumerate(trans):
        M[i][i] = t['direction'] * t['ratio']
        for a, c in t['coupling'].items():
            if a not in index:
                raise ValueError("mount '%s' crosses axis '%s', which no mount of this arm drives" % (mounts[i]['name'], a))
            M[i][index[a]] = c
    zero = [m['zero_offset_rad'] for m in mounts]
    known = all(z is not None for z in zero)

    def to_shafts(q):
        if not known:
            raise ValueError('an axis\'s zero offset is not known: only changes of angle can be mapped')
        d = [float(q[a]) - z for a, z in zip(axes, zero)]
        return {m['name']: sum(M[i][j] * d[j] for j in range(len(axes))) for i, m in enumerate(mounts)}

    def to_axes(shafts):
        if not known:
            raise ValueError('an axis\'s zero offset is not known: only changes of angle can be mapped')
        d = _solve(M, [float(shafts[m['name']]) for m in mounts])
        return {a: x + z for a, x, z in zip(axes, d, zero)}

    def delta_axes(shaft_changes):
        return dict(zip(axes, _solve(M, [float(shaft_changes[m['name']]) for m in mounts])))

    return dict(axes=axes, mounts=[m['name'] for m in mounts], matrix=M, transmissions=trans, zero_known=known,
                shared={inst: [m['axis'] for m in ms] for inst, ms in shared.items()},
                to_shafts=to_shafts, to_axes=to_axes, delta_axes=delta_axes)


# ---- doors (AnalysisDefinition rows in robot_mounts_seed)
def _answer(fn):
    try:
        return fn()
    except ValueError as exc:
        return dict(ok=False, error=str(exc))


def _opt(what, v):
    if v in (None, ''):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ValueError('%s is not a number' % what)


@read_only
def mount_check(manager, mount_name='', rated_torque_nm=None, max_speed_rad_s=None, **_):
    """One mount: what lies between its drive unit's shaft and its axis; with the unit's rated torque and speed at
    the output shaft, what those are at the axis."""
    def run():
        m = read(manager, mount_name)
        t = transmission(m)
        return dict(ok=True, mount=m['name'], arm=m['arm'], axis=m['axis'], drive_unit=m['drive_unit'], variant=m['variant'],
                    zero_offset_rad=m['zero_offset_rad'], transmission=t,
                    at_axis=at_axis(t, _opt('rated_torque_nm', rated_torque_nm), _opt('max_speed_rad_s', max_speed_rad_s)),
                    source=m['source'])
    return _answer(run)


@read_only
def arm_mounts(manager, arm_ref='', axes=None, shafts=None, **_):
    """Every mount of one arm together: the matrix from axis angles to shaft angles, and, given `axes` (axis: rad)
    or `shafts` (mount: rad), the other side."""
    def run():
        names = sorted(_g(r, 'name') for r in _rows(manager, 'RoboticJointMount') if _g(r, 'arm_ref') == arm_ref and arm_ref)
        if not names:
            raise ValueError("no RoboticJointMount states arm_ref '%s'" % arm_ref)
        am = arm_map([read(manager, n) for n in names])
        out = dict(ok=True, arm=arm_ref, axes=am['axes'], mounts=am['mounts'], matrix=am['matrix'], zero_known=am['zero_known'],
                   coupled=sorted({a for t in am['transmissions'] for a in t['coupling']}),
                   shared_units=am['shared'],
                   unknown=sorted({u for t in am['transmissions'] for u in t['unknown']}),
                   not_modelled=sorted({u for t in am['transmissions'] for u in t['not_modelled']}))
        given = lambda v: json.loads(v) if isinstance(v, str) and v else v
        if given(axes):
            out['shafts_rad'] = am['to_shafts'](given(axes))
        if given(shafts):
            out['axes_rad'] = am['to_axes'](given(shafts))
        return out
    return _answer(run)


@read_only
def shared_unit(manager, arm_ref='', drive_unit_instance='', moves=None, engaged='', max_speed_rad_s=None, loads=None, **_):
    """One drive unit shared by several joints: how each is held, what is unsafe, and the steps for a list of moves."""
    def run():
        given = lambda v: json.loads(v) if isinstance(v, str) and v else v
        names = sorted(_g(r, 'name') for r in _rows(manager, 'RoboticJointMount') if _g(r, 'arm_ref') == arm_ref and arm_ref)
        groups = shared_units([read(manager, n) for n in names])
        if drive_unit_instance not in groups:
            raise ValueError("no switched mount of arm '%s' names drive unit instance '%s'" % (arm_ref, drive_unit_instance))
        group = groups[drive_unit_instance]
        if len(group) < 2:
            raise ValueError("drive unit '%s' is behind a selector with one joint on it: nothing is shared" % drive_unit_instance)
        mv = [(m['axis'], m['by_rad']) for m in (given(moves) or [])]
        plan = shared_plan(group, mv, engaged or '', _opt('max_speed_rad_s', max_speed_rad_s), given(loads) or {})
        return dict(ok=True, arm=arm_ref, drive_unit_instance=drive_unit_instance, drive_unit=group[0]['drive_unit'],
                    axes=sorted(m['axis'] for m in group),
                    locks={m['axis']: transmission(m)['switched'] for m in group}, **plan)
    return _answer(run)
