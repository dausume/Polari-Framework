"""
@module robot_grippers.custom.gripper_checks

WHAT CAN BE SWAPPED WHERE, and what a set of arms can do with a parts list. Reads the rows, decides nothing else.

  swaps(seat)                     per arm: its hands; per hand its fingers; each either usable or with the reason why not. change 'fingers' | 'hand' | 'fixed'
  parts_held(parts, seat)         per part and arm: what holds it
  bench(parts, seats)             THE FORM FOR A SEARCH: one outfit (hand and fingers) for each arm so that most parts need no change; then per part the arm, its outfit, and for the rest the swap that helps or 'nobody'.
                                  Ties go to the better hold, then to the fewer different fingers
A change of hand costs more than a change of fingers; how long either takes is not known and not counted in seconds. Parts are those of gripper_fingers.hold.
"""
import itertools
import json

from polariNoCode.analysis_calls import read_only
from robot_grippers.custom import gripper_fingers as F


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values() if isinstance(t, dict) else t)


def _num(v):
    """rows may bring numbers back as words after a restart"""
    return None if v in (None, '', 'None') else float(v)


def _finger(row):
    return F.finger(row.kind, name=row.name, **json.loads(row.params_json or '{}'))


def _outfits(manager, seat):
    """-> [dict(seat, hand, finger (row), hand_row, change, why)] for every hand and finger there is; why '' = usable"""
    hands, fingers, out = _rows(manager, 'GripperHand'), _rows(manager, 'GripperFinger'), []
    for h in hands:
        why = ''
        if h.open_motor != 'yes':
            why = 'its motor is closed: kept to compare only'
        elif seat.hand_ref and h.name != seat.hand_ref:
            why = 'this arm is dedicated to %s: %s' % (seat.hand_ref, seat.why_fixed)
        elif seat.coupling and h.drive_place == 'in-arm':
            why = 'its motor sits in an arm built for it'
        elif seat.coupling and h.coupling != seat.coupling:
            why = 'it has another coupling, or none'
        for f in fingers:
            no = why
            if not no and h.finger_mount and f.finger_mount != h.finger_mount:
                no = 'these do not fit its finger mount'
            if not no and not h.finger_mount and f.name != h.fixed_finger_ref:
                no = 'its fingers are fixed: %s' % (h.fixed_finger_ref or 'not stated which')
            out.append(dict(seat=seat.name, hand=h.name, finger=f.name, hand_row=h, finger_row=f, why=no, change='hand' if seat.coupling else 'fingers' if h.finger_mount else 'fixed'))
    return out


def _seats(manager, names):
    rows = {s.name: s for s in _rows(manager, 'ArmHandSeat')}
    bad = [n for n in names if n not in rows]
    if bad:
        raise ValueError('no seat named %s' % ', '.join(map(str, bad)))
    return [rows[n] for n in names] if names else [rows[n] for n in sorted(rows)]


def _hold(part, o, seat, safety):
    h = o['hand_row']
    most = _num(seat.carries_kg)
    if most is None:
        return dict(ok=False, why='what this arm carries is not known')
    if part['g'] / 1000.0 > most:
        return dict(ok=False, why='%g g, this arm carries %g kg' % (part['g'], most))
    force, opens = _num(h.force_n), _num(h.opens_mm)
    if h.finger_mount and (force is None or opens is None):
        return dict(ok=False, why='force or opening of this hand is not known')
    return F.hold(part, _finger(o['finger_row']), dict(force_n=force or 0.0, opens_mm=opens or 0.0, keeps=h.holds_without_power == 'yes'), safety)


def _parts(parts_json):
    p = json.loads(parts_json) if isinstance(parts_json, str) else parts_json
    if not p or len({x['name'] for x in p}) != len(p):
        raise ValueError('a list of parts, each with a name of its own')
    return p


