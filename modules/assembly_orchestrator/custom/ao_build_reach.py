"""
@module assembly_orchestrator.custom.ao_build_reach

Can this two-armed robot follow every movement of a build plan (shelving.custom.printed_unit_build)? Each step is a straight way of the tool point, with the
direction it points and, for a part held in the jaw, the direction the jaw closes; the joints must follow it from beginning to end without a jump, inside
their limits. Then the torque that holds the part is compared with what the joints are stated to give. Needs mujoco.

  ways(plan, handling, at, tool_mm)    -> [dict(step, arm-free: points [(position m, points along, jaw closes along or None)], mass_kg)]
  Hand(arm, jaw_axis)                  the arm's inverse kinematics with the jaw's direction        follow(hand, way)  -> joints along the way or None
  judge(hands, plan_ways, rated)       -> per step which arm can, and the greatest share of a joint's rating

  Around(arm, bodies)                  what the arm may not touch: boxes set for each step (placed parts, fixture, table) and its own other links; clear(q) -> '' or the
                                       pair that meets, the jaw standing open by `open_rad`

  carry(hand, around, q_from, q_to, rng)   a way for the arm with its part from one pose to another, clear of everything, or None

NOT here: the two arms working at once; how a head is changed; how a part is gripped without slipping; time, speed and what swings.
"""
import math

import numpy as np

WAYPOINTS = 9
JUMP_RAD = 0.6            # a joint may not turn further than this between two neighbouring points of a way
POS_TOL_M, DIR_TOL = 5e-4, math.radians(0.5)


def ways(plan, at, tool_mm, grip_below_mm):
    """at: dict(origin_m: where the build frame's origin lies, yaw_deg: how it is turned). tool_mm: from the tool point to the bit's end of the driver head.
    grip_below_mm: how far past a part's edge the jaw holds it. Parts are held at their upper edge, from above; a `level` one along its
    way, `by` its last edge or two of its holes. Finger tips reach 8 mm beyond the working point."""
    from shelving.custom.printed_unit_build import to_build
    c, s = math.cos(math.radians(at['yaw_deg'])), math.sin(math.radians(at['yaw_deg']))
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    o = np.asarray(at['origin_m'], float)
    out = []
    for q in plan:
        if q['kind'] not in ('place', 'drive', 'push'):
            continue
        way = R @ np.array(to_build(q['way']), float)
        if q['kind'] == 'drive':
            end = o + R @ np.array(to_build(q['at']), float) / 1000.0 - way * tool_mm / 1000.0
            start, points, jaw, kg = end - way * 0.06, way, None, q.get('head_kg', 0.0)
        elif q['kind'] == 'push':                            # with the closed jaw, on the edge it held before
            end = o + R @ np.array(to_build(q['at']), float) / 1000.0
            start, points, jaw, kg = end - way * q['travel_mm'] / 1000.0, way, R @ np.array([0, 0, 1.0]), 0.0
        else:
            points = way if q.get('level') else np.array([0, 0, -1.0])
            end = o + R @ np.array(to_build(q['hold']), float) / 1000.0 + points * {'edge': 0.0, 'holes': -2.0}.get(q.get('by'), grip_below_mm) / 1000.0
            start = end - way * q['travel_mm'] / 1000.0
            jaw, kg = R @ np.array(to_build(q['jaw']), float), q['mass_kg']
        out.append(dict(step=q['name'], points=[(start + (end - start) * k / (WAYPOINTS - 1.0), points, jaw) for k in range(WAYPOINTS)], mass_kg=kg))
    return out


