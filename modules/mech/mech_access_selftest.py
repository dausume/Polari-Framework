"""
@module mech.mech_access_selftest

dma-6 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, R-9, R-10, R-17): `mech-part-feasibility-for-profile` over FIXTURE rows built
here (mech seeds no machines and no profiles). The part is one 1200 mm lattice beam of system p30-s8: a 30 x 30 mm
section (thinnest wall 2.0 mm >= 2 x 0.4 = 0.8 mm, so the wall check passes everywhere), material pla. No fixture
capability states dimension:max_piece_length except fx-stated, so piece counts use the DERIVED maximum piece length
of the orientation mech-part-feasibility CHOOSES (print-orientation slice). The beam is profile 30-4 (a t-slot on every
face; its fixture source beam row names it): lying flat is not a rule-passing orientation (no fixture states an
overhang / bridge limit, so lying is not evaluated, named; with a 45 deg limit it is refused, see
mech_feasibility_selftest), and standing needs no such limit. So the maximum piece is build_z (standing, printed-Z).
The pure envelope rule (derived_max_piece: S sqrt 2 - 30 on the diagonal) is still checked by hand below; it is what
orientation_mode='envelope-only' (v1, labelled) uses.

  fixture capability     envelope mm         max piece (standing = build_z)  pieces for 1200 mm  [envelope only, v1]
  fx-mini   (shared)     180 x 180 x 180     180                             ceil(6.667) = 7, each 171.429   [6]
  fx-xl     (shared)     360 x 360 x 360     360                             ceil(3.333) = 4, each 300       [3]
  fx-kit    (owned kit)  120 x 120 x 120     120                             ceil(10) = 10, each 120         [9]
  fx-buy    (purchase)   500 x 500 x 500     500                             ceil(2.4) = 3, each 400         [2]
  fx-jig    (make it)    1300 x 400 x 400    400 (lying along X would hold   ceil(3) = 3, each 400           [1]
                                             the whole 1200, not evaluated)
  fx-big-petg (shared)   1000^3, petg only   -                               excluded: pla not in its list
  fx-cat    (catalog)    1300 x 400 x 400    -                               tool gap only, in no scenario
  fx-own    (owned)      350 x 350 x 345     345                             ceil(3.478) = 4, each 300       [3]
  fx-open   (shared, no sign-off) 350 x 350 x 345   345                      4                               [3]
  fx-own-small (owned)   120 x 120 x 120     120                             10                              [9]
  fx-stated (owned)      350 x 350 x 345, max_piece_length 345 stated = build_z   ceil(1200 / 345) = 4, each 300

Profile fx-maker (held: fx/basic; makerspace-first) reaches mini (fx/basic), xl (fx/xl, prerequisite fx/basic), kit
(owned, unassembled), buy, jig, big-petg (fx/basic), cat. Scenarios, cumulative:
  now                 mini (7), big-petg excluded          -> 7 pieces on fx-mini
  after-sign-offs     + xl (4), needs sign-off fx/xl only  -> 4 on fx-xl, naming 'fx/xl' (fx/basic is held)
  once-built          + kit (10)                           -> still 4 on fx-xl; fx-kit first appears here
  after-buying        + buy (3)                            -> 3 on fx-buy
  after-making-tools  + jig (3)                            -> 3 on fx-jig: equal pieces and equal unlock steps (one
                                                              each) with fx-buy, neither owned -> the larger bed
                                                              (1300 x 400 = 520000 > 500 x 500 = 250000 mm^2)
Route policy: fx-owner (held nothing) has fx-own and fx-open, both 4 pieces now -> makerspace-first picks the owned
fx-own (equal pieces: owned is the choice). fx-owner-first (owned-first) has fx-own-small (10) and fx-xl-open (4)
-> fx-own-small; the same rows under makerspace-first -> fx-xl-open.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_access_selftest
"""
import contextlib
import io
import json
import math
import sys
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

from mech.custom.profile_feasibility import admission, derived_max_piece
from mech.mech_access_basis import AccessProfile, ToolAccess
from mech.mech_access_seed import SEED_ACCESS_SOLUTIONS, access_seed_pairs
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
from mech.mech_route_seed import route_seed_pairs
from mech.objects.access._shared import ACCESS_KINDS, SCENARIOS

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return cls(**kw)


CITE = 'fixture datasheet, selftest only'
R2 = math.sqrt(2)


