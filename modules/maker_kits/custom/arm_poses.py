"""
@module maker_kits.custom.arm_poses

Which drawers of a bench can an arm really serve, by poses of its joints instead of a straight line?

Dustin 2026-12-31: arms may ride purpose-made gantries through room left in the shelving, and a gantry "should be capable of locking in place ... so it only has to lift the arm
and then the arm only has to lift the load, and both do not move at the same time". So a carriage goes to a place and locks; everything asked of the arm at a drawer is asked from
that ONE place (or, counted apart, from two: one to open the drawer, one to take the trays).

  Poses(arm, fixed, body)        an arm row (mech_pulleys MechArmDefinition) sampled over all its driven joints but the first, which is solved exactly
  Poses.at(...)                  every sampled pose with the tip at a point, the hand's direction allowed, nothing struck
  serve(poses, base, turn, job)  can the arm at this place open the drawer and take every tray?

World: x along the bench from its right end as seen from the front, y out of the fronts (0 = front edge of the top), z up from the floor, mm.
@consumers maker_kits.custom.kit_reach (kit-storage-search); maker_kits.arm_poses_selftest. KNOBS is the seed of the row KitStorageKnobs 'poses:arm-openarm-a-rods'
"""
import json
import math

import numpy as np

from maker_kits.custom.arm_pose_knobs import BASIS, KNOBS  # noqa: F401