class Hand:
    def __init__(self, arm, jaw_local, seed, longer_mm=0.0, aside_mm=0.0):
        """longer_mm: how far the working point lies beyond the model's own tool point, along the tool (long finger tips, a head); aside_mm: how far beside it,
        square to the tool and to the way the jaw closes."""
        self.aside = aside_mm / 1000.0
        self.a, self.jaw, self.rng, self.longer = arm, np.asarray(jaw_local, float), np.random.default_rng(seed), longer_mm / 1000.0
        self.body = int(arm.m.site_bodyid[arm.site])
        self.lo, self.hi = np.asarray(arm.lo, float), np.asarray(arm.hi, float)

    def _state(self, q):
        a = self.a
        a.d.qpos[a.qadr] = q
        a.mj.mj_kinematics(a.m, a.d)
        a.mj.mj_comPos(a.m, a.d)
        R = a.d.site_xmat[a.site].reshape(3, 3)
        z = R @ np.asarray(a.axis_local, float)
        y = R @ self.jaw
        return a.d.site_xpos[a.site] + z * self.longer + np.cross(y, z) * self.aside, z, y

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
            a.mj.mj_jac(a.m, a.d, jp, jr, x, self.body)
            J = np.vstack([jp[:, a.dadr], jr[:, a.dadr] * 0.2])
            if jaw is None:                                  # turning about the tool's own axis is free
                P = np.eye(3) - np.outer(along, along)
                J[3:] = P @ J[3:]
            e = np.concatenate([np.clip(ep, -0.05, 0.05), np.clip(er, -0.3, 0.3) * 0.2])
            dq = J.T @ np.linalg.solve(J @ J.T + 1e-4 * np.eye(6), e)
            q = np.clip(q + np.clip(dq, -0.25, 0.25), self.lo, self.hi)
        return None

    def holding(self, q, kg):
        """Joint torques that hold the arm and kg at the working point, at rest."""
        a = self.a
        tau = a.holding_torque(q, None)
        jp = np.zeros((3, a.m.nv))
        a.mj.mj_jac(a.m, a.d, jp, None, self._state(q)[0], self.body)
        return tau - jp[:, a.dadr].T @ (kg * np.asarray(a.m.opt.gravity))

    def follow(self, way, tries, clear=None):
        """clear(q) -> '' if nothing is touched, else what; the last thing met is kept in self.met"""
        self.met = 'no pose reaches it'
        for t in range(tries):
            q = (self.lo + self.hi) / 2.0 if t == 0 else self.rng.uniform(self.lo, self.hi)
            q = self.solve(way['points'][-1], q)             # begin at the place, where it is tightest
            if q is None:
                continue
            hit = clear(q) if clear else ''
            if hit:
                self.met = hit
                continue
            path = [q]
            for target in way['points'][-2::-1]:
                n = self.solve(target, path[-1], 40)
                if n is None or np.abs(n - path[-1]).max() > JUMP_RAD:
                    self.met = 'cannot follow the way'
                    break
                hit = clear(n) if clear else ''
                if hit:
                    self.met = hit
                    break
                path.append(n)
            else:
                return path[::-1]
        return None


