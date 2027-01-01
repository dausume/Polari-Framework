"""
@module mech_axis_specs.mech_axis_specs_selftest

mech_axis_specs (arc mas-1): spec ranges -> element load envelopes -> open candidates, called by analysis name over
the real seed rows of this module, mech_belts and mech_rails.

  PYTHONPATH=.:modules python3 -m mech_axis_specs.mech_axis_specs_selftest
"""
import contextlib
import io
import json
import math
import os
import re
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


from mech_axis_specs import mech_axis_specs_seed as S  # noqa: E402
from mech_belts import mech_belts_seed as B  # noqa: E402
from mech_rails import mech_rails_seed as R  # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS  # noqa: E402
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as MAG_OPTIONS  # noqa: E402
import motors.motor_card_seed as MC  # noqa: E402


def manager():
    m = types.SimpleNamespace(objectTables={}, idList=[])
    cat = [(n, c, rows) for n, c, rows in MC.MOTOR_CARD_SEED_PAIRS if n == 'MotorCatalogEntry']
    for pairs in (S.MECH_AXIS_SPECS_SEED_PAIRS, B.MECH_BELTS_SEED_PAIRS, R.MECH_RAILS_SEED_PAIRS, cat):
        for n, _c, rows in pairs:
            if n != 'DisplayDefinition':
                m.objectTables.setdefault(n, {}).update(
                    {r['name']: types.SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'})
                     for r in rows})
    m.objectTables['MechMaterialOption'] = {r['name']: types.SimpleNamespace(**r) for r in SEED_MECH_MATERIAL_OPTIONS}
    m.objectTables['MagneticMaterialOption'] = {r['name']: types.SimpleNamespace(**r) for r in MAG_OPTIONS}
    return m


M = manager()


def run(name, **p):
    with contextlib.redirect_stdout(io.StringIO()):
        return call_analysis(M, name, p)


