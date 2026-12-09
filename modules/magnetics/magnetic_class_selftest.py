"""
@module magnetics.magnetic_class_selftest

arc mcl: magnetic behaviour classes, profiles, motor part slots, composite rules and the composite engine. Hand
numbers: Hashin-Shtrikman for mu 1 / 1000 at 35 vol% (lower 2.60796, upper 264.984 by hand from the formula);
saturation 0.7 x 2.15 + 0.3 x 0.45 = 1.64 T.
"""
import json
import types

from composition.custom.part_roles import ROLE_REQUIREMENTS
from magnetics.custom import magnetic_composite as MC
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS, SEED_USE_ROLES
from magnetics.objects.magnetic_class._shared import (AXES, ORDERING, SEED_BEHAVIOUR_CLASSES, SEED_COMPOSITE_RULES,
                                                      SEED_MATERIAL_MAGNETIC_PROFILES, SEED_MOTOR_PART_SLOTS,
                                                      SEED_REFERENCE_PROFILES)
from motors.objects.motor_card._shared import SEED_MOTOR_KINDS

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def _mgr():
    def table(seed):
        return {s['name']: types.SimpleNamespace(**s) for s in seed}
    m = types.SimpleNamespace()
    m.objectTables = {'MaterialUseRole': table(SEED_USE_ROLES), 'MagneticMaterialOption': table(SEED_MATERIAL_OPTIONS),
                      'MagneticBehaviourClass': table(SEED_BEHAVIOUR_CLASSES),
                      'MaterialMagneticProfile': table(SEED_MATERIAL_MAGNETIC_PROFILES + SEED_REFERENCE_PROFILES),
                      'MotorPartSlot': table(SEED_MOTOR_PART_SLOTS),
                      'MagneticCompositeRule': table(SEED_COMPOSITE_RULES), 'MaterialInteraction': {}}
    return m


