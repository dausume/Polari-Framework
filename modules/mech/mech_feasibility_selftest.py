"""
@module mech.mech_feasibility_selftest

dma-5 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, R-7, R-17): `mech-part-feasibility` over FIXTURE capability rows built here
(mech seeds no machines). Fixture fx-350: build 350 x 350 x 345 mm, nozzle 0.4 mm, max piece length 345 mm,
materials pla and petg, every limit cited. Beams are lattice beams of system p30-s8, one cell: 30 x 30 mm section
(wall 2.0, tie 2.0, slot lip 2.0 mm). All expected numbers by hand:

  sqrt(2) = 1.41421356;  350 sqrt 2 = 494.975 mm (the bed diagonal)
  1200 beam  lying, axis-aligned: 1200 - 350 = 850 over;  standing: 1200 - 345 = 855 over;
             on the diagonal a 30 mm wide part reaches 494.975 - 30 = 464.975 mm, so 1200 - 464.975 = 735.025 over
             -> does not fit; smallest excess 735.025 mm
  pieces     ceil(1200 / 345) = ceil(3.478) = 4   (3 x 345 = 1035 < 1200 <= 1380 = 4 x 345); 4 equal pieces of
             1200 / 4 = 300 mm. Print-orientation slice: lying flat is refused by the print rules (below), so each
             piece prints STANDING: 300 <= 345 = build_z -> feasible in 4 pieces, printed-Z along the length
  480 beam   the plan said "fits the diagonal because sqrt(350^2 + 350^2) = 495"; that ignores the width.
             Exact (square bed): L + w <= S sqrt 2 -> 480 + 30 = 510 > 494.975: does NOT fit.
             At 45 deg its box is (480 + 30) / sqrt 2 = 360.62 mm > 350 on both sides; excess 480 - 464.975 = 15.025
             pieces ceil(480 / 345) = ceil(1.391) = 2, each 240 mm
  460 beam   460 + 30 = 490 <= 494.975: fits on the diagonal at 45 deg, box (460 + 30) / sqrt 2 = 346.482 mm <= 350
             (ENVELOPE ONLY). Lying flat the slotted profile 30-4 is refused by mech-lattice-print-rules, and standing
             460 > 345, so with the print rules (the default) it needs ceil(460 / 345) = 2 pieces of 230 mm standing
  print orientation (fixture limits 45 deg overhang, 10 mm bridge on fx-350; profiles from mech-extrusion-refresh)
             30-4 (p30-s8, a t-slot on every face) lying on any face: each side slot's upper lip is an unsupported
             island (2.0 mm = the lip) and the top slot's lips are flat cantilevers -> refused; standing: a prism,
             no overhang, no bridge, no limit row needed -> passes. Max piece standing = build_z = 345 mm; lying
             = the diagonal reach 464.975 mm (refused). 20x20-4 lying on S: top-slot lip cantilevers
             (12 - 6) / 2 = 3 mm, side-slot upper-lip islands 2 mm (as mech_lattice_rules_selftest)
             fx-350-noov (no overhang / bridge rows): standing still passes (needs none) -> 4 x 300 standing;
             lying not evaluated, named.  A beam variant with no source beam: profile unknown -> undetermined
  wall       p30-s8: min(2.0, 2.0, 2.0) = 2.0 >= 2 x 0.4 = 0.8 -> pass
             p20-s6 (wall 1.5, tie 1.5, lip 2.0): 1.5 against 4 x 0.4 = 1.6 -> fails by 0.1

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_feasibility_selftest
"""
import contextlib
import io
import json
import math
import sys
import types

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

from mech.custom.part_feasibility import longest_on_diagonal, tilted_fit
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
from mech.mech_route_seed import SEED_ROUTE_SOLUTIONS, route_seed_pairs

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


def _cap(name, kind='shape', process='fdm-print'):
    return _row(ManufacturingCapability, name=name, label=name, operation_kind=kind, process=process,
                provenance_id='dma-5-selftest')


def _lim(cap, group, key, value=0.0, unit='mm', basis='cited', source=CITE, text=''):
    return _row(ManufacturingLimit, name='%s:%s:%s%s' % (cap, group, key, '=' + text if text else ''), capability_ref=cap,
                group=group, key=key, kind='text' if text else 'value', value=value, text_value=text, unit=unit,
                basis=basis, source=source, provenance_id='dma-5-selftest')


