"""
@module gears.gears_selftest

gr-1 selftests. Everything asserted here is HAND-COMPUTED first:

  two-stage-spur-demo: 12t -> 36t (3:1), then 12t -> 48t (4:1).
    total ratio      = 3 x 4 = 12
    output speed     = 600 rpm / 12 = 50 rpm
    TWO external meshes reverse => output turns the SAME way as
      the input (sign +), which is the direction bug this suite
      exists to catch
    total efficiency = 0.975^2 = 0.950625
    output torque    = 0.01 Nm x 12 x 0.950625 = 0.11407500 Nm
    centre distance stage 1 = 1.0 x (12 + 36) / 2 = 24.0 mm

  clock-train-m0: 8t -> 240t (30:1), 10t -> 600t (60:1).
    rotor 30 rpm -> seconds shaft exactly 1 rpm (the seconds hand)
    -> minute shaft 1/60 rpm = ONE TURN PER HOUR. That is the
    acceptance arithmetic for gr-5: the clock is the instrument.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m
gears.gears_selftest
"""

import types

from gears.custom.gear_kinematics import (
    solve_train, train_catalog, type_catalog,
)
from gears.gear_seed import (
    SEED_GEAR_MESHES, SEED_GEAR_TRAINS, SEED_GEAR_TYPES,
    SEED_GEARS, SEED_SHAFT_NODES,
)

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}'
          + (f'  [{extra}]' if extra and not cond else ''))


def _mgr():
    def table(seed):
        return {s['name']: types.SimpleNamespace(**s) for s in seed}
    return types.SimpleNamespace(objectTables={
        'GearTypeDefinition': table(SEED_GEAR_TYPES),
        'GearTrainDefinition': table(SEED_GEAR_TRAINS),
        'GearDefinition': table(SEED_GEARS),
        'GearMeshDefinition': table(SEED_GEAR_MESHES),
        'ShaftNodeDefinition': table(SEED_SHAFT_NODES),
        'GearVerificationRun': {},
    })


mgr = _mgr()

print('== suite: the type taxonomy is DATA ==')
cat = type_catalog(mgr)
by_type = {t['name']: t for t in cat['types']}
check('eight gear types seeded', cat['count'] == 8,
      extra=str(cat['count']))
check('every type states BOTH ends of its efficiency band (no '
      'quietly-flattering midpoint)',
      all(t['efficiencyPrior'][0] is not None
          and t['efficiencyPrior'][1] is not None
          and t['efficiencyPrior'][0] <= t['efficiencyPrior'][1]
          for t in cat['types']))
check('the worm band is WIDE on purpose (0.30-0.90) — that spread '
      'is what decides whether a worm design is sane',
      by_type['worm']['efficiencyPrior'] == [0.30, 0.90])
check('internal (ring) meshes do NOT reverse direction; spur does',
      by_type['internal']['reversesDirection'] is False
      and by_type['spur']['reversesDirection'] is True)
check('worm can self-lock, spur cannot — a TYPE capability, never '
      'a per-design claim',
      by_type['worm']['canSelfLock'] is True
      and by_type['spur']['canSelfLock'] is False)
check('every type says how it would be MADE in our stack',
      all(t['makeabilityNote'] for t in cat['types']))
check('geometry gate honest: spur, helical, internal and '
      'planetary have a generator; the rest simulate but refuse '
      'to draw',
      by_type['spur']['geometryGenerator'] == 'involute-spur'
      and by_type['helical']['geometryGenerator']
      == 'involute-helical'
      and by_type['internal']['geometryGenerator']
      == 'involute-internal'
      and by_type['planetary']['geometryGenerator']
      == 'planetary-set'
      and by_type['worm']['geometryGenerator'] is None
      and 'NOT built' in by_type['worm']['geometryNote'])
check('chainability is explicit: spur/worm chain in gr-1, '
      'planetary and cycloidal do NOT (their algebra is gr-6)',
      by_type['spur']['chainable'] and by_type['worm']['chainable']
      and not by_type['planetary']['chainable']
      and not by_type['cycloidal']['chainable'])

print('== suite: the two-stage reduction (hand-computed) ==')
out = solve_train(mgr, 'two-stage-spur-demo')
check('solve ok', out.get('ok'), extra=str(out.get('refusal')))
check('total ratio is exactly 12 (3:1 x 4:1 — the compound shaft '
      'is what multiplies them)',
      abs(out['totalRatio'] - 12.0) < 1e-9,
      extra=str(out.get('totalRatio')))
