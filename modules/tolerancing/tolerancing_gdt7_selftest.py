"""
@module tolerancing.tolerancing_gdt7_selftest

arc gdt, gdt-7: what the standards alone left open. General tolerances (IS 2102 = ISO 2768) against their printed
tables; ISO 15 diameter series (IS 5669) ordered and found for mech's bearings; trapezoidal threads (IS 7008-4 =
ISO 2903) against the clause 13 formulae; IS 5369 washers; tap drills checked against the thread they become;
makers' drawings as cited size rows; the printed-plate general tolerance; and the coverage over mech's catalog.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_gdt7_selftest
"""
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import iso15, iso2768, iso2903, is5369
from tolerancing.custom import iso2768_data as G
from tolerancing.custom import iso2903_data as TR
from tolerancing.custom.tol_feature_checks import resolve, tol_feature_fit
from tolerancing.custom.tol_general_checks import tol_constraint_coverage, tol_general_tolerance
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== general tolerances (IS 2102 = ISO 2768) ==')
check('linear classes grow f < m < c < v and with size', all(
    all((a is None or b is None or a <= b) for a, b in zip(G.LINEAR[x], G.LINEAR[x][1:])) for x in 'fmcv')
      and all(all(a is None or b is None or a < b for a, b in zip(G.LINEAR[x], G.LINEAR[y])) for x, y in
              (('f', 'm'), ('m', 'c'), ('c', 'v'))))
check('ISO 2768-m: 5 mm +/- 0.1, 50 mm +/- 0.3, 500 mm +/- 0.8',
      iso2768.linear(5, 'm')['plus_minus_mm'] == 0.1 and iso2768.linear(50, 'm')['plus_minus_mm'] == 0.3
      and iso2768.linear(500, 'm')['plus_minus_mm'] == 0.8)
check('edges are "up to": 6 mm is in 3..6 (m 0.1), 6.01 in 6..30 (0.2); below 0.5 mm refused',
      iso2768.linear(6, 'm')['plus_minus_mm'] == 0.1 and iso2768.linear(6.01, 'm')['plus_minus_mm'] == 0.2
      and iso2768.linear(0.4, 'm')['verdict'] == 'refused')
check('v has no value up to 3 mm, f none over 2000 (the dashes)', iso2768.linear(2, 'v')['verdict'] == 'refused'
      and iso2768.linear(3000, 'f')['verdict'] == 'refused')
check('angles: m 30 arcmin for a 20 mm side; broken edge m 0.5 for 4 mm',
      iso2768.angular(20, 'm')['plus_minus_arcmin'] == 30 and iso2768.broken_edge(4, 'm')['plus_minus_mm'] == 0.5)
check('part 2: K flatness 0.2 at 50 mm, perpendicularity H 0.3 at 200, runout L 0.5, symmetry H 0.5 at any size',
      iso2768.geometric('flatness', 50, 'K')['zone_mm'] == 0.2
      and iso2768.geometric('perpendicularity', 200, 'H')['zone_mm'] == 0.3
      and iso2768.geometric('runout', 0, 'L')['zone_mm'] == 0.5
      and iso2768.geometric('symmetry', 2500, 'H')['zone_mm'] == 0.5)
check('no general tolerance for coaxiality / position (refused with the reason)',
      iso2768.geometric('position', 10, 'K')['verdict'] == 'refused')
check("designations parse: 'mK-E', 'ISO 2768-c', bad ones refused", iso2768.parse('mK-E') == ('m', 'K', True)
      and iso2768.parse('ISO 2768-c') == ('c', '', False) and iso2768.parse('q') is None
      and tol_general_tolerance(designation='z')['verdict'] == 'refused')

print('== ISO 15 diameter series (IS 5669) ==')
check('for one bore, D grows with the series 7 < 8 < 9 < 0 < 2 < 3 < 4', all(
    all(iso15.SERIES[a][d] < iso15.SERIES[b][d] for a, b in zip(iso15.ORDER, iso15.ORDER[1:])
        if d in iso15.SERIES[a] and d in iso15.SERIES[b]) for d in (3, 5, 8, 10, 20, 50, 100)))