def _printer(cap, nozzle_basis='cited', nozzle_source=CITE, max_piece=True, overhang=True):
    rows = [_lim(cap, 'dimension', 'build_x', 350.0), _lim(cap, 'dimension', 'build_y', 350.0),
            _lim(cap, 'dimension', 'build_z', 345.0),
            _lim(cap, 'scale', 'nozzle_diameter', 0.4, basis=nozzle_basis, source=nozzle_source),
            _lim(cap, 'material', 'material', unit='', text='pla'), _lim(cap, 'material', 'material', unit='', text='petg')]
    if max_piece:
        rows.append(_lim(cap, 'dimension', 'max_piece_length', 345.0))
    if overhang:                              # fixture print limits (print-orientation slice): 45 deg, 10 mm bridge
        rows += [_lim(cap, 'scale', 'max_overhang_deg', 45.0, unit='deg'),
                 _lim(cap, 'dimension', 'max_bridge_length', 10.0)]
    return rows


def _beam(L, series='p30-s8', w=30.0, h=30.0, profile='30-4', source=True):
    name = 'fx-beam-%s-L%g' % (series, L) + ('' if source else '-nosource')
    return types.SimpleNamespace(name=name, family_ref='tslot-extrusion-beam', size_key='%s-L%g' % (series, L),
                                 designation=name, length_mm=float(L), axis_values_json=json.dumps({'series': series}),
                                 dims_json=json.dumps({'L': float(L), 'width': w, 'height': h, 'process': 'printed'}),
                                 source_kind='generated' if source else 'family',
                                 source_ref='MechExtrusionBeam:fx-src-%s-L%g' % (profile, L) if source else '')


def _src(v, profile):
    """The fixture source beam row of a variant: one profile segment (all the print rules read)."""
    return types.SimpleNamespace(name=v.source_ref.split(':', 1)[1], beam_json=json.dumps(
        {'units': 'mm', 'process': 'printed', 'segments': [{'profile_ref': profile, 'length_mm': v.length_mm}]}))


B1200, B480, B460, B20 = _beam(1200), _beam(480), _beam(460), _beam(300, 'p20-s6', 20.0, 20.0, profile='20x20-4')
B460NS = _beam(460, source=False)
SRC = [_src(B1200, '30-4'), _src(B480, '30-4'), _src(B460, '30-4'), _src(B20, '20x20-4')]
CUBE = types.SimpleNamespace(name='fx-cube-40', family_ref='tslot-corner-cube', size_key='4040', designation='cube',
                             length_mm=-1.0, axis_values_json='{}', dims_json=json.dumps({'bbox_mm': [40, 40, 40]}))
CAPS = [_cap('fx-350'), _cap('fx-350-prov'), _cap('fx-350-nopiece'), _cap('fx-bare'), _cap('fx-350-noov')]
LIMS = _printer('fx-350') + _printer('fx-350-prov', nozzle_basis='knob', nozzle_source='') + \
    _printer('fx-350-nopiece', max_piece=False) + [_lim('fx-bare', 'material', 'material', unit='', text='pla')] + \
    _printer('fx-350-noov', overhang=False)
with contextlib.redirect_stdout(io.StringIO()):
    _x = types.SimpleNamespace(objectTables={}, idList=[])
    from mech.custom import extrusion_rows as _ops
    _ops.extrusion_refresh(_x)                  # the seeded lattice presets (30-4, 20x20-4), as the refresh writes them
EXTRUSION = _x.objectTables


def _mgr(caps=CAPS, lims=LIMS):
    tables = {n: {r['name']: types.SimpleNamespace(**r) for r in rows} for n, c, rows in route_seed_pairs()
              if n in ('AnalysisDefinition', 'SolutionDefinition')}
    tables.update({k: dict(v) for k, v in EXTRUSION.items()})
    tables['MechExtrusionBeam'] = {b.name: b for b in SRC}
    tables['ManufacturingCapability'] = {c.name: c for c in caps}
    tables['ManufacturingLimit'] = {l.name: l for l in lims}
    tables['MechPartVariant'] = {v.name: v for v in (B1200, B480, B460, B20, CUBE, B460NS)}
    return types.SimpleNamespace(idList=[], objectTables=tables)


mgr = _mgr()


def feas(**params):
    return call_analysis(mgr, 'mech-part-feasibility', params)


