"""
@module assembly_orchestrator.custom.ao_composite

ao-2 (ASSEMBLY_ORCHESTRATOR_PLAN): the composite an Assembly Orchestrator AI is built from, as contracts, and a
checker for one wiring of them. No model is loaded and nothing is trained here: this is the frame the parts plug
into, so each part (a perception model, the twin, an arm agent) can be built and swapped on its own.

THE PRINCIPLE (Dustin 2026-12-23): simulation-native facts (an object's pose and identity, a ray cast, a clearance,
a look-ahead) are NOT lost on the real shelf. Perception agents keep a live twin of the real scene, and every agent
reads that twin in simulation and in reality alike. So those facts are not removed after training; they are
ESTIMATES, and the frame makes that explicit:
- an object reaches an agent as an OBJECT TOKEN: pose, covariance, age, confidence, source;
- a learned consumer of tokens is trained against the perception stack's MEASURED error model (never a guessed
  one: an unknown error model leaves the component unproven);
- a divergence monitor compares what the twin predicts each camera sees with what it sees, so the twin knows when
  it is wrong;
- what vision cannot give (contact force, friction, seating) comes from joint torque / current / force sensing,
  or stays unknown.

THE TWIN IS THE OBSERVATION (Dustin 2026-12-24). The sim and the real scene are two parts of one way of observing
reality: a sim shape is ASSUMED to match its real part unless an EVENT proves otherwise. Agents therefore read the
twin as though it were real (every face, every angle, any probe), and cameras do not have to capture everything;
they have to catch events. EVENT_KINDS lists them. So the error an agent lives with is not per-frame camera noise:
it is the misalignment that stays BELOW the event threshold, plus the time an event takes to be noticed. The
error model's fields are read that way (position / rotation sigma = undetected misalignment; delay = time to
notice; miss rate = events missed).

Metric: positions m, angles rad (quaternion w x y z), time s, force N, torque N m. Pure: dicts in, dicts out.
"""
import numbers
import numpy as np

# ---------------------------------------------------------------- signals

SIGNALS = {
    'camera_frame': 'an image with its camera id and capture time (source: a real camera, or the sim camera at the '
                    'same pose)',
    'joint_state': 'positions, velocities and measured torque or current per joint, with time (source: hardware or '
                   'sim)',
    'force_sense': 'wrist / jaw / hook / platform force readings (source: hardware or sim)',
    'camera_pose': 'each camera\'s pose in the twin frame, with covariance and age',
    'detections_2d': 'per frame: boxes or masks with class scores',
    'object_tokens': 'the scene as OBJECT_TOKEN records',
    'twin_state': 'the simulated world matched to reality: bodies, poses, velocities',
    'twin_answers': 'answers to queries on the twin: ray casts, distances, clearance of a path, a short look-ahead',
    'divergence': 'events (EVENT_KINDS): the twin is assumed right until one arrives; each names its subject and '
                  'evidence',
    'physics_features': 'computed, not learned: predicted joint torques, margins to rating / reach / travel, time '
                        'to contact',
    'step_plan': 'the assembly step to do: actions, elements and tools chosen, from the feasibility ladder',
    'skill_command': 'one skill for one device agent, with its goal',
    'actuation': 'a device agent\'s proposed motion command',
    'checked_actuation': 'an actuation the shield has passed (or replaced by a stop)',
}
# What can prove the twin wrong. The first three are seen by cameras; the last is not a shape, so no camera sees
# it: it is the same rule (assume the sim, watch for the event) applied to force, and its detector is whatever the
# drive already measures (motor current / joint torque), or an added force sensor.
EVENT_KINDS = {
    'new_object': 'something entered the scene that the twin does not hold',
    'object_update': 'a known object is not where, or not what, the twin says (moved, removed, re-identified)',
    'camera_moved': 'a real camera no longer matches its twin camera',
    'force_mismatch': 'a measured joint torque, motor current or force differs from what the twin predicts for the '
                      'same motion (a slip, a jam, an unseated part, a wrong mass or friction)',
    # seen by neither camera nor drive: a fixed photo-sensor against the twin's ray cast from a laser on the arm
    'alignment_mismatch': 'an alignment laser\'s photo-sensor is lit or dark where the twin\'s ray cast says the '
                          'opposite: the arm is not where the twin holds it, or the beam is blocked (ao_lasers)',
}


