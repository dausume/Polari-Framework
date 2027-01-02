"""
@module mech.mech_motion_seed

mxc-4 seeds: the mfx-3 drawer cassette's load cases, motion cases, the
one SimulationDefinition every polari motion run rides, and the legacy
wooden-runner contact the comparison variant names. Names follow the
mxc-2 naming contract: assembly `mfx-3-drawer-cassette`, joint
`mfx-3-slide` (slider, 0–250 mm, dof ['tz']), instances `drawer-box`,
`slide-left`, `slide-right`.

Hand-checkable numbers (mech_motion_selftest pins them):
  box 1.2 kg + 8 bins × 0.180 kg = 2.64 kg → W = 25.89 N
  bins on a 4 × 2 grid of 42 mm cells behind the front edge:
    x = −21, −63, −105, −147 mm (two bins each, y = ±21)
  moment about the front edge at full extension (250 mm):
    box: 11.768 N × 0.125 m = 1.471 N·m
    bins: 3.532 N × (0.229 + 0.187 + 0.145 + 0.103) = 2.345 N·m  → 3.816 N·m

Every μ and rating is a KNOB (basis says so) until a measured run lands.

@consumers polariServer (seed_pairs), mech.mech_motion_selftest
"""
import json

from mech.mech_motion_basis import MOTION_SIM_DEF

PROV = 'mxc-4'
ASSEMBLY = 'mfx-3-drawer-cassette'
JOINT = 'mfx-3-slide'
LEGACY_CONTACT = 'mfx-3-wooden-runner'

BOX_MASS_KG = 1.2
BIN_MASS_KG = 0.180
CELL_MM = 42.0
DRAWER_DEPTH_MM = 300.0

#: Knobs the drawer runs read (motion_runs.DEFAULT_KNOBS overridden here).
MOTION_KNOBS = {
    'hand_effort_n': 20.0,
    'detent_hold_n': 2.0,
    'smooth_jerk_m_s3': 500.0,
    'detent': {'force': 3.0, 'width': 4.0,
               'basis': 'knob — typical ball-slide self-close detent, unmeasured'},
    'drawer_depth_mm': DRAWER_DEPTH_MM,
}

#: Friction knobs by running gear (plan §4: ball slide 0.01–0.03,
#: wood-on-wood 0.25–0.5; all knobs until measured).
BALL_SLIDE_MU = {'static': 0.03, 'kinetic': 0.02, 'basis': 'knob — steel ball slide, plan §4 band 0.01–0.03'}
WOOD_RUNNER_MU = {'static': 0.50, 'kinetic': 0.35, 'basis': 'knob — wood-on-wood, plan §4 band 0.25–0.5'}


def _bins():
    out = []
    n = 0
    for col in range(4):
        for row in (-1, 1):
            n += 1
            out.append({
                'instance': f'bin-{n}', 'kind': 'mass', 'value': BIN_MASS_KG,
                'point_json': {'x_mm': -(CELL_MM / 2 + col * CELL_MM), 'y_mm': row * CELL_MM / 2, 'z_mm': 20.0},
                'basis': 'knob — 180 g contents per Gridfinity bin, cell centre',
            })
    return out


_BOX = {'instance': 'drawer-box', 'kind': 'mass', 'value': BOX_MASS_KG,
        'point_json': {'x_mm': -125.0, 'y_mm': 0.0, 'z_mm': 10.0},
        'basis': 'knob — printed box + front + baseplate, COM mid-depth'}

