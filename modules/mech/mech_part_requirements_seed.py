"""
@module mech.mech_part_requirements_seed

Seed rows of MechPartRequirement: Codex's six part-role requirement groups for the solenoid
(viab-3spool-brass-codex-review), copied from collab/solenoid-mount-study/part-requirements.json (2026-12-09) and
converted to rows 2026-12-10. All start 'unknown'; no results are seeded (none was decided). Plus the read-only
analysis and its solution.
"""
import json

from polariNoCode import graph_builder as gb

SEED_MECH_PART_REQUIREMENTS = [{'name': 'solenoid-viab-3spool-brass-codex-review:magnetic-flux-path',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'magnetic flux path',
  'part_refs_json': '["pole", "housing", "top-plate", "bottom-plate", "plunger"]',
  'classification_json': '{"candidate_orders": ["ferromagnetic", "ferrimagnetic"], "magnetic_hardness": "soft '
                         'desired; verify coercivity", "magnetic_order": "unbound: bind core material per run"}',
  'required_properties_json': '["BH_curve(H,T)", "electricalConductivity", "coercivity", "remanence", '
                              '"CurieTemperature", "loss(f,B,T)", "yieldStrength", "fatigueCurve"]',
  'demand_derivation': 'Solve B, force(x,I,T), losses and off-state residual force over stroke and drive waveform',
  'success_criterion': 'Force exceeds specified load plus friction/inertia with policy margin; off-state releases; '
                       'thermal/mechanical demands below applicable limits',
  'engine_refs_json': '["engines/fem_axisym_magnetostatic_nl.py", "engines/fem_axisym_eddy.py", '
                      '"engines/solenoid_actuator.py"]',
  'missing_evidence_json': '["Exact core grade/heat treatment unresolved in geometry", "Curie temperature is not an '
                           'operating limit", "Ferrite cannot inherit steel impact or B-H data"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 0,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'},
 {'name': 'solenoid-viab-3spool-brass-codex-review:conduct-and-insulate',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'conduct and insulate',
  'part_refs_json': '["winding", "winding-2", "winding-3"]',
  'classification_json': '{"bulk": "copper conductor + polymer enamel composite", "electrical": "conductor core / '
                         'dielectric coating", "magnetic_order": "copper diamagnetic; insulation separate"}',
  'required_properties_json': '["resistivity(T)", "wireDiameterTolerance", "enamelThickness", '
                              '"thermalEnduranceClass", "dielectricStrength(thickness,T)", "yieldStrength", '
                              '"bendQualification", "fatigueCurve"]',
  'demand_derivation': 'R(T)=rho(T)*length/area; heat=I(t)^2*R(T); solve hotspot and insulation field; bending '
                       'strain approx d/(2*R_centerline)',
  'success_criterion': 'Hotspot within qualified insulation life model; voltage, bend and tension within qualified '
                       'coating/wire limits',
  'engine_refs_json': '["magnet_wire.py", "wire_mechanics.py", "engines/winding_thermal.py", "solenoid_lifetime.py"]',
  'missing_evidence_json': '["Purchased wire grade and insulation class need binding", "Mandrel test is not '
                           'unlimited fatigue allowance", "No lifetime pass from copper melting point"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 1,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'},
 {'name': 'solenoid-viab-3spool-brass-codex-review:bore-liner',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'bore liner',
  'part_refs_json': '["spool-tube"]',
  'classification_json': '{"electrical": "conductive", "magnetic_order": "nominally nonferromagnetic; mu_r=1 '
                         'assumed", "material": "brass-c26000 assumed; supplier also lists 272"}',
  'required_properties_json': '["youngsModulus", "yieldStrength(temper,T)", "thermalExpansion", '
                              '"thermalConductivity", "electricalConductivity", "hardness", "frictionPair", '
                              '"wearPair", "diameterTolerance", "roundness"]',
  'demand_derivation': 'Winding hoop load + clamp/buckling; thermal expansion and misalignment subtract from 0.05 mm '
                       'nominal radial bore clearance; eddy loss under switching',
  'success_criterion': 'Positive worst-case running clearance; no collapse/yield; acceptable friction, wear and eddy '
                       'heating',
  'engine_refs_json': '["solenoid_bore_liner.py", "solenoid_lifetime.py", "engines/fem_axisym_eddy.py"]',
  'missing_evidence_json': '["140 MPa yield inherited from rod minimum, not certified tube temper", "Thin tube '
                           'ovalisation needs shell/buckling check", "Pairwise wear/lubrication evidence required"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 2,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'},
 {'name': 'solenoid-viab-3spool-brass-codex-review:printed-supports-and-lead-capture',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'printed supports and lead capture',
  'part_refs_json': '["spool-flange-lower", "spool-flange-upper", "spool-2-shell", "spool-3-shell", '
                    '"spool-2-flange-lower", "spool-2-flange-upper", "spool-3-flange-lower", "spool-3-flange-upper"]',
  'classification_json': '{"magnetic_order": "nonferromagnetic; exact susceptibility not bound", "material": "PLA", '
                         '"structure": "FDM anisotropic thermoplastic"}',
  'required_properties_json': '["youngsModulus(T,direction)", "strength(T,direction)", "creep(stress,T,time)", '
                              '"glassTransition", "heatDeflection(testLoad)", "thermalExpansion", '
                              '"interlayerStrength", "printTolerance", "contactDamage"]',
  'demand_derivation': 'Winding pressure, snap/capture load, thermal history and local stress; creep displacement '
                       'versus available clearance',
  'success_criterion': 'Deflection/creep within clearance budget for required life; no fracture, interlayer '
                       'separation or enamel damage',
  'engine_refs_json': '["solenoid_spool_fdm.py", "solenoid_lifetime.py", "solenoid_open_groove.py"]',
  'missing_evidence_json': '["54 C HDT at 1.8 MPa is a screening datum, not universal service temperature", '
                           '"Open-groove roof strength and edge finish unqualified", "Print orientation and actual '
                           'process must be recorded"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 3,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'},
 {'name': 'solenoid-viab-3spool-brass-codex-review:gap-fill-adhesive-interfaces',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'gap fill / adhesive interfaces',
  'part_refs_json': '["liquid-1", "liquid-2"]',
  'classification_json': '{"electrical": "dielectric", "material": "epoxy-832c", "structure": "cured thermoset"}',
  'required_properties_json': '["glassTransition", "thermalConductivity", "thermalExpansion", "cureShrinkage", '
                              '"cureExotherm(volume,geometry)", "adhesionPair(T,preparation)", '
                              '"dielectricStrength(thickness,T)", "creep"]',
  'demand_derivation': 'Thermal resistance + mismatch strain (alpha1-alpha2)*deltaT, cure shrinkage and peel/shear '
                       'at actual bondline',
  'success_criterion': 'Qualified bond survives loads and cycles; cure does not distort PLA; no insulation defects',
  'engine_refs_json': '["material_interaction.py", "engines/winding_thermal.py", "solenoid_lifetime.py"]',
  'missing_evidence_json': '["Current TDS 2026 v4.2: Tg 53 C; old 2019 sheet: 35 C; bind actual '
                           'formulation/version", "Bulk tensile strength is not PLA/brass adhesive strength", "65 C '
                           'oven cure exceeds the recorded PLA HDT screening datum; model process or validate '
                           'room-temperature cure"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 4,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'},
 {'name': 'solenoid-viab-3spool-brass-codex-review:mount-load-path',
  'subject_ref': 'solenoid-viab-3spool-brass-codex-review',
  'role': 'mount load path',
  'part_refs_json': '["mount-adapter", "mount-fasteners", "housing"]',
  'classification_json': '{"candidate_families": ["aluminium alloy", "steel", "qualified polymer"], '
                         '"magnetic_effect": "steel may alter return path; conductive plates may add eddy loss", '
                         '"material": "not selected"}',
  'required_properties_json': '["yieldStrength(temper,T)", "youngsModulus", "fatigueCurve", "bearingStrength", '
                              '"threadStrippingStrength", "frictionPair", "thermalExpansion", "corrosionPair"]',
  'demand_derivation': 'Axial reaction + end-stop impact + side load + eccentric moment; bolt group '
                       'tension/shear/preload, adapter bending and housing local stress',
  'success_criterion': 'All load cases within qualified capacities; no slip, loosening, housing crushing or blocked '
                       'plunger motion',
  'engine_refs_json': '["mech/custom/joint_interface.py", "engines/fem_axisym_elasticity.py", '
                      '"solenoid_lifetime.py"]',
  'missing_evidence_json': '["Loads, safety factor policy and actual attachment absent", "Housing wall ~0.254 mm: no '
                           'unverified clamp or tapped hole assumption", "Needs 3-D plate/bolt model for '
                           'non-axisymmetric loads"]',
  'status': 'unknown',
  'tolerance_bounds_json': '',
  'uncertainty_bounds_json': '',
  'material_condition': '',
  'order': 5,
  'source': 'Codex part-success requirements 2026-12-09 (collab/solenoid-mount-study/part-requirements.json; '
            'geometry viab-3spool-brass-codex-review)',
  'is_prior': True,
  'provenance_id': 'mech-part-requirements-1'}]

