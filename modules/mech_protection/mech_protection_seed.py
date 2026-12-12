"""
@module mech_protection.mech_protection_seed

Seed rows of mech_protection (arc mpr): the guard kinds (functional descriptions only: every trip value belongs to a
guard instance and its tests) and the read-only analyses with their one-node solutions.
"""
import json

from polariNoCode import graph_builder as gb

from mech_protection.objects.protection._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


def _k(slug, display, trips_on, reset, stops, detections, description, sizing='', firmware=(), limits='', notes=''):
    return dict(name='guard-kind:' + slug, display_name=display, trips_on=trips_on, reset=reset, stops_energy=stops,
                detections_json=_j(list(detections)), description=description, sizing_analysis=sizing,
                firmware_techniques_json=_j(list(firmware)), limits_note=limits, is_prior=True, provenance_id=PROV,
                notes=notes)


_FW = ('watchdog', 'timeout-fsm')   # firmwarefaults Technique rows a firmware-side detection leans on
SEED_GUARD_KINDS = [
    _k('shear-pin', 'Shear pin', 'torque', 'replace', False, ('break-wire', 'motion-mismatch', 'geometry-lock'),
       'A pin through hub and shaft (or two links) that shears at its trip load and disconnects the drive.',
       sizing='mpr-shear-pin-size', firmware=_FW,
       limits='the motor keeps turning after the pin goes: the detection must stop it [I]'),
    _k('crush-fuse', 'Crush fuse (folded)', 'force', 'replace', False, ('break-wire', 'geometry-lock'),
       'A folded unit (material_origami OrigamiUnit) that never crushes in normal running and collapses at a plateau '
       'force on a fault, capping the force the machine sees.',
       limits='one event only; plateau from crush tests (none held for folded wood yet)',
       notes='Dustin 2026-12-11: faults only (over-closure, over-travel, missed blow), not a per-cycle consumable'),
    _k('ball-detent-torque-limiter', 'Ball-detent torque limiter', 'torque', 'auto', False,
       ('contact', 'motion-mismatch'),
       'Spring-loaded balls in detents transmit torque and ride out of them above the set torque.', firmware=_FW,
       limits='re-engages by itself: without a contact or motion check the trips go unseen [I]'),
    _k('friction-slip-clutch', 'Friction slip clutch', 'torque', 'auto', False, ('motion-mismatch', 'contact'),
       'Spring-loaded friction faces slip above the set torque.', firmware=_FW,
       limits='slipping heats and wears the faces: it is a limiter, not a stop [I]'),
    _k('breakaway-mount', 'Breakaway mount (spring / magnetic detent)', 'force', 'manual', False, ('contact',),
       'A tool or part held by a spring or magnetic detent that lets go above the set force, so a crash moves it '
       'aside instead of bending the carrier.'),
    _k('relief-valve', 'Pressure relief valve', 'pressure', 'auto', False, ('inherent', 'contact'),
       'Opens above its set pressure and vents or returns flow, capping the pressure in the circuit.',
       limits='the pump keeps running against it: heat in the fluid [I]'),
    _k('burst-disc', 'Burst disc', 'pressure', 'replace', False, ('contact', 'break-wire'),
       'A membrane that ruptures at its burst pressure and vents the vessel.',
       limits='the source keeps feeding after it bursts: the detection must stop it [I]'),
    _k('electrical-fuse', 'Electrical fuse', 'current', 'replace', True, ('inherent',),
       'A fusible element that melts above its rating and opens the circuit.'),
    _k('circuit-breaker', 'Circuit breaker', 'current', 'manual', True, ('inherent', 'contact'),
       'Opens the circuit on overcurrent and stays open until reset.'),
    _k('motor-current-limit', 'Motor driver current limit / stall detection', 'current', 'auto', False,
       ('motion-mismatch', 'inherent'),
       'The driver caps the winding current (and so the torque); stall detection reports a stalled motor.',
       firmware=_FW, limits='a current-limited motor still pushes at the capped torque until something stops it [I]'),
    _k('thermal-cutout', 'Thermal cutout (latching)', 'temperature', 'manual', True, ('inherent', 'contact'),
       'Opens the circuit above its set temperature and stays open until reset.'),
    _k('limit-switch', 'Limit switch (positive-opening) in the enable loop', 'position', 'auto', True,
       ('inherent', 'contact'),
       'A switch at the end of travel whose contacts are forced open by the actuator and break the enable loop.',
       limits='after a switch fault the axis can still reach the hard stop: pair with one [I]'),
    _k('hard-stop', 'Hard stop', 'position', 'auto', False, ('motion-mismatch', 'contact'),
       'A fixed stop that ends travel mechanically.', firmware=_FW,
       limits='an impact puts the full axis energy into the frame: pair with a crush fuse or a limit switch [I]'),
    _k('watchdog', 'Controller watchdog', 'time', 'auto', False, ('inherent',),
       'Resets the controller when its code stops answering, so outputs return to their reset state.',
       firmware=('watchdog',),
       limits='a reset only protects if the outputs are safe in their reset state (firmwarefaults scenario '
              'runaway-hang-watchdog)'),
]

_A = (
    ('mpr-guard-check', 'guard_check', {'guard': 'MechFaultGuard name'},
     'One protection device: trip band with its source, no trip in normal running (margin), trips before the member '
     'it protects, absorbs the fault energy (absorbers), stops the machine once tripped (sacrificial guards need a '
     'break-wire, contact, geometry lock or motion check), and its state.'),
    ('mpr-path-check', 'path_check', {'load_path': 'load path name (MechFaultGuard.load_path)'},
     'Every guard on one load path: trip order certain (bands do not overlap), all below the weakest member, none '
     'in normal running, resettable guards ahead of sacrificial ones.'),
    ('mpr-shear-pin-size', 'shear_pin_size',
     {'material_ref': 'core material (its shearStrength)', 'tau_u_MPa': 'ultimate shear stress, if stated instead',
      'tau_source': 'its source', 'diameter_mm': 'pin (or groove root) diameter', 'planes': '1 or 2 shear planes',
      'radius_mm': 'pin radius from the shaft axis', 'target_torque_Nm': 'trip torque to size the diameter for'},
     'Nominal shear-pin trip F = n (pi d^2 / 4) tau_u, T = F r, or the diameter for a target torque. Nominal only: '
     'the trip band comes from breaking a batch.'),
)
SEED_MPR_ANALYSES = [dict(name=n, domain='mech_protection', callable_ref='mech_protection.custom.guard_checks:' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc mpr') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mpr-', 'mpr-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_MPR_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from mech_protection.mech_protection_basis import MechFaultGuardKind
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechFaultGuardKind', MechFaultGuardKind, SEED_GUARD_KINDS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MPR_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MPR_SOLUTIONS)]


MECH_PROTECTION_SEED_PAIRS = _pairs()
