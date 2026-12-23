"""Arm reach check (reach only - no control, no training): can an arm put its gripper's TCP at every place pose of an
assembly's steps, with its tool axis along an allowed approach, and where must its base stand to do so?

Scope (user, 2026-12-22): arms where training is FEASIBLE later; lifts below / hoists above carry the load
(assembly-lift-assists), so the arm needs reach and fine alignment, not lifting force. This module checks reach only:

  * targets are the settle jobs' placed part poses (mm, the unit's frame, z up) with the step's insertion direction;
  * the TCP is the arm model's own site (for PAROL6+SSG-48 it sits between the jaws - the gripped part's centre);
  * the tool axis may be the insertion direction (hold from behind and push) or straight down (hold from above while
    the part slides) - which one the part's faces allow is not known here, so both are reported, never assumed;
  * rotation about the tool axis is free (5 constraints, 6 joints);
  * the base pose is SEARCHED, height included: where a sub-unit is built is not stated by the plan, so the result
    is the base height the unit needs, relative to the parts, not a claim about a bench;
  * joint limits are the model's; contact of the arm with the base's own mounting plane is checked; contact with
    parts already placed is NOT checked yet (a named gap).

Every tolerance and search spacing is a KNOB with its basis; the result says which targets were reached, by which
approach, and how many base stations cover a unit (greedy set cover - an upper bound, not an optimum).

@consumers selftest_arm_reach; scratch runs over settle_jobs (mj-12 shelf plan)
"""
import math

import numpy as np

KNOBS = {
    'ik_pos_tol_mm': {'value': 0.1, 'basis': 'DECLARED numerical IK tolerance (isle-core); not a repeatability claim'},
    'ik_axis_tol_deg': {'value': 0.5, 'basis': 'DECLARED numerical IK tolerance (isle-core)'},
    'ik_restarts': {'value': 8, 'basis': 'DECLARED search effort (isle-core)'},
    'ik_iters': {'value': 150, 'basis': 'DECLARED search effort (isle-core)'},
    'base_ring_radii_mm': {'value': [150, 225, 300, 375, 450], 'basis': 'DECLARED search grid (isle-core)'},
    'base_ring_angles': {'value': 12, 'basis': 'DECLARED search grid (isle-core)'},
    'base_dz_mm': {'value': [-300, -225, -150, -75, 0, 75], 'basis': 'DECLARED search grid: base height relative to '
                   'the unit\'s lowest target (isle-core)'},
}

DOWN = (0.0, 0.0, -1.0)


def _knob(knobs, k):
    return (knobs or {}).get(k, KNOBS[k]['value'])