def _printer(cap, X, Y, Z, materials=('pla',), max_piece=None):
    rows = [_row(ManufacturingCapability, name=cap, label=cap, operation_kind='shape', process='fdm-print',
                 provenance_id='dma-6-selftest')]
    lims = [('dimension', 'build_x', X), ('dimension', 'build_y', Y), ('dimension', 'build_z', Z),
            ('scale', 'nozzle_diameter', 0.4)] + ([('dimension', 'max_piece_length', max_piece)] if max_piece else [])
    for g, k, v in lims:
        rows.append(_row(ManufacturingLimit, name='%s:%s:%s' % (cap, g, k), capability_ref=cap, group=g, key=k,
                         kind='value', value=float(v), unit='mm', basis='cited', source=CITE))
    for m in materials:
        rows.append(_row(ManufacturingLimit, name='%s:material:material=%s' % (cap, m), capability_ref=cap,
                         group='material', key='material', kind='text', text_value=m, basis='cited', source=CITE))
    return rows


FX = [('fx-mini', 180, 180, 180, ('pla',), None), ('fx-xl', 360, 360, 360, ('pla',), None),
      ('fx-kit', 120, 120, 120, (), None), ('fx-buy', 500, 500, 500, ('pla',), None),
      ('fx-jig', 1300, 400, 400, ('pla',), None), ('fx-big-petg', 1000, 1000, 1000, ('petg',), None),
      ('fx-cat', 1300, 400, 400, ('pla',), None), ('fx-own', 350, 350, 345, ('pla',), None),
      ('fx-open', 350, 350, 345, ('pla',), None), ('fx-own-small', 120, 120, 120, ('pla',), None),
      ('fx-xl-open', 360, 360, 360, ('pla',), None), ('fx-stated', 350, 350, 345, ('pla',), 345)]
ROWS = [r for spec in FX for r in _printer(*spec)]
CAPS = [r for r in ROWS if isinstance(r, ManufacturingCapability)]
LIMS = [r for r in ROWS if isinstance(r, ManufacturingLimit)]


def _prof(name, held=(), policy='makerspace-first'):
    return _row(AccessProfile, name=name, label=name, held_signoffs_json=json.dumps(list(held)), route_policy=policy,
                provenance_id='dma-6-selftest')


def _acc(profile, cap, kind, state='', venue='', signoff='', prereq=()):
    return _row(ToolAccess, name='%s:%s' % (profile, cap), profile_ref=profile, capability_ref=cap, access_kind=kind,
                state=state, venue_ref=venue, signoff_required=signoff, prerequisite_signoffs_json=json.dumps(list(prereq)),
                provenance_id='dma-6-selftest')


PROFILES = [_prof('fx-maker', held=['fx/basic']), _prof('fx-owner'), _prof('fx-owner-first', policy='owned-first'),
            _prof('fx-small-ms'), _prof('fx-stater')]
ACCESS = [
    _acc('fx-maker', 'fx-mini', 'shared-access', venue='fx-space', signoff='fx/basic'),
    _acc('fx-maker', 'fx-xl', 'shared-access', venue='fx-space', signoff='fx/xl', prereq=['fx/basic']),
    _acc('fx-maker', 'fx-kit', 'owned', state='unassembled'),
    _acc('fx-maker', 'fx-buy', 'purchasable'),
    _acc('fx-maker', 'fx-jig', 'self-manufacturable'),
    _acc('fx-maker', 'fx-big-petg', 'shared-access', venue='fx-space', signoff='fx/basic'),
    _acc('fx-maker', 'fx-cat', 'catalog'),
    _acc('fx-owner', 'fx-own', 'owned', state='operational'),
    _acc('fx-owner', 'fx-open', 'shared-access', venue='fx-space'),
    _acc('fx-owner-first', 'fx-own-small', 'owned', state='ready'),
    _acc('fx-owner-first', 'fx-xl-open', 'shared-access', venue='fx-space'),
    _acc('fx-small-ms', 'fx-own-small', 'owned', state='ready'),
    _acc('fx-small-ms', 'fx-xl-open', 'shared-access', venue='fx-space'),
    _acc('fx-stater', 'fx-stated', 'owned', state='operational'),
]


def _beam(L, series='p30-s8', w=30.0, h=30.0, profile='30-4'):
    name = 'fx-beam-%s-L%g' % (series, L)
    return types.SimpleNamespace(name=name, family_ref='tslot-extrusion-beam', size_key='%s-L%g' % (series, L),
                                 designation=name, length_mm=float(L), axis_values_json=json.dumps({'series': series}),
                                 dims_json=json.dumps({'L': float(L), 'width': w, 'height': h, 'process': 'printed'}),
                                 source_kind='generated', source_ref='MechExtrusionBeam:fx-src-%s-L%g' % (profile, L))