def event(kind, subject, time_s, evidence, magnitude=None):
    """One event from the divergence monitor: what kind, which twin body or camera, when, the evidence it rests
    on, and how far off (None if not measured)."""
    if kind not in EVENT_KINDS:
        raise ValueError('unknown event kind %r' % kind)
    return dict(kind=kind, subject=subject, time_s=time_s, evidence=evidence, magnitude=magnitude)


SOURCES = ('camera_frame', 'joint_state', 'force_sense', 'step_plan')   # come from outside the composite
SINK = 'checked_actuation'                                             # the only thing hardware / sim accepts

OBJECT_TOKEN = (
    ('id', 'the twin\'s body id'),
    ('part_ref', 'the catalogue part it was identified as (our own mesh), or "" when unidentified'),
    ('position_m', 'x y z in the twin frame'),
    ('quaternion', 'w x y z in the twin frame'),
    ('covariance', '6 values: position variance (m^2) x y z, rotation variance (rad^2) about x y z'),
    ('age_s', 'time since it was last confirmed against reality (no event since)'),
    ('confidence', '0..1 that the identification is right'),
    ('source', 'which perception component(s) last updated it'),
)
TOKEN_WIDTH = 3 + 4 + 6 + 1 + 1   # the numeric part an agent reads (id / part_ref / source are embedded separately)

# ---------------------------------------------------------------- component kinds

IMPL = ('classical', 'residual', 'learned')
# kind -> (consumes, produces, allowed implementations, agent_hosting category)
KINDS = {
    'perception.camera_registration': (('camera_frame',), ('camera_pose',), IMPL, '3d-reconstruction'),
    'perception.detector_2d': (('camera_frame',), ('detections_2d',), ('learned',), 'vision'),
    'perception.pose_3d': (('camera_frame', 'camera_pose', 'detections_2d'), ('object_tokens',), IMPL,
                           '3d-reconstruction'),
    'twin.world_state': (('object_tokens', 'joint_state'), ('twin_state',), ('classical',), None),
    'twin.query': (('twin_state',), ('twin_answers',), ('classical',), None),
    'twin.divergence_monitor': (('twin_state', 'camera_frame', 'camera_pose', 'joint_state'), ('divergence',),
                                ('classical', 'learned'),
                                'vision'),
    'physics.features': (('twin_state', 'joint_state'), ('physics_features',), ('classical',), None),
    'agent.orchestrator': (('step_plan', 'object_tokens', 'twin_answers', 'divergence'), ('skill_command',), IMPL,
                           'robot-orchestration'),
    'agent.device': (('skill_command', 'joint_state', 'object_tokens', 'physics_features'), ('actuation',), IMPL,
                     None),   # category by device: robot-arm for an arm, robot-tool for the rest
    'safety.shield': (('actuation', 'joint_state', 'force_sense', 'divergence'), ('checked_actuation',),
                      ('classical',), None),
}
DEVICES = ('arm', 'gantry', 'hoist', 'lift', 'vice')
OPTIONAL_INPUTS = {   # may be left unwired without breaking the contract
    'agent.device': ('physics_features', 'object_tokens'),
    'agent.orchestrator': ('twin_answers',),
    'perception.pose_3d': ('detections_2d',),
    'safety.shield': ('force_sense',),
}


def component(name, kind, impl='classical', device=None, model=None, error_model=None, latency_s=None, notes=''):
    """One part of the composite.
    impl         classical (equations / a controller), residual (a controller plus a learned correction) or learned
    device       for agent.device: which element kind it drives
    model        for a learned or residual part: the model it is built on (a Hugging Face id or our own policy name)
    error_model  for a learned or residual consumer of object_tokens: the measured error model it was trained
                 against (see error_model()); None = not trained against one
    latency_s    its measured worst latency; None = unknown"""
    if kind not in KINDS:
        raise ValueError('unknown kind %r' % kind)
    if impl not in KINDS[kind][2]:
        raise ValueError('%s cannot be %s (allowed: %s)' % (kind, impl, ', '.join(KINDS[kind][2])))
    if kind == 'agent.device' and device not in DEVICES:
        raise ValueError('agent.device needs device in %s' % (DEVICES,))
    cat = KINDS[kind][3]
    if kind == 'agent.device':
        cat = 'robot-arm' if device == 'arm' else 'robot-tool'
    return dict(name=name, kind=kind, impl=impl, device=device, model=model, error_model=error_model,
                latency_s=latency_s, category=cat, notes=notes)