@read_only
def swaps(manager=None, seat=''):
    try:
        out = []
        for s in _seats(manager, [seat] if seat else []):
            o = _outfits(manager, s)
            can = [x for x in o if not x['why']]
            no = {}
            for x in o:
                if x['why']:
                    no.setdefault(x['hand'], {})[x['finger']] = x['why']
            # a hand refused for one and the same reason with every finger: said once
            no = {h: (next(iter(r.values())) if len(set(r.values())) == 1 else r) for h, r in no.items()}
            hands = sorted({x['hand'] for x in can})
            out.append(dict(seat=s.name, arm=s.arm_ref, hand_can_change=bool(s.coupling), fingers_can_change=any(x['hand_row'].finger_mount for x in can), why_fixed=s.why_fixed, hands={h: sorted(x['finger'] for x in can if x['hand'] == h) for h in hands}, why_not=no))
        return dict(ok=True, seats=out)
    except (ValueError, KeyError, TypeError) as exc:
        return dict(ok=False, error=str(exc))


@read_only
def parts_held(manager=None, parts_json='', seat='', safety=2.0):
    try:
        parts, seats, out = _parts(parts_json), _seats(manager, [seat] if seat else []), []
        for p in parts:
            good, bad = [], {}
            for s in seats:
                for o in _outfits(manager, s):
                    if o['why']:
                        continue
                    r = _hold(p, o, s, float(safety))
                    if r['ok']:
                        good.append(dict(r, seat=s.name, hand=o['hand']))
                    else:
                        bad.setdefault(s.name, {})['%s, %s' % (o['hand'], o['finger'])] = r['why']
            out.append(dict(part=p['name'], held_by=sorted(good, key=F.rank, reverse=True), why_not={} if good else bad))
        return dict(ok=True, parts=out, nobody=[q['part'] for q in out if not q['held_by']])
    except (ValueError, KeyError, TypeError) as exc:
        return dict(ok=False, error=str(exc))


@read_only
def bench(manager=None, parts_json='', seats_json='[]', safety=2.0):
    try:
        names = json.loads(seats_json) if isinstance(seats_json, str) else seats_json
        if not names:
            raise ValueError('name the arms of the bench by their seats; the same one may stand there twice')
        parts, seats = _parts(parts_json), _seats(manager, names)
        each = []
        for s in seats:
            can = {}
            for o in _outfits(manager, s):
                if not o['why']:
                    r = {p['name']: _hold(p, o, s, float(safety)) for p in parts}
                    can[(o['hand'], o['finger'], o['change'])] = {n: F.rank(q) for n, q in r.items() if q['ok']}
            if not can:
                raise ValueError('%s has no usable outfit' % s.name)
            each.append(can)

        def score(c):
            best = {}
            for can, k in zip(each, c):
                for n, q in can[k].items():
                    best[n] = max(best.get(n, q), q)
            return len(best), sorted(best.values()), -len({k[1] for k in c})
        start = max(itertools.product(*each), key=score)
        now, later, nobody = {}, {}, []
        for p in parts:
            n = p['name']
            at = [(can[k][n], i) for i, (can, k) in enumerate(zip(each, start)) if n in can[k]]
            if at:
                i = max(at, key=lambda q: (q[0], -q[1]))[1]
                now[n] = dict(arm=i + 1, seat=seats[i].name, finger=start[i][1])
                continue
            if not any(n in q for can in each for q in can.values()):
                nobody.append(n)
        # the rest with few changes: again and again the outfit that takes most of what is left; a change of fingers before a change of hand
        left = [p['name'] for p in parts if p['name'] not in now and p['name'] not in nobody]
        while left:
            _, _, _, i, k = max((sum(n in q for n in left), k[0] == start[i][0], sorted(q[n] for n in left if n in q), i, k) for i, can in enumerate(each) for k, q in can.items())
            for n in [n for n in left if n in each[i][k]]:
                later[n] = dict(arm=i + 1, seat=seats[i].name, hand=k[0], finger=k[1], change='fingers' if k[0] == start[i][0] else 'hand')
            left = [n for n in left if n not in later]
        return dict(ok=True, outfits=[dict(arm=i + 1, seat=s.name, hand=k[0], finger=k[1]) for i, (s, k) in enumerate(zip(seats, start))], without_change=now, after_a_change=later, nobody=nobody, different_changes=len({(v['arm'], v['hand'], v['finger']) for v in later.values()}))
    except (ValueError, KeyError, TypeError) as exc:
        return dict(ok=False, error=str(exc))