NOT_CHECKED = ['which way the jaws close against each tray (the arm has no last wrist joint)', 'what the carriage, its rails and its lock look like: only a column behind the arm\'s plate is kept clear', 'cables', 'the arm against itself but for what Poses.self_clear looks at: brackets and rods by their outlines only', 'a gripper on any drawer front: the grip is assumed',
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
        # the hand's body with its covers, above the fingers: a box, by points on its edges; taken as wide to either side as it is to its wider one
        a6 = turn[w] @ np.asarray(J[w]['axis'], float)
        if k.get('palm_mm'):
            (h0, h1), wide, deep = k['palm_mm']
            across, palm = np.cross(a6, self.dir), []
            for h in np.linspace(h0, h1, 3):
                for u, v in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
                    palm.append(self.tip - self.dir * h + a6 * (u * wide) + across * (v * deep))
                    add(palm[-1], 0.0, h)
        # the drives as they are drawn: joint 2's stays with the shoulder, joint 4's with the upper arm, joint 6's rides on the back of the forearm
        a2, a4 = np.repeat(np.asarray(J[s]['axis'], float)[None], n, 0), turn[e] @ np.asarray(J[e]['axis'], float)
        back, down = turn[e][:, :, 0], -turn[e][:, :, 2]                                            # the elbow bends toward +x of the forearm
        six = at[e] + back * k['drive6_at_mm'][0] + down * k['drive6_at_mm'][1]
        shoulder = np.repeat(np.asarray(at[s], float)[:1], n, 0) if np.ptp(at[s], 0).max() < 1e-9 else at[s]
        self.drives = dict(two=(shoulder, a2, k['drive2_mm'], k['drive_r_mm']), four=(at[e], a4, k['drive4_mm'], k['drive_r_mm']), six=(six, a4, [-k['drive6_mm'][1], -k['drive6_mm'][0]], k['drive_r_mm']), crank=(six, a4, [-k['crank_mm'][1], -k['crank_mm'][0]], k['crank_r_mm']))
        if k.get('grip_mm'):                                                                         # a motor for the gripper behind the wrist, on the forearm
            self.drives['grip'] = (at[e] + back * k['grip_at_mm'][0] + down * k['grip_at_mm'][1], a4, [-k['grip_mm'][1], -k['grip_mm'][0]], k['grip_r_mm'])
        if k.get('grip_line_mm'):                                                                    # or lying along it: two ends, each [along joint 6 (+ = away from joint 4's drive), before (+) or behind the elbow, down the forearm]
            p0, p1 = (at[e] - a4 * q[0] + back * q[1] + down * q[2] for q in k['grip_line_mm'])
            long_ = math.dist(*k['grip_line_mm'])
            self.drives['grip'] = (p0, (p1 - p0) / long_, [0.0, long_], k['grip_r_mm'])
        for o, d, (v0, v1), r in self.drives.values():
            for v in np.linspace(v0 + min(r / 2, (v1 - v0) / 2), v1 - min(r / 2, (v1 - v0) / 2), 3 if v1 - v0 > r else 1):
                add(o + d * v, min(r, (v1 - v0) / 2 if v1 - v0 < r else r))
            for q in self._rims(o, d, (v0, v1), r, 8):
                add(q, 0.0)
        self._limbs = dict(upper=[at[s] + f * (at[e] - at[s]) for f in (0.3, 0.5, 0.7, 0.9)], fore=[at[e] + f * (six - at[e]) for f in (0.35, 0.7)] + [six + f * (at[w] - six) for f in (0.5, 0.75)] + [at[w]],
                           hand=[self.tip - self.dir * h for h in np.arange(k['hand_from_mm'], k['tip_mm'], 20.0)])
        self._limbs['palm'] = palm if k.get('palm_mm') else []
        ok = self.self_clear()
        self.left_out = float(1.0 - ok.mean())
        for x in ('q', 'dir', 'tip'):
            setattr(self, x, getattr(self, x)[ok])
        pts, hands = [q[ok] for q in pts], hand
        at = [q[ok] if len(q) == n else q for q in at]
        self.drives = {x: (o[ok], d[ok], v, r) for x, (o, d, v, r) in self.drives.items()}
        del self._limbs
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

    @staticmethod
    def _rims(o, d, span, r, n):
        """points on both edges of a round box round o + v d"""
        u = np.cross(d, np.array([0.0, 0, 1.0]))
        flat = np.linalg.norm(u, axis=1) < 1e-6
        u[flat] = np.cross(d[flat], np.array([1.0, 0, 0]))
        u /= np.linalg.norm(u, axis=1)[:, None]
        w = np.cross(d, u)
        return [o + d * v + r * (math.cos(a) * u + math.sin(a) * w) for v in span for a in np.arange(n) * 2 * math.pi / n]

    def self_clear(self):
        """which sampled poses keep the arm off itself: forearm, joint 6's drive with its crank, and the hand against the drives of joints 2 and 4; the hand against the upper arm. Drives are round boxes, exactly; limbs are balls along them.
        Not looked at, for isle's solids showed them free over the whole turn (shelving upper_arm_solids, forearm_solids): forearm and joint 6's drive against the upper arm and joint 4's drive, the upper arm with joint 4's drive against the shoulder"""
        k, air = self.k, self.k['self_air_mm']

        def off(p, name):
            """how far points lie off a round box"""
            o, d, (v0, v1), r = self.drives[name]
            q = p - o
            v = np.einsum('ij,ij->i', q, d)
            side = np.sqrt(np.maximum((q ** 2).sum(1) - v ** 2, 0.0)) - r
            end = np.maximum(v0 - v, v - v1)
            return np.where((side < 0) & (end < 0), np.maximum(side, end), np.hypot(np.maximum(side, 0), np.maximum(end, 0)))
        ok = np.ones(len(self.q), bool)
        for p in self._limbs['fore']:
            ok &= off(p, 'two') > k['fore_r_mm'] + air
        for p in self._limbs['hand']:
            for name in ('two', 'four'):
                ok &= off(p, name) > k['hand_r_mm'] + air
            for q in self._limbs['upper']:
                ok &= np.linalg.norm(p - q, axis=1) > k['hand_r_mm'] + k['upper_r_mm'] + air
        for p in self._limbs['palm']:
            for name in [x for x in ('two', 'four', 'grip') if x in self.drives]:
                ok &= off(p, name) > air
            for q in self._limbs['upper']:
                ok &= np.linalg.norm(p - q, axis=1) > k['upper_r_mm'] + air
        if 'grip' in self.drives:                                                                    # it must miss hand, upper arm and the boxes at the elbow in every turn: nobody has drawn it yet
            for p in self._limbs['hand']:
                ok &= off(p, 'grip') > k['hand_r_mm'] + air
            for p in self._limbs['upper']:
                ok &= off(p, 'grip') > k['upper_r_mm'] + air
        for name in ('six', 'crank') + (('grip',) if 'grip' in self.drives else ()):                                                                # two round boxes: the edges and the middle line of each against the other
            for a, b in ((name, 'two'), ('two', name)) + (((name, 'four'), ('four', name), (name, 'six'), ('six', name)) if name == 'grip' else ()):
                o, d, span, r = self.drives[a]
                for p in self._rims(o, d, span, r, 12) + self._rims(o, d, [sum(span) / 2.0], r, 12) + [o + d * v for v in np.linspace(*span, 5)]:
                    ok &= off(p, b) > air
        return ok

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
            for k in (np.nonzero(self.rad > 0)[0], np.nonzero(self.rad == 0)[0]):                     # the balls first; the edges of the drives only for what is left
                if len(i) and len(k):
                    p = np.einsum('nij,nkj->nki', W, self.pts[i][:, k] - self.origin) + turn @ self.origin + base
                    ok = ~struck(p, self.rad[k], self.hand[k])
                    i, q1, W = i[ok], q1[ok], W[ok]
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
