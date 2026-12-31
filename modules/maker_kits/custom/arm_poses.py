"""
@module maker_kits.custom.arm_poses

Which drawers of a bench can an arm really serve, by poses of its joints instead of a straight line?

Dustin 2026-12-31: arms may ride purpose-made gantries through room left in the shelving, and a gantry "should be capable of locking in place ... so it only has to lift the arm
and then the arm only has to lift the load, and both do not move at the same time". So a carriage goes to a place and locks; everything asked of the arm at a drawer is asked from
that ONE place (or, counted apart, from two: one to open the drawer, one to take the trays).

  Poses(arm, fixed, body)        an arm row (mech_pulleys MechArmDefinition) sampled over all its driven joints but the first, which is solved exactly
  Poses.at(...)                  every sampled pose with the tip at a point, the hand's direction allowed, nothing struck
  serve(poses, base, turn, job)  can the arm at this place open the drawer and take every tray?

World: x along the bench, y out of the fronts (0 = front edge of the top), z up from the floor, mm.
@consumers maker_kits.arm_poses_selftest; kit_storage's search joins it with slice gan-1 (its knobs become a row then)
"""
import json
import math

import numpy as np

#: basis beside each value: BASIS
KNOBS = dict(tip_mm=212.0, step_deg=2.0, wrist_step_deg=3.0, near_mm=6.0, tilt_deg=15.0, hook_side_deg=20.0, jump_rad=0.6, air_mm=5.0, upper_r_mm=45.0, fore_r_mm=45.0, hand_r_mm=30.0, drive_r_mm=58.5,
             drive2_mm=[30.0, 220.0], drive4_mm=[30.0, 155.0], column_half_mm=100.0, grip_below_rim_mm=10.0, lift_out_mm=100.0, pull_steps=5, handle_out_mm=25.0)
BASIS = dict(tip_mm='from the wrist axis to the end of our narrow tray tips, measured in the maker\'s CAD (2026-12-31)', step_deg='chosen: how finely joints are sampled', wrist_step_deg='chosen', near_mm='chosen: a sampled pose this near counts as there; so every edge of reach is known to about this',
             tilt_deg='CHOSEN: a tray of loose parts may lean this much', hook_side_deg='CHOSEN: how far the hand may lean sideways while it hooks a drawer', jump_rad='chosen: no joint turns further between two neighbouring points of a way',
             air_mm='chosen: least air to anything', upper_r_mm='half of our 87 mm upper arm box', fore_r_mm='ESTIMATE: as the upper arm', hand_r_mm='ESTIMATE from the pinch gripper: 18 mm pivots and its links', drive_r_mm='half of 117 mm: rows MechArmJointDrive',
             drive2_mm='from, to along joint 2: row majd-openarm-a-rods-joint2', drive4_mm='from, to along joint 4: row majd-openarm-a-rods-joint4', column_half_mm='half of the 200 mm column of mas-gantry-arm-hung (mech_axis_specs); joint 1\'s plate is 130', grip_below_rim_mm='chosen: how far the tips go below a drawer\'s rim',
             lift_out_mm='a tray lifted this high is clear of its drawer (the highest is 100)', pull_steps='chosen', handle_out_mm='ASSUMED: a grip standing this far out of the front, at its top edge; no front has one drawn yet')
NOT_CHECKED = ['which way the jaws close against each tray (the arm has no last wrist joint)', 'what the carriage, its rails and its lock look like: only a column behind the arm\'s plate is kept clear', 'cables', 'the arm against itself', 'a gripper on any drawer front: the grip is assumed',
               'whether the arm can hold the load in these poses: weight and pull are judged apart', 'parts too large or heavy for one arm', 'the way of the arm between opening, taking and folding away', 'a tray against the walls round it']


def _rot(a, q):
    """turns about the unit axis a by the angles q: (n, 3, 3)"""
    a = np.asarray(a, float) / np.linalg.norm(a)
    X = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    s, c = np.sin(q)[:, None, None], np.cos(q)[:, None, None]
    return np.eye(3)[None] + s * X + (1 - c) * (X @ X)


