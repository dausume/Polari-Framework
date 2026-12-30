"""
@module motors.solenoid_task_selftest

arc srf step 1: the solenoid task rows, the task search campaigns and the sol-2 adapter. The gates and the search
space are checked fast; one screen-fidelity solve checks that sol-2 at the task's reference design gives EXACTLY the
sol-1 control's result (same physics chain, the literals now from the task row). Run:
PYTHONPATH=.:modules python3 -m motors.solenoid_task_selftest   (FAST=1 skips the solve)
"""
import json
import os
import sys
from types import SimpleNamespace

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + ('' if cond else '  ' + str(detail)[:400]))


from motors.solenoid_task_data import SEED_SOLENOID_TASKS  # noqa: E402
from motors.objects.solenoid_task.SolenoidTaskDefinition import SolenoidTaskDefinition  # noqa: E402
from motors.custom import campaign_solenoid as SOL1, campaign_solenoid_task as S  # noqa: E402

print('== task rows ==')
EST_KEYS = {'document', 'where', 'source', 'assumptions', 'why_estimate', 'replace_with', 'statement'}
check('five tasks: the latch pilot, the clock minute tick, the 3.5 V small clock tick, its 4:1 lever variant and the '
      'lever on the cited cell + no-microcontroller drive',
      [t['name'] for t in SEED_SOLENOID_TASKS] ==
      ['sol-task:latch-pilot', 'sol-task:clock-minute-tick', 'sol-task:clock-minute-tick-3v5',
       'sol-task:clock-minute-tick-3v5-lever4', 'sol-task:clock-minute-tick-cell-lever4'])
_cl4 = SEED_SOLENOID_TASKS[4]
check('the cell lever task: supply corners are the cell\'s stated 3.0-3.4 V, it names the cell and the pre-driver '
      'drive, its pulse levels are the crystal stages; the older tasks name no cell (unchanged behaviour)',
      _cl4['supply_v'] == 3.4 and abs(_cl4['supply_v'] * (1 - _cl4['supply_sag_frac']) - 3.0) < 1e-6
      and _cl4['cell_ref'] == 'cell:er14505-bobbin' and _cl4['driver_ref'] == 'drv:solenoid-hc-lowside-predriver'
      and json.loads(_cl4['search_bounds_json'])['pulse_on_ms']['levels'] == [15.625, 62.5]
      and all(t['cell_ref'] == '' for t in SEED_SOLENOID_TASKS[:4]))
_lv, _c35 = SEED_SOLENOID_TASKS[3], SEED_SOLENOID_TASKS[2]
check('the lever task: 1.5 mm plunger stroke, 4x the tick loads, a 0.005 N preload knob, each with its basis',
      _lv['stroke_mm'] == 1.5 and abs(_lv['load_high_n'] - 4 * _c35['load_high_n']) < 1e-12
      and abs(_lv['load_low_n'] - 4 * _c35['load_low_n']) < 1e-12
      and json.loads(_lv['reference_design_json'])['preload_N'] == 0.005
      and all(k in json.loads(_lv['basis_json']) for k in ('stroke_mm', 'load_low_n', 'load_high_n', 'preload_n')))
ok_basis = True
for t in SEED_SOLENOID_TASKS:
    b = json.loads(t['basis_json'])
    flat = json.dumps(b)
    for k in ('stroke_mm', 'return_force_min_n', 'life_actuations', 'insulation_limit_c'):
        if k not in flat:
            ok_basis = False
    for v in b.values():
        if isinstance(v, dict) and v.get('basis') == 'estimate' and set(v.get('based_on', {})) != EST_KEYS:
            ok_basis = False
check('every task value has a basis; an estimate carries all seven based_on keys', ok_basis)
import inspect  # noqa: E402
_src = inspect.getsource(SolenoidTaskDefinition)
check('the seed rows carry exactly the row class fields', all(
    ('self.%s = %s' % (k, k)) in _src for t in SEED_SOLENOID_TASKS for k in t))

