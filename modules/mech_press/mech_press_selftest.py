"""
@module mech_press.mech_press_selftest

arc mfd (mfd-4, D-mfd-5): the heated hydraulic panel press family, hand and electric, from a coupon to a 1 m panel.
Hand checks follow the datasheet effort linearly; the 200 N bar caps the hand pressure; a large hand press runs out
of strokes and oil; electric times come from the stated flows; the frame is sized from core S355 with deflection,
yield and the category A fatigue threshold; anything not held is unknown, never a pass.
"""
import math
import sys

from mech.custom.material_core_selftest import M as CORE
from mech_press.custom import press_design as P
from mech_press.mech_press_components import SEED_PRESS_COMPONENTS
from mech_press.mech_press_seed import SEED_MPRESS_ANALYSES
from mech_press.objects.press._shared import COMPONENT_KINDS, KNOBS, LIMITS

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', label, '' if cond else extra))


def main():
    print('\nmech press family (mfd-4)\n')
    check('component rows: kinds, sources and labels', all(c['kind'] in COMPONENT_KINDS and c['source_url'] and
                                                           c['source_label'] for c in SEED_PRESS_COMPONENTS))
    check('every limit is cited, every knob says it is a knob', all(v[2] for v in LIMITS.values())
          and all(v[2].startswith('KNOB') for v in KNOBS.values()))
    check('analyses point at real functions', all(hasattr(P, a['callable_ref'].split(':')[1]) for a in SEED_MPRESS_ANALYSES))

    r = P.press_family(CORE, panels='200x200,500x500,1000x1000', pressure_MPa=5, pressure_min_MPa=4)
    by = {x['name']: x for x in r['detail']}
    check('six presses generated (3 sizes x 2 drives)', len(by) == 6 and all(x['ok'] for x in by.values()),
          str([(k, x.get('error')) for k, x in by.items()]))
    c = by['press:200x200-hand-5mpa']
    check('coupon force = p X Y = 200 kN (20.4 tf)', abs(c['force_tf'] - 20.4) < 0.05)
    hf = c['detail']['hand_force']
    pump = next(p for p in SEED_PRESS_COMPONENTS if p['name'] == c['design']['pump_ref'])
    cyl = next(p for p in SEED_PRESS_COMPONENTS if p['name'] == c['design']['cylinder_ref'])
    p_sys = 5 * 200 * 200 / (c['design']['cylinder_count'] * cyl['area_cm2'] * 100) * 10
    check('hand force = datasheet effort x p_sys / rated (linear)',
          abs(hf['handle_N'] - round(pump['handle_force_N'] * p_sys / pump['max_bar'], 1)) < 0.11, str(hf))
    check('coupon by hand: force under 200 N and strokes practical', c['checks']['hand_force'] == 'passes'
          and c['checks']['hand_strokes'] == 'passes')
    big = by['press:1000x1000-hand-5mpa']
    check('1 m by hand: handle held at the 200 N bar by more cylinders', big['detail']['hand_force']['handle_N'] <= 200)
    check('1 m by hand: impractical strokes (needs-check) and the pump runs dry (fails)',
          big['checks']['hand_strokes'] == 'needs-check' and big['checks']['reservoir'] == 'fails', str(big['checks']))
    e = by['press:1000x1000-electric-5mpa']
    ed = e['detail']['electric_drive']
    check('1 m electric: compaction time from flow, 50 Hz = 5/6 of the 60 Hz sheet', ed['mains_hz'] == 50.0 and
          ed['compaction_min'] > 0 and e['checks']['pump_duty'] == 'unknown')
    check('every generated relief sits at the lowest rating, working <= set / 1.1',
          all(x['checks']['relief'] == 'passes' and x['checks']['cylinders'] == 'passes' for x in by.values()))
    check('frame sized: crosshead deflection within 0.15 mm/m and stress under yield',
          all(x['checks']['crosshead'] == 'passes' and x['checks']['crosshead_fatigue'] == 'passes'
              for x in by.values()))
    check('threaded-rod fatigue stays unknown (no category held)', all(x['checks']['rod_fatigue'] == 'unknown'
                                                                       for x in by.values()))
    check('steam: coupon passes, 1 m needs a check (larger than the 56 cm reference)',
          c['checks']['steam'] == 'passes' and e['checks']['steam'] == 'needs-check')
    ot = e['detail']['oil_thermal']
    check('trapped oil: relief opens after (set - p_sys) / 17 K', ot['warming_K_to_relief'] > 0)

    # stated designs: what is missing or unsafe is said
    d = dict(c['design'])
    d.update(stop_bars=False, guided=False, degas_s=0, relief_set_bar=0.0, insulation_ref='press-part:promatect-mst',
             cylinder_side_cooling='none')
    d['pump_ref'] = 'press-part:holmatro-pa18h2'   # states no internal relief
    x = P.check_design(CORE, d)['checks']
    check('no relief anywhere: over-pressure unguarded (fails)', x['relief']['verdict'] == 'fails')
    check('no stop bars: over-closure (fails)', x['over_closure']['verdict'] == 'fails')
    check('unguided platen (fails), no degas (fails)', x['eccentric_load']['verdict'] == 'fails'
          and x['steam']['verdict'] == 'fails')
    check('calcium silicate: no hot strength held -> unknown', x['insulation_strength']['verdict'] == 'unknown')
    d2 = dict(c['design'], cylinder_side_cooling='none')
    check('no cooling stated: heat into the hydraulics unknown', P.check_design(CORE, d2)['checks']
          ['hydraulic_side_temp']['verdict'] == 'unknown')
    d3 = dict(c['design'], hose_working_bar=350.0)
    check('a hose rated under the relief fails', P.check_design(CORE, d3)['checks']['hose']['verdict'] == 'fails')
    check('no manager: frame unknown, never a pass', P.check_design(None, c['design'])['checks']['rods']['verdict']
          == 'unknown')
    check('missing panel -> error', not P.check_design(CORE, {'pressure_MPa': 5})['ok'])
    check('tie-rod stress area (ISO 898-1)', abs(P._stress_area(20, 2.5) - 244.8) < 0.2)
    check('blank solution inputs restore defaults', len(P.press_family(CORE, panels='', drives='', pressure_MPa='')
                                                        ['presses']) == 6)
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
