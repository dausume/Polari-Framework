"""
@module jig_generation.clock_jig_seed

Arc cjg (2026-12-22): the jigs and fixtures of the hand-build Lavet and solenoid clocks as JigStrategy rows in the
family jig-family:clock-build, each with a hand route and a machine route (D-plw-12) and its mount. The jig content
(what, datums, routes, parts, checks) is stated once in motors.clock_build_data, which the build analysis
(motors.custom.clock_build) pairs with the assembly steps; this module turns it into rows. No generator is built yet
(build_status 'not-built': the strategy is stated, its geometry generator is owed).

@consumers jig_generation.jig_generation_seed.tables
"""
import json

PROV = 'cjg-build'

FAMILY = dict(name='jig-family:clock-build', display_name='Hand-build clock jigs and fixtures', stage='place',
              purpose='wind, cast, bond, gauge, drill, stack, set and hold the parts of the hand-build clocks '
                      '(arc cjg); one fit step before and one remove step after the step each one aligns',
              default_material='pla', consumer_module='motors', is_prior=True, provenance_id=PROV, notes='')


def _jigs():
    from motors import clock_build_data as D
    seen = {}
    for j in D.LAVET_JIGS + D.SOL_JIGS:
        seen.setdefault(j['id'], j)
    return list(seen.values())


def strategy_rows():
    rows = []
    for i, j in enumerate(_jigs()):
        rows.append(dict(
            name='jig:' + j['id'], strategy_id=j['id'], family_ref=FAMILY['name'], order=i, stage=j['stage'],
            what=j['what'], datums=j['datums'], applies='the cjg hand-build clocks (motors.clock_build_data)',
            proof_json=json.dumps(j['checks']),
            physics_json=json.dumps(dict(mount=j['mount'], parts=j['parts'], machine_class=j['machine_class'],
                                         time=j['time'] or 'not cited')),
            generator='', build_status='not-built', default_enabled=True, flex_contract_json='{}', knob_set_ref='',
            hand_route=j['hand'], machine_route=j['machine'], basis=j['basis'], registry_json='{}', is_prior=True,
            provenance_id=PROV, notes='geometry generator owed (cjg-4)'))
    return rows