class Arm:
    """An MJCF arm whose base frame is the world origin; `tcp` is the site the targets are for."""

    def __init__(self, xml_path, tcp='tcp', joints=None, floor_geom=None):
        import mujoco
        self.mj = mujoco
        self.m = mujoco.MjModel.from_xml_path(xml_path)
        self.d = mujoco.MjData(self.m)
        self.site = mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_SITE, tcp)
        if self.site < 0:
            raise ValueError('no site %r in %s' % (tcp, xml_path))
        names = joints or [mujoco.mj_id2name(self.m, mujoco.mjtObj.mjOBJ_JOINT, j) for j in range(self.m.njnt)
                           if self.m.jnt_type[j] == mujoco.mjtJoint.mjJNT_HINGE][:6]
        self.jids = [mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in names]
        self.joint_names = names
        self.qadr = np.array([self.m.jnt_qposadr[j] for j in self.jids])
        self.dadr = np.array([self.m.jnt_dofadr[j] for j in self.jids])
        self.lo = np.array([self.m.jnt_range[j][0] for j in self.jids])
        self.hi = np.array([self.m.jnt_range[j][1] for j in self.jids])
        self.floor = (mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_GEOM, floor_geom) if floor_geom else -1)
        self.axis_local = self._tool_axis()
        self.shoulder, self.max_reach = self._reach_sphere()

    def fk(self, q):
        self.d.qpos[:] = self.m.qpos0
        self.d.qpos[self.qadr] = q
        self.mj.mj_kinematics(self.m, self.d)
        self.mj.mj_comPos(self.m, self.d)
        return self.d.site_xpos[self.site].copy(), self.d.site_xmat[self.site].reshape(3, 3).copy()

    def _tool_axis(self):
        """The tool axis in the TCP frame: from the last joint's anchor to the TCP (the model's own geometry), at the
        middle of the joint ranges. Derived, not declared."""
        q = (self.lo + self.hi) / 2
        p, R = self.fk(q)
        anchor = self.d.xanchor[self.jids[-1]].copy()
        v = p - anchor
        if np.linalg.norm(v) < 1e-6:
            raise ValueError('TCP sits on the last joint axis; give the tool axis explicitly')
        a = R.T @ (v / np.linalg.norm(v))
        return a / np.linalg.norm(a)

    def _reach_sphere(self, n=4000):
        """(centre, radius) of a sphere holding every TCP position: centre on the first joint's axis at the second
        joint's height, radius the largest sampled distance plus the second joint's offset from that axis. Derived
        from the model by sampling, used only to skip targets that cannot be reached."""
        rng = np.random.default_rng(1)
        self.fk((self.lo + self.hi) / 2)
        a1 = self.d.xanchor[self.jids[0]].copy()
        a2 = self.d.xanchor[self.jids[1]].copy()
        c = np.array([a1[0], a1[1], a2[2]])
        off = float(np.linalg.norm((a2 - c)[:2]))
        r = max(float(np.linalg.norm(self.fk(rng.uniform(self.lo, self.hi))[0] - c)) for _ in range(n))
        return c, r + off + 0.005

    def floor_contact(self, q):
        """True when an arm geom touches the mounting plane at pose q (needs floor_geom)."""
        if self.floor < 0:
            return None
        self.d.qpos[:] = self.m.qpos0
        self.d.qpos[self.qadr] = q
        self.mj.mj_forward(self.m, self.d)
        for c in self.d.contact[:self.d.ncon]:
            g = {int(c.geom1), int(c.geom2)}
            if self.floor in g and c.dist < 0:
                other = (g - {self.floor}).pop()
                if self.m.geom_bodyid[other] != 0:
                    return True
        return False

    def ik(self, p_t, a_t, knobs=None, rng=None):
        """-> (q, pos_err_m, axis_err_deg) of the best restart; q None when no restart met the tolerances."""
        rng = rng or np.random.default_rng(0)
        tol_p = _knob(knobs, 'ik_pos_tol_mm') / 1000.0
        tol_a = math.radians(_knob(knobs, 'ik_axis_tol_deg'))
        jp = np.zeros((3, self.m.nv))
        jr = np.zeros((3, self.m.nv))
        a_t = np.asarray(a_t, float) / np.linalg.norm(a_t)
        best = (None, float('inf'), float('inf'))
        if np.linalg.norm(np.asarray(p_t) - self.shoulder) > self.max_reach:
            return best
        for r in range(int(_knob(knobs, 'ik_restarts'))):
            q = (self.lo + self.hi) / 2 if r == 0 else rng.uniform(self.lo, self.hi)
            for _ in range(int(_knob(knobs, 'ik_iters'))):
                p, R = self.fk(q)
                a = R @ self.axis_local
                ep = p_t - p
                er = np.cross(a, a_t)
                ang = math.atan2(np.linalg.norm(er), float(a @ a_t))
                if np.linalg.norm(ep) < tol_p and ang < tol_a:
                    break
                if ang > 1e-9:
                    er = er / np.linalg.norm(er) * ang
                self.mj.mj_jacSite(self.m, self.d, jp, jr, self.site)
                P = np.eye(3) - np.outer(a, a)
                J = np.vstack([jp[:, self.dadr], (P @ jr)[:, self.dadr]])
                e = np.concatenate([ep, P @ er])
                # damping falls with the error (Levenberg-Marquardt style): firm far from the target, light near it,
                # so poses close to a singularity still converge to the tolerance
                lam = max(1e-4, min(1e-2, float(np.linalg.norm(e))))
                dq = J.T @ np.linalg.solve(J @ J.T + lam * lam * np.eye(6), e)
                n = np.linalg.norm(dq)
                if n > 0.3:
                    dq *= 0.3 / n
                q = np.clip(q + dq, self.lo, self.hi)
            p, R = self.fk(q)
            pe = float(np.linalg.norm(p_t - p))
            ae = math.degrees(math.acos(max(-1.0, min(1.0, float((R @ self.axis_local) @ a_t)))))
            if pe < tol_p and ae < math.degrees(tol_a):
                return q, pe, ae
            if pe + ae / 1000 < best[1] + best[2] / 1000:
                best = (None, pe, ae)
        return best