class Poses:
    def __init__(self, arm, fixed=(), k=None):
        from scipy.spatial import cKDTree
        self.k = k = dict(KNOBS, **(k or {}))
        J = json.loads(arm['joints_json']) if isinstance(arm['joints_json'], str) else arm['joints_json']
        if any(any(abs(v) > 1e-9 for v in j['rpy_rad']) for j in J):
            raise ValueError('an arm whose joint frames are turned against each other is not read here')
        free = [i for i, j in enumerate(J) if j['name'] not in fixed]
        if free[0] != 0:
            raise ValueError('the first joint must be driven')
        self.joints, self.free = [J[i] for i in free], free
        last = free[-1]
        axes = [np.radians(np.arange(math.degrees(J[i]['lower_rad']), math.degrees(J[i]['upper_rad']) + 1e-6, k['wrist_step_deg'] if i == last else k['step_deg'])) for i in free[1:]]
        self.q = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, len(axes))
        n = len(self.q)
        R, p, at, turn = np.repeat(np.eye(3)[None], n, 0), np.zeros((n, 3)), [], []
        c = 0
        for i, j in enumerate(J):
            p = p + (R @ (np.asarray(j['origin_m'], float) * 1000.0))
            if i in free[1:]:
                R = R @ _rot(j['axis'], self.q[:, c])
                c += 1
            at.append(p)
            turn.append(R)
        self.axis = np.asarray(J[0]['axis'], float)
        self.origin = np.asarray(J[0]['origin_m'], float) * 1000.0
        name = {j['name']: i for i, j in enumerate(J)}
        s, e, w = name['joint2'], name['joint4'], name['joint6']
        self.dir = -turn[w][:, :, 2]
        self.tip = at[w] + self.dir * k['tip_mm']
        pts, rad, hand = [], [], []

        def add(q, r, h=0.0):
            pts.append(q), rad.append(r), hand.append(h)
        for f in (0.35, 0.7):
            add(at[s] + f * (at[e] - at[s]), k['upper_r_mm'])
        for f in (0.33, 0.67, 1.0):
            add(at[e] + f * (at[w] - at[e]), k['fore_r_mm'])
        for h in np.arange(45.0, k['tip_mm'], 40.0):                                        # how far above the tip
            add(self.tip - self.dir * h, k['hand_r_mm'], h)
        a2, a4 = np.asarray(J[s]['axis'], float), turn[e] @ np.asarray(J[e]['axis'], float)
        for v in np.linspace(k['drive2_mm'][0] + k['drive_r_mm'] / 2, k['drive2_mm'][1] - k['drive_r_mm'] / 2, 3):
            add(at[s] + a2 * v, k['drive_r_mm'])
        for v in np.linspace(k['drive4_mm'][0] + k['drive_r_mm'] / 2, k['drive4_mm'][1] - k['drive_r_mm'] / 2, 3):
            add(at[e] + a4 * v, k['drive_r_mm'])
        self.pts, self.rad, self.hand = np.stack(pts, 1), np.array(rad), np.array(hand)
        # a frame round the first joint: along its axis, and round it
        u = np.array([0.0, 0, 1.0]) if abs(self.axis[2]) < 0.9 else np.array([1.0, 0, 0])
        self.u = u - self.axis * (u @ self.axis)
        self.v = np.cross(self.axis, self.u)
        d = self.tip - self.origin
        a, b = d @ self.u, d @ self.v
        self.angle, self.round, self.along = np.arctan2(b, a), np.hypot(a, b), d @ self.axis
        self.tree = cKDTree(np.stack([self.round, self.along], 1))
        self.reach = float(np.linalg.norm(self.tip - at[s], axis=1).max())

    def at(self, base, turn, point, allowed, struck):
        """every sampled pose with its tip within near_mm of the point -> joint angles (m, joints). base: where joint 1's plate stands; turn: 3 x 3, the arm's frame in the world;
        allowed(directions) and struck(points, radii, above the tip) -> which."""
        d = turn.T @ (np.asarray(point, float) - base) - self.origin
        a, b, y = d @ self.u, d @ self.v, d @ self.axis
        i = np.array(self.tree.query_ball_point([math.hypot(a, b), y], self.k['near_mm']), int)
        if not len(i):
            return np.zeros((0, 1 + self.q.shape[1]))
        lo, hi = self.joints[0]['lower_rad'], self.joints[0]['upper_rad']
        q1 = (math.atan2(b, a) - self.angle[i] - lo) % (2 * math.pi) + lo
        ok = q1 <= hi
        i, q1 = i[ok], q1[ok]
        if not len(i):
            return np.zeros((0, 1 + self.q.shape[1]))
        W = turn @ _rot(self.axis, q1)
        ok = allowed(np.einsum('nij,nj->ni', W, self.dir[i]))
        i, q1, W = i[ok], q1[ok], W[ok]
        if len(i):
            p = np.einsum('nij,nkj->nki', W, self.pts[i] - self.origin) + turn @ self.origin + base
            ok = ~struck(p, self.rad, self.hand)
            i, q1 = i[ok], q1[ok]
        return np.concatenate([q1[:, None], self.q[i]], 1)


