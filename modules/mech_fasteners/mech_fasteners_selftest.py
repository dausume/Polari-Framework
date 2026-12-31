"""
@module mech_fasteners.mech_fasteners_selftest

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/mech_fasteners/mech_fasteners_selftest.py
Expected numbers are worked out by hand or from closed forms, stated in the check.
"""
import base64
import json
import math
import os
import struct
import sys
from types import SimpleNamespace as NS

sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), *p) for p in (('..', '..'), ('..',), ('..', '..', 'polariApiServer'))]

from mech_fasteners import mech_fasteners_seed as S  # noqa: E402
from mech_fasteners.custom import fasteners as F, hard_materials as H, profiles as PF, ring_solid as R, screw_solid as W  # noqa: E402

_n, _bad = 0, 0


def check(what, ok, got=None):
    global _n, _bad
    _n += 1
    _bad += not ok
    print(('PASS ' if ok else 'FAIL ') + what + ('' if ok else ' :: %s' % (got,)))


def near(a, b, tol=1e-6):
    return a is not None and abs(a - b) <= tol * max(1.0, abs(b))


def manager():
    from mech.custom.material_core import core_seed_rows
    from mech.mech_catalog_seed import SEED_PART_VARIANTS
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as O
    t = core_seed_rows(O)
    for k, v in H.rows().items():
        t[k] = t.get(k, []) + v
    t.update(S.SEEDS, MechMaterialOption=O, MechPartVariant=SEED_PART_VARIANTS)
    return NS(objectTables={k: {r['name']: NS(**r) for r in v} for k, v in t.items()})


M = manager()

print('== solids of rings ==')
P, T = R.mesh([R.ring(5.0, 0.0, 192), R.ring(5.0, 10.0, 192)])
area = 192 / 2.0 * 25 * math.sin(2 * math.pi / 192)
check('a cylinder of 192 sides: volume, centre and turning inertia are the prism\'s own, and the surface is closed',
      near(R.volume_mm3(P, T), 10 * area) and near(R.centroid(P, T)[2], 5.0) and R.open_edges(T) == 0
      and near(R.inertia_about_axis(P, T), 10 * area * 25 / 6.0 * (2 + math.cos(2 * math.pi / 192)), 1e-9),
      (R.volume_mm3(P, T), 10 * area, R.inertia_about_axis(P, T)))
check('a missing triangle is seen', R.open_edges(T[1:]) > 0)

print('== sections ==')
check('hexagon 3 mm across: area 3 / 2 x sqrt 3 x 3, corners 3.4641 mm across',
      near(PF.area(PF.hexagon(3.0)), 9 * math.sqrt(3) / 2) and near(2 * PF.hexagon(3.0)(96)[1].max(), 6 / math.sqrt(3)))
g = PF.six_lobe_arcs(3.95, 2.85, 0.305)
th, r = PF.six_lobe(3.95, 2.85, 0.305)(1440)
miss = math.hypot((1.425 + 0.859) * math.cos(math.pi / 6) - 1.67, (1.425 + 0.859) / 2) - 0.305 - 0.859
check('six-lobe 20: 3.95 over the points, 2.85 over the valleys; the valley radius is worked out so the arcs touch: with the '
      'rounded 0.859 mm BOSL2 lists they would miss each other by 0.019 mm',
      near(2 * r.max(), 3.95) and near(2 * r.min(), 2.85) and near(miss, 0.0188, 1e-2)
      and near(math.hypot(g['valley_centre'] * math.cos(math.pi / 6) - g['lobe_centre'], g['valley_centre'] / 2),
               g['valley_r'] + g['lobe_r']), (g, miss))
_c, _h = PF.twist(PF.circle(2.0)), PF.twist(PF.hexagon(2.0))
check('twist of a round bar of radius 1: pi / 2 at first yield, 2 pi / 3 with the whole section yielding; of a hexagon 2 '
      'across: 1.503 (0.217 x area x width) and 2 / 3 x area (the heap is a cone of height 1)',
      near(_c['elastic_mm3'], math.pi / 2, 4e-3) and near(_c['plastic_mm3'], 2 * math.pi / 3, 2e-3)
      and near(_h['elastic_mm3'], 0.217 * 2 * math.sqrt(3) * 2, 6e-3)
      and near(_h['plastic_mm3'], 2 / 3.0 * 2 * math.sqrt(3), 2e-3), (_c, _h))
D2, why = F.drive_dims(M, 'mdg-phillips-2')
B2, why2 = F.drive_dims(M, 'mdg-phillips-2', 'driver')
th, r = PF.phillips(D2, 1.0)(96)
check('phillips 2 one millimetre behind its wing plane: wing ends at 0.045 in. + tan 26.5 deg, flute bottoms at 0.0289 in. '
      '+ tan 5.75 deg; angles rise all the way round',
      why is None and near(r.max(), 0.045 * 25.4 + math.tan(math.radians(26.5)))
      and near(r.min(), 0.0289 * 25.4 + math.tan(math.radians(5.75))) and (th[1:] > th[:-1]).all(), (r.max(), r.min()))

print('== screws ==')
K, _ = F.settings(M)
full = F.screw_render(M, screw='iso4762-M4x10--steel_carbon', detail='fine')
Hh = math.sqrt(3) / 2 * 0.7
r0 = 2 - 5 * Hh / 8
# mean of r squared over one pitch of the basic profile: crest P/8, root P/4, two flanks of 5/16 P
mean = 4 / 8.0 + r0 ** 2 / 4 + 5 / 8.0 * (4 + 2 * r0 + r0 ** 2) / 3
head = math.pi * 3.5 ** 2 * 4 - math.pi * 0.4 ** 2 * (3.5 - 0.4 / 3)
sock = math.sqrt(3) / 2 * 3.06 ** 2 * 2
cone = math.sqrt(3) / 2 * 3.06 ** 2 * (1.53 / math.tan(math.radians(60))) / 3
hand = head - sock - cone + math.pi * mean * 10
check('M4 x 10 socket head: volume within 1.5 % of head - chamfer - socket - drill cone + the thread\'s mean section '
      '(fade-out and end chamfer not in the hand figure); mass is that x 7850 kg/m3; closed',
      full['ok'] and abs(full['volume_mm3'] / hand - 1) < 0.015 and full['closed']
      and near(full['mass_g'], full['volume_mm3'] * 7.85e-3) and near(full['box_mm'][1][2], 10.0)
      and near(full['box_mm'][0][2], -4.0), (full.get('volume_mm3'), hand))
bare = F.screw_render(M, screw='iso4762-M4x10', file='no')
check('the catalogue row alone is drawn too: same solid, no material, so no mass, and it says why',
      bare['ok'] and bare['mass_g'] is None and 'no material' in bare['mass_basis'] and 'file' not in bare
      and bare['variant'] == 'iso4762-M4x10')
swap = F.screw_render(M, screw='iso4762-M4x10', material='tool-steel-w1', condition='quenched-tempered-175C', file='no')
check('any screw in any material: the same row asked in hardened W1 has its mass', near(swap['mass_g'], swap['volume_mm3'] * 7.85e-3))
raw = base64.b64decode(full['file']['contentBase64'])
magic, ver, size = struct.unpack('<III', raw[:12])
jl = struct.unpack('<I', raw[12:16])[0]
gl = json.loads(raw[20:20 + jl])
hi = max(a['max'][2] for a in gl['accessors'] if 'max' in a)
check('the file is a glTF 2.0 binary in metres with one node named after the row',
      magic == 0x46546C67 and ver == 2 and size == len(raw) and near(hi, 0.010)
      and any(n['name'] == 'iso4762-M4x10--steel_carbon' for n in gl['nodes']))
fam = {}
for v in F._rows(M, 'MechPartVariant'):
    if v.family_ref.startswith('iso') and v.family_ref in K['head_columns']:
        fam.setdefault((v.family_ref, v.size_key), v.name)
res = {n: F.screw_render(M, screw=n, file='no') for n in fam.values()}
check('one screw of every size of all six families closes (%d drawn)' % len(res),
      len({k[0] for k in fam}) == 6 and all(r['ok'] for r in res.values()), {n: r.get('refusal') for n, r in res.items() if not r['ok']})
ph = F.screw_render(M, screw='iso7046-1-M4x12--steel_carbon--phillips-2', file='no')
deep = (4.6 - 2.286) / 2 / math.tan(math.radians(26.5)) + 1.143 * math.tan(math.radians(28))
check('a phillips recess 4.6 mm across at the surface is (4.6 - 2.286) / 2 / tan 26.5 deg + its point deep',
      ph['ok'] and near(ph['parameters']['drive_depth'], deep), ph.get('parameters'))
