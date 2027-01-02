"""ao_screw_sides: a plate on a table, a wall beside one screw, a lid over another"""
import sys

from assembly_orchestrator.custom import ao_screw_sides as S

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


def box(lo, hi):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return S.points(v, f, 4.0)


UP = (0.0, 0.0, 1.0)
plate = box((0, 0, 0), (200, 200, 10))
a = dict(name='a', at=(100.0, 100.0, 15.0), out=UP, holds=['plate'])
b = dict(name='b', at=(20.0, 100.0, 15.0), out=UP, holds=['plate'])
bits = (25, 50, 100, 150)
check('a large face is covered by points no further apart than asked', len(plate) > 4000, len(plate))
check('a screw in the open needs only the shortest bit', S.fits(a, {'plate': plate}, S.TWO_MOTORS, bits)['bit_mm'] == 25)
wall = box((-10, 0, 10), (0, 200, 90))
r = S.fits(b, {'plate': plate, 'wall': wall}, S.TWO_MOTORS, bits)
check('a wall 75 high and 20 beside it: the case must stay above it, so a bit of 100', r['bit_mm'] == 100 and r['blocked'] == {25: ['wall'], 50: ['wall']}, r)
lid = box((60, 60, 300), (140, 140, 310))
r = S.fits(a, {'plate': plate, 'lid': lid}, S.TWO_MOTORS, (25, 50))
check('a lid 285 over the screw leaves room for 50 and 224', r['bit_mm'] == 25, r)
low = box((60, 60, 200), (140, 140, 210))
check('WHAT STANDS IN THE WAY COMES LATER: a lid too low is to be put on after the screw', S.first([a, b], {'plate': plate, 'lid': low}, S.TWO_MOTORS, bits) == [dict(screw='a', after=['lid'], clash=[])], S.first([a, b], {'plate': plate, 'lid': low}, S.TWO_MOTORS, bits))
c = dict(a, holds=['plate', 'lid'])
check('a part the screw itself holds cannot come later: a clash', S.first([c], {'lid': low}, S.TWO_MOTORS, bits)[0]['clash'] == ['lid'])
some = [a, b] + [dict(name=n, at=(0, 0, 0), out=o, holds=[]) for n, o in (('front', (0, -1, 0)), ('left', (-1, 0, 0)), ('under', (0, 0, -1)), ('front 2', (0, -1, 0)))]
check('sides are counted, two screws of one side once', S.sides(some, UP) == {'above': ['a', 'b'], 'level 1': ['front', 'front 2'], 'level 2': ['left'], 'below': ['under']}, S.sides(some, UP))
n = [S.layings(some, UP, k)['layings'] for k in ('down', 'down+level', 'down+below', 'all')]
check('a screwdriver that only works downward has the work laid three times more, one that tilts once, all sides never', n == [3, 1, 2, 0], n)
try:
    S.layings(some, UP, 'up')
    bad = False
except ValueError:
    bad = True
check('an ability not in the list is refused', bad)
slot = {'left cheek': box((-80, -30, 0), (80, -15, 60)), 'right cheek': box((-80, 15, 0), (80, 30, 60)), 'end': box((-80, -30, 0), (-60, 30, 60)), 'roof': box((-80, -30, 60), (10, 30, 64))}
e = dict(name='e', at=(0.0, 0.0, 6.0), out=UP, holds=[])
flat = [(12.75, 0.0, 19.0, 0.0), (12.75, 0.0, 19.0, 10.0), (12.75, 0.0, 19.0, 20.0), (12.75, 0.0, 19.0, 30.0), (12.75, 0.0, 19.0, 50.0), (12.0, 24.0, 120.0, 50.0)]
r = S.beside(e, slot, flat, 8.0, (0.0, 20.0), (0.0, 30.0, 60.0))
check('A SCREW DEEP IN A SLOT UNDER A ROOF: no straight screwdriver reaches it, a flat head does, only turned toward the open end', S.fits(e, slot, S.TWO_MOTORS, (25, 50))['bit_mm'] is None and r == [0.0], r)
check('with the open end closed too there is no way in', S.beside(e, dict(slot, lid=box((80, -30, 0), (84, 30, 60))), flat, 8.0, (0.0, 20.0), (0.0, 30.0, 60.0)) == [])
hang = dict(tool=((34.0, 0.0, 117.0), (37.5, 117.0, 211.0)), fork=(94.0, 134.0, 47.5, 25.0, 113.0), post=(114.0, 30.0))
w = dict(name='w', at=(0.0, 0.0, 0.0), out=(0.0, -1.0, 0.0), holds=[])
wall = {'wall': box((-200, 5, -200), (200, 15, 200))}
check('a level screw in a wall: the hanging tool stands free', S.hung(w, wall, hang, (25, 50), UP)['bit_mm'] == 25)
roof = dict(wall, roof=box((-200, -250, 150), (200, 0, 160)))
check('A ROOF OVER IT stops the post, not the tool alone', S.fits(w, roof, hang['tool'], (25, 50))['bit_mm'] == 25 and S.hung(w, roof, hang, (25, 50), UP)['bit_mm'] is None)
check('a short roof is passed with a longer bit', S.hung(w, dict(wall, roof=box((-200, -90, 150), (200, 0, 160))), hang, (5, 50), UP)['bit_mm'] == 50)
try:
    S.hung(a, wall, hang, (25,), UP)
    bad = False
except ValueError:
    bad = True
check('a screw that is not level is refused', bad)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