B1200 = _beam(1200)
#: the fixture source beam row (one 30-4 segment): what the print rules read to find the profile
SRC = types.SimpleNamespace(name=B1200.source_ref.split(':', 1)[1], beam_json=json.dumps(
    {'units': 'mm', 'process': 'printed', 'segments': [{'profile_ref': '30-4', 'length_mm': 1200.0}]}))
with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom import extrusion_rows as _ops
    _x = types.SimpleNamespace(objectTables={}, idList=[])
    _ops.extrusion_refresh(_x)                  # the seeded lattice presets, as mech-extrusion-refresh writes them
EXTRUSION = _x.objectTables


def _mgr(caps=CAPS, lims=LIMS, profiles=PROFILES, access=ACCESS):
    tables = {}
    for n, c, rows in list(route_seed_pairs()) + list(access_seed_pairs()):
        if n in ('AnalysisDefinition', 'SolutionDefinition'):
            tables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
    tables[ManufacturingCapability.__name__] = {c.name: c for c in caps}
    tables['ManufacturingLimit'] = {l.name: l for l in lims}
    tables['AccessProfile'] = {p.name: p for p in profiles}
    tables['ToolAccess'] = {a.name: a for a in access}
    tables['MechPartVariant'] = {B1200.name: B1200}
    tables.update({k: dict(v) for k, v in EXTRUSION.items()})
    tables['MechExtrusionBeam'] = {SRC.name: SRC}
    return types.SimpleNamespace(idList=[], objectTables=tables)


mgr = _mgr()


def run(profile, **kw):
    return call_analysis(mgr, 'mech-part-feasibility-for-profile',
                         dict(dict(variant=B1200.name, profile=profile, material='pla'), **kw))


print('== vocabulary ==')
check('five access kinds; five scenarios in the stated order',
      ACCESS_KINDS == ('owned', 'shared-access', 'self-manufacturable', 'purchasable', 'catalog')
      and SCENARIOS == ('now', 'after-sign-offs', 'once-built', 'after-buying', 'after-making-tools'))

print('== admission rules (pure) ==')
held = ['fx/basic']
check('shared-access, sign-off held -> now', admission(ACCESS[0], held) == ('now', []))
s, needs = admission(ACCESS[1], held)
check("shared-access needing fx/xl (prerequisite fx/basic held) -> after-sign-offs, naming only 'fx/xl'",
      s == 'after-sign-offs' and len(needs) == 1 and "'fx/xl'" in needs[0] and 'fx/basic' not in needs[0], str(needs))
s, needs = admission(ACCESS[1], [])
check('the same machine with nothing held names both fx/basic and fx/xl', s == 'after-sign-offs' and len(needs) == 2
      and any('fx/basic' in n for n in needs), str(needs))
s, needs = admission(ACCESS[2], held)
check('owned, unassembled -> once-built, naming the state', s == 'once-built' and 'unassembled' in needs[0])
check('owned, in-parts ("in parts, no assembly yet") -> once-built, naming the state; it has a plain-words label',
      admission(_acc('x', 'fx-own', 'owned', state='in-parts'), [])[0] == 'once-built'
      and 'in-parts' in admission(_acc('x', 'fx-own', 'owned', state='in-parts'), [])[1][0]
      and __import__('mech.objects.access._shared', fromlist=['READINESS']).READINESS['in-parts'] == 'In parts, no assembly yet')
check('owned, state unconfirmed (nobody stated it) -> once-built, not now',
      admission(_acc('x', 'fx-own', 'owned', state='unconfirmed'), [])[0] == 'once-built')
check('owned operational / ready -> now', admission(ACCESS[7], [])[0] == 'now' and admission(ACCESS[9], [])[0] == 'now')
check('purchasable -> after-buying; self-manufacturable -> after-making-tools; catalog -> no scenario',
      admission(ACCESS[3], [])[0] == 'after-buying' and admission(ACCESS[4], [])[0] == 'after-making-tools'
      and admission(ACCESS[6], []) == (None, []))

