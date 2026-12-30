"""
@module assembly_orchestrator.custom.ao_build_reach

Can this two-armed robot follow every movement of a build plan (shelving.custom.printed_unit_build)? Each step is a straight way of the tool point, with the
direction it points and, for a part held in the jaw, the direction the jaw closes; the joints must follow it from beginning to end without a jump, inside
their limits. Then the torque that holds the part is compared with what the joints are stated to give. Needs mujoco.

  ways(plan, handling, at, tool_mm)    -> [dict(step, arm-free: points [(position m, points along, jaw closes along or None)], mass_kg)]
  Hand(arm, jaw_axis)                  the arm's inverse kinematics with the jaw's direction        follow(hand, way)  -> joints along the way or None
  judge(hands, plan_ways, rated)       -> per step which arm can, and the greatest share of a joint's rating

NOT here: the arms, the table, the fixture and the parts running into one another; how a head is changed; how a part is gripped without slipping.
"""
import math

import numpy as np

WAYPOINTS = 9
JUMP_RAD = 0.6            # a joint may not turn further than this between two neighbouring points of a way
POS_TOL_M, DIR_TOL = 5e-4, math.radians(0.5)


def ways(plan, at, tool_mm, grip_below_mm):
    """at: dict(origin_m: where the build frame's origin lies, yaw_deg: how it is turned). tool_mm: from the tool point to the bit's end of the driver head.
    grip_below_mm: how far past a part's edge the jaw holds it. Parts are held at their upper edge, from above; a `level` one by its last edge, along its way."""
    from shelving.custom.printed_unit_build import to_build
    c, s = math.cos(math.radians(at['yaw_deg'])), math.sin(math.radians(at['yaw_deg']))
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    o = np.asarray(at['origin_m'], float)
    out = []
    for q in plan:
        if q['kind'] not in ('place', 'drive'):
            continue
        way = R @ np.array(to_build(q['way']), float)
        if q['kind'] == 'drive':
            end = o + R @ np.array(to_build(q['at']), float) / 1000.0 - way * tool_mm / 1000.0
            start, points, jaw, kg = end - way * 0.06, way, None, q.get('head_kg', 0.0)
        else:
            points = way if q.get('level') else np.array([0, 0, -1.0])
            end = o + R @ np.array(to_build(q['hold']), float) / 1000.0 + points * grip_below_mm / 1000.0
            start = end - way * q['travel_mm'] / 1000.0
            jaw, kg = R @ np.array(to_build(q['jaw']), float), q['mass_kg']
        out.append(dict(step=q['name'], points=[(start + (end - start) * k / (WAYPOINTS - 1.0), points, jaw) for k in range(WAYPOINTS)], mass_kg=kg))
    return out


class Hand:
    def __init__(self, arm, jaw_local, seed):
        self.a, self.jaw, self.rng = arm, np.asarray(jaw_local, float), np.random.default_rng(seed)
        self.lo, self.hi = np.asarray(arm.lo, float), np.asarray(arm.hi, float)

    def _state(self, q):
        a = self.a
        a.d.qpos[a.qadr] = q
        a.mj.mj_kinematics(a.m, a.d)
        a.mj.mj_comPos(a.m, a.d)
        R = a.d.site_xmat[a.site].reshape(3, 3)
        return a.d.site_xpos[a.site].copy(), R @ np.asarray(a.axis_local, float), R @ self.jaw

    def solve(self, target, q, iters=80):
        a, (p, along, jaw) = self.a, target
        jp, jr = np.zeros((3, a.m.nv)), np.zeros((3, a.m.nv))
        for _ in range(iters):
            x, z, y = self._state(q)
            ep, er = p - x, np.cross(z, along)
            if z @ along < 0:
                er = er / max(1e-9, np.linalg.norm(er))
            if jaw is not None:
                er = er + along * (np.cross(y, jaw * (1.0 if y @ jaw >= 0 else -1.0)) @ along)
            if np.linalg.norm(ep) < POS_TOL_M and np.linalg.norm(er) < DIR_TOL and z @ along > 0:
                return q
            a.mj.mj_jacSite(a.m, a.d, jp, jr, a.site)
            J = np.vstack([jp[:, a.dadr], jr[:, a.dadr] * 0.2])
            if jaw is None:                                  # turning about the tool's own axis is free
                P = np.eye(3) - np.outer(along, along)
                J[3:] = P @ J[3:]
            e = np.concatenate([np.clip(ep, -0.05, 0.05), np.clip(er, -0.3, 0.3) * 0.2])
            dq = J.T @ np.linalg.solve(J @ J.T + 1e-4 * np.eye(6), e)
            q = np.clip(q + np.clip(dq, -0.25, 0.25), self.lo, self.hi)
        return None

    def follow(self, way, tries):
        for t in range(tries):
            q = (self.lo + self.hi) / 2.0 if t == 0 else self.rng.uniform(self.lo, self.hi)
            q = self.solve(way['points'][-1], q)             # begin at the place, where it is tightest
            if q is None:
                continue
            path = [q]
            for target in way['points'][-2::-1]:
                n = self.solve(target, path[-1], 40)
                if n is None or np.abs(n - path[-1]).max() > JUMP_RAD:
                    break
                path.append(n)
            else:
                return path[::-1]
        return None


def judge(hands, plan_ways, rated, tries):
    """hands: {name: Hand}. rated: N m by joint. -> {step: dict(arm or None, used: greatest share of a joint's rating at any point of the way, by the arm that
    needs least)}"""
    out = {}
    for w in plan_ways:
        best = dict(arm=None, used=None)
        for name, h in hands.items():
            path = h.follow(w, tries)
            if path is None:
                continue
            used = max(float(np.max(np.abs(h.a.holding_torque(q, w['mass_kg'])) / np.asarray(rated))) for q in (path[0], path[len(path) // 2], path[-1]))
            if best['arm'] is None or used < best['used']:
                best = dict(arm=name, used=used)
        out[w['step']] = best
    return out
