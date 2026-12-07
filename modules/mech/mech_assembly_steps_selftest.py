"""
@module mech.mech_assembly_steps_selftest

asi-0 / asi-0a (EMBEDDED_PLAN_SET_REVIEW_R1 §4 J): the hierarchical step list of the three-way cube cubby
(mech-parametric-assembly generator 'cubby', default parameters, 49 part instances) from its joint graph by
assembly-by-disassembly with the JOINT oracle (custom/assembly_steps), and its rows. No FreeCAD.

Hand-stated constraints the order must meet (from the cubby's construction, furniture_units module doc):
  * the base cube-0-00 (the generator's ground) is the first step;
  * every one of the 25 parts is put in exactly once, every one of the 24 screws exactly once;
  * a part is put in only against parts already there (it is joined to one of them), the base excepted;
  * the screws of a join come after both parts of that join are in;
  * a captured panel goes in BEFORE the last of the four members that bound it (after that the capture is closed):
      bottom   rail-x-00, rail-x-01 (its slots), rail-y-00, rail-y-01 (its x ends stop on them)
      top      rail-x-10, rail-x-11, rail-y-10, rail-y-11
      back     post-01, post-11 (its slots), rail-x-01, rail-x-11 (bottom edge on one, top under the other)
      side-0   post-00, post-01, rail-y-00, rail-y-10 (slots on all four edges)
      side-1   post-10, post-11, rail-y-01, rail-y-11
Rows: one composition RoutingDefinition per unit (per_unit 'assembly'), one RoutingOperation (kind 'join') and one
MechAssemblyOperation per step; a second run writes no new row. An oracle that blocks every direction refuses,
naming the parts.

  PYTHONPATH=.:modules python3 -m mech.mech_assembly_steps_selftest
"""
import contextlib
import copy
import io
import json
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import assembly_steps as st  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
for n, _c, rows in mech_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource',
             'ManufacturingCapability', 'ManufacturingLimit'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
quiet(ops.extrusion_refresh, m)

print('== 0. the analyses are seeded ==')
names = set(m.objectTables.get('AnalysisDefinition', {}))
want = ['mech-assembly-steps', 'mech-assembly-geometry', 'mech-assembly-step-proof', 'mech-assembly-motion-script',
        'mech-step-geometry', 'mech-step-mobility', 'mech-step-fit', 'mech-step-insertion-run',
        'mech-step-tightening-run', 'mech-step-stability', 'mech-step-compose', 'mech-step-record']
check('the 12 assembly-step analyses ride mech_seed_pairs', all(w in names for w in want),
      str([w for w in want if w not in names]))
sols = set(m.objectTables.get('SolutionDefinition', {}))
check('the four step-kind solutions (the weave) and the four driver solutions are seeded',
      {'mech-run-step-base', 'mech-run-step-slide', 'mech-run-step-subassembly', 'mech-run-step-fasten',
       'mech-run-assembly-steps', 'mech-run-assembly-step-proof', 'mech-run-assembly-motion-script',
       'mech-run-assembly-geometry'} <= sols)

print('== 1. the cubby and its step list (joint oracle) ==')
cub = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='cubby'))
A = cub['assembly']
check('cubby generated: 49 instances (25 parts, 24 screws), 0 invalid joints',
      cub['ok'] and cub['counts']['instances'] == 49 and cub['counts']['fasteners'] == 24
      and cub['counts']['invalid_joints'] == 0, str(cub.get('counts')))
r = quiet(call_analysis, m, 'mech-assembly-steps', dict(assembly=A))
check('mech-assembly-steps ran, grade "order proposed, paths unverified"', r.get('ok') and r['level'] ==
      'order proposed, paths unverified', str(r.get('error')))
steps = r['steps']
pl = st.plan(m, A)
ctx = pl['ctx']
place = [s for s in steps if s['kind'] in ('base', 'place')]
fasten = [s for s in steps if s['kind'] == 'fasten']
check('the first step is the base cube-0-00', steps[0]['kind'] == 'base' and steps[0]['moved'] == ['cube-0-00'],
      str(steps[0]))