check('output speed 600/12 = 50 rpm, POSITIVE: two external '
      'reversals cancel, so the output turns the same way as the '
      'input',
      abs(out['outputSpeedRpm'] - 50.0) < 1e-9,
      extra=str(out.get('outputSpeedRpm')))
check('total efficiency = 0.975^2 = 0.950625',
      abs(out['totalEfficiency'] - 0.950625) < 1e-9,
      extra=str(out.get('totalEfficiency')))
check('output torque = 0.01 x 12 x 0.950625 = 0.1140750 Nm',
      abs(out['outputTorqueNm'] - 0.11407500) < 1e-9,
      extra=str(out.get('outputTorqueNm')))
check('POWER CONSERVED: in = out + losses (no ratio invents '
      'torque, and the solve CHECKS rather than asserts)',
      out['power']['conserved'] is True,
      extra=str(out['power']))
check('the payload states the price of the ratio on the same line '
      'as the output torque',
      'speed given up' in out['power']['note'])
mid = next(s for s in out['shafts'] if s['shaft'] == 'shaft-mid')
check('the intermediate shaft is REVERSED (one mesh in), speed '
      '600/3 = 200 rpm',
      abs(abs(mid['speedRpm']) - 200.0) < 1e-9
      and mid['speedRpm'] < 0,
      extra=str(mid['speedRpm']))
check('compound shaft carries ONE speed for both its gears — that '
      'is what makes the stages multiply',
      abs(mid['ratioFromInput'] - 3.0) < 1e-9)
m1 = out['meshes'][0]
check('stage-1 centre distance = module x (N1+N2)/2 = 24.0 mm, '
      'derived and labelled',
      abs(m1['centreDistanceMm'] - 24.0) < 1e-9
      and 'derived' in m1['centreDistanceNote'],
      extra=str(m1['centreDistanceMm']))
check('mesh efficiency labelled NOT a prior when the row states '
      'it', m1['efficiencyIsPrior'] is False)
check('backlash ACCUMULATES down the train and is reported at the '
      'output (cast T0 parts have a lot of it)',
      out['outputBacklashMm'] > 0.3,
      extra=str(out.get('outputBacklashMm')))
check('quasi-static validity stated on every solve',
      'QUASI-STATIC' in out['validity']
      and 'Inertia' in out['validity'])

print('== suite: THE CLOCK TRAIN (verified against time) ==')
out = solve_train(mgr, 'clock-train-m0')
check('clock solve ok', out.get('ok'),
      extra=str(out.get('refusal')))
secs = next(s for s in out['shafts']
            if s['shaft'] == 'shaft-second')
check('the SECONDS shaft turns at exactly 1 rpm from a 30 rpm '
      'rotor (8t -> 240t = 30:1) — one turn per minute',
      abs(abs(secs['speedRpm']) - 1.0) < 1e-9,
      extra=str(secs['speedRpm']))
check('the MINUTE shaft turns once per HOUR (1/60 rpm) — the '
      'acceptance arithmetic for gr-5. Tight tolerance ON PURPOSE: '
      '9-dp rounding quantized this and the fix was the solver, '
      'not this number (the mag-3 rounding lesson)',
      abs(abs(out['outputSpeedRpm']) - (1.0 / 60.0)) < 1e-12,
      extra=str(out.get('outputSpeedRpm')))
check('over a full HOUR the minute shaft completes 1.000 turns to '
      'better than a milliturn — the clock IS the instrument',
      abs(abs(out['outputSpeedRpm']) * 60.0 - 1.0) < 1e-3,
      extra=str(abs(out['outputSpeedRpm']) * 60.0))
check('total clock ratio = 30 x 60 = 1800',
      abs(out['totalRatio'] - 1800.0) < 1e-9,
      extra=str(out.get('totalRatio')))
check('clock meshes use the type PRIOR band (no override) and say '
      'so loudly',
      all(m['efficiencyIsPrior'] for m in out['meshes'])
      and all('PRIOR' in m['efficiencyNote']
              for m in out['meshes']))
check('the clock train references its motor design, so gr-5 can '
      'drive it from the real torque curve',
      next(t for t in train_catalog(mgr)['trains']
           if t['name'] == 'clock-train-m0')['motorDesignRef']
      == 'clock-lavet-m0')

