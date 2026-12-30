"""pms-4: the winding conductor is a swappable material row (conductor_props); a row missing a property is refused."""
import sys
from motors.custom.motor_winding import conductor_props, RHO_CU_20C, ALPHA_CU

n = [0, 0]


def check(msg, ok, extra=''):
    n[0] += 1; n[1] += bool(ok)
    print(('PASS' if ok else 'FAIL') + ': ' + msg + ((' — ' + str(extra)) if extra and not ok else ''))


cu, why = conductor_props(None, 'opt-copper-magnet-wire')
check('copper row answers with conductivity, TCR and density', cu is not None, why)
check('copper row reproduces the card constants (IACS 1/1.724e-8 within 0.1 %, TCR 0.00393)',
      cu and abs(cu['sigma_20c_s_m'] * RHO_CU_20C - 1) < 1e-3 and cu['tcr_per_k'] == ALPHA_CU)
check('every copper value carries its source', cu and all(cu['basis'].values()))
al, why = conductor_props(None, 'opt-aluminum-wire')
check('aluminium row answers (61 % IACS)', al and 0.60 < al['sigma_20c_s_m'] / 5.8e7 < 0.62, why)
cnt, why = conductor_props(None, 'opt-cu-cnt-cucr-bulk')
check('Cu-CNT bulk answers with its low TCR', cnt and cnt['tcr_per_k'] < 0.5 * ALPHA_CU, why)
if cnt:
    def rho(c, t):
        return (1 / c['sigma_20c_s_m']) * (1 + c['tcr_per_k'] * (t - 20))
    check('Cu-CNT bulk is worse than copper at 20 C, better at 120 C (the TCR crossover)',
          rho(cnt, 20) > rho(cu, 20) and rho(cnt, 120) < rho(cu, 120))
gr, why = conductor_props(None, 'opt-cu-graphene-wire')
check('graphene-coated wire is REFUSED: its TCR is not held, never copper\'s assumed',
      gr is None and 'tcr_per_k' in why, why)
x, why = conductor_props(None, 'opt-no-such-wire')
check('an unknown row is refused', x is None and 'no MagneticMaterialOption' in why)
# the card: rating-only (no field solve), seed design vs the same design with the conductor named
import json
from types import SimpleNamespace as NS
from motors.axial_flux_seed import SEED_AXF_DESIGNS
from motors.custom import axf_srm as SR
from magnetics import magnet_seed as MS


def _card(conductor):
    d = dict(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-srm-6s4r-steel'))
    p = json.loads(d['params_json'])
    if conductor:
        p['conductor_material'] = conductor
    d.update(name='axf-test-variant', params_json=json.dumps(p))
    m = NS(objectTables={}, idList=[])
    m.objectTables['MotorDesignDefinition'] = {r['name']: NS(**r) for r in SEED_AXF_DESIGNS + [d]}
    m.objectTables['MagneticMaterialOption'] = {r['name']: NS(**r) for r in MS.SEED_MATERIAL_OPTIONS}
    return SR.srm_card(m, 'axf-test-variant', rating_only=True)


base, rcu, ral, rgr = _card(''), _card('opt-copper-magnet-wire'), _card('opt-aluminum-wire'), _card('opt-cu-graphene-wire')
check('card with no conductor named keeps the copper constants', 'error' not in base and
      base['winding']['conductor'].startswith('IACS'), base.get('error'))
check('naming the copper row gives the same phase resistance (within 0.1 %)', 'error' not in rcu and
      abs(rcu['winding']['r_phase_hot_ohm'] / base['winding']['r_phase_hot_ohm'] - 1) < 1e-3, rcu.get('error'))
check('aluminium winding: hot resistance ~1.6x copper\'s and the card names it',
      'error' not in ral and 1.55 < ral['winding']['r_phase_hot_ohm'] / rcu['winding']['r_phase_hot_ohm'] < 1.7
      and ral['winding']['conductor'] == 'opt-aluminum-wire', ral.get('error'))
check('a conductor with no TCR stops the card with the gap named', 'tcr_per_k' in rgr.get('error', ''), rgr)
print('%d/%d checks passed' % (n[1], n[0]))
sys.exit(0 if n[0] == n[1] else 1)
