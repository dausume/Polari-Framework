"""
@module jig_generation.motor_jig_seed

Arc srx (srx-7, 2026-12-22): the jigs and fixtures of the hand-build radial SRM and radial DSPM as JigStrategy rows
in the family jig-family:motor-build, each with a hand route and a machine route (D-plw-12) and its mount. The jig
content is stated once in motors.motor_build_data, which the build analysis (motors.custom.motor_build) pairs with
the assembly steps; this module turns it into rows. No generator is built yet (build_status 'not-built').

@consumers jig_generation.jig_generation_seed.tables
"""
import json

PROV = 'srx-build'

FAMILY = dict(name='jig-family:motor-build', display_name='Hand-build motor jigs and fixtures', stage='place',
              purpose='cut, stack, wind, bond, press, gauge, time and hold the parts of the hand-build radial SRM and '
                      'DSPM (arc srx); one fit step before and one remove step after the step each one aligns',
              default_material='pla', consumer_module='motors', is_prior=True, provenance_id=PROV, notes='')


def strategy_rows():
    from motors import motor_build_data as D
    seen = {}
    for j in D.RSRM_JIGS + D.DSPM_JIGS:
        seen.setdefault(j['id'], j)
    rows = []
    for i, j in enumerate(seen.values()):
        rows.append(dict(
            name='jig:' + j['id'], strategy_id=j['id'], family_ref=FAMILY['name'], order=i, stage=j['stage'],
            what=j['what'], datums=j['datums'], applies='the srx hand-build radial SRM and DSPM '
                                                        '(motors.motor_build_data)',
            proof_json=json.dumps(j['checks']),
            physics_json=json.dumps(dict(mount=j['mount'], parts=j['parts'], machine_class=j['machine_class'],
                                         time=j['time'] or 'not cited')),
            generator='', build_status='not-built', default_enabled=True, flex_contract_json='{}', knob_set_ref='',
            hand_route=j['hand'], machine_route=j['machine'], basis=j['basis'].replace('arc cjg', 'arc srx'),
            registry_json='{}', is_prior=True, provenance_id=PROV, notes='geometry generator owed'))
    return rows