print('== suite: overrides + refusal ladder ==')
out = solve_train(mgr, 'two-stage-spur-demo', input_torque_nm=0.02,
                  input_speed_rpm=1200.0)
check('stated drive can be OVERRIDDEN (the door gr-5 drives a '
      'motor curve through): 2x torque and 2x speed scale through',
      abs(out['outputTorqueNm'] - 0.22815) < 1e-9
      and abs(out['outputSpeedRpm'] - 100.0) < 1e-9,
      extra=f"{out['outputTorqueNm']} / {out['outputSpeedRpm']}")
check('unknown train refuses by name',
      not solve_train(mgr, 'nope').get('ok'))

mgr2 = _mgr()
mgr2.objectTables['GearDefinition']['demo-pinion-a'].gear_type_ref \
    = 'planetary'
out = solve_train(mgr2, 'two-stage-spur-demo')
check('a type the solver cannot chain REFUSES with its ratio law '
      'named — guessing a ratio would be worse than refusing',
      not out.get('ok') and 'does not chain' in out['refusal']
      and 'N_ring' in out['suggestion']['evidence'])

mgr3 = _mgr()
mgr3.objectTables['GearDefinition']['demo-pinion-b'].shaft_ref \
    = 'shaft-orphan'
out = solve_train(mgr3, 'two-stage-spur-demo')
check('a disconnected train refuses (unreachable mesh named), '
      'never silently solves half of itself',
      not out.get('ok') and 'not reachable' in out['refusal'])

mgr4 = _mgr()
mgr4.objectTables['GearMeshDefinition']['demo-mesh-1'] \
    .driving_gear_ref = 'no-such-gear'
check('a mesh naming a missing gear refuses',
      not solve_train(mgr4, 'two-stage-spur-demo').get('ok'))

mgr5 = _mgr()
mgr5.objectTables['ShaftNodeDefinition'].pop('demo-shaft-mid')
out = solve_train(mgr5, 'two-stage-spur-demo')
check('an UNDECLARED shaft is a SUGGESTION, not a failure (the '
      'mag-3 flux-node rule): the train still solves',
      out.get('ok')
      and any('shaft-mid' in s['evidence']
              for s in out['suggestions']))

print('== suite: internal mesh direction + centre distance ==')
mgr6 = _mgr()
mgr6.objectTables['GearDefinition']['demo-wheel-a'].gear_type_ref \
    = 'internal'
mgr6.objectTables['GearMeshDefinition']['demo-mesh-1'] \
    .is_internal = True
out = solve_train(mgr6, 'two-stage-spur-demo')
mid = next(s for s in out['shafts'] if s['shaft'] == 'shaft-mid')
check('an INTERNAL mesh does not reverse: the mid shaft now turns '
      'the same way as the input (the classic silent bug, caught)',
      out.get('ok') and mid['speedRpm'] > 0,
      extra=str(mid['speedRpm']))
check('internal centre distance is a DIFFERENCE of pitch radii '
      '(18 - 6 = 12 mm), not a sum',
      abs(out['meshes'][0]['centreDistanceMm'] - 12.0) < 1e-9,
      extra=str(out['meshes'][0]['centreDistanceMm']))

print('== suite: significant-figure rounding (the bug that bit '
      'three times) ==')
from gears.custom.gear_kinematics import _sig  # noqa: E402

check('_sig keeps 12 significant figures at ANY scale — a clock '
      'speed and a micro-newton-metre survive the same call',
      _sig(1.0 / 60.0) == round(1.0 / 60.0, 13)
      and abs(_sig(4.3512345678901e-6) - 4.35123456789e-06)
      < 1e-20)
check('fixed-decimal rounding would have EATEN both (this is the '
      'comparison, kept as evidence rather than a memory)',
      round(1.0 / 60.0, 9) != _sig(1.0 / 60.0)
      and round(4.3512345678901e-6, 12) != _sig(4.3512345678901e-6))
check('degenerate inputs pass through instead of exploding',
      _sig(0.0) == 0.0 and _sig(None) is None
      and _sig('n/a') == 'n/a')

print('== suite: gr-5 THE MOTOR SPLICE ==')
from motors.motor_basis import SEED_MOTOR_DESIGNS  # noqa: E402
from magnetics.magnet_seed import (  # noqa: E402
    SEED_MAGNETIC_POWDERS, SEED_MATERIAL_OPTIONS, SEED_USE_ROLES,
)
from gears.custom.gear_motor import motor_driven_train  # noqa: E402

