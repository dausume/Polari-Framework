"""
@module mech.mech_lattice_rules_selftest

pfp-1 (EMBEDDED_PLAN_SET_REVIEW_R1 §4): `mech-lattice-print-rules` over FIXTURE capability rows built here (mech seeds
no machines). Profiles are the seeded presets, written by mech-extrusion-refresh (extrusion_rows.extrusion_refresh)
into a stub tree, plus one fixture system / profile with a 0.6 mm tie. Expected numbers by hand:

  fixture fx-fdm      nozzle 0.4 mm, max overhang 45 deg, max bridge 10 mm, every limit cited
  multiple 2          required thickness 2 x 0.4 = 0.8 mm

  thin tie            system fx-p20-tie06 = p20-s6 with tie 0.6 mm: 0.6 < 0.8 -> refused, naming 0.6 and 0.8

  20x20-4 (p20-s6: pitch 20, slot opening 6, lip 2, depth 6, undercut 12, bore 4.2, wall 1.5, tie 1.5, core r 3.6)
    wall 1.5, tie 1.5, slot lip 2.0, slot floor web 20/2 - 6 - 4.2/2 = 1.9, core tube wall 3.6 - 4.2/2 = 1.5
    thinnest 1.5 >= 0.8 -> thickness PASSES at a 0.4 mm nozzle (also at 3 x 0.4 = 1.2; fails at 4 x 0.4 = 1.6)
    standing   a prism: no downward surface, no bridge                         -> printable
    lying on S slot on the bed: its floor spans the opening w = 6 mm between 45 deg flanks -> a 6 mm bridge
               slot on top: each lip underside is held only at the undercut wall: (12 - 6) / 2 = 3 mm cantilever
               slots on E / W: the upper lip hangs with air on both sides: a 2 mm (lip) island
               -> REFUSED on the overhang (cantilevers and islands), at any face down (all four faces are slotted)
    So the true answer: the seeded 2020 lattice passes at a 0.4 mm nozzle STANDING only; lying flat it needs support.

  30-1-slot (p30-s8: opening 8, undercut 16.5; t-slot on N, covered slots E, S, W) lying on N
    t-slot on the bed: floor bridge w = 8 mm; covered slot on top (S): its skin underside spans the undercut
    16.5 mm -> a 16.5 mm bridge; covered slots on the sides have a continuous skin (no island) -> overhang passes,
    bridge 16.5 > 10 refuses; at a 20 mm bridge limit it is printable.

  flat-printable slot (print-orientation slice, item 4): the grammar's slot (extrusion_lattice._slot_parts) has a
    FLAT lip underside (the half-plane n >= lip); no parameter slopes it. Its nearest parameter option, undercut =
    opening (fixture system fx-p20-straight: slot_undercut_mm 6 = slot_opening_mm), removes the top-slot lip
    cantilevers but also the T-nut undercut, and the side slots still fail: the channel's upper wall spans the slot
    depth from the face to the floor, held only at the floor -> a 6 mm (= slot_depth_mm) cantilever on E and W.

Spans carry the stated grid error (row x tan(limit) + 2 columns = 0.2 + 0.1 = 0.3 mm at the default grid).

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_lattice_rules_selftest
"""
import contextlib
import copy
import io
import json
import sys
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

from mech.custom import extrusion_rows as ops
from mech.custom.families import extrusion_lattice as el
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
from mech.mech_lattice_rules_seed import SEED_LATTICE_RULES_SOLUTIONS, lattice_rules_seed_pairs

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol):
    return a is not None and abs(a - b) <= tol


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return cls(**kw)


CITE = 'fixture datasheet, selftest only'
TOL = 0.3                                         # the stated span error at the default grid


def _cap(name):
    return _row(ManufacturingCapability, name=name, label=name, operation_kind='shape', process='fdm-print',
                provenance_id='pfp-1-selftest')


def _lim(cap, group, key, value, unit='mm', basis='cited', source=CITE):
    return _row(ManufacturingLimit, name='%s:%s:%s' % (cap, group, key), capability_ref=cap, group=group, key=key,
                kind='value', value=value, unit=unit, basis=basis, source=source, provenance_id='pfp-1-selftest')