when = {}
for s in steps:
    if s['kind'] in ('base', 'place'):
        for b in s['moved']:
            when.setdefault(b, []).append(s['seq'])
units = r['units']
# a sub-assembly's parts are 'in' the parent when the parent step that moves it happens
for s in steps:
    if s['kind'] == 'place-unit':
        for b in units[s['moved_unit']]['bodies']:
            when.setdefault('@' + b, []).append(s['seq'])
parts = sorted(b for b in ctx.parts)
check('each of the 25 parts is put in exactly once', len(parts) == 25 and all(len(when.get(b, [])) == 1 for b in parts),
      str({b: when.get(b) for b in parts if len(when.get(b, [])) != 1}))
screws = [f for s in fasten for f in s['moved']]
check('each of the 24 screws is put in exactly once', len(screws) == 24 and len(set(screws)) == 24, str(len(screws)))


def arrival(b, unit):
    """the step of `unit` at which part b is there: its own step in that unit, or the step of that unit that brings
    the finished sub-assembly holding it (a base sub-assembly counts at its base-unit step)."""
    for s in steps:
        if s['unit'] != unit:
            continue
        if s['kind'] in ('base', 'place') and b in s['moved']:
            return s['seq']
        if s['kind'] in ('place-unit', 'base-unit') and b in units[s['moved_unit']]['bodies']:
            return s['seq']
    return None


def common_unit(xs):
    """the innermost unit in which every part of xs arrives at a step (descending while they all arrive together)."""
    u = 'main'
    while True:
        seqs = {arrival(x, u) for x in xs}
        if len(seqs) != 1:
            return u
        q = seqs.pop()
        st_ = next(s for s in steps if s['seq'] == q)
        if not st_.get('moved_unit'):
            return u
        u = st_['moved_unit']


ok, bad = True, []
for s in fasten:
    a, b = s['pair']
    if not (arrival(a, s['unit']) is not None and arrival(b, s['unit']) is not None and
            s['seq'] > arrival(a, s['unit']) and s['seq'] > arrival(b, s['unit'])):
        ok = False
        bad.append((s['seq'], s['unit'], a, b, arrival(a, s['unit']), arrival(b, s['unit'])))
check('every screw step comes after both parts it joins are in (in its own unit)', ok, str(bad[:3]))
ok, bad = True, []
for s in place:
    if s['kind'] == 'base':
        continue
    b = s['moved'][0]
    there = {x for x in ctx.parts if arrival(x, s['unit']) is not None and arrival(x, s['unit']) < s['seq']}
    if not (ctx.joined_to(b) & there):
        ok = False
        bad.append((s['seq'], b))
check('every part is put in against a part already there in its unit (no floating part)', ok, str(bad[:3]))
CAPTURE = {'panel-bottom': ['rail-x-00', 'rail-x-01', 'rail-y-00', 'rail-y-01'],
           'panel-top': ['rail-x-10', 'rail-x-11', 'rail-y-10', 'rail-y-11'],
           'panel-back': ['post-01', 'post-11', 'rail-x-01', 'rail-x-11'],
           'panel-side-0': ['post-00', 'post-01', 'rail-y-00', 'rail-y-10'],
           'panel-side-1': ['post-10', 'post-11', 'rail-y-01', 'rail-y-11']}
for p, closers in CAPTURE.items():
    u = common_unit([p] + closers)
    tp = arrival(p, u)
    last = max(arrival(c, u) for c in closers)
    check('%s goes in (step %d of %s) before the last of its bounding members %s (step %d) closes the capture' % (
        p, tp, u, '/'.join(closers), last), tp < last)
