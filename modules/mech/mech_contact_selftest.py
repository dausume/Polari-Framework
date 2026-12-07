"""
@module mech.mech_contact_selftest

cft-3 selftests for mech.custom.contact_forces. Everything asserted
here is HAND-COMPUTED first (SI units; steel E = 200 GPa, ν = 0.3 are
TEST INPUTS, not defaults):

  press fit   same material, solid shaft: p = E·δ·(D² − d²)/(2·d·D²)
              d = 10 mm, D = 20 mm, δ = 10 µm:
              p = 2e11·1e-5·(4e-4 − 1e-4)/(2·0.01·4e-4) = 600/8e-6 = 75 MPa
              F = μ·p·π·d·L = 0.15·75e6·π·0.01·0.02 = 7068.6 N
              T = F·d/2 = 7068.6·0.005 = 35.343 N·m
              σ_t,hub = p·(D² + d²)/(D² − d²) = 75·5/3 = 125 MPa
              hollow d_i = 5 mm: p = E·δ·(D²−d²)(d²−d_i²)/(2·d³·(D²−d_i²))
              = 2e6·(3e-4·0.75e-4)/(2e-6·3.75e-4) = 2e6·30 = 60 MPa
              D → ∞ (10 m): p → E·δ/(2·d) = 2e6/0.02 = 100 MPa
              range δ 5..15 µm: p 37.5..112.5 MPa, F ratio 3
  snap fit    E 2 GPa, b 5, h 1.5, L 15, y 1 mm:
              I = 5e-3·(1.5e-3)³/12 = 1.40625e-12 m⁴
              P = 3·2e9·1.40625e-12·1e-3/(15e-3)³ = 8.4375e-6/3.375e-6 = 2.5 N
              ε = 3·1.5e-3·1e-3/(2·(15e-3)²) = 4.5e-6/4.5e-4 = 0.01
              α 30°, μ 0.3: W = 2.5·(0.3 + 0.57735)/(1 − 0.173205)
                             = 2.5·0.87735/0.826795 = 2.6529 N
  Hertz       steel on steel: E* = 2e11/(2·0.91) = 1.0989e11 Pa
              sphere R 5 mm, F 100 N: a³ = 3·100·0.005/(4·1.0989e11)
                = 1.5/4.3956e11 = 3.4125e-12 → a = 1.5055e-4 m
              p0 = 3·100/(2π·a²) = 300/(2π·2.2666e-8) = 2.1065e9 Pa
              δ = a²/R = 2.2666e-8/0.005 = 4.533e-6 m
              cylinder R 5 mm, L 10 mm, F 1000 N:
              b² = 4·1000·0.005/(π·0.01·1.0989e11) = 20/3.4523e9 = 5.7932e-9
                → b = 7.6113e-5 m; p0 = 2000/(π·7.6113e-5·0.01) = 8.3641e8 Pa

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_contact_selftest
"""
import math

from mech.custom.contact_forces import (
    combined_modulus, compare_to_capability, effective_radius, hertz_line,
    hertz_point, press_fit, press_fit_pressure, sliding_insertion,
    snap_fit_cantilever,
)

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra else ''))


def close(a, b, rel=1e-4):
    return a is not None and b is not None and math.isclose(a, b, rel_tol=rel)


E_ST, NU_ST = 200e9, 0.3   # test inputs (steel), not defaults