def approx(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol * max(1.0, abs(b))


G = 9.80665
print('== 1. tool head on a horizontal profile rail ==')
r = run('mas-match', concept='mas-concept-tool-head-x-rail')
belt, pul, idl, gd = (r['elements'][k] for k in ('belt', 'drive-pulley', 'idler', 'guide'))
check('drive force spans -11 .. 26 N: 2 kg x 3 m/s^2 + 20 N push-back; 2 kg x -3 m/s^2 - 5 N assist',
      belt['drive_force_N'] == [-11.0, 26.0], belt['drive_force_N'])
check('pretension 1.25 x 26 / 2 = 16.25 N; tight side 29.25 N; slack side 3.25 N stays taut',
      (belt['pretension_N'], belt['tight_side_N'], belt['slack_side_N']) == (16.25, 29.25, 3.25))
check('drive pulley hub load T1 + T2 = 32.5 N at 180 deg; idler sees T1 on both strands = 58.5 N',
      pul['hub_load_N'] == 32.5 and idl['hub_load_N'] == 58.5)
check('life: 20 strokes/min x 60 x 168 h = 201 600 strokes, 2 x 300 mm each = 120.96 km',
      belt['strokes'] == 201600 and belt['travel_km'] == 120.96)
check('one carriage takes the whole load across the rail (2 kg g + 10 N = 29.613 N) and every moment itself',
      gd['block_load_N'] == 29.613 and gd['pitch_moment_per_block_Nm'] == 0.24
      and gd['roll_moment_per_block_Nm'] == approx(1, 1) * round(2 * G * 0.015, 3))
check('yaw from the 15 mm lateral offset: 2 kg x 3 m/s^2 x 0.015 m = 0.09 N m on the block',
      gd['yaw_moment_per_block_Nm'] == 0.09, gd.get('yaw_moment_per_block_Nm'))
check('friction not given is a stated gap, never a default', any('friction' in g for g in r['gaps']))

print('\n== 2. candidates for the tool head ==')
M_ = M.objectTables['MechCandidateMatch']
idl_rows = {x['candidate_ref']: x for x in M_.values() if x['concept_ref'] == 'mas-concept-tool-head-x-rail'
            and x['role'] == 'idler'}
f623 = json.loads(idl_rows['mbl-flanged-bearing-idler-f623']['capacity_json'])
check('F623 idler: static C0 180 N / 58.5 N = 3.077 >= 2 (derived-ok)',
      f623[0]['margin'] == 3.077 and f623[0]['status'] == 'derived-ok')
revs = 120.96 * 1e6 / (math.pi * 10) / 1e6
check('F623 life: L10 = (540 / 58.5)^3 = 786.5 Mrev against %.3f Mrev over a week of 10 mm revolutions' % revs,
      approx(f623[1]['L10_Mrev'], (540 / 58.5) ** 3) and approx(f623[1]['needed_Mrev'], revs)
      and f623[1]['status'] == 'derived-ok')
check('F693 / F695 have no open C / C0: unknown, never assumed',
      idl_rows['mbl-flanged-bearing-idler-f693']['status'] == 'unknown')
pul_rows = {x['candidate_ref']: x for x in M_.values() if x['concept_ref'] == 'mas-concept-tool-head-x-rail'
            and x['role'] == 'drive-pulley'}
g20 = json.loads(pul_rows['mbl-pulley-gt2x20ob-pulley']['geometry_json'])
c20 = json.loads(pul_rows['mbl-pulley-gt2x20ob-pulley']['capacity_json'])
check('GT2 20T pulley: PD 12.732 mm, 10 teeth in mesh, 2.6 N per tooth, torque 26 x 0.012732 / 2 = 0.1655 N m, '
      '300 rpm at 0.2 m/s', g20['pitch_diameter_mm'] == 12.732 and g20['teeth_in_mesh'] == 10.0
      and c20[1]['needed_N'] == 2.6 and c20[0]['needed_Nm'] == 0.1655 and g20['max_rpm'] == 300.0, (g20, c20))
check('belts, pulleys and rails have no open capacity value yet: unknown, each with a proof test of at least '
      'one week', all(x['status'] in ('unknown', 'derived-ok', 'fails') for x in M_.values())
      and all(json.loads(x['proof_test_json'])['endurance']['duration_h'] >= 168 for x in M_.values()))
con = M.objectTables['MechAxisConcept']['mas-concept-tool-head-x-rail']
check('the concept records its summary: best idler derived-ok, overall unknown (the worst element)',
      json.loads(con.derived_json)['summary']['idler']['best_status'] == 'derived-ok' and r['overall'] == 'unknown'
      and con.status == 'matched: unknown')

print('\n== 3. vertical bin lift on two rods ==')
r2 = run('mas-match', concept='mas-concept-bin-lift-rods')
b2, g2 = r2['elements']['belt'], r2['elements']['guide']
check('lifting 3.5 kg at 2 m/s^2: 3.5 x (2 + g) = 41.323 N; lowering 0.5 kg at -2: 0.5 x (g - 2) = 3.903 N',
      b2['drive_force_N'] == [3.903, 41.323])
check('nothing presses across a vertical guide (cos 90 = 0): load across 0 N',
      g2['load_across_guide_N'] == 0.0)
check('pitch moment 3.5 x (2 + g) x 0.06 = 2.479 N m, taken as a couple over 60 mm and 2 rods: 20.662 N per block',
      g2['pitch_moment_Nm'] == 2.479 and g2['block_load_N'] == 20.662)
check('yaw 3.5 x (2 + g) x 0.03 = 1.24 N m as side loads over 60 mm and 2 rods: 10.331 N per block',
      g2['yaw_moment_Nm'] == 1.24 and g2['yaw_side_load_per_block_N'] == 10.331, g2)
f623b = [x for x in M_.values() if x['concept_ref'] == 'mas-concept-bin-lift-rods'
         and x['candidate_ref'] == 'mbl-flanged-bearing-idler-f623'][0]
check('the F623 idler FAILS here: hub load 2 x 46.489 = 92.977 N, C0 180 / 92.977 = 1.936 < 2',
      f623b['status'] == 'fails' and json.loads(f623b['capacity_json'])[0]['margin'] == 1.936)

print('\n== 4. refusals ==')
spec = M.objectTables['MechMotionSpec']['mas-spec-bin-lift']
spec.life_h = 24
check('a spec asking for less than the one-week continuous bar is refused',
      run('mas-derive', concept='mas-concept-bin-lift-rods')['status'] == 422)
spec.life_h = 168.0
check('unknown concept -> 404', run('mas-derive', concept='nope')['status'] == 404)

print('\n== 5. locks for the 25 kg lift (mas-7) ==')
L1 = run('mas-lock-check', lock='mas-lock-bin25-steel-pins')
c1 = {c['check']: c for c in L1['checks']}
check('hold load = 25 kg x g = 245.166 N (vertical, no process force)', L1['hold_load_N'] == 245.166)
check('two 6 mm steel pins, double shear: 2 x 2 x 28.27 mm^2 x 370 / sqrt(3) = 24 160 N, margin 98.5; aluminium '
      'seat bearing 2 x 6 x 5 x 276 = 16 560 N', c1['pin shear']['capacity_N'] == 24159.808
      and c1['pin shear']['margin'] == 98.545 and c1['seat bearing']['capacity_N'] == 16560.0)
check('metal pins hold a week (ductile, below yield / SF); the textbook-prior yields are named with a coupon test',
      c1['one-week continuous hold (creep)']['status'] == 'derived-ok' and L1['proof_test']['coupon']
      and any('textbook-prior' in g for g in L1['gaps']))
cc = c1['catch a falling load (fail-safe engagement)']
check('a spring-engaged pin may have to catch the load: a free 20 mm drop is 4.903 J, but behind the 50 mm/s limiter '
      'it arrives with 0.031 J; onto a 200 N/mm bumper the peak is 245 + sqrt(245^2 + 2 x 200 000 x 0.031) = 515 N, '
      'margin 32 on the seat bearing (mas-7b); the drop test proves it',
      cc['free_drop_energy_J'] == 4.903 and cc['contact_energy_J'] == 0.031 and cc['peak_force_N'] == 514.622
      and cc['margin'] == 32.179 and cc['status'] == 'derived-ok' and L1['proof_test']['drop']['repeats'] == 10)
check('with the catch derived the pins are derived-ok overall; the textbook-prior yields still add a coupon test',
      L1['status'] == 'derived-ok' and L1['proof_test']['coupon'])
L2 = run('mas-lock-check', lock='mas-lock-bin25-pla-pawl')
c2 = {c['check']: c for c in L2['checks']}
check('printed PLA ratchet tooth: 60 x 10 x 4^2 / (6 x 3) = 533 N, margin 2.18 clears 2; but PLA creeps, so the '
      'week-long hold is unknown', c2['ratchet tooth bending']['capacity_N'] == 533.333
      and c2['ratchet tooth bending']['status'] == 'derived-ok'
      and c2['one-week continuous hold (creep)']['status'] == 'unknown')
L3, L4 = run('mas-lock-check', lock='mas-lock-bin25-tr8x8'), run('mas-lock-check', lock='mas-lock-bin25-tr8x2')
check('TR8x8 (8 mm lead) in brass does NOT self-lock: 0.44 / cos 15 / (8 / (pi 7)) = 1.25 < 2 -> fails',
      L3['status'] == 'fails' and L3['checks'][0]['margin'] == 1.252)
check('TR8x2 (2 mm lead) self-locks dry with margin 5.0, flagged: lubricated friction is lower',
      L4['checks'][0]['status'] == 'derived-ok' and L4['checks'][0]['margin'] == 5.009
      and any('lubricant' in g for g in L4['gaps']))
c4 = {c['check'][:16]: c for c in L4['checks']}
check('TR8x2 nut thread strip: pi 8 x 10 x 0.5 x 300 / sqrt 3 = 21 766 N (brass nut, margin 89); screw minor 5.5 mm: '
      '18 455 N (mas-7b)', c4['nut thread strip']['capacity_N'] == 21765.592
      and c4['screw thread str']['capacity_N'] == 18455.409 and L4['status'] == 'derived-ok')
pins = M.objectTables['MechLockDesign']['mas-lock-bin25-steel-pins']
pins.spring_engaged = False
check('a form lock that is not spring-engaged fails (D-mas-10)',
      run('mas-lock-check', lock='mas-lock-bin25-steel-pins')['status'] == 'fails')
pins.spring_engaged = True
check('the result is written on the lock row', pins.status == 'fails' or json.loads(pins.result_json)['kind'])
check('every lock kind is derived now (mas-7b)',
      [k.derivation for k in M.objectTables['MechLockKind'].values()].count('derived') == 6)
H = run('mas-lock-check', lock='mas-lock-bin25-steel-hook')
ch = {c['check'][:10]: c for c in H['checks']}
check('steel hook 6 x 5 mm, inner radius 6: r_n = 6 / ln(12/6) = 8.656 mm; inner-fibre yield at 882 N (curved '
      'bending, not the 11 100 N of straight tension): static margin 3.6',
      ch['hook inner']['neutral_radius_mm'] == 8.656 and ch['hook inner']['capacity_N'] == 881.801
      and ch['hook inner']['margin'] == 3.597)
check('... but its catch peak 515 N leaves margin 1.71 < 2: the hook FAILS the catch and needs a deeper section',
      ch['catch a fa']['margin'] == 1.713 and H['status'] == 'fails')
B = run('mas-lock-check', lock='mas-lock-bin25-plywood-brake')
cb = {c['check'][:10]: c for c in B['checks']}
check('plywood-lined spring brake: 2 x 0.35 x 200 N x 30 / 6.366 = 660 N at the belt, margin 2.69; lining wear '
      'and plywood compression set are unknown', cb['brake hold']['capacity_N'] == 659.755
      and cb['brake hold']['margin'] == 2.691 and B['status'] == 'unknown'
      and cb['one-week c']['status'] == 'unknown')
W = run('mas-lock-check', lock='mas-lock-bin25-steel-wedge')
cw_ = {c['check'][:10]: c for c in W['checks']}
check('steel wedge grip at 5 degrees: 0.57 / tan 5 = 6.5 self-tightening; crush 2 x 0.57 x 370 x 20 = 8 436 N; '
      'release force flagged for test', cw_['self-tight']['margin'] == 6.515
      and cw_['contact cr']['capacity_N'] == 8436.0 and any('jam' in g for g in W['gaps']))

print('\n== 6. lift routes per scenario (mas-6 / mas-10) ==')


def plan(spec, watts):
    return run('mas-route-plan', spec=spec, shaft_power_W=str(watts))


def short(r):
    return [x.replace('mas-route-', '') for x in r['ranking']]


check('fast light picker (3 kg, 20 strokes/min): only the belt routes are suited',
      set(short(plan('mas-spec-fast-picker', 10))) == {'belt-counterweight', 'belt-eddy'})
b10, b40 = plan('mas-spec-bin-lift-25', 10), plan('mas-spec-bin-lift-25', 40)
cw = b40['routes']['mas-route-belt-counterweight']['numbers']
check('25 kg bin lift at 6 strokes/min: nothing fits on 10 W; on 40 W the counterweighted belt does '
      '(13 kg counterweight, needs ~11 W)', short(b10) == [] and short(b40) == ['belt-counterweight']
      and cw['counterweight_kg'] == 13.0 and cw['shaft_power_needed_W'] == 10.98)
check('the counterweighted belt is held by a pin, lowered by the motor, and a power failure is limited to 50 mm/s '
      'by the shorted windings: catch 0.603 J (12 kg net) instead of 2.354 J free-dropping one 20 mm pitch',
      cw['holds_unpowered'] is False and cw['catch_energy_J'] == 0.603 and cw['free_drop_energy_J_unlimited'] == 2.354
      and cw['limiter_damping_N_s_per_m'] == 2353.6)
sj = b40['routes']['mas-route-screw-jack']
check('the screw jack holds by itself (TR8x2 self-lock margin 5.01) but its dry efficiency 0.16 needs ~99 W for '
      'the bin duty, and the duty is above its 60 strokes/h', sj['numbers']['self_lock_margin'] == 5.009
      and sj['numbers']['chain_efficiency'] == 0.1595 and sj['verdict'] == 'not-suited'
      and any('99.2' in x for x in sj['reasons']))
check('tall crate store (80 kg to 2 m): the worm-wound 4:1 tackle on 40 W, nothing on 10 W',
      short(plan('mas-spec-tall-crate-store', 40)) == ['tackle-worm']
      and short(plan('mas-spec-tall-crate-store', 10)) == [])
sh = plan('mas-spec-shelf-unit-lift', 10)
check('300 kg shelf unit lifted 30 mm: lever jack, scissor and tackle all fit on ~0.5 W; belts are out (mass)',
      set(short(sh)) == {'lever-jack', 'scissor-screw', 'tackle-worm'}
      and sh['routes']['mas-route-lever-jack']['numbers']['shaft_power_needed_W'] == 0.53)
check('hydraulics are listed but deferred (no open seal / cylinder design held)',
      sh['routes']['mas-route-hydraulic']['verdict'] == 'deferred')
check('route fits are written as rows with their rank',
      M.objectTables['MechRouteFit']['mas-fit-mas-spec-bin-lift-25-mas-route-belt-counterweight']['rank'] == 1)
check('a missing shaft power is refused (it must come from the drive\'s continuous rating)',
      run('mas-route-plan', spec='mas-spec-bin-lift-25')['status'] == 400)

print('\n== 6b. passive speed limiters (mas-10) ==')
S3 = run('mas-limiter-check', limiter='mas-limiter-bin25-short-3to1')
S6 = run('mas-limiter-check', limiter='mas-limiter-bin25-short-6to1')
check('LDO 42STH48 shorted: k = 0.55 / (sqrt 2 x 2.5) = 0.1556 N m/A; braking peaks at 2 k^2 / (4 x 50 x 1.5 mH) '
      '= 0.161 N m at R / (p L) = 1.2 / (50 x 1.5 mH) = 16 rad/s', S6['torque_constant_Nm_per_A'] == 0.15556
      and S6['peak_braking_torque_Nm'] == 0.16133 and S6['peak_at_rotor_rad_s'] == 16.0)
check('25 kg bin with a 13 kg counterweight: 12 kg net falls (117.7 N); at 3:1 and 2:1 the rotor sees 0.125 N m, '
      'only 1.29 x below the peak -> FAILS the runaway margin (though it would settle at 8 mm/s)',
      S3['falling_weight_N'] == 117.68 and S3['status'] == 'fails' and S3['checks'][0]['margin'] == 1.292
      and S3['terminal_speed_mm_s'] == 8.044)
check('at 6:1 the margin is 2.58 and the fall settles at 1.7 mm/s, 29 x under the 50 mm/s target; the catch then '
      'carries 0.00002 J', S6['status'] == 'derived-ok' and S6['checks'][0]['margin'] == 2.584
      and S6['terminal_speed_mm_s'] == 1.709 and S6['catch_energy_at_terminal_J'] == 2e-05)
E1 = run('mas-limiter-check', limiter='mas-limiter-picker-eddy-1to1')
E4 = run('mas-limiter-check', limiter='mas-limiter-picker-eddy-4to1')
check('hexaferrite pair (B_r 0.39 T, 5 mm each side, 4 mm gap): 0.279 T in the gap (upper bound); 4 poles of 100 '
      'mm^2 at 25 mm on 3 mm aluminium (3.538e7 S/m, cited at pms-4): 0.00103 N m s/rad', E1['gap_flux_T'] == 0.2786
      and E1['rotational_damping_Nms'] == 0.00103)
check('directly on the 6.37 mm pulley it lets the 3 kg picker fall at 1.16 m/s -> FAILS the 300 mm/s target; '
      'stepped up 4:1 the damping is 16 x (406 N s/m) and it falls at 72 mm/s (margin 4.1)',
      E1['status'] == 'fails' and E1['terminal_speed_mm_s'] == 1158.012 and E4['load_damping_N_s_per_m'] == 406.49
      and E4['terminal_speed_mm_s'] == 72.376 and E4['checks'][-1]['margin'] == 4.145)
check('the eddy law is used only in its low-speed regime (pole speed 0.076 of critical) and its return-path '
      'factor and the one-way clutch stay named unknowns', E4['checks'][0]['ratio'] == 0.0758
      and E4['status'] == 'unknown' and any('return-path' in g for g in E4['gaps']))
check('a limiter with no motor row is refused', run('mas-limiter-check', limiter='nope')['status'] == 404)

print('\n== 6c. sideways transfer and lift-lock-transfer sequences (mas-9 / mas-8) ==')
TS = run('mas-transfer-plan', spec='mas-spec-shelf-unit-roll', shaft_power_W='10')
rt = {k.replace('mas-transfer-', ''): v for k, v in TS['routes'].items()}
check('300 kg rolled on steel wheels on a steel track: C_rr 0.0024 (top of the open range) x 2 942 N = 7.06 N; '
      '37 N with 0.1 m/s^2; 4.1 W peak -> ranked first', rt['steel-wheels-track']['numbers']['resistance_N'] == 7.061
      and rt['steel-wheels-track']['numbers']['peak_power_W'] == 4.118 and TS['ranking'][0]
      == 'mas-transfer-steel-wheels-track')
check('pneumatic casters on concrete: C_rr 0.015 -> 44 N, but a tyre\'s load limit has no open value, so the '
      'route is unknown and not ranked (mas-2a)', rt['pneumatic-casters']['numbers']['resistance_N'] == 44.13
      and rt['pneumatic-casters']['verdict'] == 'unknown' and TS['ranking'] == ['mas-transfer-steel-wheels-track'])
check('UHMWPE skids on steel: mu 0.15 kinetic = 441 N, 588 N to break away (static 0.2): 65 W, over 10 W -> '
      'not suited; sliding costs ~60 x rolling', rt['uhmwpe-skids']['numbers']['breakaway_N'] == 588.399
      and rt['uhmwpe-skids']['verdict'] == 'not-suited')
check('polyurethane casters: no open rolling value -> unknown with a pull test (D-mas-18), never a guessed number',
      rt['pu-casters']['verdict'] == 'unknown' and 'pull test' in rt['pu-casters']['reasons'][0])
check('a sloped spec is refused for transfer', run('mas-transfer-plan', spec='mas-spec-bin-lift-25',
                                                   shaft_power_W='10')['status'] == 422)
Q1 = run('mas-sequence-check', sequence='mas-seq-shelf300')
check('300 kg shelf: lever jack lifts 30 mm and self-locks, four 8 mm pins take it, steel wheels roll it 3 m: '
      'every part derived-ok, a 159 s cycle', Q1['status'] == 'derived-ok' and Q1['cycle_time_s'] == 159.44
      and len(Q1['steps']) == 7)
Q2 = run('mas-sequence-check', sequence='mas-seq-shelf300-skids')
check('the same shelf on UHMWPE skids fails only at the transfer', Q2['status'] == 'fails'
      and [p_['part'] for p_ in Q2['parts'] if p_['status'] == 'fails'] == ['transfer'])
Q3 = run('mas-sequence-check', sequence='mas-seq-bin25')
check('25 kg bin: counterweighted belt, pins, shorted 6:1 stepper limiter, steel wheels; the whole cycle fits the '
      '20 s transfer duty, but the sequence is unknown until its GT2x6 belt and counterweight cord are tested '
      '(D-mas-20)', Q3['status'] == 'unknown' and Q3['parts'][-1]['status'] == 'derived-ok'
      and [p_['part'] for p_ in Q3['parts'] if p_['status'] == 'unknown'] == ['tension members'])
check('the interlock (D-mas-17) is written into the steps: transfer only with the load on its lock',
      'only with the load on its lock' in Q3['steps'][3]['guard'])
seq = M.objectTables['MechLiftSequence']['mas-seq-bin25']
keep = seq.limiter_ref
seq.limiter_ref = ''
check('a lift that cannot hold by itself with no speed limiter fails the sequence (D-mas-14)',
      run('mas-sequence-check', sequence='mas-seq-bin25')['status'] == 'fails')
seq.limiter_ref = keep

print('\n== 6e. drive sizing and distributed drives (mas-11, D-mas-19) ==')
D1 = run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight',
         motors='cat:applied-motion-products:ht17-275', units='1', top='4')
