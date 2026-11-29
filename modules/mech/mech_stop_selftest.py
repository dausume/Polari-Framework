"""
@module mech.mech_stop_selftest

cft-6 (CONTACT_AND_FASTENING_PLAN level C4): compliant stops in the 1-DOF
motion engine. A joint limit may carry a stop stiffness k and damping c;
the body then penetrates the limit and the stop pushes back with
F = max(0, k·x + c·ẋ). Absent stiffness = today's hard stop, bit for bit.
Everything asserted here is HAND-COMPUTED first.

NOTE on units: the engine reads `q0` in reported units (mm) but `v0` in SI
(m/s) — that is how integrate() has always behaved (pre-existing; left
unchanged so every hard-stop output stays identical). v0 = 0.5 below is
0.5 m/s = 500 mm/s.

  undamped    m = 2 kg, v = 0.5 m/s, k = 2e4 N/m, c = 0, no drive, no friction,
              q0 = 95 mm, limit 100 mm (entry at 0.005/0.5 = 0.01 s):
              √(k·m) = √(4e4) = 200 N·s/m → peak F = v·√(k·m) = 0.5 × 200 = 100 N
              √(m/k) = √(1e-4) = 0.01 s  → max penetration = v·√(m/k) = 5 mm
              contact = π·√(m/k) = 0.0314159 s (half a period), peak at
              0.01 + T_n/4 = 0.01 + 0.0157080 = 0.0257080 s, leaves at 0.5 m/s
              T_n = 2π·0.01 = 0.0628319 s
  damped      same, c = 20 N·s/m: ζ = c/(2√(km)) = 20/400 = 0.05, σ = c/2m = 5 /s,
              ω_n = √(k/m) = 100 rad/s, ω_d = ω_n√(1 − ζ²) = 99.874922 rad/s.
              x(t) = (v/ω_d)·e^(−σt)·sin ω_d t while k·x + c·ẋ > 0. The stop
              lets go (never pulls) where k·x + c·ẋ = 0:
                (k − cσ)·sin θ + c·ω_d·cos θ = 0 → tan θ = −c·ω_d/(k − cσ)
                = −1997.498/19900 = −0.1003768 → θ = π − 0.1000043 = 3.0415509,
                t_r = θ/ω_d = 0.0304536 s
              ẋ(t_r) = v·e^(−σ t_r)·(cos θ − (σ/ω_d)·sin θ) = −0.4293791 m/s
                → rebound speed 429.3791 mm/s < 500
              x(t_r) = (v/ω_d)·e^(−σ t_r)·sin θ = 0.42938 mm, so the body is
              still 0.43 mm in when the stop lets go; contact (x > 0) lasts
              t_r + x_r/|ẋ_r| = 0.0314536 s
              KE lost = ½m(v² − ẋ_r²) = 0.0656336 J = absorbed by the stop
                     = damper ∫c·ẋ² dt (0.0637900 J) + spring energy not
                       returned ½k·x_r² (0.0018437 J)
  static      F = 10 N pushing m = 2 kg into k = 2e4 N/m, c = 200 (ζ = 0.5):
              settles at x = F/k = 0.5 mm with stop force 10 N
              (decay e^(−σt), σ = c/2m = 50 /s: e^(−25) after 0.5 s)
  rows        slider 0…250 mm, stop_max k = 2e4 N/m, c = 0; 2 kg, frictionless,
              10 N pull from rest: v at 250 mm = √(2·(F/m)·0.25) = √2.5 = 1.5811388 m/s;
              in contact the constant pull shifts the equilibrium by
              x_s = F/k = 0.5 mm; amplitude A = √(x_s² + (v/ω_n)²)
              = √(0.25 + 250) mm = 15.819292 mm → x_max = 16.319292 mm,
              peak F = k·x_max = 326.38584 N
  rotary      J = 1e-3 kg·m², τ = 0.01 N·m, frictionless, stop at 30° = 0.5235988 rad,
              k = 50 N·m/rad, c = 0: ω at the stop = √(2·(τ/J)·θ) = √10.472 = 3.2360432 rad/s,
              ω_n = √(k/J) = 223.60680 rad/s, x_s = τ/k = 2e-4 rad,
              A = √(x_s² + (ω/ω_n)²) = 0.0144734 rad → peak = k·(x_s + A) = 0.7336704 N·m
              T_n = 2π/ω_n = 0.0280993 s
  ghost       velocity 10 mm/s from 0 into a stop at 5 mm, k = 1e3 N/m, c = 5 N·s/m,
              1 s: enters at 0.5 s; x(1 s) = 5 mm → required drive = k·x + c·v
              = 1e3 × 0.005 + 5 × 0.01 = 5.05 N; damper energy = c·v²·0.5 s
              = 5 × 1e-4 × 0.5 = 2.5e-4 J; absorbed = ½k·x² + c·v²·0.5 s
              = 0.0125 + 0.00025 = 0.01275 J
  refusal     dt ≤ T_n/20: m = 2, k = 2e4 → T_n/20 = 0.0628319/20 = 0.00314159 s;
              c = 2000 N·s/m → (π/10)·M/c = 0.3141593 × 2/2000 = 3.14159e-4 s

Tolerances, from the step:
  - dt = 1e-4 s = T_n/628: RK4 loses ≈ (ω_n·dt)⁶/72 = 1.4e-14 of the energy
    per step; the entry is split exactly on the free parabola and the exit
    / release by root finding, so energy, exit speed and contact time are
    held to 1e-9 relative (1e-9 s). The peak force / penetration are read
    on the step grid: under-read at most 1 − cos(π·dt/T_n) = 1.25e-5 →
    2e-5 relative.
  - at the coarsest admitted step dt = T_n/20 the bound is 1 − cos(π/20)
    = 1.23e-2; asserted within it, and the exit speed within 1e-3.
  - rows / rotary: engine dt 1e-4 s, record 1e-3 s: same 2e-5 sampling
    bound (rotary T_n/dt = 281 → 6.3e-5) → 1e-4 relative.
  - ghost: trapezoid on the 1e-3 s step; the entry step half-counts c·v²:
    ≤ c·v²·dt = 5e-7 J → 1e-6 J absolute.
  - hard-stop identity: sha256 of the canonical JSON of the full recorded
    trajectory and summary (engine cases) and of the steps, summary,
    report_json, MechMotionSimState rows and inputs sha (every seeded drawer
    run), recorded from the engine BEFORE cft-6 (2026-11-28, the working
    tree with dma-7) — equality, not a tolerance.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_stop_selftest
"""
import hashlib
import json
import math
import types

