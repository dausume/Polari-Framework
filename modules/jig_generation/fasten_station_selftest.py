"""
@module jig_generation.fasten_station_selftest

The one socket for hand and robot (jgn-station-1): figures by hand, refusals, and with FreeCAD the real solids: every part one valid solid, a
nose goes in and turns home without touching, cannot be lifted once home, and stops where it should, on the jig and on the dock alike.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/jig_generation/fasten_station_selftest.py
"""
import math
import sys
from types import SimpleNamespace

from jig_generation.custom import fasten_station as Z
from mech_fasteners import mech_fasteners_seed as FS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


M = SimpleNamespace(objectTables={k: {r['name']: r for r in v} for k, v in FS.SEEDS.items()})
from mech.custom.material_core import core_seed_rows  # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as _O  # noqa: E402
for _k, _v in core_seed_rows(_O).items():
    M.objectTables.setdefault(_k, {}).update({x['name']: SimpleNamespace(**x) for x in _v})
M.objectTables['MechMaterialOption'] = {x['name']: SimpleNamespace(**x) for x in _O}
near = lambda a, b, t=1e-6: abs(a - b) <= t * max(1.0, abs(b))  # noqa: E731

s6 = Z.fasten_station(M, size_mm=6, bore_d_mm=12.6)
i = s6['interface']
check('M6 in a 12.6 hole: tube 6.3 + 1.6 = 7.9, lugs 10.3, socket 10.3 + 0.15 + 2 = 12.45 mm radius', (i['tube_r'], i['lug_r'], i['socket_r']) == (7.9, 10.3, 12.45), i)
q, why = Z._setup(M, 6, '', 12.6, False)
R = 7.9 + 1.2
want = 2 * (math.radians(24) * R - 1.5) * 3.0 * q['s']['shear'] * R * 1e-3
check('its two stops, each 24 degrees less half the lock peg: %.3f N m' % want, near(s6['holds']['torque_nm'], want) and s6['verdict'] == 'passes', s6['holds'])
check('stops, lugs, lock peg and dock pass at M6, M8, M10 and M12', all(Z.fasten_station(M, size_mm=d)['verdict'] == 'passes' for d in (6, 8, 10, 12)))
check('a nose leaning as far as the arm may cannot wedge: 2 x gap / diameter / friction', all(math.degrees(2 * x['interface']['gap'] / (2 * x['interface']['tube_r']) / 0.3) >= 3.0
      for x in (Z.fasten_station(M, size_mm=d) for d in (6, 8, 10, 12))))
c = s6['catches']
check('the dock is good for the 3 mm it was simulated at, the bare socket for 0.15: only a taught arm may do without', c['dock']['miss_mm'] == 3 and near(c['bare socket']['miss_mm'], 0.15)
      and c['dock']['ok'] and not c['bare socket']['ok'], c)
ent = lambda **kw: Z.fasten_station(M, size_mm=6, **kw)['checks']['arm_entry']  # noqa: E731
check('as simulated: 3 mm and 2 degrees go in at 10 N; 3 degrees, 3.5 mm or 5 N with a lean are not dependable and do not pass', ent()['verdict'] == 'passes' and all(
    ent(**a_)['simulated'] == 'stuck' and ent(**a_)['verdict'] == 'fails' for a_ in (dict(arm_tilt_deg=3), dict(arm_miss_mm=3.5), dict(arm_push_n=5))))
check('what nobody simulated is not passed: a stiff arm; nor a turn of 4 degrees on top of a lean, alone it is', ent(arm_stiffness_n_mm=10, arm_push_n=50)['simulated'] == 'not simulated' and ent(
    arm_stiffness_n_mm=10, arm_push_n=50)['verdict'] == 'fails' and ent(arm_turn_deg=4)['verdict'] == 'fails' and ent(arm_tilt_deg=0, arm_turn_deg=4)['verdict'] == 'passes' and ent(
    arm_tilt_deg=0, arm_turn_deg=5)['verdict'] == 'fails')
