"""Selftest of shelving.custom.microfactory_tool_press (mfc-tool).  python -m shelving.microfactory_tool_press_selftest"""
import math
import sys

from shelving.custom import microfactory_hoist as H
from shelving.custom import microfactory_tool_press as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


W = [(500.0, 0.04, 'a'), (1000.0, 0.03, 'b'), (3000.0, None, 'refused')]
S = H.screw(10.0, 2.0, 1, mu_kinetic=0.25, mu_static=0.30, mu_basis='test')
v = P.vice(W, S, 3)
f = 2 * math.pi * 0.04 * S['efficiency'] / 0.002
check('vice: rated force = (motors - 1 failed) x 2 pi T eta / L / 1.25, at the speed where it is largest; the refused '
      'point is skipped', v['ok'] and v['rpm'] == 500.0 and abs(v['rated_force_n'] - 2 * f / 1.25) < 1e-9
      and v['self_locking'] is True, v)
check('vice: one motor leaves none working with one failed; unknown friction gives no rating',
      P.vice(W, S, 1)['ok'] is False and P.vice(W, H.screw(10.0, 2.0), 3)['ok'] is False)
ser = P.vice_series(W, [S, H.screw(8.0, 1.5, 1, 0.25, 0.30, 'test')], (2, 3))
fs = [r['rated_force_n'] for r in ser['series']]
check('vice series: every screw x motor count, sorted by rated force', len(fs) == 4 and fs == sorted(fs), fs)
pk = P.press(fs[1] - 1e-6, ser)
check('press: the smallest vice rated for the force is chosen, with its margin', pk['ok'] and
      abs(pk['vice']['rated_force_n'] - fs[1]) < 1e-9 and pk['margin'] >= 0, pk)
check('press: an unknown process force is not guessed; a force beyond the series is refused',
      P.press(None, ser)['ok'] is None and P.press(fs[-1] * 2, ser)['ok'] is False)
d = P.dock_requirements(5.0)
check('dock: must hold the tool torque x 1.25; an unknown press force stays unknown; capacity unknown until designed',
      abs(d['reaction_torque_nm'] - 6.25) < 1e-12 and d['axial_reaction_n'] is None and 'unknown' in d['capacity'], d)
try:
    from materialsScience import arm_models as AM  # noqa: F401
    c = P.carry('openarm-right', [{'step': 's1', 'approach': 'a', 'hold_Nm': [10, 0, 0, 0, 0, 0, 0]},
                                  {'step': 's2', 'approach': 'a', 'hold_Nm': [0, 0, 0, 0, 3.5, 0, 0]}])
    check('carry: poses within the cited joint ratings and the ones over (joint 5 at 3.5 of 3 N m) are split',
          [r['step'] for r in c['within']] == ['s1'] and c['over'][0]['worst_joint'] == 'openarm_right_joint5', c)
except ImportError:
    print('(materialsScience not importable: carry check skipped)')
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
