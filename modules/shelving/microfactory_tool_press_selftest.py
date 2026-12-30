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
t = P.screw_input_torque(100.0, S)
check('vice input torque: T = F L / (2 pi eta) by hand', abs(t - 100.0 * 0.002 / (2 * math.pi * S['efficiency'])) < 1e-12, t)
sp = P.spring_feed(80.0, 10.0, 2.0, max_force_n=120.0)
check('spring: preloaded so the stroke END still gives the force; start = F + k s; over the rating is refused; '
      'unknown rate stays unknown', sp['ok'] and sp['spring_start_n'] == 100.0 and sp['preload_mm'] == 50.0
      and P.spring_feed(80.0, 30.0, 2.0, 120.0)['ok'] is False and P.spring_feed(80.0, 10.0, None)['ok'] is None, sp)
ow = P.spring_feed(80.0, 10.0, 2.0, max_force_n=120.0, over_wind_mm=20.0)
check('spring over-wound 20 mm without a limiter: start 140 N reaches the dock, so it is refused', ow['ok'] is False
      and ow['spring_start_n'] == 140.0 and 'no limiter' in ow['why'], ow)
lim = P.spring_feed(80.0, 10.0, 2.0, max_force_n=120.0, over_wind_mm=20.0, limit_n=110.0)
check('limiter at 110 N: delivered capped at 110 N; dissipated = (140-110) x 10 mm / 2 = 0.15 J (spring reaches the '
      'limit at the stroke end); the end still gets 110 N', lim['ok'] and lim['delivered_start_n'] == 110.0
      and abs(lim['dissipated_j'] - 0.15) < 1e-12 and lim['delivered_end_n'] == 110.0, lim)
lo = P.spring_feed(80.0, 10.0, 2.0, over_wind_mm=0.0, limit_n=70.0)
check('a limiter set below the needed force is refused (delivered 70 N < 80 N)', lo['ok'] is False, lo)
wd = P.spring_feed(80.0, 10.0, 2.0, over_wind_mm=20.0, limit_n=110.0, sc=S, winder_torque_nm=5.0)
check('winding through the vice screw: turns = preload / lead (70 mm / 2 mm = 35); torque = T_in(spring start x 1.25) '
      'within the driver head; a weak winder is refused', abs(wd['wind_turns'] - 35.0) < 1e-12 and wd['ok']
      and abs(wd['wind_torque_nm'] - P.screw_input_torque(175.0, S)) < 1e-12 and P.spring_feed(
          80.0, 10.0, 2.0, over_wind_mm=20.0, limit_n=110.0, sc=S, winder_torque_nm=0.01)['ok'] is False, wd)
hf = P.head_feed(80.0, S, 5.0, 10.0, 0.9)
check('head feed: needs T_in(F x 1.25) / (ratio x eta_gear) of the head; feed per head turn = lead / ratio; unknown '
      'gear efficiency stays unknown', hf['ok'] and abs(hf['head_torque_needed_nm'] - P.screw_input_torque(100.0, S) / 9.0)
      < 1e-12 and hf['feed_mm_per_head_rev'] == 0.2 and P.head_feed(80.0, S, 5.0, 10.0, None)['ok'] is None, hf)
ch = P.choose_drive({'spring': {'ok': None}, 'head': {'ok': False}, 'gantry': {'ok': True}, 'vice_motors': {'ok': True}})
check('drive choice: spring, head, gantry, then vice motors (last resort); unknown and failed options are kept, not '
      'chosen', ch['drive'] == 'gantry' and len(ch['results']) == 4, ch)
CU = {'series': [{'supply_v': 24.0, 'ambient_c': 40.0, 'points': [
    {'speed_rpm': 500, 'ok': True, 'usable_torque_nm': 0.04, 'shaft_power_w': 2.0, 'copper_loss_w': 3.0, 'steel_loss_w': 0.5},
    {'speed_rpm': 1000, 'ok': True, 'usable_torque_nm': 0.03, 'shaft_power_w': 3.0, 'copper_loss_w': 2.0, 'steel_loss_w': 1.0},
    {'speed_rpm': 3000, 'ok': False, 'error': 'eddy edge'}]}]}
UP = P.unit_curve(CU)
check('unit curve: worst torque per speed with its input power (shaft + copper + steel); a refused point stays refused',
      UP == [(500.0, 0.04, 5.5, '24 V / 40 C'), (1000.0, 0.03, 6.0, '24 V / 40 C'), (3000.0, None, None, 'eddy edge')], UP)
U = P.drive_unit(UP, 3)
check('drive unit: output torque = (motors - 1 failed) x T; a reduction with unknown efficiency is not rated',
      U['rows'][0]['out_torque_nm'] == 0.08 and U['rows'][0]['input_power_w'] == 11.0
      and P.drive_unit(UP, 3, 5.0, None)['ok'] is None, U)
uf = P.unit_feed(U, S, 20.0, 10.0)
t_need = P.screw_input_torque(25.0, S)
v500 = 500 / 60 * 2.0
check('unit feed: speeds whose torque covers T_in(F x 1.25); time = stroke / (n L / 60); energy = P_in x t; least '
      'energy chosen; the settable force range is reported', uf['ok'] and abs(uf['input_torque_nm'] - t_need) < 1e-12
      and all(r['rpm'] in (500.0, 1000.0) for r in uf['rows']) and abs(uf['rows'][0]['time_s'] - 10.0 / v500) < 1e-12
      and uf['chosen']['energy_j'] == min(r['energy_j'] for r in uf['rows']) and uf['force_range_n'][1] > 20.0, uf)
check('unit feed: a force beyond the unit is refused with what it can give; an unknown force stays unknown',
      P.unit_feed(U, S, 1e4, 10.0)['ok'] is False and P.unit_feed(U, S, None, 10.0)['ok'] is None)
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