def orient(res, name):
    return next(t for t in res['checks']['envelope']['orientations'] if t['orientation'] == name)


S2 = 350 * math.sqrt(2)          # 494.975 mm
print('== the diagonal rule, by hand ==')
check('350 sqrt 2 = 494.975 mm', close(S2, 494.975))
check('longest 30 mm wide part on the 350 x 350 diagonal = 494.975 - 30 = 464.975 mm',
      close(longest_on_diagonal(30, 350, 350), 464.975))
t480, t460 = tilted_fit(480, 30, 350, 350), tilted_fit(460, 30, 350, 350)
check('480 x 30 does NOT fit tilted: 480 + 30 = 510 > 494.975 (the naive 480 <= 495 is wrong)',
      t480['fits'] is False and 480 <= S2 and 480 + 30 > S2)
check('460 x 30 fits tilted: 460 + 30 = 490 <= 494.975, at 45 deg, box (490 / sqrt 2) = 346.482 mm both sides',
      t460['fits'] and close(t460['angle_deg'], 45.0) and close(t460['box_mm'][0], 346.482)
      and close(t460['box_mm'][1], 346.482), str(t460))


def sweep(L, w, X, Y, step=0.001):
    n = int(90 / step)
    return any(L * math.cos(t) + w * math.sin(t) <= X + 1e-9 and L * math.sin(t) + w * math.cos(t) <= Y + 1e-9
               for t in (math.radians(i * step) for i in range(n + 1)))


cases = [(480, 30, 350, 350), (460, 30, 350, 350), (464.9, 30, 350, 350), (465.1, 30, 350, 350),
         (330, 20, 300, 200), (340, 20, 300, 200), (355, 20, 300, 200)]
agree = [(c, tilted_fit(*c)['fits'], sweep(*c)) for c in cases]
check('closed form agrees with a 0.001 deg sweep of Bx(t) <= X, By(t) <= Y on 7 cases (square and 300 x 200 beds)',
      all(a == b for _, a, b in agree), str(agree))
r = longest_on_diagonal(20, 300, 200)
check('non-square bed: the bisected longest length fits and 0.01 mm more does not',
      tilted_fit(r - 1e-6, 20, 300, 200)['fits'] and not tilted_fit(r + 0.01, 20, 300, 200)['fits'], str(r))

print('== 1200 mm beam on 350 x 350 x 345: refuses, names the excess ==')
a = feas(variant=B1200.name, material='pla', capability='fx-350')
env = a['checks']['envelope']
check('envelope fails in every orientation', a['ok'] and env['status'] == 'fail' and env['fits'] is None)
check('lying axis-aligned: 1200 - 350 = 850 mm over', orient(a, 'y-up')['excess_mm']['footprint_axis_aligned'] == 850.0)
check('on the diagonal: reach 464.975, 1200 - 464.975 = 735.025 mm over',
      close(orient(a, 'y-up')['diagonal_reach_mm'], 464.975) and close(orient(a, 'y-up')['excess_mm']['footprint_diagonal'], 735.025))
check('standing: 1200 - 345 = 855 mm over build_z', orient(a, 'z-up')['excess_mm']['build_z'] == 855.0)
check('the refusal names the part, the envelope, the capability and the smallest excess 735.025 mm',
      any('1200' in s and '350 x 350 x 345' in s and 'fx-350' in s and '735.025' in s for s in a['refusals']), str(a['refusals']))

print('== piece count: ceil(1200 / 345) = 4 ==')
p = a['checks']['pieces']
check('4 pieces at a stated maximum piece length of 345 mm', p['count'] == 4 and p['max_piece_length_mm'] == 345.0, str(p))
check('4 equal pieces of 1200 / 4 = 300 mm, summing to 1200', p['lengths_mm'] == [300.0] * 4 and p['sum_mm'] == 1200.0)
check('each 300 mm piece fits STANDING (300 <= 345; lying flat is refused by the print rules) -> z-up, '
      'verdict feasible-in-4-pieces',
      p['status'] == 'pass' and p['piece_fits']['orientation'] == 'z-up' and p['orientation'] == 'standing'
      and a['verdict'] == 'feasible-in-4-pieces', a['verdict'])
