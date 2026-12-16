"""
@module tolerancing.tolerancing_hole_bearing_selftest

arc gdt, gdt-5 / gdt-6: clearance holes by IS 1821 (= ISO 273) and radial bearing rings by IS 5692 (= ISO 492).
The transcribed tables are checked for internal order (fine < medium < coarse; class 6 inside Normal), against
mech's own ISO 273 rows, and against values every bearing catalogue repeats (608: bore 0 / -8, OD 0 / -9 um).
mech's features: a bearing ring is held to the bearing standard, never to the ISO 286 class its dims carry; a
clearance hole is placed in the series and the bolt's room is said; a hole smaller than the largest bolt fails.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_hole_bearing_selftest
"""
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import iso273, iso492
from tolerancing.custom import iso273_data as H
from tolerancing.custom.tol_feature_checks import resolve, tol_feature_fit
from tolerancing.custom.tol_hole_bearing_checks import (class6_inside_normal, mech_iso273_agreement,
                                                        tol_bearing_fit, tol_bearing_limits, tol_clearance_hole,
                                                        tol_hole_bearing_crosscheck)
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== clearance holes (IS 1821 = ISO 273) ==')
ds = sorted(H.CLEARANCE)
check('%d rows, M1 .. M150, fine < medium < coarse in every row' % len(ds),
      len(ds) == 51 and ds[0] == 1 and ds[-1] == 150 and all(a < b < c for a, b, c in H.CLEARANCE.values()))
check('every series grows with d and every hole is larger than its d',
      all(all(H.CLEARANCE[x][i] < H.CLEARANCE[y][i] for i in range(3)) for x, y in zip(ds, ds[1:]))
      and all(v[0] > d for d, v in H.CLEARANCE.items()))
h = iso273.hole('M5')
check('M5 medium: 5.5 mm, H13 (informative) 5.500 .. 5.680', h['d_h_mm'] == 5.5 and h['tolerance_class'] == 'H13'
      and h['min_mm'] == 5.5 and abs(h['max_mm'] - 5.68) < 1e-9 and h['informative'], h)
h = iso273.hole(8, 'fine')
check('M8 fine: 8.4 mm, H12 8.400 .. 8.550', h['d_h_mm'] == 8.4 and abs(h['max_mm'] - 8.55) < 1e-9, h)
check('positions: 5.0 for M5 below fine, 4.4 for M4 between fine and medium, 7 for M6 coarse, 4 for M3 above coarse',
      iso273.classify(5, 5.0)['position'] == 'below-fine'
      and iso273.classify(4, 4.4)['position'] == 'between-fine-medium'
      and iso273.classify(6, 7.0)['position'] == 'coarse' and iso273.classify(3, 4.0)['position'] == 'above-coarse')
b = iso273.bolt_clearance('M5', 5.0)
check('an M5 6g bolt (d max 4.976) in a drawn 5.0 hole: room 0.024 .. 0.174, said to be at the drawn size',
      b['verdict'] == 'passes' and b['min_clearance_mm'] == 0.024 and b['max_clearance_mm'] == 0.174
      and 'drawn' in b['basis'], b)
check('a 4.95 hole for M5 fails: smaller than the largest bolt', iso273.bolt_clearance('M5', 4.95)['verdict'] == 'fails')
b = tol_clearance_hole(thread='M8')
check('the analysis with no hole: the medium series, the bolt in its H13 limits', b['ok'] and b['hole']['d_h_mm'] == 9
      and b['bolt']['min_clearance_mm'] == round(9 - 7.972, 6), b)
check('a size the table lacks (M3.2) and a series it lacks are refused',
      iso273.hole('M3.2')['verdict'] == 'refused' and iso273.hole('M5', 'loose')['verdict'] == 'refused')
ag = mech_iso273_agreement()
if ag['ok']:
    check("mech's ISO 273 rows all agree with the standard (%d / %d); the standard adds %d sizes" % (
        ag['agree'], ag['rows'], len(ag['standard_rows_mech_lacks'])), ag['agree'] == ag['rows'] and not ag['differ'],
        ag['differ'])
else:
    print('SKIP: mech not present (%s)' % ag['why'])

