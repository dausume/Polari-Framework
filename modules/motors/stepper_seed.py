"""Generic stepper analysis/solution; no synthetic motor or production run seeds."""
import json
from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition
from polariApiServer.solutionDefinition import SolutionDefinition

PARAMS = {'design':'MotorDesignDefinition with explicit two-phase-pm-stepper topology',
    'events_json':'Timestamped STEP/DIR/ENABLE levels, beginning with STEP low at time zero',
    'duration_s':'Positive simulation duration in seconds', 'dt_s':'Positive maximum integration step in seconds',
    'initial_state_json':'Explicit phase currents A/B, rotor angle rad and speed rad/s',
    'load_json':'Explicit added inertia, signed opposing torque, and basis',
    'run':'Optional new MotorVerificationRun name; content is never overwritten'}
DESCRIPTION = 'Signal-driven PM stepper electrical/mechanical simulation with declared averaged or PWM current regulation; no hardware qualification.'
SEED_STEPPER_ANALYSES = [dict(name='motors-stepper-simulation', domain='motors',
    callable_ref='motors.custom.stepper_dynamics:stepper_simulation', description=DESCRIPTION,
    params_json=json.dumps(PARAMS), enabled=True, is_prior=False, provenance_id='stepper-model-v1', notes='')]
NAME = 'motors-run-stepper-simulation'
GRAPH = gb.solution(NAME,
    gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
    gb.node('Call', 'AnalysisCall', {'analysis':'motors-stepper-simulation',
        'params':{p:gb.var_src(p) for p in PARAMS}, 'resultVariable':'result'}, outs=[['Return']]),
    gb.ret('Return','result'))
SEED_STEPPER_SOLUTIONS = [dict(name=NAME, function_name=NAME.replace('-','_'),
    target_runtime='python_backend', definition=json.dumps(GRAPH), category='',
    contract_json=json.dumps({'description':DESCRIPTION,
        'inputs':[{'name':p,'required':False,'description':meaning} for p,meaning in PARAMS.items()],
        'returns':[{'name':'result','description':'Simulation report and input fingerprint'}],
        'executionRights':'invoker'}))]
MOTORS_SEED_PAIRS = [('AnalysisDefinition',AnalysisDefinition,SEED_STEPPER_ANALYSES),
                     ('SolutionDefinition',SolutionDefinition,SEED_STEPPER_SOLUTIONS)]

COMPARE_PARAMS = {k:v for k,v in PARAMS.items() if k != 'run'} | {
    'comparison_window_s':'Positive final averaging window, within duration',
    'tolerances_json':'Explicit absolute angle_rad, speed_rad_s, mean_phase_current_a, energy_residual_j tolerances'}
_COMPARE_NAME = 'motors-compare-stepper-drivers'
SEED_STEPPER_ANALYSES.append(dict(name=_COMPARE_NAME,domain='motors',
    callable_ref='motors.custom.stepper_dynamics:compare_stepper_drivers',
    description='Compare declared PWM and averaged driver cases against explicit tolerances; no hardware validation.',
    params_json=json.dumps(COMPARE_PARAMS),enabled=True,is_prior=False,provenance_id='stepper-model-v2',notes=''))
_COMPARE_SOLUTION = 'motors-run-compare-stepper-drivers'
_COMPARE_GRAPH = gb.solution(_COMPARE_SOLUTION,
    gb.node('Start','DirectInvocation',{},outs=[['Call']]),
    gb.node('Call','AnalysisCall',{'analysis':_COMPARE_NAME,
        'params':{p:gb.var_src(p) for p in COMPARE_PARAMS},'resultVariable':'result'},outs=[['Return']]),
    gb.ret('Return','result'))
SEED_STEPPER_SOLUTIONS.append(dict(name=_COMPARE_SOLUTION,function_name=_COMPARE_SOLUTION.replace('-','_'),
    target_runtime='python_backend',definition=json.dumps(_COMPARE_GRAPH),category='',
    contract_json=json.dumps({'inputs':[{'name':p,'required':False,'description':d} for p,d in COMPARE_PARAMS.items()],
        'returns':[{'name':'result','description':'Numerical agreement report, not hardware validation'}],
        'executionRights':'invoker'})))