class Around:
    def __init__(self, arm, own_prefix, open_joints):
        """own_prefix: the names of this arm's moving bodies begin with it. open_joints: {finger joint: rad when the jaw stands open}."""
        a, mj = arm, arm.mj
        self.a, m = arm, arm.m
        name = lambda b: mj.mj_id2name(m, mj.mjtObj.mjOBJ_BODY, b) or ''
        self.own = [g for g in range(m.ngeom) if name(m.geom_bodyid[g]).startswith(own_prefix) and (m.geom_contype[g] or m.geom_conaffinity[g]) and m.body_weldid[m.geom_bodyid[g]] != 0]
        self.spare = [mj.mj_name2id(m, mj.mjtObj.mjOBJ_GEOM, 'spare%d' % k) for k in range(100)]
        self.spare = [g for g in self.spare if g >= 0]
        self.label, self.used, self.name = {}, [], name
        self.fingers = {m.jnt_qposadr[mj.mj_name2id(m, mj.mjtObj.mjOBJ_JOINT, j)]: v for j, v in open_joints.items()}
        self.clear((arm.lo + arm.hi) / 2.0)
        self.boxes([])

    def boxes(self, items):
        """items: [(label, centre m, half sizes m, 3 x 3 turn)]"""
        m, d = self.a.m, self.a.d
        if len(items) > len(self.spare) - 2:
            raise ValueError('Around: %d boxes, room for %d' % (len(items), len(self.spare)))
        self.used, self.label = self.spare[:len(items)], {}
        for g, (label, c, half, R) in zip(self.spare, items):
            q = np.zeros(4)
            self.a.mj.mju_mat2Quat(q, np.asarray(R, float).ravel())
            m.geom_pos[g], m.geom_size[g], m.geom_quat[g] = c, half, q
            m.geom_rbound[g] = float(np.linalg.norm(half))
            m.geom_aabb[g] = np.concatenate([np.zeros(3), half])
            self.label[g] = label

    def carries(self, hand, bars):
        """What sits on the arm's end, as bars that move with it: [(from_mm, to_mm along the tool, measured from the working point, + beyond it; wide_mm;
        thick_mm; off_mm: how far off the middle the way the jaw closes; aside_mm)]. hand: whose working point. [] = nothing."""
        self.bars = (hand, [(np.array([w, t, b - a]) / 2000.0, (a + b) / 2000.0, off / 1000.0, side / 1000.0) for a, b, w, t, off, side in bars])

    def holds(self, hand, q=None, centre=None, half=None, turn=None, against_boxes=True):
        """The part in the jaw, as a box that moves with the hand: given where it is (centre m, half sizes, 3 x 3 turn) when the arm stands at q. It may touch neither the
        robot (this arm's own jaw apart) nor, if against_boxes, what is set around. holds(None) = empty hand."""
        self.part = None
        if hand is not None:
            x, z, y = hand._state(q)
            R = np.stack([np.cross(y, z), y, z], axis=1)
            m = self.a.m
            jaw = [g for g in self.own if '_ee_' in self.name(m.geom_bodyid[g])]
            robot = [g for g in range(m.ngeom) if g not in jaw and g not in self.spare and g != self.a.floor and (m.geom_contype[g] or m.geom_conaffinity[g])]
            self.part = (hand, R.T @ (np.asarray(centre, float) - x), R.T @ np.asarray(turn, float), np.asarray(half, float), robot, against_boxes)

    def _part_meets(self, q, margin):
        hand, c, T, half, robot, boxes = self.part
        a, m, d = self.a, self.a.m, self.a.d
        x, z, y = hand._state(q)
        R = np.stack([np.cross(y, z), y, z], axis=1)
        quat, g = np.zeros(4), self.spare[-2]
        a.mj.mju_mat2Quat(quat, (R @ T).ravel())
        m.geom_pos[g], m.geom_quat[g], m.geom_size[g], m.geom_rbound[g] = x + R @ c, quat, half, float(np.linalg.norm(half))
        m.geom_aabb[g] = np.concatenate([np.zeros(3), half])
        a.mj.mj_kinematics(m, d)
        for b in robot + (self.used if boxes else []):
            if np.linalg.norm(d.geom_xpos[g] - d.geom_xpos[b]) < m.geom_rbound[g] + m.geom_rbound[b] + margin and a.mj.mj_geomDistance(m, d, g, b, 0.05, None) < margin:
                return 'the part it holds meets %s' % (self.label.get(b) or self.name(m.geom_bodyid[b]) or 'the pedestal')
        return ''

    def clear(self, q, margin=0.0):
        a, m, d = self.a, self.a.m, self.a.d
        d.qpos[:] = m.qpos0
        d.qpos[a.qadr] = q
        for adr, v in self.fingers.items():
            d.qpos[adr] = v
        a.mj.mj_forward(m, d)
        for g in self.own:
            for b in self.used:
                if np.linalg.norm(d.geom_xpos[g] - d.geom_xpos[b]) < m.geom_rbound[g] + m.geom_rbound[b] + margin:
                    if a.mj.mj_geomDistance(m, d, g, b, 0.05, None) < margin:
                        return '%s meets %s' % (self.name(m.geom_bodyid[g]), self.label[b])
        if getattr(self, 'part', None):
            hit = self._part_meets(q, margin)
            if hit:
                return hit
        hand, bars = getattr(self, 'bars', (None, []))
        if bars:
            x, z, y = hand._state(q)
            y = y - z * (y @ z)
            y = y / np.linalg.norm(y)
            side = np.cross(y, z)
            quat, g = np.zeros(4), self.spare[-1]
            a.mj.mju_mat2Quat(quat, np.stack([side, y, z], axis=1).ravel())
            for half, along, off, aside in bars:
                m.geom_pos[g], m.geom_quat[g], m.geom_size[g], m.geom_rbound[g] = x + z * along + y * off + side * aside, quat, half, float(np.linalg.norm(half))
                m.geom_aabb[g] = np.concatenate([np.zeros(3), half])
                a.mj.mj_kinematics(m, d)
                for b in self.used:
                    if a.mj.mj_geomDistance(m, d, g, b, 0.05, None) < margin:
                        return 'the tool meets %s' % self.label[b]
        for c in d.contact[:d.ncon]:
            if c.dist < -1e-4:
                x, y = self.name(m.geom_bodyid[c.geom1]), self.name(m.geom_bodyid[c.geom2])
                if c.geom1 in self.own or c.geom2 in self.own:
                    return '%s meets %s' % (x or 'the floor', y or 'the floor')
        return ''