check('cone from 14.05 down to the bore at 8.05, 30 degrees from the axis: 6 / tan 30 = 10.39 deep', near(c['dock']['cone_deep_mm'], 6 / math.tan(math.radians(30))))
own, both = Z.fasten_jig(M, size_mm=6, bore_d_mm=12.6, stations=[12, 50, 78], width_mm=116, edge_in_mm=8.85, sole_mm=12, fence='own-edge', deck='yes'), Z.fasten_jig(
    M, size_mm=6, bore_d_mm=12.6, stations=[12, 50, 78], width_mm=116, edge_in_mm=8.85, sole_mm=12)
check('an own-edge fence ends 1 mm above the underside of the 12 mm part: 13.3 + 11 = 24.3 high against 45.3', own['jigs'][0]['box_mm'][2] == 24.3 and both['jigs'][0]['box_mm'][2] == 45.3)
rw = Z.fasten_jig(M, size_mm=6, bore_d_mm=12.6, stations=[15, 100], rows='[52, 101]', width_mm=114, sole_mm=14, fence='own-edge')
check('rows may lie anywhere: a rail face with screws at 52 and 101; one row alone too; too near is refused', rw['ok'] and rw['jigs'][0]['sockets_at_mm'] == [[15, 52], [15, 101], [100, 52], [100, 101]] and Z.fasten_jig(
    M, size_mm=6, stations=[15, 100], rows=[15], width_mm=30, sole_mm=14)['jigs'][0]['sockets'] == 2 and not Z.fasten_jig(M, size_mm=6, stations=[15], rows=[10, 25], width_mm=40, sole_mm=14)['ok'], rw)
check('a 25 N lift at the far row needs 4.7 kg in the middle', near(own['hold_down']['weight_kg'], 25 * 107.15 / 58 / 9.81))
A = dict(size_mm=6, bore_d_mm=12.6, stations=[12, 50, 78, 97], width_mm=116, edge_in_mm=8.85, sole_mm=12)
j = Z.fasten_jig(M, **A)
tw = Z.fasten_jig(M, mirror='yes', **A)
check('shelf sole: 78 and 97 mm are nearer than 22.9, so two plates', [x['stations_mm'] for x in j['jigs']] == [[12.0, 50.0, 78.0], [97.0]] and near(j['least_pitch_mm'], 22.9), j['least_pitch_mm'])
check('the twin has its sockets on the other hand', [p[1] for p in tw['jigs'][0]['sockets_at_mm']] == [-p[1] for p in j['jigs'][0]['sockets_at_mm']])
P = {n: Z.pin_inserter(M, **k) for n, k in dict(pegs=dict(size_mm=6), docked=dict(size_mm=6, dock_on='yes'), pin=dict(size_mm=6, bore_d_mm=12.6, kind='pin', pin_d_mm=6, pin_long_mm=14),
    pindock=dict(size_mm=6, bore_d_mm=12.6, kind='pin', pin_d_mm=6, pin_long_mm=14, dock_on='yes')).items()}
check('two pegs, two pegs through a dock, one 6 mm pin: all find their holes and are pushed home', all(p['ok'] and p['verdict'] == 'passes' for p in P.values()), P)
check('refused: no size, a pin too thick for the station, a pin without its length, rows too close, no stations', not any(r['ok'] for r in (
    Z.fasten_station(M), Z.pin_inserter(M, size_mm=6, kind='pin', pin_d_mm=12, pin_long_mm=10), Z.pin_inserter(M, size_mm=6, kind='pin', pin_d_mm=5),
    Z.fasten_jig(M, fence='hole', **A), Z.fasten_jig(M, **dict(A, width_mm=35)), Z.fasten_jig(M, **dict(A, stations='')))))
check('design named by hash, the same every time', s6['design'] == Z.fasten_station(M, size_mm=6, bore_d_mm=12.6)['design'] != Z.fasten_station(M, size_mm=8)['design'])