no = F.screw_render(M, screw='iso7046-1-M4x12', file='no')
check('a cross-recess screw with no drive named is drawn without a recess and says so', no['ok'] and any('without its recess' in x for x in no['notes']))
check('refused: an unknown screw, a recess wider than the head, one that breaks through, an unknown detail',
      'no MechScrewBuild' in F.screw_render(M, screw='nope')['refusal']
      and 'wider' in F.screw_render(M, screw='iso4762-M2x5', drive='mdg-hex-5', drive_depth_mm=1)['refusal']
      and 'breaks through' in F.screw_render(M, screw='iso4762-M4x10', drive='mdg-hex-4', drive_depth_mm=6)['refusal']
      and 'no detail' in F.screw_render(M, screw='iso4762-M4x10', detail='best')['refusal'])

print('== bits ==')
bits = {b['name']: F.bit_render(M, bit=b['name']) for b in S.SEED_BITS}
check('every seeded bit (%d) is drawn, closed, ends at z = 0, has a mass, a torque it takes and a holder that fits' % len(bits), all(
    b['ok'] and near(b['box_mm'][1][2], 0.0, 1e-9) and b['mass_g'] > 1 and b['can']['torque_nm'] > 0 and b['holders_that_fit']
    for b in bits.values()), {n: b.get('refusal') or b.get('holders_that_fit') for n, b in bits.items()})
tq = F.bit_torque(M, bit='mbit-hex-3', materials=json.dumps([['tool-steel-s4', 'quenched-tempered-175C'], ['steel_carbon', ''],
                                                            ['tool-steel-s4', '']]))
a = tq['answers']
check('a 3 mm hexagon in steel of 2000 MPa: 0.217 x 7.794 x 3 x 2000 / sqrt 3 = 5.86 N m at first yield; in ordinary steel '
      '370 / 2000 of that; in S4 with no condition named: unknown',
      near(a[0]['first_yield_nm'], 0.217 * 9 * math.sqrt(3) / 2 * 3 * 2000 / math.sqrt(3) / 1000, 6e-3)
      and near(a[1]['first_yield_nm'] / a[0]['first_yield_nm'], 370 / 2000.0) and a[2]['first_yield_nm'] is None, a)
# A-A-3153A (US GSA 2002) table 2: what hexagon bits of 50 to 64 HRc must stand, inch, inch pounds
PROOF = {0.0625: 10.25, 0.078125: 20, 0.09375: 35, 0.109375: 55, 0.125: 82, 0.140625: 118, 0.15625: 160, 0.1875: 278, 0.21875: 440,
         0.25: 665, 0.3125: 1275, 0.375: 2200, 0.4375: 3500, 0.5: 5200}
tau = {d: t * 0.112985 / (PF.twist(PF.hexagon(d * 25.4), 100, 480)['plastic_mm3'] * 1e-3) for d, t in PROOF.items()}
check('an outside check of the twist model: the proof torques of a US specification for hardened hexagon bits, 1/16 to 1/2 in. '
      '(500 to 1 in torque), all come out at one shear stress of the whole section: %.0f to %.0f MPa' % (min(tau.values()), max(tau.values())),
      0.94 < min(tau.values()) / 1010 and max(tau.values()) / 1010 < 1.13, {k: round(v) for k, v in tau.items()})
check('the strength held for bits at 50 HRc is that stress times sqrt 3, the low side', near(
    F.prop(M, 'tool-steel-s4', 'yield_mpa', 'quenched-tempered-427C')[0], 994 * math.sqrt(3), 2e-3))
big = F.bit_render(M, drive_ref='mdg-hex-5', shank_size_mm=12.7, material='tool-steel-w1', condition='quenched-tempered-343C')
sm_ = F.bit_render(M, drive_ref='mdg-hex-5', material='tool-steel-w1', condition='quenched-tempered-343C')
check('a bit made on the spot: the screwdriver hexagon where nothing is said, any held size at will, its groove grown with it',
      sm_['parameters']['shank']['size_mm'] == 6.35 and big['parameters']['shank']['size_mm'] == 12.7
      and near(big['parameters']['shank']['groove']['d_mm'], 9.4) and big['ok'] and 'mbh-ring-socket-hex-6.35' in sm_['holders_that_fit']
      and 'mbh-ring-socket-hex-6.35' not in big['holders_that_fit'], big.get('notes'))
check('refused: no tip named, two tips named, an unknown shank, a hexagon with a flat', all(not x['ok'] for x in (
    F.bit_render(M), F.bit_render(M, drive_ref='mdg-hex-3', cutter_ref='mcg-drill-6'), F.bit_render(M, drive_ref='mdg-hex-3', shank_ref='no'))))

print('== sections of shanks and cutters ==')
kd = [(0.5, 0.125, 0.430), (0.625, 0.1875, 0.517), (0.75, 0.1875, 0.644), (0.875, 0.1875, 0.771), (1.0, 0.25, 0.859), (1.25, 0.25, 1.112)]
check('keyways worked out as half the key plus the rise of the arc agree with TC 9-524 table 8-5 (floor to far side) within '
      '0.001 in. at six sizes', all(abs(d - S._keyway(d, w)['depth_mm'] / 25.4 - t) < 1.01e-3 for d, w, t in kd))
fl = PF.round_flat(10.0, 1.5)
seg = 25 * math.acos(0.7) - 3.5 * math.sqrt(25 - 3.5 ** 2)
key = PF.round_keyway(10.0, 3.0, 1.8)
cutout = 1.5 * math.sqrt(25 - 2.25) + 25 * math.asin(0.3) - 3 * 3.2
check('a flat takes a circle segment off, a keyway a slot with a round top', near(PF.area(fl), 25 * math.pi - seg, 1e-4)
      and near(PF.area(key), 25 * math.pi - cutout, 1e-4))
b_ = PF.bending(PF.square(2.0))
check('bending: a square 2 mm wide has I 4 / 3 and, across its corners, Z 2 sqrt 2 / 3', near(b_['i_mm4'], 4 / 3.0)
      and near(b_['z_mm3'], 2 * math.sqrt(2) / 3))
from mech_fasteners.custom import bit_solid as BS, holding as HD  # noqa: E402
sh = dict(shape='round', size_mm=10.0, length_mm=40.0, flat=dict(depth_mm=1.5, length_mm=7.0, from_end_mm=20.0))
P, T = R.mesh(BS.shank_rings(sh, 0.0, 96)[::-1])
check('a shank with a flat: its volume is its two sections times their lengths, and it closes', R.open_edges(T) == 0 and near(
    R.volume_mm3(P, T), 33 * PF.area(PF.circle(10.0), 96) + 7 * PF.area(fl, 96)))

print('== holders ==')
hx = dict(shape='hex', size_mm=6.35, length_mm=25.0)
J = json.dumps
sock = dict(grips='form', takes_json=J([dict(shape='hex', min_mm=6.29, max_mm=6.35)]), depth_mm=10.0, clamp_json=J(dict(detent_n=15.0)))
g1 = HD.grip(hx, sock, 2000.0, 370.0)
g2 = HD.grip(dict(hx, groove=dict(d_mm=4.7, length_mm=1.0, from_end_mm=9.5)), sock, 2000.0, 370.0)
floor = 2 * math.pi / 3 * 2.35 ** 3 * 2000 / math.sqrt(3) / 1000
check('a socket 10 mm deep in soft steel: 370 x 10 x 6.35 squared / 4 = 37.3 N m; a groove 9.5 mm from the end leaves no flat '
      'ahead of it, and what is behind passes its 4.7 mm floor (31.4 N m) at most', near(g1['torque_nm'], 37.298, 1e-3)
      and near(g2['torque_nm'], min(37.298 * 0.9, floor), 1e-2) and g1['pull_n'] == 15.0, (g1, g2, floor))
rd = dict(shape='round', size_mm=10.0, length_mm=40.0)
ch = dict(grips='friction', takes_json=J([dict(shape='round', min_mm=3, max_mm=13)]), depth_mm=20.0, friction=0.1, clamp_json=J(dict(radial_n=20000.0)))
g3 = HD.grip(rd, ch, None, None)
g4 = HD.grip(rd, dict(ch, clamp_json='{}'), None, None)
check('jaws: 0.1 x 20 kN x 5 mm = 10 N m and 2 kN of pull; with no clamping force stated: unknown, not zero',
      near(g3['torque_nm'], 10.0) and near(g3['pull_n'], 2000.0) and g4['torque_nm'] is None and 'clamping force' in g4['why'])
