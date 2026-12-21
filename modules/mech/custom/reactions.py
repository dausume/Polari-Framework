"""
@module mech.custom.reactions

cft-4 (CONTACT_AND_FASTENING_PLAN §2 level C1): joint reactions of a MechAssembly in its stored pose, by rigid-body
equilibrium. One AnalysisCall entry point (`fn(manager, **params) -> dict`, seeded in mech_reactions_seed as
`mech-assembly-reactions`, run through /executeSolutionStepped as `mech-run-assembly-reactions`):

  assembly_reactions(manager, assembly, load_case='', gravity_direction='', g_m_s2='', self_weight=True,
                     com_json='', joint_frames_json='', stiffness_json='', supports_json='', rest_as_contact=False)

THE SYSTEM. Every body instance except the ground instance is a free body with six equations (sum of forces, sum of
moments about the assembly origin, SI units: N, N*m, positions in m). The unknowns are the force and moment components
each valid joint can transmit, in its own joint frame: the complement of its free axes, exactly as
mech.custom.dof_solver interprets it (dof_solver.joint_constraints, an additive helper over the same rules the DOF
count uses; no second joint interpreter). A joint's unknowns act on instance_b at the joint origin; instance_a gets
the opposite. Solved with numpy (SVD of the column-scaled matrix, relative rank tolerance RANK_RTOL).

DETERMINACY BY RANK (stated on every result as `verdict`):
  determinate   rank = unknowns and the loads are balanced: the reactions are unique (exact within round-off).
  redundant     rank < unknowns: statically indeterminate. No reaction numbers. The degree (unknowns - rank) and the
                joints whose components move in the null space are named; shared reactions need part stiffness
                (cft-8, a 3-D frame solver in materialsScience). A component is returned only when the null space
                proves it unique (its row of the null-space basis is zero), labelled so.
                cft-8: with stiffness_json (a stiffness model of every free body) the reactions are shared by
                materialsScience.engines.frame_engine (mech.custom.shared_reactions), verdict 'shared'; a
                determinate assembly given stiffness_json also reports frame_check, the frame repeating the
                equilibrium answer.
  mechanism     the loads do work on a free motion (rank < equations and the load is outside the column space): no
                reaction numbers; the free motion the loads drive is named per body (rotation axis and a point on it,
                or a translation direction). A mechanism the loads do NOT drive is reported beside a determinate
                answer, which then holds for these loads only.

FRICTION. An axis dof_solver calls "held by friction only" (rz about a single fastener) transmits no reaction in this
rigid model. It gets an unknown of its own, reported apart from the joint reactions as `friction_demand`: the moment
friction must carry on that axis for the stated loads (the fastening slice, cft-2, checks it against slip).

WEIGHT. Part weight m*g acts at the centre of mass. Mass is MechPartVariant.mass_g (for the family's default
material); -1 (or no variant) refuses naming the part. The rows hold NO centre of mass (MechPartVariant has no such
field on 2026-11-28), so in this slice it is an explicit per-instance input, com_json = {instance: [x, y, z] mm in the
instance's part frame}; a missing one refuses naming the part. Fastener instances are not bodies and their weight is
not applied (stated in the result).

GRAVITY. Direction (assembly axes) and g are stated inputs. A default direction is taken only from the assembly row
itself (MechAssembly.parameters_json 'gravity_direction'); no mech row defines "down" today, so otherwise it is
required whenever a weight or a mass load is applied. g defaults to the standard 9.80665 m/s^2 (conventional value,
3rd CGPM 1901), or the assembly's parameters_json 'g_m_s2'.

LOADS (MechLoadCase.loads_json). Each item {instance, kind: mass | force | pressure, value, point_json}. point_json
must say its frame: 'instance' (x_mm, y_mm, z_mm in the loaded instance's part frame) or 'assembly'. The motion
engine's convention (x along the slide from the cabinet front) is not a point in space, so a load without a frame
refuses naming it. mass: value kg, force m*g along gravity. force: value N along point_json.direction (assembly
axes), else along gravity. pressure: value Pa x point_json.area_m2, same direction rule. A load on the ground
instance goes straight to ground and is listed, not solved.

JOINT FRAMES. Origin and z axis from the MechFeature feature_a on instance_a (origin_json, axis_json in its part
frame, through the instance placement), else feature_b on instance_b, else an explicit joint_frames_json entry
{joint: {origin_mm, z, x?}} in assembly axes (which also overrides the features). The x axis is not on any row: by
convention x = the assembly axis least aligned with z (ties x, then y, then z), made orthogonal to z; y = z cross x.
A joint whose transmitted set is not symmetric in x and y (one of tx/ty, or one of rx/ry) needs an explicit x and
refuses without one. Axial sense: feature axes point out of their own part (catalogue convention for faces, taps
and holes), so a positive axial force on instance_b (a pushes b along a's outward axis) is compression and a negative
one is tension.

cft-8b ADDITIONS. supports_json: outside supports (the floor) at named points of named bodies, each on the axes it
transmits, frame z given or up (against gravity), x by the same convention as joints; the stored ground instance
then becomes a free body (a furniture unit generated with one of its own parts as ground stands on its feet
instead). A load whose point_json has 'to' is uniform along the line from the point to 'to' (rigid equilibrium uses
its resultant at the middle; the frame puts it on the member that line lies on, refusing a line off every member).
rest_as_contact: a joint whose limits_json says rest carries its free normal (tz) as a contact; its result says
lift_off when that normal is a tension. With stiffness_json, joints that share load through rigid parts only are
flagged unique False (their own numbers left out) and given as a group resultant; member_forces lists the axial,
shear, bending and torsion per body.

NOT MODELLED (refused by name): coupled joints (screw, gears, belt, rack_pinion: a ratio-tied generalised force);
instances with quantity != 1. Parts are rigid; every joint is bilateral (a seat that can only push reports a negative
axial force as tension, which the reader must treat as lift-off). Read-only: writes no rows.
"""
import json
import math

import numpy as np

