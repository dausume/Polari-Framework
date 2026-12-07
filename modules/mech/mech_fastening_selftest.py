"""
@module mech.mech_fastening_selftest

cft-1 selftests for mech.custom.fastening. Every expected number is
HAND-COMPUTED first (arithmetic in the label or the comment beside it);
the engine works in SI, the hand sums are in mm / N / MPa where that is
easier to read and converted once.

  stress area   M3×0.5: 3 − 0.9382·0.5 = 2.5309; 2.5309² = 6.4055; ×π/4 = 5.031 mm²
                M5×0.8: 5 − 0.9382·0.8 = 4.2494; 4.2494² = 18.058; ×π/4 = 14.18 mm²
  torque        M5×0.8, μ_th = μ_head = 0.14, d_w = 8.0, D_h = 5.5 → D_m = 6.75 mm,
                d₂ = 5 − 0.6495·0.8 = 4.4804 mm, F = 5000 N:
                  pitch  5000·0.159·0.0008           = 0.6360 N·m
                  thread 5000·0.577·0.14·0.0044804   = 1.8096 N·m
                  head   5000·0.14·0.00675/2         = 2.3625 N·m
                  T                                  = 4.8081 N·m
  zero μ        T = 5000·0.159·0.0008 = 0.6360; F·P/2π = 4/6.28319 = 0.63662 N·m;
                0.159 vs 1/2π = 0.159155 → 0.097 % low
  worked joint  M5 steel E = 200 GPa, two 5 mm steel plates (grip 10), shank 4 + thread 6
                in the grip, D = 1.5·d = 7.5 mm, α = 30°:
                  A_d = π/4·25 = 19.635 mm², A_t = 14.182 mm²
                  1/k_b = 4/(200000·19.635) + 6/(200000·14.182)
                        = 1.0186e-6 + 2.1154e-6 = 3.1340e-6 mm/N → k_b = 319 090 N/mm
                  k_c (Shigley eq. 8-22, two equal members, D = 1.5d):
                    0.5774·π·200000·5 / (2·ln(5·(5.774 + 2.5)/(5.774 + 12.5)))
                    = 1 813 955 / (2·ln 2.26387) = 1 813 955 / 1.63414 = 1 110 030 N/mm
                  Φ = 319 090/(319 090 + 1 110 030) = 0.22328
                  α_A = 1.6: F_min = 5000/1.6 = 3125 N
                  slip  μ 0.2, q 1, F_Q 500 N: 0.2·3125 = 625 N → margin 625/500 − 1 = 0.25
                  sep   F_ext 2000 N: (1 − 0.22328)·2000 = 1553.4 N → margin 3125/1553.4 − 1 = 1.0117;
                        added screw load 0.22328·2000 = 446.6 N
                  tension S_p 580 MPa (test input): (5000 + 446.6)/14.182 = 384.05 MPa → margin 0.5102
                  strip  L_e 5 mm: A_n = 0.875·π·5·5 = 68.72 mm²; τ_u 30 MPa → 2061.7 N < 5446.6 N fail
                  head   A_p = π/4·(64 − 30.25) = 26.507 mm²; p = 5000/26.507 = 188.63 MPa
  run           turns = 5/0.8 = 6.25; k_s = 319 090·1 110 030/1 429 120 = 247 840 N/mm;
                dF/dθ = 247 840·0.8/2π = 31 556 N/rad; 5000 N from snug 0 at θ = 0.15845 rad

None of the strengths, friction values or scatter factors here is a
table value the engine carries: each is a TEST INPUT passed in.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_fastening_selftest
"""
import inspect
import math

from mech.custom import fastening as fx
from mech.custom.fastening import (
    check_head_bearing, check_screw_tension, check_separation, check_slip,
    check_thread_strip, clamped_stiffness, frustum_stiffness, load_factor,
    mean_bearing_diameter, pitch_diameter, preload_from_torque, preload_range,
    run_in_turns, screw_stiffness, series_stiffness, tensile_stress_area,
    thread_strip_area, tightening_run, torque_from_preload,
)

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []

MM = 1e-3
MM2 = 1e-6
MPA = 1e6


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra else ''))


def near(a, b, rel=1e-3):
    return a is not None and b is not None and abs(a - b) <= rel * abs(b)


# --- thread geometry --------------------------------------------------------
a3 = tensile_stress_area(3 * MM, 0.5 * MM)['value'] / MM2
check('A_s(M3x0.5) = pi/4 (3 - 0.9382*0.5)^2 = pi/4 * 2.5309^2 = 5.03 mm^2',
      round(a3, 2) == 5.03, f'{a3:.4f}')
