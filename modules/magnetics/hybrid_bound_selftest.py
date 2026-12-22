"""pms-1: the hard-soft hybrid ceiling, the catalogue sections and the measured rows from open papers.

  PYTHONPATH=<framework>:<framework>/modules python3 -m magnetics.hybrid_bound_selftest
"""
import importlib
import json
import sys

from magnetics.custom.hybrid_bound import SEED_HYBRID_ANALYSES, bh_max, hybrid_bound_analysis, MU0
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS

PASS = FAIL = 0


def check(label, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('PASS: %s' % label)
    else:
        FAIL += 1
        print('FAIL: %s %s' % (label, extra))


OPT = {o['name']: o for o in SEED_MATERIAL_OPTIONS}


def props(name):
    return json.loads(OPT[name]['properties_json'])


def main():
    print('== pms-1: sections ==')
    fam = {o['name']: o['family'] for o in SEED_MATERIAL_OPTIONS}
    check('permanent magnets are one section: NdFeB and the PM ring are filed hard-magnetic (was reference / '
          'containment-structural)', fam['opt-ndfeb'] == fam['opt-hexaferrite-pm-ring'] == 'hard-magnetic')
    check('switched-reluctance cores are their own section: electrical steel + carbonyl iron',
          fam['opt-electrical-steel'] == fam['opt-carbonyl-iron'] == 'switched-reluctance-core')
    check('hard-soft hybrids are their own section: the exchange spring and the measured Fe hybrid',
          fam['opt-exchange-spring'] == fam['opt-sfo-fe-dipolar-bonded'] == 'hybrid-magnetic')
    check('soft ferrites stay in the soft-magnetic-core section (geopolymer / MnZn / NiZn)',
          {fam[n] for n in ('opt-geopolymer-ferrite', 'opt-mnzn-ferrite-powder', 'opt-nizn-ferrite-powder')}
          == {'soft-magnetic'})
    check('NdFeB and electrical steel keep their reference flag (reference is a flag now, not a section)',
          OPT['opt-ndfeb'].get('is_reference_only') and OPT['opt-electrical-steel'].get('is_reference_only'))
    from magnetics.objects.magnet._shared import OPTION_FAMILIES
    check('every row is filed under a known section', all(o['family'] in OPTION_FAMILIES for o in SEED_MATERIAL_OPTIONS))
    from motors.custom.dspm import material_section
    from motors.custom.rsrm import core_props
    check('a section is a filing, never a gate: the soft geopolymer ferrite still serves as an SRM core, its section '
          'recorded', core_props(None, 'opt-geopolymer-ferrite')[0]['section'] == 'soft-magnetic'
          and material_section(None, 'opt-sintered-hexaferrite') == 'hard-magnetic')

    print('== pms-1: measured rows (open papers, CC BY) ==')
    fe = props('opt-fe16n2-sps-bulk')
    br = MU0 * 96.5 * 5890.0
    check('Fe16N2 SPS bulk: B_r derived from the measured M_r x density (0.714 T), H_c 86.5, (BH)max 15.71',
          abs(fe['b_r_t']['value'] - br) < 1e-3 and fe['h_c_ka_m']['value'] == 86.5
          and fe['bh_max_kj_m3']['value'] == 15.71, br)
    check('Fe16N2 SPS bulk holds no recoil permeability (not in the paper): unknown, not invented',
          'mu_r_eff' not in fe)
    from motors.custom.dspm import magnet_props
    m, why = magnet_props(None, 'opt-fe16n2-sps-bulk')
    check('so the DSPM card refuses it honestly (no mu_rec) instead of assuming one', m is None and 'mu_r' in why, why)
    a, b = props('opt-sfo-bonded-aligned'), props('opt-sfo-fe-dipolar-bonded')
    check('the measured hybrid vs its pure twin: +2.8 % remanence, -34 % coercivity',
          abs(b['b_r_t']['value'] / a['b_r_t']['value'] - 1.028) < 0.001
          and abs(b['h_c_ka_m']['value'] / a['h_c_ka_m']['value'] - 0.659) < 0.001)
    sr = props('opt-srfe12o19')
    check('SrFe12O19 intrinsics cited from the open review: B_s 0.48, K1 0.355, M_s 74.5, (BH)max ceiling 45',
          sr['b_sat_t']['value'] == 0.48 and sr['k1_mj_m3']['value'] == 0.355 and sr['m_s_am2_kg']['value'] == 74.5
          and sr['bh_max_kj_m3']['value'] == 45.0 and 'CC BY' in sr['k1_mj_m3']['note'])

    print('== pms-1: the hybrid ceiling ==')
    r = hybrid_bound_analysis(None, 'opt-srfe12o19', 'frohlich-fe-pure', '0,0.05,0.1,0.2', '1', '1', '1',
                              measured='opt-sfo-fe-dipolar-bonded')
    check('ok', r.get('ok'), r.get('error'))
    check('f = 0 returns the anisotropy field 2 K1 / J_s inside the cited H_A 1.47-1.59 MA/m',
          1470 <= r['anisotropy_field_check_ka_m'] <= 1590, r['anisotropy_field_check_ka_m'])
    base = r['rows'][0]
    check('f = 0, ideal knobs: (BH)max J_s^2 / 4 mu0 within 3 % of the cited 45 kJ/m3 ceiling',
          abs(base['bh_max_kj_m3'] / 45.0 - 1) < 0.03, base)
    js = [x['j_s_t'] for x in r['rows']]
    hn = [x['h_n_ka_m'] for x in r['rows']]
    check('more iron: J_s rises, the nucleation field falls (the trade the user asked about)',
          js == sorted(js) and hn == sorted(hn, reverse=True))
    check('ideal 10 % Fe ceiling ~1.8 x the pure ferrite ceiling', abs(r['rows'][2]['gain_over_pure'] - 1.817) < 0.01,
          r['rows'][2])
    check('the measured dipolar hybrid is reported alongside, far under the ceiling',
          r['measured']['j_r_t'] == 0.255 and r['measured']['bh_max_kj_m3'] < 0.2 * r['rows'][2]['bh_max_kj_m3'],
          r['measured'])
    check('the regime edge says the wall width is UNKNOWN (no exchange stiffness held)',
          'UNKNOWN' in r['regime']['wall_width'])
    check('the estimate states its basis (document, assumptions, what replaces it)',
          all(r['based_on'].get(k) for k in ('document', 'where', 'source', 'assumptions', 'why_estimate',
                                              'replace_with', 'statement')))
    k = hybrid_bound_analysis(None, 'opt-srfe12o19', 'frohlich-fe-pure', '0.3', '1', '1', '0.1')
    x = k['rows'][0]
    check('a low real coercivity hits the knee: (BH)max = H_c (J_r - mu0 H_c)', x['knee_limited']
          and abs(x['bh_max_kj_m3'] - bh_max(x['j_r_t'], x['h_c_ka_m'] * 1e3) / 1e3) < 0.1, x)   # rounded H_c
    check('a hard row without K1 is refused, naming it', 'k1_mj_m3' in hybrid_bound_analysis(
        None, 'opt-bafe12o19', 'frohlich-fe-pure', '0', '1', '1', '1')['error'])
    check('missing parameters are refused (no hidden defaults)',
          'missing' in hybrid_bound_analysis(None, 'opt-srfe12o19', '', '', '', '', '')['error'])
    check('an unknown soft curve is refused with the list', 'frohlich-fe-pure' in hybrid_bound_analysis(
        None, 'opt-srfe12o19', 'nope', '0', '1', '1', '1')['error'])
    check('a fraction outside 0..1 is refused', not hybrid_bound_analysis(
        None, 'opt-srfe12o19', 'frohlich-fe-pure', '1.2', '1', '1', '1')['ok'])
    row = SEED_HYBRID_ANALYSES[0]
    mod, fn = row['callable_ref'].split(':')
    check('the AnalysisDefinition row resolves to the function', getattr(importlib.import_module(mod), fn)
          is hybrid_bound_analysis)
    from magnetics.magnet_core_seed import MAGNETICS_SEED_PAIRS
    check('the analysis row is in the magnetics seed pairs', any(
        r.get('name') == 'magnetics-hybrid-bound' for _, _, rows in MAGNETICS_SEED_PAIRS for r in rows))
    print('\n%d/%d checks passed' % (PASS, PASS + FAIL))
    return FAIL == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