def _fdm(cap, overhang=True, overhang_basis='cited', bridge=10.0, min_wall=None):
    rows = [_lim(cap, 'scale', 'nozzle_diameter', 0.4)]
    if overhang:
        rows.append(_lim(cap, 'scale', 'max_overhang_deg', 45.0, unit='deg', basis=overhang_basis,
                         source=CITE if overhang_basis == 'cited' else ''))
    if bridge is not None:
        rows.append(_lim(cap, 'dimension', 'max_bridge_length', bridge))
    if min_wall is not None:
        rows.append(_lim(cap, 'scale', 'min_wall', min_wall))
    return rows


CAPS = [_cap(n) for n in ('fx-fdm', 'fx-fdm-nooverhang', 'fx-fdm-prov', 'fx-fdm-bridge20', 'fx-fdm-minwall')]
LIMS = _fdm('fx-fdm') + _fdm('fx-fdm-nooverhang', overhang=False) + _fdm('fx-fdm-prov', overhang_basis='knob') + \
    _fdm('fx-fdm-bridge20', bridge=20.0) + _fdm('fx-fdm-minwall', min_wall=1.6)

m = types.SimpleNamespace(objectTables={})
for n, _c, rows in lattice_rules_seed_pairs():
    m.objectTables[n] = {r['name']: types.SimpleNamespace(**r) for r in rows}
with contextlib.redirect_stdout(io.StringIO()):
    refreshed = ops.extrusion_refresh(m)                   # the seeded presets, as mech-extrusion-refresh writes them
m.objectTables['ManufacturingCapability'] = {c.name: c for c in CAPS}
m.objectTables['ManufacturingLimit'] = {l.name: l for l in LIMS}
# fixture: p20-s6 with a 0.6 mm tie (the system row and a profile built on it; rows only, nothing in SYSTEMS)
thin = dict(m.objectTables['MechExtrusionSystem']['p20-s6'], name='fx-p20-tie06', tie_mm=0.6)
m.objectTables['MechExtrusionSystem']['fx-p20-tie06'] = thin
spec = copy.deepcopy(json.loads(m.objectTables['MechExtrusionProfile']['20x20-4']['spec_json']))
spec['system'] = 'fx-p20-tie06'
m.objectTables['MechExtrusionProfile']['fx-2020-tie06'] = dict(
    m.objectTables['MechExtrusionProfile']['20x20-4'], name='fx-2020-tie06', system_ref='fx-p20-tie06',
    spec_json=json.dumps(spec, sort_keys=True), editable='yes')


def rules(**params):
    return call_analysis(m, 'mech-lattice-print-rules', params)


def feature(res, name):
    return next((f for f in res['checks']['thickness']['features'] if f['feature'].startswith(name)), None)


def regions(res, kind):
    return [g for g in res['checks']['overhang']['regions'] if g['kind'] == kind]


print('== the seeded profiles ==')
check('mech-extrusion-refresh wrote 18 presets (16 + the 2 flat-printable-slot presets 20x20-2-flat and 30-2-flat), '
      'all valid, including 20x20-4 on p20-s6',
      refreshed['presets'] == 18 and refreshed['valid'] == 18
      and m.objectTables['MechExtrusionProfile']['20x20-4']['system_ref'] == 'p20-s6')

print('== a 0.6 mm tie on a 0.4 mm nozzle at multiple 2 refuses ==')
t = rules(profile='fx-2020-tie06', capability='fx-fdm', orientation='standing')
tie = feature(t, 'tie')
check('tie 0.6 mm < 2 x 0.4 = 0.8 mm: thickness fails, verdict refused',
      tie and tie['value_mm'] == 0.6 and close(tie['required_mm'], 0.8, 1e-9) and tie['status'] == 'fail'
      and t['verdict'] == 'refused', str(tie))
check('the refusal names both numbers (0.6 and 0.8)', any('0.6' in s and '0.8' in s and 'tie' in s for s in t['refusals']),
      str(t['refusals']))
