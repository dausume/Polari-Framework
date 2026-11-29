"""
@module mech.mech_ghost_selftest

dma-7 (EMBEDDED_PLAN_SET_REVIEW_R1 §3.4, R-8; DATA_MODEL_ALIGNMENT_PLAN F9):
ghost actuation. A position / velocity drive on a MechMotionCase IS the
ideal actuator: the joint follows the profile exactly and the run reports
the force / torque and power that took. Everything asserted here is
HAND-COMPUTED first (g = 9.80665 m/s²):

  slide       m = 2 kg, μ_s = μ_k = 0.3, v = 50 mm/s constant, no detent:
              N = m·g = 2 × 9.80665 = 19.6133 N
              F = μ·N = 0.3 × 19.6133 = 5.88399 N   (q̈ = 0, so no m·a term)
              P = F·v = 5.88399 × 0.050 = 0.2941995 W; RMS F = F (constant)
  sinusoid    x = A·sin ωt, A = 10 mm = 0.010 m, ω = 2π rad/s (1 Hz), m = 2 kg,
              μ = 0, recorded every dt = 0.001 s over T = 1 s:
              F = m·ẍ = −m·A·ω²·sin ωt, amplitude m·A·ω²
                = 2 × 0.010 × 39.4784176 = 0.789568352 N
              RMS = amplitude/√2 = 0.558309 N
              P = F·v = −m·A²·ω³·sin ωt·cos ωt = −(m·A²·ω³/2)·sin 2ωt,
              peak m·A²·ω³/2 = 2 × 1e-4 × 248.050213 / 2 = 0.0248050213 W
              at t = T/8 = 0.125 s (sin 2ωt = 1), a recorded grid point
  sin start   the profile starts with velocity A·ω while the body was at
              rest (the engine holds q(t<0) = q(0)), so sample 0 is an
              impulse: F0 = m·(q(h) − 2q(0) + q(0))/h² = m·A·sin(ωh)/h²
              = 2 × 0.010 × sin(0.00628319)/1e-6 = 125.6629 N — reported,
              and the *_after_start values (samples 2…, as peak_after_start)
              are the ones compared with the amplitude
  rotary      J = 1e-3 kg·m², τ_s = 0.02, τ_k = 0.01 N·m, c = 1e-3 N·m·s/rad,
              constant load torque τ_L = 0.5 N·m, ω = 90 °/s = π/2 = 1.5707963 rad/s:
              τ = τ_L + τ_k + c·ω = 0.5 + 0.01 + 0.0015707963 = 0.5115707963 N·m
              P = τ·ω = 0.5115707963 × 1.5707963 = 0.8035735 W
  rotary fwd  same J, c = 0, τ_drive = 0.6 N·m against τ_L = 0.5:
              α = (0.6 − 0.5 − 0.01)/1e-3 = 90 rad/s², θ(0.1 s) = ½·90·0.01 = 0.45 rad

Tolerances, from the step h = 0.001 s (ωh = 0.0062832):
  - the engine's central second difference scales ẍ by 2(1 − cos ωh)/(ωh)²
    = 1 − (ωh)²/12 → 3.3e-6 relative; its central first difference scales
    v by sin(ωh)/(ωh) = 1 − (ωh)²/6 → 6.6e-6. Force amplitude: 1e-5
    relative; peak power (both): 2e-5 relative.
  - RMS after the start averages over [2h, T] instead of [0, T]: sin² is
    ≈ 0 on [0, 2h], so the mean of F² rises by T/(T − 2h) and the RMS by
    ≈ 2h/(2T) = 1.0e-3 (trapezoid error on a sampled sinusoid is far
    below that). Tolerance: 1.5e-3 relative.
  - constant cases: q̈ = 0 exactly on every sample → 1e-9 absolute.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_ghost_selftest
"""
import inspect
import json
import math
import types

from mech.custom.motion_engine import GHOST_LABEL, ghost_drive, required_drive
from mech.custom.motion_runs import RotaryModelError, build_model, run_polari
from mech.mech_motion_basis import DRIVE_SOURCES, MechMotionRun
from mech.mech_motion_seed import (
    ASSEMBLY, BALL_SLIDE_MU, JOINT, SEED_MECH_LOAD_CASES, SEED_MECH_MOTION_CASES,
    SEED_MECH_MOTION_CONTACTS, SEED_MECH_SIM_DEFINITIONS,
)

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []
G = 9.80665
NO_DETENT = {'detent': None}      # knob: the slide's default self-close detent off


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra else ''))


