"""Selftest of shelving.custom.bar_parts (numbers; the solids are checked by custom/freecad/printed_solids.py).  From modules/: PYTHONPATH=.:.. python3 -m shelving.bar_parts_selftest"""
import json
import sys

from shelving.custom import angle_unit as A
from shelving.custom import bar_parts as Q
from shelving.custom import bar_unit as B

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


for slot in B.SLOTS:
    d = B.design(dict(B.FIRST, slot=slot, foot=B.FEET[slot, 'printed']))
    q = Q.slotted(d)
    names = {p['name'] for p in q['parts']}
    j = B.joints(d)
    ends, strips, hung = [s for s in q['screws'] if s['d'] == 5.0 and 'strip' not in s['through'][0]], [s for s in q['screws'] if 'strip' in s['through'][0]], [s for s in q['screws'] if s['d'] == 3.0]
    check('%s: every part of the design but its nuts is there; %d end screws, %d in the strips, %d under the drawers, as counted in the design' % (slot, len(ends), len(strips), len(hung)), names == {p['name'] for p in d['parts'] if p['kind'] != 'nut'}
          and len(ends) == j['end_screws'] and len(strips) + len(hung) == j['slot_nuts'])
    check('%s: every screw goes through parts that exist, and the lot can be written to a file' % slot, all(set(s['through']) <= names for s in q['screws']) and json.loads(json.dumps(q))['room_mm'] == list(Q.ROOM))
    pad = next(p for p in q['parts'] if p['kind'] == 'pad')
    check('%s: a pad keeps a wall of 1 mm at each side of its screw' % slot, ((pad['boxes'][0][0][1] - pad['boxes'][0][0][0]) - Q.M3) / 2.0 >= 1.0 - 1e-9)
d = A.design(dict(A.FIRST, t=A.MATERIALS['printed']['t'], foot=A.FEET['printed']))
q = Q.angles(d)
long_ = max(q['parts'], key=lambda p: max(max(b[k][1] for b in p['boxes']) - min(b[k][0] for b in p['boxes']) for k in range(3)))
check('ANGLE: the ties are in halves with %d splice plates, and nothing is longer than the printer' % sum(p['kind'] == 'splice' for p in q['parts']), sum(p['kind'] == 'tie half' for p in q['parts']) == 8 and sum(p['kind'] == 'splice' for p in q['parts']) == 4
      and max(b[k][1] - b[k][0] for b in long_['boxes'] for k in range(3)) < 250, long_['name'])
rails = [n for n in q['added'] if n.startswith('rail')]
check('the rails\' bolts, which also stop the drawers, sit in the punched holes: no hole added in a rail; %d added elsewhere, named' % len(q['added']), not rails and q['added'], rails)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