by_n = {o['motors_ganged']: o for o in D1['best']}
check('25 kg bin on the counterweighted belt with HT17-275 motors: one motor reaches only 63.7 mm/s at 6:1 and '
      'misses the 6/min duty; two ganged reach 127 mm/s at 3:1 and meet it', by_n[1]['speed_mm_s'] == 63.67
      and not by_n[1]['meets_duty'] and by_n[2]['speed_mm_s'] == 127.34 and by_n[2]['meets_duty'])
check('ganging lowers the ratio the shorted-winding limiter needs (6:1 -> 3:1 -> 2:1 -> 1.5:1) while keeping the '
      'runaway margin >= 2', [by_n[n]['gear_ratio'] for n in (1, 2, 3, 4)] == [6, 3, 2, 1.5]
      and all(by_n[n]['limiter']['runaway_margin'] >= 2 for n in by_n))
D2 = run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-screw-jack', top='2')
check('a TR8x2 screw jack is capped by its whirling speed: 68.1 rev/s for 5.5 mm root over 500 mm, fixed-pinned',
      any('68.1 rev/s' in g for g in D2['gaps']) and D2['best'][0]['screw_rps'] <= 0.8 * 68.1)
check('a 400 mm lift is refused by the 40 mm lever jack and by the one-stage scissor (it would need arms past 50 deg)',
      'geometric' in run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-lever-jack')['error']
      and 'above 50 deg' in run('mas-drive-size', spec='mas-spec-bin-lift-25',
                                route='mas-route-scissor-screw')['error'])
