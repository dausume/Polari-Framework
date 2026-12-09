"""Selftest for the printed (FDM) solenoid spool option (materialsScience/solenoid_spool_fdm.py).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_spool_fdm
"""
import json
import math
import os

PASSED = FAILED = SKIPPED = 0
CAD = os.path.expanduser('~/collab/solenoid-generated-20261206/cad/demo-24v-40mm-fdm/report.json')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    global SKIPPED
    from materialsScience import solenoid_spool_fdm as f
    from materialsScience import solenoid_geometry as sg

    pla, plus = f.spool_material_limit('pla'), f.spool_material_limit('pla-plus')
    check('PLA spool limit = the lowest cited HDT (Bambu 54 C at 1.8 MPa), Tg 60 C',
          pla['limit_C'] == 54.0 and pla['tg_C'] == 60.0 and 'Bambu' in pla['source'])
    check('PLA+ is not more heat resistant: limit 53 C (eSUN, 0.45 MPa), Tg 62 C (PolyLite PLA Pro)',
          plus['limit_C'] == 53.0 and plus['tg_C'] == 62.0)
    xtc, mg = f.coating_info('epoxy-xtc3d'), f.coating_info('epoxy-832c')
    check('XTC-3D states no thermal rating; per coat < 0.39 mm', xtc['thermal_rating'] == 'none stated'
          and xtc['per_coat_max_m'] == 0.39e-3)
    check('MG 832C: Tg 53 C, service 140 C, no per-coat thickness', mg['tg_C'] == 53.0 and mg['max_service_C'] == 140.0
          and mg['per_coat_max_m'] is None)

    g5, g2 = f.groove(0.000535), f.groove(0.000222)
    check('0.535 mm OD wire: groove printable (5.35 layers per turn at 0.10 mm), depth OD/4',
          g5['printable'] and abs(g5['layersPerPitch'] - 5.35) < 1e-9 and abs(g5['depth_m'] - 0.000535 / 4) < 1e-15)
    check('0.222 mm OD wire: no printed groove (2.22 layers), stated', not g2['printable'] and g2['depth_m'] == 0.0
          and 'staircase' in g2['why'])
    r = f.rules()
    check('rules from PrusaSlicer 0.4 defaults: wall 0.9, flange 0.9, slot 0.45 mm',
          abs(r['wall_min_m'] - 0.0009) < 1e-15 and abs(r['flange_min_m'] - 0.0009) < 1e-15
          and abs(r['slot_min_m'] - 0.00045) < 1e-15)

    lat = sg.DESIGNS['latch-12v-6mm-r2-fdm']
    dem = sg.DESIGNS['demo-24v-40mm-fdm']
    check('latch walls / flanges raised 0.6 -> 0.9 mm; demo already printable (no change)',
          lat['spool_wall_m'] == 0.0009 and lat['spool_flange_m'] == 0.0009 and dem['fdmSizing']['changes'] == {})
    for name in ('demo-24v-40mm-fdm', 'latch-12v-6mm-r2-fdm', 'latch-12v-6mm-r2-fdm-plaplus-xtc'):
        gen = sg.generate(name)
        check('%s generates, every check passes (%d checks)' % (name, len(gen['checks'])), gen['ok'],
              [c for c in gen['checks'] if not c['ok']])
    gen = sg.generate('demo-24v-40mm-fdm')
    tube = next(p for p in gen['parts'] if p['id'] == 'spool-tube')
    gf = tube['features'][0]
    L1 = gen['winding']['layers'][0]
    check('demo: the first wire layer sits IN the groove (centre r = tube r - depth + OD/2) and the groove pitch is '
          'the layer-1 helix pitch',
          abs(L1['r_m'] - (tube['rect']['r1'] - gf['depth_m'] + 0.000535 / 2)) < 1e-12 and
          abs(gf['pitch_m'] - 0.000535) < 1e-15 and gf.get('path') == 'crossover' and gf['turns'] == L1['n'])
    cap = next(p for p in gen['parts'] if p['id'] == 'spool-flange-upper')
    check('cap ring is a separate print with the 0.1 mm glue fit over the tube',
          abs(cap['rect']['r0'] - tube['rect']['r1'] - f.CAP_FIT_RADIAL_M) < 1e-15 and 'separate print' in cap['displayName'])
    base_d, base_l = sg.generate('demo-24v-40mm'), sg.generate('latch-12v-6mm-r2')
    check('designs without a printed spool are unchanged (R 6.1745 / 28.3517 ohm as exported before, no FDM checks)',
          abs(base_d['winding']['R_ohm_20C'] - 6.1744908288) < 1e-9 and abs(base_l['winding']['R_ohm_20C'] - 28.3516972) < 1e-6
          and not any(c['check'].startswith('FDM') for c in base_d['checks']))

    bad = f.fdm_variant('latch-12v-6mm-r2', coating='epoxy-xtc3d', coat_zones=('bore',))
    gb = sg.generate(bad)
    check('XTC coat in the latch bore (0.39 mm > 0.2 mm clearance) is caught',
          not gb['ok'] and any('bore' in c['check'] and not c['ok'] for c in gb['checks']))
    gg = sg.generate(f.fdm_variant('demo-24v-40mm', coating='epoxy-xtc3d', coat_zones=('groove',)))
    check('a coat thicker than the groove depth (0.39 > 0.134 mm) is caught: mask the groove',
          not gg['ok'] and any('groove' in c['check'] and not c['ok'] for c in gg['checks']))
    gm = sg.generate(f.fdm_variant('demo-24v-40mm', coating='epoxy-832c', coat_zones=('bore',)))
    check('832C (no per-coat thickness) without coat_thickness_m is refused, never assumed',
          not gm['ok'] and any('thickness known' in c['check'] for c in gm['checks']))

    v = f.thermal_verdict(lat['spool'], 331.6)
    check('latch rev 2 PLA spool at its 58.5 C steady hot spot: softens (limit 54 C)', v['ok'] is False
          and abs(v['marginK'] - (54.0 - 58.45)) < 1e-9)
    v2 = f.thermal_verdict(lat['spool'], 320.0)
    check('a 46.9 C hot spot passes with 7.1 K margin', v2['ok'] and abs(v2['marginK'] - 7.15) < 1e-9)
    vc = f.thermal_verdict(sg.DESIGNS['latch-12v-6mm-r2-fdm-plaplus-xtc']['spool'], 331.6)
    check('an XTC coat changes no limit: verdict reports the coat has no rating', vc['ok'] is False
          and vc['coating']['rating'] == 'none stated')

    if os.path.exists(CAD):
        rep = json.load(open(CAD))
        p = rep.get('print', {})
        check('printable demo body: groove cut = exact segment volume (%.1e), body + cap one valid solid each, STLs '
              'closed within the 0.01 mm deflection bound' % p.get('groove_rel', -1),
              rep['ok'] and p['groove_rel'] < 1e-3 and p['spool-body']['valid_one_solid'] and
              p['spool-cap']['valid_one_solid'] and p['spool-body']['stl_closed'] and
              p['spool-body']['stl_volume_rel'] <= p['spool-body']['stl_volume_rel_bound'])
    else:
        SKIPPED += 1
        print('SKIP printable body report (%s absent: run solenoid_cad.export_native)' % CAD)
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