check('only the tie fails: wall 1.5, lip 2.0, web 1.9 and core tube 1.5 pass',
      [f['feature'].split(' (')[0] for f in t['checks']['thickness']['features'] if f['status'] == 'fail'] == ['tie'])

print('== the seeded 2020 lattice (20x20-4) at a 0.4 mm nozzle, by hand ==')
s = rules(profile='20x20-4', capability='fx-fdm', orientation='standing')
th = s['checks']['thickness']
want = {'wall': 1.5, 'tie': 1.5, 'slot lip': 2.0, 'slot floor web': 1.9, 'core tube wall': 1.5}
got = {k: feature(s, k)['value_mm'] for k in want}
check('features from the p20-s6 row: wall 1.5, tie 1.5, lip 2.0, web 20/2 - 6 - 4.2/2 = 1.9, tube 3.6 - 2.1 = 1.5',
      got == want, str(got))
check('thinnest 1.5 mm >= 2 x 0.4 = 0.8 mm: thickness passes', th['status'] == 'pass' and close(th['required_mm'], 0.8, 1e-9)
      and th['thinnest'].endswith('1.5 mm'), str(th['thinnest']))
check('standing: a prism has no overhang and no bridge -> printable, grade valid, printed-Z',
      s['verdict'] == 'printable' and s['checks']['overhang']['max_overhang_deg'] == 0.0
      and s['checks']['bridge']['longest_bridge_mm'] == 0.0 and s['grade'] == 'valid'
      and s['material_condition'] == 'printed-Z', s['summary'])
k3 = rules(profile='20x20-4', capability='fx-fdm', orientation='standing', wall_nozzle_multiple=3)
k4 = rules(profile='20x20-4', capability='fx-fdm', orientation='standing', wall_nozzle_multiple=4)
check('multiple 3: 1.5 >= 1.2 passes; multiple 4: 1.5 < 1.6 refuses (wall, tie and core tube; lip 2.0 and web 1.9 pass)',
      k3['verdict'] == 'printable' and k4['verdict'] == 'refused'
      and sorted(f['feature'].split(' (')[0] for f in k4['checks']['thickness']['features'] if f['status'] == 'fail')
      == ['core tube wall', 'tie', 'wall'])
check('the multiple carries its basis (knob by default)', s['multiple'] == {'value': 2.0, 'basis': 'knob'})
mw = rules(profile='20x20-4', capability='fx-fdm-minwall', orientation='standing')
check('scale:min_wall 1.6 > 0.8 governs: 1.5 < 1.6 refuses, the rule names scale:min_wall',
      mw['verdict'] == 'refused' and mw['checks']['thickness']['rule'] == 'scale:min_wall 1.6 mm')

f = rules(profile='20x20-4', capability='fx-fdm', orientation='flat', down_face='S')
br = [g for g in regions(f, 'bridge') if g['span_mm'] > 4]
check('lying on S: the bed-side slot floor is a bridge of the opening w = 6 mm (at y = 10 - 6 = -4 mm)',
      len(br) == 1 and close(br[0]['span_mm'], 6.0, TOL) and close(br[0]['centre_mm'][1], -4.0, TOL), str(br))
cant = [g for g in regions(f, 'cantilever') if g['span_mm'] > 1]
check('the top slot: each lip underside is a (12 - 6) / 2 = 3 mm cantilever, two of them, at y = +8 (lip 2 below the face)',
      len(cant) == 2 and all(close(g['span_mm'], 3.0, TOL) and close(g['centre_mm'][1], 8.0, TOL) for g in cant), str(cant))
isl = regions(f, 'island')
check('the side slots: each upper lip is an island 2 mm (the lip) wide at x = +-9, two of them',
      len(isl) == 2 and all(close(g['span_mm'], 2.0, TOL) and close(abs(g['centre_mm'][0]), 9.0, TOL) for g in isl), str(isl))
