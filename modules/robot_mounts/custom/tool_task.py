"""
@module robot_mounts.custom.tool_task

A task on a tool scene, run step by step and MEASURED: how long each step took, and per joint how long it moved,
how fast, and what torque its drive gave. These are the orchestration's figures that the physics side (duty, heat,
supply) is built on: they are handed over as numbers, with what was not modelled named.

A step is one of
    ('move', pose name, seconds[, profile])      a straight line in joint space ('line' or 'smooth'), then settling
    ('path', [poses], seconds[, profile])        through a list of poses in order (a tool path), then settling
    ('take', station) / ('put_down', station)    the changer's sequences, done at once in the scene
    ('work', dock, torque N m, speed rad/s, let_go)   seat, lock, run the spindle until the screw has seated
    ('finish', dock)
    ('wait', seconds)
What the scene does at once but takes time in the world (a lock closing, a head seating) has NO duration here unless
the caller states one in `dwell` {'lock': s, 'unlock': s, 'seat': s}: a missing one is reported as not stated and the
task's time is then a lower bound, said so. During a stated dwell the arm holds and the clock runs.
"""
import math


def _acc():
    return dict(n=0, sq=0.0, ab=0.0, peak_t=0.0, peak_w=0.0, moving=0, moved=0.0, peak_at=None)


def run(ts, steps, poses, dwell, moving_rad_s, settle_s, settled_rad, work_timeout_s, watch=None):
    """ts: ToolScene. poses: {name: pose}. dwell: see the module text (a key left out = not stated).
    moving_rad_s: the speed above which a joint counts as moving. After a move the scene runs until every joint is
    within settled_rad of the pose, at most settle_s (a joint not there by then is reported, the task goes on).
    work_timeout_s: the longest a spindle is given to seat its screw. watch(ts, step): called after every world
    step with the step under way (to record what the world alone knows, a tool point say).
    -> dict(steps=[...], joints={joint: totals}, spindle=..., time_s, lower_bound, not_stated=[...])."""
    for k, v in (('moving_rad_s', moving_rad_s), ('settle_s', settle_s), ('settled_rad', settled_rad), ('work_timeout_s', work_timeout_s)):
        if v is None or not v > 0:
            raise ValueError('tool_task.run: state %s (above 0)' % k)
    arm = ts.arm
    joints = arm.joints
    tot = {j: _acc() for j in joints}
    last = dict(arm.pose())
    t_last = [arm.now()]
    spin = dict(running_s=0.0, sq=0.0, n=0, peak_w=0.0, peak_t=0.0, turned_rad=0.0)
    rows, missing = [], []
    cur = {}
    still = {j: dict(s=0.0, ab=0.0, pk=0.0, t0=None, best=None) for j in joints}     # the stretch a joint stands still under way

    def still_end(j):
        st_ = still[j]
        if st_['s'] > 0 and (st_['best'] is None or st_['s'] > st_['best']['seconds']):
            st_['best'] = dict(seconds=st_['s'], mean_abs_torque_nm=st_['ab'] / st_['s'], peak_torque_nm=st_['pk'], from_s=st_['t0'])
        st_.update(s=0.0, ab=0.0, pk=0.0, t0=None)
    now_step = [None]
    t_begin = [arm.now()]

    def tick(_s=None):
        t = arm.now()
        dt = t - t_last[0]
        t_last[0] = t
        q = arm.pose()
        for j in joints:
            w = (q[j] - last[j]) / dt if dt > 0 else 0.0
            u = arm.loops[j].output
            for a in (tot[j], cur[j]):
                a['n'] += 1
                a['sq'] += u * u
                a['ab'] += abs(u)
                a['peak_t'] = max(a['peak_t'], abs(u))
                if abs(w) > a['peak_w']:
                    a['peak_w'], a['peak_at'] = abs(w), t
                a['moving'] += abs(w) > moving_rad_s
                a['moved'] += abs(q[j] - last[j])
            if dt > 0:
                if abs(w) > moving_rad_s:
                    still_end(j)
                else:
                    z = still[j]
                    if z['t0'] is None:
                        z['t0'] = t - dt - t_begin[0]
                    z['s'] += dt
                    z['ab'] += abs(u) * dt
                    z['pk'] = max(z['pk'], abs(u))
            last[j] = q[j]
        if watch:
            watch(ts, now_step[0])
        sp = ts.spindle_now()
        if sp is not None:
            spin['running_s'] += dt
            spin['n'] += 1
            spin['sq'] += sp['torque_nm'] ** 2
            spin['peak_w'] = max(spin['peak_w'], abs(sp['speed_rad_s']))
            spin['peak_t'] = max(spin['peak_t'], abs(sp['torque_nm']))
            spin['turned_rad'] += abs(sp['speed_rad_s']) * dt

    def hold(what, keys):
        """The dwells of one step: run the stated ones, list the others."""
        gone = 0.0
        for k in keys:
            if dwell.get(k) is None:
                missing.append('%s: how long a %s takes' % (what, k))
            else:
                ts.run(arm.now() + dwell[k], tick)
                gone += dwell[k]
        return gone

    def close(step, t0, answer, **more):
        dt_step = (arm.now() - t0)
        n = max(cur[joints[0]]['n'], 1)
        tick_s = dt_step / n if n else 0.0
        rows.append(dict(step=step, start_s=t0, seconds=dt_step, answer=answer,
                         joints={j: dict(moving_s=cur[j]['moving'] * tick_s, peak_speed_rad_s=cur[j]['peak_w'],
                                         rms_torque_nm=math.sqrt(cur[j]['sq'] / n), peak_torque_nm=cur[j]['peak_t'],
                                         peak_speed_after_s=None if cur[j]['peak_at'] is None else cur[j]['peak_at'] - t0,
                                         moved_rad=cur[j]['moved']) for j in joints}, **more))

    t_begin[0] = arm.now()
    for st in steps:
        cur = {j: _acc() for j in joints}
        now_step[0] = st
        t0, kind = arm.now(), st[0]
        if kind in ('move', 'path'):
            target = poses[st[1]] if kind == 'move' else st[1][-1]
            r = (ts.move(target, st[2], st[3] if len(st) > 3 else 'line') if kind == 'move'
                 else ts.follow(st[1], st[2], st[3] if len(st) > 3 else 'line'))
            off = None
            if r == 'applied':
                ts.run(arm.now() + st[2], tick)
                t_end = arm.now() + settle_s
                while arm.now() < t_end - 1e-12:
                    q = arm.pose()
                    off = max(abs(q[j] - target[j]) for j in joints)
                    if off <= settled_rad and not arm.ramp:
                        break
                    ts.step()
                    tick()
            # a move that was taken and then ended before its end (a guard's trip, a board restarting) says so: `answer` is
            # only what the arm said when it was asked
            close(st if kind == 'move' else ('path', len(st[1]), st[2]), t0, r, settled=off is not None and off <= settled_rad, off_rad=off,
                  stopped=(arm.stopped or None) if r == 'applied' else None)
        elif kind in ('take', 'put_down'):
            r = getattr(ts, kind)(st[1])
            if r['ok']:
                hold(kind, ('seat', 'lock', 'unlock') if kind == 'put_down' else ('lock', 'unlock'))
            close(st, t0, r)
        elif kind == 'work':
            if not ts.at(st[1]):                # the seating and the locks come before the spindle turns
                hold('work', ('seat', 'lock') + (('unlock',) if st[4] else ()))
            r = ts.work(st[1], st[2], st[3], st[4])
            seated = False
            if r['ok']:
                t_end = arm.now() + work_timeout_s
                while arm.now() < t_end - 1e-12:
                    ts.step()
                    tick()
                    sp = ts.spindle_now()
                    if sp and sp['at_limit'] and abs(sp['speed_rad_s']) < 1e-2:
                        seated = True
                        break
            close(st, t0, r, seated=seated)
        elif kind == 'finish':
            r = ts.finish(st[1])
            if r['ok']:
                hold('finish', ('lock', 'unlock'))
            close(st, t0, r)
        elif kind == 'wait':
            ts.run(arm.now() + st[1], tick)
            close(st, t0, 'waited')
        else:
            raise ValueError('tool_task.run: no step kind %r' % (kind,))
    total = arm.now() - t_begin[0]
    for j in joints:
        still_end(j)
    n = max(tot[joints[0]]['n'], 1)
    tick_s = total / n
    return dict(steps=rows, time_s=total, lower_bound=bool(missing), not_stated=sorted(set(missing)),
                joints={j: dict(moving_s=tot[j]['moving'] * tick_s, holding_s=total - tot[j]['moving'] * tick_s,
                                peak_speed_rad_s=tot[j]['peak_w'], rms_torque_nm=math.sqrt(tot[j]['sq'] / n),
                                mean_abs_torque_nm=tot[j]['ab'] / n, peak_torque_nm=tot[j]['peak_t'], moved_rad=tot[j]['moved'],
                                longest_still=still[j]['best'])
                        for j in joints},
                spindle=dict(running_s=spin['running_s'], rms_torque_nm=math.sqrt(spin['sq'] / spin['n']) if spin['n'] else None,
                             peak_torque_nm=spin['peak_t'] if spin['n'] else None, peak_speed_rad_s=spin['peak_w'] if spin['n'] else None,
                             turned_rad=spin['turned_rad']),
                moving_rad_s=moving_rad_s,
                note='torques are the loops\' outputs (what each drive is asked for); a joint counts as moving above moving_rad_s; '
                     'holding_s is the rest of the task; longest_still is the longest single stretch a joint stood still (seconds, the mean and '
                     'peak of what its drive was asked for over it, and when it began), None for a joint that never stood')


