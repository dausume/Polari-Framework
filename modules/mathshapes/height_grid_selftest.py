"""
Selftest for mathshapes.custom.height_grid: a picture's grey levels
become the grid of heights a ring gear's rim relief reads.

Run from polari-framework/:  python3 -m mathshapes.height_grid_selftest

Every picture here is made in the test (rows of numbers): no file is
read and none is stored. What is proven: the grid has the asked size
and lies in 0..1 with the picture's top as its last row; cells are
the means of the pixels they cover; a crop, a quarter turn, the clip
and the inversion do what they say; the blend removes the step where
the grid wraps around; the refusals name what is wrong; and a ring
gear takes the grid and comes out a closed solid.
"""

from mathshapes.custom.gear_geometry import gear_coherence, gear_mesh
from mathshapes.custom.height_grid import height_grid
from mathshapes.gear_selftest import mesh_facts

_results = []


def check(label, cond, extra=''):
    _results.append((label, bool(cond)))
    print(f'{"PASS" if cond else "FAIL"}: {label}'
          + (f' — {extra}' if extra and not cond else ''))


def _wrap_step(grid):
    """The largest step between neighbours around, the wrap included."""
    return max(abs(line[i] - line[i - 1])
               for line in grid for i in range(len(line)))


def main():
    print('== suite: size, range and which way is up ==')
    up = [[float(11 - y)] * 9 for y in range(12)]      # bright at the top
    grid, why = height_grid(up, 6, 4)
    check('a picture brighter towards its top gives a 6 x 4 grid, '
          '0..1, lowest row first',
          not why and len(grid) == 4 and {len(r) for r in grid} == {6}
          and grid[0][0] == 0.0 and grid[-1][0] == 1.0
          and all(0.0 <= v <= 1.0 for r in grid for v in r)
          and all(grid[j][0] < grid[j + 1][0] for j in range(3)),
          str(why or grid))
    cols = [[0.0, 0.0, 4.0, 8.0, 2.0, 2.0, 6.0, 10.0]] * 4
    grid, why = height_grid(cols, 4, 2)
    check('a cell is the mean of the pixels it covers (pairs of '
          'columns: 0, 6, 2, 8 of 8)',
          not why and grid[0] == [0.0, 0.75, 0.25, 1.0]
          and grid[1] == grid[0], str(why or grid))

    print('== suite: crop, turn, clip, invert ==')
    grid, why = height_grid(cols, 2, 2, crop=(2, 0, 2, 4))
    check('a crop reads only its own pixels (columns 4 and 8)',
          not why and grid[0] == [0.0, 1.0], str(why or grid))
    grid, why = height_grid(up, 6, 4, turn=True)
    check('a quarter turn: what ran down the picture runs around '
          'the ring',
          not why and all(r == grid[0] for r in grid)
          and len(set(grid[0])) == 6, str(why or grid))
    stray = [[float(x) for x in range(10)] for _ in range(10)]
    stray[3][4] = 1000.0
    raw, _ = height_grid(stray, 10, 10)
    cut, why = height_grid(stray, 10, 10, clip=0.02)
    check('one stray bright pixel uses up the depth; the clip gives '
          'it back',
          not why and max(v for v in raw[0]) < 0.02
          and cut[0][0] == 0.0 and cut[0][-1] == 1.0
          and abs(cut[0][5] - 5.0 / 9.0) < 0.002, str(why or cut[0]))
    plain, _ = height_grid(cols, 4, 2)
    turned, why = height_grid(cols, 4, 2, invert=True)
    check('invert: dark is high',
          not why and all(abs(a + b - 1.0) < 1e-9 for la, lb in
                          zip(plain, turned) for a, b in zip(la, lb)),
          str(why or turned))

    print('== suite: the blend closes the wrap ==')
    ramp = [[float(x) for x in range(100)] for _ in range(8)]
    hard, _ = height_grid(ramp, 20, 4)
    soft, why = height_grid(ramp, 20, 4, blend=0.25)
    check('a picture that does not tile: a full step at the wrap '
          'without the blend, no large step with it',
          not why and _wrap_step(hard) > 0.9 and _wrap_step(soft) < 0.3
          and len(soft[0]) == 20,
          f'{_wrap_step(hard):.3f} / {_wrap_step(soft):.3f} {why}')
    wide = [[float((x * 7) % 13) for x in range(120)] for _ in range(8)]
    crop, why = height_grid(wide, 16, 4, crop=(10, 1, 64, 6), blend=0.25)
    check('a crop with a blend reads the width after the crop and '
          'keeps the asked size',
          not why and len(crop) == 4 and len(crop[0]) == 16,
          str(why))

    print('== suite: refusals ==')
    for label, args, kw, word in (
            ('rows of unequal length', ([[1, 2], [1]], 2, 2), {},
             'equally long'),
            ('fewer than two columns', (cols, 1, 2), {}, 'cols'),
            ('a blend over one half', (cols, 4, 2), {'blend': 0.7},
             'blend'),
            ('a clip over 0.4', (cols, 4, 2), {'clip': 0.6}, 'clip'),
            ('one flat grey', ([[5.0] * 4] * 4, 2, 2), {}, 'flat'),
            ('a crop outside the picture', (cols, 2, 2),
             {'crop': (6, 0, 4, 4)}, 'crop'),
            ('a crop whose blend reads past the edge', (cols, 4, 2),
             {'crop': (4, 0, 4, 4), 'blend': 0.5}, 'crop')):
        grid, why = height_grid(*args, **kw)
        check(f'refused: {label}',
              grid is None and why and word in why[0], str(why))

    print('== suite: a ring gear takes the grid ==')
    bumps = [[float((x // 8 + y // 8) % 2) * 9.0 + (x % 5)
              for x in range(64)] for y in range(32)]
    grid, why = height_grid(bumps, 16, 9, blend=0.25)
    co = gear_coherence({
        'kind': 'internal', 'module': 1.0, 'teeth': 63,
        'face_width': 8.0, 'rim_thickness': 4.0,
        'addendum_coeff': 0.87, 'rim_relief': 'heights',
        'rim_relief_depth': 1.0, 'rim_relief_count': 12,
        'rim_relief_heights': grid})
    pts, tris = gear_mesh(co['object'], 8) if co.get('ok') else ([], [])
    check('the grid from a picture is accepted as rim_relief_heights '
          'and the ring is a closed solid',
          not why and co.get('ok') and tris
          and mesh_facts(pts, tris)[1] == 0,
          str(why or co.get('refusals')))

    failed = [label for label, ok in _results if not ok]
    print(f'\n{len(_results) - len(failed)}/{len(_results)} checks '
          f'passed' + (f'; FAILED: {failed}' if failed else ''))
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