check('in each series D grows with d', all(all(a < b for a, b in zip(
    [v for _, v in sorted(iso15.SERIES[s].items())], [v for _, v in sorted(iso15.SERIES[s].items())][1:]))
    for s in iso15.ORDER))
check('608 = 0, 624 = 2, 686 = 8, 696 = 9, MR63 = 7, 6201 = 2, 6808 = 8',
      [iso15.diameter_series(*x) for x in ((8, 22), (4, 13), (6, 13), (6, 15), (3, 6), (12, 32), (40, 52))]
      == ['0', '2', '8', '9', '7', '2', '8'])
check('MR95 (5 x 9) is not an ISO 15 pair', iso15.diameter_series(5, 9) == '')

print('== trapezoidal threads (IS 7008-4 = ISO 2903) ==')
bad = [(P, pos) for P in TR.PITCHES for k, pos in enumerate('ce')
       if abs(TR.FUNDAMENTAL[P][k] - iso2903.formula_es(P, pos)) > 0.06 * abs(TR.FUNDAMENTAL[P][k])]
check('Table 1 es (c, e) within 6 %% of the clause 13.1 formulae at all %d pitches' % len(TR.PITCHES), not bad, bad)
b = iso2903.limits('Tr8x2', False)
check('Tr8x2 bolt, no class: 7e assumed (clause 11), d2 6.739 .. 6.929, d3 5.120 .. 5.429',
      b['tolerance_class'] == '7e' and b['assumed'] and b['limits_mm']['d2_min'] == 6.739
      and b['limits_mm']['d2_max'] == 6.929 and b['limits_mm']['d3_min'] == 5.12, b)
n = iso2903.limits('Tr8x2', True)
check('Tr8x2 nut 7H: D2 7.000 .. 7.250, D1 6.000 .. 6.236, D4 min 8.5', n['limits_mm'] == dict(
    D4_min=8.5, D2_min=7.0, D2_max=7.25, D1_min=6.0, D1_max=6.236), n)
m4 = iso2903.limits('Tr8x8(P2)', True)
check('4 starts (Tr8x8(P2)): T_D2 x 1.4 (Table 10): D2 max 7.350', m4['starts'] == 4 and m4['limits_mm']['D2_max'] == 7.35)
check('outside the restated diameters (Tr60) and bolt grade 6 for d3 are refused',
      iso2903.limits('Tr60x9', False)['verdict'] == 'refused' and iso2903.limits('Tr8x2-6e')['verdict'] == 'refused')

print('== washers (IS 5369) ==')
w = is5369.washer(5.3, 10, 1)
check('M5 washer 5.3 x 10 x 1: hole H13 5.300 .. 5.480, OD h14 9.640 .. 10, thickness +/- 0.1',
      w['d1'] == dict(zone='H13', min_mm=5.3, max_mm=5.48) and w['d2']['min_mm'] == 9.64 and w['h']['plus_minus_mm'] == 0.1, w)
check('over 10 mm the hole is H14', is5369.washer(13)['d1']['zone'] == 'H14')

print('== mech features ==')


def feat(name, variant, kind, role, key, dims):
    return NS(name=name, variant_ref=variant, kind=kind, role=role, key=key, dims_json=dims)


FAM = {'ext': NS(name='ext', category='frame', standard=''), 'rod': NS(name='rod', category='motion',
       standard='ISO 286 h6', notes='hand-entered'), 'w': NS(name='w', category='fastener', standard='ISO 7089'),
       'bb': NS(name='bb', category='bearing', standard='ISO 15'), 'lead': NS(name='lead', category='motion',
       standard='ISO 2903'), 'plate': NS(name='plate', category='motion', standard='Polari design'),
       'motor': NS(name='motor', category='motion', standard='maker datasheets')}