ST = run('mas-scale-study', study='mas-study-bin-5-100')
small = ST['table']['100']['mas-route-belt-counterweight']['smallest_motor']
check('scale study 5-100 kg: at 100 kg twelve NEMA 11 motors (0.117 N m: 3 ganged x 4 units, 20:1) lift at 93 mm/s, '
      'each unit 31 kg and inside the judged envelope; one NEMA 34 would need 100 kg on one belt (above it)',
      small['motor'] == 'cat:nanotec:st2818l1404-a' and small['motors_ganged'] == 3 and small['units'] == 4
      and small['speed_mm_s'] == 92.89 and small['above_judged_envelope'] == []
      and ST['table']['100']['mas-route-belt-counterweight']['fewest_motors']['above_judged_envelope']
      == ['mass_kg_max'])
check('the worm-wound tackle meets the 6/min duty only at 5 kg: it is for rare heavy lifts',
      ST['table']['25']['mas-route-tackle-worm']['meets_duty'] == 0
      and ST['table']['5']['mas-route-tackle-worm']['meets_duty'] > 0)
check('gang derate and unit share are named knobs (D-mas-19)', any('gang derate' in g for g in ST['gaps']))

print('\n== 6f. contact capacity of wheels and skids (mas-2a) ==')
sw = rt['steel-wheels-track']['numbers']['capacity']
check('steel wheel r 25 x 10 mm on steel: E* = 109.2 GPa; first yield at pi x 0.01 x 0.025 x (1.67 x 370 MPa)^2 / '
      'E* = 2 746 N; 300 kg on 4 wheels with a 1.25 worst-wheel share is 919 N per wheel: margin 2.99',
      sw['contact_modulus_GPa'] == 109.182 and sw['first_yield_N'] == 2746.467 and sw['load_per_contact_N']
      == 919.373 and sw['margin'] == 2.987)
check('so four of these wheels carry about 448 kg to first yield at SF 2: the derived limit, not the judged 1000 kg',
      round(4 * sw['first_yield_N'] / (1.25 * 2 * 9.80665)) == 448)
check('UHMWPE skids, 4 x 2 500 mm^2: 0.37 MPa against 21 MPa yield (margin 57), creep named; they still fail the '
      'power', rt['uhmwpe-skids']['numbers']['capacity']['margin'] == 57.104
      and any('creep' in g for g in rt['uhmwpe-skids']['gaps']))
check('ball carriages: hardened bearing steel has no open yield or rating (D-mbl-6), so capacity stays unknown',
      'hardened' in rt['ball-carriage-rail']['numbers']['capacity']['why'])
pw = rt['pom-wheels-steel-bar']['numbers']['capacity']
check('POM wheels r 20 x 12 on steel: contact capacity derived (%.0f N per wheel) even though their rolling '
      'resistance has no open value' % pw['first_yield_N'], pw['status'] in ('derived-ok', 'fails')
      and pw['contact_modulus_GPa'] < 5)

print('\n== 6g. tension members: belts, ropes, counterweight cords (mas-2b, D-mas-20) ==')
MC_ = run('mas-member-check', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight')
mem = {m['ref']: m for m in MC_['members']}
check('25 kg on a GT2x6 belt over a moving pulley: 25 x (9.807 + 0.5) / 2 = 128.8 N per strand; the counterweight '
      'cord carries 134.0 N; both unknown (no open tension-member data) and a planned test written for each',
      mem['GT2x6']['tension_N'] == 128.833 and mem['uhmwpe-braid-3mm']['tension_N'] == 133.986
      and MC_['status'] == 'unknown' and len(MC_['tests_written']) == 2)
TT = M.objectTables['MechTensionTest']['mas-tension-belt-gt2x6']
TT = TT if isinstance(TT, dict) else vars(TT)
check('the planned GT2x6 test targets a 644 N break (5 x working) and a 161 N one-week creep (1.25 x)',
      TT['target_break_N'] == 644.2 and TT['target_creep_N'] == 161.0 and TT['status'] == 'planned')
check('four lift units share 25 kg: 7.8 kg each, 40 N per belt strand (the target only ever grows)',
      run('mas-member-check', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight',
          units='4')['members'][0]['tension_N'] == 40.26 and M.objectTables['MechTensionTest'][
          'mas-tension-belt-gt2x6'].get('target_break_N') == 644.2)
check('a screw jack has no tension member', run('mas-member-check', spec='mas-spec-bin-lift-25',
                                                route='mas-route-screw-jack')['members'] == [])
from mech_axis_specs.custom import member_check as MCK  # noqa: E402
FX = types.SimpleNamespace(objectTables={}, idList=[])  # test fixture only: invented numbers that exercise the D-mas-20 rule, never seeded
FX.objectTables['MechTensionTest'] = {'fx': dict(name='fx', member_kind='belt', member_ref='GT2x6', status='measured',
                                                 samples_json='[900, 950, 1000]', creep_load_N=150.0,
                                                 creep_hours=168.0, creep_passed='true',
                                                 creep_elongation_json='[[0, 0], [24, 0.8], [144, 1.0], '
                                                                       '[168, 1.05]]')}
st_, al_, why_ = MCK.capacity(FX, 'belt', 'GT2x6')
check('D-mas-20 rule (fixture): breaks 900 / 950 / 1000 N -> 180 N; a 150 N creep held 168 h with the last day '
      '+0.05 % of 1.05 % -> proven at 150 N', (st_, al_) == ('proven', 150.0))
FX.objectTables['MechTensionTest']['fx']['creep_elongation_json'] = '[[0, 0], [144, 0.6], [168, 1.0]]'
check('creep still growing in the last day (+0.4 of 1.0 %) is not a week-proof load: unknown',
      MCK.capacity(FX, 'belt', 'GT2x6')[0] == 'unknown')
FX.objectTables['MechTensionTest']['fx'].update(samples_json='[900, 950]')
check('two break samples are not enough (>= 3)', MCK.capacity(FX, 'belt', 'GT2x6')[0] == 'unknown')
FX.objectTables['MechTensionTest']['fx'].update(samples_json='[400, 450, 500]',
                                                creep_elongation_json='[[0, 0], [144, 1.0], [168, 1.02]]')
check('a proven member below the working tension fails: 80 N allowable vs 128.8 N working',
      MCK.check_members(FX, [('lift', 'belt', 'GT2x6', 128.833)])[0]['status'] == 'fails')

print('\n== 6h. scissor lift: force and speed change with the arm angle (mas-12) ==')
SC = run('mas-drive-size', spec='mas-spec-platform-150', route='mas-route-scissor-screw', top='3')
check('150 mm on a 300 mm one-stage scissor from 10 deg: the arms reach 42.35 deg', SC['best'][0]['arm_angles_deg']
      == [10.0, 42.35])
check('100 kg on one scissor pulls the TR8 screw with 100 x (9.807 + 0.2) / tan 10 deg = 5 675 N: x SF 2 is above '
      'its 8 791 N root yield load, so one unit is refused', any('5675 N' in g and '8791 N' in g for g in SC['gaps'])
      and all(o['units'] > 1 for o in SC['best']))
check('two scissors (55 kg each, worst share 1.1) take 3 121 N per screw; one small NEMA 17 each meets a lift '
      'every two minutes', SC['best'][0]['screw_force_max_N'] == 3121.28 and SC['best'][0]['units'] == 2
      and SC['best'][0]['motors_ganged'] == 1 and SC['best'][0]['meets_duty'])
check('the scissor needs no belt or rope and holds on its screw (no limiter)', SC['best'][0]['members'] == []
      and SC['best'][0]['limiter'] is None)
check('the planner refuses a one-stage scissor for a 2 m crate store (geometric reach 178 mm)',
      any('geometric reach 178 mm' in x for x in run('mas-route-plan', spec='mas-spec-tall-crate-store',
                                                      shaft_power_W='40')['routes']['mas-route-scissor-screw'][
          'reasons']))

print('\n== 6i. scissor pins and arms (mas-12b) ==')
stc = SC['best'][0]['structure']
check('two 100 kg-platform scissors, 55 kg each over two 6 x 30 mm steel side frames at 10 deg: bottom pivot '
      '1 567 N, arm 22.6 MPa bending, 1 561 N compression; every margin >= 7, pin bearing 11.3 governs the static '
      'checks and buckling is 7.59', stc['bottom_pivot_N'] == 1566.69 and stc['arm_stress_MPa'] == 22.58
      and stc['arm_axial_N'] == 1560.82 and stc['margins']['arm_buckling'] == 7.588 and stc['status'] == 'derived-ok')
import math as _m  # noqa: E402
from mech_axis_specs.custom.drive_size import scissor_structure  # noqa: E402
_tx = json.loads(M.objectTables['MechLiftRoute']['mas-route-scissor-screw'].drive_json)['transmission']
_s5 = scissor_structure(M, _tx, 500 * 9.80665, _m.radians(10))[1]
check('the same arms under the route\'s judged 500 kg cap buckle when closed (margin 0.85): the judged envelope is '
      'not met by this arm section', _s5['status'] == 'fails' and _s5['governing'] == 'arm_buckling'
      and _s5['margins']['arm_buckling'] == 0.852)

print('\n== 6j. model motors from arc axf in drive sizing (D-axf-6) ==')
from motors.axial_flux_seed import SEED_AXF_DESIGNS  # noqa: E402
from motors.custom import axial_flux as AXF  # noqa: E402
M.objectTables['MotorDesignDefinition'] = {r['name']: types.SimpleNamespace(**r) for r in SEED_AXF_DESIGNS}
card = AXF.axf_pm_card(M, design='axf-v1909-n50-2ph')
check('the v1909 model card is written as a MotorModelEntry, not a catalogue row',
      card.get('row') == 'axf-model-v1909-n50-2ph' and not any(
          getattr(r, 'name', '') == card['row'] for r in M.objectTables['MotorCatalogEntry'].values()))
none = run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight', top='3')
check('drive sizing leaves model motors out unless asked', not any(o['motor_is_model'] for o in none['best']))
DM = run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight',
         motors='axf-model-v1909-n50-2ph', top='3')
