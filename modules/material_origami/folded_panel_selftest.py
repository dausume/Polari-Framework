"""Selftest of material_origami.custom.folded_panel.  From modules/: PYTHONPATH=.:.. python3 -m material_origami.folded_panel_selftest"""
import sys

import numpy as np

from material_origami.custom.folded_panel import like_solid

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def counted(t, D, w, n, h=0.05):
    """the same section laid out on a grid and summed"""
    x, z = np.meshgrid(np.arange(h / 2, w, h), np.arange(h / 2, D, h) - D / 2)
    full = np.abs(z) > D / 2 - t
    full |= x < n * t                                  # where the webs stand does not matter to bending about y
    return (z[full] ** 2).sum() / (z ** 2).sum(), full.mean()


p = like_solid(3.0, 18.0, 116.0, 4)
c = counted(3.0, 18.0, 116.0, 4)
check('3 mm sheet folded 18 mm deep, 116 mm wide, 4 web thicknesses: %.0f %% of the solid board\'s stiffness with %.0f %% of its wood, as a solid %.1f mm board; summed on a grid the same'
      % (100 * p['stiffness'], 100 * p['wood'], p['acts_like_mm']), abs(p['stiffness'] - c[0]) < 2e-3 and abs(p['wood'] - c[1]) < 2e-3 and abs(p['acts_like_mm'] / 18.0 - c[0] ** (1 / 3)) < 1e-3, (p, c))
check('and it says what it does not judge, the corners first', 'corners' in p['not_judged'][0])
bad = 0
for a in ((3, 6, 100, 4), (3, 18, 12, 4), (3, 18, 100, 1), (0, 18, 100, 4)):
    try:
        like_solid(*a)
    except ValueError:
        bad += 1
check('REFUSED: skins that touch, webs that fill the width, one web, no sheet', bad == 4, bad)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
