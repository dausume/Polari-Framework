"""
@module mech.mech_beam_split_selftest

agg-0 (EMBEDDED_PLAN_SET_REVIEW_R1 R-13, §4): `mech-beam-split` over a stub tree: the core material rows of
material_core_selftest (pla), the seeded extrusion presets (mech-extrusion-refresh) and FIXTURE capability rows
(mech seeds no machines). Fixture fx-350: build 350 x 350 x 345 mm, nozzle 0.4 mm, materials pla and petg, every
limit cited; no max_piece_length row, so the stated maximum or the envelope decides. Beam: profile 30-4 (p30-s8,
30 x 30 mm), pla. Hand numbers:

  1200 mm, maximum 345 mm   ceil(1200 / 345) = ceil(3.478) = 4 equal pieces of 300 mm, joints 300 / 600 / 900,
                            300 x 4 = 1200; each 300 mm piece prints STANDING (300 <= 345 = build_z) -> feasible,
                            printed-Z (print-orientation slice: lying flat is not a rule-passing orientation for
                            30-4; fx-350 states no overhang / bridge limit, so lying is not evaluated, named, and
                            standing needs no such limit)
  envelope maximum          the chosen orientation (standing): build_z = 345 mm, equal to the stated 345.
                            Envelope only (v1, labelled): the 30 mm wide section on the 350 x 350 bed diagonal,
                            350 sqrt 2 - 30 = 464.975 mm
  no stated maximum         standing 345 binds -> ceil(1200 / 345) = 4 pieces of 300 mm (envelope only: 464.975
                            -> ceil(2.581) = 3 pieces of 400 mm)
  mass                      every piece has the same section (one profile), so mass = area x density x length and
                            sum(piece masses) = area x density x sum(lengths) = area x density x 1200 = the unsplit
                            beam's mass; each variant mass is rounded to 0.1 g, so 4 pieces agree within 4 x 0.05 g
  forbidden 580..640        joint 2 (600) is inside; forward reach 345 / 690 / 1035 / 1200 (4 pieces), earliest
                            165 / 510 / 855; joint 2 window [510, 645] -> edges 580 (20 from 600) / 640 (40) -> 580;
                            joint 3 window [855, 925] keeps 900 -> 300, 280, 320, 300 (sum 1200, each <= 345)
  forbidden 550..650        joint 2 window [510, 645]: 650 is outside -> 550; joint 3 window [855, 550 + 345 = 895]
                            -> 895 -> 300, 250, 345, 305 (sum 1200, each <= 345)
  forbidden 100..500        from 100 the reach is 445, inside 100..500, and no allowed point lies in (100, 445]
                            -> no placement exists: refused
  1035, forbidden 340..350  equal joints 345 / 690: 345 is inside -> greedy needs 4 pieces (340, 685, 1030, 1035);
                            4 equal pieces of 258.75 are all allowed -> 258.75 x 4
  300 mm beam               fits standing (300 <= 345): one piece, no node

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_beam_split_selftest
"""
import contextlib
import copy
import io
import json
import sys
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol=1e-6):
    return a is not None and abs(a - b) <= tol


with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom.beam_split import split_positions  # noqa: E402
from mech.mech_beam_split_seed import SEED_BEAM_SPLIT_SOLUTIONS, beam_split_seed_pairs  # noqa: E402
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit  # noqa: E402
from mech.mech_part_source_seed import part_source_seed_pairs  # noqa: E402
from mech.mech_route_seed import route_seed_pairs  # noqa: E402

CITE = 'fixture datasheet, selftest only'


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return cls(**kw)


def _lim(cap, group, key, value=0.0, unit='mm', text=''):
    return _row(ManufacturingLimit, name='%s:%s:%s%s' % (cap, group, key, '=' + text if text else ''), capability_ref=cap,
                group=group, key=key, kind='text' if text else 'value', value=value, text_value=text, unit=unit,
                basis='cited', source=CITE, provenance_id='agg-0-selftest')


CAP = _row(ManufacturingCapability, name='fx-350', label='fx-350', operation_kind='shape', process='fdm-print',
           provenance_id='agg-0-selftest')
LIMS = [_lim('fx-350', 'dimension', 'build_x', 350.0), _lim('fx-350', 'dimension', 'build_y', 350.0),
        _lim('fx-350', 'dimension', 'build_z', 345.0), _lim('fx-350', 'scale', 'nozzle_diameter', 0.4),
        _lim('fx-350', 'material', 'material', unit='', text='pla'),
        _lim('fx-350', 'material', 'material', unit='', text='petg')]

m = types.SimpleNamespace(objectTables={}, idList=[])
for cls, rows in CORE.objectTables.items():
    m.objectTables[cls] = dict(rows)