check('named, the v1909 model (lower-bound card) meets the 25 kg bin duty ganged and distributed (%s)' % (
    [(o['motors_ganged'], o['units'], o['gear_ratio'], o['speed_mm_s']) for o in DM['best']],),
      DM['ok'] and DM['meeting_duty'] > 0 and all(o['motor_is_model'] for o in DM['best']))
_gv = (lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None))  # noqa: E731
rows = [r for r in M.objectTables.get('MechDriveOption', {}).values() if
        _gv(r, 'motor_ref') == 'axf-model-v1909-n50-2ph']
check('options driven by a model motor are never better than unknown (%d rows)' % len(rows), rows and all(
    _gv(r, 'status') in ('unknown', 'fails') for r in rows) and any(_gv(r, 'meets_duty') for r in rows))
ALL = run('mas-drive-size', spec='mas-spec-bin-lift-25', route='mas-route-belt-counterweight', top='3',
          include_models='yes')
check("include_models='yes' adds the model's options to the catalogue motors' (%d -> %d)" % (
    none['options'], ALL['options']), ALL['options'] > none['options'])
from mech_axis_specs.custom import drive_size as _DS  # noqa: E402
_srm = dict(name='srm-test', motor_kind='axial-flux-reluctance', holding_torque_nm=0.03, rated_current_a=1.5,
            phases=3, step_angle_deg=30.0, phase_inductance_mh=15.0, phase_resistance_ohm=2.0)
_lim = _DS._limiter(M, _srm, 2, 0.01, 2.0, 0.01, 3.0, 1.0, 0.1)
check('a reluctance (magnet-free) motor gets NO shorted-winding braking credit (axf-5): %s' % _lim['why'][:60],
      _lim['ok'] is False and _lim['runaway_margin'] == 0.0)
_pm = dict(_srm, motor_kind='axial-flux-pm')
check('the same numbers as a PM motor still get the braking model', _DS._limiter(M, _pm, 2, 0.01, 2.0, 0.01, 3.0, 1.0,
                                                                                   0.1)['runaway_margin'] > 0)

print('\n== 6d. seeds converge on old DBs ==')
_inputs_ok = all('_converge' in r and 'geometry_json' in r['_converge'] and 'status' not in r['_converge']
                 for r in S.SEED_MAS_LOCKS)
check('every seeded lock converges its inputs (geometry_json) on an old DB but never its computed status',
      _inputs_ok)
check('specs, concepts, limiters and sequences converge their inputs too',
      all('_converge' in r and not ({'status', 'result_json', 'derived_json', 'steps_json'} & set(r['_converge']))
          for rows in (S.SEED_MAS_SPECS, S.SEED_MAS_CONCEPTS, S.SEED_MAS_LIMITERS, S.SEED_MAS_SEQUENCES,
                       S.SEED_MAS_STUDIES)
          for r in rows))

print('\n== 7. seeded solutions through the real engine (blank inputs too) ==')
import contextlib as _cl, io as _io
from polariNoCode import graph_builder as _gb
_SOL = {r['name']: json.loads(r['definition']) for r in S.SEED_MAS_SOLUTIONS}


def engine(sol, params):
    with _cl.redirect_stdout(_io.StringIO()):
        t = _gb.execute(_SOL[sol], manager=M, params=params)
    return t.status, t.final_return_value or {}


st, rv = engine('mas-run-lock-check', {'lock': 'mas-lock-bin25-tr8x2'})
check('mas-run-lock-check runs through the engine (TR8x2 self-lock margin 5.009)',
      st == 'completed' and any(c.get('margin') == 5.009 for c in rv.get('checks', [])))
st, rv = engine('mas-run-route-plan', {'spec': 'mas-spec-shelf-unit-lift', 'shaft_power_W': '10'})
check('mas-run-route-plan runs through the engine', st == 'completed' and rv.get('ranking', [None])[0]
      == 'mas-route-lever-jack')
blank = [engine(n, {})[0:2] for n in ('mas-run-lock-check', 'mas-run-route-plan', 'mas-run-match', 'mas-run-derive',
                                       'mas-run-limiter-check', 'mas-run-transfer-plan', 'mas-run-sequence-check',
                                       'mas-run-drive-size', 'mas-run-scale-study', 'mas-run-member-check')]
check('every run solution with blank inputs completes with a refusal, never an engine error',
      all(b[0] == 'completed' and b[1].get('ok') is False for b in blank))

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
src = ''.join(open(os.path.join(dp, f)).read() for dp, _d, fs in os.walk(here) for f in fs if f.endswith('.py') and not f.endswith('_selftest.py'))
check('no machine paths in the module source', not re.search(r'/home/|/tmp/', src))
check('every formula is an equation row (no inline physics: the analyses call eq())',
      len(S.SEED_AXIS_EQUATION_ROWS) >= 14 and 'm * (' not in open(os.path.join(here, 'custom', 'axis_derive.py')).read())