check('lying flat the 2020 lattice is REFUSED on the overhang (not assumed to pass); the bridge (6 <= 10) passes',
      f['verdict'] == 'refused' and f['checks']['overhang']['status'] == 'fail' and f['checks']['bridge']['status'] == 'pass'
      and any('overhang steeper than 45 deg' in r for r in f['refusals']), str(f['refusals'])[:300])
check('orientation summary: standing passes; lying on N, E, S or W fails (every face holds a t-slot)',
      f['orientations']['standing']['result'] == 'pass' and f['passing_orientations'] == ['standing']
      and all(f['orientations']['flat-' + x]['result'] == 'fail' for x in 'NESW'), str(f['passing_orientations']))
check('the outer corner radius on the bed edge is listed (bed_edge), not failed', 'bed_edge' in f['checks']['overhang'])
check('the grid is stated: 0.05 mm columns, 0.2 mm rows, effective limit 45 deg',
      f['checks']['overhang']['grid']['column_mm'] == 0.05 and close(f['checks']['overhang']['grid']['row_mm'], 0.2, 1e-9)
      and close(f['checks']['overhang']['grid']['effective_limit_deg'], 45.0, 1e-6))

print('== bridges: 30-1-slot lying on N ==')
b = rules(profile='30-1-slot', capability='fx-fdm', orientation='flat', down_face='N')
spans = sorted((g['span_mm'] for g in regions(b, 'bridge')), reverse=True)
check('covered slot on top: its skin spans the undercut 16.5 mm -> the longest bridge; overhang passes',
      close(spans[0], 16.5, TOL) and b['checks']['overhang']['status'] == 'pass', str(spans[:3]))
check('the bed-side t-slot floor bridges the opening w = 8 mm', any(close(x, 8.0, TOL) for x in spans), str(spans[:4]))
check('16.5 > 10 mm: refused, naming the bridge and the limit', b['verdict'] == 'refused'
      and any('16.5' in r and '10' in r and 'max_bridge_length' in r for r in b['refusals']), str(b['refusals']))
b20 = rules(profile='30-1-slot', capability='fx-fdm-bridge20', orientation='flat', down_face='N')
check('at a 20 mm bridge limit 30-1-slot lying on N is printable (16.5 <= 20), grade valid',
      b20['verdict'] == 'printable' and b20['grade'] == 'valid', b20['summary'])

print('== a flat-printable slot? the nearest parameter option (undercut = opening) ==')
m.objectTables['MechExtrusionSystem']['fx-p20-straight'] = dict(m.objectTables['MechExtrusionSystem']['p20-s6'],
                                                                name='fx-p20-straight', slot_undercut_mm=6.0)
m.objectTables['MechExtrusionProfile']['fx-2020-straight'] = dict(
    m.objectTables['MechExtrusionProfile']['20x20-4'], name='fx-2020-straight', system_ref='fx-p20-straight',
    spec_json=json.dumps(dict(spec, system='fx-p20-straight'), sort_keys=True))
st = rules(profile='fx-2020-straight', capability='fx-fdm', orientation='flat', down_face='S')
sc = [g for g in regions(st, 'cantilever') if g['span_mm'] > 1]
check('undercut = opening: no top-slot lip cantilever is left, but each side slot channel ceiling is a 6 mm '
      '(= slot depth) cantilever on E and W -> still refused lying flat; standing still passes',
      st['verdict'] == 'refused' and len(sc) == 2 and all(close(g['span_mm'], 6.0, TOL) for g in sc)
      and sorted(round(g['centre_mm'][0]) > 0 for g in sc) == [False, True] and not regions(st, 'island')
      and st['passing_orientations'] == ['standing'], str(sc))
check('the failing features are named per orientation: the side slots (0,0,E / 0,0,W) on a side face',
      sorted(f['feature'].split('side 0,0,')[1][0] for f in st['orientations']['flat-S']['failing']) == ['E', 'W']
      and all('on a side face' in f['feature'] for f in st['orientations']['flat-S']['failing']),
      str(st['orientations']['flat-S']['failing']))