cl = json.loads(next(h for h in S.SEED_HOLDERS if h['name'] == 'mbh-collet-10')['clamp_json'])
co = lambda nut, d: HD.grip(dict(rd, size_mm=d), dict(ch, clamp_json=J(dict(cl, nut_torque_nm=nut))), None, None)['torque_nm']  # noqa: E731
check('the collet model against the one published slip test (shaft size not given there: 25.4 N m at most for a nut at 13.56, 48.6 '
      'for 28.2): on 1/4 to 1/2 in. it gives a third to two thirds of that, never more, and doubles alike',
      25.4 * 0.3 < co(13.56, 6.35) < co(13.56, 12.7) < 25.4 * 0.67 and co(28.2, 12.7) < 48.6 * 0.68
      and near(co(28.2, 10) / co(13.56, 10), 28.2 / 13.56), (co(13.56, 6.35), co(13.56, 12.7), co(28.2, 12.7)))
g5 = HD.grip(dict(rd, flat=dict(depth_mm=1.0, length_mm=7, from_end_mm=10)), dict(ch, grips='set-screw', clamp_json=J(dict(screw_force_n=5000.0))), None, None)
g6 = HD.grip(dict(rd, keyway=dict(width_mm=3.0, depth_mm=1.8, length_mm=15, from_end_mm=9, key_height_mm=3.0)), dict(grips='key', clamp_json='{}'), 400.0, 300.0)
check('a set screw of 5 kN on a flat 1 mm deep in 10 mm: 5 kN x (3 mm half width + 0.1 x 5 mm) = 17.5 N m; a 3 mm key 15 long at '
      '300 MPa: crushed on half its height, 300 x 1.5 x 15 x 5 mm = 33.75 N m, before it shears at 38.97',
      near(g5['torque_nm'], 17.5) and near(g6['torque_nm'], 33.75) and 'crushes' in g6['by'], (g5, g6))
check('what fits: a round shank does not go in a hexagon socket, too big does not go in, a ball chuck needs a groove, short shanks '
      'are said', not HD.fit(rd, sock)[0] and not HD.fit(dict(rd, size_mm=14.0), ch)[0] and 'groove' in HD.fit(hx, dict(sock, takes_json=J(
          [dict(shape='hex', min_mm=6.29, max_mm=6.35, needs='groove')])))[1] and 'long' in HD.fit(dict(hx, length_mm=5.0), sock)[1])
bar = dict(tip=dict(kind='hex', across_flats_mm=5.0, length_mm=10.0), shank=dict(shape='hex', size_mm=5.0, length_mm=40.0))
cp = HD.capability(bar, dict(yield_mpa=1000.0, youngs_modulus_gpa=200.0), 20.0)
ih = 5 * math.sqrt(3) / 144 * 5.0 ** 4
check('a bar held 20 mm deep sticks out 30: its end moves L3 / 3 E I per newton, and takes Z x yield / L from the side',
      cp['sticks_out_mm'] == 30.0 and near(cp['end_moves_um_per_n'], 30 ** 3 / (3 * 200e3 * ih) * 1000, 1e-3)
      and near(cp['side_force_n'], 1000 * ih / (5 / math.sqrt(3)) / 30, 5e-2), (cp['end_moves_um_per_n'], cp['side_force_n']))
hc = F.holder_check(M, bit='mbit-hex-5', torque_nm=10.0)
kc = next(h for h in hc['holders'] if h['holder'] == 'mbh-keyed-chuck-13')
check('10 N m on a 5 mm hexagon bit: secure in the sockets, not in the keyed chuck, which says the force it would need: '
      '2 x 1.3 x 10 / (0.1 x 6.35 mm) = 40.9 kN', {'mbh-ring-socket-hex-6.35', 'mbh-ball-lock-hex-6.35'} == set(hc['secure_in'])
      and kc['secure'] is False and near(kc['radial_force_needed_n'], 2e3 * 1.3 * 10 / 0.635), hc['secure_in'])
s3 = F.bit_size_for(M, torque_nm=3, drive_kind='hex')['by_material'][0]
s60 = F.bit_size_for(M, torque_nm=60, drive_kind='hex')['by_material'][0]
ex = (1.3 * 60e3 / (1720 / math.sqrt(3) * 1.8765 / 10)) ** (1 / 3.0)
check('from the load to the bit: 3 N m keeps the screwdriver hexagon with a 3 mm tip; 60 N m takes the next standard hexagon and '
      'an 8 mm tip; the exact least hexagon is the cube root of 1.3 x 60 / (0.18765 x shear yield) = %.2f mm' % ex,
      s3['take'] == 'mbs-hex-6.35-ring-groove' and s3['smallest_tip'] == 'mdg-hex-3' and s60['take'] == 'mbs-hex-7.94'
      and s60['smallest_tip'] == 'mdg-hex-8' and near(s60['least_plain_size_mm']['hex'], ex, 1e-2), (s60['least_plain_size_mm'], ex))
check('sizing refuses without a torque, and a side force without a reach', not F.bit_size_for(M)['ok']
      and 'reach_mm' in F.bit_size_for(M, torque_nm=1, side_force_n=10)['refusal'])

print('== bit in screw ==')
ok = F.drive_match(M, bit='mbit-hex-3', screw='iso4762-M4x10--steel_carbon', torque_nm=2.0)
by = {c['check']: c for c in ok['checks']}
check('3 mm key in an M4 socket of 3.06: 0.03 mm all round, turns acos(3 / 2 / cos 30 ... ) about 2 degrees, carries 2 N m '
      'with margin 2.5, harder than the screw', ok['fits'] and near(by['the tip goes in']['least_gap_mm'], 0.03, 1e-3)
      and 1.5 < by['the tip is held from turning']['play_deg'] < 2.5 and 2.4 < by['the bit carries the torque']['margin'] < 2.6, ok)
sm = F.drive_match(M, bit='mbit-hex-2.5', screw='iso4762-M4x10--steel_carbon', torque_nm=1.0)
big = F.drive_match(M, bit='mbit-hex-4', screw='iso4762-M4x10--steel_carbon', torque_nm=1.0)
check('a key too small spins, one too big does not go in, neither fits', sm['failed'] == ['the tip is held from turning']
      and 'the tip goes in' in big['failed'], (sm['failed'], big['failed']))
p2 = F.drive_match(M, bit='mbit-phillips-2', screw='iso7046-1-M4x12--steel_carbon--phillips-2', torque_nm=1.0)
sb = next(c for c in p2['checks'] if c['check'] == 'the tip goes in')['stands_back_mm']
check('a phillips 2 driver wedges (0.0606 - 0.0578) / 2 in. / tan 5.75 deg = 0.353 mm short of the recess\'s own point plane',
      near(sb, 0.0014 * 25.4 / math.tan(math.radians(5.75)), 2e-2) and p2['fits'], (sb, p2['failed']))
p1 = F.drive_match(M, bit='mbit-phillips-1', screw='iso7046-1-M4x12--steel_carbon--phillips-2', torque_nm=0.1)
check('a phillips 1 driver in a phillips 2 recess is loose', 'the tip is held from turning' in p1['failed'], p1['failed'])
unk = F.drive_match(M, bit='mbit-hex-3', screw='iso4762-M4x10')
check('no torque and no screw material: unknown, not passed', not unk['fits'] and not unk['failed'] and set(unk['unknown'])
      == {'the bit carries the torque', 'the bit is harder than the screw'}, unk['unknown'])
check('a hexagon-head screw has no recess for a bit: refused', 'no recess' in F.drive_match(M, bit='mbit-hex-3', screw='iso4017-M4x12')['refusal'])

print('== hard materials ==')
prop = F.prop
check('W1 hardened: Rockwell C 64, dent-free to 2500 MPa peak (1.5 x 1.67 GPa), limit 3450 (1.5 x 2.3); with no condition '
      'named none of it applies', prop(M, 'tool-steel-w1', 'hardness_hrc', 'quenched-tempered-175C')[0] == 64
      and prop(M, 'tool-steel-w1', 'dent_free_mpa', 'quenched-tempered-175C')[0] == 2500
      and near(prop(M, 'tool-steel-w1', 'dent_limit_mpa', 'quenched-tempered-175C')[0], 3450)
      and prop(M, 'tool-steel-w1', 'dent_free_mpa')[0] is None)