ins = sum(len(units[u]['instances']) for u in units if units[u]['parent'] is not None)
check('the hierarchy is a tree of units with a hash each; sub-assemblies (%d) are built before the step that moves '
      'them' % ins, all(units[u]['hash'] for u in units) and all(
          max(s['seq'] for s in steps if s['unit'] == u) < next(x['seq'] for x in steps if x.get('moved_unit') == u)
          for u in units if units[u]['parent'] is not None))

print('== 2. rows (asi-0, R-1) and a second run ==')
T = m.objectTables
rd = [x for x in T.get('RoutingDefinition', {}).values() if getattr(x, 'variant_ref', '') == A]
ro = [x for x in T.get('RoutingOperation', {}).values() if getattr(x, 'routing_ref', '') in {y.name for y in rd}]
mo = [x for x in T.get('MechAssemblyOperation', {}).values() if x.name in {y.name for y in ro}]
check('one RoutingDefinition per unit (per_unit assembly), one RoutingOperation (kind join) and one '
      'MechAssemblyOperation per step', len(rd) == len(units) and len(ro) == len(steps) == len(mo)
      and all(x.per_unit == 'assembly' for x in rd) and all(x.kind == 'join' for x in ro),
      '%d %d %d %d' % (len(rd), len(units), len(ro), len(mo)))
check('each MechAssemblyOperation says the step is not yet proven',
      all(json.loads(x.checks_json)['level'] == 'order proposed, paths unverified' for x in mo))
n_before = tuple(len(T.get(c, {})) for c in ('RoutingDefinition', 'RoutingOperation', 'MechAssemblyOperation'))
r2 = quiet(call_analysis, m, 'mech-assembly-steps', dict(assembly=A))
n_after = tuple(len(T.get(c, {})) for c in ('RoutingDefinition', 'RoutingOperation', 'MechAssemblyOperation'))
check('a second run gives the same steps and writes no new row', r2['steps'] == steps and n_before == n_after,
      '%s %s' % (n_before, n_after))

print('== 3. a sub-scope by hand (the left side frame: 4 cubes, 2 posts, 2 y-rails, its side panel) ==')
frame = [b for b in ctx.parts if b in ('cube-0-00', 'cube-0-01', 'cube-1-00', 'cube-1-01', 'post-00', 'post-01',
                                       'rail-y-00', 'rail-y-10', 'panel-side-0')]
tree = st.disassemble(ctx, frame, None, 'cube-0-00', tag='frame0')
fs, fu, _left = st.build_steps(ctx, tree)
seq = {}
for s in fs:
    if s['kind'] in ('base', 'place'):
        for b in s['moved']:
            seq[b] = s['seq']
    if s['kind'] == 'place-unit':
        for b in s['bodies']:
            seq.setdefault(b, s['seq'])
check('the side frame alone orders all 9 parts', len(seq) == 9, str(seq))
check('its panel goes in before the last of post-00, post-01, rail-y-00, rail-y-10',
      seq['panel-side-0'] < max(seq[c] for c in ('post-00', 'post-01', 'rail-y-00', 'rail-y-10')), str(seq))
check('joint oracle by hand: rail-y-00 against cube-0-00 alone may leave only along +y (away from the cube face) or '
      'out of the slot the key sits in', set(st.joint_free(ctx, ['rail-y-00'], ['cube-0-00'])[0]) <= {
          (0, 1, 0), (0, 0, 1), (0, 0, -1)} and (0, 1, 0) in st.joint_free(ctx, ['rail-y-00'], ['cube-0-00'])[0],
      str(st.joint_free(ctx, ['rail-y-00'], ['cube-0-00'])))

print('== 4. refusal ==')
blocked = st.plan(m, A, oracle=lambda ub, rest, d: dict(clear=False, blocking=['(test oracle)']))
check('an oracle that blocks every direction refuses, naming the parts that have no clear removal',
      not blocked['ok'] and blocked.get('refused') and 'no clear removal' in blocked['error']
      and 'panel-' in blocked['error'], str(blocked.get('error'))[:200])