a5 = tensile_stress_area(5 * MM, 0.8 * MM)['value'] / MM2
check('A_s(M5x0.8) = pi/4 (5 - 0.9382*0.8)^2 = pi/4 * 4.2494^2 = 14.2 mm^2',
      round(a5, 1) == 14.2, f'{a5:.4f}')
d2 = pitch_diameter(5 * MM, 0.8 * MM)['value'] / MM
check('d2(M5x0.8) = 5 - 0.6495*0.8 = 4.4804 mm', near(d2, 4.4804, 1e-6), f'{d2:.5f}')
dm = mean_bearing_diameter(8.0 * MM, 5.5 * MM)
check('D_m = (d_w + D_h)/2 = (8.0 + 5.5)/2 = 6.75 mm, formula named',
      near(dm['value'], 6.75 * MM, 1e-9) and 'dw' in dm['formula'], f"{dm['value']}")

# --- torque <-> preload -----------------------------------------------------
M5 = dict(d=5 * MM, pitch=0.8 * MM, mu_thread=0.14, mu_head=0.14, d_m=6.75 * MM)
t = torque_from_preload(5000.0, **M5)
check('pitch term 5000*0.159*0.0008 = 0.6360 N*m', near(t['terms']['pitch'], 0.6360, 1e-6),
      f"{t['terms']['pitch']:.5f}")
check('thread term 5000*0.577*0.14*0.0044804 = 1.8096 N*m',
      near(t['terms']['thread_friction'], 1.8096, 1e-4), f"{t['terms']['thread_friction']:.5f}")
check('head term 5000*0.14*0.00675/2 = 2.3625 N*m',
      near(t['terms']['head_friction'], 2.3625, 1e-6), f"{t['terms']['head_friction']:.5f}")
check('T = 0.6360 + 1.8096 + 2.3625 = 4.8081 N*m (the hand sum of the three terms)',
      near(t['value'], 0.6360 + 1.8096 + 2.3625, 1e-4), f"{t['value']:.5f}")
check('torque result names inputs, formula, basis',
      set(t['inputs']) == {'preload', 'd', 'pitch', 'mu_thread', 'mu_head', 'd_m'}
      and '0.577' in t['formula'] and 'ISO 16047' in t['basis'])
f_back = preload_from_torque(t['value'], **M5)['value']
check('inverting T = 4.8081 N*m gives F = 5000 N back', near(f_back, 5000.0, 1e-9), f'{f_back:.6f}')
f10 = preload_from_torque(10.0, **M5)['value']
check('F(10 N*m) = 10 / (4.8081/5000) = 10399 N', near(f10, 10 / (4.80813 / 5000), 1e-5), f'{f10:.1f}')

t0 = torque_from_preload(5000.0, 5 * MM, 0.8 * MM, 0.0, 0.0, 6.75 * MM)
check('zero friction: thread and head terms are 0, T = pitch term',
      t0['terms']['thread_friction'] == 0 and t0['terms']['head_friction'] == 0
      and t0['value'] == t0['terms']['pitch'])
fp2pi = 5000.0 * 0.8 * MM / (2 * math.pi)
check('zero friction: T = F*P/2pi = 4/6.28319 = 0.63662 N*m within the 0.159 rounding '
      '(0.159 vs 1/2pi = 0.159155, 0.097 % low)',
      abs(t0['value'] - fp2pi) / fp2pi < 0.001 and t0['value'] < fp2pi,
      f"{t0['value']:.5f} vs {fp2pi:.5f}")

# --- preload range ----------------------------------------------------------
pr = preload_range(5000.0, 1.6, 'test input: stated scatter factor')
check('F_min = F_max/alpha = 5000/1.6 = 3125 N', pr['status'] == 'evaluated'
      and near(pr['f_min'], 3125.0, 1e-12) and pr['f_max'] == 5000.0, f"{pr['f_min']}")
pr_none = preload_range(5000.0, None, 'x')
check('no scatter factor -> not-evaluated naming scatter_factor (no default alpha)',
      pr_none['status'] == 'not-evaluated' and pr_none['missing'] == ['scatter_factor'])
pr_nob = preload_range(5000.0, 1.6, '')
check('a scatter factor without a basis -> not-evaluated naming scatter_basis',
      pr_nob['status'] == 'not-evaluated' and pr_nob['missing'] == ['scatter_basis'])

