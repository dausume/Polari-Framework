"""
@module robot_grippers.robot_grippers_selftest

The rows, what can be swapped where, and outfitting a bench. Run from polari-framework/: PYTHONPATH=.:modules python3 -m robot_grippers.robot_grippers_selftest
"""
import json
import sys
from types import SimpleNamespace as N

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from robot_grippers.custom import gripper_checks as C
from robot_grippers.custom import gripper_fingers as F
from robot_grippers.custom.example_parts import ARM, SHELF
from robot_grippers.robot_grippers_basis import ArmHandSeat, GripperHand
from robot_grippers.robot_grippers_seed import SEED_ARM_HAND_SEATS, SEED_GRIPPER_ANALYSES, SEED_GRIPPER_FINGERS, SEED_GRIPPER_HANDS

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(make):
    try:
        make()
    except ValueError:
        return True
    return False


FINGER = dict(finger_mount='', mass_kg=None)
HAND = dict(force_n=None, opens_mm=None, holds_without_power='no', finger_mount='', fixed_finger_ref='', coupling='', mass_kg=None)
SEAT = dict(hand_ref='', coupling='', why_fixed='')
m = N(objectTables={'GripperFinger': {i: N(**dict(FINGER, **r)) for i, r in enumerate(SEED_GRIPPER_FINGERS)}, 'GripperHand': {i: N(**dict(HAND, **r)) for i, r in enumerate(SEED_GRIPPER_HANDS)}, 'ArmHandSeat': {i: N(**dict(SEAT, **r)) for i, r in enumerate(SEED_ARM_HAND_SEATS)}})
names = [{r['name'] for r in v} for v in (SEED_GRIPPER_FINGERS, SEED_GRIPPER_HANDS, SEED_ARM_HAND_SEATS)]
check('no name twice; every finger row is a right one', [len(n) for n in names] == [len(SEED_GRIPPER_FINGERS), len(SEED_GRIPPER_HANDS), len(SEED_ARM_HAND_SEATS)] and all(F.finger(r['kind'], name=r['name'], **json.loads(r['params_json'])) for r in SEED_GRIPPER_FINGERS))
check('dedicated arms and fixed fingers name rows we have', {r['hand_ref'] for r in SEED_ARM_HAND_SEATS if r.get('hand_ref')} <= names[1] and {r['fixed_finger_ref'] for r in SEED_GRIPPER_HANDS if r.get('fixed_finger_ref')} <= names[0])
check('the analyses are found and only read', all(is_read_only(resolve_callable(r['callable_ref'])) for r in SEED_GRIPPER_ANALYSES))
check('a seat is dedicated or has a coupling, never both or neither, and a dedicated one says why', refused(lambda: ArmHandSeat(name='x')) and refused(lambda: ArmHandSeat(name='x', hand_ref='a', coupling='b', why_fixed='c')) and refused(lambda: ArmHandSeat(name='x', hand_ref='a')) and refused(lambda: GripperHand(name='x', drive_place='somewhere')))
S = {s['seat']: s for s in C.swaps(m)['seats']}
a, d, x = S['plan-a-gripper'], S['plan-a-suction'], S['six-joint-coupling']
check('PLAN A: fingers can be swapped, the hand cannot, and it says why', a['fingers_can_change'] and not a['hand_can_change'] and list(a['hands']) == ['own-motor-gripper'] and len(a['hands']['own-motor-gripper']) == len([r for r in SEED_GRIPPER_FINGERS if r['finger_mount']]) and 'bevel' in a['why_fixed'], a)
check('AN ARM GIVEN TO SUCTION: nothing can be swapped', not d['fingers_can_change'] and not d['hand_can_change'] and d['hands'] == {'suction-two-head': ['suction-two']}, d)
check('AN ARM WITH A COUPLING: whole hands, but not the one whose motor sits in another arm', x['hand_can_change'] and set(x['hands']) == {'gripper-in-hand', 'suction-one-head', 'suction-two-head', 'magnet-head'} and 'built for it' in str(x['why_not']['own-motor-gripper']), x)
check('a hand with a closed motor is never usable', all('openarm-maker-hand' not in s['hands'] and 'closed' in str(s['why_not']['openarm-maker-hand']) for s in S.values()))
h = C.parts_held(m, json.dumps(ARM), 'plan-a-gripper', 2.0)
check('plan A alone leaves the wide plates: ' + ', '.join(h['nobody']), h['ok'] and 'forearm_plate' in h['nobody'] and 'pin 6x16' not in h['nobody'], h['nobody'])
B = {k: C.bench(m, json.dumps(p), json.dumps(s), 2.0) for k, p, s in (
    ('one plan A', ARM, ['plan-a-gripper']), ('two plan A', ARM, ['plan-a-gripper'] * 2), ('plan A and suction', ARM, ['plan-a-gripper', 'plan-a-suction']), ('two plan A and suction', ARM, ['plan-a-gripper'] * 2 + ['plan-a-suction']),
    ('all: two plan A', ARM + SHELF, ['plan-a-gripper'] * 2), ('all: three plan A', ARM + SHELF, ['plan-a-gripper'] * 3), ('all: two and suction', ARM + SHELF, ['plan-a-gripper'] * 2 + ['plan-a-suction']))}
for k, b in B.items():
    print('     %-24s %s | %d parts without a change, %d after one (%d different), nobody: %s' % (k, ' + '.join(o['finger'] for o in b['outfits']), len(b['without_change']), len(b['after_a_change']), b['different_changes'], ', '.join(b['nobody']) or '-'))
check('every bench is answered, every part has exactly one place', all(b['ok'] and len(b['without_change']) + len(b['after_a_change']) + len(b['nobody']) == (len(ARM) if 'all' not in k else len(ARM + SHELF)) for k, b in B.items()))
check('A SECOND ARM SAVES CHANGES, A SUCTION ARM TAKES WHAT FINGERS CANNOT', len(B['two plan A']['without_change']) > len(B['one plan A']['without_change']) and len(B['plan A and suction']['nobody']) < len(B['two plan A']['nobody']))
check('the two arms get different fingers', len({o['finger'] for o in B['two plan A']['outfits']}) == 2)
check('wrong questions are answered with words', not C.bench(m, '[]', '["plan-a-gripper"]')['ok'] and not C.bench(m, json.dumps(ARM), '["nobody"]')['ok'] and not C.bench(m, json.dumps(ARM), '[]')['ok'])
w = N(**dict(vars(m.objectTables['ArmHandSeat'][0]), carries_kg='0.5'))
check('numbers that came back as words after a restart are read', C.bench(N(objectTables=dict(m.objectTables, ArmHandSeat={0: w})), json.dumps(ARM), '["plan-a-gripper"]')['without_change'] == B['one plan A']['without_change'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
