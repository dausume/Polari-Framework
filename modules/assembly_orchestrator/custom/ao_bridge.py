"""
@module assembly_orchestrator.custom.ao_bridge

ao-4c stage 1 (ASSEMBLY_ORCHESTRATOR_PLAN): two worlds in ONE engine, stepped in lockstep, as one paired space.

  real   the world that plays reality (simReal). Control inputs go here. Only its drive readings (and, later, its
         cameras) come out.
  twin   the world agents read. It is given the SAME control inputs, so what it shows is the prediction of what
         those inputs do.

Both are materialsScience.engines.mujoco_engine.World objects (any object with the same methods works: set_ctrl,
step, readings, sample, ids, set_body_pose, scale_body_mass, get_state). One process holds both; MuJoCo needs no
second engine for this.

Each tick:
  1. the control inputs are checked by the real world and applied to both (refused by one = applied to neither);
  2. both step the same number of physics steps;
  3. the tick's paired space is built (ao_paired): every recorded body (sim = twin pose, real = real pose) and
     every drive's delivered force (sim = predicted, real = measured);
  4. ao_paired.check raises the events.
Stage 1 is state-only: body differences are read straight from the real world's state, which only a simReal space
allows (it is the ground truth a monitor will later be scored against). What a CAMERA could have seen of them is
stage 2 (the observational field decides); the force events are already what a drive would report.

Faults go to the real world only. Corrections go to the twin only.
"""
import numpy as np

from assembly_orchestrator.custom import ao_paired as P


class Bridge:
    def __init__(self, real, twin, steps_per_tick, tolerance=None, radius_m=None):
        """steps_per_tick: physics steps per control tick (the control period / the worlds' timestep).
        tolerance: {'position_m': ..., 'ratio': ..., 'force_floor': ...}; a missing entry leaves that comparison
        unjudged. force_floor: below this |predicted force| a ratio means nothing (both near zero) and the pair is
        compared by absolute difference against the same floor.
        radius_m: {body: bounding radius} for later line-of-sight use (optional)."""
        if list(real.ids) != list(twin.ids):
            raise ValueError('the two worlds do not record the same bodies')
        if set(real.actuators()) != set(twin.actuators()):
            raise ValueError('the two worlds do not have the same actuators')
        if steps_per_tick < 1:
            raise ValueError('steps_per_tick must be at least 1')
        self.real, self.twin, self.n = real, twin, int(steps_per_tick)
        self.tol = dict(tolerance or {})
        self.radius = dict(radius_m or {})
        self.tick_no = 0
        self.faults, self.log = [], []

    # ---- one control tick
    def tick(self, ctrl=None, twin_ctrl=None):
        """Apply control inputs (or keep the held ones), step both worlds, compare. -> dict(ok, tick, time_s,
        events, space, readings) where readings is the REAL side's drive readings (what firmware would report).
        twin_ctrl: what the twin's drives get when that differs from the real ones (each world has its own
        simulated device closing its own loop on the same command object); None = the same as `ctrl`."""
        before = None
        if ctrl:
            # what the real side holds now, so a refusal by the twin can be undone: refused by one = applied to neither
            held = self.real.readings()['drives']
            before = {k: held[k]['ctrl'] for k in ctrl if k in held and 'ctrl' in held[k]}
            r = self.real.set_ctrl(ctrl)
            if not r['ok']:
                return dict(ok=False, error=r['error'])
        tc = ctrl if twin_ctrl is None else twin_ctrl
        if tc:
            t = self.twin.set_ctrl(tc)
            if not t['ok']:           # kept so the two never diverge silently
                why = 'the twin refused its control input: %s' % t['error']
                if ctrl:
                    back = self.real.set_ctrl(before) if before and len(before) == len(ctrl) else dict(ok=False, error='what it held before is not known')
                    if not back['ok']:
                        why += '; THE REAL SIDE KEEPS THE NEW INPUT (it could not be put back: %s)' % back['error']
                return dict(ok=False, error=why)
        for _ in range(self.n):
            self.real.step()
            self.twin.step()
        self.tick_no += 1
        sp = self.space()
        chk = P.check(sp)
        row = dict(ok=True, tick=self.tick_no, time_s=sp['time_s'], events=chk['events'], unjudged=chk['unjudged'],
                   space=sp, readings=self.real.readings())
        self.log.append(dict(tick=self.tick_no, time_s=sp['time_s'], events=chk['events']))
        return row

    def space(self):
        """The current paired space of the two worlds."""
        rr, tr = self.real.readings(), self.twin.readings()
        rs, ts = self.real.sample(), self.twin.sample()
        objs = []
        for k, b in enumerate(self.real.ids):
            mk = lambda fr: dict(part_ref=b, position_m=[float(x) for x in fr[1 + k][:3]],
                                 quaternion=[float(x) for x in fr[1 + k][3:7]], r_m=self.radius.get(b, 0.0))
            objs.append(P.paired('body', b, mk(ts), mk(rs), dict(position_m=self.tol.get('position_m'))))
        floor = self.tol.get('force_floor')
        for name in rr['drives']:
            pred, meas = tr['drives'][name]['force'], rr['drives'][name]['force']
            tol = dict(ratio=self.tol.get('ratio'))
            if floor is not None and abs(pred) < floor:
                # near-zero prediction: a ratio is meaningless, so compare both as 'within the floor of each other'
                pred, meas = floor, floor + abs(meas - tr['drives'][name]['force'])
            objs.append(P.paired('load', 'drive:%s' % name, pred, meas, tol))
        return P.space(objs, 'simreal', time_s=rr['time_s'])

    def agent_view(self):
        """What an agent reads: the twin's side only, plus the twin's predicted drive state."""
        return dict(objects=P.agent_view(self.space()), drives=self.twin.readings()['drives'])

    # ---- faults (real only) and corrections (twin only)
    def fault_move(self, body, by_m):
        k = list(self.real.ids).index(body)
        p = np.asarray(self.real.sample()[1 + k][:3], float) + np.asarray(by_m, float)
        r = self.real.set_body_pose(body, pos_m=p)
        if r['ok']:
            self.faults.append(dict(kind='move_object', subject=body, tick=self.tick_no, by_m=list(by_m)))
        return r

    def fault_mass(self, body, factor):
        r = self.real.scale_body_mass(body, factor)
        if r['ok']:
            self.faults.append(dict(kind='scale_load', subject=body, tick=self.tick_no, factor=factor))
        return r

    def correct_body(self, body):
        """After an event: the twin takes the real pose of one free body."""
        k = list(self.real.ids).index(body)
        fr = self.real.sample()[1 + k]
        return self.twin.set_body_pose(body, pos_m=fr[:3], quat=fr[3:7])

    def correct_mass(self, body):
        """After a force event traced to a body: the twin takes the real mass scale."""
        want = getattr(self.real, 'mass_scale', {}).get(body, 1.0)
        have = getattr(self.twin, 'mass_scale', {}).get(body, 1.0)
        return self.twin.scale_body_mass(body, want / have) if want != have else {'ok': True, 'scale': have}

    def in_step(self):
        """Are the two worlds at the same time (lockstep kept)?"""
        return abs(self.real.readings()['time_s'] - self.twin.readings()['time_s']) < 1e-12