dr = Z.drill_adapter(M, size_mm=6, bore_d_mm=12.6, hand_miss_mm=3, hand_tilt_deg=2)
check('drill sleeve: the bit ends 1 mm above a sunk head that is home, 26 + 13.3 - 1 = 38.3 mm out of the chuck, 17.3 more through the dock; one turn is left',
      near(dr['bit']['out_of_chuck_mm']['jig'], 38.3) and near(dr['bit']['out_of_chuck_mm']['dock'], 55.6) and near(dr['lets_go']['turns_left'], 1.0), dr['bit'])
check('a hand 3 mm off and 2 degrees tilted, pushing 10 N, finds the dock, not the bare socket', dr['hand_entry']['dock'] and not dr['hand_entry']['bare_socket'], dr['hand_entry'])
from jig_generation.custom import arm_tools as AT
gt = AT.grip_tips(M, thickness_mm=[5, 12, 14, 28], holes_apart_mm=65, hole_d_mm=12.6, hole_deep_mm=6.6, mass_kg=0.45, offset_mm=15)
ka = AT.ARM_TOOL
sw = math.radians(gt['toe_deg'])
iw = 3 + 6 + math.tan(sw) * (160 - 88.7 + 14)
check('finger tips: at the toe angle the pads stand 14 mm apart and parallel, by the jaw\'s own pivots and the slope of the seat', near(2 * (18 - (18 + iw) * math.cos(sw) + 160 * math.sin(sw)), 14, 1e-6), (gt['toe_deg'], iw))
check('7 N m at 160 mm press with 43.75 N at most; the 14 x 4.5 bar bends by F L^3 / 3 E I with 46.3 mm free', near(gt['hold']['press_most_n'], 43.75) and near(gt['checks']['bar']['bends_mm'], 26.25 * 46.3 ** 3 / (
    3 * 68900 * 14 * 4.5 ** 3 / 12), 0.01), gt['checks']['bar'])
check('closed on 5 mm the bars do not meet behind', all(p['gap_at_the_rear_mm'] > 0.5 for p in gt['checks']['plates']['plates']), gt['checks']['plates'])
check('one pair holds 5 to 28 mm plates and a top by two holes; 0.45 kg may hang 22 mm to the side, not 40', gt['verdict'] == 'passes' and 20 < gt['hold']['side_offset_most_mm'] < 24 and AT.grip_tips(M, thickness_mm=[14], mass_kg=0.45,
      offset_mm=40)['verdict'] == 'fails', gt['checks'])
check('steel and 6063 will do as well; a material whose stiffness is not held is refused, printed PLA among them', all(AT.grip_tips(M, thickness_mm=[14], material=x)['checks']['bar']['verdict'] == 'passes' for x in (
    'carbon-steel', 'aluminium-6063')) and not AT.grip_tips(M, thickness_mm=[14], material='pla')['ok'])
dv = AT.driver_head(M, torque_nm=0.15)
check('driver head: a motor that turns 0.15 N m and even at full current cannot break a printed M6; its current is the clutch', dv['ok'] and dv['clutch']['safe_even_then'] and dv['motor']['holding_nm'] < dv['clutch'][
    'screw_breaks_at_nm'] and dv['motor']['current_a'] < dv['motor']['rated_a'] and dv['size_mm']['whole'] > 100 and not AT.driver_head(M)['ok'] and not AT.driver_head(M, torque_nm=0.38)['ok'], dv)