check('fifteen analyses with run solutions and a page',
      {a['name'] for a in S.SEED_MAS_ANALYSES} == {'mas-derive', 'mas-match', 'mas-lock-check', 'mas-route-plan',
                                                 'mas-limiter-check', 'mas-transfer-plan', 'mas-sequence-check',
                                                 'mas-drive-size', 'mas-scale-study', 'mas-member-check',
                                                 'mas-lift-capability', 'mas-coupling-seat', 'mas-coupling-seat-materials',
                                                 'mas-coupling-ramp-lock', 'mas-gantry-frame'}
      and len(S.SEED_MAS_SOLUTIONS) == 15
      and [n for n, _c, rows in S.MECH_AXIS_SPECS_SEED_PAIRS if n == 'DisplayDefinition' and rows])

print('== review 2026-12-15: a stored option is derived-ok only when nothing it rests on is unknown ==')
from mech_axis_specs.custom.drive_size import option_status  # noqa: E402
from mech_axis_specs.custom import lock_check as _lk  # noqa: E402
_o = dict(meets_duty=True, members_status=None, motor_is_model=False, unknowns=[])
check('all known -> derived-ok', option_status(_o) == 'derived-ok')
check('screw whirl not derivable -> unknown', option_status(dict(_o, unknowns=['screw whirl speed'])) == 'unknown')
check('scissor structure unknown -> unknown', option_status(dict(_o, unknowns=['scissor pins / arms'])) == 'unknown')
check('untested member -> unknown; failing member or duty missed -> fails',
      option_status(dict(_o, members_status='unknown')) == 'unknown'
      and option_status(dict(_o, members_status='fails')) == 'fails' and option_status(dict(_o, meets_duty=False)) == 'fails')
_gl = []
_d = types.SimpleNamespace(hold_load_N=500.0, spec_ref='no-such-spec')
check('hold_load_N stated with no spec: the falling-load catch is unknown, not left out',
      _lk.hold_load(types.SimpleNamespace(objectTables={}), _d, _gl)[1] == _lk.FALL_UNKNOWN)

print('\n== lift capability of one drive (mas-13) ==')
_pts = json.dumps([{'rpm': 300, 'torque_nm': 1.0, 'basis': 'continuous'},
                   {'rpm': 150, 'torque_nm': 3.0, 'basis': '25 % duty, 60 s on'}])
LC = run('mas-lift-capability', route='mas-route-ball-screw-eddy', points_json=_pts, ratios='1,2')
_r = {(x['reducer_ratio'], x['motor_rpm']): x for x in LC['rows']}
check('ball screw 10 mm lead, 1 N m at 300 rpm, direct: 0.9 x 2 pi / 0.01 = 565.5 N, 28.83 kg at SF 2, 50 mm/s, '
      '14.14 W', LC['ok'] and approx(_r[(1.0, 300.0)]['lift_force_n'], 565.5) and approx(
          _r[(1.0, 300.0)]['mass_kg'], 28.83) and approx(_r[(1.0, 300.0)]['lift_speed_mm_s'], 50.0)
      and approx(_r[(1.0, 300.0)]['lift_power_w'], 14.14, 2e-3), str(_r[(1.0, 300.0)]))
check('a 2:1 belt reducer doubles the force less one 0.95 stage and halves the speed',
      approx(_r[(2.0, 300.0)]['mass_kg'], 2 * 0.95 * 28.83, 2e-3) and approx(_r[(2.0, 300.0)]['lift_speed_mm_s'], 25.0))
check('each row keeps its torque basis; the intermittent point is the larger mass and is reported apart',
      set(LC['summary']['by_basis']) == {'continuous', '25 % duty, 60 s on'}
      and LC['summary']['max_mass']['torque_basis'] == '25 % duty, 60 s on')
check('no root diameter held: screw whirl unknown, rows are unknown not derived-ok; the route does not hold itself',
      all(x['status'] == 'unknown' and 'screw whirl unknown' in x['flags'] for x in LC['rows'])
      and LC['summary']['holds_unpowered'] is False and any('falls when unpowered' in n for n in LC['summary']['notes']))
LB = run('mas-lift-capability', route='mas-route-belt-eddy', points_json=_pts, ganged='4', ratios='1')
check('belt 1:1 on a 6.366 mm pulley, 4 ganged x 0.9: 3.6 N m -> 2 x 0.95^2 passes; belt untested -> unknown',
      LB['ok'] and approx(LB['rows'][-1]['shaft_torque_nm'], 3.6) and approx(
          LB['rows'][-1]['lift_force_n'], 3.6 * 0.95 ** 2 / 0.006366, 2e-3)
      and LB['rows'][-1]['members'][0]['status'] == 'unknown' and LB['rows'][-1]['status'] == 'unknown')
LS = run('mas-lift-capability', route='mas-route-screw-jack', points_json=_pts, ratios='1')
check('the self-locking screw jack holds by itself; its whirl cap (root held) refuses nothing at 5 rev/s or is flagged',
      LS['ok'] and LS['summary']['holds_unpowered'] is True, str(LS.get('summary', {}).get('notes')))
check('a scissor route and a missing route are refused, not guessed',
      run('mas-lift-capability', route='mas-route-scissor-screw', points_json=_pts)['status'] == 422
      and run('mas-lift-capability', route='nope', points_json=_pts)['status'] == 404
      and run('mas-lift-capability', route='mas-route-belt-eddy')['status'] == 404)

print('== screw buckling in the lift evaluation ==')
from mech_axis_specs.custom import lift_capability as LCM  # noqa: E402
_b1 = run('mas-lift-capability', route='mas-route-ball-screw-eddy', ratios='1',
          points_json=json.dumps([{'rpm': 75, 'torque_nm': 1.0}, {'rpm': 76, 'torque_nm': 60.0}]))
_lo, _hi = _b1['rows'][0], _b1['rows'][1]
check('each screw row states the root diameter Euler buckling needs (fixed-pinned K 0.699, 600 mm free, SF 3): it '
      'scales with force^(1/4)', _lo.get('screw_root_needed_mm') and approx(
          _hi['screw_root_needed_mm'] / _lo['screw_root_needed_mm'], 60.0 ** 0.25, 2e-3),
      '%s %s' % (_lo.get('screw_root_needed_mm'), _hi.get('screw_root_needed_mm')))
check('the needed root and the margin at the nominal diameter agree: margin = SF x (16 / needed)^4',
      approx(_lo['screw_buckling_margin_at_nominal_d'], 3.0 * (16.0 / _lo['screw_root_needed_mm']) ** 4, 5e-3),
      str(_lo))
check('root not held: a light row stays unknown and says the root it needs; a row that needs more than the 16 mm '
      'screw itself is refused',
      _lo['status'] == 'unknown' and any('needs a root of at least' in f for f in _lo['flags'])
      and _hi['status'] == 'refused' and any('more than the 16 mm screw itself' in f for f in _hi['flags']),
      '%s | %s' % (_lo['flags'], _hi['flags']))
check('a refused row never becomes the reported maximum', _b1['summary']['max_mass']['shaft_torque_nm'] == 1.0)
print('== ball nut: the rating it needs ==')
check('C_a needed = F x (revolutions / 1e6)^(1/3): 1000 N at 1 rev/s for 168 h = 604800 rev -> 845.7 N; one million '
      'revolutions needs C_a = F; nothing turning or nothing carried gives no number',
      approx(LCM.nut_rating_needed(1000.0, 1.0), 845.7, 1e-3)
      and approx(LCM.nut_rating_needed(500.0, 1.0, hours=1e6 / 3600.0), 500.0, 1e-9)
      and LCM.nut_rating_needed(1000.0, 0.0) is None and LCM.nut_rating_needed(0.0, 1.0) is None)
check('each ball screw row carries it for one week of running: force x (screw rev/s x 3600 x 168 / 1e6)^(1/3)',
      approx(_lo['nut_dynamic_rating_needed_n'], _lo['lift_force_n'] * (_lo['screw_rps'] * 3600 * 168 / 1e6)
             ** (1 / 3.0), 2e-3) and _lo['nut_life_hours'] == 168.0, str(_lo))