# --- stiffness: the worked joint -------------------------------------------
E = 200e9
kb = screw_stiffness(E, 5 * MM, 0.8 * MM, 4 * MM, 6 * MM)
kb_hand = 1.0 / (4 / (200000 * 19.635) + 6 / (200000 * 14.182)) * 1e3   # N/mm -> N/m
check('k_b: 1/(4/(200000*19.635) + 6/(200000*14.182)) = 319 090 N/mm',
      near(kb['value'], kb_hand, 1e-3), f"{kb['value'] / 1e3:.0f} N/mm")
kc = clamped_stiffness([(5 * MM, E), (5 * MM, E)], 5 * MM, 7.5 * MM)
kc_hand = 1_813_955 / 1.63414 * 1e3
check('k_c (two 5 mm steel plates, D = 1.5d, 30 deg) = Shigley eq. 8-22 '
      '1 813 955/(2 ln 2.26387) = 1 110 030 N/mm (0.5774 vs tan 30 rounding)',
      near(kc['value'], kc_hand, 1e-3), f"{kc['value'] / 1e3:.0f} N/mm")
check('k_c is two frusta (one per cone) for two equal plates',
      len(kc['pieces']) == 2 and {p['cone'] for p in kc['pieces']} == {'head', 'far'})
kc_split = clamped_stiffness([(2 * MM, E), (3 * MM, E), (5 * MM, E)], 5 * MM, 7.5 * MM)
check('splitting a plate into 2 + 3 mm of the same E leaves k_c unchanged (frusta in series)',
      near(kc_split['value'], kc['value'], 1e-9), f"{len(kc_split['pieces'])} pieces")
kf = frustum_stiffness(E, 5 * MM, 7.5 * MM, 5 * MM, 30.0)['value']
check('one frustum t 5, D 7.5, d 5: pi*200000*5*0.57735/ln((5.7735+2.5)*12.5/((5.7735+12.5)*2.5)) '
      '= 1 813 799/0.81704 = 2 219 960 N/mm; two in series = k_c',
      near(kf, 2_219_960e3, 1e-4) and near(kc['value'], kf / 2, 1e-9), f'{kf / 1e3:.0f}')
phi = load_factor(kb['value'], kc['value'])
check('Phi = 319 090/(319 090 + 1 110 030) = 0.22328',
      near(phi['value'], 0.22328, 2e-4), f"{phi['value']:.5f}")
PHI = phi['value']

# --- the five checks --------------------------------------------------------
F_MAX, F_MIN = 5000.0, pr['f_min']
slip = check_slip(F_MIN, 0.2, 1, 500.0)
check('slip: 0.2*3125*1 = 625 N >= 500 N, margin 625/500 - 1 = 0.25',
      slip['status'] == 'pass' and near(slip['capacity'], 625.0, 1e-12)
      and near(slip['margin'], 0.25, 1e-9), f"{slip['margin']:.4f}")
slip2 = check_slip(F_MIN, 0.2, 2, 1300.0)
check('slip, two interfaces: 0.2*3125*2 = 1250 N < 1300 N fails, margin 1250/1300 - 1 = -0.0385',
      slip2['status'] == 'fail' and near(slip2['margin'], 1250 / 1300 - 1, 1e-9))
sep = check_separation(F_MIN, PHI, 2000.0)
check('separation: (1 - 0.22328)*2000 = 1553.4 N <= 3125 N, margin 3125/1553.4 - 1 = 1.0117',
      sep['status'] == 'pass' and near(sep['demand'], 1553.4, 2e-4)
      and near(sep['margin'], 1.0117, 5e-4), f"{sep['demand']:.1f}, {sep['margin']:.4f}")
check('separation: added screw load 0.22328*2000 = 446.6 N',
      near(sep['added_screw_load'], 446.6, 5e-4), f"{sep['added_screw_load']:.1f}")
ten = check_screw_tension(F_MAX, a5 * MM2, 580 * MPA, PHI, 2000.0)
check('tension: (5000 + 446.6)/14.182 = 384.05 MPa <= 580 MPa (test input), margin 0.5102',
      ten['status'] == 'pass' and near(ten['demand'] / MPA, 384.05, 5e-4)
      and near(ten['margin'], 580 / 384.05 - 1, 2e-3), f"{ten['demand'] / MPA:.2f}")
an = thread_strip_area(5 * MM, 0.8 * MM, 5 * MM)['value'] / MM2
check('strip area basic profile: 0.875*pi*5*5 = 68.72 mm^2 '
      '(1/2 + 0.57735*0.6495 = 0.87500)', near(an, 0.875 * math.pi * 25, 1e-4), f'{an:.3f}')