check('all limits cited -> grade valid', a['grade'] == 'valid' and a['uncited'] == [] and a['gaps'] == [])
np_ = feas(variant=B1200.name, material='pla', capability='fx-350-nopiece')
check('no max_piece_length stated: piece count not evaluated (named), verdict infeasible, not invented',
      np_['checks']['pieces']['status'] == 'not-evaluated' and 'max_piece_length' in np_['checks']['pieces']['reason']
      and np_['verdict'] == 'infeasible' and 'count' not in np_['checks']['pieces'])

print('== 480 mm x 30 mm beam: the honest diagonal answer ==')
b = feas(variant=B480.name, material='pla', capability='fx-350')
check('480 x 30 does NOT fit: diagonal excess 480 - 464.975 = 15.025 mm', b['checks']['envelope']['status'] == 'fail'
      and close(orient(b, 'y-up')['excess_mm']['footprint_diagonal'], 15.025), str(orient(b, 'y-up')))
check('and standing 480 - 345 = 135 mm over', orient(b, 'z-up')['excess_mm']['build_z'] == 135.0)
check('so it needs ceil(480 / 345) = 2 pieces of 240 mm', b['checks']['pieces']['count'] == 2
      and b['checks']['pieces']['lengths_mm'] == [240.0, 240.0] and b['verdict'] == 'feasible-in-2-pieces')
c = feas(variant=B460.name, material='pla', capability='fx-350')
ce = feas(variant=B460.name, material='pla', capability='fx-350', orientation_mode='envelope-only')
fit = ce['checks']['envelope']['fits']
check('ENVELOPE ONLY (labelled in the result): 460 x 30 fits in one piece, lying (y-up) on the diagonal at 45 deg',
      ce['verdict'] == 'feasible' and fit['orientation'] == 'y-up' and fit['how'] == 'diagonal'
      and close(fit['angle_deg'], 45.0) and ce['mode']['value'] == 'envelope-only'
      and 'ENVELOPE ONLY' in ce['mode']['label'], str(fit))
check('box on the bed (460 + 30) / sqrt 2 = 346.482 mm both sides', close(fit['box_mm'][0], 346.482)
      and close(fit['box_mm'][1], 346.482))
check('envelope only, lying flat -> printed-XY (dma-4 rule); no pieces entry when it fits',
      ce['material_condition']['condition'] == 'printed-XY' and 'pieces' not in ce['checks'])
check('DEFAULT (print rules applied): the same 460 beam fits flat but lying flat is refused, standing 460 > 345 -> '
      'ceil(460 / 345) = 2 pieces of 230 mm, standing, printed-Z',
      c['mode']['value'] == 'combined' and c['verdict'] == 'feasible-in-2-pieces'
      and c['checks']['pieces']['lengths_mm'] == [230.0, 230.0] and c['chosen_orientation']['orientation'] == 'standing'
      and c['material_condition']['condition'] == 'printed-Z', str((c['verdict'], c.get('chosen_orientation'))))

print('== material ==')
m = feas(variant=B460.name, material='pa6-gf30', capability='fx-350')
check('a material not in the list refuses, naming the material and the capability',
      m['verdict'] == 'infeasible' and m['checks']['material']['status'] == 'fail'
      and any('pa6-gf30' in s and 'fx-350' in s for s in m['refusals']), str(m['refusals']))
check('petg is in the list', feas(variant=B460.name, material='petg', capability='fx-350')['checks']['material']['status'] == 'pass')

print('== minimum wall ==')
w = c['checks']['min_wall']
check('p30-s8 thinnest wall 2.0 >= 2 x 0.4 = 0.8 mm -> pass', w['status'] == 'pass' and w['wall_mm'] == 2.0
      and close(w['required_mm'], 0.8), str(w))
w4 = feas(variant=B20.name, material='pla', capability='fx-350', wall_nozzle_multiple=4)
check('p20-s6 wall 1.5 mm against 4 x 0.4 = 1.6 mm fails, refusal names both',
      w4['checks']['min_wall']['status'] == 'fail' and w4['verdict'] == 'infeasible'
      and any('1.5' in s and '1.6' in s for s in w4['refusals']), str(w4['refusals']))
cube = feas(variant=CUBE.name, material='pla', capability='fx-350')
check('a corner cube: wall not-evaluated, naming the missing dimension; the 40 mm cube fits',
      cube['checks']['min_wall']['status'] == 'not-evaluated' and 'min_wall_mm' in cube['checks']['min_wall']['reason']
      and cube['verdict'] == 'feasible' and cube['not_evaluated'], str(cube['checks']['min_wall']))