from jig_generation.custom import nut_loader as NL
from mech_fasteners.custom.print_layout import printed_nut as PN
PL = [[x, 7.9] for x in (12, 40, 68, 97)] + [[x, 106.1] for x in (20, 85)]
nl = NL.nut_loader(M, places=PL, long_mm=115, wide_mm=114, count=24)
sq, hx = PN(M, d_mm=6, outer_mm=10, height_mm=7.5, shape='square'), PN(M, d_mm=6, outer_mm=10, height_mm=7.5)
check('a square nut fits 5.15 deep where a hexagon one of the same flats stands 0.62 proud', sq['ok'] and sq['across_flats_mm'] / 2 < 5.15 and near(hx['across_corners_mm'] / 2 - 5.15, 0.6235, 1e-3) and not PN(M, d_mm=6, shape='round')['ok'])
mid = nl['slot']['over_the_printing_error'][1]
check('one rib 0.6 proud leaves 7.2 of 7.8: a 7.5 nut squeezes it by 0.3, flat over its whole 0.6 x 2 mm, at 26.87 MPa and friction 0.3 on both sides', near(mid['squeezed_mm'], 0.3) and near(mid['push_n'], 2 * 0.3 * 26.87 * 0.6 * 2), mid)
ob = [[x, 7.9] for x in (12, 50, 76, 91.3)]
check('slots 15.3 apart are too near for a 3 mm mouth, not for 1.7', not NL.nut_loader(M, places=ob, long_mm=115, wide_mm=114)['ok'] and NL.nut_loader(M, places=ob, long_mm=115, wide_mm=114, catch_mm=1.7)['ok'])
check('over the printing error it still goes in by 20 N and stays; the shelf side\'s six slots get a chute each, 24 nuts stand in the tray', nl['verdict'] == 'passes' and nl['guide']['chutes'] == 6 and len(nl['tray']['nuts_at_mm']) == 24, nl['checks'])
NL.LOADER['mouth_deep_mm'] = 6.0
deep_ = NL.nut_loader(M, places=PL, long_mm=115, wide_mm=114)
NL.LOADER['mouth_deep_mm'] = 3.0
check('the nut must be let go in the straight part: a mouth deeper than it is lowered fails, as simulated', deep_['verdict'] == 'fails' and nl['guide']['high_mm'] == 14 and near(nl['stick']['foot_mm'], 14.15), (deep_['checks']['catch'], nl['guide']))
check('refused: no places, a place off the face, two slots too near', not any(r['ok'] for r in (NL.nut_loader(M), NL.nut_loader(M, places=[[200, 5]], long_mm=115, wide_mm=114), NL.nut_loader(M, places=[[12, 8], [22, 8]], long_mm=115, wide_mm=114))))
from jig_generation.custom import kit_dock as KD
cu = KD.part_release(M, foot_a_mm=20, foot_b_mm=20, high_mm=10)
check('part release gives the published cube back: 50.59 N, pushed at half its height', near(cu['tilt_at_the_top_n'][1], 50.59) and near(cu['push_low_n'][0], 15.88), cu)
sd, dw = KD.part_release(M, foot_a_mm=14, foot_b_mm=114, high_mm=115), KD.part_release(M, foot_a_mm=85, foot_b_mm=115, high_mm=48)
check('a side printed standing tilts off even a hot plate; a drawer needs the plate to let go', sd['way'] == 'tilt' and dw['way'] == 'the plate must let go' and dw['tilt_at_the_top_n'][0] > 300, (sd['tilt_at_the_top_n'], dw['tilt_at_the_top_n']))
kd = KD.kit_dock(M, long_mm=240, wide_mm=130, high_mm=100, mass_kg=3)
check('a kit set down straight may be 8.5 mm off; turned by 3 degrees less, and less along its short way', near(kd['catches'][0]['off_x_mm'], 8.5) and near(kd['catches'][3]['off_y_mm'], 8.5 - 84 * math.sin(math.radians(3))) and kd['slides_home'], kd['catches'])
check('pulling the top bin with 22 N could tip a 3 kg kit, so buttons hold it; a 12 kg one stays by itself', kd['tipping']['needs_buttons'] and not KD.kit_dock(M, long_mm=240, wide_mm=130, high_mm=100, mass_kg=12)['tipping']['needs_buttons'], kd['tipping'])
st6 = KD.screw_tray(M, size_mm=6, length_mm=18, count=24, columns=6)
rg, nr = (KD.kit_dock(M, long_mm=240, wide_mm=130, high_mm=100, mass_kg=3, off_mm=a, turned_deg=b) for a, b in ((20, 10), (4, 2)))
check('4 mm and 2 degrees drop home; 20 mm and 10 degrees are pushed home, by 8.8 N; every piece is one small print', nr['asked']['way'] == 'drops home' and rg['asked']['way'] == 'push home' and near(rg['asked']['push_n'], 0.3 * 3 * 9.81) and rg['one_print'], (rg['asked'], rg['corner_mm']))
check('24 screws, and 24 nuts, stand in 108 x 80, one print on the smallest printer: 18 apart, and 20 (22 for heads) where a finger goes between', st6['ok'] and st6['pitch_mm'] == [18.0, 22.0] and nl['tray']['mm'][:2] == [108.0, 80.0] and st6[
      'one_print'] and near(st6['head_proud_mm'], 5.1) and st6['flat_looks'] == '+x' and len(st6['screws_at_mm']) == 24, st6.get('pitch_mm'))
