"""
@module model_regimes.model_regimes_selftest

Arc mrg (mrg-1): the registry, the regime numbers against the framework's own worked values, the activation
function and the decisions.  Run: PYTHONPATH=.:modules python3 -m model_regimes.model_regimes_selftest
"""
import json
import math
from types import SimpleNamespace as NS

R = []


def check(label, ok):
    R.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label)


def main():
    from model_regimes.custom.regime_check import activation, band_of, check as rcheck, model_regime_check
    from model_regimes.custom.regime_equations import SEED_MRG_EQUATIONS, eq
    from model_regimes.model_regimes_seed import MODEL_REGIMES_SEED_PAIRS, SEED_MRG_MODELS
    from model_regimes.objects.regime._shared import CATEGORIES, MODEL_TYPES, THRESHOLD_TYPES
    from polariNoCode.equation_executor import _parse_latex_to_sympy

    bad = [e['name'] for e in SEED_MRG_EQUATIONS
           if sorted(str(s) for s in _parse_latex_to_sympy(e['latex']).free_symbols if str(s) != 'pi')
           != sorted(e['symbols'])]
    check('every regime equation parses to exactly its declared symbols (%d rows)' % len(SEED_MRG_EQUATIONS), not bad)
    names = {e['name'] for e in SEED_MRG_EQUATIONS}
    check('every registry row names a seeded regime equation and valid vocabularies', all(
        m['regime_equation'] in names and m['category'] in CATEGORIES and m['model_type'] in MODEL_TYPES
        and m['threshold_type'] in THRESHOLD_TYPES and json.loads(m['bands_json']) for m in SEED_MRG_MODELS))
    check('seed pairs: equations, registry, analysis, solution', [p[0] for p in MODEL_REGIMES_SEED_PAIRS] ==
          ['EquationDefinition', 'PhysicsModelApplicability', 'AnalysisDefinition', 'SolutionDefinition'])

    # the framework's worked values (Dustin 2026-12-13)
    mu0, rcu = 4e-7 * math.pi, 1.68e-8
    check('skin: 2 mm copper wire at 1.06 kHz is r / delta = 0.5', abs(
        eq('eq-mrg-skin-ratio', r=1e-3, p=rcu, f=1060, u=mu0) - 0.5) < 0.005)
    check('weak-skin R_AC / R_DC at x = 0.5 is 1.0013', abs(eq('eq-mrg-rac-weak-skin', x=0.5) - (1 + 0.0625 / 48)) < 1e-9)
    check('eddy = hysteresis at 233 Hz for 0.35 mm, 1 T, W_h 100 J/m3, rho 4.7e-7', abs(
        eq('eq-mrg-eddy-hysteresis-crossover', p=4.7e-7, W=100, B=1, t=0.35e-3) - 233.2) < 0.5)
    pi_c = eq('eq-mrg-core-to-gap-reluctance', l=0.1, g=100e-6, m=1000)
    check('100 um gap, 100 mm path, mu_r 1000: gap weight 1 / (1 + Pi) = 50 %', abs(1 / (1 + pi_c) - 0.5) < 1e-9)
    check('copper +10 % resistance at 25.45 K', abs(eq('eq-mrg-resistance-rise', a=0.00393, T=25.45) - 0.1) < 1e-3)
    kv = eq('eq-mrg-thermal-magnetic', K=4.8e4, V=math.pi / 6 * (15e-9) ** 3, E=1.380649e-23 * 300)
    check('15 nm iron sphere: KV / k_B T = 20.48, tau = 0.78 s at tau0 1 ns (%.2f)' % kv,
          abs(kv - 20.48) < 0.02 and abs(1e-9 * math.exp(kv) - 0.783) < 0.02)
    check('copper surface scattering 1 % at 2.925 um: 3/4 Kn = 0.01', abs(
        0.75 * eq('eq-mrg-electron-knudsen', L=39e-9, d=2.925e-6) - 0.01) < 1e-6)

    # activation: log smoothstep
    check('activation 0 at start, 1 at full, 0.5 at the log midpoint (0.01 -> 1: 0.1)',
          activation(0.01, 0.01, 1) == 0 and activation(1, 0.01, 1) == 1 and abs(activation(0.1, 0.01, 1) - 0.5) < 1e-12)
    check('descending activation (start 40, full 10): KV/kT 20 is active, 50 is not',
          activation(20, 40, 10) > 0.5 and activation(50, 40, 10) == 0)
    check('band lookup: 0.7 in the skin bands is "evaluate AC resistance"', band_of(0.7, json.loads(
        SEED_MRG_MODELS[0]['bands_json'])) == 'evaluate AC resistance')

    # decisions
    m = NS(objectTables={})
    r = rcheck(m, {'conductor.skin_effect.round_wire': dict(r=0.25e-3, p=rcu, f=1e6, u=mu0),
                   'magnetic.nonlinear_bh': dict(B=1.7, S=2.0)},
               models=['conductor.skin_effect.round_wire', 'magnetic.nonlinear_bh', 'thermal.distributed_coil'])
    by = {x['model']: x for x in r}
    check('500 um wire at 1 MHz escalates beyond DC resistance (r/delta %.2f)' % by[
        'conductor.skin_effect.round_wire']['pi'], by['conductor.skin_effect.round_wire']['decision'] == 'escalate')
    check('1.7 T in 2.0 T steel escalates to the saturating FEM and asks for a nonlinear-material solver',
          by['magnetic.nonlinear_bh']['decision'] == 'escalate'
          and by['magnetic.nonlinear_bh']['solver_hint'] == {'linearity': 'nonlinear-material'})
    check('a model without its inputs is "not evaluated" with the missing symbols (unknown stays unknown)',
          by['thermal.distributed_coil']['decision'] == 'not evaluated'
          and sorted(by['thermal.distributed_coil']['missing']) == ['L', 'h', 'k'])
    r2 = rcheck(m, {'conductor.skin_effect.round_wire': dict(r=25e-6, p=rcu, f=60, u=mu0)},
                models=['conductor.skin_effect.round_wire'])
    check('50 um wire at 60 Hz: DC resistance is sufficient', r2[0]['decision'] == 'baseline sufficient')
    out = model_regime_check(m, inputs_json=json.dumps({'magnetic.nonlinear_bh': {'B': 1.7, 'S': 2.0}}),
                             models='magnetic.nonlinear_bh', applied='magnetic.nonlinear_bh')
    check('a successor that already ran is reported applied, not escalated',
          out['results'][0]['decision'] == 'successor applied' and not out['summary']['escalate'])
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