strip = check_thread_strip(ten['screw_force'], 5 * MM, 0.8 * MM, 5 * MM, 30 * MPA)
check('strip: 30 MPa * 68.72 mm^2 = 2061.7 N < 5446.6 N -> fail with both numbers',
      strip['status'] == 'fail' and near(strip['capacity'], 2061.7, 5e-4)
      and near(strip['demand'], 5446.6, 5e-4), f"{strip['capacity']:.1f} vs {strip['demand']:.1f}")
hb = check_head_bearing(F_MAX, 8 * MM, 5.5 * MM, 50 * MPA)
check('head: A_p = pi/4 (64 - 30.25) = 26.507 mm^2, p = 5000/26.507 = 188.63 MPa > 50 MPa fails',
      hb['status'] == 'fail' and near(hb['demand'] / MPA, 188.63, 5e-4)
      and near(hb['bearing_area'] / MM2, 26.507, 5e-4), f"{hb['demand'] / MPA:.2f}")

# --- missing inputs ---------------------------------------------------------
nt = check_screw_tension(F_MAX, a5 * MM2, None)
check('no proof stress -> screw-tension not-evaluated, missing names proof_stress',
      nt['status'] == 'not-evaluated' and nt['missing'] == ['proof_stress']
      and 'proof_stress' in nt['why'] and nt['margin'] is None)
nh = check_head_bearing(F_MAX, 8 * MM, 5.5 * MM, None)
check('no limit pressure -> head-bearing not-evaluated naming limit_pressure',
      nh['status'] == 'not-evaluated' and nh['missing'] == ['limit_pressure'])
ns = check_slip(F_MIN, None, 1, 500.0)
check('no interface mu -> slip not-evaluated naming mu_interface (no friction default)',
      ns['status'] == 'not-evaluated' and ns['missing'] == ['mu_interface'])
nx = check_thread_strip(F_MAX, 5 * MM, 0.8 * MM, 5 * MM, None)
check('no shear strength -> thread-strip not-evaluated naming shear_strength',
      nx['status'] == 'not-evaluated' and nx['missing'] == ['shear_strength'])
np_ = check_screw_tension(F_MAX, a5 * MM2, 580 * MPA, None, 2000.0)
check('external tension without Phi -> not-evaluated naming phi',
      np_['status'] == 'not-evaluated' and np_['missing'] == ['phi'])
NO_DEFAULT = {'mu_thread', 'mu_head', 'mu_interface', 'proof_stress', 'shear_strength',
              'limit_pressure', 'scatter_factor', 'scatter_basis', 'e_modulus'}
defaulted = sorted(f'{name}.{p}' for name, fn in inspect.getmembers(fx, inspect.isfunction)
                   for p, prm in inspect.signature(fn).parameters.items()
                   if p in NO_DEFAULT and prm.default is not inspect.Parameter.empty)
check('no function gives a friction, strength, modulus or scatter input a default value',
      not defaulted, ', '.join(defaulted))


# --- cft-2: screw tension WHILE TIGHTENING (von Mises, VDI 2230 R8) ---------
# M5x0.8, F = 5000 N, mu_th = 0.14, k_tau = 1, limit 580 MPa (test input):
#   d0 = 5 - 0.9382*0.8 = 4.24944 mm; A_s = pi/4*18.05774 = 14.1825 mm^2; W_p = pi*76.7353/16 = 15.0669 mm^3
#   M_G/F = 0.159*0.8 + 0.577*0.14*4.4804 = 0.1272 + 0.361927 = 0.489127 mm; M_G = 2445.63 N*mm
#   sigma = 5000/14.1825 = 352.547 MPa; tau = 2445.63/15.0669 = 162.318 MPa
#   sigma_red = sqrt(352.547^2 + 3*162.318^2) = sqrt(124 289.2 + 79 041.3) = sqrt(203 330.5) = 450.92 MPa
#   preload limit = 580/(450.92/5000) = 6431.3 N
from mech.custom.fastening import check_screw_tension_tightening  # noqa: E402
ct = check_screw_tension_tightening(5000.0, 5 * MM, 0.8 * MM, 0.14, 580 * MPA)
check('combined: sigma 352.547, tau 162.318, sigma_red = sqrt(352.547^2 + 3*162.318^2) = 450.92 MPa; '
      'limit 580/(450.92/5000) = 6431.3 N; pass',
      near(ct['sigma_axial'] / MPA, 352.547, 1e-5) and near(ct['tau_torsion'] / MPA, 162.318, 1e-5)
      and near(ct['demand'] / MPA, 450.92, 1e-5) and near(ct['preload_limit'], 6431.3, 1e-4)
      and ct['status'] == 'pass' and 'VDI 2230' in ct['basis'],
      f"{ct['demand'] / MPA:.3f} {ct['preload_limit']:.1f}")