for n, _c, rows in beam_split_seed_pairs() + route_seed_pairs() + part_source_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
with contextlib.redirect_stdout(io.StringIO()):
    ops.extrusion_refresh(m)
m.objectTables['ManufacturingCapability'] = {CAP.name: CAP}
m.objectTables['ManufacturingLimit'] = {l.name: l for l in LIMS}


def new_beam(length):
    b = ops.beam_new(m, profile='30-4')['beam']
    ops.beam_set_length(m, beam=b, segment=1, value=length)
    ops.beam_set_material(m, beam=b, material='pla')
    return b


def split(**params):
    return call_analysis(m, 'mech-beam-split', params)


def T(cls):
    return m.objectTables.get(cls) or {}


def g(row, k):
    return row[k] if isinstance(row, dict) else getattr(row, k)


def snapshot():
    return {c: {n: copy.deepcopy(r if isinstance(r, dict) else vars(r)) for n, r in T(c).items()}
            for c in ('MechExtrusionBeam', 'MechPartVariant', 'PartComponentDefinition', 'CompositionNode',
                      'InterfaceDefinition', 'MechPartInstance')}


B1200 = new_beam(1200)
print('== the split, pure (hand numbers in the module doc) ==')
check('1200 at 345: ceil(1200 / 345) = 4 equal pieces of 300', split_positions(1200, 345)['lengths_mm'] == [300.0] * 4)
p = split_positions(1200, 345, [[580, 640]])
check('forbidden 580..640: joints 300 / 580 / 900 -> 300, 280, 320, 300',
      p['joints_mm'] == [300.0, 580.0, 900.0] and p['lengths_mm'] == [300.0, 280.0, 320.0, 300.0], str(p))
p = split_positions(1200, 345, [[550, 650]])
check('forbidden 550..650: joints 300 / 550 / 895 -> 300, 250, 345, 305 (the neighbour moves to keep <= 345)',
      p['joints_mm'] == [300.0, 550.0, 895.0] and p['lengths_mm'] == [300.0, 250.0, 345.0, 305.0], str(p))
p = split_positions(1035, 345, [[340, 350]])
check('1035, forbidden 340..350: one more piece is needed -> 4 x 258.75', p['n'] == 4 and p['lengths_mm'] == [258.75] * 4,
      str(p))
check('forbidden 100..500 at 345: no placement exists', split_positions(1200, 345, [[100, 500]])['ok'] is False)

print('== 1200 mm beam at a 345 mm maximum piece ==')
r = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345)
check('ok, 4 pieces of 300 mm, joints 300 / 600 / 900, sum 1200', r.get('ok') and r['n'] == 4
      and r['lengths_mm'] == [300.0] * 4 and r['joints_mm'] == [300.0, 600.0, 900.0] and r['sum_mm'] == 1200.0,
      str({k: r.get(k) for k in ('ok', 'error', 'lengths_mm')}))
check('M = 345: the stated 345 and the chosen orientation (standing, build_z 345, print rules pass) agree',
      r['max_piece_mm'] == 345.0 and r['max_piece_basis'].startswith('max_piece_length_mm')
      and any(c['mm'] == 345.0 and 'standing' in c['basis'] and 'build_z' in c['basis'] for c in r['max_piece_candidates'])
      and r['orientation'] == 'standing' and r['material_condition'] == 'printed-Z',
      str(r['max_piece_candidates']))
check('each piece is re-checked with mech-part-feasibility: feasible on the 350 x 350 x 345 fixture, STANDING (printed-Z)',
      all(pc['verdict'] == 'feasible' and pc['material_condition'] == 'printed-Z' and pc['orientation'] == 'standing'
          for pc in r['pieces'])
      and r['all_pieces_feasible'] and r['verdict'] == 'split', str([(pc['verdict'], pc['refusals']) for pc in r['pieces']]))
check('the unsplit beam was not feasible in one piece (it needs the split)', r['unsplit_feasibility']['verdict'] != 'feasible')
piece_beams = [T('MechExtrusionBeam')[pc['beam']] for pc in r['pieces']]
check('the piece beams are MechExtrusionBeam rows, evaluated valid, each 300 mm of profile 30-4 in pla',
      all(g(b, 'status') == 'valid' and close(g(b, 'length_mm'), 300.0) and g(b, 'material_ref') == 'pla'
          and json.loads(g(b, 'beam_json'))['segments'][0]['profile_ref'] == '30-4' for b in piece_beams))
check('each piece has a MechPartVariant (mech-part-from-source, generated, L 300)',
      all(g(T('MechPartVariant')[pc['variant']], 'source_kind') == 'generated'
          and close(g(T('MechPartVariant')[pc['variant']], 'length_mm'), 300.0) for pc in r['pieces']))