from mech.custom.motion_engine import (
    STOP_CRITERION, StopModelError, integrate, stop_step_limit,
)
from mech.custom.motion_runs import build_model, run_polari, stops_from_limits
from mech.mech_motion_seed import (
    ASSEMBLY, BALL_SLIDE_MU, JOINT, SEED_MECH_LOAD_CASES, SEED_MECH_MOTION_CASES,
    SEED_MECH_MOTION_CONTACTS, SEED_MECH_SIM_DEFINITIONS,
)

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra else ''))


def rel(a, b):
    return abs(a - b) / abs(b)


def ns(**kw):
    return types.SimpleNamespace(**kw)


def _stop(k, c, side='max'):
    return {side: {'stiffness': k, 'damping': c, 'stiffness_basis': 'knob: stop selftest',
                   'damping_basis': 'knob: stop selftest'}}


def _refused(fn, *needles):
    try:
        fn()
    except StopModelError as exc:
        return all(n in str(exc) for n in needles), str(exc)
    return False, 'not refused'


# ---------------------------------------------------------------------------
# the hard-stop fingerprints recorded BEFORE cft-6
# ---------------------------------------------------------------------------
HARD_STOP_SHA_BEFORE_CFT6 = {
    'engine:impact-hi': '812f30b130e8381310365f16e7b6f727930a2b2f509c119bb51a55f1584e0db1',
    'engine:impact-lo': '669a86771a3c179723d05adbc5003d683d2c7959bf37035fbc18569886631461',
    'engine:push-into-hi': '33aa245e715e4bc78650a53caf256b300ecf94be77ff2b67ea0f4819a740c870',
    'engine:position-past-hi': '33ab33542d3558357ee5578e91bfef92bfedf7387a02ede6eaa1362e2bdf4758',
    'engine:velocity-past-hi': '359c3d8f3d1d313c4ea185b90e4d427c80a5449236f2686d8c4c1813fe069738',
    'engine:rotary-into-hi': 'b706e643dfa29805aacd448f24b3417dd528243ae1f954a004a4cb8d3e5334f9',
    'seed:legacy-wooden-runner': '1a187ab4ae444628726950385d3c8c7ad3e4adfcd570cc6108922e9b31b4d8a2',
    'seed:open-position-100t': '250dec6ce3d9d22e705b4859ae33915ae3e0439f4fec5497107a871f1922503d',
    'seed:open-pull-5n': '1a3e78bd56692efad824e40a72ceb7cc5272487490ef92fc5cb10e15996b7d31',
    'seed:open-pull-loaded': '6c6a738678ba5aa7368e5349e177858d2d26a11883397c740f60ab25ba39ac5d',
}