PROV = 'cft-4'
G_STANDARD = 9.80665
RANK_RTOL = 1e-9
#: residual tolerance on each body: RESIDUAL_RTOL x the largest applied load (N or N*m), floor 1e-9.
RESIDUAL_RTOL = 1e-9
AXES = ('tx', 'ty', 'tz', 'rx', 'ry', 'rz')
COUPLED = ('screw', 'gears', 'belt', 'rack_pinion')
UNITS = {'force_n': 'N', 'moment_nm': 'N*m', 'origin_mm': 'mm', 'position_mm': 'mm', 'g_m_s2': 'm/s^2',
         'mass_kg': 'kg', 'residual_force_n': 'N', 'residual_moment_nm': 'N*m', 'frame': 'unit vectors, assembly axes'}
LIMITS = ('C1: parts are rigid; joints are bilateral (a negative axial force at a seat that can only push means '
          'lift-off); fastener weight is not applied; part weight uses the variant mass for the family default '
          'material; a redundant support set needs part stiffness (cft-8, materialsScience)')


class Refusal(Exception):
    def __init__(self, payload):
        Exception.__init__(self, payload.get('error', ''))
        self.payload = payload


def _refuse(error, **kw):
    raise Refusal(dict(ok=False, error=error, provenance=PROV, **kw))


def _g(row, key, default=''):
    if row is None:
        return default
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _named(manager, cls, name):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    if isinstance(t, dict) and name in t and _g(t[name], 'name') == name:
        return t[name]
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _json(text, default):
    if isinstance(text, (dict, list)):
        return text
    if text is None or (isinstance(text, str) and not text.strip()):
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _vec(v, what):
    try:
        a = np.array([float(x) for x in v], dtype=float)
    except (TypeError, ValueError):
        _refuse('%s is not a list of three numbers: %r' % (what, v))
    if a.shape != (3,) or not np.all(np.isfinite(a)):
        _refuse('%s is not a list of three finite numbers: %r' % (what, v))
    return a


def _unit(v, what):
    a = _vec(v, what)
    n = np.linalg.norm(a)
    if n < 1e-12:
        _refuse('%s is a zero vector' % what)
    return a / n


def _r3(v, nd=9):
    return [round(float(x), nd) + 0.0 for x in v]


# ---- poses ------------------------------------------------------------------------------------------------------