mgr7 = _mgr()
for cls, seed in (('MotorDesignDefinition', SEED_MOTOR_DESIGNS),
                  ('MaterialUseRole', SEED_USE_ROLES),
                  ('MagneticMaterialOption', SEED_MATERIAL_OPTIONS),
                  ('MagneticPowderDefinition', SEED_MAGNETIC_POWDERS)):
    mgr7.objectTables[cls] = {s['name']:
                              types.SimpleNamespace(**s)
                              for s in seed}

out = motor_driven_train(mgr7, 'clock-train-m0')
check('M0 drives its clock train: speed is EXACT (30 rpm from a '
      '1 Hz Lavet pulse), not an assumption',
      out.get('ok') and abs(out['inputSpeedRpm'] - 30.0) < 1e-9
      and 'EXACT' in out['speedBasis'],
      extra=str(out.get('refusal') or out.get('inputSpeedRpm')))
check('and it still lands one turn per hour at the minute shaft — '
      'motor + gears agreeing on the clock',
      abs(abs(out['envelope'][0]['outputSpeedRpm'])
          - (1.0 / 60.0)) < 1e-12,
      extra=str(out['envelope'][0]['outputSpeedRpm']))
check('the stepper\'s torque is called what it is (a co-energy '
      'AMPLITUDE, not a continuous rating) instead of being '
      'quietly used as one',
      'co-energy' in out['torqueBasis']
      and 'not a continuous rating' in out['torqueBasis'])

out = motor_driven_train(mgr7, 'two-stage-spur-demo',
                         design_name='reluctance-6s4p-m1')
check('M1 drives the demo train: torque envelope carries mean, '
      'peak AND worst-case-in-curve — never one flattering number',
      out.get('ok')
      and {e['point'] for e in out['envelope']}
      == {'mean', 'peak', 'worst-case-in-curve'},
      extra=str(out.get('refusal')))
check('SPEED is honestly an ASSUMPTION for M1 (quasi-static sim '
      'does not predict it) and the payload says so',
      'ASSUMED' in out['speedBasis']
      and 'does NOT predict speed' in out['speedBasis'])
check('output torque = motor mean x 12 x 0.950625 (the ratio '
      'transforms torque EXACTLY even when speed cannot)',
      abs(next(e['outputTorqueNm'] for e in out['envelope']
               if e['point'] == 'mean')
          - out['motor']['meanTorqueNm'] * 12.0 * 0.950625) < 1e-15)
check('THE PRICE OF THE RATIO is always shown: speed divided, '
      'efficiency multiplier, backlash added',
      out['priceOfTheRatio']['speedDividedBy'] == 12.0
      and out['priceOfTheRatio']['efficiencyMultiplier'] < 1.0
      and out['priceOfTheRatio']['backlashAddedMm'] > 0)
check('the motor\'s own mu~2 smallness watermark travels through '
      'the splice', 'SMALL' in out['motor']['motorValidity'])

out = motor_driven_train(mgr7, 'two-stage-spur-demo',
                         design_name='reluctance-6s4p-m1',
                         required_output_torque_nm=1e-9)
check('a duty the machine meets everywhere reads met',
      out['duty']['met'] is True)
out = motor_driven_train(mgr7, 'two-stage-spur-demo',
                         design_name='reluctance-6s4p-m1',
                         required_output_torque_nm=1.0)
check('an impossible duty is UNMET with the binding constraint '
      'named and the multiplier stated (motor torque, or ratio '
      'paid for in speed)',
      out['duty']['met'] is False
      and out['duty']['bindingConstraint'] == 'motor-torque'
      and 'more ratio' in out['duty']['note'])
peak = next(e['outputTorqueNm'] for e in out['envelope']
            if e['point'] == 'peak')
worst = next(e['outputTorqueNm'] for e in out['envelope']
             if e['point'] == 'worst-case-in-curve')
out2 = motor_driven_train(
    mgr7, 'two-stage-spur-demo', design_name='reluctance-6s4p-m1',
    required_output_torque_nm=(peak + worst) / 2.0)
check('a duty met only at PEAK is honestly treated as unmet — the '
      'machine would stall at the wrong rotor angle',
      out2['duty']['met'] is False
      and out2['duty']['bindingConstraint'] == 'motor-torque-ripple'
      and 'stall' in out2['duty']['note'])