# ── press fit ─────────────────────────────────────────────────────
print('── press fit (Lamé, Shigley §3-16) ──')
pf = press_fit(10e-6, 0.010, 0.020, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('same material solid: p = E·δ·(D²−d²)/(2dD²) = 2e11·1e-5·3e-4/8e-6 = 75 MPa',
      close(pf['pressure_pa_max'], 75e6), f"{pf['pressure_pa_max']:.6g}")
check('F = μ·p·π·d·L = 0.15·75e6·π·0.01·0.02 = 7068.6 N',
      close(pf['insertion_force_n_max'], 0.15 * 75e6 * math.pi * 0.01 * 0.02)
      and close(pf['insertion_force_n_max'], 7068.58, 1e-5),
      f"{pf['insertion_force_n_max']:.6g}")
check('T = F·d/2 = 7068.6·0.005 = 35.343 N·m',
      close(pf['holding_torque_nm_max'], 35.343, 1e-4), f"{pf['holding_torque_nm_max']:.6g}")
check('hub hoop at bore = p·(D²+d²)/(D²−d²) = 75·5/3 = 125 MPa',
      close(pf['hub_hoop_stress_pa_max'], 125e6), f"{pf['hub_hoop_stress_pa_max']:.6g}")
check('solid shaft hoop at surface = −p = −75 MPa',
      close(pf['shaft_hoop_stress_pa_max'], -75e6))
check('result names inputs, formula, basis and units',
      pf['status'] == 'evaluated' and pf['inputs']['mu'] == 0.15 and 'Shigley' in pf['basis']
      and pf['units']['insertion_force_n_max'] == 'N' and 'μ·p·π·d·L' in pf['formula'])
hol = press_fit_pressure(10e-6, 0.010, 0.020, E_ST, NU_ST, E_ST, NU_ST, shaft_inner_d_m=0.005)
check('hollow d_i 5 mm: p = Eδ(D²−d²)(d²−di²)/(2d³(D²−di²)) = 2e6·30 = 60 MPa',
      close(hol['pressure_pa'], 60e6), f"{hol['pressure_pa']:.6g}")
mixed = press_fit_pressure(10e-6, 0.010, 0.020, E_ST, NU_ST, 70e9, 0.33)
# Shigley 3-56 by hand: hub (1/70e9)(5/3 + 0.33) = 1.99667/70e9 = 2.85238e-11;
# shaft (1/2e11)(1 − 0.3) = 3.5e-12; sum 3.20238e-11; p = 1e-5/(0.01·3.20238e-11) = 31.227 MPa
check('steel in aluminium (70 GPa, 0.33): p = 1e-5/(0.01·(1.99667/7e10 + 0.7/2e11)) = 31.227 MPa',
      close(mixed['pressure_pa'], 31.2268e6, 1e-4), f"{mixed['pressure_pa']:.6g}")
z = press_fit(0.0, 0.010, 0.020, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('zero interference → zero pressure and zero force',
      z['pressure_pa_max'] == 0.0 and z['insertion_force_n_max'] == 0.0)
cl = press_fit(-5e-6, 0.010, 0.020, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('negative interference (clearance) → p = 0, flagged clearance',
      cl['pressure_pa_max'] == 0.0 and cl['clearance_max'] is True)
big = press_fit_pressure(10e-6, 0.010, 10.0, E_ST, NU_ST, E_ST, NU_ST)
check('D → large (10 m): p → E·δ/(2d) = 2e6/0.02 = 100 MPa',
      close(big['pressure_pa'], 100e6, 1e-5), f"{big['pressure_pa']:.8g}")
rg = press_fit((5e-6, 15e-6), 0.010, 0.020, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('range δ 5..15 µm → p 37.5..112.5 MPa',
      close(rg['pressure_pa_min'], 37.5e6) and close(rg['pressure_pa_max'], 112.5e6)
      and rg['is_range'] is True)
check('…force max/min = 15/5 = 3 (same ratio as the interference)',
      close(rg['insertion_force_n_max'] / rg['insertion_force_n_min'], 3.0, 1e-9))
check('…and the 10 µm force 7068.6 N lies at the midpoint (linear in δ)',
      close((rg['insertion_force_n_min'] + rg['insertion_force_n_max']) / 2, 7068.58, 1e-5))
nm = press_fit(10e-6, 0.010, 0.020, 0.020, E_ST, NU_ST, None, NU_ST, None)
check('missing hub modulus and μ → not-evaluated naming both, no default',
      nm['status'] == 'not-evaluated' and nm['missing'] == ['E_hub', 'mu']
      and 'insertion_force_n_max' not in nm, nm['why'])
bad = press_fit(10e-6, 0.020, 0.010, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('hub outer D < d → not-evaluated with the reason',
      bad['status'] == 'not-evaluated' and 'hub outer D' in bad['why'])
half = press_fit((5e-6, None), 0.010, 0.020, 0.020, E_ST, NU_ST, E_ST, NU_ST, 0.15)
check('range with a missing end → not-evaluated', half['status'] == 'not-evaluated')

# ── snap fit ──────────────────────────────────────────────────────
print('── snap fit (straight cantilever, Bayer guide) ──')
sf = snap_fit_cantilever(2e9, 5e-3, 1.5e-3, 15e-3, 1e-3, math.radians(30), 0.3)
check('I = b·h³/12 = 5e-3·3.375e-9/12 = 1.40625e-12 m⁴', close(sf['second_moment_m4'], 1.40625e-12))
check('P = 3·E·I·y/L³ = 8.4375e-6/3.375e-6 = 2.5 N', close(sf['deflection_force_n'], 2.5),
      f"{sf['deflection_force_n']:.6g}")
check('ε = 3·h·y/(2L²) = 4.5e-6/4.5e-4 = 0.01', close(sf['peak_strain'], 0.01))
check('W = P·(μ + tan30°)/(1 − μ·tan30°) = 2.5·0.87735/0.826795 = 2.6529 N',
      close(sf['mating_force_n'], 2.6529, 1e-4), f"{sf['mating_force_n']:.6g}")
check('states constant-section small-deflection assumptions',
      any('constant rectangular section' in a for a in sf['assumptions'])
      and any('small deflection' in a for a in sf['assumptions']))
s0 = snap_fit_cantilever(2e9, 5e-3, 1.5e-3, 15e-3, 1e-3, 0.0, 0.0)
check('α = 0 and μ = 0 → W = 0 (but P still 2.5 N)',
      s0['mating_force_n'] == 0.0 and close(s0['deflection_force_n'], 2.5))
lock = snap_fit_cantilever(2e9, 5e-3, 1.5e-3, 15e-3, 1e-3, math.radians(80), 0.3)
check('α 80°, μ 0.3: μ·tanα = 0.3·5.671 = 1.70 > 1 → self-locking, W = ∞',
      lock['self_locking'] is True and math.isinf(lock['mating_force_n']))
check('no allowable strain → strain check not-evaluated',
      sf['strain_check']['status'] == 'not-evaluated')
sa = snap_fit_cantilever(2e9, 5e-3, 1.5e-3, 15e-3, 1e-3, math.radians(30), 0.3, allowable_strain=0.008)
check('allowable 0.008 < ε 0.01 → strain fail, margin −0.002',
      sa['strain_check']['verdict'] == 'fail' and close(sa['strain_check']['margin'], -0.002))
sm = snap_fit_cantilever(None, 5e-3, 1.5e-3, 15e-3, 1e-3, math.radians(30), 0.3)
check('missing E → not-evaluated naming E', sm['status'] == 'not-evaluated' and sm['missing'] == ['E'])

# ── sliding ───────────────────────────────────────────────────────
print('── sliding insertion (Coulomb) ──')
sl = sliding_insertion(50.0, 0.4, 0.3)
check('N 50 N: F_s = 0.4·50 = 20 N, F_k = 0.3·50 = 15 N',
      close(sl['static_force_n'], 20.0) and close(sl['kinetic_force_n'], 15.0))
slm = sliding_insertion(50.0, 0.4, None)
check('missing μ_k → not-evaluated (μ_s is not reused)',
      slm['status'] == 'not-evaluated' and slm['missing'] == ['mu_kinetic'])

# ── Hertz ─────────────────────────────────────────────────────────
print('── Hertz (Johnson, Contact Mechanics) ──')
em = combined_modulus(E_ST, NU_ST, E_ST, NU_ST)
check('E* steel/steel = 2e11/(2·0.91) = 1.0989e11 Pa', close(em['E_star_pa'], 1.098901e11, 1e-6))
hp = hertz_point(100.0, 5e-3, E_ST, NU_ST, E_ST, NU_ST)
check('sphere on flat: a = (3FR/(4E*))^(1/3) = (3.4125e-12)^(1/3) = 1.5055e-4 m',
      close(hp['contact_radius_m'], 1.50554e-4, 1e-4), f"{hp['contact_radius_m']:.6g}")
check('…p0 = 3F/(2πa²) = 300/(2π·2.2666e-8) = 2.1065e9 Pa',
      close(hp['peak_pressure_pa'], 2.1065e9, 1e-4), f"{hp['peak_pressure_pa']:.6g}")
check('…p0 = 1.5 × mean (mean = F/(πa²))',
      close(hp['peak_pressure_pa'], 1.5 * hp['mean_pressure_pa'], 1e-12)
      and close(hp['mean_pressure_pa'], 100.0 / (math.pi * hp['contact_radius_m'] ** 2), 1e-12))
check('…approach δ = a²/R = 2.2666e-8/0.005 = 4.533e-6 m',
      close(hp['approach_m'], 4.5333e-6, 1e-4), f"{hp['approach_m']:.6g}")
check('…named sphere-on-flat, Johnson basis, units',
      hp['check'] == 'hertz-sphere-on-flat' and 'Johnson' in hp['basis']
      and hp['units']['contact_radius_m'] == 'm')
ss = hertz_point(100.0, 10e-3, E_ST, NU_ST, E_ST, NU_ST, R2_m=10e-3)
check('sphere on sphere R1 = R2 = 10 mm → R = 5 mm, same a as the flat case',
      ss['check'] == 'hertz-sphere-on-sphere' and close(ss['R_eff_m'], 5e-3)
      and close(ss['contact_radius_m'], hp['contact_radius_m'], 1e-12))
er = effective_radius(5e-3, -6e-3)
check('ball 5 mm in a 6 mm concave groove: 1/R = 1/5 − 1/6 → R = 30 mm',
      close(er['R_eff_m'], 30e-3))
conf = hertz_point(100.0, 5e-3, E_ST, NU_ST, E_ST, NU_ST, R2_m=-5e-3)
check('conforming (concave = convex radius) → not-evaluated, says conform',
      conf['status'] == 'not-evaluated' and 'conform' in conf['why'])
hl = hertz_line(1000.0, 10e-3, 5e-3, E_ST, NU_ST, E_ST, NU_ST)
check('cylinder on flat: b = √(4FR/(πLE*)) = √(5.7932e-9) = 7.6113e-5 m',
      close(hl['half_width_m'], 7.6113e-5, 1e-4), f"{hl['half_width_m']:.6g}")
check('…p0 = 2F/(πbL) = 2000/(π·7.6113e-5·0.01) = 8.3641e8 Pa',
      close(hl['peak_pressure_pa'], 8.3641e8, 1e-4), f"{hl['peak_pressure_pa']:.6g}")
check('…mean = F/(2bL) = (π/4)·p0',
      close(hl['mean_pressure_pa'], math.pi / 4 * hl['peak_pressure_pa'], 1e-12))
check('…no approach key (line contact approach depends on far-field support)',
      'approach_m' not in hl and hl['check'] == 'hertz-cylinder-on-flat')
pc = hertz_line(1000.0, 10e-3, 10e-3, E_ST, NU_ST, E_ST, NU_ST, R2_m=10e-3)
check('parallel cylinders R1 = R2 = 10 mm → R = 5 mm, same b as the flat case',
      pc['check'] == 'hertz-parallel-cylinders' and close(pc['half_width_m'], hl['half_width_m'], 1e-12))
hm = hertz_point(100.0, 5e-3, E_ST, None, E_ST, NU_ST)
check('missing ν1 → not-evaluated naming nu1', hm['status'] == 'not-evaluated' and hm['missing'] == ['nu1'])
hz = hertz_point(0.0, 5e-3, E_ST, NU_ST, E_ST, NU_ST)
check('zero force → zero radius and zero pressure', hz['contact_radius_m'] == 0 and hz['peak_pressure_pa'] == 0)

# ── capability ────────────────────────────────────────────────────
print('── capability comparison ──')
req = (rg['insertion_force_n_min'], rg['insertion_force_n_max'])   # 3534.3 .. 10603 N
cp = compare_to_capability(req, 20000.0, 'arbor press rating (test input)')
check('10603 N ≤ 20000 N → pass, margin 20000 − 10603 = 9396.6 N',
      cp['verdict'] == 'pass' and close(cp['margin'], 20000.0 - 3 * 3534.29, 1e-4)
      and cp['limit'] == 20000.0 and close(cp['required_max'], 10602.9, 1e-4), f"{cp['margin']:.6g}")
cf = compare_to_capability(req, 5000.0, 'two-hand push (test input)')
check('10603 N > 5000 N → fail, margin −5603 N, partly within (min 3534 N ≤ 5000)',
      cf['verdict'] == 'fail' and close(cf['margin'], 5000.0 - 10602.9, 1e-4)
      and cf['partly_within'] is True and '5000' in cf['why'], cf['why'])
cf2 = compare_to_capability(2.6529, 2.0, 'one-finger push (test input)')
check('scalar 2.6529 N > 2.0 N → fail, not partly within',
      cf2['verdict'] == 'fail' and cf2['partly_within'] is False)
ci = compare_to_capability(lock['mating_force_n'], 50.0, 'hand push (test input)')
check('self-locking W = ∞ → fail', ci['verdict'] == 'fail')
cn = compare_to_capability(req, None, None)
check('no limit → not-evaluated naming limit and limit_basis',
      cn['verdict'] == 'not-evaluated' and cn['missing'] == ['limit', 'limit_basis'])
cr = compare_to_capability(None, 100.0, 'x')
check('no requirement → not-evaluated naming required',
      cr['verdict'] == 'not-evaluated' and cr['missing'] == ['required'])

print()
n = sum(1 for r in _results if r)
print(f'{n}/{len(_results)} checks passed')
raise SystemExit(0 if n == len(_results) else 1)