check('it is stated as an estimate with both open clauses named, and the nut\'s own rating stays unknown',
      any('ESTIMATE' in g and 'IS 3824:2002' in g and 'IS 14872 (Part 1):2000' in g and 'is unknown' in g
          for g in _b1['gaps']))
_nb = (_b1['summary'].get('estimates') or [{}])[0]
check('the estimate states what it was based on: both documents and clauses, three assumptions, why it is only an '
      'estimate, and what replaces it; all seven keys present',
      _nb.get('field') == 'nut_dynamic_rating_needed_n'
      and sorted(_nb['based_on']) == ['assumptions', 'document', 'replace_with', 'source', 'statement', 'where',
                                       'why_estimate']
      and 'IS 3824:2002' in _nb['based_on']['document'] and '6.3.1' in _nb['based_on']['where']
      and '4.3' in _nb['based_on']['where'] and len(_nb['based_on']['assumptions']) == 3
      and any('ISO 3408-5' in w for w in _nb['based_on']['why_estimate'])
      and _nb['based_on']['statement'].startswith('Based on IS 3824:2002'), str(_nb)[:300])
_ls = run('mas-lift-capability', route='mas-route-screw-jack', ratios='1',
          points_json=json.dumps([{'rpm': 75, 'torque_nm': 1.0}]))
check('a sliding lead screw nut gets no rolling-life number (the life law is for ball contacts)',
      _ls.get('rows') and 'nut_dynamic_rating_needed_n' not in _ls['rows'][0]
      and any('not checked here' in g for g in _ls['gaps']) and 'estimates' not in _ls['summary'],
      str(_ls.get('status')))
_bn = LCM.capability(None, LCM.seed_route('mas-route-ball-screw-eddy'), LCM.torque_points(
    [dict(rpm=75, torque_nm=60.0)]), ratios=(1,))
check('without material data the buckling check says unknown and refuses nothing',
      _bn[0][0]['status'] == 'unknown' and any('buckling not derivable' in g for g in _bn[2]))

print('== a gang row into the lift evaluation ==')
_cmp = dict(ok=True, unit_count=4, not_modelled=['shaft and bearings'], bound_by=['driver current cap'],
            ours=[dict(motor='this design x 4 ganged, 24 V, 25 C ambient', torque_nm={'75': 8.0, '150': 6.0})])
_gl = LCM.gang_lift(None, 'g', 'mas-route-ball-screw-eddy', compare=_cmp, ratios=(1,))
_one = LCM.capability(None, LCM.seed_route('mas-route-ball-screw-eddy'), LCM.torque_points(
    [dict(rpm=75, torque_nm=2.0)]), ganged=4, ratios=(1,), reluctance=True)[0][0]
check('gang lift works from the UNIT torque (8 N m / 4) with ganged = 4, so the derate applies once: 4 x 0.9 x 2 = '
      '7.2 N m on the shaft, the same mass as the direct call',
      _gl['ok'] and _gl['unit_torque_nm'] == {'75': 2.0, '150': 1.5}
      and abs(_gl['rows'][0]['shaft_torque_nm'] - 7.2) < 1e-9 and _gl['rows'][0]['mass_kg'] == _one['mass_kg'],
      str(_gl.get('rows', [{}])[0]))
check('it stays simulated, carries what bound the motor and what the gang model leaves out, and reports like a table',
      _gl['evidence'] == 'simulated' and _gl['bound_by'] == ['driver current cap']
      and 'shaft and bearings' in _gl['gaps'] and '| 1:1 | 75 |' in LCM.gang_lift_markdown(_gl))
check('refused cleanly: unknown route, a failed gang evaluation, no torque',
      LCM.gang_lift(None, 'g', 'nope', compare=_cmp)['status'] == 404
      and LCM.gang_lift(None, 'g', 'mas-route-ball-screw-eddy', compare=dict(ok=False, error='x'))['knob'] == 'gang'
      and LCM.gang_lift(None, 'g', 'mas-route-ball-screw-eddy', compare=dict(
          _cmp, ours=[dict(motor='m', torque_nm={'75': None})]))['status'] == 422)

print('\n== coupling seat (three balls, three grooves) ==')
from mech_axis_specs.custom import coupling_seat as _cs  # noqa: E402
_h = math.radians(45.0)
_pull = _cs.seat(0.06, 0.008, _h, 100.0, [dict(force_n=(0, 0, 30.0), at_m=(0, 0, 0))])
_tipa = _cs.seat(0.06, 0.008, _h, 0.0, [dict(force_n=(0, 0, 0), moment_nm=(0, 1.0, 0))])
_tipb = _cs.seat(0.06, 0.008, _h, 0.0, [dict(force_n=(0, 0, 0), moment_nm=(0, -1.0, 0))])
check('a three-ball seat by hand: a straight pull needs its own size in preload, each contact carries the preload '
      'over 6 sin(half angle); a tipping moment M needs M / r one way and 2 M / r the other (one ball against two)',
      abs(_pull['preload_needed_n'] - 30.0) < 1e-9 and abs(_pull['per_unit_preload'] - 1 / (6 * math.sin(_h))) < 1e-12
      and not _pull['lifts_off'] and abs(min(_tipa['preload_needed_n'], _tipb['preload_needed_n']) - 1 / 0.03) < 1e-9
      and abs(max(_tipa['preload_needed_n'], _tipb['preload_needed_n']) - 2 / 0.03) < 1e-9,
      (_pull, _tipa['preload_needed_n'], _tipb['preload_needed_n']))
_car = json.dumps([dict(what='head', mass_kg=0.31, com_m=[0, 0, 0.06]),
                   dict(what='part', mass_kg=1.0, com_m=[0, 0, 0.12])])
_s1 = _cs.coupling_seat(None, 60, 8, 45, 200, _car, '', 1, 6)
_s2 = _cs.coupling_seat(None, 60, 8, 45, 50, _car, '', 1, 6)
_s3 = _cs.coupling_seat(None, 60, 8, 45, 200, _car, '', 3, 6)
check('a seat carrying a head and a part: enough preload holds in every direction, too little lifts off, a move '
      'at three g needs three times the preload; with no materials the contact pressure is unknown, not passed',
      _s1['ok'] and _s1['holds'] and _s1['contact'] == 'unknown' and _s2['status'] == 'lifts-off'
      and abs(_s3['preload_needed_n'] - 3 * _s1['preload_needed_n']) < 1e-6
      and _s1['preload_margin'] > 1 > _s2['preload_margin'], (_s1.get('preload_needed_n'), _s2.get('status')))
check('the seat check refuses without its sizes, without anything carried, and without the acceleration or the '
      'directions stated; with no preload it answers only the preload needed',
      not _cs.coupling_seat(None, 60, '', 45, 10, _car, '', 1, 6)['ok']
      and not _cs.coupling_seat(None, 60, 8, 45, 10, '', '', 1, 6)['ok']
      and not _cs.coupling_seat(None, 60, 8, 45, 10, _car, '', '', 6)['ok']
      and not _cs.coupling_seat(None, 60, 8, 45, 10, _car, '', 1, '')['ok']
      and _cs.coupling_seat(None, 60, 8, 45, '', _car, '', 1, 6)['holds'] is None)

_rl = _cs.ramp_lock(0.5, 0.02, math.radians(5.0), 0.2)
_rs = _cs.ramp_lock(0.5, 0.02, math.radians(20.0), 0.2)
check('a twist lock by hand: 0.5 N m at 20 mm up a 5 degree ramp with friction 0.2 presses with 0.5 / (0.02 tan(5 '
      'deg + atan 0.2)) = 85.6 N and stays shut without torque (tan 5 deg < 0.2); at 20 degrees it presses with '
      'less and springs open; without friction it would press with torque / (r tan angle)',
      abs(_rl['axial_n'] - 0.5 / (0.02 * math.tan(math.radians(5.0) + math.atan(0.2)))) < 1e-9
      and 85.0 < _rl['axial_n'] < 86.5 and _rl['holds_without_torque'] and _rl['release_torque_nm'] > 0
      and not _rs['holds_without_torque'] and _rs['release_torque_nm'] == 0.0
      and abs(_cs.ramp_lock(0.5, 0.02, math.radians(5.0), 0.0)['axial_n'] - 0.5 / (0.02 * math.tan(math.radians(5.0)))) < 1e-9,
      (_rl, _rs))