cub2 = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='cubby', width_mm=260.0))
pl2 = st.plan(m, cub2['assembly'])
check('a changed parameter (width 260) gives a new assembly whose main instruction set hashes differently',
      pl2['ok'] and pl2['units']['main']['hash'] != pl['units']['main']['hash'])

print('== 5. design-fix options (2026-11-29): defaults unchanged, the notch by hand ==')
check('the default cubby keeps its name with the new options at their defaults', A == 'pa-cubby@b4276d0b7b7c', A)
cn = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='cubby', side_panel_notch='yes'))
G = lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None)
sv = next(G(i, 'variant_ref') for i in T['MechPartInstance'].values()
          if G(i, 'name') == cn['assembly'] + '/part/panel-side-0')
dims = json.loads(next(G(v, 'dims_json') for v in T['MechPartVariant'].values() if G(v, 'name') == sv))
check('side_panel_notch=yes: a new assembly; the side panel (150 x 200 x 4) has 5.5 mm corner notches (insert 5 + '
      'clearance 0.5) and volume 150 x 200 x 4 - 4 x 5.5^2 x 4 = 119516 mm3 (got %s)' % dims.get('volume_mm3'),
      cn['assembly'] != A and dims.get('corner_notch_mm') == 5.5 and abs(dims['volume_mm3'] - 119516.0) < 1e-6, str(dims))
others = {G(i, 'name').split('/part/')[1]: G(i, 'variant_ref') for i in T['MechPartInstance'].values()
          if G(i, 'assembly_ref') in (A, cn['assembly']) and G(i, 'name').split('/part/')[1].startswith('panel-')
          and not G(i, 'name').split('/part/')[1].startswith('panel-side')}
check('the other panels keep their variants', len(set(others.values())) == 3, str(others))

print('== 6. jig steps (2026-11-30): a jig is fitted the step before the step it serves and removed the step after ==')
from mech.custom import assembly_motion as amo


def _st(i, kind, og, moved, mot=True):
    return dict(id='u/%03d' % i, seq=i, title=kind + ' ' + ','.join(moved), text=kind, moved=list(moved), tool='hand',
                motions=[dict(body=b, kind='linear') for b in moved] if mot else [], duration_hint_s=1.0,
                proof=dict(level='an order is feasible', grade='provisional', checks=[dict(name=kind, verdict='pass')]),
                _og=og, _kind=kind)


raw = [_st(1, 'insert-nuts', 'load:u:m', ['n1', 'n2']), _st(2, 'jig-fit', 'load:u:m', ['jig']),
       _st(3, 'jig-hold', 'load:u:m', [], False), _st(4, 'jig-remove', 'load:u:m', ['jig']),
       _st(5, 'place', None, ['m']), _st(6, 'jig-fit', 'fasten:u:m:5', ['p1', 'p2']),
       _st(7, 'jig-hold', 'fasten:u:m:5', [], False), _st(8, 'jig-remove', 'fasten:u:m:5', ['p1']),
       _st(9, 'fasten', 'fasten:u:m:5', ['s1']), _st(10, 'jig-remove', 'fasten:u:m:5', ['p2']),
       _st(11, 'fasten', 'fasten:u:m:5', ['s2'])]
mg = amo.merge_phases([dict(x) for x in raw])
kinds = [(x['id'], x.get('operation_kind'), x.get('serves_step')) for x in mg]
check('11 internal steps become 6 script steps: slide nuts, fit beam jig (seat check), remove beam jig, place, fit '
      'pins, drive the screws', len(mg) == 6 and [k[1] for k in kinds] == [None, 'jig-fit', 'jig-remove', None,
                                                                         'jig-fit', None], str(kinds))
check('the beam jig\'s fit and removal serve the slide step; the pin fit serves the screw step; both are optional',
      mg[1]['serves_step'] == mg[2]['serves_step'] == mg[0]['id'] and mg[4]['serves_step'] == mg[5]['id']
      and mg[1]['optional'] and mg[2]['optional'] and mg[4]['optional'] and mg[0]['jigs'] == ['jig']
      and mg[5]['jigs'] == ['p1', 'p2'], str(kinds))