def rel(a, b):
    return abs(a - b) / abs(b)


def ns(**kw):
    return types.SimpleNamespace(**kw)


def _linear_mgr(mu, limits):
    """One slider, one sliding contact with mu, one 2 kg load."""
    joint = ns(name='g-slide', assembly_ref='g-asm', kind='slider',
               limits_json=json.dumps(limits), dof_json=json.dumps(['tz']))
    contact = ns(name='g-contact', assembly_ref='g-asm', joint_ref='g-slide', kind='sliding',
                 mu_json=json.dumps(dict(mu, basis='knob: ghost selftest')))
    load = ns(name='g-load', assembly_ref='g-asm', resultant_json='{}', notes='',
              loads_json=json.dumps([{'instance': 'g-body', 'kind': 'mass', 'value': 2.0,
                                      'point_json': {'x_mm': 0.0}, 'basis': 'knob: selftest'}]))
    return ns(idList=[], objectTables={
        'MechAssembly': {'g-asm': ns(name='g-asm')}, 'MechJoint': {'g-slide': joint},
        'MechContact': {'g-contact': contact}, 'MechPartInstance': {},
        'MechLoadCase': {'g-load': load}, 'MechMotionCase': {},
        'SimulationRun': {}, 'MechMotionRun': {}, 'MechMotionSimState': {}, 'MechMotionVector': {},
    }), load


def _case(name, drive, formula, duration, step, **kw):
    return ns(name=name, assembly_ref=kw.pop('assembly_ref', 'g-asm'),
              joint_ref=kw.pop('joint_ref', 'g-slide'), drive=drive, formula=formula,
              force_n=kw.pop('force_n', -1.0), torque_nm=kw.pop('torque_nm', -1.0),
              duration_s=duration, step_s=step, checks_json='[]', contact_ref='',
              running_gear='slide', notes='', **kw)


def _ghost_marks(out, mgr):
    """Every place the label / source must be, for one run_polari output."""
    run = out['run']
    report = json.loads(run.report_json)
    prov = json.loads(run.provenance_json)
    vecs = [v for v in mgr.objectTables['MechMotionVector'].values() if v.run_ref == run.name]
    return (run.drive_source == 'ghost' and out['drive_source'] == 'ghost'
            and out['ghost_label'] == GHOST_LABEL and out['result']['ghost_label'] == GHOST_LABEL
            and report['ghost_label'] == GHOST_LABEL and report['summary']['ghost_label'] == GHOST_LABEL
            and report['drive_source'] == 'ghost' and report['honesty'].startswith(GHOST_LABEL)
            and prov['ghost_label'] == GHOST_LABEL and GHOST_LABEL in out['sim_run'].label
            and bool(vecs) and all(GHOST_LABEL in v.basis for v in vecs))


ghost_runs = []   # (label, out, mgr) of every kinematic run made here

print('== the vocabulary ==')
check('the label is exactly the fixed sentence',
      GHOST_LABEL == 'Ghost actuation: ideal drive, not a real motor or firmware')
check("DRIVE_SOURCES = ghost | firmware-in-loop | measured | force-drive",
      DRIVE_SOURCES == ('ghost', 'firmware-in-loop', 'measured', 'force-drive'))
check("MechMotionRun.drive_source defaults to '' (undetermined) so rows from before dma-7 stay valid",
      inspect.signature(MechMotionRun.__init__).parameters['drive_source'].default == '')

print('== constant-velocity slide with friction: F = μ·N ==')
mgr, load = _linear_mgr({'static': 0.3, 'kinetic': 0.3}, {'length_min': 0, 'length_max': 1000})
N_hand = 2.0 * 9.80665                     # 19.6133 N
F_hand = 0.3 * N_hand                      # 5.88399 N
P_hand = F_hand * 0.050                    # 0.2941995 W
slide = _case('g-slide-v50', 'velocity', '50', 1.0, 0.01)
out = run_polari(mgr, slide, load, knobs=NO_DETENT)
ghost_runs.append(('slide v = 50 mm/s', out, mgr))
summ = json.loads(out['run'].report_json)['summary']
forces = [s['drive'] for s in out['result']['steps']]
check(f'every sample needs μ·N = 0.3 × 19.6133 = {F_hand:.5f} N',
      all(abs(f - F_hand) < 1e-9 for f in forces), f'min {min(forces):.9f} max {max(forces):.9f}')