print('== the aggregate on composition rows (R-13) ==')
node = T('CompositionNode').get(r['node'])
inst = T('MechPartInstance').get(r['instance'])
check("the logical MechPartInstance's component_ref resolves to the CompositionNode",
      inst is not None and g(inst, 'component_ref') == r['node'] and node is not None)
check('the logical instance keeps one identity: variant_ref = the unsplit 1200 mm beam variant',
      g(inst, 'variant_ref') == r['logical_variant'] and close(g(T('MechPartVariant')[r['logical_variant']], 'length_mm'), 1200.0))
members = json.loads(g(node, 'members_json'))
check('the node members are the 4 pieces in order, each a PartComponentDefinition row (kind component, quantity 1)',
      [x['ref'] for x in members] == [pc['component'] for pc in r['pieces']] and len(members) == 4
      and all(x['kind'] == 'component' and x['quantity'] == 1 and x['ref'] in T('PartComponentDefinition') for x in members))
ifs = [i for i in T('InterfaceDefinition').values() if g(i, 'node_ref') == r['node']]
check('3 splice interfaces owned by the node, piece k -> piece k + 1, at 300 / 600 / 900 mm',
      len(ifs) == 3 and [(x['member_a'], x['member_b'], x['at_mm']) for x in r['interfaces']]
      == [(r['pieces'][k]['component'], r['pieces'][k + 1]['component'], 300.0 * (k + 1)) for k in range(3)])
check('splice kind left unspecified (retention_scheme empty), theoretical, all six DOF removed by intent',
      all(g(i, 'retention_scheme') == '' and g(i, 'realization_level') == 'theoretical'
          and json.loads(g(i, 'dof_removed_json')) == ['tx', 'ty', 'tz', 'rx', 'ry', 'rz'] for i in ifs))
check('each piece component names pla and the printed-Z condition of the chosen orientation (standing)',
      all(g(T('PartComponentDefinition')[pc['component']], 'material_ref') == 'pla'
          and g(T('PartComponentDefinition')[pc['component']], 'material_condition') == 'printed-Z' for pc in r['pieces']))
from composition.objects.node._shared import derive_level  # noqa: E402
view = types.SimpleNamespace(objectTables={c: {n: types.SimpleNamespace(**x) for n, x in T(c).items()}
                                           for c in ('CompositionNode', 'PartComponentDefinition', 'InterfaceDefinition')})
lvl = derive_level(view, r['node'])
check("composition derives the node's level from its 3 separable splices: 'assembly' (declared '' = derived live)",
      lvl.get('ok') and lvl['derived'] == 'assembly' and len(lvl['separableSet']) == 3, str(lvl)[:300])

print('== mass ==')
lm = g(T('MechPartVariant')[r['logical_variant']], 'mass_g')
check('total mass of the pieces = the unsplit beam (same section, same total length), within 4 x 0.05 g rounding',
      lm > 0 and close(r['pieces_mass_g'], lm, 4 * 0.05 + 1e-9), '%s vs %s' % (r['pieces_mass_g'], lm))
check('and each piece is a quarter of it (300 / 1200), within 0.05 g rounding + the quarter of the total rounding',
      all(close(pc['mass_g'], lm / 4, 0.05 + 0.05 / 4 + 1e-9) for pc in r['pieces']), str([pc['mass_g'] for pc in r['pieces']]))

print('== idempotent; a changed input is a new revision ==')
before = snapshot()
r2 = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345)
after = snapshot()
check('the same inputs: same revision, nothing created, every row unchanged', r2['revision'] == r['revision']
      and r2['created'] == [] and before == after, str(r2.get('created')))
r3 = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345, forbidden_json='[[580, 640]]')
check('forbidden 580..640 (contains joint 600): joints 300 / 580 / 900 -> 300, 280, 320, 300, each <= 345, sum 1200',
      r3.get('ok') and r3['lengths_mm'] == [300.0, 280.0, 320.0, 300.0] and max(r3['lengths_mm']) <= 345
      and r3['sum_mm'] == 1200.0 and r3['joints_mm'] == [300.0, 580.0, 900.0], str(r3.get('lengths_mm')))
check('its pieces are feasible, and it is a new revision with new node, pieces and splices',
      r3['all_pieces_feasible'] and r3['revision'] != r['revision'] and r3['node'] != r['node']
      and len([i for i in T('InterfaceDefinition').values() if g(i, 'node_ref') == r3['node']]) == 3)