# CX-035 shell-only derivation; _BOX includes front and baseplate and stays a knob.
SHELL_VOLUME_MM3 = 90.0 * 45.0 * 300.0 - 84.0 * 42.0 * 294.0
SHELL_DENSITY_KG_M3 = 1240.0  # MechMaterialOption:pla, textbook-prior
SHELL_MASS_KG = SHELL_VOLUME_MM3 * SHELL_DENSITY_KG_M3 / 1e9
SHELL_CENTROID_HEIGHT_MM = (90*45*300*22.5 - 84*42*294*24.0) / SHELL_VOLUME_MM3
SHELL_REFERENCE = 'custom/reference/mfx-3/REFERENCE.json'
SHELL_REFERENCE_SHA256 = 'd95780bf8caafeb3de35b22289fb1a06b3787169258a664d49cec3abd9229b31'
_SHELL = {'instance': 'drawer-box', 'kind': 'mass', 'value': SHELL_MASS_KG,
          'point_json': {'x_mm': -150.0, 'y_mm': 0.0, 'z_mm': SHELL_CENTROID_HEIGHT_MM},
          'basis': 'derived', 'source_reference': SHELL_REFERENCE,
          'source_sha256': SHELL_REFERENCE_SHA256,
          'derivation': {'volume_mm3': SHELL_VOLUME_MM3, 'density_kg_m3': SHELL_DENSITY_KG_M3,
                         'material_ref': 'MechMaterialOption:pla', 'density_basis': 'textbook-prior',
                         'formula': '(90*45*300 - 84*42*294) * 1240 / 1e9',
                         'scope': '3-mm open-top PLA shell only; load frame x outward from front, y across width, z vertical'}}

SEED_MECH_LOAD_CASES = [
    {
        'name': 'mfx-3-shell-derived', 'assembly_ref': ASSEMBLY,
        'loads_json': json.dumps([_SHELL]), 'resultant_json': '{}',
        'notes': 'CX-035 derived native shell mass only; excludes front, plate, slides and bins; does not replace aggregate cases',
    },
    {
        'name': 'mfx-3-empty', 'assembly_ref': ASSEMBLY,
        'loads_json': json.dumps([_BOX]), 'resultant_json': '{}',
        'notes': 'the drawer box alone (unloaded case)',
    },
    {
        'name': 'mfx-3-8-bins', 'assembly_ref': ASSEMBLY,
        'loads_json': json.dumps([_BOX] + _bins()), 'resultant_json': '{}',
        'notes': '8 Gridfinity bins × 180 g on a 4 × 2 grid behind the front edge + the box',
    },
]

_CHECKS_PULL = [
    {'name': 'opens fully', 'criterion': 'q_max ≥ length_max', 'knob': None},
    {'name': 'smooth', 'criterion': 'peak jerk < knob', 'knob': 500.0},
    {'name': 'no bind', 'criterion': 'side force < slide dynamic rating', 'knob': None},
    {'name': 'hand effort', 'criterion': 'minimum pull to open fully within duration < knob', 'knob': 20.0},
    {'name': 'stays closed', 'criterion': 'detent force > knob', 'knob': 2.0},
]

SEED_MECH_MOTION_CASES = [
    {
        'name': 'open-position-100t', 'assembly_ref': ASSEMBLY, 'joint_ref': JOINT,
        'drive': 'position', 'formula': '100*time', 'force_n': -1.0, 'torque_nm': -1.0,
        'duration_s': 1.5, 'step_s': 0.1,
        'checks_json': json.dumps([
            {'name': 'hand effort', 'criterion': 'force to follow the formula < knob', 'knob': 20.0},
            {'name': 'no bind', 'criterion': 'side force < slide dynamic rating', 'knob': None},
        ]),
        'contact_ref': '', 'running_gear': 'slide',
        'notes': 'the FreeCAD Motion probe (custom/reference/mfx0_motion_econ.csv): 100 mm/s for 1.5 s, 0.1 s frames',
    },
    {
        'name': 'open-pull-5n', 'assembly_ref': ASSEMBLY, 'joint_ref': JOINT,
        'drive': 'force', 'formula': '', 'force_n': 5.0, 'torque_nm': -1.0,
        'duration_s': 1.5, 'step_s': 0.01, 'checks_json': json.dumps(_CHECKS_PULL),
        'contact_ref': '', 'running_gear': 'slide',
        'notes': 'unloaded drawer, 5 N constant pull on the ball slides',
    },
    {
        'name': 'open-pull-loaded', 'assembly_ref': ASSEMBLY, 'joint_ref': JOINT,
        'drive': 'force', 'formula': '', 'force_n': 20.0, 'torque_nm': -1.0,
        'duration_s': 1.5, 'step_s': 0.01, 'checks_json': json.dumps(_CHECKS_PULL),
        'contact_ref': '', 'running_gear': 'slide',
        'notes': 'loaded drawer (mfx-3-8-bins) at the 20 N hand-effort knob; the report states the minimum pull',
    },
    {
        'name': 'legacy-wooden-runner', 'assembly_ref': ASSEMBLY, 'joint_ref': JOINT,
        'drive': 'force', 'formula': '', 'force_n': 20.0, 'torque_nm': -1.0,
        'duration_s': 1.5, 'step_s': 0.01, 'checks_json': json.dumps(_CHECKS_PULL),
        'contact_ref': LEGACY_CONTACT, 'running_gear': 'runner',
        'notes': ('no slide: the box rides fixed wooden runners (μ 0.35 contact); the cantilever moment '
                  'becomes a couple at the cabinet edge, so friction grows with extension'),
    },
]