check(f"summary peak = mean = RMS = {F_hand:.5f} N",
      abs(summ['peak_drive'] - F_hand) < 1e-9 and abs(summ['mean_drive'] - F_hand) < 1e-9
      and abs(summ['rms_drive'] - F_hand) < 1e-9, f"rms {summ['rms_drive']:.9f}")
check(f'peak power = RMS power = F·v = 5.88399 × 0.05 = {P_hand:.7f} W',
      abs(summ['peak_power_w'] - P_hand) < 1e-9 and abs(summ['rms_power_w'] - P_hand) < 1e-9,
      f"peak {summ['peak_power_w']:.9f}")
model, _ = build_model(mgr, slide, load, NO_DETENT)
gd = ghost_drive(model, {'kind': 'velocity', 'formula': '50'}, 1.0, 0.001, 0.01)
rd = required_drive(model, {'kind': 'velocity', 'formula': '50'}, 1.0, 0.001, 0.01)
check('ghost_drive keeps every required_drive key and value, and adds rms / power / label',
      all(k in gd and (gd[k] == rd[k] if k != 'result' else True) for k in rd)
      and abs(gd['rms'] - F_hand) < 1e-9 and abs(gd['peak_power'] - P_hand) < 1e-9
      and gd['ghost_label'] == GHOST_LABEL and gd['drive_source'] == 'ghost')
try:
    ghost_drive(model, {'kind': 'force', 'value': 5.0}, 1.0, 0.001)
    refused = False
except ValueError as exc:
    refused = 'not a ghost actuator' in str(exc)
check('ghost_drive refuses a force drive (a force drive is not a ghost actuator)', refused)

print('== sinusoidal position on a frictionless 2 kg mass ==')
mgr, load = _linear_mgr({'static': 0.0, 'kinetic': 0.0}, {'length_min': -1000, 'length_max': 1000})
A, w, m, h, T = 0.010, 2 * math.pi, 2.0, 0.001, 1.0
amp = m * A * w ** 2                       # 0.789568352 N
rms_hand = amp / math.sqrt(2)              # 0.558309 N
p_peak = m * A ** 2 * w ** 3 / 2           # 0.0248050213 W
F0 = m * A * math.sin(w * h) / h ** 2      # 125.6629 N
sine = _case('g-sine', 'position', '10*sin(2*pi*time)', T, h)
out = run_polari(mgr, sine, load, knobs=NO_DETENT)
ghost_runs.append(('sinusoid x = 10 sin 2πt mm', out, mgr))
summ = json.loads(out['run'].report_json)['summary']
check(f'force amplitude (after the start) = m·A·ω² = 2 × 0.010 × 39.4784 = {amp:.6f} N within 1e-5',
      rel(summ['peak_drive_after_start'], amp) < 1e-5, f"{summ['peak_drive_after_start']:.9f}")
check(f'RMS (after the start) = amplitude/√2 = {rms_hand:.6f} N within 1.5e-3 (window bias ≈ h/T = 1e-3)',
      rel(summ['rms_drive_after_start'], rms_hand) < 1.5e-3,
      f"{summ['rms_drive_after_start']:.6f}, rel {rel(summ['rms_drive_after_start'], rms_hand):.2e}")
check(f'peak power (after the start) = m·A²·ω³/2 = 2 × 1e-4 × 248.0502 / 2 = {p_peak:.8f} W within 2e-5',
      rel(summ['peak_power_after_start_w'], p_peak) < 2e-5, f"{summ['peak_power_after_start_w']:.10f}")
pk_t = ghost_drive(build_model(mgr, sine, load, NO_DETENT)[0],
                   {'kind': 'position', 'formula': '10*sin(2*pi*time)'}, T, h, h)['peak_power_after_start_t']