print('== grading ==')
pv = feas(variant=B460.name, material='pla', capability='fx-350-prov')
check('an uncited limit (nozzle_diameter: basis knob, no source) makes the answer provisional, listed by key',
      pv['grade'] == 'provisional' and [u['limit'] for u in pv['uncited']] == ['scale:nozzle_diameter']
      and 'no source' in pv['uncited'][0]['why'], str(pv['uncited']))
check('the verdict itself is unchanged by the grade (feasible-in-2-pieces, as on fx-350)',
      pv['verdict'] == c['verdict'] == 'feasible-in-2-pieces')
bare = feas(variant=B460.name, material='pla', capability='fx-bare')
check('missing envelope and nozzle limits: grade invalid, verdict undetermined, each gap named',
      bare['grade'] == 'invalid' and bare['verdict'] == 'undetermined'
      and all(any(k in g for g in bare['gaps']) for k in ('build_x', 'build_y', 'build_z', 'nozzle_diameter')),
      str(bare['gaps']))

print('== refusals (R-17) ==')
none = call_analysis(_mgr(caps=[], lims=[]), 'mech-part-feasibility',
                     {'variant': B460.name, 'material': 'pla', 'capability': 'fx-350'})
check('no capability rows loaded: refuses naming the knob', none['ok'] is False and none['status'] == 'refused'
      and none['knob'] == 'ManufacturingCapability rows')
check('unknown capability refuses with a suggestion', feas(variant=B460.name, material='pla',
                                                            capability='fx-35')['suggestion']['knob'] == 'capability')
check('unknown variant refuses naming the knob', feas(variant='nope', material='pla', capability='fx-350')['ok'] is False)

print('== through a dma-4 route ==')
rt = call_analysis(mgr, 'mech-part-route', {'variant': B460.name, 'orientation': 'standing',
                                            'steps': json.dumps([{'process': 'print', 'capability': 'fx-350'},
                                                                 {'process': 'drill', 'capability': 'T0'}])})
fr = feas(variant=B460.name, material='pla', route=rt['route'])
check('the route\'s print step is checked (capability fx-350); the drill step is listed as not checked in v1',
      fr['capability'] == 'fx-350' and fr['route']['checked_operation'].endswith('1-print')
      and fr['route']['not_checked_v1'] == [rt['route'] + '/2-drill'], str(fr.get('route')))
check('the route prints it standing (460 > 345): warned that it is split, and the one-piece orientation (y-up) is '
      'named as refused by the print rules; verdict feasible-in-2-pieces (standing)',
      fr['checks']['envelope']['route_orientation'] == {'orientation': 'z-up', 'fits': False}
      and any('z-up' in s and 'y-up' in s and 'refuse' in s for s in fr['warnings'])
      and fr['verdict'] == 'feasible-in-2-pieces', str((fr['verdict'], fr['warnings'])))
ru = call_analysis(mgr, 'mech-part-route', {'variant': B460.name, 'orientation': 'flat',
                                            'steps': json.dumps([{'process': 'print', 'capability': 'fx-laser'}])})
fu = feas(variant=B460.name, material='pla', route=ru['route'])
check('a route whose step names a missing capability: undetermined, the gap names fx-laser',
      fu['verdict'] == 'undetermined' and any('fx-laser' in g for g in fu['gaps']), str(fu.get('gaps')))

print('== print orientation: envelope AND print rules per orientation ==')
po = {o['orientation']: o for o in a['orientations']}
check('1200 beam on fx-350: five orientations judged (standing, lying on S / N / E / W)',
      list(po) == ['standing', 'lying-S', 'lying-N', 'lying-E', 'lying-W'], str(list(po)))
check('standing: print rules pass, printed-Z along the length, max piece = build_z 345 mm',
      po['standing']['print_rules'] == 'pass' and po['standing']['material_condition'] == 'printed-Z'
      and po['standing']['max_piece_length_mm'] == 345.0, str(po['standing']))
check('lying on any face: print rules FAIL (every face of 30-4 holds a t-slot), printed-XY, max piece 464.975 mm',
      all(po[k]['print_rules'] == 'fail' and po[k]['material_condition'] == 'printed-XY'
          and close(po[k]['max_piece_length_mm'], 464.975) for k in ('lying-S', 'lying-N', 'lying-E', 'lying-W')))