print('== radial bearing rings (IS 5692 = ISO 492) ==')
i, o = iso492.inner(8), iso492.outer(22)
check('608, Normal: mean bore 7.992 .. 8.000, mean OD 21.991 .. 22.000',
      i['mean_bore_min_mm'] == 7.992 and i['mean_bore_max_mm'] == 8 and o['mean_od_min_mm'] == 21.991, (i, o))
check('608, Normal: K_ia 10, K_ea 15, V_dmp 6, V_Dmp 7 um', i['deviations_um']['K_ia_max'] == 10
      and o['deviations_um']['K_ea_max'] == 15 and i['deviations_um']['V_dmp_max'] == 6
      and o['deviations_um']['V_Dmp_max'] == 7)
check('V_dp needs the diameter series: none without it, 8 um for series 0',
      i['deviations_um']['V_dp_max'] is None and 'series' in i['V_dp_note']
      and iso492.inner(8, 'Normal', '0')['deviations_um']['V_dp_max'] == 8)
check('the first rows include their lower diameter (0.6 bore, 2.5 OD); 0.5 is refused',
      iso492.inner(0.6)['ok'] and iso492.outer(2.5)['ok'] and iso492.inner(0.5)['verdict'] == 'refused')
check('over / including: d 10 is in 2.5..10, d 18 in 10..18, d 18.5 in 18..30 (-10)',
      iso492.inner(10)['deviations_um']['K_ia_max'] == 10 and iso492.inner(18)['deviations_um']['delta_dmp_low'] == -8
      and iso492.inner(18.5)['deviations_um']['delta_dmp_low'] == -10)
c6 = class6_inside_normal()
check('class 6 is no wider than Normal in every row and column (%d rows)' % c6['rows'], c6['ok'], c6['problems'])
check('608 class 6: bore 7.993 .. 8.000', iso492.inner(8, '6')['mean_bore_min_mm'] == 7.993)
check('classes 5 / 4 / 2 are refused (not restated)', iso492.inner(8, '5')['verdict'] == 'refused')
f = tol_bearing_fit(d=8, shaft_class='h6', D=22, housing_class='H7')
check('608 on an h6 shaft is a TRANSITION fit (-0.008 .. +0.009), not the clearance an H7 bore gives',
      f['inner']['kind'] == 'transition' and f['inner']['min_clearance_mm'] == -0.008
      and f['inner']['max_clearance_mm'] == 0.009, f)
check('608 in an H7 housing: clearance 0 .. 0.030', f['outer']['kind'] == 'clearance'
      and f['outer']['min_clearance_mm'] == 0 and f['outer']['max_clearance_mm'] == 0.03, f)
check('608 on k5: interference', tol_bearing_fit(d=8, shaft_class='k5')['inner']['kind'] == 'interference')
check('a hole class as the shaft is refused', tol_bearing_fit(d=8, shaft_class='H7')['verdict'] == 'refused')
check('limits analysis: both rings, or unknown without a size',
      tol_bearing_limits(d=8, D=22)['ok'] and tol_bearing_limits()['verdict'] == 'unknown')

print('== mech features ==')


def feat(name, variant, kind, role, key, dims):
    return NS(name=name, variant_ref=variant, kind=kind, role=role, key=key, dims_json=dims)


FAM = {'bearing-ball': NS(name='bearing-ball', category='bearing', standard='ISO 15'),
       'washer': NS(name='washer', category='fastener', standard='ISO 7089'),
       'plate': NS(name='plate', category='motion', standard='Polari design')}
VAR = {'bb-608': NS(name='bb-608', family_ref='bearing-ball', dims_json='{}'),
       'bb-608-p6': NS(name='bb-608-p6', family_ref='bearing-ball', dims_json='{"tolerance_class": "6"}'),
       'w-m5': NS(name='w-m5', family_ref='washer', dims_json='{}'),
       'pl': NS(name='pl', family_ref='plate', dims_json='{}')}
FE = [feat('bb-608:bore', 'bb-608', 'bore', 'socket', 'bore-8H7', '{"d": 8, "depth": 7, "tolerance": "H7"}'),
      feat('bb-608:outer', 'bb-608', 'shaft', 'male', 'bore-22H7', '{"d": 22, "length": 7}'),
      feat('bb-608-p6:bore', 'bb-608-p6', 'bore', 'socket', 'bore-8H7', '{"d": 8}'),
      feat('w-m5:bore', 'w-m5', 'bore', 'socket', 'M5x0.8', '{"d1": 5.3}'),
      feat('pl:hole', 'pl', 'bore', 'socket', 'M5x0.8', '{"d": 5.5}'),
      feat('pl:tight', 'pl', 'bore', 'socket', 'M5x0.8', '{"d": 4.95}'),
      feat('pin:shaft', 'pl', 'shaft', 'male', '', '{"d": 8}')]