check('inside the screw step each pin is pulled before its own screw (per-motion phase: p1 0, s1 1, p2 2, s2 3)',
      [(mo['body'], mo['phase']) for mo in mg[5]['motions']] == [('p1', 0), ('s1', 1), ('p2', 2), ('s2', 3)]
      and [ph['optional'] for ph in mg[5]['phases']] == [True, False, True, False],
      str([(mo['body'], mo.get('phase')) for mo in mg[5]['motions']]))

raw2 = [_st(1, 'fasten', 'fasten:u:m:1:m+p', ['w1']), _st(2, 'jig-fit', 'fasten:u:m:1:m+p', ['sad', 'p1', 'p2']),
        _st(3, 'jig-hold', 'fasten:u:m:1:m+p', [], False), _st(4, 'jig-remove', 'fasten:u:m:1:m+p', ['p1']),
        _st(5, 'fasten', 'fasten:u:m:1:m+p', ['s1']), _st(6, 'jig-remove', 'fasten:u:m:1:m+p', ['p2']),
        _st(7, 'fasten', 'fasten:u:m:1:m+p', ['s2']), dict(_st(8, 'jig-remove', 'fasten:u:m:1:m+p', ['sad']),
                                                            _saddle=True)]
mg2 = amo.merge_phases([dict(x) for x in raw2])
check('r6 saddle: washer, fit saddle + pegs (before), drive the screws (served), remove the saddle (after, right '
      'after the served step)', [x.get('operation_kind') for x in mg2] == [None, 'jig-fit', None, 'jig-remove']
      and mg2[1]['serves_step'] == mg2[3]['serves_step'] == mg2[2]['id'] and mg2[3]['moved'] == ['sad'],
      str([(x['id'], x.get('operation_kind'), x.get('serves_step')) for x in mg2]))

print('== 7. the minimum feasible thread: a tool x material junction limit (r8) ==')
from mech.custom import fastener_variants as fvar  # noqa: E402
from mech.custom.capability_coverage import junction_limit  # noqa: E402
pv = next(G(i, 'variant_ref') for i in T['MechPartInstance'].values() if G(i, 'assembly_ref') == A
          and '/part/panel-' in G(i, 'name'))
lim_row = T['ManufacturingLimit'].get('process:fdm-print:tolerance:min_thread_d_mm@pla')
tl = fvar.thread_limit(m, [pv])
check('PLA printed with no route: the process class fdm-print x pla row gives 5 mm (provisional: the owner\'s stated '
      'estimate); M5 meets it', lim_row is not None and tl['value'] == 5.0 and tl['per_part'][0]['resolved_by'] ==
      'process class x material' and tl['per_part'][0]['credibility'] == 'provisional' and 5.0 >= tl['value'],
      str(tl)[:300])
lim_row.value = 6.0
tl6 = fvar.thread_limit(m, [pv])
check('changing the row to 6 mm changes the verdict: M5 is now below the minimum', tl6['value'] == 6.0 and 5.0 <
      tl6['value'], str(tl6)[:200])
lim_row.value = 5.0
miss = junction_limit(m, 'min_thread_d_mm', 'petg', process='fdm-print')
check('a material with no junction row is a named gap (no material-only or tool-only fallback)', miss['value'] is None
      and 'petg' in miss['gap'], str(miss))

print('== 8. the nut-height window (hand-computed) ==')
STD = [('nut-a', 4.7), ('nut-b', 5.2), ('nut-c', 8.0)]
w1 = fvar.nut_window(5.0, 3.0, 10.0, 9.6, 0.1, STD)
check('normal: d 5, top 3, tip 10, flank 9.6, pocket clearance 0.1 -> min 5, max 9.6 - 0.1 - 3 = 6.5, optimum = min 5; '
      'standard 5.2 is inside and nearest -> chosen nut-b, clearance 6.5 - 5.2 = 1.3, screw past the nut 10 - 8.2 = 1.8',
      w1['min'] == 5.0 and w1['max'] == 6.5 and w1['optimum'] == 5.0 and w1['chosen']['name'] == 'nut-b'
      and w1['clearance_mm'] == 1.3 and w1['screw_past_nut_mm'] == 1.8, str(w1))
