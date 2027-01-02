"""Plain Python checks the recipe; FreeCAD's Python also builds, saves, opens and reads back. From modules/:  PYTHONPATH=.:.. python3 -m mech.custom.families.stacked_profile_selftest"""
import copy
import math
import sys
import tempfile

from mech.custom.families import stacked_profile as S

try:
    import FreeCAD as A
    import Part
except ImportError:
    A = Part = None

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (str(info)[:600],)))


def refused(change):
    r = copy.deepcopy(PLATE)
    change(r)
    try:
        S.normalize(r)
    except ValueError:
        return True
    return False


# a plate 60 x 40 x 10 with round ends at right, a step of 4 on top of its left half, a countersunk hole, a hole from the side, and a pocket milled from the front side
PLATE = dict(schema=S.SCHEMA, generator_version=S.VERSION, family_id=S.FAMILY, name='test_plate', units='mm', frame=dict(origin_mm=[5.0, 6.0, 7.0], x=[0.0, 1.0, 0.0], z=[1.0, 0.0, 0.0]), source=None,
             layers=[dict(z0=0.0, z1=10.0, regions=[[[[0, 0], ['L', 40, 0], ['A', 40, 40, 40, 20, 1], ['L', 0, 40], ['L', 0, 0]]]]), dict(z0=10.0, z1=14.0, regions=[[[[0, 0], ['L', 20, 0], ['L', 20, 40], ['L', 0, 40], ['L', 0, 0]]]])],
             holes=[dict(at=[45, 20, 0], way=[0, 0, 1], d=6.0, d_end=6.0, long=7.0), dict(at=[45, 20, 7], way=[0, 0, 1], d=6.0, d_end=12.0, long=3.0), dict(at=[0, 30, 7], way=[1, 0, 0], d=4.0, d_end=4.0, long=15.0)],
             cuts=[dict(frame=dict(origin_mm=[0.0, 0.0, 0.0], x=[1.0, 0.0, 0.0], z=[0.0, 1.0, 0.0]), layers=[dict(z0=16.0, z1=24.0, regions=[[[[13, -7], ['L', 20, -7], ['L', 20, -15], ['L', 13, -15], ['L', 13, -7]]]])])])
layers = 10 * (40 * 40 + math.pi * 200) + 4 * 800
check('volume of the layers by formula, no FreeCAD', abs(S.volume(PLATE) - layers) < 1e-6, (S.volume(PLATE), layers))
check('the same shape has one revision, whatever its name; another shape another', S.revision(PLATE) == S.revision(dict(PLATE, name='other', source='x')) != S.revision(dict(PLATE, holes=[])))
check('a part with a step, four features and a pocket in %d bytes' % S.weigh(PLATE), S.weigh(PLATE) < 1300)
check('wrong recipes are refused: open loop, unequal arc, layers into one another, frame not square, hole of no width, inches', all(map(refused, (
    lambda r: r['layers'][0]['regions'][0][0].pop(), lambda r: r['layers'][0]['regions'][0][0].__setitem__(2, ['A', 40, 40, 41, 21.5, 1]), lambda r: r['layers'][1].update(z0=9.0), lambda r: r['frame'].update(x=[1.0, 0.0, 0.0]),
    lambda r: r['holes'][0].update(d=0.0, d_end=0.0), lambda r: r.update(units='in')))))
if A is None:
    print('SKIPPED: no FreeCAD here; the solid, the FreeCAD file and the reading back were not checked')
else:
    from mech.custom.families.analytic_profile import compare
    s = S.shape(PLATE)
    # taken off: 7 mm of 6 wide, a cone 6 to 12 over 3, 15 mm of 4 wide, a pocket 7 x 8 x 8 of which the step's and plate's metal is cut: z 13..20 is over the frame's x
    check('FreeCAD gives one valid solid, smaller than its layers by what was taken off', s.isValid() and s.ShapeType == 'Solid' and 0 < layers - s.Volume < 1200, (layers, s.Volume))
    holes = math.pi * 9 * 7 + math.pi * 3 / 3 * (9 + 18 + 36) + math.pi * 4 * 15
    check('holes alone take %.1f mm3, as by formula' % holes, abs(S.shape(dict(PLATE, cuts=[])).Volume - (layers - holes)) < 1e-6, S.shape(dict(PLATE, cuts=[])).Volume)
    with tempfile.TemporaryDirectory() as t:
        doc = A.newDocument('x')
        made = S.build(doc, PLATE)
        same = compare(s, made.Shape.Solids[0], volume_tolerance_mm3=1e-4)
        check('A FREECAD FILE OF NATIVE OBJECTS is the same solid', same['equivalent'], same)
        doc.saveAs(t + '/part.FCStd')
        A.closeDocument(doc.Name)
        doc = A.openDocument(t + '/part.FCStd')
        o = next(q for q in doc.Objects if 'PolariRecipe' in q.PropertiesList)
        doc.recompute()
        import json
        check('opened again it is still that solid, and carries its recipe', compare(s, o.Shape.Solids[0], volume_tolerance_mm3=1e-4)['equivalent'] and S.revision(json.loads(o.PolariRecipe)) == S.revision(PLATE) == o.GeometryRevision)
        A.closeDocument(doc.Name)
    r, rep = S.recognise(s, 'again', dict(ref='selftest'))
    check('READ BACK FROM THE BARE SOLID: exact, %s bytes, %s holes, %s cuts' % (rep.get('recipe_bytes'), rep.get('holes'), rep.get('cuts')), rep['ok'] and rep['exact'], rep)
    ball = Part.makeBox(30, 30, 10).fuse(Part.makeSphere(8, A.Vector(15, 15, 10)))
    r, rep = S.recognise(ball, 'ball', None)
    check('a part with a ball on it is not called exact: %s' % ('%.0f mm3 left over' % rep['left_over_mm3'] if rep['ok'] else rep['why'][:60]), not rep.get('exact'), rep)
    r, rep = S.recognise(Part.makeCompound([Part.makeBox(1, 1, 1), Part.makeBox(1, 1, 1, A.Vector(5, 0, 0))]), 'two', None)
    check('two solids are refused', r is None and not rep['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.stdout.flush()
sys.exit(0 if all(ok) else 1)