print('== the search space ==')
check('axial parts take every recipe whose stack contains axial flux; the washer stack is not one of them',
      'insulated-washer-stack' not in S.role_candidates('pole_recipe')
      and 'insulated-iron-wire-bundle' in S.role_candidates('plunger_recipe'))
check('the end plates (radial flux) take the solid steel and the washer stack, never the axial wire bundle',
      S.role_candidates('plate_recipe') == ['solid-low-carbon-as-drawn', 'insulated-washer-stack'])
from experiment_optimization.motor_campaign_seed import (SEED_MOTOR_CAMPAIGNS, SEED_MOTOR_PARAMETERS,  # noqa: E402
                                                         SOLENOID_TASK_BLOCKS)
from experiment_optimization.custom import design_space as DS  # noqa: E402
check('two blocks per task (materials, geometry), each on the sol-2 adapter',
      len(SOLENOID_TASK_BLOCKS) == 2 * len(SEED_SOLENOID_TASKS) and all(
    c['adapter'] == 'motors.custom.campaign_solenoid_task:ADAPTER'
    for c in SEED_MOTOR_CAMPAIGNS if c['name'] in SOLENOID_TASK_BLOCKS))
_p35 = {p['name'].rsplit(':', 1)[1]: p for p in SEED_MOTOR_PARAMETERS
        if p['campaign_ref'] == 'exp:sol-task-clock-minute-tick-3v5-geometry'}
check('a task with its own search_bounds_json searches coil length and wire gauge (3.5 V clock, step 2)',
      _p35['coil_len_mm']['kind'] == 'numerical-continuous' and _p35['wire_d_mm']['kind'] == 'numerical-discrete'
      and json.loads(_p35['wire_d_mm']['values_json']) == [0.0799, 0.1007, 0.127, 0.1601]
      and _p35['supply_v']['role'] == 'condition' and json.loads(_p35['supply_v']['values_json']) == [3.15, 3.5],
      sorted(_p35))
_pl = [p['name'].rsplit(':', 1)[1] for p in sorted(SEED_MOTOR_PARAMETERS, key=lambda q: q['order'])
       if p['campaign_ref'] == 'exp:sol-task-latch-pilot-geometry' and p['role'] == 'design']
check('a task without bounds keeps the pilot block unchanged (plunger, window, pulse)',
      _pl == ['plunger_r_mm', 'window_depth_mm', 'pulse_on_ms'], _pl)
sizes = {}
for camp in SOLENOID_TASK_BLOCKS:
    ps = [SimpleNamespace(**p) for p in SEED_MOTOR_PARAMETERS if p['campaign_ref'] == camp]
    roles, bad = DS.split_roles(ps)
    C = next(c for c in SEED_MOTOR_CAMPAIGNS if c['name'] == camp)
    ds, why = DS.generate(roles['design'], C['max_candidates'])
    cl, _ = DS.corners(roles['condition'])
    sizes[camp] = (len(ds), len(cl), why)
check('each block generates its full product within its cap (no truncation) with 8 condition corners',
      all(n > 0 and nc == 8 and not w for n, nc, w in sizes.values()), sizes)

print('== gates ==')
LATCH = {'task': 'sol-task:latch-pilot'}
fx = S.resolve_fixed(None, LATCH)
g, der = S.gates({}, fx)
check('the latch task\'s reference design passes every gate', all(x['ok'] for x in g),
      [x for x in g if not x['ok']])
g1, der1 = SOL1.gates({'geometry': 'latch-r2', 'plunger_recipe': 'solid-low-carbon-as-drawn', 'yoke_recipe': 'solid',
                       'pulse': 'long'}, {})
check('the reference design winds the same coil as the sol-1 control (turns, layers, R20)',
      (der['winding']['turns'], der['winding']['layers'], round(der['winding']['r_20c_ohm'], 6)) ==
      (der1['winding']['turns'], der1['winding']['layers'], round(der1['winding']['r_20c_ohm'], 6)),
      (der['winding']['turns'], der1['winding']['turns']))
check('and the same eddy time constants (solid parts: the same formulas)',
      der['eddy_tau_s'] == der1['eddy_tau_s'], (der['eddy_tau_s'], der1['eddy_tau_s']))
