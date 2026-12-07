"""
Selftest for the relief on the outside of a ring gear
(mathshapes.custom.gear_relief): a pattern cut into the rim that
becomes part of the solid.

Run from polari-framework/:  python3 -m mathshapes.gear_relief_selftest

What is proven here: a ring without the knobs is exactly the mesh
it was; every relief is a closed, outward-facing mesh whose volume
is the one the math object states; the cut is MEASURED on the mesh
(never outside the rim, never deeper than stated, the teeth
untouched); a grid of heights lands where its entries say; and the
refusals name the knob that clears them.
"""

import json
import math
import types

from mathshapes.custom.gear_geometry import (
    gear_coherence, gear_mesh, gear_profile, gear_volume,
)
from mathshapes.custom.gear_relief import relief_height, relief_levels
from mathshapes.gear_selftest import mesh_facts

_results = []

RING = {'kind': 'internal', 'module': 1.0, 'teeth': 63,
        'face_width': 8.0, 'helix_angle_deg': -25.0,
        'herringbone': True, 'fit_clearance': 0.2,
        'rim_thickness': 4.0, 'addendum_coeff': 0.87,
        'rotation_deg': 7.0}
KNURL = {'rim_relief': 'knurl', 'rim_relief_depth': 0.8,
         'rim_relief_count': 60}
FLUTES = {'rim_relief': 'flutes', 'rim_relief_depth': 1.0,
          'rim_relief_count': 24}
# a grid a picture could have given: 4 columns, 3 rows, bottom first.
GRID = [[1.0, 0.0, 1.0, 0.5],
        [0.5, 0.5, 0.5, 0.5],
        [0.0, 1.0, 0.0, 0.25]]
HEIGHTS = {'rim_relief': 'heights', 'rim_relief_depth': 1.2,
           'rim_relief_count': 12, 'rim_relief_heights': GRID}


def check(label, cond, extra=''):
    _results.append((label, bool(cond)))
    print(f'{"PASS" if cond else "FAIL"}: {label}'
          + (f' — {extra}' if extra and not cond else ''))


def _built(extra):
    co = gear_coherence({**RING, **extra})
    pts, tris = gear_mesh(co['object'], 8)
    return co, pts, tris


def _rim_points(co, pts):
    """The points of the rim wall (they follow the outline rings)."""
    o = co['object']
    wall = relief_levels(o) + 1 if o.get('relief') else 2
    n = len(pts) // (o['slices'] + 1 + wall)
    return pts[(o['slices'] + 1) * n:], n