for analysis, function, params, description in (
    ('motors-prepare-stepper-envelope','prepare_stepper_envelope',
     {'design':'MotorDesignDefinition name','cases_json':'Explicit named rate/load/initial-state cases',
      'protocol_json':'Duration, dt, final window, pulse timing and total budget',
      'policy_json':'Explicit numerical acceptance limits and provenance','run':'New MotorVerificationRun name'},
     'Freeze discrete operating experiments; no production ratings or fabricated motor data.'),
    ('motors-execute-stepper-envelope','execute_stepper_envelope',
     {'run':'Prepared envelope run','batch_size':'Additional cases, 1..10 within frozen budget'},
     'Resume discrete electrical-model experiments; no interpolation or hardware qualification.'),
    ('motors-lookup-stepper-envelope','lookup_stepper_envelope',
     {'run':'Saved envelope run','input_revision':'Exact frozen input revision','case_json':'Complete exact evaluated case'},
     'Look up one exact evaluated case, preserving failed/refused status and evidence.'),
):
    SEED_STEPPER_ANALYSES.append(dict(name=analysis,domain='motors',
        callable_ref='motors.custom.stepper_envelope:'+function,description=description,
        params_json=json.dumps(params),enabled=True,is_prior=False,provenance_id='stepper-envelope-v1',notes=''))
    name=analysis.replace('motors-','motors-run-',1)
    graph=gb.solution(name,gb.node('Start','DirectInvocation',{},outs=[['Call']]),
        gb.node('Call','AnalysisCall',{'analysis':analysis,'params':{p:gb.var_src(p) for p in params},
            'resultVariable':'result'},outs=[['Return']]),gb.ret('Return','result'))
    SEED_STEPPER_SOLUTIONS.append(dict(name=name,function_name=name.replace('-','_'),target_runtime='python_backend',
        definition=json.dumps(graph),category='',contract_json=json.dumps({
            'inputs':[{'name':p,'required':False,'description':d} for p,d in params.items()],
            'returns':[{'name':'result','description':'Discrete model experiment report'}],'executionRights':'invoker'})))


# arc mcd: the capability-card analyses and the commercial catalogue ride the same seed pairs
from motors.motor_card_seed import MOTOR_CARD_SEED_PAIRS  # noqa: E402
MOTORS_SEED_PAIRS += MOTOR_CARD_SEED_PAIRS

# arc axf: coreless axial-flux designs, their equations and the model-card analyses
from motors.axial_flux_seed import AXF_SEED_PAIRS  # noqa: E402
MOTORS_SEED_PAIRS += AXF_SEED_PAIRS
# arc srx (2026-12-22): radial SRM design rows beside the axial ones, and the motors-rsrm-card analysis
from motors.rsrm_seed import SEED_RSRM_DESIGNS, SEED_DSPM_DESIGNS, RSRM_ANALYSES  # noqa: E402
from motors.objects.motor.MotorDesignDefinition import MotorDesignDefinition as _MDD  # noqa: E402
from motors.motor_design_campaign_seed import _rows as _srx_rows  # noqa: E402
_SRX_AN, _SRX_SO = _srx_rows(RSRM_ANALYSES)
for _a in _SRX_AN:
    _a['provenance_id'] = 'srx-1'
MOTORS_SEED_PAIRS += [('MotorDesignDefinition', _MDD,
                       [dict(r, _converge=('params_json', 'drive_json', 'description', 'notes', 'motor_kind'))
                        for r in SEED_RSRM_DESIGNS + SEED_DSPM_DESIGNS]),
                      ('AnalysisDefinition', AnalysisDefinition, _SRX_AN), ('SolutionDefinition', SolutionDefinition,
                                                                           _SRX_SO)]
# arc mdu (2026-12-27): YHorizon-JM reference drive units, their radial surface-PM motors, variant axes, analyses
from motors.spm_radial_seed import (SEED_SPM_DESIGNS, SEED_DRIVE_UNITS, SEED_SPM_VARIANT_AXES,  # noqa: E402
                                    SPM_ANALYSES, PROV as _MDU_PROV)