VAR = {'e': NS(name='e', family_ref='ext', dims_json='{}'), 'r8': NS(name='r8', family_ref='rod', dims_json='{}'),
       'w5': NS(name='w5', family_ref='w', dims_json='{}'),
       'b608': NS(name='b608', family_ref='bb', dims_json='{"id": 8, "od": 22}'),
       'b95': NS(name='b95', family_ref='bb', dims_json='{"id": 5, "od": 9}'),
       'tr4': NS(name='tr4', family_ref='lead', dims_json='{"pitch": 2, "starts": 4}'),
       'pl': NS(name='pl', family_ref='plate', dims_json='{}'), 'mo': NS(name='mo', family_ref='motor', dims_json='{}')}
FE = [feat('e:m5', 'e', 'bore', 'socket', 'bore-4.2', '{"d": 4.2, "tap": 5.0}'),
      feat('e:m12', 'e', 'bore', 'socket', 'bore-10.5', '{"d": 10.5, "tap": 12.0}'),
      feat('r8:shaft', 'r8', 'shaft', 'male', 'bore-8H7', '{"d": 8}'),
      feat('w5:bore', 'w5', 'bore', 'socket', 'M5x0.8', '{"d1": 5.3, "d2": 10, "h": 1}'),
      feat('b608:bore', 'b608', 'bore', 'socket', 'bore-8H7', '{"d": 8}'),
      feat('b95:bore', 'b95', 'bore', 'socket', 'bore-5H7', '{"d": 5}'),
      feat('tr4:thread', 'tr4', 'thread', 'male', 'Tr8x2', '{"d": 8}'),
      feat('pl:pilot', 'pl', 'bore', 'female', 'bore-22H7', '{"d": 22.2}'),
      feat('pl:hole', 'pl', 'bore', 'socket', 'M3x0.5', '{"d": 3.4}'),
      feat('mo:pilot', 'mo', 'shaft', 'male', 'bore-22H7', '{"d": 22.0}')]
GEN = {'g': NS(name='g', scope='family', scope_ref='plate', iso2768='', capability_ref='process:fdm-print')}
SZ = {'mo-p': NS(name='mo-p', feature_ref='mo:pilot', kind='shaft', nominal_mm=22.0, tolerance_class='',
                 upper_dev_um='0', lower_dev_um='-50')}
CAP = {'c': NS(name='c', process='process:fdm-print', basis='cited', plus_minus_mm='0.2')}
m = NS(objectTables={'MechFeature': {x.name: x for x in FE}, 'MechPartVariant': VAR, 'MechPartFamily': FAM,
                     'TolGeneralTolerance': GEN, 'TolSizeTolerance': SZ, 'TolProcessCapability': CAP})
R_ = {x.name: resolve(m, x) for x in FE}
check('tap drill 4.2 for M5: inside D1 4.134 .. 4.334, the feature is M5 6H', R_['e:m5']['verdict'] == 'passes'
      and R_['e:m5']['thread']['tolerance_class'] == '6H', R_['e:m5'])
check('tap drill 10.5 for M12: above D1 max 10.441, fails (shallow thread)', R_['e:m12']['verdict'] == 'fails'
      and '10.441' in R_['e:m12']['why'])
check('a rod of a family declaring ISO 286 h6: 7.991 .. 8.000', R_['r8:shaft']['source'] == 'family'
      and R_['r8:shaft']['size']['min_mm'] == 7.991 and R_['r8:shaft']['mates_with'] == '8 H7', R_['r8:shaft'])
check('an ISO 7089 washer: IS 5369 precision as a named substitute, hole H13', R_['w5:bore']['source'] == 'substitute'
      and 'stand-in' in R_['w5:bore']['why'] and R_['w5:bore']['size']['max_mm'] == 5.48)
check('608: series 0 picks V_dp 8 um; MR95 (not ISO 15) keeps V_dp unknown, said',
      R_['b608:bore']['bearing']['deviations_um']['V_dp_max'] == 8
      and R_['b95:bore']['bearing']['deviations_um']['V_dp_max'] is None and 'not an ISO 15' in R_['b95:bore']['why'])
t = R_['tr4:thread']
check('a 4-start Tr8 lead screw: 7e assumed, T_d2 x 1.4', t['source'] == 'standard'
      and t['trapezoid']['starts'] == 4 and t['trapezoid']['starts_factor'] == 1.4 and 'recommends' in t['why'], t)