#: The one MechContact this slice adds (kind sliding, the wood-on-wood μ)
#: — the legacy variant's contact. The ball-slide contacts come from the
#: mxc-2 assembly seed.
SEED_MECH_MOTION_CONTACTS = [
    {
        'name': LEGACY_CONTACT, 'assembly_ref': ASSEMBLY,
        'kind': 'sliding', 'instance_a': 'drawer-box', 'instance_b': 'cabinet',
        'mu_json': json.dumps(WOOD_RUNNER_MU),
        'notes': 'legacy variant: wooden runner, no slide (D-mxc-5)',
    },
]

#: The SimulationDefinition every polari motion run is a SimulationRun of.
SEED_MECH_SIM_DEFINITIONS = [
    {
        'name': MOTION_SIM_DEF,
        'description': ('mech 1-DOF rigid-body motion (linear or rotary): M·q̈ = F_drive − F_friction − c·q̇ '
                        '− F_detent − F_load. Steps are landed by mech.custom.motion_engine (Python), not by '
                        'the no-code step runner; this row names the class the series reader walks.'),
        'intent': 'validate',
        'participating_sim_state_classes_json': json.dumps(['MechMotionSimState']),
        'time_step_seconds': 0.01, 'duration_seconds': 1.5, 'recording_interval_steps': 1,
        'initial_conditions_overrides_json': '{}',
        'parameters_json': json.dumps({'g': 9.80665}),
        'termination_predicate': '', 'time_unit': 'second',
    },
]

#: Runs are never seeded — they are made by motion_runs.run_polari.
SEED_MECH_MOTION_RUNS = []


# ---------------------------------------------------------------
# the mfx-3 fixture itself (plan §4 mxc-4: one drawer cassette — 2 slides,
# drawer box, front, handle, a 2×3 baseplate inside). Catalogue variants
# from mxc-1; the drawer box / front / handle are GENERATED parts (mxc-5)
# and carry no variant yet. Ground = the cabinet frame member.
# ---------------------------------------------------------------

def _j(o):
    return json.dumps(o)


def _inst(name, variant, origin, role='body', notes=''):
    return {'name': name, 'assembly_ref': ASSEMBLY, 'variant_ref': variant,
            'component_ref': f'pc-mech-{variant or name}',
            'placement_json': _j({'origin': list(origin), 'rotation': [1, 0, 0, 0],
                                  'placement_basis': 'given'}),
            'material_option_ref': '', 'quantity_role': role, 'quantity': 1,
            'notes': notes, 'is_prior': True, 'provenance_id': PROV}