g, _ = S.gates({'pulse_on_ms': 150.0}, fx)
check('a pulse above the task ceiling (150 > 100 ms) is refused at the task gate',
      any(x['gate'] == 'task pulse ceiling' and not x['ok'] for x in g))
g, _ = S.gates({'preload_N': 0.03}, fx)
check('a preload below the task\'s least return force (0.03 < 0.05 N) is refused',
      any(x['gate'] == 'return force' and not x['ok'] for x in g))
g, _ = S.gates({'plunger_r_mm': 4.0, 'window_depth_mm': 5.5}, fx)
check('a 4 mm plunger with a 5.5 mm window does not fit the 11 mm envelope radius',
      any(x['gate'] == 'envelope radius' and not x['ok'] for x in g), g)
g, _ = S.gates({'pole_recipe': 'insulated-washer-stack'}, fx)
check('a washer-stack pole (axial flux across the washers) is refused at orientation',
      any(x['gate'] == 'material orientation' and not x['ok'] for x in g))
g, _ = S.gates({'plunger_recipe': 'm400-50a-0.5-radial-normal'}, fx)
check('a commercial-order recipe still passes sourcing (keep the variant; localizability is shown, not gated)',
      all(x['ok'] for x in g), [x for x in g if not x['ok']])
CLOCK = S.resolve_fixed(None, {'task': 'sol-task:clock-minute-tick'})
g, _ = S.gates({}, CLOCK)
check('the clock task (no envelope, no return force stated) gates on its own values: those gates say not stated',
      all(x['ok'] for x in g) and any('not stated' in x['why'] for x in g if x['gate'] == 'return force'))

print('== the live task row ==')
row = SimpleNamespace(**dict(SEED_SOLENOID_TASKS[0], pulse_max_ms=40.0))
mgr = SimpleNamespace(objectTables={'SolenoidTaskDefinition': {'x': row}})
fx_live = S.resolve_fixed(mgr, LATCH)
g, _ = S.gates({}, fx_live)
check('an edited live task row (pulse ceiling 40 ms) is what the search uses: the 100 ms reference is now refused',
      fx_live['task_values']['pulse_max_ms'] == 40.0
      and any(x['gate'] == 'task pulse ceiling' and not x['ok'] for x in g))
check('the task values are part of the input version (an edit re-versions every result)',
      DS.input_version({}, fx_live, {}, S.VERSION) != DS.input_version({}, fx, {}, S.VERSION))
try:
    S.resolve_fixed(None, {'task': 'sol-task:nope'})
    check('an unknown task is refused', False)
except ValueError:
    check('an unknown task is refused', True)

if os.environ.get('FAST') != '1':
    print('== one screen solve: sol-2 at the reference = the sol-1 control ==')
    corner = {'load_N': 0.02, 'supply_v': 10.8, 'ambient_c': 40.0}
    r2 = S.screen({}, der, fx, corner, {})
    r1 = SOL1.screen({'geometry': 'latch-r2', 'plunger_recipe': 'solid-low-carbon-as-drawn', 'yoke_recipe': 'solid',
                      'pulse': 'long'}, der1, {}, corner, {})
    keys = ('energy_per_actuation_j', 'hot_spot_c', 'static_force_at_rest_n', 'seat_time_s', 'peak_current_a')
    def _same(a, b):
        if isinstance(a, float) and isinstance(b, float):
            return abs(a - b) <= 1e-9 * max(abs(a), abs(b), 1e-30)
        return a == b
    # the table positions are fractions of the task stroke (0.9 x 6 mm, not the literal 5.4 mm): equal to ~1e-11
    check('same energy, hot spot, rest force, seat times and peak current at the worst corner (to 1e-9)',
          r1.get('ok') and r2.get('ok') and all(_same(r1[k], r2[k]) for k in keys),
          {k: (r1.get(k), r2.get(k)) for k in keys} if r1.get('ok') and r2.get('ok') else (r1.get('error'),
                                                                                           r2.get('error')))

print('%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