f20 = feas(variant=B20.name, material='pla', capability='fx-350')
lyS = next(o for o in f20['orientations'] if o['orientation'] == 'lying-S')
isl = [w for w in lyS['print_rules_failing'] if w.startswith('island')]
cnt = [w for w in lyS['print_rules_failing'] if w.startswith('cantilever')]
check('20x20-4 lying on S: the failing features are named: 2 side-slot upper-lip islands of 2 mm (E, W) and 2 top-slot '
      '(N) lip cantilevers of (12 - 6) / 2 = 3 mm',
      len(isl) == 2 and all('2.00 mm' in w and 'upper lip' in w and 'side face' in w for w in isl)
      and sorted(w.split('side 0,0,')[1][0] for w in isl) == ['E', 'W'] and len(cnt) == 2
      and all('3.00 mm' in w and 'lip underside' in w and 'top face' in w and '0,0,N' in w for w in cnt),
      str(lyS['print_rules_failing']))
check('the chosen orientation is standing for both lattice beams; the answer says the print rules apply',
      a['chosen_orientation']['orientation'] == f20['chosen_orientation']['orientation'] == 'standing'
      and a['print_rules'].startswith('split'), a['print_rules'])
nov = feas(variant=B1200.name, material='pla', capability='fx-350-noov')
check('no overhang / bridge rows (fx-350-noov): standing needs none -> 4 x 300 standing, grade valid, not undetermined',
      nov['verdict'] == 'feasible-in-4-pieces' and nov['grade'] == 'valid' and nov['gaps'] == []
      and nov['chosen_orientation']['orientation'] == 'standing', str((nov['verdict'], nov['gaps'])))
check('... and the lying orientations are not-evaluated, naming scale:max_overhang_deg, listed and warned (never a pass)',
      all(o['print_rules'] == 'not-evaluated' and any('max_overhang_deg' in x for x in o['print_rules_not_evaluated'])
          for o in nov['orientations'] if o['orientation'] != 'standing')
      and len([x for x in nov['not_evaluated'] if x.startswith('print rules lying-')]) == 4
      and any('max_overhang_deg' in w for w in nov['warnings']), str(nov['warnings']))
ns = feas(variant=B460NS.name, material='pla', capability='fx-350')
check('a lattice beam variant with no source beam: profile unknown -> undetermined, grade invalid, the gap names source_ref',
      ns['verdict'] == 'undetermined' and ns['grade'] == 'invalid' and any('source_ref' in g for g in ns['gaps'])
      and ns['chosen_orientation'] is None, str(ns['gaps']))
check('a family with no rule set (corner cube): print rules not-evaluated (no rule set for this family), envelope as before',
      cube['print_rules'].startswith('not-evaluated (no rule set for this family')
      and 'print rules: not-evaluated (no rule set for this family: tslot-corner-cube)' in cube['not_evaluated'], cube['print_rules'])
eo = feas(variant=B1200.name, material='pla', capability='fx-350', orientation_mode='envelope-only')
check('envelope-only mode keeps the v1 answer, labelled: 4 x 300 with each piece lying (y-up), print rules not applied',
      eo['verdict'] == 'feasible-in-4-pieces' and eo['checks']['pieces']['piece_fits']['orientation'] == 'y-up'
      and eo['mode']['value'] == 'envelope-only' and 'NOT applied' in eo['mode']['label']
      and eo['print_rules'].startswith('not-evaluated (envelope-only'), str(eo['mode']))
check('an unknown orientation_mode refuses naming the knob',
      feas(variant=B1200.name, material='pla', capability='fx-350', orientation_mode='flat')['knob'] == 'orientation_mode')

print('== as a no-code solution (the real engine) ==')
trace = gb.execute(json.loads(SEED_ROUTE_SOLUTIONS[1]['definition']), manager=mgr,
                   params={'variant': B1200.name, 'material': 'pla', 'capability': 'fx-350'})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-part-feasibility via SolutionExecutionEngine: feasible-in-4-pieces (unset multiple -> 2)',
      isinstance(ret, dict) and ret.get('verdict') == 'feasible-in-4-pieces', str(ret)[:200])

print('== independence (R-17) ==')
check('voron and shopprofiles were never imported', not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