print('== derived maximum piece length, by hand ==')
box = dict(x=30.0, y=30.0, z=1200.0)
for S, want in ((180, 180 * R2 - 30), (360, 360 * R2 - 30), (120, 120 * R2 - 30), (500, 500 * R2 - 30)):
    got, how = derived_max_piece(box, 'z', S, S, S)
    check('%d^3 bed: longest 30 x 30 piece = %d sqrt 2 - 30 = %.3f mm (diagonal)' % (S, S, want),
          close(got, want) and 'diagonal' in how, '%s %s' % (got, how))
got, how = derived_max_piece(box, 'z', 350, 350, 345)
check('350 x 350 x 345: 494.975 - 30 = 464.975 mm beats standing 345 and lying 350', close(got, 464.975), how)

print('== fx-maker: scenarios for the 1200 mm beam ==')
r = run('fx-maker')
by = r['by_scenario']
check('ok, five scenarios in order', r['ok'] and [e['scenario'] for e in r['scenarios']] == list(SCENARIOS), str(r)[:300])
now = by['now']
check('now: fx-mini, 7 pieces standing (ceil(1200 / 180) = ceil(6.667) = 7, each 171.429 mm), printed-Z',
      now['best']['capability'] == 'fx-mini' and now['best']['pieces'] == 7 and '171.429' in now['best']['pieces_how']
      and now['best']['orientation'] == 'standing' and now['best']['material_condition'] == 'printed-Z',
      str(now['best']))
check('now: fx-xl (needs fx/xl) is NOT admitted', 'fx-xl' not in now['admitted'])
check('now: fx-big-petg admitted but excluded, the reason names pla and the capability',
      any(e['capability'] == 'fx-big-petg' and e['status'] == 'excluded' and 'pla' in e['reason'] for e in now['excluded']),
      str(now['excluded']))
check('now: the unassembled kit is not admitted', 'fx-kit' not in now['admitted'])
aso = by['after-sign-offs']
check("after-sign-offs: fx-xl, 4 pieces (ceil(1200 / 360) = ceil(3.333) = 4, each 300 mm), naming sign-off 'fx/xl'",
      aso['best']['capability'] == 'fx-xl' and aso['best']['pieces'] == 4 and '300.000' in aso['best']['pieces_how']
      and len(aso['best']['needs']) == 1 and "'fx/xl'" in aso['best']['needs'][0], str(aso['best']))
check('after-sign-offs: fx-xl newly admitted; the kit still not admitted',
      aso['newly_admitted'] == ['fx-xl'] and 'fx-kit' not in aso['admitted'], str(aso['newly_admitted']))
ob = by['once-built']
check('once-built: the kit appears first here (10 pieces: ceil(1200 / 120) = 10) and fx-xl stays best (4 < 10)',
      ob['newly_admitted'] == ['fx-kit'] and ob['best']['capability'] == 'fx-xl'
      and next(c for c in r['capabilities'] if c['capability'] == 'fx-kit')['pieces'] == 10, str(ob))
kit = next(c for c in r['capabilities'] if c['capability'] == 'fx-kit')
check('the kit states no material list: verdict undetermined, grade invalid, the gap named (geometry still 10 pieces)',
      kit['verdict'] == 'undetermined' and kit['grade'] == 'invalid' and kit['geometry'] == 'feasible-in-10-pieces'
      and any('material' in g for g in kit['gaps']), str(kit))
ab = by['after-buying']
check('after-buying: fx-buy, 3 pieces (ceil(1200 / 500) = ceil(2.4) = 3, each 400 mm)',
      ab['best']['capability'] == 'fx-buy' and ab['best']['pieces'] == 3 and '400.000' in ab['best']['pieces_how'],
      str(ab['best']))
amt = by['after-making-tools']
check('after-making-tools: fx-jig, 3 pieces standing (ceil(1200 / 400) = 3; ties fx-buy on pieces and unlock steps, '
      'the larger bed wins), verdict feasible-in-3-pieces, grade valid',
      amt['best']['capability'] == 'fx-jig' and amt['best']['pieces'] == 3
      and amt['best']['verdict'] == 'feasible-in-3-pieces' and amt['best']['grade'] == 'valid', str(amt['best']))
jig = next(c for c in r['capabilities'] if c['capability'] == 'fx-jig')
check('fx-jig: lying along X would hold the whole 1200 mm, but its print rules are not evaluated (no overhang limit): '
      'standing is chosen, the lying orientations are not passed silently',
      jig['orientation'] == 'standing' and 'standing: build_z 400' in jig['pieces_how'] and jig['gaps'] == []
      and sum(x.startswith('print rules lying-') and 'max_overhang_deg' in x for x in jig['print_rule_notes']) == 4
      and any('lying' in x and 'one piece' in x for x in jig['print_rule_notes']), str(jig))