check('friction/seal-drag/starting torque named as NOT in the '
      'comparison', 'not modeled' in out2['duty']['unmodeled']
      or 'NOT in this comparison' in out2['duty']['unmodeled'])

out = motor_driven_train(mgr7, 'two-stage-spur-demo')
check('a train with no motor named (and none given) refuses with '
      'the knob',
      not out.get('ok')
      and out['suggestion']['knob'].endswith('motor_design_ref'))
out = motor_driven_train(mgr, 'clock-train-m0')
check('with motors absent from the object tree, the splice refuses '
      'by name instead of crashing',
      not out.get('ok') and 'motors module' in out['refusal'])

print('== suite: gr-6 planetary + the clock-face question ==')
from gears.custom.planetary import (  # noqa: E402
    PLANETARY_CONFIGURATIONS, clock_face_sizing,
    motion_works_ratio, planetary_ratio,
)

pl = planetary_ratio(12, 132, 'ring-fixed')
check('the planetary ratio table gr-1 refused to guess is now '
      'DATA: ring-fixed gives 1 + N_ring/N_sun = 12:1',
      pl['ok'] and abs(pl['ratio'] - 12.0) < 1e-9
      and pl['held'] == 'ring')
check('and WHICH member is held changes both the ratio AND the '
      'direction — carrier-fixed REVERSES, which is a design '
      'outcome not a bookkeeping detail',
      planetary_ratio(12, 132, 'carrier-fixed')['ratio'] < 0
      and PLANETARY_CONFIGURATIONS['carrier-fixed']['direction']
      == 'REVERSED')
check('buildability is checked, not assumed: the planet must fit '
      'the annulus as a WHOLE tooth count, and equally spaced '
      'planets only mesh if (ring+sun) divides by the planet count',
      pl['buildable'] and pl['planetTeeth'] == 60
      and not planetary_ratio(12, 133, 'ring-fixed')['geometryOk'])

mw = motion_works_ratio()
check('THE HONEST COMPARISON: the classical motion works reaches '
      'the SAME exact 12:1 from two small meshes and is already '
      'CONCENTRIC — the hour wheel is a tube over the cannon '
      'pinion, which is the thing a planetary would have been '
      'chosen for',
      mw['exact12'] and mw['concentric']
      and 'TUBE' in mw['why'])
check('while the single-stage planetary needs a ring 11x the sun '
      'diameter to do it — the size argument, stated as a number',
      '11' in pl['sizeNote'])

sz = clock_face_sizing(mgr, 'clock-train-m0')
check('THE SIZING ANSWER IS COMPUTED from our own torque: at '
      '~1.7e-3 Nm the longest drivable hand is ~120 mm, i.e. a '
      'face about 260 mm — a WALL CLOCK, not a tower clock',
      sz['ok'] and 100 <= sz['maxHandLengthMm'] <= 150
      and 'WALL CLOCK' in sz['verdict'],
      extra=str(sz.get('maxFaceDiameterMm')))
check('the sweep shows the limit being crossed rather than just '
      'the answer: a 100 mm hand clears it, a 200 mm hand does not',
      any(r['drivable'] for r in sz['sweep']
          if r['handLengthMm'] == 100)
      and not any(r['drivable'] for r in sz['sweep']
                  if r['handLengthMm'] == 200))
cb = clock_face_sizing(mgr, 'clock-train-m0', counterbalanced=True)
check('COUNTERBALANCING more than doubles the drivable face — '
      'which is exactly why large dials use counterweighted hands',
      cb['maxFaceDiameterMm'] > sz['maxFaceDiameterMm'] * 2,
      extra=f"{sz['maxFaceDiameterMm']} -> "
            f"{cb['maxFaceDiameterMm']}")
check('stiction is named as the real-world limit a stepper faces '
      'EVERY step, and not modelled here',
      'stiction' in sz['honesty'])

print('\n-- gr-4: the isolated gear-train scene --')
import json as _gsj                                  # noqa: E402

from gears.gear_scene_seed import (                       # noqa: E402
    SEED_GEAR_SIM_SPACES, SEED_TRAIN_GEAR_SHAPES, SHAFT_X,
    SHAPE_OF_GEAR, TRAIN_BODIES, gear_scene_replay,
)
from gears.gear_seed import SEED_GEARS               # noqa: E402

