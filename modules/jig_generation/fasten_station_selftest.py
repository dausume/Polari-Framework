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
from mech.custom.assembly_geometry import Worker, freecad_available  # noqa: E402
ok, why = freecad_available()
if not ok:
    print('SKIP solids: %s' % why)
else:
    import tempfile
    w = Worker()
    try:
        specs = {'jig': j['jigs'][0]['spec'], 'twin': tw['jigs'][1]['spec'], 'own': own['jigs'][0]['spec'], 'rail': rw['jigs'][0]['spec'], 'bush': s6['parts']['bush']['spec'], 'dock': s6['parts']['dock']['spec'],
                 'peg': s6['parts']['lock-peg']['spec'], 'dockpeg': s6['parts']['dock-peg']['spec'], 'sleeve': dr['parts']['sleeve']['spec'], 'gauge': dr['parts']['gauge']['spec'],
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