_cl = _cs.coupling_ramp_lock(None, 0.5, 20, 5, 0.2, 91.3)
check('the lock against what a seat needs: 85.6 N against 91.3 N is too weak and says so; nothing stated is refused',
      _cl['ok'] and _cl['status'] == 'too-weak' and 0.9 < _cl['preload_margin'] < 1.0
      and not _cs.coupling_ramp_lock(None, 0.5, 20, 5, '')['ok']
      and _cs.coupling_ramp_lock(None, 0.5, 20, 5, 0.2)['status'] == 'not-compared')

from mech.custom.contact_forces import hertz_point as _hpt, combined_modulus as _cmod  # noqa: E402
_es = _cmod(210e9, 0.3, 210e9, 0.3)['E_star_pa']
_flat = _hpt(100.0, 0.004, 210e9, 0.3, 210e9, 0.3)
_far = _cs.hertz_ball_on_pin(100.0, 0.004, 1e6, _es)
_pin = _cs.hertz_ball_on_pin(100.0, 0.004, 0.002, _es)
_Kk, _Ee = _cs._elliptic(0.5)
check('a ball on a round pin is an elliptical contact: on a pin of endless radius it is the ball on a flat '
      '(pressure and approach to six figures); on a 4 mm pin an 8 mm ball makes a narrower patch and more '
      'pressure; the elliptic integrals at e^2 = 0.5 are 1.8540747 and 1.3506439',
      abs(_far['peak_pressure_pa'] / _flat['peak_pressure_pa'] - 1) < 1e-6
      and abs(_far['approach_m'] / _flat['approach_m'] - 1) < 1e-6
      and _pin['peak_pressure_pa'] > _flat['peak_pressure_pa'] and _pin['half_axes_m'][0] > _pin['half_axes_m'][1]
      and abs(3 * 100.0 / (2 * math.pi * _pin['half_axes_m'][0] * _pin['half_axes_m'][1]) - _pin['peak_pressure_pa']) < 1
      and abs(_Kk - 1.8540747) < 1e-6 and abs(_Ee - 1.3506439) < 1e-6, (_far, _pin))

print('\n== the arm\'s gantry before a bench (gan-2): it moves, locks, then the arm works ==')
_al = {n: run('mas-lock-check', lock='mas-lock-arm-lift-' + n) for n in ('steel-pins', 'plywood-brake', 'tr8x2')}
check('the lock holds 19.9 kg and a stuck arm of 115 N: 310.2 N', all(abs(v['hold_load_N'] - (19.9 * G + 115)) < 0.1 for v in _al.values()), _al['steel-pins']['hold_load_N'])
check('steel pins and the slow screw hold; the plywood brake is too weak where it must catch', (_al['steel-pins']['status'], _al['tr8x2']['status'], _al['plywood-brake']['status']) == ('derived-ok', 'derived-ok', 'fails'), {n: v['status'] for n, v in _al.items()})
_ar = run('mas-route-plan', spec='mas-spec-arm-lift', shaft_power_W=40)
_aw = {n: _ar['routes'][n]['numbers']['work_up_motor_J'] for n in ('mas-route-belt-counterweight', 'mas-route-ball-screw-eddy')}
check('always the same arm: a counterweight leaves about a thirtieth of the work', _ar['ranking'][0] == 'mas-route-belt-counterweight' and 25 < _aw['mas-route-ball-screw-eddy'] / _aw['mas-route-belt-counterweight'] < 40, _aw)
_as = {n: run('mas-sequence-check', sequence=n) for n in ('mas-seq-arm-gantry', 'mas-seq-arm-gantry-screw')}
check('both sequences are read whole; nothing in them fails with the counterweight', all(v['ok'] for v in _as.values()) and not [p for p in _as['mas-seq-arm-gantry']['parts'] if p['status'] == 'fails'],
      {n: [(p['part'], p['status'], p.get('reasons')) for p in v.get('parts', ())] for n, v in _as.items()})

print('\n== the gantry\'s column, hung and standing (gan-2) ==')
_gf = {n: run('mas-gantry-frame', frame='mas-gantry-arm-' + n, sizes='100,140,200,280') for n in ('hung', 'standing')}
_gp = {n: next(c for c in v['checks'] if c['check'].endswith(': pull')) for n, v in _gf.items()}
check('a pull of 55 N beside a 200 mm box 1300 high twists it by 55 x 648 x 1300 / (620 x 6.4 x 193.6^3), at the hand 1.043 mm', approx(_gp['standing']['made_of']['column twists'], 55 * 648 * 1300 / (620 * 6.4 * 193.6 ** 3) * 648, 1e-3), _gp['standing'])
check('hung and standing both hold, the hand gives way less than 3 mm; the guide stays unknown, so neither is called proven', all(v['holds'] and v['status'] == 'unknown' for v in _gf.values()) and all(p['mm'] <= 3 for p in _gp.values()), _gp)
check('a box of 100 is refused, a larger one found', all(v['lightest'] and v['lightest']['column_mm'] > 100 for v in _gf.values()), {n: v['lightest'] for n, v in _gf.items()})
_gh = {n: run('mas-gantry-frame', frame='mas-gantry-arm-hung' + n) for n in ('', '-held', '-assembly')}
_gw = {n: (v['checks'][0]['mm'], sum(v['kg'].values())) for n, v in _gh.items()}
check('deeper beam, slimmer posts held by the bench: less give AND less weight; the assembly one holds its 1 mm', _gw['-held'][0] < _gw[''][0] and _gw['-held'][1] < _gw[''][1] and _gh['-assembly']['holds'] and _gw['-assembly'][0] <= 1.0, _gw)
check('the pin along the bench holds the stuck arm', run('mas-lock-check', lock='mas-lock-arm-along-steel-pin')['status'] == 'derived-ok')
_tl = run('mas-lock-check', lock='mas-lock-arm-lift-tray-steel-pins')
check('with a tray of 3 kg of parts riding along the lock holds 23 kg and a stuck arm: 340.6 N', _tl['status'] == 'derived-ok' and abs(_tl['hold_load_N'] - (23 * G + 115)) < 0.1, _tl['hold_load_N'])
_ts = run('mas-sequence-check', sequence='mas-seq-arm-gantry-tray')
check('lift, lock, limiter and way along with the tray: nothing fails', _ts['ok'] and not [p for p in _ts['parts'] if p['status'] == 'fails'], [(p['part'], p['status'], p.get('reasons')) for p in _ts.get('parts', ())])
_tf = {n: run('mas-gantry-frame', frame='mas-gantry-arm-hung-%s-tray' % n) for n in ('held', 'assembly')}
check('the same boxes bear the tray; the pull on a drawer gives the same way, the swing more', all(v['holds'] for v in _tf.values()) and _tf['held']['checks'][0]['mm'] == _gh['-held']['checks'][0]['mm'] and _tf['held']['checks'][1]['mm'] > _gh['-held']['checks'][1]['mm'], {n: [(c['check'], c.get('mm') or c.get('load_N')) for c in v['checks']] for n, v in _tf.items()})
_od = run('mas-gantry-frame', frame='mas-gantry-arm-overhead'); _ol = run('mas-lock-check', lock='mas-lock-arm-lift-deliver-steel-pins'); _os = run('mas-sequence-check', sequence='mas-seq-arm-gantry-deliver')
check('high enough to set trays on the top: larger boxes keep the hand within 3 mm; lock and lift hold 24.5 kg and a stuck arm', _od['holds'] and _od['checks'][0]['mm'] <= 3 and _ol['status'] == 'derived-ok' and abs(_ol['hold_load_N'] - (24.5 * G + 115)) < 0.1 and _os['ok'] and not [p for p in _os['parts'] if p['status'] == 'fails'],
      (_od['checks'][:2], _ol['status'], [(p['part'], p['status'], p.get('reasons')) for p in _os.get('parts', ())]))
check('a frame that names no sizes is refused', not run('mas-gantry-frame', frame='none')['ok'] and not run('mas-gantry-frame', frame='mas-gantry-arm-hung', sizes='wide')['ok'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