# ---------------------------------------------------------------- the estimator's error, measured

def error_model(name, position_sigma_m, rotation_sigma_rad, delay_s, miss_rate, mislabel_rate, basis):
    """What the perception stack really does to the truth, MEASURED on real cameras and a known part. Every value
    needs the measurement it came from (basis); a value not measured is None and the model is then incomplete."""
    m = dict(name=name, position_sigma_m=position_sigma_m, rotation_sigma_rad=rotation_sigma_rad, delay_s=delay_s,
             miss_rate=miss_rate, mislabel_rate=mislabel_rate, basis=basis)
    # measured means a NUMBER in its range: a value that is no number (NaN), below 0, or a rate above 1 is not a measurement
    def measured(k):
        v = m[k]
        return (isinstance(v, numbers.Real) and not isinstance(v, bool) and v == v and 0 <= v < float('inf')
                and (v <= 1 or k not in ('miss_rate', 'mislabel_rate')))
    m['complete'] = bool(basis) and all(measured(k) for k in (
        'position_sigma_m', 'rotation_sigma_rad', 'delay_s', 'miss_rate', 'mislabel_rate'))
    return m


def token(id_, part_ref, position_m, quaternion, covariance=(0.0,) * 6, age_s=0.0, confidence=1.0, source='sim'):
    return dict(id=id_, part_ref=part_ref, position_m=list(position_m), quaternion=list(quaternion),
                covariance=list(covariance), age_s=age_s, confidence=confidence, source=source)


def token_vector(t):
    """The numeric part of a token, in OBJECT_TOKEN order (TOKEN_WIDTH values)."""
    return np.array(list(t['position_m']) + list(t['quaternion']) + list(t['covariance'])
                    + [t['age_s'], t['confidence']], float)


def _quat_mul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def observe(truth, em, rng, scale=1.0, other_parts=()):
    """What an agent is given in training: the simulator's exact token passed through the measured error model.
    scale in [0, 1] is the curriculum's state-error axis (0 = exact state, 1 = the measured error). Returns the
    observed token, or None when the object is missed this step. Refuses an incomplete error model: a guessed
    error would teach the wrong robustness."""
    if not em.get('complete'):
        raise ValueError('error model %r is incomplete: measure it before training against it' % em.get('name'))
    if not 0.0 <= scale <= 1.0:
        raise ValueError('scale must be within 0..1')
    if rng.random() < em['miss_rate'] * scale:
        return None
    sp, sr = em['position_sigma_m'] * scale, em['rotation_sigma_rad'] * scale
    rot = rng.normal(0.0, sr, 3) if sr else np.zeros(3)
    ang = float(np.linalg.norm(rot))
    dq = np.array([1.0, 0, 0, 0]) if ang < 1e-12 else np.concatenate(
        [[np.cos(ang / 2)], np.sin(ang / 2) * rot / ang])
    q = _quat_mul(dq, np.asarray(truth['quaternion'], float))
    part, conf = truth['part_ref'], 1.0 - em['mislabel_rate'] * scale
    if other_parts and rng.random() < em['mislabel_rate'] * scale:
        part = other_parts[int(rng.integers(len(other_parts)))]
    return token(truth['id'], part,
                 np.asarray(truth['position_m'], float) + (rng.normal(0.0, sp, 3) if sp else 0.0),
                 q / np.linalg.norm(q), [sp ** 2] * 3 + [sr ** 2] * 3, em['delay_s'] * scale, conf,
                 'error-model:%s' % em['name'])


# ---------------------------------------------------------------- checking one composition