def main():
    print('== suite: a ring without a relief is unchanged ==')
    plain, pp, pt = _built({})
    check('no relief knob: no relief in the object, no relief key '
          'derived, and the rim wall keeps its two rings',
          'relief' not in plain['object']
          and not [k for k in plain['derived'] if 'relief' in k]
          and len(pp) == (plain['object']['slices'] + 3)
          * len(gear_profile(plain['object'], 8)))

    print('== suite: the patterns ==')
    rim = plain['object']['rim']
    root = plain['object']['r_f']
    for label, knobs in (('knurl', KNURL), ('flutes', FLUTES),
                         ('heights', HEIGHTS)):
        co, pts, tris = _built(knobs)
        vol, bad = mesh_facts(pts, tris)
        want = gear_volume(co['object'], 8)
        check(f'{label}: a closed mesh, faces outward, whose volume '
              f'is the one the object states',
              bad == 0 and vol > 0 and abs(vol - want) < 2e-4 * want,
              f'open edges {bad}, mesh {vol:.3f}, object {want:.3f}')
        wall, n = _rim_points(co, pts)
        reach = [math.hypot(p[0], p[1]) for p in wall]
        depth = knobs['rim_relief_depth']
        check(f'{label} MEASURED on the mesh: the wall never passes '
              f'the rim and never cuts deeper than stated',
              max(reach) <= rim + 1e-9
              and min(reach) >= rim - depth - 1e-9
              and min(reach) < rim - 0.8 * depth,
              f'{min(reach):.4f}..{max(reach):.4f}, rim {rim:.4f}')
        inner = [math.hypot(p[0], p[1]) for p in pts[:n]]
        check(f'{label}: the teeth are untouched (the opening still '
              f'runs from the tooth tips to the roots)',
              abs(min(inner) - co['object']['r_a']) < 1e-9
              and abs(max(inner) - root) < 1e-9)
        d = co['derived']
        check(f'{label}: the derived block states pattern, depth, '
              f'count, pitch around the rim and the wall left',
              d['reliefPattern'] == label
              and d['reliefDepth'] == depth
              and abs(d['reliefPitch'] - 2 * math.pi * rim
                      / knobs['rim_relief_count']) < 1e-6
              and abs(d['reliefWallLeft']
                      - (rim - depth - root)) < 1e-6)
    check('the cut removes material: every relief weighs less than '
          'the plain ring',
          all(gear_volume(gear_coherence({**RING, **k})['object'], 8)
              < gear_volume(plain['object'], 8)
              for k in (KNURL, FLUTES, HEIGHTS)))

    print('== suite: where the pattern lands ==')
    rel = gear_coherence({**RING, **HEIGHTS})['object']['relief']
    face = RING['face_width']
    check('a grid of heights is read at its entries: bottom row at '
          'the bottom of the face, columns around one repeat',
          all(abs(relief_height(rel, rim, face, (i / 4.0) / 12, 0.0)
                  - GRID[0][i]) < 1e-9
              and abs(relief_height(rel, rim, face, (i / 4.0) / 12,
                                    1.0) - GRID[2][i]) < 1e-9
              for i in range(4)))
    check('and repeats without a seam: the end of one repeat is the '
          'start of the next, and the last repeat closes on the '
          'first',
          abs(relief_height(rel, rim, face, 1.0 / 12 - 1e-9, 0.0)
              - GRID[0][0]) < 1e-6
          and abs(relief_height(rel, rim, face, 1.0 - 1e-12, 0.5)
                  - relief_height(rel, rim, face, 0.0, 0.5)) < 1e-6)
    kn = gear_coherence({**RING, **KNURL})['object']['relief']
    check('a knurl leaves its peaks AT the rim and its grooves at '
          'the full depth',
          abs(relief_height(kn, rim, face, 0.0, 0.0) - 1.0) < 1e-9
          and abs(relief_height(kn, rim, face, 0.5 / 60, 0.0)) < 1e-9)
    a, _, _ = _built(KNURL)
    b, bp, _ = _built({**KNURL, 'rotation_deg': 37.0})
    ap = gear_mesh(a['object'], 8)[0]
    turn = math.radians(30.0)
    check('the pattern is fixed to the gear: turning the gear turns '
          'every point of the wall with it',
          len(ap) == len(bp) and all(
              abs(q[0] - (p[0] * math.cos(turn) - p[1] * math.sin(turn)))
              < 1e-9
              and abs(q[1] - (p[0] * math.sin(turn)
                              + p[1] * math.cos(turn))) < 1e-9
              for p, q in zip(ap[::97], bp[::97])))
    oneway, op, ot = _built({**KNURL, 'herringbone': False})
    check('a one-way helix ring carries a relief too (closed, '
          'volume as stated)',
          mesh_facts(op, ot)[1] == 0
          and abs(mesh_facts(op, ot)[0]
                  - gear_volume(oneway['object'], 8))
          < 2e-4 * gear_volume(oneway['object'], 8))

    print('== suite: refusals name the knob ==')

    def refuses(extra, word, base=RING):
        why = gear_coherence({**base, **extra}).get('refusals') or []
        return any(word in w for w in why)

    check('a relief as deep as the wall refuses, naming the depth '
          'and rim_thickness',
          refuses({**KNURL, 'rim_relief_depth': 4.0}, 'rim_thickness'))
    check('an unknown pattern refuses, naming the patterns',
          refuses({**KNURL, 'rim_relief': 'scales'}, "'knurl'"))
    check('a count that is not a whole number refuses (the pattern '
          'would not close)',
          refuses({**KNURL, 'rim_relief_count': 60.5},
                  'rim_relief_count')
          and refuses({'rim_relief': 'flutes',
                       'rim_relief_depth': 0.5}, 'rim_relief_count'))
    check('a ragged grid, or heights outside 0..1, refuse',
          refuses({**HEIGHTS, 'rim_relief_heights': [[0, 1], [1]]},
                  'rim_relief_heights')
          and refuses({**HEIGHTS, 'rim_relief_heights': [[0, 2]]},
                      'rim_relief_heights'))
    check('heights stated with another pattern refuse',
          refuses({**KNURL, 'rim_relief_heights': GRID},
                  'rim_relief_heights'))
    check('a relief on an external gear refuses (its outside is its '
          'teeth)',
          refuses(KNURL, 'internal',
                  base={'module': 1.0, 'teeth': 20,
                        'face_width': 5.0}))

    print('== suite: through the shape door ==')
    from mathshapes.custom.shape_analysis import (
        sample_surface, shape_properties)
    rows = {'ring': types.SimpleNamespace(
        name='ring', family='gear', primitive_kind='',
        quadric_matrix_json='', csg_json='', bounds_json='',
        parameters_json=json.dumps({**RING, **KNURL}))}
    mgr = types.SimpleNamespace(
        objectTables={'MathShapeDefinition': rows})
    props = shape_properties(mgr, 'ring')
    surf = sample_surface(mgr, 'ring', n=32)
    check('a ring row with a relief gives its volume, its derived '
          'relief values and a closed surface',
          props.get('ok') and surf.get('ok')
          and props['derived'].get('reliefPattern') == 'knurl'
          and mesh_facts(surf['points'], surf['triangles'])[1] == 0,
          str(props.get('error') or surf.get('error')))

    failed = [label for label, ok in _results if not ok]
    print(f'\n{len(_results) - len(failed)}/{len(_results)} checks '
          f'passed' + (f'; FAILED: {failed}' if failed else ''))
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