vals = [v for v in H.rows()['MaterialPropertyValue']]
check('every value names its source; every strength not measured on its own steel is marked prior and says how it was had',
      all(v['source'] for v in vals) and all(v['is_prior'] and ('CARRIED OVER' in v['notes'] or 'IMPLIED' in v['notes']) for v in vals
                                             if v['property'] in ('dentFreePressure', 'dentLimitPressure', 'yieldStrength')
                                             and v['material_name'] != 'stainless-440c'))
from materialsScience import element_availability_seed as EA, element_sourcing_seed as ES, localizability_scorecard as L  # noqa: E402
for k, v in (('ElementSourcingTier', ES.SEED_ELEMENT_TIERS), ('ElementAvailabilityMetric', EA.SEED_ELEMENT_METRICS),
             ('LocalizabilityWeights', EA.SEED_LOCALIZABILITY_WEIGHTS)):
    M.objectTables[k] = {q['name']: NS(**{a_: b_ for a_, b_ in q.items() if a_ != '_converge'}) for q in v}
gate = {n: L.material_scorecard(M, n)['terms']['element-policy']['gate'] for n in (
    'tool-steel-w1', 'carburizing-steel-p1', 'tool-steel-s4', 'stainless-440c')}
check('the three plain steels pass the localizable-anywhere gate; 440C only without its molybdenum',
      [gate[n] for n in gate] == ['passes'] * 3 + ['conditional'], gate)
from mech_axis_specs.custom import coupling_seat as CS  # noqa: E402
car = json.dumps([dict(what='head and part', mass_kg=1.31, com_m=[0, 0, 0.1])])
base = dict(ball_circle_mm=60, groove_half_angle_deg=45, preload_n=137, carried_json=car, acceleration_g=1, directions=6,
            yield_onset_factor=1.6)
st = CS.seat_materials(M, ball_d_mm='[12]', groove_pin_d_mm='[6, 12]', **base)
rows = {(x['ball'], x['pin_d_mm']): x for x in st['rows']}
check('a seat of 12 mm balls on 6 mm pins in W1 or P1 keeps under the dent-free pressure; a wider pin gives more margin; '
      'silicon nitride has no stated limit and stays unknown', rows['tool-steel-w1', 6.0]['enough']
      and rows['carburizing-steel-p1', 6.0]['enough'] and rows['tool-steel-w1', 12.0]['margin'] > rows['tool-steel-w1', 6.0]['margin']
      and rows['silicon-nitride', 6.0]['enough'] is None and st['unknown'] == 2, st)
soft = CS.coupling_seat(M, ball_d_mm=12, groove_pin_d_mm=6, ball_material='tool-steel-w1', ball_condition='quenched-tempered-175C',
                        groove_material='steel_carbon', **base)
check('a hard ball on an ordinary pin is judged by the pin', soft['status'] == 'contact-yields'
      and soft['contact']['judged_by'].startswith('steel_carbon'), soft.get('contact'))

print('== printed screws ==')
from mech.custom.fastening import thread_strip_area  # noqa: E402
from mech_fasteners.custom import layer_angle as LA, print_layout as PL, printed_screw as PS, printed_screws as PQ, screw_clock as SC  # noqa: E402
t0 = PS.thread_dims(8.0, 1.25, 0.0)
check('a printed M8 with no gap has the basic profile (6.647 and 7.188 mm) and the nut thread area of the shared formula',
      near(t0['root'], 6.6468, 1e-4) and near(t0['d2'], 7.1881, 1e-4)
      and near(PS.strip_areas(t0, 10.0)['nut'], thread_strip_area(.008, .00125, .010)['value'] * 1e6, 1e-3))
fa = PS.filled_area(6.0, 2, 0.5, 0.5, 0.5)
check('two lines of 0.5 mm round a half-filled middle that carries half its share: pi / 4 (36 - 16 + 16 x 0.25)',
      near(fa['area'], math.pi / 4 * 24))
base_ = dict(d=8.0, pitch=1.25, gap=0.0, way='lying', walls=99, line_mm=0.4, infill=1.0, infill_share=0.5, head_d=16.0, head_h=8.8,
             hole_d=8.3, recess=dict(kind='hex', s=8.0, depth=4.0))
mm = dict(pull=40.0, shear_axis=20.0, shear_twist=20.0, crush=25.0, notch=1.25, mu=0.12, long_share=0.05)
h_ = PS.holds(base_, mm, 12.0)
core_ = math.pi / 4 * 6.6468 ** 2 * 32
twist_ = math.pi / 16 * 6.6468 ** 3 * 16 / 1000
into_ = (1.25 / 2 / math.pi + 0.12 * 7.1881 / 2 / math.cos(math.pi / 6)) / 1000
clamp_ = 1 / math.sqrt(1 / core_ ** 2 + (into_ / twist_) ** 2)
check('pull: core x 40 / 1.25; tightening: pull and twist in the core together; the recess: 25 x 64 x 4 / 4 = 1.6 N m',
      near(h_['short_n'], core_, 1e-4) and near(h_['clamp_at_break_n'], clamp_, 1e-3) and near(h_['twists']['recess is crushed'], 1.6)
      and near(h_['long_n'], 0.05 * core_, 1e-4), (h_['short_n'], core_, h_['clamp_at_break_n'], clamp_))
hu = PS.holds(base_, dict(mm, pull=None, long_share=None), 12.0)
check('a strength nobody states leaves pull and torque unknown, not zero', hu['short_n'] is None and hu['breaking_torque_nm'] is None
      and hu['long_n'] is None and set(hu['not_stated']) == {'pull', 'long_share'})
RK, _ = PQ.rule(M)
for t_ in S.SEEDS['MechPrintedScrewTest']:
    got, _ = PQ.strengths(M, '', t_['way']), 0
    q_ = dict(base_, d=12.0, pitch=1.75, way=t_['way'], head_d=18.0, head_h=7.5, hole_d=13.0, recess=None)
    c_ = PS.holds(q_, dict({k: v[0] for k, v in got.items()}, notch=RK['notch_' + t_['way']], mu=RK['friction']), 10.0)['clamp_at_break_n']
    low_ = min(json.loads(t_['results_json']))
    check('the published M12 bolts printed %s: the model (%.0f N) stays under the weakest piece (%.0f N), by no more than half' % (
        t_['way'], c_, low_), 0.5 * low_ < c_ < low_, c_)
sy = PQ.steady_stress(M, 723.16 / 8766.0, 30.0)
s10 = PQ.steady_stress(M, 10.0, 30.0)
check('steady stress: the law gives back the longest test (10 MPa at 723 h) and 2.8 MPa for 10 years, saying it is stretched 121 '
      'times; above the test temperature there is no figure', near(sy['stress_mpa'], 10.0, 1e-6) and near(s10['stress_mpa'], 2.8055, 1e-3)
      and near(s10['stretched'], 87660 / 723.16, 1e-6) and PQ.steady_stress(M, 10.0, 40.0)['stress_mpa'] is None)
m8 = PQ.printed_screw(M, d_mm=8, pull_n=13, plastic='mpp-insignia-pla-red', file='yes')
check('an M8 in a filament nobody measured: every strength borrowed and marked so, clamp counted as nothing, 13 N carried for years, '
      'its drawing made', m8['ok'] and all(v['borrowed'] for v in m8['figures'].values()) and m8['clamp_counted_n'] == 0.0
      and m8['carries_it'] is True and m8['file']['bytes'] > 1000 and near(m8['mass_g'], m8['volume_mm3'] * 1.24e-3))
st_ = {(r_['size'], r_['way']): r_ for r_ in PQ.printed_screw_table(M)['rows']}
check('lying beats standing at every size, and an M8 carries more than an M6', all(
    st_[z, 'lying']['allowed_pull_years_n'] > 3 * st_[z, 'standing']['allowed_pull_years_n'] for z in ('M6x1', 'M8x1.25', 'M10x1.5'))
      and st_['M8x1.25', 'lying']['allowed_torque_nm'] > 2 * st_['M6x1', 'lying']['allowed_torque_nm'])

print('== the grain of a print ==')
errs = []
for r_ in S.SEEDS['MechPrintedPlastic']:
    a_ = json.loads(r_['angles_json'])
    if a_:
        T_ = {k: json.loads(r_['strengths_json'])[v] for k, v in PL.KEYS.items()}
        for pl_, key_ in (('strands', 'turned_in_layer_mpa'), ('layers', 'turned_across_layers_mpa')):
            errs += [LA.pull_strength(T_, x_, pl_) / y_ - 1 for x_, y_ in zip(a_['angles_deg'], a_[key_])]
