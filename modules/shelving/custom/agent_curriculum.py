"""
@module shelving.custom.agent_curriculum

mfc-agent planning (MICROFACTORY_CONFIG_PLAN "Agents"; D-mfc-11, Dustin 2026-12-23): the data structures training
will need, set up BEFORE any training (training is deferred). Pure: dicts in, dicts out; no torch, no rows yet.
Temporary home: these become row classes of their own module once one is chosen.

TWO LEVELS (Dustin 2026-12-23): TOOL-SPECIFIC agents each actuate one tool (an arm, a gantry, a hoist, a jig lift,
a vice); ORCHESTRATION agents command several tools' agents for one action (sequence a step, hand a part off, share a
load, change a tool head, clear a path) and actuate nothing themselves. The gantries (top XY gantry with its rotating
plate and sub-gantry, and the arm tracks an arm locks to) are tools with their own agent.

SMALL AGENTS, LOADED ONE AT A TIME. Nothing is one big policy:
- SKILL agents (tool level): one small policy per basic skill of one tool kind (TOOL_SKILLS), goal-conditioned
  (a target pose, a part family). Arm skills work in TASK SPACE (tool-point motion + gripper), so one skill serves
  every arm; gantry, hoist, lift and vice skills work in their own axes;
- EMBODIMENT adapters: per arm, task space -> joints. Analytic (the reach IK / a controller), not learned, so no
  skill carries an arm's kinematics;
- STATE encoders: per part family; at first the simulator's own state (privileged), so none is needed yet;
- ORCHESTRATION agents (ORCHESTRATION_SKILLS): the sequencer of an assembly step's skill order (from the shelf
  plan, symbolic at first), hand-offs between tools, load sharing (consults microfactory_action's split), tool-head
  changes and clearing paths between carriages;
- the SHIELD: the force checks (ratings, capacities) online and after the fact (ag-4); never learned.
A scenario's LOADOUT is the skills its steps use. Only the active step's agent and the next one (prefetch) are
loaded, so the peak memory is the largest adjacent pair, not the sum.

CURRICULUM. A graph of stages. A stage = one skill on one task family at one difficulty, with prerequisites, its
success criterion and the seeds it is scored on. Difficulty axes are named, each an ordered list of levels: the
mass class follows D-mfc-5 (lowest first); a randomised range must carry its source, or the axis stays fixed.
A stage is open only when every prerequisite is promoted. The promotion threshold is a decision (Dustin), not a
default: an unset threshold leaves promotion unknown.
"""
import json

#: TOOL-SPECIFIC skills: each agent actuates ONE tool (Dustin 2026-12-23: tool-specific agentic behaviour and tool
#: orchestration are different things). tool kind -> its basic skills.
TOOL_SKILLS = {
    'arm': ('reach', 'grasp', 'lift', 'transport', 'place', 'insert', 'release', 'dock'),
    'gantry': ('traverse', 'lock', 'unlock', 'index_plate', 'relocate'),   # top XY gantry, sub-gantry, arm tracks
    'hoist': ('attach', 'haul_in', 'pay_out', 'hold', 'detach'),
    'jig_lift': ('raise', 'lower', 'hold_height'),
    'vice': ('seat', 'clamp', 'feed', 'unclamp'),
}
#: ORCHESTRATION skills: an agent that commands several tools' agents for one action (it actuates nothing itself).
ORCHESTRATION_SKILLS = ('sequence_step', 'hand_off', 'share_load', 'change_tool', 'clear_path')
SKILLS = tuple(k for v in TOOL_SKILLS.values() for k in v) + ORCHESTRATION_SKILLS
TOOL_OF = {k: t for t, v in TOOL_SKILLS.items() for k in v}
#: the skill each one presupposes on the same tool (reach before grasp, ...): the curriculum's spine
SKILL_PREREQ = {'reach': (), 'grasp': ('reach',), 'lift': ('grasp',), 'transport': ('lift',), 'place': ('transport',),
                'insert': ('place',), 'release': ('place',), 'dock': ('reach',),
                'traverse': (), 'lock': ('traverse',), 'unlock': ('lock',), 'index_plate': (), 'relocate': ('unlock',),
                'attach': (), 'haul_in': ('attach',), 'pay_out': ('haul_in',), 'hold': ('haul_in',),
                'detach': ('pay_out',),
                'raise': (), 'lower': ('raise',), 'hold_height': ('raise',),
                'seat': (), 'clamp': ('seat',), 'feed': ('clamp',), 'unclamp': ('clamp',),
                'sequence_step': (), 'hand_off': (), 'share_load': (), 'change_tool': (), 'clear_path': ()}