check('refused: parts without a foot, a kit without mass, screws without number', not any(r['ok'] for r in (KD.part_release(M), KD.kit_dock(M, long_mm=240, wide_mm=130, high_mm=100), KD.screw_tray(M, size_mm=6, length_mm=18))))
from jig_generation.custom import slab_mould as SM
sm = SM.slab_mould(None, long_mm=114, wide_mm=40, thick_mm=18, holes_at_mm=[20])
wx = {w['wax']: w for w in sm['waxes']}
check('wax for a geopolymer cured at 40 C (70 C inside): machinable wax holds with 30 to spare, carnauba by 2, candelilla and wax filament do not', wx['machinable-wax-block']['verdict'] == 'holds' and near(wx[
    'machinable-wax-block']['spare_c'], 30) and wx['carnauba-pellet']['verdict'] == 'thin' and wx['candelilla-pellet']['verdict'] == wx['wax-filament-fdm']['verdict'] == 'fails', wx)
hot = SM.slab_mould(None, long_mm=114, wide_mm=40, thick_mm=18, holes_at_mm=[20], cure_c=60)
check('cured at 60 C no wax held is good enough; cured outside the measured range is unknown, not passed', hot['verdict'] == 'fails' and all(w['verdict'] == 'unknown' for w in SM.slab_mould(None, long_mm=114, wide_mm=40, thick_mm=18, holes_at_mm=[20], cure_c=20)['waxes']), hot['checks'])
check('5 mm round an 8 mm hole in an 18 slab passes, a 14 slab fails; mortar stays open', sm['verdict'] == 'passes' and SM.slab_mould(None, long_mm=114, wide_mm=40, thick_mm=14, holes_at_mm=[20])['verdict'] == 'fails' and SM.slab_mould(
    None, long_mm=114, wide_mm=40, thick_mm=18, holes_at_mm=[20], mix='mortar')['verdict'] == 'open' and not SM.slab_mould(None)['ok'] and SM.slab_mould(None, long_mm=244, wide_mm=115, thick_mm=12, holes_at_mm=[])['verdict'] == 'passes', sm['checks'])
ff, fr = (Z.fasten_jig(M, size_mm=6, bore_d_mm=12.6, stations=s, width_mm=116, edge_in_mm=8.85, sole_mm=12) for s in ([8, 36, 64], [17.8]))
th = SM.slab_mould(None, long_mm=244, wide_mm=115, thick_mm=15, holes_at_mm=[], through_at='[[9,20],[9,95],[235,20],[235,95]]')
check('holes through a slab: a pin each, standing 5 in the floor and 5 out of the pour; too near an edge, a long hole or each other fails', th['verdict'] == 'passes' and th['parts']['pin']['quantity'] == 4 and th['checks']['round_the_pins']['least_mm'] == 5.0
      and all(SM.slab_mould(None, long_mm=244, wide_mm=115, thick_mm=18, holes_at_mm=h, through_at=t)['fails'] == ['round_the_pins'] for h, t in (([], [[8, 20]]), ([50], [[100, 60]]), ([], [[50, 50], [50, 62]])))
      and not SM.slab_mould(None, long_mm=244, wide_mm=115, thick_mm=18, holes_at_mm=[], through_at='[5]')['ok'], th['checks'])