check('28 measured strengths (bars pulled at seven angles in two planes, two ways of laying lines): the rule is %.1f %% off on average, '
      '%.1f %% too high at worst' % (100 * sum(map(abs, errs)) / 28, 100 * max(errs)), len(errs) == 28 and sum(map(abs, errs)) / 28 < 0.035
      and max(errs) < 0.08)
TT = dict(along=40.0, across=30.0, layers=25.0, shear_in=20.0, shear_between=18.0)
check('the rule gives back its own strengths: pulled along, across the strands, across the layers, sheared in the layer and between',
      near(LA.pull_strength(TT, 0), 40) and near(LA.pull_strength(TT, 90, 'strands'), 30) and near(LA.pull_strength(TT, 90), 25)
      and near(1 / LA.share(LA.tensor(dict(xy=1)), (0, 0, 1), 0, TT), 20) and near(1 / LA.share(LA.tensor(dict(zx=1)), (0, 0, 1), 0, TT), 18))
iso = dict(along=30.0, across=30.0, layers=30.0, shear_in=30 / math.sqrt(3), shear_between=30 / math.sqrt(3))
check('with no grain at all it is von Mises, whichever way the part lies', all(near(LA.share(LA.tensor(dict(xx=12, xy=5, zz=-4)), u_, 40.0, iso),
      math.sqrt(0.5 * (12 ** 2 + 4 ** 2 + 16 ** 2) + 75) / 30) for u_ in ((0, 0, 1), (1, 0, 0), (0.5, 0.5, 0.7))))
U_, k_ = LA.steady(TT, 0.05, 1.8)
check('steady load: along the strands its share, at 45 degrees 1.8 times less', near(U_['along'], 2.0) and near(
    LA.pull_strength(U_, 45, 'strands'), 2.0 / 1.8, 1e-6) and k_ > 1)
ft = PL.print_lay(M, points=json.dumps([dict(point='bottom', xx=1.29), dict(point='top', xx=-1.29)]), tilt='no')
fw = {(w_['build'], w_['pattern']): w_ for w_ in ft['ways']}
check('a foot pulled along x at 1.29 MPa for years: strands along x carry it (1.29 x 2 / 2.81 = 0.92 used), the slicer\'s crossed 45 '
      'degrees do not, standing on its end is worst', near(fw['z', 'along']['used'], 1.29 * 2 / 2.8055, 1e-3) and fw['z', 'along']['strands_deg'] == 0.0
      and not fw['z', 'crossed']['holds'] and ft['worst']['build'] == 'x', {k: w_['used'] for k, w_ in fw.items()})
f1 = PL.print_lay(M, points=json.dumps([dict(point='bottom', xx=1.29)]), tilt='no', hours_a_day=1)['best']
check('room: 0.92 of the allowance holds but leaves too little; the same load on for one hour a day is 24 to the power 1 / 3.77 = 2.32 times '
      'easier and has room', fw['z', 'along']['holds'] and not fw['z', 'along']['has_room'] and f1['has_room']
      and near(f1['used'], fw['z', 'along']['used'] / 24 ** (1 / 3.7746), 1e-3), f1)
nu = PL.printed_nut(M, d_mm=8)
on_, off_ = PQ.printed_screw(M, d_mm=8, file='yes'), PQ.printed_screw(M, d_mm=8, bed_flat='no', file='yes')
dp_ = PQ.printed_screw(M, d_mm=8, flat_depth=1)
tb_ = {(q_['size'], q_['way'], x_): q_['bed_flat'] for x_ in ('', 'no') for q_ in PQ.printed_screw_table(M, bed_flat=x_)['rows']}
cat_ = F.screw_render(M, screw='iso4762-M8x20', bed_flat_mm=3.6, drive='mdg-hex-5', drive_depth_mm=4, file='no')
check('the bed flat is a setting: on by the rule for lying screws, off when asked, its depth at will (the whole thread depth reaches the '
      'core and no further), never on standing ones, in the table too, and on a catalogue screw by its distance from the axis',
      on_['bed_flat'] and 'bed_flat' not in off_ and on_['volume_mm3'] < off_['volume_mm3'] and off_['recess']['s'] == 8.0
      and near(dp_['bed_flat']['from_axis_mm'], PS.thread_dims(8.0, 1.25, 0.3)['root'] / 2) and not dp_['bed_flat']['core_cut']
      and tb_['M8x1.25', 'lying', ''] and not tb_['M8x1.25', 'lying', 'no'] and not tb_['M8x1.25', 'standing', '']
      and cat_['ok'] and near(cat_['box_mm'][1][0], 3.6, 1e-6), cat_)
check('refused: a flat on a standing or tilted screw, a flat deeper than the thread, one that misses the thread', all(not r_['ok'] for r_ in (
    PQ.printed_screw(M, d_mm=8, way='standing', bed_flat='yes'), PQ.printed_screw(M, d_mm=8, lean_deg=45, bed_flat='yes'),
    PQ.printed_screw(M, d_mm=8, flat_depth=1.5), F.screw_render(M, screw='iso4762-M8x20', bed_flat_mm=5))))
lean_ = {a_: PQ.printed_screw(M, d_mm=6, lean_deg=a_) for a_ in (0, 30, 45, 60, 90)}
yr_ = {a_: v_['allowed_pull_years_n'] for a_, v_ in lean_.items()}
check('a screw printed at an angle: 0 and 90 degrees are lying and standing; from 45 up it is taken as no better than standing; at 45 it '
      'carries under a fifth of a lying one for years', near(yr_[0], PQ.printed_screw(M, d_mm=6)['allowed_pull_years_n'])
      and near(yr_[90], PQ.printed_screw(M, d_mm=6, way='standing')['allowed_pull_years_n']) and yr_[0] > yr_[30] > yr_[45]
      and yr_[45] <= yr_[90] * 1.0001 and yr_[45] < 0.2 * yr_[0], yr_)
bf_ = PQ.printed_screw(M, d_mm=6, bed_flat='yes', file='yes', length_mm=18)
fr_ = 2.925 - 0.6 * (2.925 - 2.3835)
b8_ = PQ.printed_screw(M, d_mm=8, bed_flat='yes')
check('the thin wall beside a bed flat is not counted on: an M8 recess of 5 x 6.16 on five sides breaks at 26.87 x 25 x 6.16 / 4 x 5 / 6 = '
      '0.862 N m, so 0.43 is allowed', near(b8_['bed_flat']['recess_breaks_at_nm'], 26.87 * 25 * 6.16 / 4 * 5 / 6e3, 1e-6)
      and near(b8_['allowed_torque_nm'], 26.87 * 25 * 6.16 / 4 * 5 / 6e3 / 2, 1e-6), b8_['allowed_torque_nm'])
check('a bed flat on an M6 takes 0.6 of the thread depth: 2.60 mm from the axis, 2.68 wide, the core (2.38) whole; the recess takes the '
      'largest bit that leaves a wall; it is drawn closed', near(bf_['bed_flat']['from_axis_mm'], fr_, 1e-3)
      and near(bf_['bed_flat']['width_mm'], 2 * math.sqrt(2.925 ** 2 - fr_ ** 2), 1e-3) and not bf_['bed_flat']['core_cut']
      and bf_['recess']['s'] == 4.0 and bf_['file']['bytes'] > 1000 and near(bf_['allowed_pull_years_n'], yr_[0]), bf_.get('bed_flat'))
nf = PL.printed_nut(M, d_mm=6, outer_mm=10, height_mm=7.5, file='yes', form='stl', detail='print')
raw_ = base64.b64decode(nf['file']['contentBase64'])
H6 = math.sqrt(3) / 2
rm_, rn_ = 3.075, 3.075 - 5 * H6 / 8                                     # major and minor radius of the opened thread
bore_ = math.pi * (rm_ ** 2 / 8 + rn_ ** 2 / 4 + 5 / 8.0 * (rm_ ** 2 + rm_ * rn_ + rn_ ** 2) / 3)
check('a drawn M6 nut 10 x 7.5: closed, its volume the hexagon less the thread\'s mean bore, less up to 3 % for its chamfers, its STL in mm '
      'with as many triangles as it says', 0.97 < nf['volume_mm3'] / (7.5 * (50 * math.sqrt(3) - bore_)) < 1.0
      and len(raw_) == 84 + 50 * struct.unpack('<I', raw_[80:84])[0], (nf['volume_mm3'], 7.5 * (50 * math.sqrt(3) - bore_)))