#: which tools an orchestration skill needs at least: checked against the stage's own 'tools'
ORCHESTRATION_NEEDS = {'sequence_step': 1, 'hand_off': 2, 'share_load': 2, 'change_tool': 1, 'clear_path': 2}

#: Open base models considered for fine-tuning (read 2026-12-23: GitHub license API, Hugging Face model API and
#: cards). USABLE needs open code AND open weights AND open base models underneath; otherwise excluded or unclear.
BASE_MODELS = (
    dict(name='SmolVLA (lerobot/smolvla_base)', framework='pytorch (LeRobot)', params=450046176, code='Apache-2.0',
         weights='apache-2.0', base='HuggingFaceTB/SmolVLM2-500M-Video-Instruct (apache-2.0)', verdict='usable',
         src='https://huggingface.co/lerobot/smolvla_base ; https://github.com/huggingface/lerobot'),
    dict(name='RDT (rdt-170m, rdt-1b)', framework='pytorch', params=None, code='MIT', weights='mit', base='not checked',
         verdict='usable (base encoders not yet checked)',
         src='https://huggingface.co/robotics-diffusion-transformer/rdt-170m ; '
             'https://github.com/thu-ml/RoboticsDiffusionTransformer'),
    dict(name='HPT (small 3.1M .. xlarge 226.8M)', framework='pytorch', params=3100000, code='MIT', weights='none stated',
         base='', verdict='unclear: the model cards declare no licence (code MIT)',
         src='https://github.com/liruiw/HPT ; https://huggingface.co/liruiw/hpt-base'),
    dict(name='ACT / Diffusion Policy (LeRobot checkpoints)', framework='pytorch (LeRobot)', params=None,
         code='MIT (originals), Apache-2.0 (LeRobot)', weights='apache-2.0', base='',
         verdict='usable as ARCHITECTURES; their checkpoints are for other robots and sim tasks',
         src='https://huggingface.co/lerobot/act_aloha_sim_transfer_cube_human ; https://github.com/tonyzhaozh/act ; '
             'https://github.com/real-stanford/diffusion_policy'),
    dict(name='Octo (small, base 1.5)', framework='jax/flax + tensorflow (not pytorch)', params=None, code='MIT',
         weights='mit', base='', verdict='open, but not pytorch: a port would be needed',
         src='https://github.com/octo-models/octo ; https://huggingface.co/rail-berkeley/octo-base-1.5'),
    dict(name='CrossFormer', framework='jax/flax + tensorflow (not pytorch)', params=None, code='MIT', weights='mit',
         base='', verdict='open and cross-embodiment, but not pytorch',
         src='https://github.com/rail-berkeley/crossformer ; https://huggingface.co/rail-berkeley/crossformer'),
    dict(name='OpenVLA 7B', framework='pytorch', params=7541237184, code='MIT', weights='mit (card)',
         base='Llama-2 language model (Llama 2 Community License)', verdict='unclear: MIT card on a Llama-2 base',
         src='https://huggingface.co/openvla/openvla-7b'),
    dict(name='pi0 / pi0.5 (openpi)', framework='jax first, pytorch path', params=3501372176, code='Apache-2.0',
         weights='gemma', base='google/paligemma-3b-pt-224', verdict='excluded: Gemma terms on the weights',
         src='https://huggingface.co/lerobot/pi0_base ; https://github.com/Physical-Intelligence/openpi'),
    dict(name='GR00T N1.5 3B', framework='pytorch', params=2724163520, code='Apache-2.0',
         weights='NVIDIA OneWay Noncommercial License', base='', verdict='excluded: non-commercial weights',
         src='https://huggingface.co/nvidia/GR00T-N1.5-3B ; https://github.com/NVIDIA/Isaac-GR00T'),
)
STATUS = ('planned', 'scripted', 'behaviour_cloned', 'reinforced', 'retired')
#: difficulty axes: name -> ordered levels (easiest first). mass_class follows the rating classes (D-mfc-5).
AXES = {
    'mass_class_kg': (1, 5, 10, 25, 50, 75, 100),
    'part_family': ('box', 'cylinder', 'plate', 'own_mesh'),
    'clearance': ('loose', 'sliding', 'close'),
    'start_pose': ('fixed', 'perturbed'),
    'assists': ('with_lift_assists', 'arm_only'),
}