SEED_MECH_MOTION_ASSEMBLIES = [
    {'name': ASSEMBLY, 'display_name': 'mfx-3: drawer cassette (2 slides, box, 2x3 baseplate)',
     'kind': 'drawer_cassette', 'system_ref': '', 'node_ref': 'node-mfx-3',
     'ground_instance': 'cabinet',
     'parameters_json': _j({'drawer_load_n': 25.89, 'extension_mm': 250, 'n_slides': 2,
                            'grid_x': 3, 'grid_y': 2, 'depth_mm': DRAWER_DEPTH_MM}),
     'generator': '', 'generator_version': '',
     'notes': 'the mxc-4 fixture: the drawer rides ONE slider joint (dof tz, 0-250 mm) on the '
              'left slide; the right slide is fixed to the cabinet (one rigid group with it) and '
              'touches the drawer through a contact row only. DOF count: mobility 1 (the slider), '
              'drawer-box + baseplate one rigid group. drawer_load_n = box + 8 bins.',
     'provenance': 'MECH_FREECAD_INTERCHANGE_PLAN §4 mxc-4', 'is_prior': True, 'provenance_id': PROV},
]

SEED_MECH_MOTION_INSTANCES = [
    _inst('cabinet', 'extrusion-2040-L300', (0, 0, 0), role='frame',
          notes='stand-in cabinet side member (a 2040 profile); the full cabinet comes with the mxc-5 generator'),
    _inst('slide-left', 'drawer-slide-L300', (0, -45, 0)),
    _inst('slide-right', 'drawer-slide-L300', (0, 45, 0)),
    _inst('drawer-box', '', (0, 0, 0),
          notes='GENERATED part (mxc-5 drawer box, 3 mm PLA or 6 mm plywood bottom) — no catalogue variant'),
    _inst('baseplate', 'gridfinity-baseplate-2x2', (0, 0, 5),
          notes='2x2 stand-in until the catalogue carries a 3x2 baseplate variant'),
]

SEED_MECH_MOTION_JOINTS = [
    {'name': 'mfx-3-slide-left-mount', 'assembly_ref': ASSEMBLY, 'kind': 'fixed',
     'instance_a': 'cabinet', 'feature_a': 'extrusion-2040-L300:slot:+y:0',
     'instance_b': 'slide-left', 'feature_b': '',
     'interface_ref': 'if-mfx-3-slide-left-mount', 'dof_json': '[]',
     'limits_json': '{"positions": 4}',
     'ratio': 0.0, 'preload_json': '{}', 'fastener_refs_json': '[]', 'valid': True,
     'invalid_reason': '', 'notes': 'slide screwed to the cabinet through drawer-slide-L300:holes:cabinet '
     'with 4 x M4 T-nuts in the slot (positions: 4 -> a full fix); the fasteners are not instanced here '
     'and the slide face has no extrusion-face counterpart in the catalogue, so feature_b is HONESTLY '
     'empty rather than a slot<->face pair that cannot match',
     'is_prior': True, 'provenance_id': PROV},
    {'name': 'mfx-3-slide-right-mount', 'assembly_ref': ASSEMBLY, 'kind': 'fixed',
     'instance_a': 'cabinet', 'feature_a': 'extrusion-2040-L300:slot:-y:0',
     'instance_b': 'slide-right', 'feature_b': '',
     'interface_ref': 'if-mfx-3-slide-right-mount', 'dof_json': '[]',
     'limits_json': '{"positions": 4}',
     'ratio': 0.0, 'preload_json': '{}', 'fastener_refs_json': '[]', 'valid': True,
     'invalid_reason': '', 'notes': 'as left', 'is_prior': True, 'provenance_id': PROV},
    {'name': JOINT, 'assembly_ref': ASSEMBLY, 'kind': 'slider',
     'instance_a': 'slide-left', 'feature_a': 'drawer-slide-L300:drawer',
     'instance_b': 'drawer-box', 'feature_b': '',
     'interface_ref': f'if-{JOINT}', 'dof_json': _j(['tz']),
     'limits_json': _j({'length_min': 0, 'length_max': 250}),
     'ratio': 0.0, 'preload_json': '{}', 'fastener_refs_json': '[]', 'valid': True,
     'invalid_reason': '', 'notes': 'the drawer travel: 250 mm open on a 300 mm full-extension slide '
     '(the plan\'s acceptance distance); FreeCAD Motion does NOT honour length_max — Polari\'s hard stop does',
     'is_prior': True, 'provenance_id': PROV},
    {'name': 'mfx-3-baseplate-seat', 'assembly_ref': ASSEMBLY, 'kind': 'fixed',
     'instance_a': 'drawer-box', 'feature_a': '',
     'instance_b': 'baseplate', 'feature_b': 'gridfinity-baseplate-2x2:cell:0,0',
     'interface_ref': 'if-mfx-3-baseplate-seat', 'dof_json': '[]', 'limits_json': '{}',
     'ratio': 0.0, 'preload_json': '{}', 'fastener_refs_json': '[]', 'valid': True,
     'invalid_reason': '', 'notes': 'baseplate screwed into the drawer bottom (M3 counterbores)',
     'is_prior': True, 'provenance_id': PROV},
]