def targets_of(jobs):
    """Settle jobs -> reach targets, grouped by unit. Positions to metres; approaches: the insertion direction and
    straight down (deduplicated)."""
    by = {}
    for j in jobs:
        d = j.get('direction')
        apps = []
        if d:
            apps.append(('along-insertion', tuple(float(x) for x in d)))
        if not d or tuple(float(x) for x in d) != DOWN:
            apps.append(('from-above', DOWN))
        by.setdefault(j['unit'], []).append({
            'step': j['step'], 'part': j['part'], 'mass_kg': j.get('mass_kg'),
            'p': np.array(j['placed']['pos_mm'], float) / 1000.0, 'approaches': apps})
    return by


def _bases(tgts, knobs):
    P = np.array([t['p'] for t in tgts])
    c = (P.min(0) + P.max(0)) / 2
    half = (P.max(0) - P.min(0))[:2] / 2
    zmin = P[:, 2].min()
    out = []
    for r in _knob(knobs, 'base_ring_radii_mm'):
        for k in range(int(_knob(knobs, 'base_ring_angles'))):
            th = 2 * math.pi * k / int(_knob(knobs, 'base_ring_angles'))
            # a ring around the unit's footprint (rectangle grown by r), base facing the centre
            x = c[0] + (half[0] + r / 1000.0) * math.cos(th)
            y = c[1] + (half[1] + r / 1000.0) * math.sin(th)
            for dz in _knob(knobs, 'base_dz_mm'):
                out.append({'xyz': np.array([x, y, zmin + dz / 1000.0]), 'yaw': math.atan2(c[1] - y, c[0] - x),
                            'ring_mm': r, 'dz_mm': dz})
    return out


def _to_base(base, v, is_dir=False):
    cy, sy = math.cos(base['yaw']), math.sin(base['yaw'])
    Rt = np.array([[cy, sy, 0], [-sy, cy, 0], [0, 0, 1]])
    return Rt @ (np.asarray(v, float) if is_dir else np.asarray(v, float) - base['xyz'])


def check_unit(arm, tgts, knobs=None, max_bases=None):
    """-> dict: per base candidate, which (target, approach) pairs are reached; the best single base; a greedy cover."""
    rng = np.random.default_rng(0)
    bases = _bases(tgts, knobs)[:max_bases]
    reach = []
    for b in bases:
        got = {}
        for i, t in enumerate(tgts):
            for name, a in t['approaches']:
                q, pe, ae = arm.ik(_to_base(b, t['p']), _to_base(b, a, True), knobs, rng)
                if q is not None and not arm.floor_contact(q):
                    got.setdefault(i, []).append(name)
        reach.append(got)
    best = max(range(len(bases)), key=lambda k: len(reach[k])) if bases else None
    left, cover = set(range(len(tgts))), []
    while left:
        k = max(range(len(bases)), key=lambda k: len(left & set(reach[k])))
        gain = left & set(reach[k])
        if not gain:
            break
        cover.append(k)
        left -= gain
    desc = lambda k: {'xyz_mm': [round(float(v) * 1000, 1) for v in bases[k]['xyz']],
                      'yaw_deg': round(math.degrees(bases[k]['yaw']), 1), 'ring_mm': bases[k]['ring_mm'],
                      'dz_mm': bases[k]['dz_mm']}
    return {
        'targets': len(tgts), 'bases_tried': len(bases),
        'best_base': desc(best) if best is not None else None,
        'best_base_reached': len(reach[best]) if best is not None else 0,
        'best_base_steps': {tgts[i]['step']: reach[best][i] for i in sorted(reach[best])} if best is not None else {},
        'cover': [dict(desc(k), reached=sorted(tgts[i]['step'] for i in reach[k])) for k in cover],
        'never_reached': sorted(tgts[i]['step'] for i in left),
        'heaviest_kg': max((t['mass_kg'] or 0) for t in tgts),
    }