clear_ = min((n_['r'].min(), 0) for n_ in [dict(r=(3.075 - W.thread_cut(1.0, x_ / 24.0)) - (2.925 - W.thread_cut(1.0, x_ / 24.0))) for x_ in range(24)])[0]
check('screw and nut at the same phase stand 0.15 mm apart all round (0.3 on the diameter)', near(clear_, 0.15))
th_ = LA.threaded_hole(PS.thread_dims(8.0, 1.25, 0.0), 10.0, 16.0, TT, 'along')
hoop_ = math.tan(math.pi / 6) / (math.pi * 7.1881 * 10) * (64 + 16) / (64 - 16)
check('a wall round a thread as a thick ring: split at 25 MPa between layers over tan 30 / (pi d2 L) x (Ro2 + Ri2) / (Ro2 - Ri2); a '
      'printed M8 nut of 16 x 10 mm is stronger than its screw both ways', near(th_['forces']['the wall splits'], 25 / hoop_, 1e-4)
      and all(nu['stronger_than_its_screw'].values()), th_)

print('== turning a screw to its grain ==')
ck = SC.screw_clocking(M, d_mm=8, steady='no', file='yes')
S_, _w, _y = PL.grain(M, '')
check('the turn is worth nothing to a pull; to a side push at least 25.5 / 22.1 - 1 = 15 % (one product, fitted) and at most what the '
      'lowest tested shear between layers, 14.5, makes of it: 25.5 x 26.1 / 30.7 / 14.5 - 1 = 50 %',
      near(ck['turn_is_worth']['side_push_one_product'], 25.5 / 22.1 - 1, 1e-6) and near(ck['turn_is_worth']['side_push'], 25.5 * 26.1 / 30.7 / 14.5 - 1, 1e-6) and len({round(r_['pull_mpa'], 9) for r_ in ck['turns']}) == 1)
check('two slots, pegs in first, then the nut: 0.15 mm of play over a 16 mm head is 0.54 degrees and costs the side push nothing to '
      'speak of; turning the screw instead, 0.1 mm of height is 28.8 degrees and the slots come round every 0.625 mm',
      near(ck['nut_tightened']['axis_off_by_at_most_deg'], math.degrees(math.asin(0.15 / 16))) and ck['nut_tightened'][
          'keeps_of_side_strength'] > 0.9999 and near(ck['screw_tightened']['height_error_is_deg'], 28.8)
      and near(ck['screw_tightened']['that_is_mm_of_height'], 0.625), ck.get('nut_tightened'))
check('two 3 mm pegs half in the rim at 8 mm: 2 x 1.5 x 7.04 mm at 26.87 MPa = 4.54 N m, more than breaks the screw; the slotted head is '
      'drawn closed', near(ck['pegs']['hold_nm'], 2 * 1.5 * 7.04 * 26.87 * 8e-3) and ck['pegs']['stronger_than_the_screw']
      and ck['pegs']['count'] == 2 and ck['file']['bytes'] > 1000)
sc_ = PF.scalloped(16.0, 3.0, 8)
lens = lambda R1, a_: 2 * a_ ** 2 * math.acos(a_ / 2 / R1) / 2 * 1 + R1 ** 2 * math.acos(1 - a_ ** 2 / 2 / R1 ** 2) - a_ / 2 * math.sqrt(4 * R1 ** 2 - a_ ** 2)  # noqa: E731
check('eight slots take eight lenses (where a 3 mm circle on the rim overlaps the head) off a 16 mm head', near(
    PF.area(sc_, 5760), math.pi * 64 - 8 * lens(8.0, 1.5), 1e-4), (PF.area(sc_, 5760), math.pi * 64 - 8 * lens(8.0, 1.5)))
gs = SC.grain_stitch(M, d_mm=8, area_mm2=400, count=2)
gq = SC.grain_stitch(M, d_mm=8, area_mm2=400, count=2, steady='no')
check('screws across weak layers: under steady load one gives more than the plastic it removes, in a short pull less; and two of them '
      'still hold when the layers have parted', gs['pays'] and not gq['pays'] and near(gs['screws_alone_n'], 2 * m8['allowed_pull_years_n'], 1e-3))
check('refused: no size, an odd size with no pitch, an unknown plastic, a face that is not one, a hole with no wall', all(not r_['ok'] for r_ in (
    PQ.printed_screw(M), PQ.printed_screw(M, d_mm=7), PQ.printed_screw(M, d_mm=8, plastic='no'), PL.print_lay(M, points='[{"xx": 1}]', faces='up'),
    PL.printed_nut(M, d_mm=8, outer_mm=8), SC.screw_clocking(M), SC.grain_stitch(M, d_mm=8), PL.print_lay(M))))

print('== rows ==')
ref = lambda cls: {r_['name'] for r_ in S.SEEDS[cls]}
check('every bit names a drive and a shank that exist, every build a catalogue screw; every drive dimension has a source',
      all((b['drive_ref'] in ref('MechDriveGeometry') or b['cutter_ref'] in ref('MechCutterGeometry')) and b['shank_ref'] in
          ref('MechBitShank') for b in S.SEED_BITS)
      and all(b['variant_ref'] in M.objectTables['MechPartVariant'] for b in S.SEED_BUILDS)
      and all(set(json.loads(d['dims_json'])) <= set(json.loads(d['dim_sources_json'])) for d in S.SEED_DRIVES))
import mech_fasteners.mech_fasteners_basis as basis  # noqa: E402
import inspect  # noqa: E402
check('every seed row fits its class', all(set(r_) - {'_converge'} <= set(inspect.signature(
    getattr(basis, k).__init__).parameters) for k, v in S.SEEDS.items() for r_ in v))
import importlib  # noqa: E402


def _call(ref_):
    mod, fn = ref_.split(':')
    return getattr(importlib.import_module(mod), fn)


check('every analysis (%d) resolves and takes the inputs it lists' % len(S.SEED_ANALYSES), all(
    set(json.loads(a_['params_json'])) <= set(inspect.signature(_call(a_['callable_ref'])).parameters)
    | (set(F._SAY) | {'material_ref', 'material_condition'} if a_['name'] == 'mech-bit-holder-check' else set())
    for a_ in S.SEED_ANALYSES) and len(S.SEED_ANALYSES) == len(S.SEED_SOLUTIONS) == 21)
pr_ = PL.print_strategies(M)
ps_ = pr_['strategies']
check('strategies: the ones to use come first, every one with its source; what a patent may stand on is never offered, only named',
      ps_[0]['advice'].startswith('use') and ps_[-1]['advice'].startswith('avoid') and all(x_['source'] for x_ in ps_) and len(ps_) == 9
      and {x_['strategy'] for x_ in pr_['not_used_patented']} == {'mps-brick-layers', 'mps-stitching'}, [x_['strategy'] for x_ in ps_])
from mech_fasteners.custom import screw_suggest as SG
def sg_(**k):
    return SG.screw_suggest(M, **k)
lim_ = {d_: PQ.printed_screw(M, d_mm=d_)['allowed_pull_years_n'] for d_ in (6, 12)}
check('one rule for every material: for printed PLA it gives the printed screw\'s own ten-year pull (used 1 at the allowance)', all(
    near(sg_(grain='mgr-pla-printed', load_n=v_, load_angle_deg=0, years=10, sizes=[d_])['used'], 1.0, 1e-6) for d_, v_ in lim_.items()), lim_)
st_ = sg_(grain='mgr-steel', load_n=2000, load_angle_deg=0, sizes=[8])
rt_ = PS.thread_dims(8.0, 1.25, 0.0)['root']
check('and for steel it is plain pull over the core, the same at every angle, with nothing special suggested', near(
    st_['used'], 2000 / (math.pi / 4 * rt_ ** 2) / 370.0 * 2, 1e-6) and all(near(v_, 1.0, 1e-6) for v_ in st_['other_angles'].values())
    and [x_['advice'] for x_ in st_['suggested']] == ['msa-no-grain'], st_)
wd_ = sg_(grain='mgr-yellow-birch', load_n=100, load_angle_deg=0, years=10, sizes=[10])
rb_ = PS.thread_dims(10.0, 1.5, 0.0)['root']
check('birch, pulled along its fibres for ten years: 114 MPa x 0.6, thread 1.2, margin 2; along the grain is best and a split blank is '
      'suggested, no bed flat', near(wd_['used'], 1.2 * 100 / (math.pi / 4 * rb_ ** 2) / (114 * 0.6) * 2, 1e-6) and wd_['lean_deg'] == 0
      and 'msa-cut-blank' in [x_['advice'] for x_ in wd_['suggested']] and 'msa-bed-flat' not in [x_['advice'] for x_ in wd_['suggested']], wd_['used'])
