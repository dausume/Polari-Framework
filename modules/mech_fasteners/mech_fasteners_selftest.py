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
check('every seeded bit is drawn, closed, ends at z = 0, and has a mass and a file', all(
    b['ok'] and near(b['box_mm'][1][2], 0.0, 1e-9) and b['mass_g'] > 1 and b['file']['bytes'] > 1000 for b in bits.values()),
      {n: b.get('refusal') for n, b in bits.items()})
tq = F.bit_torque(M, bit='mbit-hex-3', materials=json.dumps([['tool-steel-s4', 'quenched-tempered-175C'], ['steel_carbon', ''],
                                                            ['tool-steel-s4', '']]))
a = tq['answers']
check('a 3 mm hexagon in steel of 2000 MPa: 0.217 x 7.794 x 3 x 2000 / sqrt 3 = 5.86 N m at first yield; in ordinary steel '
      '370 / 2000 of that; in S4 with no condition named: unknown',
      near(a[0]['first_yield_nm'], 0.217 * 9 * math.sqrt(3) / 2 * 3 * 2000 / math.sqrt(3) / 1000, 6e-3)
      and near(a[1]['first_yield_nm'] / a[0]['first_yield_nm'], 370 / 2000.0) and a[2]['first_yield_nm'] is None, a)
bare_shank = F.bit_params(NS(objectTables=dict(M.objectTables, MechBitShank={
    'x': NS(name='mbs-hex-6.35-ring-groove', across_flats_mm=6.35, groove_d_mm=None, chamfer_mm=0.0)})), 'mbit-hex-3', K)
check('a shank whose groove no source states is drawn without one and says so', bare_shank[3] is None
      and any('without its detent groove' in x for x in bare_shank[2]))

print('== bit in screw ==')
ok = F.drive_match(M, bit='mbit-hex-3', screw='iso4762-M4x10--steel_carbon', torque_nm=2.0)
by = {c['check']: c for c in ok['checks']}
check('3 mm key in an M4 socket of 3.06: 0.03 mm all round, turns acos(3 / 2 / cos 30 ... ) about 2 degrees, carries 2 N m '
      'with margin 2.9, harder than the screw', ok['fits'] and near(by['the tip goes in']['least_gap_mm'], 0.03, 1e-3)
      and 1.5 < by['the tip is held from turning']['play_deg'] < 2.5 and by['the bit carries the torque']['margin'] > 2.8, ok)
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
check('every value names its source; every contact figure carried over from 440C is marked prior and says so',
      all(v['source'] for v in vals) and all(v['is_prior'] and 'CARRIED OVER' in v['notes'] for v in vals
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

print('== rows ==')
ref = lambda cls: {r_['name'] for r_ in S.SEEDS[cls]}
check('every bit names a drive and a shank that exist, every build a catalogue screw; every drive dimension has a source',
      all(b['drive_ref'] in ref('MechDriveGeometry') and b['shank_ref'] in ref('MechBitShank') for b in S.SEED_BITS)
      and all(b['variant_ref'] in M.objectTables['MechPartVariant'] for b in S.SEED_BUILDS)
      and all(set(json.loads(d['dims_json'])) <= set(json.loads(d['dim_sources_json'])) for d in S.SEED_DRIVES))
import mech_fasteners.mech_fasteners_basis as basis  # noqa: E402
import inspect  # noqa: E402
check('every seed row fits its class', all(set(r_) - {'_converge'} <= set(inspect.signature(
    getattr(basis, k).__init__).parameters) for k, v in S.SEEDS.items() for r_ in v))
check('every analysis resolves and takes the inputs it lists', all(
    set(json.loads(a_['params_json'])) <= set(inspect.signature(getattr(F, a_['callable_ref'].split(':')[1])).parameters)
    for a_ in S.SEED_ANALYSES) and len(S.SEED_ANALYSES) == len(S.SEED_SOLUTIONS) == 4)
print('%d/%d checks passed' % (_n - _bad, _n))
sys.exit(1 if _bad else 0)