m = NS(objectTables={'MechFeature': {x.name: x for x in FE}, 'MechPartVariant': VAR, 'MechPartFamily': FAM,
                     'TolSizeTolerance': {'pin-g6': NS(name='pin-g6', feature_ref='pin:shaft', kind='shaft',
                                                       nominal_mm=8.0, tolerance_class='g6', upper_dev_um='',
                                                       lower_dev_um='')}})
R_ = {x.name: resolve(m, x) for x in FE}
r = R_['bb-608:bore']
check('a bearing bore is held to IS 5692 Normal (7.992 .. 8.000), Normal said to be assumed',
      r['source'] == 'standard' and r['size']['min_mm'] == 7.992 and r['size']['max_mm'] == 8
      and 'assumed' in r['why'], r)
check("its dims H7 is reported as a conflict and not used", 'H7' in r.get('conflict', '')
      and 'not used' in r['conflict'], r.get('conflict'))
check('the outer ring: 21.991 .. 22.000, as a shaft (MMS = 22)', R_['bb-608:outer']['size']['min_mm'] == 21.991
      and R_['bb-608:outer']['size']['mms_mm'] == 22)
check('a class stated by the variant (6) is used: 7.993', R_['bb-608-p6:bore']['size']['min_mm'] == 7.993
      and 'assumed' not in R_['bb-608-p6:bore']['why'])
ff = tol_feature_fit(m, 'bb-608:bore', 'pin:shaft')
check('the 608 bore on an 8 g6 pin: transition -0.003 .. +0.014 (an H7 bore would say clearance 0.005 .. 0.029)',
      ff['ok'] and ff['kind'] == 'transition' and ff['min_clearance_mm'] == -0.003
      and ff['max_clearance_mm'] == 0.014, ff)
check("an ISO 7089 washer's hole: IS 5369 precision grade as the named stand-in (gdt-7), H13 5.300 .. 5.480",
      R_['w-m5:bore']['source'] == 'substitute' and R_['w-m5:bore']['size']['max_mm'] == 5.48
      and 'ISO 7089' in R_['w-m5:bore']['why'] and 'stand-in' in R_['w-m5:bore']['why'])
check('a plate hole drawn 5.5 for M5: the medium series, the bolt room 0.524 at the drawn size, own class unknown',
      R_['pl:hole']['verdict'] == 'unknown' and R_['pl:hole']['clearance_hole']['series'] == 'medium'
      and R_['pl:hole']['bolt_room']['min_clearance_mm'] == 0.524)
check('a hole drawn 4.95 for M5 fails: the largest bolt does not pass', R_['pl:tight']['verdict'] == 'fails'
      and 'does not pass' in R_['pl:tight']['why'])

try:
    import mech.mech_catalog_seed  # noqa: F401
    x = tol_hole_bearing_crosscheck()
    conf, below = x['bearing_rings_with_an_iso286_class'], x['clearance_holes_below_fine']
    check("mech's catalog: %d bearing bores carry H7 (reported, not used)" % conf['count'], conf['count'] >= 1)
    check('%d mech clearance holes are drawn below the fine series; the tightest leaves %s mm for the bolt, none fail' % (
          len(below), below[0]['bolt_room_min_mm'] if below else '-'),
          below and all(b['bolt_room_min_mm'] is not None and b['bolt_room_min_mm'] >= 0 for b in below))
except ImportError:
    print('SKIP: mech not present')

check('every gdt analysis callable imports', all(__import__(a['callable_ref'].split(':')[0], fromlist=['x']) and
                                                 hasattr(sys.modules[a['callable_ref'].split(':')[0]],
                                                         a['callable_ref'].split(':')[1]) for a in SEED_GDT_ANALYSES))
check('the two new sources carry a full sha256', sum(1 for s in TABLES['TolSource'] if s['name'] in
                                                     ('tolsrc:is-1821-1987', 'tolsrc:is-5692-1988')
                                                     and len(s['sha256']) == 64) == 2)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