def carry(hand, around, q_from, q_to, rng, step=0.12, nodes=1500):
    """Two trees grown towards one another (RRT-connect) in the joints, every `step` rad looked at. -> [q, ...] from q_from to q_to, or None: not found within `nodes`,
    which does not prove there is none."""
    free = lambda q: not around.clear(q)

    def toward(a, b):
        """As far as it goes from a straight towards b. -> (last free pose, reached)"""
        n = max(1, int(np.ceil(np.abs(b - a).max() / step)))
        last = a
        for k in range(1, n + 1):
            q = a + (b - a) * k / n
            if not free(q):
                return last, False
            last = q
        return last, True
    if not free(q_from) or not free(q_to):
        return None
    trees = [([np.asarray(q_from, float)], [-1]), ([np.asarray(q_to, float)], [-1])]
    for k in range(nodes):
        (qs, up), (other, up2) = trees[k % 2], trees[1 - k % 2]
        goal = other[0] if k < 2 or rng.random() < 0.2 else rng.uniform(hand.lo, hand.hi)
        i = int(np.argmin([np.abs(q - goal).max() for q in qs]))
        reach = qs[i] + (goal - qs[i]) * min(1.0, 0.8 / max(1e-9, np.abs(goal - qs[i]).max()))
        new, _ = toward(qs[i], reach)
        if np.abs(new - qs[i]).max() < 1e-6:
            continue
        qs.append(new)
        up.append(i)
        j = int(np.argmin([np.abs(q - new).max() for q in other]))
        end, met = toward(other[j], new)
        if met:
            half = []
            for tree, start in (((qs, up), len(qs) - 1), ((other, up2), j)):
                line, at = [], start
                while at >= 0:
                    line.append(tree[0][at])
                    at = tree[1][at]
                half.append(line[::-1])
            a, b = half[0], half[1]
            path = a + b[::-1]
            return path if k % 2 == 0 else path[::-1]
        if np.abs(end - other[j]).max() > 1e-6:
            other.append(end)
            up2.append(j)
    return None


#: econ's tools of 2026-12-30 for OpenArm v2, designed and computed, not made (jgn-grip-tips, jgn-driver-head)
TIPS = dict(longer_mm=90.0, aside_mm=18.2, beyond=7.5, long=92.8, thick=6.0, wide=14.0, sleeve=(-85.0, -46.0, 18.0, 23.0), jaw_n=26.0, turning_kg_mm=9.9)
HEAD = dict(longer_mm=113.0, slim=(75.0, 25.0), motor=(38.0, 39.3), mass_kg=0.30)


def finger_bars(grip_mm, spread=False):
    """The two finger tips with their sleeves, standing open round a part of grip_mm (2 mm of air a side) or, spread, in two holes grip_mm apart."""
    t, out = TIPS, []
    for s in (1, -1):
        off = s * (grip_mm / 2.0 if spread else grip_mm / 2.0 + 2.0 + t['thick'] / 2.0)
        out.append((t['beyond'] - t['long'], t['beyond'], t['wide'], t['thick'] if not spread else 11.8, off, 0.0))
        out.append((*t['sleeve'][:2], t['sleeve'][2], t['sleeve'][3], off + s * (t['sleeve'][3] - t['thick']) / 2.0, 0.0))
    return out


def head_bars():
    h = HEAD
    return [(-h['slim'][0], -2.0, h['slim'][1], h['slim'][1], 0.0, 0.0), (-h['slim'][0] - h['motor'][0], -h['slim'][0], h['motor'][1], h['motor'][1], 0.0, 0.0)]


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
            used = max(float(np.max(np.abs(h.holding(q, w['mass_kg'])) / np.asarray(rated))) for q in (path[0], path[len(path) // 2], path[-1]))
            if best['arm'] is None or used < best['used']:
                best = dict(arm=name, used=used)
        out[w['step']] = best
    return out