untouched = all(after[c][n] == (T(c)[n] if isinstance(T(c)[n], dict) else vars(T(c)[n])) for c in after for n in after[c])
check('every earlier row is untouched by the new revision', untouched)
r4 = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345, forbidden_json='[[550, 650]]')
check('forbidden 550..650: 300, 250, 345, 305 (joint 2 -> 550; joint 3 -> 895 so the third piece stays <= 345)',
      r4.get('ok') and r4['lengths_mm'] == [300.0, 250.0, 345.0, 305.0] and max(r4['lengths_mm']) <= 345,
      str(r4.get('lengths_mm')))
nodes_before = len(T('CompositionNode'))
r5 = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345, forbidden_json='[[100, 500]]')
check('forbidden 100..500 (400 mm, longer than 345): refused, naming the zone; no node written',
      r5['ok'] is False and r5['status'] == 'refused' and '100..500' in r5['error']
      and len(T('CompositionNode')) == nodes_before, str(r5.get('error')))

print('== a named logical instance is re-pointed at the node ==')
T('MechPartInstance')['shelf-rail'] = dict(name='shelf-rail', assembly_ref='fx-shelf', variant_ref=r['logical_variant'],
                                           component_ref='pc-mech-' + r['logical_variant'])
ri = split(beam=B1200, capability='fx-350', material='pla', max_piece_length_mm=345, instance='shelf-rail',
           assembly='fx-shelf')
check("instance shelf-rail: component_ref now names the new node; the previous component is reported",
      T('MechPartInstance')['shelf-rail']['component_ref'] == ri['node']
      and ri['instance_previous_component_ref'] == 'pc-mech-' + r['logical_variant'])

print('== a beam that already fits ==')
B300 = new_beam(300)
n_nodes = len(T('CompositionNode'))
o = split(beam=B300, capability='fx-350', material='pla', max_piece_length_mm=345)
check('300 mm fits standing (300 <= 345): one piece, no node, no splice', o.get('ok') and o['verdict'] == 'one-piece'
      and o['lengths_mm'] == [300.0] and o['node'] == '' and o['interfaces'] == [] and len(T('CompositionNode')) == n_nodes,
      str({k: o.get(k) for k in ('verdict', 'error')}))
nm = split(beam=B1200, capability='fx-350', material='pla')
check('the 1200 mm beam with no stated maximum: the chosen orientation (standing, 345) binds -> ceil(1200 / 345) = 4 '
      'pieces of 300, printed-Z', nm['lengths_mm'] == [300.0] * 4 and nm['orientation'] == 'standing'
      and all(pc['material_condition'] == 'printed-Z' for pc in nm['pieces']), str(nm.get('lengths_mm')))
eo = split(beam=B1200, capability='fx-350', material='pla', orientation_mode='envelope-only')
check('ENVELOPE ONLY (v1, labelled): the diagonal 464.975 binds -> ceil(1200 / 464.975) = 3 pieces of 400, lying '
      '(printed-XY), a different revision', eo['lengths_mm'] == [400.0] * 3 and eo['mode']['value'] == 'envelope-only'
      and all(pc['material_condition'] == 'printed-XY' for pc in eo['pieces']) and eo['revision'] != nm['revision'],
      str(eo.get('lengths_mm')))
check('fx-350 states no overhang / bridge limit: lying is not evaluated and named in the orientation report',
      sum('lying' in w and 'not-evaluated' in w and 'max_overhang_deg' in w for w in nm['orientations']) == 4,
      str(nm['orientations'])[:300])

print('== refusals ==')
check('unknown beam refuses with a suggestion', split(beam='nope', capability='fx-350')['suggestion']['knob'] == 'beam')
bad = split(beam=B1200, capability='fx-350', material='pa6-gf30', max_piece_length_mm=345)
check('a material the capability lacks: splitting cannot help, refused naming it',
      bad['ok'] is False and 'material' in bad['error'] and 'pa6-gf30' in bad['error'], str(bad.get('error')))

print('== as a no-code solution (the real engine) ==')
trace = gb.execute(json.loads(SEED_BEAM_SPLIT_SOLUTIONS[0]['definition']), manager=m,
                   params={'beam': B1200, 'capability': 'fx-350', 'material': 'pla', 'max_piece_length_mm': 345})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-beam-split via SolutionExecutionEngine: the same revision, 4 x 300 (unset params -> defaults)',
      isinstance(ret, dict) and ret.get('revision') == r['revision'] and ret.get('lengths_mm') == [300.0] * 4,
      str(ret)[:300])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
names = [x['name'] for c, _cls, rows in mech_seed_pairs() if c == 'AnalysisDefinition' for x in rows]
check('mech_seed_pairs carries mech-beam-split exactly once', names.count('mech-beam-split') == 1)
check('voron and shopprofiles were never imported', not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