def in_box(p, r, lo, hi):
    """which points (n, m, 3) with radii (m) come nearer to a box than their radius"""
    d = np.maximum(np.maximum(np.asarray(lo) - p, p - np.asarray(hi)), 0.0)
    return (d ** 2).sum(-1) < r ** 2


def turns(stand):
    """the arm's frames in the world with its plate facing `stand`: four ways round (joint 1's own range covers what lies between)"""
    y = -np.asarray(stand, float)
    s = np.array([0, 0, 1.0]) if abs(y[2]) < 0.9 else np.array([1.0, 0, 0])
    t = np.cross(y, s)
    return [np.stack([np.cross(y, z), y, z], 1) for z in (s, t, -s, -t)]


def way(sets, jump):
    """can the joints go through these sets of poses, one after another, without a jump?"""
    now = sets[0]
    for nxt in sets[1:]:
        if not len(now) or not len(nxt):
            return False
        ok = np.zeros(len(nxt), bool)
        for a in range(0, len(nxt), 200):
            ok[a:a + 200] = (np.abs(nxt[a:a + 200, None] - now[None]).max(-1) <= jump).any(1)
        now = nxt[ok]
    return len(now) > 0


def serve(P, base, turn, job, stand, column):
    """What the arm can do at one drawer from one locked place. job: dict(x_mm middle of the drawer, wide_mm, deep_mm, front_y, floor_z, rim_z, trays [(x from the left, y from the front)], solid [(lo, hi)] what stands still, pull: False when only the trays are asked).
    column: the direction the arm's column runs in. -> dict(opens, trays [bool])"""
    k = P.k
    j, air = job, k['air_mm']
    up, out = np.array([0, 0, 1.0]), np.array([0, 1.0, 0])
    lean, side = math.cos(math.radians(k['tilt_deg'])), math.sin(math.radians(k['hook_side_deg']))
    third = np.cross(stand, column)

    def struck(drawer):
        lo, hi = (j['x_mm'] - j['wide_mm'] / 2.0, j['front_y'], j['floor_z']), (j['x_mm'] + j['wide_mm'] / 2.0, j['front_y'] + drawer, j['rim_z'])

        def f(p, r, h):
            r = r + air
            bad = (p[..., 2] < r).any(1)
            for a, b in j['solid']:
                bad |= in_box(p, r, a, b).any(1)
            if drawer > 0:
                bad |= in_box(p, r, lo, hi).any(1)
            q = p - base                                                                     # the column behind the plate, along the way of travel
            bad |= ((q @ stand < r) & (np.abs(q @ third) < k['column_half_mm'] + r)).any(1)
            return bad
        return f

    def down(d):
        return -d[:, 2] >= lean

    def hook(d):                                                                             # from straight down to straight at the front, 15 degrees past either
        a = np.degrees(np.arctan2(-d[:, 1], -d[:, 2]))
        return (np.abs(d[:, 0]) <= side) & (a >= -k['tilt_deg']) & (a <= 90 + k['tilt_deg'])
    trays = []
    hit = struck(j['deep_mm'])
    for x, y in j['trays']:
        p = np.array([j['x_mm'] - j['wide_mm'] / 2.0 + x, j['front_y'] + j['deep_mm'] - y, 0.0])
        z = [j['rim_z'] - k['grip_below_rim_mm'] + f * (k['lift_out_mm'] + k['grip_below_rim_mm']) for f in (0, 0.5, 1.0)]
        trays.append(way([P.at(base, turn, p + up * v, down, hit) for v in z], k['jump_rad']))
    opens = False
    if j.get('pull', True):
        sets = []
        for f in np.linspace(0, 1, k['pull_steps'] + 1):
            o = f * j['deep_mm']
            s = P.at(base, turn, np.array([j['x_mm'], j['front_y'] + o + k['handle_out_mm'], j['rim_z'] - k['grip_below_rim_mm']]), hook, struck(o))
            sets.append(s)
            if not len(s):
                break
        opens = len(sets) == k['pull_steps'] + 1 and way(sets, k['jump_rad'])
    return dict(opens=opens, trays=trays)
