"""Selftest of shelving.custom.agent_curriculum (mfc-agent planning).  python -m shelving.agent_curriculum_selftest"""
import sys

from shelving.custom import agent_curriculum as C

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def _raises(f):
    try:
        f()
    except ValueError:
        return True
    return False


ONE = {'mass_class_kg': 1, 'part_family': 'box', 'start_pose': 'fixed'}


def spine(prefix='', d=ONE):
    """reach -> grasp -> lift -> transport -> place -> release, each depending on the one before."""
    names, rows, prev = [], [], None
    for sk in ('reach', 'grasp', 'lift', 'transport', 'place', 'release'):
        n = '%s%s' % (prefix, sk)
        rows.append(C.stage(n, sk, d, [prev] if prev else []))
        names.append(n)
        prev = n
    return rows


base = spine()
r = C.check_curriculum(base)
check('the 1 kg spine (reach .. release) is a valid curriculum, ordered prerequisites first',
      r['ok'] and r['order'].index('reach') < r['order'].index('grasp') < r['order'].index('release'), r)
bad = base + [C.stage('loop_a', 'reach', ONE, ['loop_b']), C.stage('loop_b', 'reach', ONE, ['loop_a'])]
check('a cycle is refused', not C.check_curriculum(bad)['ok'] and 'cycle' in C.check_curriculum(bad)['errors'][0])
check('a missing prerequisite, an unknown axis and an unknown level are refused',
      not C.check_curriculum([C.stage('x', 'reach', ONE, ['nope'])])['ok']
      and not C.check_curriculum([C.stage('x', 'reach', {'speed': 1})])['ok']
      and not C.check_curriculum([C.stage('x', 'reach', {'mass_class_kg': 3})])['ok'])
check('grasp with no reach stage before it is refused (the skill spine)',
      not C.check_curriculum([C.stage('g', 'grasp', ONE)])['ok'])
hard = dict(ONE, part_family='cylinder')
check('a grasp may follow a reach at an easier difficulty, not a harder one',
      C.check_curriculum([C.stage('r', 'reach', ONE), C.stage('g', 'grasp', hard, ['r'])])['ok']
      and not C.check_curriculum([C.stage('r', 'reach', hard), C.stage('g', 'grasp', ONE, ['r'])])['ok'])
five = dict(ONE, mass_class_kg=5)
ten = dict(ONE, mass_class_kg=10)
check('mass classes go up one class at a time (D-mfc-5): 1 -> 5 kg passes, 1 -> 10 kg is refused',
      C.check_curriculum(base + [C.stage('reach5', 'reach', five, ['reach'])])['ok']
      and not C.check_curriculum(base + [C.stage('reach10', 'reach', ten, ['reach'])])['ok'])
check('open stages: only reach at the start; grasp opens once reach is promoted',
      C.open_stages(base, set()) == ['reach'] and C.open_stages(base, {'reach'}) == ['grasp'])
check('promotion: undecided threshold or unknown rate -> None; otherwise against the threshold',
      C.promote(base[0], 0.99) is None and C.promote(C.stage('s', 'reach', ONE, success={'metric': 'success_rate',
      'threshold': 0.9, 'over': 'seeds'}), 0.95) is True and C.promote(base[0], None) is None)

steps = [{'step': i, 'skill': k} for i, k in enumerate(('reach', 'grasp', 'lift', 'transport', 'place', 'release'))]
pol = [C.policy_artifact(k, 1, 'scripted', bytes_=b) for k, b in
       (('reach', 10), ('grasp', 40), ('lift', 20), ('transport', 30), ('place', 25), ('release', 5))]
lo = C.loadout(steps, pol)
check('loadout: only the active step and the next are loaded; peak = largest adjacent pair (grasp + lift = 60), '
      'not the sum (130)', lo['peak_bytes'] == 60 and lo['peak_at'] == 1 and lo['all_bytes'] == 130, lo)