print('== gaps and grading ==')
g = rules(profile='20x20-4', capability='fx-fdm-nooverhang', orientation='flat', down_face='S')
check('no scale:max_overhang_deg row: a named gap, grade invalid, verdict undetermined (never a pass)',
      g['grade'] == 'invalid' and g['verdict'] == 'undetermined' and g['checks']['overhang']['status'] == 'not-evaluated'
      and any('max_overhang_deg' in x and 'fx-fdm-nooverhang' in x for x in g['gaps']), str(g['gaps']))
gs = rules(profile='20x20-4', capability='fx-fdm-nooverhang', orientation='standing')
check('standing needs no overhang limit (a prism): printable, no gap booked', gs['verdict'] == 'printable' and not gs['gaps'])
p = rules(profile='30-1-slot', capability='fx-fdm-prov', orientation='flat', down_face='N')
check('an uncited overhang limit (basis knob, no source) makes the answer provisional, listed by key',
      p['grade'] == 'provisional' and [u['limit'] for u in p['uncited']] == ['scale:max_overhang_deg'], str(p['uncited']))

print('== missing dimensions: not-evaluated, never a pass ==')
holey = dict(m.objectTables['MechExtrusionSystem']['p20-s6'], name='fx-p20-nolip', slot_lip_mm=0.0)
m.objectTables['MechExtrusionSystem']['fx-p20-nolip'] = holey
spec2 = dict(spec, system='fx-p20-nolip')
m.objectTables['MechExtrusionProfile']['fx-2020-nolip'] = dict(
    m.objectTables['MechExtrusionProfile']['20x20-4'], name='fx-2020-nolip', system_ref='fx-p20-nolip',
    spec_json=json.dumps(spec2, sort_keys=True))
n = rules(profile='fx-2020-nolip', capability='fx-fdm', orientation='flat', down_face='S')
check('a system row with no slot lip: the lip and the overhang / bridge scan are not-evaluated, naming slot_lip_mm',
      n['verdict'] == 'undetermined' and feature(n, 'slot lip')['status'] == 'not-evaluated'
      and n['checks']['overhang']['status'] == 'not-evaluated'
      and all('slot_lip_mm' in x for x in n['not_evaluated']), str(n['not_evaluated']))
m.objectTables['MechExtrusionProfile']['fx-orphan'] = dict(m.objectTables['MechExtrusionProfile']['20x20-4'],
                                                           name='fx-orphan', system_ref='fx-none')
o = rules(profile='fx-orphan', capability='fx-fdm', orientation='standing')
check('a profile whose system row is absent: thickness not-evaluated, naming the row', o['verdict'] == 'undetermined'
      and 'fx-none' in o['checks']['thickness']['reason'])

print('== refusals ==')
check('no capability rows: refuses naming the knob', call_analysis(types.SimpleNamespace(objectTables={
    'AnalysisDefinition': m.objectTables['AnalysisDefinition']}), 'mech-lattice-print-rules',
    {'profile': '20x20-4', 'capability': 'fx-fdm'})['knob'] == 'ManufacturingCapability rows')
check('unknown profile refuses with a suggestion', rules(profile='20x20', capability='fx-fdm')['suggestion']['knob'] == 'profile')
check('unknown orientation refuses', rules(profile='20x20-4', capability='fx-fdm', orientation='upside')['ok'] is False)

print('== as a no-code solution (the real engine) ==')
trace = gb.execute(json.loads(SEED_LATTICE_RULES_SOLUTIONS[0]['definition']), manager=m,
                   params={'profile': '20x20-4', 'capability': 'fx-fdm', 'orientation': 'standing'})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-lattice-print-rules via SolutionExecutionEngine: 20x20-4 standing printable (unset params -> defaults)',
      isinstance(ret, dict) and ret.get('verdict') == 'printable', str(ret)[:200])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
names = [r['name'] for c, _cls, rows in mech_seed_pairs() if c == 'AnalysisDefinition' for r in rows]
check('mech_seed_pairs carries mech-lattice-print-rules exactly once', names.count('mech-lattice-print-rules') == 1)
check('voron and shopprofiles were never imported', not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))

n_ok = sum(_results)
print(f'\n{n_ok}/{len(_results)} checks passed')