w2 = fvar.nut_window(5.0, 3.0, 7.0, 9.6, 0.1, STD)
check('empty: the tip reaches only 7 - 3 = 4 mm below the nut top (< 5) -> infeasible, no nut chosen',
      w2['kind'] == 'infeasible' and w2['chosen'] is None and '4.000' in w2['empty_reason'], str(w2))
w3 = fvar.nut_window(5.0, 3.0, 10.0, 9.6, 0.1, STD, strict=dict(height=5.0, tol=0.05))
check('strict 5.0 +/- 0.05: no standard height within -> custom, filed down from the nearest taller standard nut '
      '(nut-b 5.2 -> 5.0)', w3['kind'] == 'custom (strict)' and 'file down standard nut nut-b from 5.2 to 5' in
      w3['chosen']['route'], str(w3))

print('== 9. a proposed slot depth must pass the profile rule (r9) ==')
from mech.custom.families import extrusion_lattice as elat  # noqa: E402
SYS = dict(elat.SYSTEMS['p30-s8-flat'], name='p30-s8-flat')
ok9, _m9 = fvar.profile_ok(SYS, 9.0)
ok10, _m10 = fvar.profile_ok(SYS, 10.0)
ok105, m105 = fvar.profile_ok(SYS, 10.5)
check('slot-fits: depth + 1.5 <= 30/2 - 6.8/2 = 11.6 -> 9 and 10.0 pass, 10.5 fails (12.0 > 11.6) on both the 4-slot '
      'and the 2-slot profile, and the system table is left as it was',
      ok9 and ok10 and not ok105 and any('slot-fits' in x and '4-slot' in x for x in m105)
      and any('slot-fits' in x and '2-slot' in x for x in m105) and '_fv_check' not in elat.SYSTEMS, str(m105[:2]))

print('== 10. generated fasteners from the thread math (r9) ==')
from mech.custom import fastener_generator as fgen  # noqa: E402
tm = fgen.thread_math(5.0, 0.8)
check('thread math (fastening.py, hand-computed): d2 = 5 - 0.6495 x 0.8 = 4.4804; As = pi/4 (5 - 0.9382 x 0.8)^2 = '
      'pi/4 x 4.24944^2 = 14.1825 mm2', abs(tm['d2_mm'] - 4.4804) < 1e-4 and abs(tm['As_mm2'] - 14.1825) < 1e-3, str(tm))
gn = fgen.generate_nut(m, 'iso4035-M5', 5.0, 7.5)
gv = T['MechPartVariant'][gn['variant']]
gd = json.loads(gv.dims_json)
check('generated nut M5 s 7.5 m 5.0: family gen-nut-hex (no standard claimed), provisional, pitch 0.8 from the held '
      'template, thread wall (7.5 - 5) / 2 = 1.25, equivalent_of iso4035-M5, its female thread feature copied with '
      'engagement 5.0', gn['ok'] and gv.family_ref == 'gen-nut-hex' and gv.is_prior and gd['P'] == 0.8
      and gd['m'] == 5.0 and gn['thread_wall_mm'] == 1.25 and gn['equivalent_of'] == 'iso4035-M5'
      and json.loads(T['MechFeature'][gn['variant'] + ':thread'].dims_json)['engagement_available_mm'] == 5.0, str(gn)[:300])
check('a nut whose across-flats leaves no wall around the thread is refused', not fgen.generate_nut(m, 'iso4035-M5',
                                                                                                   5.0, 5.0)['ok'])