_shape_by = {s['name']: s for s in SEED_TRAIN_GEAR_SHAPES}
_gear_by = {g['name']: g for g in SEED_GEARS}
check('TWO MODULES AGREE: every train gear shape restates its '
      'GearDefinition row exactly (teeth + module) — drawn train '
      'and solved train cannot drift apart',
      all(_gsj.loads(_shape_by[shape]['parameters_json'])['teeth']
          == _gear_by[gear]['teeth']
          and _gsj.loads(
              _shape_by[shape]['parameters_json'])['module']
          == _gear_by[gear]['module_mm']
          for gear, shape in SHAPE_OF_GEAR.items()))
check('shaft x-positions ARE the solved centre distances '
      '((8+240)m/2 = 37.2; +(10+600)m/2 = 128.7)',
      abs(SHAFT_X['shaft-second'] - (8 + 240) * 0.3 / 2) < 1e-9
      and abs(SHAFT_X['shaft-minute']
              - (37.2 + (10 + 600) * 0.3 / 2)) < 1e-9)
check('the scene shares exactly ONE body with the motor (the '
      'driving pinion) — plus the hands it exists to move',
      [b for b in TRAIN_BODIES if 'pinion' in b
       and TRAIN_BODIES[b][1] == 'shaft-rotor']
      == ['driving-pinion']
      and len(_gsj.loads(SEED_GEAR_SIM_SPACES[0]['definition'])
              ['freestanding']) == 6
      and {'second-hand', 'minute-hand'} <= set(TRAIN_BODIES))
_rep = gear_scene_replay(mgr, 'clock-train-m0', time_scale=60.0)
check('replay rides the SOLVE: rotor 30 rpm, seconds shaft '
      'lands at |1| rpm, minute at |1/60| — signs from the solve',
      _rep['ok']
      and abs(abs(next(b['trueRpm'] for b in _rep['bodies']
                       if b['body'] == 'driving-pinion')) - 30)
      < 1e-6
      and abs(abs(next(b['trueRpm'] for b in _rep['bodies']
                       if b['body'] == 'second-wheel')) - 1) < 1e-6
      and abs(abs(next(b['trueRpm'] for b in _rep['bodies']
                       if b['body'] == 'minute-wheel')) - 1 / 60)
      < 1e-6, extra=str(_rep.get('bodies')))
check('the time scale is NAMED in the payload (kinematic replay, '
      'not a drawn animation)',
      _rep['timeScale'] == 60.0 and 'time' in _rep['note'])
check('an unknown train refuses honestly',
      not gear_scene_replay(mgr, 'train-nope')['ok'])

print('\n-- a planetary set as shapes (placement, measured) --')
from gears.custom.planetary_geometry import (            # noqa: E402
    planetary_fit, planetary_layout, planetary_shape_rows,
)

_lay = planetary_layout(18, 54, 3, module=1.5)
check('the placement follows the ratio rules: 18 / 54 with 3 '
      'planets gives 18-tooth planets on a 27 mm circle, ratio 4',
      _lay['ok'] and _lay['planetTeeth'] == 18
      and abs(_lay['centerDistance'] - 27.0) < 1e-9
      and abs(_lay['ratioRingFixed'] - 4.0) < 1e-9
      and len(_lay['planets']) == 3)
check('a set the tooth rules forbid is refused with the rule '
      '(never drawn anyway)',
      not planetary_layout(18, 55, 3)['ok']
      and 'WHOLE number' in planetary_layout(18, 55, 3)['refusal'])
_KW = dict(module=1.5, face_width=10.0, rim_thickness=4.0)
_full = planetary_shape_rows('pt', 18, 54, 3, **_KW)
check('full-height ring teeth on this set are refused with the '
      'addendum that clears the planet (derived, not tuned)',
      not _full['ok']
      and 'ring_addendum_coeff <= 0.85' in _full['refusal'],
      str(_full.get('refusal')))
_tight = planetary_shape_rows('pt', 18, 54, 3,
                              ring_addendum_coeff=0.85, **_KW)
_fits = [planetary_fit(_tight['rows'], roll_deg=r)
         for r in (0.0, 7.7)]