def feed_steps(wire_feed_answer, lay_length_m, feed_speed_m_s, dwell):
    """One feed of a wire as timed steps, from tool_heads.wire_feed's answer: feed the length to lay, strip, feed on to
    the cut place, cut. feed_speed_m_s: the feed drive's (the physics side's figure; None = not stated).
    dwell: {'strip': s, 'cut': s}, a missing one is not stated. -> [{step, seconds or None, length_m}], the total where
    every part is known, and what is not stated."""
    if not lay_length_m > 0:
        raise ValueError('feed_steps: a length to lay, above 0')
    cut = wire_feed_answer.get('cut')
    rows, missing = [], []

    def feed(what, length):
        sec = None if feed_speed_m_s is None else length / feed_speed_m_s
        if sec is None:
            missing.append('the feed drive\'s speed')
        rows.append(dict(step=what, length_m=length, seconds=sec))

    def stop(what):
        if dwell.get(what) is None:
            missing.append('how long a %s takes' % what)
        rows.append(dict(step=what, length_m=0.0, seconds=dwell.get(what)))

    feed('feed through the guide', lay_length_m)
    if 'strip' in wire_feed_answer['operations']:
        stop('strip')
        if cut is None or cut.get('feed_between_strip_and_cut_m') is None:
            missing.append('how far the wire is fed between strip and cut (no cut place stated)')
            rows.append(dict(step='feed on to the cut place', length_m=None, seconds=None))
        else:
            feed('feed on to the cut place', cut['feed_between_strip_and_cut_m'])
    stop('cut')
    known = all(r['seconds'] is not None for r in rows)
    return dict(steps=rows, seconds=sum(r['seconds'] for r in rows) if known else None, not_stated=sorted(set(missing)))