gs = fgen.generate_screw(m, 'iso7380-1-M5x12', 12.2)
check('generated screw M5x12.2: head form of the template, L 12.2, obtained by cutting the next longer held standard '
      'screw (iso7380-1-M5x14)', gs['ok'] and json.loads(T['MechPartVariant'][gs['variant']].dims_json)['L'] == 12.2
      and 'iso7380-1-M5x14' in gs['how_obtained'] and gs['equivalent_of'] == 'iso7380-1-M5x14', str(gs)[:300])

from mech.custom import parametric_parts as ppar  # noqa: E402
B0 = dict(zip(ppar.SLOPED_NUT_DIMS, ppar.SLOPED_NUT_DEFAULT))
check('the nut search runs the T-nut generator\'s own pocket check: at depth 9 a standard-width M5 pocket (8.2) tops '
      'out below 5.1 mm (the 0.8 mm walls), a 7.7 pocket (generated s 7.5) takes 5.1 mm from top 2.94',
      fvar.max_pocket(B0, 8.2, 3.19) < 5.1 and fvar.max_pocket(B0, 7.7, 2.94) >= 5.1,
      '%s %s' % (fvar.max_pocket(B0, 8.2, 3.19), fvar.max_pocket(B0, 7.7, 2.94)))

print('== 11. bench turns for rigid jigs (r10b) ==')
Rt, axt, angt = amo._turn_matrix([1.0, 0.0, 0.0])
check('a quarter turn brings the proven bench down (+x) to the world down (-z): R (1,0,0) = (0,0,-1), angle 90',
      [round(v, 9) for v in amo._mat(Rt, [1.0, 0.0, 0.0])] == [0.0, 0.0, -1.0] and angt == 90.0, str(Rt))
Rh, _a, angh = amo._turn_matrix([0.0, 0.0, 1.0])
p_ = amo._turn_pose(dict(pos=[10.0, 0.0, 5.0], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]), Rt, [0.0, 0.0, 0.0])
check('a half turn for up (+z) -> down; a pose turned about a centre keeps its distance to it (rigid)',
      angh == 180.0 and abs(sum(x * x for x in p_['pos']) - 125.0) < 1e-9, str(p_))

I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
Rq, axq, angq = amo._turn_matrix([1.0, 0.0, 0.0])
P0 = dict(pos=[0.0, 0.0, 0.0], rot=I3)
P1 = dict(pos=[0.0, 0.0, 0.0], rot=amo._mm(Rq, I3))
SYN = dict(steps=[
    dict(id='u/1-turn', operation_kind='bench-turn', subassembly='u', motions=[dict(body='a', start_pose=P0, end_pose=P1)],
         bench_turn=dict(direction='over', turn_axis=axq, turn_angle_deg=angq, down_in_assembly_frame=[1, 0, 0])),
    dict(id='u/1', motions=[], bench_orientation=dict(down_in_assembly_frame=[1.0, 0.0, 0.0], turned_by_step='u/1-turn')),
    dict(id='u/1-turn-back', operation_kind='bench-turn', subassembly='u',
         motions=[dict(body='a', start_pose=P1, end_pose=P0)],
         bench_turn=dict(direction='back', turn_axis=[-x for x in axq], turn_angle_deg=angq)),
    dict(id='u/2', motions=[])])
ok_syn = amo.check_orientation_consistency(SYN)
SYN['steps'][1]['bench_orientation']['down_in_assembly_frame'] = [0.0, 0.0, 1.0]
bad_syn = amo.check_orientation_consistency(SYN)
SYN['steps'][1]['bench_orientation']['down_in_assembly_frame'] = [1.0, 0.0, 0.0]
SYN['steps'][3]['bench_orientation'] = dict(down_in_assembly_frame=[1.0, 0.0, 0.0], turned_by_step='u/1-turn')
out_syn = amo.check_orientation_consistency(SYN)
check('orientation recomputed from the turn motions: a consistent script passes; a wrong down_in_assembly_frame and a '
      'bench_orientation outside its turn interval are each caught', not ok_syn and any('down' in x for x in bad_syn)
      and any('outside' in x for x in out_syn), '%s | %s | %s' % (ok_syn, bad_syn, out_syn))