check('piece counts by scenario 7, 4, 4, 3, 3', [e['best']['pieces'] for e in r['scenarios']] == [7, 4, 4, 3, 3])
eo = run('fx-maker', orientation_mode='envelope-only')
check('ENVELOPE ONLY (v1, labelled): the old counts 6, 3, 3, 2, 1 (lying flat, print rules not applied)',
      [e['best']['pieces'] for e in eo['scenarios']] == [6, 3, 3, 2, 1]
      and all(c['orientation_mode'] == 'envelope-only' for c in eo['capabilities']))
check('the catalog tool is in no scenario, only in tool_gap',
      [c['capability'] for c in r['tool_gap']] == ['fx-cat'] and all('fx-cat' not in e['admitted'] for e in r['scenarios']))
check("unlocks list the one sign-off, the build, the buy and the tool to make",
      any("'fx/xl'" in u for u in r['unlocks']) and any('fx-kit' in u for u in r['unlocks'])
      and any('buy fx-buy' in u for u in r['unlocks']) and any('make fx-jig' in u for u in r['unlocks']), str(r['unlocks']))
check('the derived maximum piece length is labelled derived', aso['best']['max_piece_length_basis'] == 'derived')

print('== route policy ==')
o = run('fx-owner')['by_scenario']['now']['best']
check('makerspace-first, equal pieces (4 on fx-own and fx-open): the owned machine is the choice',
      o['capability'] == 'fx-own' and o['pieces'] == 4, str(o))
of = run('fx-owner-first')['by_scenario']['now']['best']
check('owned-first: fx-own-small (10 pieces) over the makerspace fx-xl-open (4 pieces)',
      of['capability'] == 'fx-own-small' and of['pieces'] == 10, str(of))
ms = run('fx-small-ms')['by_scenario']['now']['best']
check('the same two machines under makerspace-first: fx-xl-open, 4 pieces', ms['capability'] == 'fx-xl-open'
      and ms['pieces'] == 4, str(ms))
st = run('fx-stater')['by_scenario']['now']['best']
check('a stated max_piece_length (345, = build_z standing) is used: ceil(1200 / 345) = 4 pieces of 300 mm',
      st['pieces'] == 4 and 'stated' in st['pieces_how'] and st['max_piece_length_basis'] == 'stated', str(st))

print('== refusals (R-17) ==')
none = call_analysis(_mgr(caps=[], lims=[]), 'mech-part-feasibility-for-profile',
                     {'variant': B1200.name, 'profile': 'fx-maker', 'material': 'pla'})
check('no capability rows loaded: refuses naming the knob', none['ok'] is False and none['status'] == 'refused'
      and none['knob'] == 'ManufacturingCapability rows', str(none))
np_ = call_analysis(_mgr(profiles=[], access=[]), 'mech-part-feasibility-for-profile',
                    {'variant': B1200.name, 'profile': 'dustin', 'material': 'pla'})
check('no profile rows loaded: refuses naming the knob profile', np_['ok'] is False and np_['knob'] == 'profile', str(np_))
check('unknown variant refuses naming the knob', run('fx-maker', variant='nope')['knob'] == 'variant')

print('== as a no-code solution (the real engine) ==')
trace = gb.execute(json.loads(SEED_ACCESS_SOLUTIONS[0]['definition']), manager=mgr,
                   params={'variant': B1200.name, 'profile': 'fx-maker', 'material': 'pla'})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-part-feasibility-for-profile via SolutionExecutionEngine: now = 7 pieces on fx-mini',
      isinstance(ret, dict) and ret.get('by_scenario', {}).get('now', {}).get('best', {}).get('pieces') == 7,
      str(ret)[:200])

print('== independence (R-17) ==')
check('voron and shopprofiles were never imported',
      not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))
import os  # noqa: E402
import re  # noqa: E402
_here = os.path.dirname(os.path.abspath(__file__))
_imp = re.compile(r'^\s*(from|import)\s+(voron|shopprofiles)\b|import_module\(\s*[\'"](voron|shopprofiles)', re.M)
_tests = [os.path.join(d, f) for d, _, fs in os.walk(_here) for f in fs if f.endswith('.py') and 'selftest' in f]
_bad = [p for p in _tests if _imp.search(open(p, encoding='utf-8').read())]
check('no mech selftest source (%d files) imports voron or shopprofiles' % len(_tests), _tests and not _bad, str(_bad))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