#: The ball-slide contacts (one per slide) — the loaded/unloaded runs read these.
SEED_MECH_MOTION_CONTACTS = [
    {'name': 'mfx-3-slide-left-contact', 'assembly_ref': ASSEMBLY, 'kind': 'sliding',
     'instance_a': 'drawer-box', 'instance_b': 'slide-left', 'mu_json': json.dumps(BALL_SLIDE_MU),
     'normal_axis_json': '[0, 0, 1]', 'notes': 'ball-bearing slide, rolling contact modelled as low-μ sliding',
     'is_prior': True, 'provenance_id': PROV},
    {'name': 'mfx-3-slide-right-contact', 'assembly_ref': ASSEMBLY, 'kind': 'sliding',
     'instance_a': 'drawer-box', 'instance_b': 'slide-right', 'mu_json': json.dumps(BALL_SLIDE_MU),
     'normal_axis_json': '[0, 0, 1]', 'notes': 'as left', 'is_prior': True, 'provenance_id': PROV},
] + [dict(c, normal_axis_json='[0, 0, 1]', is_prior=True, provenance_id=PROV)
     for c in SEED_MECH_MOTION_CONTACTS]


def seed_mech_motion(manager):
    """All mxc-4 rows through the upsert path: the fixture (assembly,
    instances, joints, contacts), then the cases and the SimulationDefinition.
    Runs are never seeded."""
    from moduleService.seed_upsert import upsert_seed_pairs
    from mech.mech_assembly_basis import (
        MechAssembly, MechContact, MechJoint, MechPartInstance,
    )
    from mech.mech_motion_basis import MechLoadCase, MechMotionCase
    pairs = [
        ('MechAssembly', MechAssembly, SEED_MECH_MOTION_ASSEMBLIES),
        ('MechPartInstance', MechPartInstance, SEED_MECH_MOTION_INSTANCES),
        ('MechJoint', MechJoint, SEED_MECH_MOTION_JOINTS),
        ('MechContact', MechContact, SEED_MECH_MOTION_CONTACTS),
        ('MechLoadCase', MechLoadCase, SEED_MECH_LOAD_CASES),
        ('MechMotionCase', MechMotionCase, SEED_MECH_MOTION_CASES),
    ]
    try:
        from simulations.simulation_definition import SimulationDefinition
        pairs.append(('SimulationDefinition', SimulationDefinition, SEED_MECH_SIM_DEFINITIONS))
    except ImportError:
        print('[MechMotionSeed] core simulations not importable — SimulationDefinition not seeded', flush=True)
    return upsert_seed_pairs(manager, composition_seed_pairs() + pairs, tag='MechMotionSeed')