print('== 12. the bench is a solid: nothing below it at any instant (r12) ==')
import os  # noqa: E402
import tempfile  # noqa: E402
tdir = tempfile.mkdtemp()
os.makedirs(os.path.join(tdir, 'meshes'))
amo._box_stl(os.path.join(tdir, 'meshes', 'blk.stl'), [100.0, 20.0, 20.0])
Rx, axx, angx = amo._turn_matrix([0.0, 1.0, 0.0])          # a quarter turn about X
S0 = dict(pos=[0.0, 0.0, 0.0], rot=I3)
S1 = amo._turn_pose(S0, Rx, [50.0, 10.0, 10.0])           # turned about its centre: the long box swings below z = 0
SYN2 = dict(bodies=[dict(id='a', mesh='meshes/blk.stl', role='part', mass_g=1.0, com_part_mm=[50, 10, 10]),
                    dict(id='b', mesh='meshes/blk.stl', role='part', mass_g=1.0, com_part_mm=[50, 10, 10])],
            subassemblies=[dict(id='u')],
            steps=[dict(id='u/1-turn', operation_kind='bench-turn', subassembly='u',
                        motions=[dict(body=x, kind='rotate', start_pose=S0, end_pose=S1, axis=axx, angle_deg=angx)
                                 for x in ('a', 'b')], proof=dict(grade='provisional', checks=[]),
                        bench_turn=dict(direction='over', turn_axis=axx, turn_angle_deg=angx,
                                        down_in_assembly_frame=[0.0, 1.0, 0.0]))])
raw_bad = amo.below_plane_report(tdir, SYN2, 0.0)
amo.enforce_bench(tdir, SYN2, 0.0)
fixed_bad = amo.below_plane_report(tdir, SYN2, 0.0)
check('a turn about the centre dips below the bench (caught at sampled instants); enforce_bench turns it into lift / '
      'rotate / lower phases and then nothing is below the plane', bool(raw_bad) and not fixed_bad
      and [m['kind'] for m in SYN2['steps'][0]['motions'] if m['body'] == 'a'] == ['linear', 'rotate', 'linear'],
      '%s | %s' % (raw_bad[:1], fixed_bad[:1]))

print('== 13. hands per step: one person, and what a robot cell would need (r13) ==')
EX = dict(steps=[
    dict(id='u/1', operation_kind='jig-fit', title='Fit the plate jig', moved=['saddle-x'], held_by='hand-held',
         motions=[dict(body='saddle-x', kind='linear')], proof=dict(grade='provisional', checks=[])),
    dict(id='u/2', title='Fit the 2 screws', moved=['screw-a'], motions=[dict(body='screw-a', kind='screw')],
         bench_support=dict(on='hand-supported (named): no clear riser position'),
         proof=dict(grade='provisional', checks=[])),
    dict(id='u/3', operation_kind='jig-remove', title='Remove the jig', moved=['saddle-x'],
         motions=[dict(body='saddle-x', kind='linear')], proof=dict(grade='provisional', checks=[]))])
hrep = amo.annotate_holds(EX)
e2 = EX['steps'][1]['executor']
check('hand-computed: driving a screw (1 hand) while a hand-held jig (1) and the work hand-supported (1) are held = 3 '
      'hands: not feasible for one person, named; both holds are fixture items (jig on a face, work supported)',
      e2['hands']['total'] == 3 and not e2['hands']['feasible_one_person'] and hrep['over_two'] == 1
      and hrep['automation'] == {'jig held on a downward / side face': 1, 'work supported': 1}
      and EX['steps'][0]['executor']['hands']['total'] == 1, str(e2) + str(hrep))

print()
print('%d/%d checks passed' % (sum(_results), len(_results)))