def skill(name, observation, action, goal, embodiments=('any',), notes=''):
    """A skill agent's contract. observation / action / goal: [{'field', 'unit', 'frame', 'size'}]."""
    if name not in SKILLS:
        raise ValueError('unknown skill %r' % name)
    return dict(kind='skill', name=name, tool=TOOL_OF.get(name), level='tool' if name in TOOL_OF else 'orchestration',
                observation=list(observation), action=list(action), goal=list(goal),
                embodiments=list(embodiments), prerequisites=list(SKILL_PREREQ[name]), notes=notes)


def policy_artifact(skill_name, version, status='planned', parameters=None, bytes_=None, architecture='',
                    file_ref='', trained_by='', licence='', basis=''):
    """One trained (or scripted) policy for a skill. parameters / bytes_ None = unknown until an architecture is
    chosen and built (never 0)."""
    if status not in STATUS:
        raise ValueError('unknown status %r' % status)
    if not isinstance(version, int) or version < 1:
        raise ValueError('version is a positive integer')
    return dict(kind='policy', name='%s@v%s' % (skill_name, version), skill=skill_name, version=version, status=status,
                parameters=parameters, bytes=bytes_, architecture=architecture, file_ref=file_ref,
                trained_by=trained_by, licence=licence, basis=basis)


def stage(name, skill_name, difficulty, prerequisites=(), success=None, seeds=(), tools=(), notes=''):
    """One curriculum stage. difficulty: {axis: level}. success: {'metric', 'threshold' (None = undecided), 'over'}.
    tools: for an orchestration stage, the tool kinds it commands; a tool stage is its skill's own tool."""
    t = [TOOL_OF[skill_name]] if skill_name in TOOL_OF else list(tools)
    return dict(kind='stage', name=name, skill=skill_name, tools=t,
                level='tool' if skill_name in TOOL_OF else 'orchestration',
                difficulty=dict(difficulty), prerequisites=list(prerequisites),
                success=dict(success or {'metric': 'success_rate', 'threshold': None, 'over': 'held-out seeds'}),
                seeds=list(seeds), notes=notes)


def check_curriculum(stages):
    """The curriculum's rules -> dict(ok, errors, order). Every axis and level known; prerequisites exist; no cycle;
    a stage's skill prerequisites are covered by an earlier stage at no harder difficulty; mass class never jumps a
    class (D-mfc-5)."""
    by = {s['name']: s for s in stages}
    errors = []
    if len(by) != len(stages):
        errors.append('duplicate stage names')
    for s in stages:
        if s['skill'] not in SKILLS:
            errors.append('%s: unknown skill %s' % (s['name'], s['skill']))
        for a, lv in s['difficulty'].items():
            if a not in AXES:
                errors.append('%s: unknown axis %s' % (s['name'], a))
            elif lv not in AXES[a]:
                errors.append('%s: unknown level %s of %s' % (s['name'], lv, a))
        for p in s['prerequisites']:
            if p not in by:
                errors.append('%s: prerequisite %s missing' % (s['name'], p))
    if errors:
        return dict(ok=False, errors=errors, order=None)
    order, state = [], {}

    def visit(n, path):
        if state.get(n) == 'done':
            return True
        if state.get(n) == 'open':
            errors.append('cycle: %s' % ' -> '.join(path + [n]))
            return False
        state[n] = 'open'
        for p in by[n]['prerequisites']:
            if not visit(p, path + [n]):
                return False
        state[n] = 'done'
        order.append(n)
        return True
    for n in by:
        if not visit(n, []):
            return dict(ok=False, errors=errors, order=None)

    def harder_or_equal(a, b):   # stage a's difficulty is at least b's on every axis b names
        return all(a['difficulty'].get(x, AXES[x][0]) in AXES[x][AXES[x].index(lv):] for x, lv in b['difficulty'].items())

    def ancestors(n, seen=None):
        seen = set() if seen is None else seen
        for p in by[n]['prerequisites']:
            if p not in seen:
                seen.add(p)
                ancestors(p, seen)
        return seen
    for s in stages:
        anc = [by[a] for a in ancestors(s['name'])]
        for need in SKILL_PREREQ[s['skill']]:
            if not any(a['skill'] == need and harder_or_equal(s, a) for a in anc):
                errors.append('%s: skill %s needs an earlier %s stage at no harder difficulty'
                              % (s['name'], s['skill'], need))
        if s['level'] == 'orchestration':
            if len(s['tools']) < ORCHESTRATION_NEEDS[s['skill']]:
                errors.append('%s: %s commands at least %d tools' % (s['name'], s['skill'],
                                                                    ORCHESTRATION_NEEDS[s['skill']]))
            for t in s['tools']:
                if t not in TOOL_SKILLS:
                    errors.append('%s: unknown tool %s' % (s['name'], t))
                elif not any(a['level'] == 'tool' and a['tools'] == [t] and harder_or_equal(s, a) for a in anc):
                    errors.append('%s: orchestrates %s with no earlier %s stage at no harder difficulty'
                                  % (s['name'], t, t))
        m = s['difficulty'].get('mass_class_kg')
        if m is not None and m != AXES['mass_class_kg'][0]:
            lower = AXES['mass_class_kg'][AXES['mass_class_kg'].index(m) - 1]
            if not any(a['skill'] == s['skill'] and a['difficulty'].get('mass_class_kg') == lower for a in anc):
                errors.append('%s: %g kg needs the same skill at %g kg first (D-mfc-5)' % (s['name'], m, lower))
    return dict(ok=not errors, errors=errors, order=order if not errors else None)


