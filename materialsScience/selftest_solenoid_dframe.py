"""Selftest: family F2, the all-laminated D-frame (solenoid_dframe) and its viability evaluator (cheap tier).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_dframe
"""
import math
PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    from materialsScience import solenoid_dframe as F, solenoid_viability_dframe as D, magnet_wire as mw
    pt = dict(w_p_mm=8.0, depth_over_wp=1.25, stroke_mm=4.0, coil_len_over_stroke=5.0, window_over_wp=0.75,
              wire_d_mm=0.25, fill=0.9, V=12.0, duty=0.1, force_req_N=0.5, sheet_epoxy_um=25.0)
    p, _ = D.design(pt, D.MATERIAL_SET_DEFAULT)
    g = F.generate(p)
    R = {n: r for n, r in zip(g['names'], g['regions'])}
    wp, t = p['w_p_m'], p['w_p_m'] / 2
    check('generates; every check passes', g['ok'], g['checks'])
    check('flux continuity: legs and yokes are w_p / 2 thick', all(
        abs((R[n]['x1'] - R[n]['x0']) - t) < 1e-12 for n in ('leg-left', 'leg-right')) and
        abs((R['bottom-yoke']['y1'] - R['bottom-yoke']['y0']) - t) < 1e-12)
    pl, pole = R['plunger'], R['pole']
    check('plunger above the pole by stroke + the 0.1 mm stop gap; plunger passes the top-yoke opening with clearance',
          abs(pl['y0'] - pole['y1'] - (p['stroke_m'] + 0.0001)) < 1e-12 and
          R['top-yoke-left']['x1'] < pl['x0'] and R['top-yoke-right']['x0'] > pl['x1'])
    c = g['coils']
    check('coil sides: go (+) and return (-) mirror images with the same turns',
          c[0]['sign'] == 1 and c[1]['sign'] == -1 and c[0]['turns'] == c[1]['turns'] == g['turns'] and
          abs((c[0]['x0'] + c[1]['x1']) - 2 * (pl['x0'] + pl['x1']) / 2) < 1e-12)
    od = mw.grade_od_m(0.25e-3)[0]
    check('R from rounded-rectangle turns: wire length > turns x the bobbin core perimeter',
          g['wireLengthM'] > g['turns'] * 2 * (2 * (wp / 2 + p['clearance_m']) + p['depth_m']) and
          abs(g['R_ohm_20C'] - g['wireLengthM'] / 58e6 / (math.pi * 0.25e-3 ** 2 / 4)) < 1e-9)
    check('stack: sheets = ceil(depth / (0.5 mm + 2 x 25 um)) = %d; SF 0.96 x 0.5/0.55' % g['nSheets'],
          g['nSheets'] == math.ceil(p['depth_m'] / 0.55e-3 - 1e-9) and abs(p['sf'] - 0.96 * 0.5 / 0.55) < 1e-12)
    r = D.evaluate(pt, {'response_s': 0.03}, field=False)
    check('cheap tier: all modes reported, all pass at 10 % duty; eddy passes (every part laminated)',
          r['ok'] and r['modes']['eddy response']['ok'] and 'thermal: bobbin pla HDT' in r['modes'], r['modes'].keys())
    rh = D.evaluate(dict(pt, duty=0.5), {}, field=False)
    check('at 50 % duty the PLA bobbin fails thermally first', not rh['ok'] and not rh['modes']['thermal: bobbin pla HDT']['ok'])
    check('the thermal model is labelled as the equivalent round winding', 'equivalent' in
          r['modes']['thermal: bobbin pla HDT']['detail'])
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