check('ghost_drive puts the after-start power peak at a t where sin 2ωt = ±1',
      any(abs(pk_t - t) < 1e-9 for t in (0.125, 0.375, 0.625, 0.875)), f't = {pk_t}')
check(f'the start impulse is REPORTED, not hidden: F(0) = m·A·sin(ωh)/h² = {F0:.4f} N = the full peak',
      rel(summ['peak_drive'], F0) < 1e-9 and summ['peak_drive_t_s'] == 0.0, f"{summ['peak_drive']:.6f}")

print('== a rotary ghost run with a constant load torque ==')
dyn = {'inertia_kg_m2': 1e-3, 'inertia_basis': 'knob: ghost selftest door leaf',
       'static_friction_nm': 0.02, 'kinetic_friction_nm': 0.01, 'viscous_nm_s_per_rad': 1e-3,
       'loss_basis': 'knob: hinge pin friction + grease drag, unmeasured',
       'load_torque_nm': 0.5,
       'load_torque_basis': 'knob: 0.5 N·m from a weight on a cable over a drum on the hinge axis '
                            '(constant arm), unmeasured'}
hinge = ns(name='g-hinge', assembly_ref='g-door', kind='revolute', dof_json='["rz"]', limits_json='{}')
rload = ns(name='g-door-load', assembly_ref='g-door', loads_json='[]', resultant_json='{}', notes='',
           rotary_dynamics_json=json.dumps(dyn))
rmgr = ns(idList=[], objectTables={
    'MechAssembly': {'g-door': ns(name='g-door')}, 'MechJoint': {'g-hinge': hinge},
    'MechContact': {}, 'MechPartInstance': {}, 'MechLoadCase': {'g-door-load': rload},
    'SimulationRun': {}, 'MechMotionRun': {}, 'MechMotionSimState': {}, 'MechMotionVector': {},
})
omega = math.pi / 2
tau_hand = 0.5 + 0.01 + 1e-3 * omega      # 0.5115707963 N·m
p_rot = tau_hand * omega                  # 0.8035735 W
swing = _case('g-door-swing', 'velocity', '90', 1.0, 0.01, assembly_ref='g-door', joint_ref='g-hinge')
out = run_polari(rmgr, swing, rload)
ghost_runs.append(('rotary door 90 °/s against 0.5 N·m', out, rmgr))
summ = json.loads(out['run'].report_json)['summary']
torques = [s['drive'] for s in out['result']['steps']]
check(f'every sample needs τ_L + τ_k + c·ω = 0.5 + 0.01 + 0.0015708 = {tau_hand:.10f} N·m',
      all(abs(t - tau_hand) < 1e-9 for t in torques), f'min {min(torques):.10f} max {max(torques):.10f}')
check(f'RMS torque = {tau_hand:.7f}; peak power = RMS power = τ·ω = {p_rot:.7f} W',
      abs(summ['rms_drive'] - tau_hand) < 1e-9 and abs(summ['peak_power_w'] - p_rot) < 1e-9
      and abs(summ['rms_power_w'] - p_rot) < 1e-9, f"{summ['peak_power_w']:.9f}")
check('the rotary model states the load torque and its basis',
      summ['load_torque']['value_nm'] == 0.5 and 'drum' in summ['load_torque']['basis']
      and 'constant signed torque' in summ['load_torque']['model'])

push = _case('g-door-push', 'force', '', 0.1, 0.01, assembly_ref='g-door', joint_ref='g-hinge', torque_nm=0.6)
rload.rotary_dynamics_json = json.dumps(dict(dyn, viscous_nm_s_per_rad=0.0))
fout = run_polari(rmgr, push, rload)
check('forward dynamics feel the load too: 0.6 N·m vs 0.5 + 0.01 → θ(0.1 s) = ½·90·0.01 = 0.45 rad',
      abs(fout['result']['steps'][-1]['q'] - 0.45) < 1e-9, f"{fout['result']['steps'][-1]['q']:.12f}")
check("a force-driven run is drive_source='force-drive' and carries no ghost label",
      fout['run'].drive_source == 'force-drive' and 'ghost_label' not in fout
      and 'ghost_label' not in json.loads(fout['run'].report_json)
      and GHOST_LABEL not in fout['run'].report_json)


