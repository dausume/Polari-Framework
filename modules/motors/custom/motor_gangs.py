"""
@module motors.custom.motor_gangs

Motor gangs (MotorGangDefinition rows): several identical units combined into one drive, studied beside scaling one
motor up (Dustin 2026-12-17: "ganging as a peer-production strategy"). Seeds for the hot series and the evaluation
that turns a gang row into numbers.

What the evaluation accounts for (SIMULATED, per unit then x count):
  - the unit design through the SRM campaign adapter with design choice 'stack' = unit_count: touching units lose
    their shared end faces as cooling surface (campaign_srm.stack_cooling_factor);
  - the driver current limit per unit (driver_i_max_a) and the bus voltage.
What it does NOT account for, stated on every result: the shaft and bearings, clocking error between rotors,
unit-to-unit variation (each maker's winding and air gap), spacers / air between units, and any drive other than
one driver per unit (a parallel drive needs unit_count x the current; a series drive brings back the voltage limit).
"""
import json

PROV = 'motor-gangs-2026-12-17'
FAMILY = 'mfam-hot-100'
_BASE = {'radii': 'wide', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal', 'scale': 1.0, 'wire_awg': 22}
UNITS = {
    'bought-wire': (dict(_BASE, potting='air', former='geopolymer-mk-fireclay'),
                    'bought magnet wire, geopolymer former, unpotted'),
    'oleoresinous': (dict(_BASE, potting='air', former='geopolymer-mk-fireclay', insulation='oleoresinous-105'),
                     'home-made oleoresinous coat, geopolymer former, unpotted'),
    'embedded-geopolymer': (dict(_BASE, insulation='embedded-geopolymer-mk-fireclay'),
                            'bare wire embedded in a geopolymer spool'),
}
#: what a built unit must pass before it joins a gang (the low-tech tests of axf_tests; tolerances NOT set yet)
ACCEPTANCE = [
    dict(test='phase resistance', what='each phase, at a stated room temperature', tolerance='to be set'),
    dict(test='aligned / unaligned inductance', what='each phase, rotor aligned and unaligned', tolerance='to be set'),
    dict(test='air gap', what='feeler gauge, both sides, four positions', tolerance='to be set'),
    dict(test='rotor index', what='the clocking mark lines up with phase A aligned', tolerance='to be set'),
]
INTERFACE = dict(shaft_d_mm=None, shaft_key=None, face_bolt_circle_mm=None, face_bolt=None, rotor_index_mark=None,
                 note='not designed yet: every maker must hold the same shaft, face pattern and rotor index')
NOT_MODELLED = ['shaft and bearings', 'clocking error between rotors', 'unit-to-unit variation',
                'spacers or air between units', 'any drive other than one driver per unit']


def _g(unit, n):
    design, title = UNITS[unit]
    return dict(name='mgang-hot-%s-x%d' % (unit, n),
                display_name='Gang of %d: hot series, %s' % (n, title), family_ref=FAMILY,
                unit_design_json=json.dumps(design, sort_keys=True), unit_count=n, coupling='common-shaft',
                clocking='aligned', clocking_offset_deg=0.0, drive='driver-per-unit', driver_i_max_a=3.0, bus_v=24.0,
                unit_spacing_mm=0.0, interface_json=json.dumps(INTERFACE), acceptance_json=json.dumps(ACCEPTANCE),
                status='specified',
                description='%d identical units on one shaft, rotors clocked together, one 3 A driver per unit, '
                            'units touching. A peer-production gang: each unit can come from a different maker '
                            'once the interface and acceptance tolerances are set.' % n,
                is_prior=True, provenance_id=PROV,
                notes='not modelled: ' + '; '.join(NOT_MODELLED))


from motors.objects.motor_variant._shared import GANG_STANDARD_COUNTS  # noqa: E402

SEED_MOTOR_GANGS = [_g(u, n) for u in UNITS for n in GANG_STANDARD_COUNTS]


def gang(name, manager=None):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MotorGangDefinition') or {}).values())
    keys = ('name', 'display_name', 'family_ref', 'unit_design_json', 'unit_count', 'coupling', 'clocking', 'drive',
            'driver_i_max_a', 'bus_v', 'unit_spacing_mm')
    recs = [{k: getattr(r, k, None) for k in keys} for r in rows] or SEED_MOTOR_GANGS
    return next((r for r in recs if r['name'] == name), None)


def check(g):
    """what the model can and cannot say about this gang row -> list of refusals (empty = it can be evaluated)"""
    from motors.objects.motor_variant._shared import GANG_COUPLINGS, GANG_CLOCKINGS, GANG_DRIVES
    bad = []
    if g['coupling'] not in GANG_COUPLINGS or g['clocking'] not in GANG_CLOCKINGS or g['drive'] not in GANG_DRIVES:
        bad.append('unknown coupling / clocking / drive value')
    if g['coupling'] != 'common-shaft':
        bad.append('only common-shaft gangs are modelled (%s adds losses that are not)' % g['coupling'])
    if g['clocking'] != 'aligned':
        bad.append('staggered clocking is not modelled (torque ripple and phase overlap change)')
    if g['drive'] != 'driver-per-unit':
        bad.append('only one driver per unit is modelled')
    if float(g.get('unit_spacing_mm') or 0.0) != 0.0:
        bad.append('spaced units are not modelled (only touching units: the conservative cooling case)')
    if int(g['unit_count']) < 1:
        bad.append('unit_count must be at least 1')
    return bad


def evaluate(name, rpms=(600.0,), frames=None, manager=None):
    """a gang row -> its torque at the same rpm beside catalogue motors (srm_torque_speed.compare on the unit design
    with stack = unit_count). SIMULATED; FEM, minutes."""
    from motors.custom import srm_torque_speed as TS
    g = gang(name, manager)
    if g is None:
        return dict(ok=False, error='no MotorGangDefinition %r' % name)
    bad = check(g)
    if bad:
        return dict(ok=False, gang=name, error='; '.join(bad))
    design = dict(json.loads(g['unit_design_json']), stack=int(g['unit_count']))
    r = TS.compare(design, rpms=rpms, frames=frames,
                   fixed={'family': g['family_ref'], 'driver_i_max_a': float(g['driver_i_max_a']),
                          'bus_v': float(g['bus_v'])})
    if r.get('ok'):
        r.update(gang=name, unit_count=int(g['unit_count']), driver_i_max_a=float(g['driver_i_max_a']),
                 not_modelled=NOT_MODELLED)
    return r
