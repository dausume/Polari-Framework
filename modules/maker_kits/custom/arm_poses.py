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
@consumers maker_kits.custom.kit_reach (kit-storage-search); maker_kits.arm_poses_selftest. KNOBS is the seed of the row KitStorageKnobs 'poses:arm-openarm-a-rods'
"""
import json
import math

import numpy as np

from maker_kits.custom.arm_pose_knobs import BASIS, KNOBS  # noqa: F401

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
        for h in np.arange(k['hand_from_mm'], k['tip_mm'], 40.0):                                        # how far above the tip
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
    """What the arm can do at one drawer from one locked place. job: dict(x_mm middle of the drawer, wide_mm, deep_mm, front_y, floor_z, rim_z, trays [(x from the left, y from the front) or (x, y, tip over the drawer's floor when it grips, when the part is clear)], lies [(x0, y0, x1, y1, top over the floor)] what lies in the drawer, from its left and front, when the hand may dip below the rim (None: the drawer counts as solid to its rim), solid [(lo, hi)] what stands still, column [((x, x), (y, y) from the plate's middle, x the way it faces, (z, z) from the floor)] the gantry's own column, which a drawer pulled out must miss, feet [(along, across, ...)] how wide each of the trays is, to keep it off the column (None: not looked at), pull: False when only the trays are asked).
    column: the direction the arm's column runs in. -> dict(opens, trays [bool])"""
    k = P.k
    j, air = job, k['air_mm']
    up, out = np.array([0, 0, 1.0]), np.array([0, 1.0, 0])
    lean, side = math.cos(math.radians(k['tilt_deg'])), math.sin(math.radians(k['hook_side_deg']))
    third = np.cross(stand, column)

    things = tuple(((j['x_mm'] - j['wide_mm'] / 2.0 + x0, j['front_y'] + j['deep_mm'] - y1, j['floor_z']), (j['x_mm'] - j['wide_mm'] / 2.0 + x1, j['front_y'] + j['deep_mm'] - y0, j['floor_z'] + h)) for x0, y0, x1, y1, h in j.get('lies') or ())

    def struck(drawer, dips=False):
        lo, hi = (j['x_mm'] - j['wide_mm'] / 2.0, j['front_y'], j['floor_z']), (j['x_mm'] + j['wide_mm'] / 2.0, j['front_y'] + drawer, j['rim_z'])

        def f(p, r, h):
            r = r + air
            bad = (p[..., 2] < r).any(1)
            for a, b in j['solid']:
                bad |= in_box(p, r, a, b).any(1)
            if dips:                                                                         # four walls, the floor and every part that lies there
                for a, b in things + ((lo, (hi[0], hi[1], lo[2] + 1.0)), (lo, (lo[0] + k['wall_mm'], hi[1], hi[2])), ((hi[0] - k['wall_mm'], lo[1], lo[2]), hi), (lo, (hi[0], lo[1] + k['wall_mm'], hi[2])), ((lo[0], hi[1] - k['wall_mm'], lo[2]), hi)):
                    bad |= in_box(p, r, a, b).any(1)
            elif drawer > 0:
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
    # the gantry's own column against the drawer pulled out: then nothing can be done from here
    d_lo, d_hi = (j['x_mm'] - j['wide_mm'] / 2.0 - air, j['front_y'], j['floor_z'] - air), (j['x_mm'] + j['wide_mm'] / 2.0 + air, j['front_y'] + j['deep_mm'] + air, j['rim_z'] + air)
    for (x0, x1), (y0, y1), (z0, z1) in j.get('column') or ():
        xs = sorted((base[0] + stand[0] * x0, base[0] + stand[0] * x1))
        if xs[0] < d_hi[0] and xs[1] > d_lo[0] and base[1] + y0 < d_hi[1] and base[1] + y1 > d_lo[1] and z0 < d_hi[2] and z1 > d_lo[2]:
            return dict(opens=False, trays=[False] * len(j['trays']))
    trays = []
    hit = struck(j['deep_mm'], j.get('lies') is not None)
    def column_hit(p, foot, low, high):
        """does the thing itself, as wide as the room it stands in, come against the column while it is lifted straight up at p?"""
        q = np.array([[p[0] + foot[0] * f, p[1] + foot[1] * g, z] for f in (-0.5, -0.25, 0.0, 0.25, 0.5) for g in (-0.5, -0.25, 0.0, 0.25, 0.5) for z in (low, (low + high) / 2.0, high)]) - base
        return bool(((q @ stand < air) & (np.abs(q @ third) < k['column_half_mm'] + air)).any())
    for i, (x, y, *tip) in enumerate(j['trays']):
        p = np.array([j['x_mm'] - j['wide_mm'] / 2.0 + x, j['front_y'] + j['deep_mm'] - y, 0.0])
        a, b = (j['floor_z'] + v for v in tip) if tip else (j['rim_z'] - k['grip_below_rim_mm'], j['rim_z'] + k['lift_out_mm'])
        if j.get('feet') and column_hit(p, j['feet'][i], j['floor_z'], b):
            trays.append(False)
            continue
        z = [a + f * (b - a) / max(2, math.ceil((b - a) / k['lift_step_mm'])) for f in range(max(2, math.ceil((b - a) / k['lift_step_mm'])) + 1)]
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