from jig_generation import jig_generation_seed as JS_  # noqa: E402
from jig_generation.custom import nut_loader as NL_  # noqa: E402
_rk = {x['name']: x for x in JS_.SEED_OWN_KNOB_SETS}
check('the settings rows are found by the tools that read them: a changed row changes the answer', 'knobs:NUT-LOADER@' + NL_.VERSION in _rk and NL_.knobs(SimpleNamespace(objectTables={'JigKnobSet': {'a': dict(_rk['knobs:NUT-LOADER@' + NL_.VERSION], knobs_json='{"nut_mm": 9.0}')}}))['nut_mm'] == 9.0
      and AT.tray_tips(SimpleNamespace(objectTables=dict(M.objectTables, JigKnobSet={'a': dict(_rk['knobs:TRAY-TIPS@' + AT.VERSION], knobs_json='{"bar_mm": 2.6}')})), widths_mm=[20])['fails'] == ['the bar'], sorted(_rk))
thin = [SM.slab_mould(None, long_mm=184, wide_mm=100, thick_mm=t, holes_at_mm=[]) for t in (5.5, 6)]
check('a slab without holes is at least three grains thick: 5.5 fails, 6 passes', thin[0]['fails'] == ['grains_in_thickness'] and thin[1]['verdict'] == 'passes', [t['verdict'] for t in thin])
check('2 x 2 shelf with foot 40: front sole from its rear edge and rear sole from its own, each one plate; over both rows they are wider than a Voron 0.2 prints', all(r['ok'] and len(r['jigs']) == 1 and r['jigs'][0]['box_mm'][0] <= 116 < r['jigs'][0]['box_mm'][1] for r in (ff, fr)), [r['jigs'][0]['box_mm'] for r in (ff, fr)])
from jig_generation.custom import arm_tools as AT  # noqa: E402
tt = AT.tray_tips(M, widths_mm=[2, 5.6, 22, 63.1, 66], mass_kg=0.5)
check('tray tips: from 2 to 66 mm the round face meets the part, square at 22, and half a kilo is held', tt['ok'] and tt['verdict'] == 'passes' and tt['gripped'] == 5 and abs(tt['widths'][2]['off_square_deg']) < .1, tt.get('error') or (tt['verdict'], tt['fails'], tt['widths']))
check('tray tips: where the round face is met = crown x sin of what is off square; the thin place behind it is judged; a wider part and 5 kg are refused', all(abs(w['meets_at_mm'] - 50 * math.sin(math.radians(w['off_square_deg']))) < .1 for w in tt['widths'])
      and not AT.tray_tips(M, widths_mm=[97])['widths'][0]['ok'] and tt['bar']['neck_mm'] < 2 and AT.tray_tips(M, widths_mm=[20], knobs_json=dict(bar_mm=2.6))['fails'] == ['the bar'] and AT.tray_tips(M, widths_mm=[20], mass_kg=5)['fails'] == ['the weight'])
from mech.custom.assembly_geometry import Worker, freecad_available  # noqa: E402
ok, why = freecad_available()
if not ok:
    print('SKIP solids: %s' % why)