check('MEASURED with no clearance: the teeth of every meshing '
      'pair touch and nowhere overlap (within 2 micrometres of '
      'drawing error), as placed and rolled on',
      _tight['ok'] and len(_tight['rows']) == 5
      and all(abs(p['gap']) < 2e-3
              for f in _fits for p in f['pairs']),
      str([f['minGap'] for f in _fits]))
_C = 0.2
_set = planetary_shape_rows('pt', 18, 54, 3, fit_clearance=_C,
                            helix_angle_deg=25.0, herringbone=True,
                            ring_addendum_coeff=0.85, **_KW)
_fits = [planetary_fit(_set['rows'], at=a, roll_deg=r)
         for a, r in ((0.5, 0.0), (0.0, 0.0), (0.2, 41.0))]
check('MEASURED on a herringbone set cut with 0.2 clearance: '
      'every pair shows 2 x 0.2 between flanks at mid-face, at '
      'the bottom face and rolled 41 degrees on — so the lean '
      'of each member is the right hand',
      _set['ok'] and all(abs(p['gap'] - 2 * _C) < 3e-3
                         for f in _fits for p in f['pairs']),
      str([(f['minGap'], max(p['gap'] for p in f['pairs']))
           for f in _fits]))
_p = {r['name']: _gsj.loads(r['parameters_json'])
      for r in _set['rows']}
check('hands: sun one way, planets and ring the other; the ring '
      'row is the internal kind; planets carry their turn',
      _p['pt-sun']['helix_angle_deg'] == 25.0
      and _p['pt-planet-2']['helix_angle_deg'] == -25.0
      and _p['pt-ring']['helix_angle_deg'] == -25.0
      and _p['pt-ring']['kind'] == 'internal'
      and _p['pt-planet-2']['rotation_deg'] != 0)
_wrong = [dict(r) for r in _set['rows']]
for _r in _wrong:
    if _r['name'] == 'pt-planet-1':
        _q = _gsj.loads(_r['parameters_json'])
        _q['rotation_deg'] += 5.0
        _r['parameters_json'] = _gsj.dumps(_q)
check('the measurement is not blind: one planet turned 5 degrees '
      'out of place shows as overlap',
      planetary_fit(_wrong)['overlap'] is True)
check('five planets that would touch each other are refused',
      (lambda q: not q['ok'] and 'side by side' in q['refusal'])(
          planetary_shape_rows('pt', 20, 70, 5, module=1.0,
                               face_width=6.0, rim_thickness=3.0,
                               ring_addendum_coeff=0.8)))
check('a low-count member is refused with its own knob (the '
      'sun\'s undercut), naming the member',
      (lambda q: not q['ok'] and q.get('member') == 'pt-sun'
       and 'UNDERCUT' in q['refusal'])(
          planetary_shape_rows('pt', 8, 32, 4, module=2.8,
                               face_width=2.4, rim_thickness=3.0)))
_knurl = {'rim_relief': 'knurl', 'rim_relief_depth': 0.8,
          'rim_relief_count': 48}
_tex = planetary_shape_rows('pt', 18, 54, 3, ring_relief=_knurl,
                            ring_addendum_coeff=0.85, **_KW)
check('a relief on the outside of the ring is stated once on the '
      'set: only the ring row carries it, the derived block says '
      'what wall is left, and the teeth still touch as before',
      _tex['ok']
      and [r['name'] for r in _tex['rows']
           if 'rim_relief' in r['parameters_json']] == ['pt-ring']
      and abs(_tex['derived']['pt-ring']['reliefWallLeft'] - 3.2)
      < 1e-6
      and all(abs(p['gap']) < 2e-3
              for p in planetary_fit(_tex['rows'])['pairs']),
      str(_tex.get('refusal')))
check('a relief deeper than the ring wall is refused, naming the '
      'ring and the knob',
      (lambda q: not q['ok'] and q.get('member') == 'pt-ring'
       and 'rim_relief_depth' in q['refusal'])(
          planetary_shape_rows(
              'pt', 18, 54, 3, ring_addendum_coeff=0.85,
              ring_relief={**_knurl, 'rim_relief_depth': 4.0},
              **_KW)))

# ---- the core fit: what goes into the centre decides the set ----
from gears.custom.core_fit import (                      # noqa: E402
    core_fit, planetary_for_core_fit, ring_inner_diameter,
)
check('a US ring size is its cited inner diameter (7 = 17.3 mm, '
      '10 = 19.8 mm), and the ISO size is the circumference',
      abs(ring_inner_diameter(7) - 17.32) < 0.01
      and abs(ring_inner_diameter(10) - 19.76) < 0.01
      and abs(core_fit({'kind': 'finger-ring',
                        'iso_circumference_mm': 54.4})['holeMm']
              - 17.32) < 0.01)