def composition_seed_pairs():
    """Composition splice for all fixtures, shared by direct and manifest seeds.

    Derive BOM members from instance quantities; joint_interface remains the
    sole writer of InterfaceDefinition semantics. Generated bodies keep an
    empty shape_ref until a generator exists.
    """
    from mech.mech_assembly_seed import (
        _components, _nodes, SEED_MECH_ASSEMBLIES, SEED_MECH_PART_INSTANCES,
        SEED_MECH_JOINTS,
    )
    from mech.mech_catalog_seed import SEED_FEATURES
    from mech.custom.joint_interface import interface_spec
    from composition.component_basis import PartComponentDefinition
    from composition.node_basis import CompositionNode
    from composition.interface_basis import InterfaceDefinition
    assemblies = SEED_MECH_ASSEMBLIES + SEED_MECH_MOTION_ASSEMBLIES
    instances = SEED_MECH_PART_INSTANCES + SEED_MECH_MOTION_INSTANCES
    joints = SEED_MECH_JOINTS + SEED_MECH_MOTION_JOINTS
    features = {f['name']: f for f in SEED_FEATURES}
    by_assembly = {a['name']: a for a in assemblies}
    interfaces = [interface_spec(j, by_assembly[j['assembly_ref']],
                                {i['name']: i for i in instances
                                 if i['assembly_ref'] == j['assembly_ref']}, features)
                  for j in joints]
    return [
        ('PartComponentDefinition', PartComponentDefinition, _components(instances)),
        ('CompositionNode', CompositionNode, _nodes(assemblies, instances)),
        ('InterfaceDefinition', InterfaceDefinition, interfaces),
    ]