c0 = check_screw_tension_tightening(5000.0, 5 * MM, 0.8 * MM, 0.14, 580 * MPA, k_tau=0.0)
check('k_tau = 0 leaves the axial stress only: 5000/14.1825 = 352.547 MPa, same as check_screw_tension',
      near(c0['demand'], check_screw_tension(5000.0, c0['stress_area'], 580 * MPA)['demand'], 1e-12)
      and near(c0['demand'] / MPA, 352.547, 1e-5))
cn = check_screw_tension_tightening(5000.0, 5 * MM, 0.8 * MM, 0.14, None)
check('no limit stress -> not-evaluated naming limit_stress; the axial-only check is still there',
      cn['status'] == 'not-evaluated' and cn['missing'] == ['limit_stress'] and callable(check_screw_tension))

# --- tightening run ---------------------------------------------------------
ri = run_in_turns(5 * MM, 0.8 * MM)
check('turns to run in = 5/0.8 = 6.25', near(ri['value'], 6.25, 1e-12), f"{ri['value']}")
ks = series_stiffness(kb['value'], kc['value'])['value']
check('k_s = 319 090*1 110 030/1 429 120 = 247 840 N/mm', near(ks / 1e3, 247_840, 1e-3),
      f'{ks / 1e3:.0f}')
run = tightening_run(engaged_length=5 * MM, k_b=kb['value'], k_c=kc['value'],
                     snug_preload=0.0, target_preload=5000.0, **M5)
st = run['states']
tight = [s for s in st if s['phase'] == 'tighten']
check('run-in phase ends at 6.25 turns = 2pi*6.25 rad with 0 preload',
      near(max(s['angle'] for s in st if s['phase'] == 'run-in'), 2 * math.pi * 6.25, 1e-12)
      and all(s['preload'] == 0 for s in st if s['phase'] == 'run-in'))
check('dF/dtheta = 247 840*0.8/2pi = 31 556 N/rad', near(run['preload_per_rad'], 31_556, 1e-3),
      f"{run['preload_per_rad']:.0f}")
check('5000 N reached at theta = 5000/31 556 = 0.15845 rad past snug',
      near(run['angle_past_snug'], 5000 / 31_556, 1e-3) and near(tight[-1]['preload'], 5000.0, 1e-9),
      f"{run['angle_past_snug']:.5f}")
lin = all(near(s['preload'], ks * 0.8 * MM * s['angle_past_snug'] / (2 * math.pi), 1e-9) for s in tight)
diffs = [b['preload'] - a['preload'] for a, b in zip(tight, tight[1:])]
check('preload = k_s * P * theta/2pi at every state, equal steps (linear after snug)',
      lin and max(diffs) - min(diffs) < 1e-6 * max(diffs))
check('final torque = T(5000 N) = 4.8081 N*m', near(tight[-1]['torque'], 4.8081, 1e-4),
      f"{tight[-1]['torque']:.5f}")
check('every state carries angle, advance, preload, torque; advance = P*angle/2pi',
      all({'angle', 'advance', 'preload', 'torque'} <= set(s) for s in st)
      and all(near(s['advance'], 0.8 * MM * s['angle'] / (2 * math.pi), 1e-12) for s in st[1:]))
snug = tightening_run(engaged_length=5 * MM, k_b=kb['value'], k_c=kc['value'],
                      snug_preload=200.0, target_angle=math.radians(10), **M5)
check('from a 200 N snug, 10 deg past: F = 200 + 31 556*0.174533 = 5707.6 N',
      near(snug['states'][-1]['preload'], 200 + 31_556 * 0.174533, 1e-3),
      f"{snug['states'][-1]['preload']:.1f}")
bad = tightening_run(engaged_length=5 * MM, k_b=1.0, k_c=1.0, snug_preload=0.0, **M5)
check('no target -> not-evaluated naming the missing target', bad['status'] == 'not-evaluated'
      and bad['missing'] and not bad['states'])

print()
n = sum(1 for r in _results if r)
print(f'{n}/{len(_results)} checks passed')
raise SystemExit(0 if n == len(_results) else 1)