def _sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'),
                                     default=str).encode('utf-8')).hexdigest()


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


def hard_stop_fingerprints():
    """sha256 of the full recorded trajectory + summary of each hard-stop
    engine case, and of the seeded drawer runs (steps, summary, report_json,
    MechMotionSimState rows, inputs sha). The same cases and the same
    hashing produced HARD_STOP_SHA_BEFORE_CFT6 on the pre-cft-6 engine."""
    out = {}
    eng = {
        'impact-hi': ({'coord': 'linear', 'inertia': 2.0, 'limits': (0, 100), 'v0': 0.5},
                      {'kind': 'force', 'value': 0.0}, 0.5, 1e-4, 1e-3),
        'impact-lo': ({'coord': 'linear', 'inertia': 2.0, 'limits': (-50, 100), 'v0': -0.4,
                       'friction': {'mu_s': 0.1, 'mu_k': 0.08, 'normal': 19.6133}},
                      {'kind': 'force', 'value': 0.0}, 0.5, 1e-4, 1e-3),
        'push-into-hi': ({'coord': 'linear', 'inertia': 1.2, 'limits': (0, 250),
                          'friction': {'mu_s': 0.03, 'mu_k': 0.02, 'normal': 11.76798},
                          'detent': {'force': 3.0, 'width': 4.0}},
                         {'kind': 'force', 'value': 50.0}, 0.3, 1e-3, 1e-2),
        'position-past-hi': ({'coord': 'linear', 'inertia': 2.0, 'limits': (0, 100)},
                             {'kind': 'position', 'formula': '200*time'}, 1.0, 1e-3, 1e-2),
        'velocity-past-hi': ({'coord': 'linear', 'inertia': 2.0, 'limits': (0, 100),
                              'friction': {'static': 1.0, 'kinetic': 0.5}},
                             {'kind': 'velocity', 'formula': '150'}, 1.0, 1e-3, 1e-2),
        'rotary-into-hi': ({'coord': 'rotary', 'inertia': 1e-3, 'limits': (-0.5, 0.5),
                            'friction': {'static': 0.02, 'kinetic': 0.01}, 'viscous_c': 1e-4},
                           {'kind': 'force', 'value': 0.05}, 0.6, 1e-3, 1e-3),
    }
    for name, (model, drive, t_end, dt, rdt) in eng.items():
        r = integrate(model, drive, t_end, dt, rdt)
        out['engine:' + name] = _sha({'steps': r['steps'], 'summary': r['summary']})
    mgr = _seed_mgr()
    load0 = next(iter(mgr.objectTables['MechLoadCase'].values()))
    for case in sorted(mgr.objectTables['MechMotionCase'].values(), key=lambda c: c.name):
        lc = next((l for l in sorted(mgr.objectTables['MechLoadCase'].values(), key=lambda l: l.name)
                   if l.assembly_ref == case.assembly_ref), load0)
        o = run_polari(mgr, case, lc)
        states = sorted((vars(s) for s in mgr.objectTables['MechMotionSimState'].values()
                         if s.run_ref == o['run'].name), key=lambda d: d['step'])
        out['seed:' + case.name] = _sha({'steps': o['result']['steps'], 'summary': o['result']['summary'],
                                         'report': json.loads(o['run'].report_json),
                                         'states': states, 'sha': o['inputs_sha256']})
    return out


def _linear_mgr(limits, mass=2.0):
    """One frictionless slider (mu 0 contact), one load of `mass` kg."""
    joint = ns(name='s-slide', assembly_ref='s-asm', kind='slider',
               limits_json=json.dumps(limits), dof_json=json.dumps(['tz']))
    contact = ns(name='s-contact', assembly_ref='s-asm', joint_ref='s-slide', kind='sliding',
                 mu_json=json.dumps({'static': 0.0, 'kinetic': 0.0, 'basis': 'knob: frictionless selftest'}))
    load = ns(name='s-load', assembly_ref='s-asm', resultant_json='{}', notes='',
              loads_json=json.dumps([{'instance': 's-body', 'kind': 'mass', 'value': mass,
                                      'point_json': {'x_mm': 0.0}, 'basis': 'knob: selftest'}]))
    return ns(idList=[], objectTables={
        'MechAssembly': {'s-asm': ns(name='s-asm')}, 'MechJoint': {'s-slide': joint},
        'MechContact': {'s-contact': contact}, 'MechPartInstance': {},
        'MechLoadCase': {'s-load': load}, 'MechMotionCase': {},
        'SimulationRun': {}, 'MechMotionRun': {}, 'MechMotionSimState': {}, 'MechMotionVector': {},
    }), joint, load