from motors.objects.drive_unit.MechanicalDriveUnitDefinition import MechanicalDriveUnitDefinition  # noqa: E402
from motors.objects.motor_variant.MotorVariantAxis import MotorVariantAxis as _MVA  # noqa: E402
_MDU_AN, _MDU_SO = _srx_rows(SPM_ANALYSES)
for _a in _MDU_AN:
    _a.update(provenance_id=_MDU_PROV, notes='arc mdu: YHorizon-JM drive units')
MOTORS_SEED_PAIRS += [('MotorDesignDefinition', _MDD,
                       [dict(r, _converge=('params_json', 'drive_json', 'description', 'notes', 'motor_kind'))
                        for r in SEED_SPM_DESIGNS]),
                      ('MechanicalDriveUnitDefinition', MechanicalDriveUnitDefinition,
                       [dict(r, _converge=('gearbox_ref', 'encoder_ref', 'request_ref', 'gear_stages_json', 'encoder_json', 'electronics_json', 'materials_json',
                                           'measured_json', 'source_json', 'thermal_json', 'description', 'notes'))
                        for r in SEED_DRIVE_UNITS]),
                      ('MotorVariantAxis', _MVA, [dict(r, _converge=('options_json', 'topologies_json', 'description'))
                                                  for r in SEED_SPM_VARIANT_AXES]),
                      ('AnalysisDefinition', AnalysisDefinition, _MDU_AN),
                      ('SolutionDefinition', SolutionDefinition, _MDU_SO)]
# arc mdg (mdg-0): the interconnects and requests of the drive units (gearboxes: mech_gearbox, sensing: mech_encoders)
from motors.drive_interconnect_seed import (SEED_INTERCONNECT_KINDS, SEED_INTERCONNECTS,  # noqa: E402
                                            SEED_DRIVE_REQUESTS, DRIVE_ANALYSES, PROV as _MDG_PROV,
                                            SEED_MOTOR_GENERATORS, SEED_STATOR_TOOTH_GENERATORS,
                                            SEED_DRIVE_PURPOSES, SEED_MOTOR_MATERIAL_ROLES,
                                            SEED_MOTOR_SHAPE_PARAMETERS, SEED_CAMPAIGN_LEADER_DESIGNS,
                                            SEED_GANG_COOLINGS, SEED_DRIVE_MOUNTINGS,
                                            SEED_DRIVE_UNIT_GENERATORS)
from motors.objects.drive_unit import (MechanicalDriveInterconnectKind,  # noqa: E402
                                       MechanicalDriveInterconnect,
                                       MechanicalDriveRequest, MechanicalMotorGenerator,
                                       MechanicalStatorToothGenerator, MechanicalDrivePurpose,
                                       MechanicalMotorMaterialRole, MechanicalMotorShapeParameter,
                                       MechanicalMotorGangCooling, MechanicalDriveMounting, MechanicalDriveUnitGenerator)
_MDG_AN, _MDG_SO = _srx_rows(DRIVE_ANALYSES)
for _a in _MDG_AN:
    _a.update(provenance_id=_MDG_PROV, notes='arc mdg: mechanical drive generator')
MOTORS_SEED_PAIRS += [(_c.__name__, _c, [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id',
                                                                                        'is_prior'))) for r in _r])
                      for _c, _r in ((MechanicalDriveInterconnectKind, SEED_INTERCONNECT_KINDS),
                                     (MechanicalDriveInterconnect, SEED_INTERCONNECTS),
                                     (MechanicalDriveRequest, SEED_DRIVE_REQUESTS),
                                     (MechanicalMotorGenerator, SEED_MOTOR_GENERATORS),
                                     (MechanicalStatorToothGenerator, SEED_STATOR_TOOTH_GENERATORS),
                                     (MechanicalDrivePurpose, SEED_DRIVE_PURPOSES),
                                     (MechanicalMotorMaterialRole, SEED_MOTOR_MATERIAL_ROLES),
                                     (MechanicalMotorShapeParameter, SEED_MOTOR_SHAPE_PARAMETERS),
                                     (_MDD, SEED_CAMPAIGN_LEADER_DESIGNS),
                                     (MechanicalMotorGangCooling, SEED_GANG_COOLINGS),
                                     (MechanicalDriveMounting, SEED_DRIVE_MOUNTINGS),
                                     (MechanicalDriveUnitGenerator, SEED_DRIVE_UNIT_GENERATORS))]