#: polari-app.json `seedPairs` target (mxc-1/2/4 together, in dependency order).
def mech_seed_pairs():
    from mech.mech_assembly_basis import MechAssembly, MechContact, MechJoint, MechPartInstance
    from mech.mech_assembly_seed import (
        SEED_MECH_ASSEMBLIES, SEED_MECH_CONTACTS, SEED_MECH_JOINTS, SEED_MECH_PART_INSTANCES,
    )
    from mech.mech_catalog_basis import DimensionSource, MechFeature, MechPartFamily, MechPartVariant
    from mech.mech_catalog_seed import (
        SEED_DIMENSION_SOURCES, SEED_FEATURES, SEED_PART_FAMILIES, SEED_PART_VARIANTS,
    )
    from mech.mech_material_basis import MechMaterialOption, MechMaterialPreference
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS, SEED_MECH_MATERIAL_PREFERENCES
    from mech.mech_motion_basis import MechLoadCase, MechMotionCase, MechMotionRun, MechMotionSimState, MechMotionVector
    from mech.mech_analysis_seed import mech_analysis_seed_pairs
    from mech.mech_visualization_seed import visualization_seed_pairs
    from mech.mech_bench_seed import bench_seed_pairs
    from mech.mech_library_seed import library_seed_pairs
    from mech.mech_extrusion_seed import extrusion_seed_pairs
    from mech.custom.material_core import core_seed_pairs  # mat-2: mech's materials in the one core model
    from mech.custom.material_appearance import appearance_seed_pairs as material_appearance_seed_pairs  # mat-3: finishes
    from mech.custom.material_printing_more import printing_more_seed_pairs  # mat-4: nylon / tpu / pha fdm-print
    from mech.mech_material_model_seed import material_model_seed_pairs  # mat-9: coverage solutions
    from mech.mech_capability_seed import capability_seed_pairs  # dma-3: capability rows (no machine seeds)
    from mech.mech_part_source_seed import corner_cube_rows, part_source_seed_pairs  # dma-1/dma-2
    from mech.mech_route_seed import route_seed_pairs  # dma-4/dma-5: route extension class (no rows) + analyses
    from mech.mech_reactions_seed import reactions_seed_pairs  # cft-4: joint reactions analysis (no rows)
    from mech.mech_joint_fastening_seed import joint_fastening_seed_pairs  # cft-2: fastening analysis (no rows)
    from mech.mech_access_seed import access_seed_pairs  # dma-6: access classes (no rows) + profile feasibility
    from mech.mech_furniture_seed import furniture_seed_pairs  # pfp-1b: parametric assembly analysis (no rows)
    from mech.mech_lattice_rules_seed import lattice_rules_seed_pairs  # pfp-1: printed-lattice rules (no rows)
    from mech.mech_belt_seed import belt_seed_pairs
    from mech.mech_beam_split_seed import beam_split_seed_pairs  # agg-0: beam split -> aggregate part (no rows)
    from mech.mech_frame_corner_seed import frame_corner_seed_pairs  # bracket corner: corner comparison (no rows)
    from mech.mech_beam_strategy_seed import beam_strategy_seed_pairs  # beam strategy study: 2 result classes (no rows)
    from mech.mech_shelving_seed import shelving_seed_pairs  # agg-1 / pfp-2 / pfp-3: test shelving analyses (no rows)
    # dma-2: the corner cube rows ride the catalogue's own entries (one entry per class keeps
    # by-class consumers of these pairs whole); feature kinds + the analysis ride part_source_seed_pairs.
    cube_sources, cube_families, cube_variants, cube_features = corner_cube_rows()
    from mech.mech_part_source_seed import corner_cube3_rows  # three-way cube: its own family, after the two-way rows
    for _acc, _rows in zip((cube_sources, cube_families, cube_variants, cube_features), corner_cube3_rows()):
        _acc.extend(_rows)
    from mech.mech_formed_steel_seed import catalogue_rows
    for group, steel in zip((cube_sources, cube_families, cube_variants, cube_features), catalogue_rows()):
        group.extend(steel)
    from mech.mech_fastener_extra_seed import rows as extra_fasteners  # mfe-1: sizes and hardware the Milo V2.0 asks for
    for group, more in zip((cube_sources, cube_families, cube_variants, cube_features), extra_fasteners()):
        group.extend(more)
    from mech.mech_cost_stowage_seed import cost_stowage_seed_pairs  # BOM cost / stowage / floor panel (no rows)
    pairs = [
        ('DimensionSource', DimensionSource, SEED_DIMENSION_SOURCES + cube_sources),
        ('MechPartFamily', MechPartFamily, SEED_PART_FAMILIES + cube_families),
        ('MechPartVariant', MechPartVariant, SEED_PART_VARIANTS + cube_variants),
        ('MechFeature', MechFeature, SEED_FEATURES + cube_features),
        ('MechMaterialOption', MechMaterialOption, SEED_MECH_MATERIAL_OPTIONS),
        ('MechMaterialPreference', MechMaterialPreference, SEED_MECH_MATERIAL_PREFERENCES),
        ('MechAssembly', MechAssembly, SEED_MECH_ASSEMBLIES + SEED_MECH_MOTION_ASSEMBLIES),
        ('MechPartInstance', MechPartInstance, SEED_MECH_PART_INSTANCES + SEED_MECH_MOTION_INSTANCES),
        ('MechJoint', MechJoint, SEED_MECH_JOINTS + SEED_MECH_MOTION_JOINTS),
        ('MechContact', MechContact, SEED_MECH_CONTACTS + SEED_MECH_MOTION_CONTACTS),
        ('MechLoadCase', MechLoadCase, SEED_MECH_LOAD_CASES),
        ('MechMotionCase', MechMotionCase, SEED_MECH_MOTION_CASES),
        ('MechMotionRun', MechMotionRun, []),            # made by run_polari, never seeded
        ('MechMotionSimState', MechMotionSimState, []),
        ('MechMotionVector', MechMotionVector, []),
    ] + composition_seed_pairs() + mech_analysis_seed_pairs() + visualization_seed_pairs() + bench_seed_pairs() + library_seed_pairs() + extrusion_seed_pairs() + core_seed_pairs(SEED_MECH_MATERIAL_OPTIONS) + material_appearance_seed_pairs() + printing_more_seed_pairs() + material_model_seed_pairs() + capability_seed_pairs() + part_source_seed_pairs() + route_seed_pairs() + reactions_seed_pairs() + joint_fastening_seed_pairs() + access_seed_pairs() + furniture_seed_pairs() + lattice_rules_seed_pairs() + beam_split_seed_pairs() + frame_corner_seed_pairs() + beam_strategy_seed_pairs() + shelving_seed_pairs() + belt_seed_pairs()
    # cost / stowage / floor panel: appended to the LAST existing entry of the same class (no new class entry)
    for cname, cls, rows in cost_stowage_seed_pairs():
        i = max(k for k, e in enumerate(pairs) if e[0] == cname)
        pairs[i] = (cname, pairs[i][1], list(pairs[i][2]) + list(rows))
    # Gridfinity in shelf spaces (analyses, 1 DimensionSource, 2 families): appended the same way (no new class entry)
    from mech.mech_gridfinity_seed import gridfinity_seed_pairs
    for cname, cls, rows in gridfinity_seed_pairs():
        i = max(k for k, e in enumerate(pairs) if e[0] == cname)
        pairs[i] = (cname, pairs[i][1], list(pairs[i][2]) + list(rows))
    # part-success requirements (2026-12-10, Codex's contract as rows): new classes get their own entry, the analysis
    # and solution rows are appended to the last existing entry of their class
    from mech.mech_part_requirements_seed import part_requirement_seed_pairs
    for cname, cls, rows in part_requirement_seed_pairs():
        ks = [k for k, e in enumerate(pairs) if e[0] == cname]
        if ks:
            pairs[ks[-1]] = (cname, pairs[ks[-1]][1], list(pairs[ks[-1]][2]) + list(rows))
        else:
            pairs.append((cname, cls, rows))
    # assembly step animation (4 analyses, no rows): appended the same way (no new class entry)
    from mech.mech_animation_seed import animation_seed_pairs
    for cname, cls, rows in animation_seed_pairs():
        i = max(k for k, e in enumerate(pairs) if e[0] == cname)
        pairs[i] = (cname, pairs[i][1], list(pairs[i][2]) + list(rows))
    # assembly steps + step proofs (asi-0/0a/2/2a; 12 analyses, 8 solutions): appended to the existing class entries;
    # MechAssemblyRun is a new row class (seeded empty), so it gets its own entry
    from mech.mech_assembly_steps_seed import assembly_steps_seed_pairs
    for cname, cls, rows in assembly_steps_seed_pairs():
        if any(e[0] == cname for e in pairs):
            i = max(k for k, e in enumerate(pairs) if e[0] == cname)
            pairs[i] = (cname, pairs[i][1], list(pairs[i][2]) + list(rows))
        else:
            pairs.append((cname, cls, list(rows)))
    # arc mgt: mechanical drives / guides / gantry layouts / gantries (+ the SFU ball-screw family, analyses)
    from mech.mech_gantry_seed import gantry_seed_pairs
    from mech.mech_network_seed import network_seed_pairs
    # arc mpm: the simple parts' math models (EquationDefinition + PartArchetypeDefinition rows)
    from mech.mech_physics_equations_seed import mech_part_math_seed_pairs
    # motor casing / mount standards (NEMA is a casing standard, not a motor; 2026-12-08)
    from mech.objects.mech_motor_mount._shared import motor_mount_seed_pairs
    from mech.mech_motor_price_seed import motor_price_seed_pairs   # cited motor prices, every frame (2026-12-08)
    from mech.mech_motor_assembly_seed import motor_assembly_seed_pairs   # a motor on its plate per frame
    # arc msc: assembly schematics, their components / ports / checks / drawings, and /display/assembly-schematics
    from mech.mech_assembly_schematic_seed import assembly_schematic_seed_pairs
    for cname, cls, rows in (gantry_seed_pairs() + network_seed_pairs() + mech_part_math_seed_pairs()
                             + motor_mount_seed_pairs() + motor_price_seed_pairs() + motor_assembly_seed_pairs()
                             + assembly_schematic_seed_pairs()):
        if any(e[0] == cname for e in pairs):
            i = max(k for k, e in enumerate(pairs) if e[0] == cname)
            pairs[i] = (cname, pairs[i][1], list(pairs[i][2]) + list(rows))
        else:
            pairs.append((cname, cls, list(rows)))
    return pairs


class _LazySeedPairs(list):
    def _fill(self):
        if not list.__len__(self):
            self.extend(mech_seed_pairs())

    def __iter__(self):
        self._fill(); return list.__iter__(self)

    def __len__(self):
        self._fill(); return list.__len__(self)


MECH_SEED_PAIRS = _LazySeedPairs()