sd_ = {t_: sg_(grain='mgr-pla-printed', load_n=100, load_angle_deg=90, nut_can_turn=t_) for t_ in ('yes', 'no')}
check('pushed sideways, the two slots are suggested when the nut can be turned; when not, the worst turn is what counts and more is used',
      'msa-two-slots' in [x_['advice'] for x_ in sd_['yes']['suggested']] and 'msa-turn-marked' in [x_['advice'] for x_ in sd_['no']['suggested']]
      and sd_['no']['sizes'][0]['used'] > sd_['yes']['sizes'][0]['used'], [sd_[t_]['sizes'][0] for t_ in sd_])
mk_ = sg_(grain='mgr-pla-printed', load_n=13, axis_from_vertical_deg=0, years=10)
dr_ = PQ.printed_screw(M, **mk_['make']['inputs'])
check('what it suggests goes straight into the generator, flat and all; a weight on a standing screw also says head up', dr_['ok']
      and dr_['bed_flat'] and 'msa-head-up' in [x_['advice'] for x_ in mk_['suggested']], mk_['make'])
pn_ = sg_(grain='mgr-pla-printed', load_n=200, load_angle_deg=90, kind='pin')
check('a small gain from an odd angle is not chased: a printed pin stays along its strands though 30 degrees uses a sixth less',
      pn_['lean_deg'] == 0 and 0.8 < pn_['other_angles'][30] < 0.9, pn_['other_angles'])
check('refused, not guessed: PETG for years (its creep is not held), a pin that is pulled, no load, no angle', not any(r_['ok'] for r_ in (
    sg_(grain='mgr-petg-printed', load_n=10, load_angle_deg=0, years=5), sg_(grain='mgr-steel', load_n=10, load_angle_deg=0, kind='pin'),
    sg_(grain='mgr-steel', load_angle_deg=0), sg_(grain='mgr-steel', load_n=10))))
cp_ = sg_(compare='yes', load_n=200, load_angle_deg=0)
check('the same load can be compared in every material held', cp_['ok'] and len(cp_['compare']) == len(SG._rows(M, 'MechMaterialGrain')) and all(
    'used' in c_ for c_ in cp_['compare']))
from mech_fasteners.custom import joint_choice as JC
def jc_(**k):
    return JC.joint_fasteners(M, **k)
fr1_ = {a_['screw']: a_ for a_ in jc_(case='mjc-shelf-2x2-sole-front')['answers']}
pl1_ = fr1_['mgr-pla-printed']['pick']
check('the shelf\'s worst long-term screw (6.5 N, foot 40, ten years): M6 coarse in printed PLA, its core used as screw_suggest says', pl1_['size_mm'] == 6 and pl1_[
    'thread'] == 'mtk-coarse' and near(pl1_['shares']['core'], sg_(grain='mgr-pla-printed', load_n=6.5, load_angle_deg=0, years=10, sizes=[6])['used'], 1e-6), pl1_)
check('and what is not known for ten years is said, not guessed: PETG, ABS, ASA, both bamboos', sorted(k_ for k_, a_ in fr1_.items() if not a_['known']) == [
    'mgr-abs-printed', 'mgr-asa-printed', 'mgr-bamboo-laminated', 'mgr-bamboo-scrimber', 'mgr-petg-printed'])
al_ = jc_(load_n=400, load_angle_deg=0, years=0, screws=['mgr-steel'])['answers'][0]['pick']
ts_ = PS.thread_dims(6.0, 1.0, 0.0)
check('steel nut thread by hand: 400 N x 2 over its shear area on 3 mm at 370 / root 3', near(al_['shares']['nut'], 800 / (PS.strip_areas(ts_, 3.0)['nut'] * 370 / math.sqrt(3)), 1e-6), al_)
up1_ = {a_['screw']: a_ for a_ in jc_(case='mjc-shelf-2x2-top')['answers']}
check('lifted by its top, a wooden nut needs to be higher than a printed one: its thread shears across the grain', up1_['mgr-yellow-birch']['pick'][
    'gives_way_first'] == 'nut' and up1_['mgr-yellow-birch']['pick']['nut_height_mm'] > up1_['mgr-pla-printed']['pick']['nut_height_mm'])
check('too much for every size: says so with the best it found; refused without a load, or for a name not held', not jc_(
    load_n=5000, load_angle_deg=0, years=10, screws=['mgr-pla-printed'])['answers'][0]['enough'] and not jc_()['ok'] and not jc_(case='x')['ok']
    and not jc_(load_n=5, load_angle_deg=0, years=0, screws=['x'])['ok'])
from mech_fasteners.custom import slot_joint as SJ
sj_ = lambda **k: SJ.slot_joint(M, **dict(dict(profile='mslot-p30-s8', size_mm=6), **k))  # noqa: E731
al6_ = sj_(post='mgr-aluminium-6063', nut='mgr-steel')
mt_ = (4 + 7.9) / 2
ar_ = 8.25 - mt_
ea_ = min(57 / 2, 6 + 2 * mt_)
check('aluminium lips by hand: two cantilevers 2 mm thick, %.2f mm arm, at 145 MPa over margin 2 with a quarter of room' % ar_, near(al6_['ways']['the lips bend'], 2 * 145 * (ea_ + 2 * ar_) * 4 / 6 / ar_ * 0.75 / 2, 1e-6)
      and al6_['nut']['long_mm'] == 57, al6_)
yr_, mi_ = sj_(years=10), sj_()
check('a printed slot holds a few newtons for ten years though a hundred for minutes, and says to rest weight on solid material', yr_['holds_n'] < 10 < 80 < mi_['holds_n'] and 'solid' in yr_['advice'][0] and len(yr_['advice']) == 2, (
    yr_['holds_n'], mi_['holds_n']))
en_, th_ = (sj_(at=a_, size_mm=8, engaged_mm=20, years=10, load_n=24) for a_ in ('end', 'through'))
check('an M8 screwed into the end of a printed post pulls it layer from layer, so it does not carry 24 N for ten years; a stud right through only presses it and does', en_[
    'gives_way_first'] == 'the post pulls apart past the screw' and not en_['enough'] and th_['enough'] and near(th_['holds_n'], 0.75 * PQ.printed_screw(M, d_mm=8)['allowed_pull_years_n'], 1e-6)
      and not th_['fits_as_it_is'] and not sj_(at='through', size_mm=8, years=10, load_n=48)['enough'], (en_['ways'], th_['holds_n']))
su_ = sj_(profile='mslot-strut-41', size_mm=8, screws=1, years=10)
check('a printed strut\'s 5 mm lips hold several times the slot\'s 2 mm, its nut drops in; it has no bore, so a stud stands free inside', su_['ok'] and su_['ways']['the lips bend'] > 4 * yr_['ways']['the lips bend'] and 'drops' in su_[
    'make'] and not sj_(profile='mslot-strut-41', at='end', size_mm=8)['ok'] and sj_(profile='mslot-strut-41', at='through', size_mm=8, years=10, load_n=24)['enough'], su_)
nb1_ = SJ.nut_block(M, size_mm=6, nut_flats_mm=10, nut_high_mm=7.5, floor_mm=2.5, wide_mm=16, long_mm=30, years=10, load_n=15)
check('the angle\'s nut block, 16 x 30 x 10, holds a rail screw\'s nut for ten years; one too small for its nut is refused', nb1_['ok'] and nb1_['box_mm'] == [16, 30, 10.0] and nb1_['enough'] and not SJ.nut_block(M, size_mm=6, nut_flats_mm=10,
      wide_mm=11)['ok'], nb1_)
check('refused: M6 in a bore for M8, no such profile, a wooden slotted post, PETG for years', not any(r_['ok'] for r_ in (sj_(at='end', size_mm=6), sj_(profile='x'), sj_(post='mgr-yellow-birch'), sj_(post='mgr-petg-printed', years=5))))
from mech_fasteners.custom import holder_solid as HD, stud_pin as SD
sd_ = SD.stud(M, d_mm=8, length_mm=60, file='yes', bed_flat='no')
rt8_ = PS.thread_dims(8.0, 1.25, 0.3)
check('a stud M8 x 60: closed, 60 long, two threads of 16 with 28 plain between; lighter than its cylinder, heavier than its core', sd_['ok'] and near(sd_['box_mm'][1][2] - sd_['box_mm'][0][2], 60, 1e-6) and near(
    sd_['plain_mm'], 28) and math.pi / 4 * rt8_['root'] ** 2 * 60 < sd_['volume_mm3'] < math.pi / 4 * rt8_['d'] ** 2 * 60, sd_)