def open_stages(stages, promoted):
    """Stages whose prerequisites are all promoted and that are not promoted themselves."""
    return [s['name'] for s in stages if s['name'] not in promoted and all(p in promoted for p in s['prerequisites'])]


def promote(stage_row, success_rate):
    """Promotion verdict: True / False against the stage's threshold; None while the threshold is undecided or the
    rate unknown."""
    t = stage_row['success'].get('threshold')
    if t is None or success_rate is None:
        return None
    return success_rate >= t


def loadout(steps, policies, prefetch=1):
    """A scenario's steps [{'step', 'skill'}] -> the policies it needs and the peak memory when only the active step
    and the next `prefetch` are loaded. A missing policy or an unknown size leaves the peak unknown (never 0)."""
    by_skill = {}
    for p in policies:
        if p['status'] != 'retired':
            cur = by_skill.get(p['skill'])
            if cur is None or p['version'] > cur['version']:
                by_skill[p['skill']] = p
    need = []
    for s in steps:
        if s['skill'] not in need:
            need.append(s['skill'])
    missing = [k for k in need if k not in by_skill]
    out = dict(skills=need, policies=[by_skill[k]['name'] for k in need if k in by_skill], missing=missing,
               prefetch=prefetch)
    if missing:
        return dict(out, peak_bytes=None, why='no policy for: %s' % ', '.join(missing))
    sizes = [by_skill[s['skill']]['bytes'] for s in steps]
    if any(b is None for b in sizes):
        return dict(out, peak_bytes=None, why='a policy size is unknown (architecture not chosen)')
    peak, at = 0, None
    for i in range(len(steps)):
        window = {steps[j]['skill'] for j in range(i, min(len(steps), i + 1 + prefetch))}
        b = sum(by_skill[k]['bytes'] for k in window)
        if b > peak:
            peak, at = b, steps[i]['step']
    return dict(out, peak_bytes=peak, peak_at=at, all_bytes=sum(by_skill[k]['bytes'] for k in need))


def task_environment(name, world_ref, arm, parts, jig='', actuators=(), reset_from='', randomise=(), steps_max=None,
                     success=''):
    """ag-0: one action as a task. parts: MechPartVariant refs (their own meshes). randomise: [{'quantity', 'low',
    'high', 'unit', 'basis'}]: a range with no basis is refused (the quantity stays fixed and named instead)."""
    fixed, ranges = [], []
    for r in randomise:
        if not r.get('basis'):
            fixed.append(r['quantity'])
        elif r['low'] is None or r['high'] is None or r['low'] > r['high']:
            raise ValueError('%s: range needs low <= high' % r['quantity'])
        else:
            ranges.append(dict(r))
    return dict(kind='task_environment', name=name, world=world_ref, arm=arm, parts=list(parts), jig=jig,
                actuators=list(actuators), reset_from=reset_from, randomise=ranges, fixed_unsourced=fixed,
                steps_max=steps_max, success=success)


def episode(env_ref, policy_ref, seed, outcome, metrics=None, recording_ref='', real_check=None, notes=''):
    """One run in simulation, kept whatever its outcome (failures are successful runs). real_check: the
    after-the-fact force check (ag-4); None = not run yet."""
    if outcome not in ('success', 'failure', 'timeout', 'refused'):
        raise ValueError('unknown outcome %r' % outcome)
    return dict(kind='episode', env=env_ref, policy=policy_ref, seed=seed, outcome=outcome, metrics=dict(metrics or {}),
                recording=recording_ref, real_check=real_check, notes=notes)


def to_json(rows):
    return json.dumps(rows, indent=1, sort_keys=True)