SEED_PART_REQUIREMENT_ANALYSES = [dict(
    name='mech-part-requirements', domain='mech', callable_ref='mech.custom.part_requirements:part_requirements',
    params_json=json.dumps({'subject': 'design or study name (blank = all)'}), enabled=True, is_prior=True,
    description='Part success requirements with their checked results; a pass needs bounded demand and allowable '
                'and established evidence applicability', provenance_id='mech-part-requirements-1')]
_graph = gb.solution('mech-run-part-requirements',
                     gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                     gb.node('Call', 'AnalysisCall', {'analysis': 'mech-part-requirements',
                                                      'params': {'subject': gb.var_src('subject')},
                                                      'resultVariable': 'result'}, outs=[['Return']]),
                     gb.ret('Return', 'result'))
SEED_PART_REQUIREMENT_SOLUTIONS = [dict(
    name='mech-run-part-requirements', function_name='mech_run_part_requirements', target_runtime='python_backend',
    definition=json.dumps(_graph), category='',
    contract_json=json.dumps({'description': 'Part success requirements and checks (read-only)',
                              'inputs': [{'name': 'subject', 'required': False, 'description': 'design or study'}],
                              'returns': [{'name': 'result', 'description': 'requirements, checks, rules'}],
                              'executionRights': 'invoker'}))]
for _r in SEED_PART_REQUIREMENT_ANALYSES:
    _r['_converge'] = ('callable_ref', 'params_json', 'description')
for _r in SEED_PART_REQUIREMENT_SOLUTIONS:
    _r['_converge'] = ('definition', 'contract_json')


def part_requirement_seed_pairs():
    from mech.objects.part_requirement.MechPartRequirement import MechPartRequirement
    from mech.objects.part_requirement.MechPartRequirementResult import MechPartRequirementResult
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechPartRequirement', MechPartRequirement, SEED_MECH_PART_REQUIREMENTS),
            ('MechPartRequirementResult', MechPartRequirementResult, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_PART_REQUIREMENT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_PART_REQUIREMENT_SOLUTIONS)]