def _rotation(rot, inst):
    if isinstance(rot, (list, tuple)) and len(rot) == 4 and not isinstance(rot[0], (list, tuple)):
        w, x, y, z = [float(c) for c in rot]
        n = math.sqrt(w * w + x * x + y * y + z * z)
        if n < 1e-12:
            _refuse('instance %r: zero rotation quaternion' % inst, knob='MechPartInstance.placement_json')
        w, x, y, z = w / n, x / n, y / n, z / n
        return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                         [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                         [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    m = np.array(rot, dtype=float).reshape(3, 3) if rot is not None else None
    if m is None or not np.allclose(m @ m.T, np.eye(3), atol=1e-6):
        _refuse('instance %r: rotation is neither a [w, x, y, z] quaternion nor an orthonormal 3x3 matrix' % inst,
                knob='MechPartInstance.placement_json')
    return m


def _pose(inst_row, inst):
    p = _json(_g(inst_row, 'placement_json', '{}'), {})
    if not isinstance(p, dict) or p.get('origin') is None or p.get('rotation') is None:
        _refuse('instance %r has no stored pose (placement_json needs origin and rotation); the reactions are '
                'taken in the stored pose and nothing is assumed' % inst, knob='MechPartInstance.placement_json',
                instance=inst)
    return _rotation(p['rotation'], inst), _vec(p['origin'], 'instance %r placement origin' % inst)


# ---- joint frames -----------------------------------------------------------------------------------------------

def _x_convention(z):
    k = int(np.argmin(np.abs(z)))          # argmin returns the first index on a tie: x, then y, then z
    ref = np.eye(3)[k]
    x = ref - ref.dot(z) * z
    return x / np.linalg.norm(x)


def _frame(manager, jc, explicit, poses):
    name = jc['name']
    ex = explicit.get(name)
    source, x = None, None
    if ex is not None:
        if not isinstance(ex, dict) or 'origin_mm' not in ex or 'z' not in ex:
            _refuse('joint_frames_json[%r] needs origin_mm and z (assembly axes)' % name, knob='joint_frames_json')
        origin, z = _vec(ex['origin_mm'], 'joint %r origin_mm' % name), _unit(ex['z'], 'joint %r z' % name)
        if ex.get('x') is not None:
            x = _unit(ex['x'], 'joint %r x' % name)
            x = x - x.dot(z) * z
            if np.linalg.norm(x) < 1e-9:
                _refuse('joint %r: explicit x is parallel to z' % name, knob='joint_frames_json')
            x = x / np.linalg.norm(x)
        source = 'input joint_frames_json (assembly axes)'
    else:
        for side in ('a', 'b'):
            fname = _g(jc['row'], 'feature_' + side)
            feat = _named(manager, 'MechFeature', fname) if fname else None
            if feat is None:
                continue
            inst = jc['instance_' + side]
            R, o = poses(inst)
            lo = _vec(_json(_g(feat, 'origin_json'), None) or [], 'feature %r origin_json' % fname)
            la = _unit(_json(_g(feat, 'axis_json'), None) or [], 'feature %r axis_json' % fname)
            origin, z = R @ lo + o, R @ la
            if side == 'b':
                z = -z                    # b's outward axis points back into a; the frame keeps a -> b
            source = 'MechFeature %s on %s (side %s) through its placement' % (fname, inst, side)
            break
        if source is None:
            _refuse('joint %r: neither feature_a %r nor feature_b %r resolves to a MechFeature row, and no '
                    'joint_frames_json entry gives its origin and axis' % (
                        name, _g(jc['row'], 'feature_a'), _g(jc['row'], 'feature_b')),
                    knob='joint_frames_json', joint=name)
    t = set(jc['transmits']) | set(jc.get('friction_axes', ()))
    symmetric = (('tx' in t) == ('ty' in t)) and (('rx' in t) == ('ry' in t))
    if x is None:
        if not symmetric:
            _refuse('joint %r transmits %s: not symmetric in the joint x and y axes, and no row defines the joint '
                    'x axis; give joint_frames_json {%r: {origin_mm, z, x}}' % (name, sorted(t, key=AXES.index), name),
                    knob='joint_frames_json', joint=name)
        x = _x_convention(z)
        xsrc = 'convention: the assembly axis least aligned with z, made orthogonal (x/y symmetric joint)'
    else:
        xsrc = 'input joint_frames_json'
    y = np.cross(z, x)
    return dict(origin_mm=origin, x=x, y=y, z=z, source=source, x_source=xsrc)


# ---- the analysis -----------------------------------------------------------------------------------------------

SUPPORTS = '(supports)'


def _supports_in(text, insts, down):
    """supports_json -> [{name, instance, point, z, x, transmits, basis, source}] ([] when not given)."""
    if text in (None, '', [], '[]'):
        return []
    sup = _json(text, None)
    if not isinstance(sup, list) or not sup:
        _refuse('supports_json must be a JSON list [{name, instance, point_mm, transmits, z?, x?, basis}]',
                knob='supports_json')
    out, names = [], set()
    for k, s in enumerate(sup):
        what = 'supports_json[%d]' % k
        if not isinstance(s, dict):
            _refuse('%s is not an object' % what, knob='supports_json')
        name = str(s.get('name') or '').strip()
        if not name or name in names:
            _refuse('%s needs a unique name' % what, knob='supports_json')
        names.add(name)
        inst = s.get('instance', '')
        if inst not in insts or _g(insts[inst], 'quantity_role', 'body') == 'fastener':
            _refuse('%s: %r is not a body instance of the assembly' % (what, inst), knob='supports_json')
        tr = list(s.get('transmits') or [])
        if not tr or any(a not in AXES for a in tr) or len(set(tr)) != len(tr):
            _refuse('%s: transmits must be a non-empty list of distinct axes from %s' % (what, list(AXES)),
                    knob='supports_json')
        if not str(s.get('basis') or '').strip():
            _refuse('%s: state the basis of the support (what bears on what, and why these axes)' % what,
                    knob='supports_json')
        if s.get('z') is not None:
            z, src = _unit(s['z'], '%s z' % what), 'input supports_json z'
        elif down is not None:
            z, src = -down, 'z = up (against the gravity direction)'
        else:
            _refuse('%s gives no z and the gravity direction is not stated' % what, knob='supports_json')
        x = None
        if s.get('x') is not None:
            x = _unit(s['x'], '%s x' % what)
            x = x - x.dot(z) * z
            if np.linalg.norm(x) < 1e-9:
                _refuse('%s: x is parallel to z' % what, knob='supports_json')
            x = x / np.linalg.norm(x)
        t = set(tr)
        if x is None and not ((('tx' in t) == ('ty' in t)) and (('rx' in t) == ('ry' in t))):
            _refuse('%s transmits %s: not symmetric in x and y; give its x' % (what, tr), knob='supports_json')
        out.append(dict(name='support:' + name, instance=inst,
                        point=_vec(s.get('point_mm'), '%s point_mm' % what), z=z, x=x,
                        transmits=sorted(tr, key=AXES.index), basis=str(s['basis']), source=src))
    return out


def _params(assembly_row, gravity_direction, g_m_s2):
    params = _json(_g(assembly_row, 'parameters_json', '{}'), {}) or {}
    if not isinstance(params, dict):
        params = {}
    gd = _json(gravity_direction, None) if isinstance(gravity_direction, str) else gravity_direction
    if gd not in (None, '', []):
        down, dsrc = _unit(gd, 'gravity_direction'), 'input gravity_direction'
    elif params.get('gravity_direction') is not None:
        down, dsrc = _unit(params['gravity_direction'], 'MechAssembly.parameters_json gravity_direction'), \
            'MechAssembly %s parameters_json gravity_direction' % _g(assembly_row, 'name')
    else:
        down, dsrc = None, 'undetermined: no input and the assembly row does not define "down"'
    if g_m_s2 not in (None, ''):
        g, gsrc = float(g_m_s2), 'input g_m_s2'
    elif params.get('g_m_s2') is not None:
        g, gsrc = float(params['g_m_s2']), 'MechAssembly parameters_json g_m_s2'
    else:
        g, gsrc = G_STANDARD, 'standard gravity 9.80665 m/s^2 (conventional value, 3rd CGPM 1901)'
    if not (g > 0 and math.isfinite(g)):
        _refuse('g_m_s2 must be a positive number, got %r' % g, knob='g_m_s2')
    return down, dsrc, g, gsrc


def _bool(v):
    if isinstance(v, str):
        return v.strip().lower() not in ('false', '0', 'no', 'off', '')
    return bool(v)


def assembly_reactions(manager, assembly='', load_case='', gravity_direction='', g_m_s2='', self_weight=True,
                       com_json='', joint_frames_json='', stiffness_json='', supports_json='', rest_as_contact=False,
                       **_):
    """mech-assembly-reactions: force and moment each joint carries (see the module doc)."""
    try:
        return _solve(manager, assembly, load_case, gravity_direction, g_m_s2, _bool(self_weight), com_json,
                      joint_frames_json, stiffness_json, supports_json, _bool(rest_as_contact))
    except Refusal as r:
        out = dict(r.payload)
        out.setdefault('assembly', assembly)
        out.setdefault('verdict', 'refused')
        out['limits'] = LIMITS
        return out


def _solve(manager, assembly, load_case, gravity_direction, g_m_s2, self_weight, com_json, joint_frames_json,
           stiffness_json='', supports_json='', rest_as_contact=False):
    from mech.custom.dof_solver import joint_constraints
    asm = _named(manager, 'MechAssembly', assembly)
    if asm is None:
        _refuse('no MechAssembly named %r' % assembly, knob='assembly',
                evidence=sorted(_g(a, 'name') for a in _rows(manager, 'MechAssembly'))[:20])
    jc = joint_constraints(asm, manager)
    if not jc.get('ok'):
        _refuse('the DOF solver refuses the assembly: %s' % jc.get('refusal'), knob='MechAssembly.ground_instance')
    ground, insts = jc['ground'], jc['instances']
    down, dsrc, g, gsrc = _params(asm, gravity_direction, g_m_s2)
    supports = _supports_in(supports_json, insts, down)
    if supports:
        ground = SUPPORTS                        # the stored ground instance becomes a free body
    bodies = [b for b in jc['bodies'] if b != ground]
    coms = _json(com_json, {})
    frames_in = _json(joint_frames_json, {})
    if coms is None or not isinstance(coms, dict):
        _refuse('com_json must be a JSON object {instance: [x, y, z] mm, part frame}', knob='com_json')
    if frames_in is None or not isinstance(frames_in, dict):
        _refuse('joint_frames_json must be a JSON object {joint: {origin_mm, z, x?}}', knob='joint_frames_json')
    for b in bodies:
        q = _g(insts[b], 'quantity', 1)
        if q not in (1, 1.0, '1', None, ''):
            _refuse('instance %r has quantity %r: a set placed as one instance has no single centre of mass or '
                    'joint; C1 needs one body per instance' % (b, q), instance=b, knob='MechPartInstance.quantity')
    coupled = [j['name'] + ' (' + j['kind'] + ')' for j in jc['joints'] if j['kind'] in COUPLED]
    if coupled:
        _refuse('coupled joints are not modelled in C1 (a ratio-tied generalised force): %s' % ', '.join(coupled),
                joints=coupled)
    pose_cache = {}

    def poses(inst):
        if inst not in pose_cache:
            pose_cache[inst] = _pose(insts[inst], inst)
        return pose_cache[inst]

    # ---- loads ----------------------------------------------------------------------------------------------
    applied, weights, ground_loads, basis = [], [], [], []
    point_loads, weight_by_body = [], {}
    stiffness = _json(stiffness_json, None)
    if stiffness_json not in (None, '', {}) and not isinstance(stiffness, dict):
        _refuse('stiffness_json must be a JSON object {instance: {members: [...]} | "rigid"}', knob='stiffness_json')
    need_down = []
    if self_weight:
        missing_mass, missing_com = [], []
        for b in bodies:
            vref = _g(insts[b], 'variant_ref')
            v = _named(manager, 'MechPartVariant', vref) if vref else None
            mg = float(_g(v, 'mass_g', -1.0) or -1.0) if v is not None else -1.0
            if v is None or not mg > 0:
                missing_mass.append({'instance': b, 'variant': vref,
                                     'why': 'no MechPartVariant row' if v is None else
                                     'mass_g %r (%s)' % (_g(v, 'mass_g'), _g(v, 'mass_g_basis'))})
            if b not in coms:
                missing_com.append(b)
        if missing_mass:
            _refuse('part weight needs a mass; unknown for %s' % ', '.join(m['instance'] for m in missing_mass),
                    knob='MechPartVariant.mass_g (or self_weight=false)', parts=missing_mass)
        if missing_com:
            _refuse('part weight acts at the centre of mass, and no row holds one (MechPartVariant has no centre-of-'
                    'mass field); give com_json for %s' % ', '.join(missing_com),
                    knob='com_json {instance: [x, y, z] mm, part frame}', parts=missing_com)
        need_down.append('part weight')
    loads = []
    if load_case:
        lc = _named(manager, 'MechLoadCase', load_case)
        if lc is None:
            _refuse('no MechLoadCase named %r' % load_case, knob='load_case')
        if _g(lc, 'assembly_ref') not in ('', assembly):
            _refuse('load case %r is for assembly %r, not %r' % (load_case, _g(lc, 'assembly_ref'), assembly),
                    knob='load_case')
        loads = _json(_g(lc, 'loads_json', '[]'), [])
        if not isinstance(loads, list):
            _refuse('load case %r loads_json is not a list' % load_case, knob='MechLoadCase.loads_json')
        for i, ld in enumerate(loads):
            pt = _json((ld or {}).get('point_json', {}), {}) or {}
            if ld.get('kind', 'mass') == 'mass' or not pt.get('direction'):
                need_down.append('load %d (%s)' % (i, ld.get('kind', 'mass')))
    if need_down and down is None:
        _refuse('gravity direction is needed for %s and is not stated: the assembly row does not define "down"'
                % ', '.join(need_down), knob='gravity_direction (assembly axes, e.g. [0, 0, -1])', needs=need_down)

    if self_weight:
        for b in bodies:
            v = _named(manager, 'MechPartVariant', _g(insts[b], 'variant_ref'))
            m = float(_g(v, 'mass_g')) / 1000.0
            R, o = poses(b)
            com_local = _vec(coms[b], 'com_json[%r]' % b)
            p = R @ com_local + o
            f = m * g * down
            applied.append((b, f, p))
            weight_by_body[b] = (f, p, m)
            weights.append(dict(instance=b, mass_kg=m, mass_basis='MechPartVariant %s mass_g %s (%s)' % (
                _g(v, 'name'), _g(v, 'mass_g'), _g(v, 'mass_g_basis')), weight_n=_r3(f),
                com_mm=_r3(p, 6), com_source='input com_json (part frame %s mm); rows hold no centre of mass'
                                           % _r3(com_local, 6)))
    for i, ld in enumerate(loads):
        inst, kind = ld.get('instance', ''), ld.get('kind', 'mass')
        pt = _json(ld.get('point_json', {}), {}) or {}
        label = 'load %d (%s on %s)' % (i, kind, inst)
        if inst not in insts or _g(insts[inst], 'quantity_role', 'body') == 'fastener':
            _refuse('%s: %r is not a body instance of the assembly' % (label, inst), knob='MechLoadCase.loads_json')
        frame = pt.get('frame')
        if frame not in ('instance', 'assembly'):
            _refuse("%s: point_json has no frame ('instance' or 'assembly'); the motion convention (x along the "
                    "slide from the cabinet front) is not a point in space, and nothing is assumed" % label,
                    knob='MechLoadCase.loads_json[%d].point_json.frame' % i)
        local = _vec([pt.get('x_mm'), pt.get('y_mm'), pt.get('z_mm')], '%s point' % label)
        to = pt.get('to')
        if to is not None:
            if not isinstance(to, dict):
                _refuse('%s: point_json.to must be {x_mm, y_mm, z_mm} in the same frame' % label,
                        knob='MechLoadCase.loads_json[%d].point_json.to' % i)
            to = _vec([to.get('x_mm'), to.get('y_mm'), to.get('z_mm')], '%s to' % label)
            if np.linalg.norm(to - local) <= 1e-9:
                _refuse('%s: a line load needs two distinct points (point and to)' % label,
                        knob='MechLoadCase.loads_json[%d].point_json.to' % i)
        if frame == 'instance':
            R, o = poses(inst)
            p = R @ local + o
            p_to = R @ to + o if to is not None else None
        else:
            p, p_to = local, to
        line = None
        if p_to is not None:                     # uniform along the line: the resultant acts at its middle
            line = (p, p_to)
            p = (p + p_to) / 2.0
        val = float(ld.get('value', 0.0) or 0.0)
        direction = _unit(pt['direction'], '%s direction' % label) if pt.get('direction') else down
        dsource = 'point_json.direction' if pt.get('direction') else 'gravity direction'
        if kind == 'mass':
            f, how = val * g * down, '%g kg x %g m/s^2 along gravity' % (val, g)
        elif kind == 'force':
            f, how = val * direction, '%g N along %s' % (val, dsource)
        elif kind == 'pressure':
            if not pt.get('area_m2'):
                _refuse('%s: a pressure needs point_json.area_m2' % label, knob='MechLoadCase.loads_json')
            f, how = val * float(pt['area_m2']) * direction, '%g Pa x %g m^2 along %s' % (
                val, float(pt['area_m2']), dsource)
        else:
            _refuse('%s: unknown load kind %r' % (label, kind), knob='MechLoadCase.loads_json')
        entry = dict(load=i, instance=inst, kind=kind, force_n=_r3(f), position_mm=_r3(p, 6), how=how,
                     basis=ld.get('basis', ''))
        if line is not None:
            entry.update(distribution='uniform along a line', line_mm=[_r3(line[0], 6), _r3(line[1], 6)],
                         position_note='the resultant, at the middle of the line')
        if inst == ground:
            ground_loads.append(dict(entry, note='on the ground instance: carried by ground, not solved'))
        else:
            applied.append((inst, f, p))
            point_loads.append((inst, f, p) if line is None else (inst, f, p, line))
            basis.append(entry)

    # ---- unknowns -------------------------------------------------------------------------------------------
    joints = [j for j in jc['joints'] if j['instance_a'] != j['instance_b']]
    rests = []
    if rest_as_contact:                          # cft-8b: a resting contact carries its normal (compression only)
        for j in joints:
            lim = _json(_g(j['row'], 'limits_json', '{}'), {}) or {}
            if isinstance(lim, dict) and lim.get('rest') is True and 'tz' not in j['transmits']:
                j['transmits'] = tuple(a for a in AXES if a in set(j['transmits']) | {'tz'})
                j['rest_contact'] = True
                rests.append(j['name'])
    friction_by_joint = {}
    for fr in jc['friction']:
        if fr['joints']:
            friction_by_joint.setdefault(fr['joints'][0], []).append(fr)
    for j in joints:
        j['friction_axes'] = tuple(a for fr in friction_by_joint.get(j['name'], ()) for a in fr['axes'])
    frames = {j['name']: _frame(manager, j, frames_in, poses) for j in joints}
    for sp in supports:
        R, o = poses(sp['instance'])
        z = sp['z']
        x = sp['x'] if sp['x'] is not None else _x_convention(z)
        frames[sp['name']] = dict(origin_mm=R @ sp['point'] + o, x=x, y=np.cross(z, x), z=z, source=sp['source'],
                                  x_source='input supports_json' if sp['x'] is not None else
                                  'convention: the assembly axis least aligned with z, made orthogonal')
        joints.append(dict(name=sp['name'], row=None, kind='support', instance_a=SUPPORTS, instance_b=sp['instance'],
                           point=None, transmits=tuple(sp['transmits']), coupling=None, friction_axes=(),
                           basis=sp['basis']))
    idx = {b: n for n, b in enumerate(bodies)}
    cols, meta = [], []

    def column(j, axis, fr):
        e = {'x': fr['x'], 'y': fr['y'], 'z': fr['z']}[axis[1]]
        r = fr['origin_mm'] / 1000.0
        c = np.zeros(6 * len(bodies))
        if axis[0] == 't':
            w = np.concatenate([e, np.cross(r, e)])
        else:
            w = np.concatenate([np.zeros(3), e])
        for inst, s in ((j['instance_b'], 1.0), (j['instance_a'], -1.0)):
            if inst in idx:
                c[6 * idx[inst]:6 * idx[inst] + 6] += s * w
        return c

    for j in joints:
        fr = frames[j['name']]
        for a in j['transmits']:
            cols.append(column(j, a, fr))
            meta.append(('joint', j['name'], a))
        for a in j['friction_axes']:
            cols.append(column(j, a, fr))
            meta.append(('friction', j['name'], a))
    b_ext = np.zeros(6 * len(bodies))
    for inst, f, p in applied:
        k = 6 * idx[inst]
        b_ext[k:k + 3] += f
        b_ext[k + 3:k + 6] += np.cross(p / 1000.0, f)
    m_eq, n_un = 6 * len(bodies), len(cols)
    A = np.array(cols).T if cols else np.zeros((m_eq, 0))
    scale = max(float(np.max(np.abs(b_ext))) if b_ext.size else 0.0, 1.0)
    tol = max(RESIDUAL_RTOL * scale, 1e-9)

    # ---- rank -----------------------------------------------------------------------------------------------
    norms = np.linalg.norm(A, axis=0) if n_un else np.zeros(0)
    norms[norms < 1e-15] = 1.0
    As = A / norms if n_un else A
    if n_un:
        U, s, Vt = np.linalg.svd(As, full_matrices=True)
        rank = int(np.sum(s > RANK_RTOL * s[0])) if s.size and s[0] > 0 else 0
    else:
        U, s, Vt, rank = np.eye(m_eq), np.zeros(0), np.zeros((0, 0)), 0
    null = Vt[rank:].T if n_un else np.zeros((0, 0))         # scaled-unknown null space, n_un x (n_un - rank)
    left = U[:, rank:]                                       # equation-space left null space, m_eq x (m_eq - rank)
    if n_un:
        xs = np.linalg.lstsq(As, -b_ext, rcond=None)[0]
        x = xs / norms
    else:
        x = np.zeros(0)
    resid = A @ x + b_ext
    driven = left @ (left.T @ b_ext) if left.size else np.zeros(m_eq)
    unbalanced = float(np.linalg.norm(driven)) > tol
    degree = n_un - rank
    mech_dim = m_eq - rank

    def _who(vecs):
        rows_ = np.where(np.max(np.abs(vecs), axis=1) > 1e-9)[0] if vecs.size else []
        return rows_

    common = dict(assembly=assembly, load_case=load_case, provenance=PROV, units=UNITS, limits=LIMITS,
                  equations=m_eq, unknowns=n_un, rank=rank, free_bodies=bodies, ground=ground,
                  gravity=dict(direction=_r3(down) if down is not None else None, direction_source=dsrc,
                               g_m_s2=g, g_source=gsrc, self_weight=self_weight),
                  weights=weights, loads=basis, ground_loads=ground_loads,
                  fasteners_weight='not applied: fastener instances are not bodies',
                  dof_note='joint axes read by dof_solver.joint_constraints; solve_dof mobility %s, '
                           'under-constrained %s' % (jc['dof']['assembly_mobility'],
                                                     [u['instance'] for u in jc['dof']['under_constrained']]),
                  supports=[dict(name=sp['name'], instance=sp['instance'], point_mm=_r3(sp['point'], 6),
                                 frame='instance (part frame)', z=_r3(sp['z']), transmits=list(sp['transmits']),
                                 basis=sp['basis'], source=sp['source']) for sp in supports] or None,
                  stored_ground=jc['ground'] if supports else None,
                  rest_contacts=dict(joints=rests, rule='rest_as_contact: a joint whose limits_json says rest also '
                                                        'carries its free normal (tz), compression only') if rests
                  else None,
                  rank_tolerance='singular values of the column-scaled matrix > %g x the largest' % RANK_RTOL,
                  invalid_joints=jc['dof']['invalid_joints'])

    motions = []
    if unbalanced:
        motions = _describe_motion(driven, bodies, poses, jc['dof'])
    if degree > 0:
        involved = sorted({meta[i][1] for i in _who(null)}, key=[j['name'] for j in joints].index)
        unique = []
        if not unbalanced:
            for i in range(n_un):
                if np.max(np.abs(null[i])) <= 1e-9:
                    unique.append(dict(joint=meta[i][1], axis=meta[i][2], kind=meta[i][0],
                                       value=round(float(x[i]), 9) + 0.0,
                                       unit='N' if meta[i][2][0] == 't' else 'N*m',
                                       label='uniquely determined despite the redundancy (its null-space row is '
                                             'zero)'))
        if stiffness and not unbalanced:
            return _shared(common, stiffness, bodies, ground, poses, joints, frames, point_loads, weight_by_body,
                           down, g, tol, degree, involved)
        out = dict(common, ok=False, verdict='redundant' if not unbalanced else 'redundant and mechanism',
                   redundant_degree=degree, redundant_joints=involved,
                   error='statically indeterminate: %d redundant degree(s) of freedom among joints %s; the shared '
                         'reactions need part stiffness (cft-8: give stiffness_json, a stiffness model of every free '
                         'body, and the frame solver in materialsScience shares them), so no reaction numbers are '
                         'given' % (degree, ', '.join(involved)),
                   uniquely_determined_components=unique, reactions=None)
        if unbalanced:
            out['free_motion'] = motions
        return out
    if unbalanced:
        return dict(common, ok=False, verdict='mechanism', mechanism_degree=mech_dim, free_motion=motions,
                    error='a mechanism: the loads drive a free motion the joints do not resist (%s); no reaction '
                          'numbers' % '; '.join(m['motion'] for m in motions), reactions=None)

    # ---- determinate: report --------------------------------------------------------------------------------
    reactions, friction = [], []
    for j in joints:
        fr = frames[j['name']]
        F, M, comp = np.zeros(3), np.zeros(3), {}
        for i, (kind, name, a) in enumerate(meta):
            if name != j['name'] or kind != 'joint':
                continue
            e = {'x': fr['x'], 'y': fr['y'], 'z': fr['z']}[a[1]]
            if a[0] == 't':
                F += x[i] * e
            else:
                M += x[i] * e
        reactions.append(_joint_report(j, fr, F, M, tol))
    for i, (kind, name, a) in enumerate(meta):
        if kind != 'friction':
            continue
        fr = frames[name]
        pair = next(f for f in jc['friction'] if f['joints'] and f['joints'][0] == name)
        friction.append(dict(
            name='%s:friction:%s' % (name, a), joint=name, joints_at_position=pair['joints'],
            instances=pair['instances'], axis=a, axis_vector=_r3(fr['z']), origin_mm=_r3(fr['origin_mm'], 6),
            demand_nm=round(float(x[i]), 9) + 0.0, demand_magnitude_nm=round(abs(float(x[i])), 9), unit='N*m',
            note='held by friction only (dof_solver): the rigid joints transmit nothing about this axis, so this is '
                 'the moment friction must carry on instance_b for the stated loads, or it turns; the slip check '
                 'is the fastening slice (cft-2)'))
    residuals, worst = [], 0.0
    for b in bodies:
        k = 6 * idx[b]
        rf, rm = float(np.linalg.norm(resid[k:k + 3])), float(np.linalg.norm(resid[k + 3:k + 6]))
        worst = max(worst, rf, rm)
        residuals.append(dict(instance=b, residual_force_n=rf, residual_moment_nm=rm, within=rf <= tol and rm <= tol))
    out = dict(common, ok=True, verdict='determinate', reactions=reactions, friction_demand=friction,
               residuals=residuals, residual_tolerance=dict(value=tol, units='N and N*m',
                                                           rule='%g x max(1, largest applied load component)'
                                                                % RESIDUAL_RTOL),
               residuals_ok=all(r['within'] for r in residuals),
               exact='unique solution of the equilibrium equations (rank = unknowns); exact within round-off')
    if stiffness:
        chk = _shared(common, stiffness, bodies, ground, poses, joints, frames, point_loads, weight_by_body, down, g,
                      tol, 0, [])
        if chk.get('ok'):
            diff = max([0.0] + [max(float(np.max(np.abs(np.array(a['force_n']) - np.array(b['force_n'])))),
                                    float(np.max(np.abs(np.array(a['moment_nm']) - np.array(b['moment_nm'])))))
                                for a in out['reactions'] for b in chk['reactions'] if a['joint'] == b['joint']])
            out['frame_check'] = dict(ran=True, largest_difference=diff, units='N and N*m',
                                      agrees=diff <= max(1e-6, 1e-6 * scale),
                                      note='a determinate assembly: equilibrium alone fixes the reactions, so the '
                                           'frame solver must give the same numbers whatever the stiffness')
        else:
            out['frame_check'] = dict(ran=True, agrees=None, refused=chk.get('error'))
    if mech_dim > 0:
        out['undriven_mechanism'] = dict(
            degree=mech_dim, note='the joints leave %d free motion(s) the stated loads do not drive; the reactions '
                                  'hold for these loads only' % mech_dim)
    return out


def _shared(common, stiffness, bodies, ground, poses, joints, frames, point_loads, weight_by_body, down, g, tol,
            degree, involved):
    """cft-8: the redundant reactions shared by the stiffness model (mech.custom.shared_reactions)."""
    from mech.custom.shared_reactions import LIMITS_C1B, solve_shared
    r = solve_shared(stiffness, bodies, ground, poses, joints, frames, point_loads, weight_by_body, down, g, tol)
    base = dict(common, redundant_degree=degree, redundant_joints=involved, provenance='cft-8 (on cft-4)',
                limits=LIMITS + '; ' + LIMITS_C1B)
    if not r.get('ok'):
        return dict(base, ok=False, verdict=r.get('verdict', 'refused'), reactions=None, error=r.get('error'),
                    knob=r.get('knob', 'stiffness_json'),
                    **{k: v for k, v in r.items() if k in ('missing', 'unknown', 'dependent', 'moving_nodes',
                                                          'free_motions', 'failed_proofs', 'instance')})
    res, model, spec = r['engine_result'], r['model'], r['spec']
    reactions, friction = [], []
    gidx = {n: k for k, gr in enumerate(res.get('redundant_groups') or []) for n in gr['joints']}
    for j in joints:
        rec = res['joints'][j['name']]
        fr = frames[j['name']]
        F, Mo = np.asarray(rec['force_n'], float), np.asarray(rec['moment_nmm'], float) / 1000.0
        rep = _joint_report(j, fr, F, Mo, tol)
        rep['unique'] = rec.get('unique', True)
        if not rep['unique']:
            rep.update(force_n=None, moment_nm=None, force_magnitude_n=None, moment_magnitude_nm=None,
                       joint_frame=dict(components={a: (round(rec['components'][a] / (1000.0 if a[0] == 'r' else 1.0),
                                                              9) + 0.0 if a not in rec['shared_components'] else None)
                                                    for a in rec['components']}),
                       shared_components=rec['shared_components'], group=gidx.get(j['name']),
                       note='not unique: this joint shares load with the others of its group through rigid parts '
                            'only, so its own split depends on joint stiffness no row holds; the components left '
                            'are fixed, and the group resultant is in joint_groups')
        reactions.append(rep)
        for a in j.get('friction_axes', ()):
            v = rec['components'][a] / (1000.0 if a[0] == 'r' else 1.0)
            friction.append(dict(name='%s:friction:%s' % (j['name'], a), joint=j['name'], axis=a,
                                 demand=round(float(v), 9) + 0.0, unit='N*m' if a[0] == 'r' else 'N',
                                 note='held by friction only (dof_solver): transmitted in the frame model; this is '
                                      'what friction must carry, the slip check is cft-2'))
    eq = res['equilibrium']
    groups = []
    for k, gr in enumerate(res.get('redundant_groups') or []):
        item = dict(group=k, joints=gr['joints'], unique=gr['unique'], note=gr['note'])
        if gr['unique']:
            item.update(from_instance=gr['from_node'].rsplit('#', 1)[0] if gr['from_node'] else ground,
                        to_instance=gr['to_node'].rsplit('#', 1)[0] if gr['to_node'] else ground,
                        about_mm=_r3(model.nodes[gr['about']], 6) if gr['about'] else None,
                        force_n=_r3(gr['force_n']), moment_nm=_r3(np.asarray(gr['moment_nmm']) / 1000.0),
                        force_magnitude_n=round(float(np.linalg.norm(gr['force_n'])), 9))
        if gr.get('resultants_on'):                # cft-8c: fixed sub-resultants on one node of the group
            item['resultants_on'] = [dict(instance=o['node'].rsplit('#', 1)[0], node=o['node'], joints=o['joints'],
                                          about_mm=_r3(model.nodes[o['about']], 6), force_n=_r3(o['force_n']),
                                          moment_nm=_r3(np.asarray(o['moment_nmm']) / 1000.0), note=o['note'])
                                     for o in gr['resultants_on']]
        groups.append(item)
    members = {}
    for bn, bo in res['beams'].items():           # cft-8b: member forces, from the unique displacements
        inst = bn.rsplit(':m', 1)[0]
        fl = np.asarray(bo['end_forces_local'], float)
        rec = members.setdefault(inst, dict(axial_min_n=None, axial_max_n=None, shear_max_n=0.0, bending_max_nm=0.0,
                                            torsion_max_nm=0.0, pieces=0))
        rec['pieces'] += 1
        for N in (-fl[0], fl[6]):                 # tension positive at each end (forces the nodes put on the piece)
            rec['axial_min_n'] = N if rec['axial_min_n'] is None else min(rec['axial_min_n'], N)
            rec['axial_max_n'] = N if rec['axial_max_n'] is None else max(rec['axial_max_n'], N)
        rec['shear_max_n'] = max(rec['shear_max_n'], float(np.hypot(fl[1], fl[2])), float(np.hypot(fl[7], fl[8])))
        rec['bending_max_nm'] = max(rec['bending_max_nm'], float(np.hypot(fl[4], fl[5])) / 1000.0,
                                    float(np.hypot(fl[10], fl[11])) / 1000.0)
        rec['torsion_max_nm'] = max(rec['torsion_max_nm'], abs(float(fl[3])) / 1000.0, abs(float(fl[9])) / 1000.0)
    for rec in members.values():
        for k in ('axial_min_n', 'axial_max_n', 'shear_max_n', 'bending_max_nm', 'torsion_max_nm'):
            rec[k] = round(float(rec[k]), 9) + 0.0
        rec['compression_max_n'] = max(0.0, -rec['axial_min_n'])
    return dict(base, ok=True, joint_groups=groups, member_forces=dict(
                    by_instance=members, note='per body, over its member pieces, at the piece ends: axial (tension '
                                              '+), shear, bending and torsion; unique (from the displacements)'),
                verdict='shared' if degree else 'determinate (frame check)',
                method='frame (cft-8): materialsScience.engines.frame_engine, exact joint constraints',
                reactions=reactions, friction_demand=friction,
                equilibrium=dict(ok=eq['ok'], force_n=_r3(eq['force_n']), moment_nm=_r3(np.asarray(eq['moment_nmm']) / 1000.0),
                                 note='ground reactions plus every applied load, about the assembly origin'),
                stiffness_model=dict(
                    bodies={b: (dict(kind='rigid', basis=sp['basis']) if sp['kind'] == 'rigid' else
                                dict(kind='members', members=len(sp['segs']), weight=sp['weight'],
                                     basis=sp['basis'] or 'not stated')) for b, sp in spec.items()},
                    nodes=len(model.nodes), beams=len(model.beams), rigid_links=len(model.links),
                    offsets=model.offsets),
                proofs=r['proofs'],
                words='%d redundant degree(s) shared by the stiffness model over %d joint(s)' % (degree, len(reactions))
                if degree else 'determinate: the frame solver repeats the equilibrium answer')


def _joint_report(j, fr, F, M, tol):
    """One joint's reaction (force F N and moment M N*m on instance_b, assembly axes) in the cft-4 form."""
    loc = {'tx': F.dot(fr['x']), 'ty': F.dot(fr['y']), 'tz': F.dot(fr['z']),
           'rx': M.dot(fr['x']), 'ry': M.dot(fr['y']), 'rz': M.dot(fr['z'])}
    axial = loc['tz']
    sense = 'none' if abs(axial) <= tol else ('compression' if axial > 0 else 'tension')
    extra = {}
    if j.get('rest_contact'):
        extra = dict(rest_contact=dict(lift_off=bool(axial < -tol), normal_n=round(float(axial), 9) + 0.0,
                                       note='a resting contact (limits_json rest) carries its normal only in '
                                            'compression: a tension here means the parts lift apart, and the '
                                            'answer does not hold'))
    return dict(extra,
        joint=j['name'], kind=j['kind'], instance_a=j['instance_a'], instance_b=j['instance_b'],
        sense='the force and moment instance_a applies to instance_b at the joint origin; instance_b applies '
              'the opposite to instance_a',
        origin_mm=_r3(fr['origin_mm'], 6), frame=dict(x=_r3(fr['x']), y=_r3(fr['y']), z=_r3(fr['z']),
                                                      source=fr['source'], x_source=fr['x_source']),
        transmits=list(j['transmits']), released=[a for a in AXES if a not in j['transmits']],
        force_n=_r3(F), moment_nm=_r3(M), force_magnitude_n=round(float(np.linalg.norm(F)), 9),
        moment_magnitude_nm=round(float(np.linalg.norm(M)), 9),
        joint_frame=dict(
            components={k: round(float(v), 9) + 0.0 for k, v in loc.items()},
            component_units={'tx': 'N', 'ty': 'N', 'tz': 'N', 'rx': 'N*m', 'ry': 'N*m', 'rz': 'N*m'},
            axial_n=round(float(axial), 9) + 0.0, axial_sense=sense,
            axial_note='positive = instance_a pushes instance_b along its outward axis (compression)',
            shear_n=round(float(math.hypot(loc['tx'], loc['ty'])), 9),
            shear_xy_n=[round(float(loc['tx']), 9) + 0.0, round(float(loc['ty']), 9) + 0.0],
            torsion_nm=round(float(loc['rz']), 9) + 0.0,
            bending_nm=round(float(math.hypot(loc['rx'], loc['ry'])), 9),
            bending_xy_nm=[round(float(loc['rx']), 9) + 0.0, round(float(loc['ry']), 9) + 0.0]))


def _describe_motion(driven, bodies, poses, dof):
    """The free motion the loads drive, per body: the projection of the load onto the left null space, read as a
    virtual twist (translation of the point at the assembly origin, rotation)."""
    out = []
    norm = float(np.linalg.norm(driven)) or 1.0
    for n, b in enumerate(bodies):
        v0, w = driven[6 * n:6 * n + 3] / norm, driven[6 * n + 3:6 * n + 6] / norm
        if max(np.linalg.norm(v0), np.linalg.norm(w)) < 1e-9:
            continue
        dsol = dof['instances'].get(b, {})
        if np.linalg.norm(w) > 1e-9:
            axis = w / np.linalg.norm(w)
            point_m = np.cross(w, v0) / w.dot(w)
            pitch = float(axis.dot(v0) / np.linalg.norm(w))
            text = '%s rotates about %s through %s mm' % (b, _r3(axis, 6), _r3(point_m * 1000.0, 3))
            if abs(pitch) > 1e-9:
                text += ' while sliding along it (pitch %g m/rad)' % pitch
            out.append(dict(instance=b, motion=text, kind='rotation', axis=_r3(axis, 6),
                            point_on_axis_mm=_r3(point_m * 1000.0, 6), pitch_m_per_rad=pitch,
                            dof_solver_free=dsol.get('free', []), dof_solver_unintended=dsol.get('unintended', [])))
        else:
            d = v0 / np.linalg.norm(v0)
            out.append(dict(instance=b, motion='%s translates along %s' % (b, _r3(d, 6)), kind='translation',
                            direction=_r3(d, 6), dof_solver_free=dsol.get('free', []),
                            dof_solver_unintended=dsol.get('unintended', [])))
    return out