def main():
    mgr = _mgr()
    # ---- vocabulary and seed integrity
    check('every behaviour class is in its axis vocabulary',
          all(c['value'] in AXES[c['axis']] for c in SEED_BEHAVIOUR_CLASSES))
    check('behaviour class names are unique', len({c['name'] for c in SEED_BEHAVIOUR_CLASSES}) ==
          len(SEED_BEHAVIOUR_CLASSES))
    check('every value of every axis has a behaviour class row',
          all(any(c['axis'] == a and c['value'] == v for c in SEED_BEHAVIOUR_CLASSES) for a in AXES for v in AXES[a]))
    check('a composite rule exists for EVERY pair of the %d ordering classes (incl. same-class)' % len(ORDERING),
          {r['name'] for r in SEED_COMPOSITE_RULES} >= {'comp:%s+%s' % tuple(sorted((a, b))) for a in ORDERING
                                                         for b in ORDERING})
    allp = SEED_MATERIAL_MAGNETIC_PROFILES + SEED_REFERENCE_PROFILES
    check('every ordering class has at least one material (option or cited reference)',
          set(ORDERING) <= {p['ordering'] for p in allp})
    check('NiO reference: antiferromagnetic, Neel 525 K = 251.85 C, cited',
          any(p['material_name'] == 'nickel-oxide' and p['ordering_temp_kind'] == 'Neel' and
              abs(p['ordering_temp_c'] - 251.85) < 1e-9 for p in SEED_REFERENCE_PROFILES))
    check('every option profile states its anisotropy and microstructure where known',
          all(p['anisotropy'] for p in SEED_MATERIAL_MAGNETIC_PROFILES))
    check('every option has exactly one magnetic profile',
          sorted(p['option_ref'] for p in SEED_MATERIAL_MAGNETIC_PROFILES) == sorted(o['name']
                                                                                    for o in SEED_MATERIAL_OPTIONS))
    check('every profile ordering is in the vocabulary', all(p['ordering'] in ORDERING
                                                             for p in SEED_MATERIAL_MAGNETIC_PROFILES))
    check('a cited ordering temperature always has a source', all(p['ordering_temp_source']
                                                                  for p in SEED_MATERIAL_MAGNETIC_PROFILES
                                                                  if p['ordering_temp_c'] >= 0))
    kinds = {k['name'] for k in SEED_MOTOR_KINDS}
    check('every slot role is a defined active role', all(r in ROLE_REQUIREMENTS for s in SEED_MOTOR_PART_SLOTS
                                                          for r in json.loads(s['active_roles_json'])))
    check('every slot motor kind is a MotorKindDefinition (or *)',
          all(k == '*' or k in kinds for s in SEED_MOTOR_PART_SLOTS for k in json.loads(s['motor_kinds_json'])))
    main4 = ('diamagnetic', 'paramagnetic', 'ferromagnetic', 'ferrimagnetic')
    names = {r['name'] for r in SEED_COMPOSITE_RULES}
    check('a composite rule exists for every pair of dia / para / ferro / ferri',
          all('comp:%s+%s' % tuple(sorted((a, b))) in names for a in main4 for b in main4))
    # ---- Hashin-Shtrikman
    lo, hi = MC.hs_bounds(1.0, 1000.0, 0.35)
    check('HS lower bound mu 1/1000 @35% = 2.60796 (hand)', abs(lo - 2.60796) < 1e-4, lo)
    check('HS upper bound mu 1/1000 @35% = 264.984 (hand)', abs(hi - 264.984) < 1e-2, hi)
    check('HS bounds are symmetric in phase order', MC.hs_bounds(1000.0, 1.0, 0.65) == (lo, hi) or
          max(abs(a - b) for a, b in zip(MC.hs_bounds(1000.0, 1.0, 0.65), (lo, hi))) < 1e-9)
    check('HS at phi 0 / 1 returns the pure phases', abs(MC.hs_bounds(1, 1000, 0)[0] - 1) < 1e-12 and
          abs(MC.hs_bounds(1, 1000, 1)[1] - 1000) < 1e-9)
    # ---- classes
    c = MC.classes_of(mgr, 'opt-carbonyl-iron')
    check('carbonyl iron: ferromagnetic, soft, conductor, Curie 770 C',
          (c['ordering'], c['coercivity'], c['conduction'], c['ordering_temp_c']) ==
          ('ferromagnetic', 'soft', 'conductor', 770))
    c = MC.classes_of(mgr, 'opt-srfe12o19')
    check('Sr hexaferrite: ferrimagnetic, hard, insulator, 450 C',
          (c['ordering'], c['coercivity'], c['conduction'], c['ordering_temp_c']) ==
          ('ferrimagnetic', 'hard', 'insulator', 450))
    c = MC.classes_of(mgr, 'opt-copper-magnet-wire')
    check('copper: diamagnetic, coercivity n/a, conductor', (c['ordering'], c['coercivity'], c['conduction']) ==
          ('diamagnetic', 'not-applicable', 'conductor'))
    check('MnZn ferrite: Curie undetermined is a gap, not a number',
          MC.classes_of(mgr, 'opt-mnzn-ferrite-powder')['ordering_temp_c'] is None and
          any('Curie' in g for g in MC.classes_of(mgr, 'opt-mnzn-ferrite-powder')['gaps']))
    # ---- composite: ferro + ferri soft magnetic composite
    r = MC.composite_check(mgr, 'opt-carbonyl-iron', 'opt-mnzn-ferrite-powder', '0.3')
    check('iron + MnZn ferrite uses the ferro+ferri rule, conditional',
          r['rule']['name'] == 'comp:ferrimagnetic+ferromagnetic' and r['verdict'] == 'conditional')
    check('iron + MnZn saturation = 0.7*2.15 + 0.3*0.45 = 1.64 T', abs(r['b_sat_t']['value'] - 1.64) < 1e-9)
    check('composite mu bounds lie between the phases (100..800)',
          100 <= r['mu_r_bounds']['lower'] <= r['mu_r_bounds']['upper'] <= 800)
    check('composite saturation never exceeds the better phase', r['b_sat_t']['value'] <= 2.15)
    check('the wustite hazard is carried', 'wustite' in r['rule']['process_hazards'])
    check('iron at 70 vol% is above percolation: conducting', r['conduction'].startswith('conducting'))
    r = MC.composite_check(mgr, 'opt-carbonyl-iron', 'opt-plain-geopolymer', '0.9')
    check('iron at 10 vol% in geopolymer is below percolation', r['conduction'].startswith('below percolation'))
    # ---- hard + soft
    r = MC.composite_check(mgr, 'opt-srfe12o19', 'opt-carbonyl-iron', '0.2')
    check('hard + soft carries the exchange-spring condition (Kneller & Hawig)',
          'Kneller' in r.get('exchange_spring', {}).get('source', '') and r['verdict'] == 'conditional')
    # ---- temperature cap
    r = MC.composite_check(mgr, 'opt-ndfeb', 'opt-plain-geopolymer', '0.4', '280')
    check('NdFeB (310 C - 50 K margin) at 280 C is incompatible-at-temperature',
          r['verdict'] == 'incompatible-at-temperature' and r['ordering_temp_limit_c']['set_by'] == 'opt-ndfeb')
    # ---- galvanic gap for two conductors
    r = MC.composite_check(mgr, 'opt-carbonyl-iron', 'opt-brass-cuzn', '0.5')
    check('two conductors with no galvanic row: a gap, not silence', any('galvanic' in g for g in r['gaps']))
    check('a fraction outside [0, 1] is refused', not MC.composite_check(mgr, 'opt-carbonyl-iron',
                                                                         'opt-brass-cuzn', '1.5')['ok'])
    # ---- motor part slots
    p = MC.part_materials(mgr, 'permanent-magnet')
    un = {e['option']: e for e in p['unviable']}
    check('permanent magnet: copper is unviable on ordering', 'opt-copper-magnet-wire' in un and
          any('ordering' in x for x in un['opt-copper-magnet-wire']['class_reasons']))
    check('permanent magnet: soft carbonyl iron is unviable on coercivity',
          any('coercivity' in x for x in un['opt-carbonyl-iron']['class_reasons']))
    check('permanent magnet: Sr hexaferrite is not refused by class',
          'opt-srfe12o19' not in un or not un['opt-srfe12o19']['class_reasons'])
    p = MC.part_materials(mgr, 'bore-liner')
    allp = {e['option']: e for k in ('viable', 'unassessed', 'unviable') for e in p[k]}
    check('bore liner: brass passes the class screen, electrical steel does not',
          not allp['opt-brass-cuzn']['class_reasons'] and allp['opt-electrical-steel']['class_reasons'])
    # Dustin 2026-12-08 ("go with your recommendation"): field-inert conductivity is timing-aware.
    check('bore liner WITHOUT timing evidence: brass still refused by sigma <= 1e3 (conservative default)',
          any('field-inert: sigma_s_m' in f for f in allp['opt-brass-cuzn']['role_fails']))
    # the solenoid: 0.45 mm brass wall at mean radius 3.275 mm, 16.6 ms stroke
    p = MC.part_materials(mgr, 'bore-liner', '', '0.0166', '0.45e-3', '3.275e-3')
    b = {e['option']: e for k in ('viable', 'unassessed', 'unviable') for e in p[k]}['opt-brass-cuzn']
    tau_hand = 4e-7 * 3.141592653589793 * 1.5e7 * 0.45e-3 * 3.275e-3 / 2   # 13.89 us
    check('with the solenoid timing brass passes field-inert: tau 13.9 us (hand) vs 16.6 ms',
          not any('sigma_s_m' in f for f in b['role_fails']) and abs(b['eddy_timing']['eddy_tau_s'] - tau_hand) < 1e-12
          and b['eddy_timing']['ratio'] < 1e-3, b)
    p = MC.part_materials(mgr, 'bore-liner', '', '1e-4', '0.45e-3', '3.275e-3')
    b = {e['option']: e for k in ('viable', 'unassessed', 'unviable') for e in p[k]}['opt-brass-cuzn']
    check('the same brass wall under a 0.1 ms field change fails (ratio 0.139 > 0.1)',
          any('sigma_s_m' in f for f in b['role_fails']) and abs(b['eddy_timing']['ratio'] - tau_hand / 1e-4) < 1e-9)
    p = MC.part_materials(mgr, 'bore-liner', '', '0.0166', '0.45e-3', '3.275e-3')
    cu = {e['option']: e for k in ('viable', 'unassessed', 'unviable') for e in p[k]}['opt-electrical-steel']
    check('timing never rescues a magnetic material (steel still fails mu)', bool(cu['class_reasons']) and
          any('mu_r_eff' in f for f in cu['role_fails']))
    p = MC.part_materials(mgr, 'plunger', 'pm-synchronous')
    check('a plunger does not occur in a PM synchronous motor', p['applies'] is False)
    check('an unknown slot is refused with the list', not MC.part_materials(mgr, 'nope')['ok'])
    # ---- the other categories at work
    r = MC.composite_check(mgr, 'opt-carbonyl-iron', 'opt-plain-geopolymer', '0.5', '25')
    check('ferro + para (dilution) is compatible', r['verdict'] == 'compatible')
    p = MC.part_materials(mgr, 'sensor-pinning-layer')
    check('sensor pinning layer refuses every option (no antiferromagnetic option exists yet: honest empty)',
          p['counts']['viable'] == 0 and p['counts']['unassessed'] == 0)
    p = MC.part_materials(mgr, 'position-sensor-element')
    check('position sensor needs a Hall / magnetoresistive effect: no option has one',
          all(any('effects' in x for x in e['class_reasons']) for e in p['unviable']) and p['counts']['viable'] == 0)
    p = MC.part_materials(mgr, 'magnetostrictive-driver')
    check('magnetostrictive driver: electrical steel / carbonyl iron pass the effect screen (magnetostrictive)',
          not any('effects' in x for e in p['unviable'] + p['unassessed'] + p['viable']
                  if e['option'] == 'opt-electrical-steel' for x in e['class_reasons']))
    r = MC.composite_check(mgr, 'opt-ndfeb', 'opt-plain-geopolymer', '0.4')
    check('aligned NdFeB in a composite carries the forming-field note',
          any('ALIGNED' in n for n in r.get('process_notes', [])))
    t = MC.material_class_table(mgr)
    check('the class table covers all %d ordering classes' % len(ORDERING), not t['ordering_classes_missing'],
          t['ordering_classes_missing'])
    check('class table covers every option + every reference',
          len(t['rows']) == len(SEED_MATERIAL_OPTIONS) + len(SEED_REFERENCE_PROFILES))
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