def _refuses(mutate, needle):
    d = dict(dyn)
    case = swing
    saved = (rload.loads_json, case.contact_ref)
    d, rl_loads, contact = mutate(d)
    rload.rotary_dynamics_json, rload.loads_json, case.contact_ref = json.dumps(d), rl_loads, contact
    try:
        run_polari(rmgr, case, rload)
        ok = False
    except RotaryModelError as exc:
        ok = needle in str(exc)
    rload.loads_json, case.contact_ref = saved
    rload.rotary_dynamics_json = json.dumps(dyn)
    return ok


check('a load torque without a basis is refused',
      _refuses(lambda d: ({k: v for k, v in d.items() if k != 'load_torque_basis'}, '[]', ''), 'load_torque_basis'))
check('a non-finite load torque is refused',
      _refuses(lambda d: (dict(d, load_torque_nm=float('inf')), '[]', ''), 'load_torque_nm'))
check('spatial loads_json is still refused on a rotary run',
      _refuses(lambda d: (d, '[{"kind":"mass","value":1}]', ''), 'loads_json'))
check('contact_ref is still refused on a rotary run',
      _refuses(lambda d: (d, '[]', 'some-contact'), 'contact_ref'))
legacy = {k: v for k, v in dyn.items() if not k.startswith('load_torque')}
rload.rotary_dynamics_json = json.dumps(legacy)
check('a rotary row without load_torque_nm (before dma-7) runs with 0 N·m: τ = 0.01 + 0.0015708',
      all(abs(s['drive'] - (0.01 + 1e-3 * omega)) < 1e-9 for s in run_polari(rmgr, swing, rload)['result']['steps']))

print('== every kinematic run is ghost, labelled; force runs are force-drive ==')
for label, o, mg in ghost_runs:
    check(f"{label}: drive_source='ghost' and the label on run, report, summary, provenance, "
          f"SimulationRun and every vector", _ghost_marks(o, mg))


def _seed_mgr():
    joint = ns(name=JOINT, assembly_ref=ASSEMBLY, kind='slider',
               limits_json=json.dumps({'length_min': 0, 'length_max': 250}), dof_json=json.dumps(['tz']))
    contacts = [{'name': 'mfx-3-slide-left-contact', 'assembly_ref': ASSEMBLY, 'joint_ref': JOINT,
                 'kind': 'sliding', 'mu_json': json.dumps(BALL_SLIDE_MU)}] + SEED_MECH_MOTION_CONTACTS
    rows = lambda seed: {s['name']: ns(**s) for s in seed}  # noqa: E731
    return ns(idList=[], objectTables={
        'MechAssembly': {ASSEMBLY: ns(name=ASSEMBLY)}, 'MechJoint': {JOINT: joint},
        'MechContact': rows(contacts), 'MechPartInstance': {},
        'MechLoadCase': rows(SEED_MECH_LOAD_CASES), 'MechMotionCase': rows(SEED_MECH_MOTION_CASES),
        'SimulationDefinition': rows(SEED_MECH_SIM_DEFINITIONS),
        'SimulationRun': {}, 'MechMotionRun': {}, 'MechMotionSimState': {}, 'MechMotionVector': {},
    })


smgr = _seed_mgr()
load0 = next(iter(smgr.objectTables['MechLoadCase'].values()))
n_ghost = n_force = 0
seed_ok = True
for case in smgr.objectTables['MechMotionCase'].values():
    lc = next((l for l in smgr.objectTables['MechLoadCase'].values()
               if l.assembly_ref == case.assembly_ref), load0)
    o = run_polari(smgr, case, lc)
    if case.drive in ('position', 'velocity'):
        n_ghost += 1
        seed_ok &= _ghost_marks(o, smgr)
    else:
        n_force += 1
        seed_ok &= o['run'].drive_source == 'force-drive' and GHOST_LABEL not in o['run'].report_json
check(f'every SEEDED motion case: {n_ghost} kinematic → ghost + label, {n_force} force → force-drive, no label',
      seed_ok and n_ghost >= 1 and n_force >= 1)

print()
print(f'{sum(_results)}/{len(_results)} checks passed')
if not all(_results):
    raise SystemExit(1)