MOTORS_SEED_PAIRS += [('AnalysisDefinition', AnalysisDefinition, _MDG_AN),
                      ('SolutionDefinition', SolutionDefinition, _MDG_SO)]
# cea-4 (2026-12-09): the /api/motors door's routes as rows (backend-first)
from motors.motors_read_seed import MOTORS_READ_SEED_PAIRS  # noqa: E402
MOTORS_SEED_PAIRS = list(MOTORS_SEED_PAIRS) + MOTORS_READ_SEED_PAIRS
# task 2026-12-15: motor design campaigns (cold-fit run sheet) + controller / firmware registry analyses
from motors.motor_design_campaign_seed import MOTOR_DESIGN_CAMPAIGN_SEED_PAIRS  # noqa: E402
MOTORS_SEED_PAIRS = list(MOTORS_SEED_PAIRS) + MOTOR_DESIGN_CAMPAIGN_SEED_PAIRS
# arc srf step 1: the solenoid tasks the parameter search optimises to (their campaigns: experiment_optimization)
from motors.objects.solenoid_task.SolenoidTaskDefinition import SolenoidTaskDefinition  # noqa: E402
from motors.solenoid_task_data import SEED_SOLENOID_TASKS  # noqa: E402
MOTORS_SEED_PAIRS = list(MOTORS_SEED_PAIRS) + [('SolenoidTaskDefinition', SolenoidTaskDefinition, SEED_SOLENOID_TASKS)]
# arc cjg (2026-12-22): the cells a clock runs from directly and its no-microcontroller drives, every value cited;
# the motors-clock-battery-life analysis (motors.custom.clock_power)
from motors.objects.clock_power.ClockCellDefinition import ClockCellDefinition  # noqa: E402
from motors.objects.clock_power.ClockDriverCircuitDefinition import ClockDriverCircuitDefinition  # noqa: E402
from motors.clock_power_data import SEED_CLOCK_CELLS, SEED_CLOCK_DRIVERS  # noqa: E402
from motors.motor_design_campaign_seed import _rows as _mdc_rows  # noqa: E402
_CJG_AN, _CJG_SO = _mdc_rows([
    ('motors-clock-battery-life', 'motors.custom.clock_power:clock_battery_life',
     {'cell': 'ClockCellDefinition name (default cell:er14505-bobbin)',
      'driver': 'ClockDriverCircuitDefinition name (default drv:lavet-hc-hbridge)',
      'coil_r20_ohm': 'the coil resistance at 20 C (required)', 'temp_c': 'winding temperature (default 20)',
      'label': 'free text carried into the result',
      'pulse_ms': 'pulse length (default: the driver row\'s)'},
     'How long a clock runs DIRECTLY from one cell through a discrete-logic drive with no microcontroller: coil '
     'current behind the cited transistor drop, base drive, cell current limit, standing current the datasheets '
     'bound (the oscillator bias and uncited chips named, so the life is an UPPER bound), life over the maker\'s '
     'capacity range with self-discharge.'),
    ('motors-clock-build', 'motors.custom.clock_build:clock_build',
     {'clock': 'lavet or solenoid (default lavet)', 'write': 'true to write the assembly routing rows'},
     'The hand-build clock as a complete assembly (arc cjg): printable train solved against time, arbor layout, '
     'hands drivable by the motor, motor corners, battery life on one cell through the no-microcontroller drive, part '
     'life, the jigs paired around their steps, and feasibility for one person vs an assembly microfactory.')])
for _a in _CJG_AN:
    _a['provenance_id'] = 'cjg-power'
MOTORS_SEED_PAIRS = list(MOTORS_SEED_PAIRS) + [
    ('ClockCellDefinition', ClockCellDefinition, SEED_CLOCK_CELLS),
    ('ClockDriverCircuitDefinition', ClockDriverCircuitDefinition, SEED_CLOCK_DRIVERS),
    ('AnalysisDefinition', AnalysisDefinition, _CJG_AN), ('SolutionDefinition', SolutionDefinition, _CJG_SO)]