p = R_['pl:pilot']
check('the printed plate pilot 22.2 +/- 0.2 (FDM, cited capability, declared general row)',
      p['source'] == 'general' and p['size']['min_mm'] == 22.0 and p['size']['max_mm'] == 22.4, p)
h = R_['pl:hole']
check('a printed M3 hole 3.4 +/- 0.2: the bolt room is taken at the smallest hole 3.2 (0.22 .. ) ',
      h['source'] == 'general' and h['bolt_room']['min_clearance_mm'] == round(3.2 - 2.98, 6), h)
f = tol_feature_fit(m, 'pl:pilot', 'mo:pilot')
check('plate pilot 22.0 .. 22.4 on a maker pilot 21.95 .. 22.0: clearance 0 .. 0.45', f['ok']
      and f['kind'] == 'clearance' and f['min_clearance_mm'] == 0 and f['max_clearance_mm'] == 0.45, f)
m2 = NS(objectTables=dict(m.objectTables, TolProcessCapability={}, TolGeneralTolerance={
    'g': NS(name='g', scope='family', scope_ref='plate', iso2768='', capability_ref='process:nothing')}))
check('a general row whose process has no measured / cited number: unknown, never a default',
      resolve(m2, FE[7])['verdict'] == 'unknown')

print('== seed and catalog ==')
try:
    from mech.mech_catalog_seed import SEED_FEATURES
    names = {f['name'] for f in SEED_FEATURES}
    srcs = {s['name'] for s in TABLES['TolSource']}
    makers = [r for r in TABLES['TolSizeTolerance'] if r['name'].startswith('maker:')]
    check('%d maker size rows: every one names a mech feature and a TolSource with a sha256' % len(makers),
          makers and all(r['feature_ref'] in names and r['source_ref'] in srcs for r in makers))
    inch = [r for r in makers if ' in' in r['notes']]
    check('inch drawings convert exactly: Anaheim 17Y shaft .1968 / .1963 in = 4.99872 / 4.98602 mm', any(
        r['name'] == 'maker:anaheim-automation-17y302s-lw4:shaft' and r['upper_dev_um'] == '-1.28'
        and r['lower_dev_um'] == '-13.98' for r in inch))
    cov = tol_constraint_coverage()
    check('mech catalog: %d of %d features constrained (%s); open: %s' % (
          cov['constrained'], cov['features'], cov['constrained_by'], cov['open_by_reason']),
          cov['constrained'] > 600 and cov['features'] == 984)   # 833 + 151 threads of iso4017 / iso7046-1
    fl = {x['feature'].split(':')[0] for x in cov['fails']}
    check('the fails are the 4040 / 4080 M12 tap drills only (%d bores)' % len(cov['fails']),
          fl and all(x.startswith(('extrusion-4040', 'extrusion-4080')) for x in fl))
except ImportError:
    print('SKIP: mech not present')
check('every gdt analysis callable imports', all(__import__(a['callable_ref'].split(':')[0], fromlist=['x']) and
                                                 hasattr(sys.modules[a['callable_ref'].split(':')[0]],
                                                         a['callable_ref'].split(':')[1]) for a in SEED_GDT_ANALYSES))
check('every source carries a full sha256', all(len(s['sha256']) == 64 for s in TABLES['TolSource']))

from tolerancing.custom.bearing_abutment import abutment
from tolerancing.tolerancing_gdt7_seed import SEED_GDT7_SOURCES as _G7
_a1, _a8 = abutment('6001'), abutment('608')
check('bearing abutment from makers\' data: 6001 da 14 .. 15.5 (sealed, tightest), Da 26; 608 da 10, Da 20; ra 0.3; '
      'every cited source is a seeded TolSource', _a1['da_min_mm'] == 14 and _a1['da_max_tightest_mm'] == 15.5
      and _a1['Da_max_mm'] == 26 and _a8['Da_max_mm'] == 20 and _a8['da_min_mm'] == 10 and _a8['ra_max_mm'] == 0.3
      and set(_a1['sources'] + _a8['sources']) <= {s['name'] for s in _G7} and abutment('6203') is None)
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