def _case(name, drive, duration, step, **kw):
    return ns(name=name, assembly_ref=kw.pop('assembly_ref', 's-asm'),
              joint_ref=kw.pop('joint_ref', 's-slide'), drive=drive, formula=kw.pop('formula', ''),
              force_n=kw.pop('force_n', -1.0), torque_nm=kw.pop('torque_nm', -1.0),
              duration_s=duration, step_s=step, checks_json='[]', contact_ref='',
              running_gear='slide', notes='', **kw)


def main():
    m, v, k = 2.0, 0.5, 2e4
    F_hand = v * math.sqrt(k * m)            # 0.5 × 200 = 100 N
    x_hand = v * math.sqrt(m / k) * 1000     # 0.5 × 0.01 m = 5 mm
    t_hand = math.pi * math.sqrt(m / k)      # 0.0314159 s
    T_n = 2 * math.pi * math.sqrt(m / k)     # 0.0628319 s
    base = {'coord': 'linear', 'inertia': m, 'limits': (0, 100), 'q0': 95.0, 'v0': v}

    print('== undamped stop: m = 2 kg at 0.5 m/s into k = 2e4 N/m ==')
    dt = 1e-4
    r = integrate(dict(base, stops=_stop(k, 0.0)), {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
    s = r['summary']
    v_out = -r['steps'][-1]['q_dot'] / 1000
    bound = 1 - math.cos(math.pi * dt / T_n)        # 1.25e-5
    check(f'peak force = v·√(k·m) = 0.5 × 200 = {F_hand:.1f} N within the grid bound 2e-5 '
          f'(1 − cos(π·dt/T_n) = {bound:.2e})',
          rel(s['stop_peak_force'], F_hand) < 2e-5 and s['stop_peak_force'] <= F_hand * (1 + 1e-9),
          f"{s['stop_peak_force']:.9f} N")
    check(f'max penetration = v·√(m/k) = 0.5 × 0.01 m = {x_hand:.1f} mm within 2e-5',
          rel(s['stop_max_penetration'], x_hand) < 2e-5, f"{s['stop_max_penetration']:.9f} mm")
    check(f'contact duration = π·√(m/k) = {t_hand:.7f} s (half a period) within 1e-9 s',
          abs(s['stop_contact_duration_s'] - t_hand) < 1e-9, f"{s['stop_contact_duration_s']:.12f}")
    check('enters at (100 − 95) mm / 0.5 m/s = 0.01 s; peaks at 0.01 + T_n/4 = 0.0257080 s within dt',
          abs(s['at_limit_first_t_s'] - 0.01) < 1e-12 and abs(s['stop_peak_force_t_s'] - (0.01 + T_n / 4)) <= dt,
          f"entry {s['at_limit_first_t_s']:.12f}, peak t {s['stop_peak_force_t_s']}")
    check('leaves at 0.5 m/s: |v_out − v|/v < 1e-9 (energy conserved; absorbed ≈ 0)',
          rel(v_out, v) < 1e-9 and abs(s['stop_energy_absorbed_j']) < 1e-9 * 0.5 * m * v * v
          and s['stop_damper_energy_j'] == 0.0 and not s['stop_in_contact_at_end'],
          f"v_out {v_out:.12f} m/s, absorbed {s['stop_energy_absorbed_j']:.2e} J")
    check('recorded states carry stop_force; at_limit is set while in the stop',
          all('stop_force' in st for st in r['steps'])
          and all(st['at_limit'] == (st['q'] > 100.0) for st in r['steps'])
          and r['units']['stop_force'] == 'N')
    check('the summary names the model, the criterion and both bases',
          s['stop_model'] == 'compliant' and s['stop_criterion'] == STOP_CRITERION
          and s['stops']['min'] == 'hard' and s['stops']['max']['stiffness_basis'] == 'knob: stop selftest'
          and 'no plasticity' in s['stop_basis'] and 'lumped' in s['stop_basis'])

    lo_r = integrate({'coord': 'linear', 'inertia': m, 'limits': (0, 100), 'q0': 5.0, 'v0': -v,
                      'stops': _stop(k, 0.0, 'min')}, {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
    check('the lower stop is the mirror: peak 100 N, penetration 5 mm, leaves at +0.5 m/s',
          rel(lo_r['summary']['stop_peak_force'], F_hand) < 2e-5
          and rel(lo_r['summary']['stop_max_penetration'], x_hand) < 2e-5
          and rel(lo_r['steps'][-1]['q_dot'] / 1000, v) < 1e-9 and lo_r['summary']['stops']['max'] == 'hard')

    dt20 = stop_step_limit(m, _stop(k, 0.0)['max'])['dt_max']   # T_n/20 = 0.00314159 s
    r20 = integrate(dict(base, stops=_stop(k, 0.0)), {'kind': 'force', 'value': 0.0}, 0.1, dt20, dt20)
    b20 = 1 - math.cos(math.pi / 20)                             # 0.0123
    check(f'at the coarsest admitted step T_n/20 = {dt20:.8f} s: peak within 1 − cos(π/20) = {b20:.4f}, '
          f'exit speed within 1e-3',
          F_hand * (1 - b20) <= r20['summary']['stop_peak_force'] <= F_hand * (1 + 1e-6)
          and rel(-r20['steps'][-1]['q_dot'] / 1000, v) < 1e-3
          and abs(r20['summary']['stops']['max']['peak_sampling_bound'] - b20) < 1e-12,
          f"peak {r20['summary']['stop_peak_force']:.4f} N, v_out {-r20['steps'][-1]['q_dot']:.4f} mm/s")

    print('== damped stop: c = 20 N·s/m (ζ = 0.05) ==')
    c = 20.0
    wn = math.sqrt(k / m)                            # 100 rad/s
    sig = c / (2 * m)                                # 5 /s
    wd = wn * math.sqrt(1 - (c / (2 * math.sqrt(k * m))) ** 2)   # 99.874922 rad/s
    th = math.pi - math.atan(c * wd / (k - c * sig))  # 3.0415509
    t_r = th / wd                                    # 0.0304536 s
    x_r = (v / wd) * math.exp(-sig * t_r) * math.sin(th)                       # 0.42938e-3 m
    v_r = v * math.exp(-sig * t_r) * (math.cos(th) - (sig / wd) * math.sin(th))  # −0.4293791 m/s
    ke_lost = 0.5 * m * (v * v - v_r * v_r)          # 0.0656336 J
    unret = 0.5 * k * x_r * x_r                      # 0.0018437 J
    rd = integrate(dict(base, stops=_stop(k, c)), {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
    sd = rd['summary']
    v_out_d = -rd['steps'][-1]['q_dot'] / 1000
    check(f'rebound speed < v, and = v·e^(−σt_r)·(cos θ − (σ/ω_d) sin θ) = {abs(v_r):.7f} m/s within 1e-9',
          v_out_d < v and rel(v_out_d, abs(v_r)) < 1e-9, f'{v_out_d:.12f} m/s')
    check(f'absorbed by the stop = KE lost = ½m(v² − v_r²) = {ke_lost:.7f} J within 1e-9',
          rel(sd['stop_energy_absorbed_j'], ke_lost) < 1e-9
          and rel(sd['stop_energy_absorbed_j'], 0.5 * m * (v * v - v_out_d * v_out_d)) < 1e-9,
          f"{sd['stop_energy_absorbed_j']:.12f} J")
    check(f'damper energy = KE lost − ½k·x_r² (spring energy not returned after the never-pull release) '
          f'= {ke_lost:.7f} − {unret:.7f} = {ke_lost - unret:.7f} J within 1e-9',
          rel(sd['stop_damper_energy_j'], ke_lost - unret) < 1e-9, f"{sd['stop_damper_energy_j']:.12f} J")
    check(f'so the damper takes the KE lost to within ½c²v²/k = ½·400·0.25/2e4 = 0.0025 J '
          f'(here {unret:.7f} J = {unret / ke_lost:.1%})',
          0 < sd['stop_energy_absorbed_j'] - sd['stop_damper_energy_j'] <= 0.5 * c * c * v * v / k)
    check(f'contact (x > 0) lasts t_r + x_r/|v_r| = {t_r + x_r / abs(v_r):.7f} s within 1e-9 s',
          abs(sd['stop_contact_duration_s'] - (t_r + x_r / abs(v_r))) < 1e-9,
          f"{sd['stop_contact_duration_s']:.12f}")
    check('damping lowers the peak force and the penetration below the undamped 100 N / 5 mm',
          sd['stop_peak_force'] < F_hand and sd['stop_max_penetration'] < x_hand,
          f"{sd['stop_peak_force']:.3f} N, {sd['stop_max_penetration']:.4f} mm")

    print('== the stop never pulls ==')
    heavy = integrate(dict(base, stops=_stop(k, 400.0)), {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
    every = [st['stop_force'] for rr in (r, rd, heavy, r20, lo_r) for st in rr['steps']]
    check(f'stop_force ≥ 0 on every recorded step of every run ({len(every)} samples, incl. ζ = 1)',
          min(every) >= 0.0 and heavy['summary']['stop_peak_force'] > 0, f'min {min(every)}')
    check('with ζ = 1 (c = 400) the stop still lets the body go: it ends outside, moving away',
          not heavy['summary']['stop_in_contact_at_end'] and heavy['steps'][-1]['q_dot'] < 0
          and heavy['steps'][-1]['q'] < 100.0)

    st_r = integrate({'coord': 'linear', 'inertia': m, 'limits': (0, 1), 'q0': 1.0,
                      'stops': _stop(k, 200.0)}, {'kind': 'force', 'value': 10.0}, 0.5, dt, 1e-3)
    end = st_r['steps'][-1]
    check('10 N pushed into k = 2e4, c = 200 settles at x = F/k = 0.5 mm with stop force 10 N (1e-6)',
          abs((end['q'] - 1.0) - 0.5) < 1e-6 and abs(end['stop_force'] - 10.0) < 1e-6
          and st_r['summary']['stop_in_contact_at_end'],
          f"x {end['q'] - 1.0:.9f} mm, F {end['stop_force']:.9f} N")

    print('== too coarse a step is refused, naming the criterion ==')
    ok, msg = _refused(lambda: integrate(dict(base, stops=_stop(k, 0.0)), {'kind': 'force', 'value': 0.0},
                                         0.1, 0.0032, 0.0032), 'T_n/20', '0.00314159', 'Suggested step')
    check('dt = 0.0032 s > T_n/20 = 0.0628319/20 = 0.00314159 s is refused with the suggested step', ok, msg[:160])
    ok, msg = _refused(lambda: integrate(dict(base, stops=_stop(k, 2000.0)), {'kind': 'force', 'value': 0.0},
                                         0.1, 1e-3, 1e-3), 'c*dt/M', '0.000314159')
    check('c = 2000: dt = 1e-3 > (π/10)·M/c = 3.14159e-4 s is refused on the damper criterion', ok, msg[-120:])
    ok, msg = _refused(lambda: integrate(dict(base, stops={'max': {'stiffness': k, 'damping': 0.0,
                                                                   'stiffness_basis': 'x'}}),
                                         {'kind': 'force', 'value': 0.0}, 0.1, dt), 'damping_basis')
    check('a stop without a damping basis is refused (every number carries its basis)', ok, msg)
    ok, msg = _refused(lambda: integrate(dict(base, stops={'max': {'damping': 0.0, 'stiffness_basis': 'x',
                                                                   'damping_basis': 'x'}}),
                                         {'kind': 'force', 'value': 0.0}, 0.1, dt), 'stiffness', 'no default')
    check('a stop without a stiffness is refused: there is no default stiffness', ok, msg)
    ok, msg = _refused(lambda: integrate({'coord': 'linear', 'inertia': m, 'limits': (0, None),
                                          'stops': _stop(k, 0.0)}, {'kind': 'force', 'value': 0.0}, 0.1, dt),
                       'no max limit')
    check('a stop on a side with no limit is refused', ok, msg)

    print('== no stiffness given: identical to the hard stop ==')
    now = hard_stop_fingerprints()
    for key, sha in HARD_STOP_SHA_BEFORE_CFT6.items():
        check(f'{key}: full trajectory + summary sha256 equals the pre-cft-6 engine', now.get(key) == sha,
              f'{now.get(key, "")[:12]} vs {sha[:12]}')
    hard = integrate(dict(base), {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
    for empty in (None, {}, {'max': None, 'min': None}):
        same = integrate(dict(base, stops=empty), {'kind': 'force', 'value': 0.0}, 0.1, dt, dt)
        check(f'stops = {empty!r} is the hard stop: every recorded step and the summary are equal',
              same['steps'] == hard['steps'] and same['summary'] == hard['summary'])
    check('the hard-stop result carries no stop keys (no stop_force on a step, no stop_* in the summary)',
          not any('stop_force' in st for st in hard['steps'])
          and not any(k_.startswith('stop') for k_ in hard['summary']) and 'stop_force' not in hard['units'])

    print('== rows: MechJoint.limits_json stop_max on a linear run ==')
    lim = {'length_min': 0, 'length_max': 250}
    stop_row = {'stiffness_n_per_m': 2e4, 'damping_n_s_per_m': 0.0,
                'stiffness_basis': 'knob: stop + cabinet side lumped, unmeasured',
                'damping_basis': 'knob: undamped bound'}
    mgr, joint, load = _linear_mgr(dict(lim, stop_max=stop_row))
    case = _case('s-pull', 'force', 0.4, 1e-3, force_n=10.0)
    coarse = _case('s-pull-coarse', 'force', 0.4, 0.01, force_n=10.0)
    knobs = {'detent': None, 'engine_dt_s': 1e-4}
    out = run_polari(mgr, case, load, knobs=knobs)
    rep = json.loads(out['run'].report_json)
    x_s, A = 0.5, math.sqrt(0.5 ** 2 + (math.sqrt(2.5) / 100 * 1000) ** 2)   # mm: 0.5, 15.819292
    check(f'10 N pull, 2 kg, frictionless: reaches 250 mm at √2.5 = 1.5811 m/s; peak = k·(x_s + A) '
          f'= 2e4 × {(x_s + A) / 1000:.9f} = {2e4 * (x_s + A) / 1000:.5f} N within 1e-4',
          rel(rep['summary']['stop_peak_force'], 2e4 * (x_s + A) / 1000) < 1e-4
          and rel(rep['summary']['stop_max_penetration'], x_s + A) < 1e-4,
          f"{rep['summary']['stop_peak_force']:.5f} N, {rep['summary']['stop_max_penetration']:.5f} mm")
    states = [s_ for s_ in mgr.objectTables['MechMotionSimState'].values() if s_.run_ref == out['run'].name]
    vec = mgr.objectTables['MechMotionVector'].get(f"{out['run'].name}:stop_force_n")
    check('the run writes stop_force on every MechMotionSimState row and a stop_force_n vector (N)',
          states and all(s_.stop_force >= 0 for s_ in states) and max(s_.stop_force for s_ in states) > 300
          and vec is not None and vec.units == 'N')
    check('report summary carries the stop numbers; honesty states the stop model',
          rep['summary']['stop_model'] == 'compliant' and 'stop_energy_absorbed_j' in rep['summary']
          and 'compliant stop' in rep['honesty'] and 'no plasticity' in rep['honesty'])
    model, _ = build_model(mgr, case, load, knobs)
    check('build_model maps stop_max to the engine stops in N/m with both bases; no stop_min = hard',
          model['stops'] == {'max': {'stiffness': 2e4, 'damping': 0.0,
                                     'stiffness_basis': stop_row['stiffness_basis'],
                                     'damping_basis': stop_row['damping_basis']}})
    sha_soft = out['inputs_sha256']
    hard_mgr, _, hard_load = _linear_mgr(lim)
    hout = run_polari(hard_mgr, case, hard_load, knobs=knobs)
    hrep = json.loads(hout['run'].report_json)
    check('the same joint WITHOUT stop keys is the hard stop: q_max = 250, no stop keys, no stop_force on rows, '
          'no stop vector, and a different inputs sha',
          hrep['summary']['q_max'] == 250.0 and not any(k_.startswith('stop') for k_ in hrep['summary'])
          and not any(hasattr(s_, 'stop_force') for s_ in hard_mgr.objectTables['MechMotionSimState'].values())
          and not any(n.endswith(':stop_force_n') for n in hard_mgr.objectTables['MechMotionVector'])
          and hout['inputs_sha256'] != sha_soft)
    bad = dict(stop_row)
    bad.pop('damping_n_s_per_m')
    joint.limits_json = json.dumps(dict(lim, stop_max=bad))
    ok, msg = _refused(lambda: run_polari(mgr, case, load, knobs=knobs), 'damping_n_s_per_m', 'no default')
    check('a row stop without damping_n_s_per_m is refused naming the key', ok, msg)
    joint.limits_json = json.dumps(dict(lim, stop_max={'stiffness_nm_per_rad': 5.0, 'damping_nm_s_per_rad': 0,
                                                       'stiffness_basis': 'x', 'damping_basis': 'x'}))
    ok, msg = _refused(lambda: run_polari(mgr, case, load, knobs=knobs), 'rotary units')
    check('rotary-unit keys on a linear joint are refused, never converted', ok, msg)
    joint.limits_json = json.dumps(dict(lim, stop_max=stop_row))
    ok, msg = _refused(lambda: run_polari(mgr, coarse, load, knobs={'detent': None, 'engine_dt_s': 0.01}),
                       'T_n/20', 'MechMotionCase.step_s', 'engine_dt_s')
    check('a run whose step is too coarse is refused naming the criterion and the two step knobs', ok, msg[-160:])
    check('stops_from_limits: no stop keys → None (the model is not touched)',
          stops_from_limits(lim, 'linear') is None and stops_from_limits({}, 'rotary') is None)

    print('== rows: a rotary stop at angle_max ==')
    dyn = {'inertia_kg_m2': 1e-3, 'inertia_basis': 'knob: stop selftest lid',
           'static_friction_nm': 0.0, 'kinetic_friction_nm': 0.0, 'viscous_nm_s_per_rad': 0.0,
           'loss_basis': 'knob: lossless analytical comparison'}
    hinge = ns(name='s-hinge', assembly_ref='s-lid', kind='revolute', dof_json='["rz"]',
               limits_json=json.dumps({'angle_min': 0, 'angle_max': 30,
                                       'stop_max': {'stiffness_nm_per_rad': 50.0, 'damping_nm_s_per_rad': 0.0,
                                                    'stiffness_basis': 'knob: lid stop, unmeasured',
                                                    'damping_basis': 'knob: undamped bound'}}))
    rload = ns(name='s-lid-load', assembly_ref='s-lid', loads_json='[]', resultant_json='{}', notes='',
               rotary_dynamics_json=json.dumps(dyn))
    rmgr = ns(idList=[], objectTables={
        'MechAssembly': {'s-lid': ns(name='s-lid')}, 'MechJoint': {'s-hinge': hinge},
        'MechContact': {}, 'MechPartInstance': {}, 'MechLoadCase': {'s-lid-load': rload},
        'SimulationRun': {}, 'MechMotionRun': {}, 'MechMotionSimState': {}, 'MechMotionVector': {},
    })
    rcase = _case('s-lid-push', 'force', 0.4, 1e-3, assembly_ref='s-lid', joint_ref='s-hinge', torque_nm=0.01)
    rout = run_polari(rmgr, rcase, rload, knobs={'engine_dt_s': 1e-4})
    rsum = json.loads(rout['run'].report_json)['summary']
    w_in = math.sqrt(2 * 0.01 / 1e-3 * math.radians(30))     # 3.2360432 rad/s
    wn_r = math.sqrt(50.0 / 1e-3)                            # 223.6068 rad/s
    xs_r = 0.01 / 50.0                                       # 2e-4 rad
    A_r = math.sqrt(xs_r ** 2 + (w_in / wn_r) ** 2)          # 0.0144734 rad
    check(f'0.01 N·m on 1e-3 kg·m² into k = 50 N·m/rad at 30°: peak = k·(x_s + A) = {50 * (xs_r + A_r):.7f} N·m '
          f'within 1e-4; penetration {xs_r + A_r:.7f} rad',
          rel(rsum['stop_peak_force'], 50 * (xs_r + A_r)) < 1e-4
          and rel(rsum['stop_max_penetration'], xs_r + A_r) < 1e-4,
          f"{rsum['stop_peak_force']:.7f} N·m, {rsum['stop_max_penetration']:.7f} rad")
    rvec = rmgr.objectTables['MechMotionVector'].get('s-lid-push@s-lid-load:stop_torque_nm')
    check('the rotary run records stop torque (N·m) per state and as a stop_torque_nm vector',
          rvec is not None and rvec.units == 'N·m' and rout['result']['units']['stop_force'] == 'N·m')

    print('== a ghost (velocity) drive into a compliant stop ==')
    g = integrate({'coord': 'linear', 'inertia': 2.0, 'limits': (0, 5), 'stops': _stop(1e3, 5.0)},
                  {'kind': 'velocity', 'formula': '10'}, 1.0, 1e-3, 1e-3)
    gs = g['summary']
    check('required drive at 1 s = k·x + c·v = 1e3 × 0.005 + 5 × 0.01 = 5.05 N; the stop force is the same',
          abs(g['steps'][-1]['drive'] - 5.05) < 1e-9 and abs(g['steps'][-1]['stop_force'] - 5.05) < 1e-9
          and abs(gs['stop_peak_force'] - 5.05) < 1e-9, f"{g['steps'][-1]['drive']:.12f} N")
    check('damper energy c·v²·0.5 s = 2.5e-4 J and absorbed ½k·x² + that = 0.01275 J, each within 1e-6 J',
          abs(gs['stop_damper_energy_j'] - 2.5e-4) < 1e-6 and abs(gs['stop_energy_absorbed_j'] - 0.01275) < 1e-6,
          f"{gs['stop_damper_energy_j']:.3e}, {gs['stop_energy_absorbed_j']:.6f} J")
    check('contact from 0.5 s to the end (0.5 s, within dt), still in contact; no step criterion for a ghost drive',
          abs(gs['stop_contact_duration_s'] - 0.5) <= 1e-3 and gs['stop_in_contact_at_end']
          and gs['stops']['max']['dt_max_s'] is None and 'no step criterion' in gs['stop_criterion'])

    print()
    print(f'{sum(_results)}/{len(_results)} checks passed')
    if not all(_results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