_cf = core_fit({'kind': 'finger-ring', 'us_size': 7, 'ease_mm': 0.2})
check('the ease is added across the hole and the bore knob is the '
      'radius of the result',
      _cf['ok'] and abs(_cf['holeMm'] - (_cf['nominalMm'] + 0.2))
      < 1e-3 and abs(_cf['bore']['bore_radius'] - _cf['holeMm'] / 2)
      < 1e-4 and _cf['label'] == 'ring size US 7')
_hx = core_fit({'kind': 'hex-bit', 'across_flats_mm': 6.35})
check('a hex bit asks for a six-sided bore and reaches out to its '
      'corners; a shaft asks for a round one',
      _hx['bore'] == {'bore_sides': 6, 'bore_across_flats': 6.35}
      and abs(_hx['reach'] - 3.666174) < 1e-5
      and core_fit({'kind': 'round-shaft', 'diameter_mm': 8})['bore']
      == {'bore_radius': 4.0})
check('refusals name the knob: unknown kind, a ring size off the '
      'chart, two sizes at once, negative ease',
      'kind must be' in core_fit({'kind': 'peg'})['refusals'][0]
      and 'quarter sizes' in core_fit(
          {'kind': 'finger-ring', 'us_size': 7.1})['refusals'][0]
      and 'states its size once' in core_fit(
          {'kind': 'finger-ring', 'us_size': 7,
           'diameter_mm': 17})['refusals'][0]
      and 'ease_mm' in core_fit(
          {'kind': 'round-shaft', 'diameter_mm': 8,
           'ease_mm': -1})['refusals'][0])
_ck = dict(module=1.0, wall=2.0, face_width=8.0, rim_thickness=3.0,
           helix_angle_deg=25.0, herringbone=True, fit_clearance=0.2)
_small = planetary_for_core_fit(
    'cf', {'kind': 'finger-ring', 'us_size': 2.5, 'ease_mm': 0.2},
    **_ck)
_large = planetary_for_core_fit(
    'cf', {'kind': 'finger-ring', 'us_size': 11, 'ease_mm': 0.2},
    **_ck)
check('a set is sized by its core: a larger finger gets a larger '
      'centre gear, each the fewest teeth that keep the wall',
      _small['ok'] and _large['ok']
      and _small['chosen']['sunTeeth'] == 21
      and _large['chosen']['sunTeeth'] == 30
      and _small['chosen']['wall'] >= 2.0
      and any('of wall' in w for w in _large['passedOver']),
      str((_small.get('chosen'), _large.get('chosen'))))
check('the chosen set can be assembled, shortens the ring teeth to '
      'the height the set names, and its sun row carries the hole',
      (_large['chosen']['sunTeeth'] + _large['chosen']['ringTeeth'])
      % 3 == 0 and _large['chosen']['ringAddendumCoeff'] < 1.0
      and abs(_gsj.loads(_large['rows'][0]['parameters_json'])
              ['bore_radius'] - _large['coreFit']['holeMm'] / 2)
      < 1e-4)
_cfit = planetary_fit(_small['rows'])
check('the sized set meshes as stated: every gap is twice the '
      'clearance',
      (lambda f: all(abs(p['gap'] - 0.4) < 3e-3
                     for p in f['pairs']))(_cfit),
      str(_cfit['pairs']))
_hexset = planetary_for_core_fit(
    'cf', {'kind': 'hex-bit', 'across_flats_mm': 6.35}, **_ck)
check('a hex bit as the core gives a set whose sun has the '
      'six-sided bore',
      _hexset['ok'] and _gsj.loads(
          _hexset['rows'][0]['parameters_json'])['bore_sides'] == 6)
check('a core no centre gear can hold refuses, naming the knobs',
      (lambda q: not q['ok'] and 'raise module' in q['refusal'])(
          planetary_for_core_fit(
              'cf', {'kind': 'round-shaft', 'diameter_mm': 80},
              max_sun_teeth=40, **_ck)))

failed = _results.count(False)
print(f'\n{len(_results) - failed}/{len(_results)} checks passed')
raise SystemExit(1 if failed else 0)