check('loadout with prefetch 0: the largest single agent (40)', C.loadout(steps, pol, prefetch=0)['peak_bytes'] == 40)
pol2 = pol + [C.policy_artifact('grasp', 2, 'behaviour_cloned', bytes_=15)]
check('loadout takes the newest version of a skill (grasp v2, 15): peak becomes transport + place = 55',
      C.loadout(steps, pol2)['peak_bytes'] == 55 and 'grasp@v2' in C.loadout(steps, pol2)['policies'])
check('loadout: a missing policy or an unknown size leaves the peak unknown, never 0',
      C.loadout(steps, pol[:-1])['peak_bytes'] is None
      and C.loadout(steps, pol[:-1] + [C.policy_artifact('release', 1)])['peak_bytes'] is None)
check('policy versions are positive integers; unknown status refused', all(
    _raises(f) for f in (lambda: C.policy_artifact('reach', '1'), lambda: C.policy_artifact('reach', 1, 'magic'))))
env = C.task_environment('t', 'world', 'parol6-ssg48', ['part@r1'], randomise=[
    dict(quantity='friction pla/steel', low=0.20, high=0.30, unit='', basis='cited'),
    dict(quantity='mass', low=0.9, high=1.1, unit='kg', basis='')])
check('task environment: a range with a basis is randomised; one without stays fixed and is named',
      [r['quantity'] for r in env['randomise']] == ['friction pla/steel'] and env['fixed_unsourced'] == ['mass'], env)
e = C.episode('t', 'reach@v1', 3, 'failure')
check('episode: a failure is a kept row; the after-the-fact check is None until run',
      e['outcome'] == 'failure' and e['real_check'] is None and _raises(lambda: C.episode('t', 'p', 1, 'meh')))


g = [C.stage('g_trav', 'traverse', ONE), C.stage('g_lock', 'lock', ONE, ['g_trav'])]
check('gantry is a tool with its own spine: lock needs traverse first; a stage records its tool and level',
      C.check_curriculum(g)['ok'] and g[1]['tools'] == ['gantry'] and g[1]['level'] == 'tool'
      and not C.check_curriculum([C.stage('l', 'lock', ONE)])['ok'])
h = [C.stage('h_att', 'attach', ONE), C.stage('h_in', 'haul_in', ONE, ['h_att'])]
ho = C.stage('ho', 'hand_off', ONE, ['release', 'h_in'], tools=['arm', 'hoist'])
check('orchestration: a hand-off between arm and hoist is valid once both tools have stages before it',
      C.check_curriculum(base + h + [ho])['ok'] and ho['level'] == 'orchestration', C.check_curriculum(base + h + [ho]))
check('orchestration: refused when a commanded tool has no stage of its own before it, or with too few tools',
      not C.check_curriculum(base + [C.stage('ho', 'hand_off', ONE, ['release'], tools=['arm', 'hoist'])])['ok']
      and not C.check_curriculum(base + [C.stage('sl', 'share_load', ONE, ['release'], tools=['arm'])])['ok'])
check('every tool kind has skills, every skill has its spine entry, and orchestration skills actuate no tool',
      set(C.TOOL_SKILLS) == {'arm', 'gantry', 'hoist', 'jig_lift', 'vice'}
      and all(k in C.SKILL_PREREQ for k in C.SKILLS) and not set(C.ORCHESTRATION_SKILLS) & set(C.TOOL_OF))
usable = [m for m in C.BASE_MODELS if m['verdict'].startswith('usable')]
check('base models: a usable one has open code and open weights; Gemma and non-commercial weights are excluded; '
      'every entry has a source', usable and all(m['weights'].lower() in ('apache-2.0', 'mit') for m in usable)
      and all(m['verdict'].startswith('excluded') for m in C.BASE_MODELS if m['weights'] in ('gemma',)
              or 'oncommercial' in m['weights']) and all(m['src'] for m in C.BASE_MODELS))

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