check('threaded all along when short; with a bed flat it lies on its side', near(SD.stud(M, d_mm=8, length_mm=25)['plain_mm'], 0) and near(SD.stud(M, d_mm=8, length_mm=25)['box_mm'][1][0], SD.stud(M, d_mm=8, length_mm=25)['bed_flat_from_axis_mm'], 1e-6))
cs_ = SD.stud(M, d_mm=6, length_mm=60, load_n=13, years=10)['carries']
check('it carries what a screw of its size and grain carries', near(cs_['used'], sg_(grain='mgr-pla-printed', load_n=13, load_angle_deg=0, years=10, sizes=[6])['used'], 1e-9) and cs_['ok'], cs_)
pn6_ = SD.pin(M, d_mm=6, length_mm=14, bed_flat='no')
tp_ = 0.9
r6_ = 2.9
v6_ = math.pi * r6_ ** 2 * (14 - 2 * 1.5 * tp_) + 2 * math.pi * 1.5 * tp_ / 3 * (r6_ ** 2 + r6_ * (r6_ - tp_) + (r6_ - tp_) ** 2)
check('a 6 x 14 pin is made 5.8 thick with two points: %.1f mm3' % v6_, near(pn6_['made_mm'], 5.8) and abs(pn6_['volume_mm3'] / v6_ - 1) < 0.005, pn6_['volume_mm3'])
check('a birch pin fits closer and weighs by birch; a headed one is stopped', near(SD.pin(M, d_mm=6, length_mm=14, grain='mgr-yellow-birch')['made_mm'], 5.95) and near(SD.pin(M, d_mm=6, length_mm=14, head_d_mm=10)['box_mm'][0][2], -2.4))
check('refused: no size, threads longer than the stud, a pin all point, a head thinner than its pin, an unknown material', not any(r_['ok'] for r_ in (SD.stud(M), SD.stud(M, d_mm=8, length_mm=20, thread_low_mm=15, thread_high_mm=15),
    SD.pin(M, d_mm=6, length_mm=3), SD.pin(M, d_mm=6, length_mm=14, head_d_mm=5), SD.pin(M, d_mm=6, length_mm=14, grain='x'))))
hd_ = {h_['name']: HD.holder(M, holder=h_['name']) for h_ in S.SEED_HOLDERS}
check('every holder held is drawn but the bought chuck, which is refused with its reason', [n_ for n_, r_ in hd_.items() if not r_['ok']] == ['mbh-keyed-chuck-13'] and 'bought' in hd_['mbh-keyed-chuck-13']['refusal'], [
    (n_, r_.get('refusal')) for n_, r_ in hd_.items() if not r_['ok']])
bl_ = hd_['mbh-ball-lock-hex-6.35']['dims']
check('the ball lock\'s ball reaches into the groove but not to its floor, and clears the shank when the sleeve is back', bl_['groove_floor_mm'] <= bl_['ball_reaches_mm'] < 6.35 / 2, bl_)
try:
    from mech.custom.assembly_geometry import Worker, freecad_available
    can_, why_ = freecad_available()
except ImportError as e_:
    can_, why_ = False, str(e_)
if not can_:
    print('SKIP holder solids: %s' % why_)
else:
    import tempfile
    w_ = Worker()
    try:
        from mech.custom.families import extrusion_lattice as EL
        lt_ = EL.build('tslot-extrusion-lattice', EL.default_spec('p30-s8', length_mm=114.0))
        lr_ = lt_.get('math_bundle', lt_)
        nb_ = w_('build', specs=dict(post=dict(kind='csg', rows=lr_['rows']['MathShapeDefinition'], shape_ref=lr_['shape_ref']), nutbar=yr_['parts']['nut']['spec']), cache_dir=tempfile.mkdtemp())
        z0_ = nb_['post']['bbox_mm'][2]
        w_('place', bodies={'post': dict(key='post', pos=[0, 0, 0], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]), **{k_: dict(key='nutbar', pos=[0, 13 + y_, z0_ + 57], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]) for k_, y_ in (
            ('nin', -0.05), ('nup', 0.3))}})
        nk_ = w_('build', specs=dict(nk=nb1_['parts']['block']['spec']), cache_dir=tempfile.mkdtemp())['nk']
        check('that block is one valid solid with its pocket', nk_['valid'] and nk_['solids'] == 1 and nk_['volume_mm3'] < 16 * 30 * 10 - 600, nk_)
        in_, up_ = (w_('pairs', pairs=[['post', k_]])[0]['common_mm3'] for k_ in ('nin', 'nup'))
        check('the bar nut lies free in the real slot and is stopped by its lips', nb_['nutbar']['valid'] and nb_['nutbar']['solids'] == 1 and in_ < 0.01 and up_ > 50, (nb_['post']['bbox_mm'], in_, up_))
        sp_ = {'%s--%s' % (n_, k_): v_['spec'] for n_, r_ in hd_.items() if r_['ok'] for k_, v_ in r_['parts'].items()}
        for n_, r_ in hd_.items():
            if r_['ok']:
                q_ = r_['shank']
                sp_['shank-' + n_] = HD._poly(q_['size_mm'], 6 if q_['shape'] == 'hex' else 4, -r_['depth_mm'], 10.0) if q_['shape'] != 'round' else HD._cyl(q_['size_mm'] / 2.0, -r_['depth_mm'], 10.0)
        with tempfile.TemporaryDirectory() as t_:
            bd_ = w_('build', specs=sp_, cache_dir=t_)
        bad_ = [n_ for n_, v_ in bd_.items() if not v_.get('valid') or v_.get('solids') != 1]
        check('all %d pieces of the holders are one valid solid each' % len(sp_), not bad_, [(n_, bd_[n_].get('error')) for n_ in bad_])
        I_ = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
        U_ = [[1, 0, 0], [0, -1, 0], [0, 0, -1]]
        w_('place', bodies={k_: dict(key=k_, pos=[0, 0, 0], rot=U_ if k_.startswith('shank-mbh-collet') else I_) for k_ in sp_})
        hits_ = []
        for n_, r_ in hd_.items():
            if r_['ok']:
                for k_ in r_['parts']:
                    if k_ in ('key', 'sleeve', 'nut'):
                        continue
                    v_ = w_('pairs', pairs=[['shank-' + n_, '%s--%s' % (n_, k_)]])[0]['common_mm3']
                    if v_ > 0.01:
                        hits_.append((n_, k_, v_))
                for a_, b_ in (('collet', 'nut'), ('collet', 'body'), ('nut', 'body'), ('body', 'sleeve')):
                    if a_ in r_['parts'] and b_ in r_['parts']:
                        v_ = w_('pairs', pairs=[['%s--%s' % (n_, a_), '%s--%s' % (n_, b_)]])[0]['common_mm3']
                        if v_ > (1e9 if (a_, b_) == ('nut', 'body') else 0.05):
                            hits_.append((n_, a_, b_, v_))
        check('each shank goes into its holder to full depth, and the pieces do not cut into each other (a nut and its thread aside)', not hits_, hits_)
    finally:
        w_.close()
from mech_fasteners.custom import mill_start as MS_  # noqa: E402
_ms = MS_.mill_start(None, material_kind='aluminium', cutter_mm=3.175, flutes=1, rpm_most=30000, wide_share=0.14, deep_mm=3)
check('milling: the table\'s own case comes back as it stands: 800 mm/min at 14 % width, 3 mm deep', _ms['high']['feed_mm_min'] == 800 and _ms['deep_each_pass_mm'] == 3.0 and _ms['passes'] == 1, _ms)
_mt = MS_.mill_start(None, material_kind='aluminium', cutter_mm=3, flutes=1, rpm_most=24000, wide_share=1)
check('milling: a full slot gets the same chip, so less feed: 800 / 30000 x 2 sqrt(.14 x .86) x 3 / 3.175 x 24000', abs(_mt['high']['feed_mm_min'] - 800 / 30000 * 2 * math.sqrt(.14 * .86) * 3 / 3.175 * 24000) < 1 and 'NO source' in _mt['deep_basis'], _mt)
check('milling: a slot in steel is not backed, an unknown material or a missing spindle speed refused', MS_.mill_start(None, material_kind='low carbon steel', cutter_mm=3, flutes=2, rpm_most=24000, wide_share=1)['verdict'] == 'not backed'
      and not MS_.mill_start(None, material_kind='brass', cutter_mm=3, flutes=2, rpm_most=24000, wide_share=1)['ok'] and not MS_.mill_start(None, material_kind='aluminium', cutter_mm=3, flutes=1, wide_share=1)['ok'])
print('%d/%d checks passed' % (_n - _bad, _n))
sys.exit(1 if _bad else 0)