def check_composition(components, element_kinds=(), period_s=None):
    """Is this set of components a valid Assembly Orchestrator? -> dict(ok, errors, unknown, order, latency_s).
    ok False: a rule is broken. ok None: valid as wired, but something is unproven (named in `unknown`)."""
    errors, unknown = [], []
    names = [c['name'] for c in components]
    if len(set(names)) != len(names):
        errors.append('component names must be unique')
    by_kind = {}
    for c in components:
        by_kind.setdefault(c['kind'], []).append(c)
    produced = {}
    for c in components:
        for s in KINDS[c['kind']][1]:
            produced.setdefault(s, []).append(c['name'])
    # 1. every input is produced or is an outside source (optional inputs may be absent)
    for c in components:
        for s in KINDS[c['kind']][0]:
            if s in SOURCES or s in produced:
                continue
            if s in OPTIONAL_INPUTS.get(c['kind'], ()):
                continue
            errors.append('%s needs %s, which nothing produces' % (c['name'], s))
    # 2. the only path to hardware is through a shield, and the shield is never learned (enforced by KINDS)
    if not by_kind.get('safety.shield'):
        errors.append('no safety.shield: an actuation would reach hardware unchecked')
    # 3. the orchestrator actuates nothing (its kind produces only skill_command); one orchestrator
    if len(by_kind.get('agent.orchestrator', [])) != 1:
        errors.append('exactly one agent.orchestrator is needed (found %d)' % len(by_kind.get('agent.orchestrator', [])))
    # 4. whoever reads object tokens relies on the twin being right: a divergence monitor must exist
    reads_tokens = [c for c in components if 'object_tokens' in KINDS[c['kind']][0] and 'object_tokens' in produced]
    if reads_tokens and not by_kind.get('twin.divergence_monitor'):
        errors.append('object tokens are used but there is no twin.divergence_monitor: nothing would notice a wrong '
                      'twin')
    # 5. a learned or residual reader of tokens must have been trained against a complete measured error model
    for c in reads_tokens:
        if c['impl'] in ('learned', 'residual') and c['kind'] != 'twin.world_state':
            em = c['error_model']
            if em is None:
                unknown.append('%s is %s and reads object tokens, but names no measured error model' % (
                    c['name'], c['impl']))
            elif not em.get('complete'):
                unknown.append('%s: error model %r is incomplete' % (c['name'], em.get('name')))
    # 6. a learned or residual part names the model it is built on
    for c in components:
        if c['impl'] in ('learned', 'residual') and not c['model']:
            unknown.append('%s is %s but names no model' % (c['name'], c['impl']))
    # 7. every element kind of the configuration has a device agent
    have = {c['device'] for c in by_kind.get('agent.device', [])}
    for k in sorted(set(element_kinds) & set(DEVICES)):
        if k not in have:
            errors.append('no agent.device for the configuration\'s %s' % k)
    # 8. order: a component runs after the producers of its inputs (the twin loop closes through hardware, not here)
    order, placed, left = [], set(SOURCES), list(components)
    while left:
        ready = [c for c in left if all(s in placed or s not in produced for s in KINDS[c['kind']][0])]
        if not ready:
            errors.append('a cycle among %s' % ', '.join(c['name'] for c in left))
            break
        for c in ready:
            order.append(c['name'])
            left.remove(c)
        # a signal counts as available only once ALL its producers have run
        done = set(order)
        placed = set(SOURCES) | {s for s, ps in produced.items() if set(ps) <= done}
    # 9. latency: camera to checked actuation, the sum over the ordered chain, against the control period
    lat = [c['latency_s'] for c in components]
    # a latency that is no number, or below 0, is not a measurement (NaN would pass every "over the period" test)
    odd = [c['name'] for c in components if c['latency_s'] is not None and not (
        isinstance(c['latency_s'], numbers.Real) and not isinstance(c['latency_s'], bool) and 0 <= c['latency_s'] < float('inf'))]
    total = None if odd or any(v is None for v in lat) else float(sum(lat))
    if odd:
        errors.append('a latency is a time of 0 or more: %s' % ', '.join(odd))
    elif total is None:
        unknown.append('a component\'s latency is not measured, so the loop time is unknown')
    elif period_s is not None and total > period_s:
        errors.append('the chain takes %.4f s, over the %.4f s period' % (total, period_s))
    if period_s is None:
        unknown.append('no control period given')
    return dict(ok=False if errors else (None if unknown else True), errors=errors, unknown=unknown, order=order,
                latency_s=total, categories=sorted({c['category'] for c in components if c['category']}))