else:
    import tempfile
    w = Worker()
    try:
        specs = {'jig': j['jigs'][0]['spec'], 'twin': tw['jigs'][1]['spec'], 'own': own['jigs'][0]['spec'], 'rail': rw['jigs'][0]['spec'], 'bush': s6['parts']['bush']['spec'], 'dock': s6['parts']['dock']['spec'],
                 'peg': s6['parts']['lock-peg']['spec'], 'dockpeg': s6['parts']['dock-peg']['spec'], 'sleeve': dr['parts']['sleeve']['spec'], 'gauge': dr['parts']['gauge']['spec'], 'fingertip': gt['parts']['tip']['spec'], 'sleeve2': gt['parts']['sleeve']['spec'], **{'nl-' + n: v['spec'] for n, v in nl['parts'].items()}, **{'kd-' + n: v['spec'] for n, v in kd['parts'].items()}, 'screwtray': st6['parts']['tray']['spec'], **{'sm-' + n: v['spec'] for n, v in sm['parts'].items()}, 'plate-foot40': ff['jigs'][0]['spec'], 'plate-rear40': fr['jigs'][0]['spec'],
                 'slabpin': th['parts']['pin']['spec'], 'slabtray': th['parts']['tray']['spec'], 'traytip': tt['parts']['tip']['spec'], 'traysleeve': tt['parts']['sleeve']['spec'],
                 **{'%s-%s' % (n, a): v['spec'] for n, p in P.items() for a, v in p['parts'].items()}}
        for d in (8, 12):
            specs.update({'%s%d' % (n, d): Z.fasten_station(M, size_mm=d)['parts'][n]['spec'] for n in ('bush', 'dock')})
        with tempfile.TemporaryDirectory() as tmp:
            b = w('build', specs=specs, cache_dir=tmp)
        for n, v in b.items():
            check('%s: one valid solid' % n, v.get('valid') and v.get('solids') == 1, v)
        x, y = j['jigs'][0]['sockets_at_mm'][2]
        D = Z.dock(q['k'], q['i'])
        top = D['cone_deep_mm'] - D['raises_mm']

        def at(key, a=0.0, z=0.0):
            co, si = math.cos(math.radians(a)), math.sin(math.radians(a))
            return dict(key=key, pos=[x, y, z], rot=[[co, -si, 0], [si, co, 0], [0, 0, 1]])
        eye = dict(key='jig', pos=[0, 0, 0], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        hx, hy = Z.lock_hole(q['k'], q['i'], False)
        dp = dict(at('dockpeg', z=top), pos=[x + hx, y + hy, top])
        w('place', bodies=dict(sl=at('sleeve'), sld=at('sleeve', 0, top), slw=at('sleeve', 12), jig=eye, dock=at('dock', -90, -D['raises_mm']), dp=dp, in0=at('bush'), in45=at('bush', -45), home=at('bush', -89.9), up=at('bush', -89.9, -1.5), far=at('bush', -97), wrong=at(
            'bush', 12), d0=at('bush', 0, top), dhome=at('bush', -89.9, top), dup=at('bush', -89.9, top - 1.5), ins=at('pindock-barrel', -89.9, top), pin=at('pin-barrel', -89.9)))
        hit = lambda a, c_: w('pairs', pairs=[[a, c_]])[0]['common_mm3']  # noqa: E731
        free = [('in0', 'jig'), ('in45', 'jig'), ('home', 'jig'), ('dock', 'jig'), ('d0', 'dock'), ('dhome', 'dock'), ('ins', 'dock'), ('ins', 'jig'), ('pin', 'jig'), ('dp', 'dock'), ('dp', 'jig'), ('sl', 'jig'), ('sld', 'dock')]
        for a, c_ in free:
            v = hit(a, c_)
            check('%s clear of %s' % (a, c_), v < 0.01, v)
        for a, c_, what in (('up', 'jig', 'cannot be lifted out'), ('dup', 'dock', 'nor out of the dock'), ('far', 'jig', 'stops at home'), ('wrong', 'jig', 'does not turn the wrong way'), ('slw', 'jig', '(drill sleeve) is not dragged round by the drill')):
            v = hit(a, c_)
            check('once home a nose %s' % what if 'up' in a else 'a nose %s' % what, v > 1.0, v)
    finally:
        w.close()

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
