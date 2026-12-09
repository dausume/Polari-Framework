"""
@module materialsScience.solenoid_study_part

SolenoidStudyPart: one part of an imported solenoid study (study.json parts[]) on ONE SimulationRun, at rest, in the
study frame (metres, axis +z, solid of revolution about z). Written by materialsScience.solenoid_study_rows.import_study
(never seeded), so the run's SimSpace scenes (solenoid-assembly-3d, solenoid-section-2d) draw the exact geometry that
run solved: the compiler's run filter keeps the parts of the selected run only (simulation_run_ref).
The moving part (the plunger) is drawn from the run's per-step SolenoidActuatorSimState rows instead (plunger_*
fields: z = z_rest + q / 1000), so its part row has moving = True and the static bindings skip it.
Rows are named '<run>--<part id>'. The display payload (display_json) is what the renderers' axisymmetric shapes read:
{axisymmetricDisplay: {r0, r1, length, sweep}, partRef, parentRef, region, role, material}; sweep 1.5 pi = a
quarter cutaway, a DISPLAY operation only (no material is removed from the physics).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SolenoidStudyPart(treeObject):
    """A part of one imported solenoid study run: identity (part_ref, role), material, field region, rest geometry."""

    @treeObjectInit
    def __init__(self, name='', simulation_run_ref='', study_ref='', part_id='', part_ref='', parent_ref='',
                 display_name='', role='', material='', region_id=-1, moving=False, r0_m=0.0, r1_m=0.0, z0_m=0.0,
                 z1_m=0.0, x_m=0.0, y_m=0.0, z_m=0.0, section_x_m=0.0, section_y_m=0.0, color='', display_json='{}',
                 note='', part_type='', shape_ref_2d='', shape_ref_3d='',
                 detail_ref='', manager=None):
        self.name = name
        #: what KIND of part this is (SolenoidPlungerPart, SolenoidSpoolCore, SolenoidSpoolConcentric1,
        #: SolenoidMagnetWire, SolenoidContainment ...): materialsScience.solenoid_study_rows.part_type
        self.part_type = part_type
        #: per-row shape overrides (binding display.shapeRefField): '' = the binding's envelope shape;
        #: 'display:section-polygon' (true r-z section: wires as circles, groove notches) /
        #: 'display:glb-part' (Blender detailed asset) once msci-solenoid-attach-detail has verified the geometry
        self.shape_ref_2d = shape_ref_2d
        self.shape_ref_3d = shape_ref_3d
        #: what the detail came from: geometry bundle path#sha256 (+ asset manifest path#sha256)
        self.detail_ref = detail_ref
        #: the SimulationRun this geometry belongs to (run-scope filter)
        self.simulation_run_ref = simulation_run_ref
        self.study_ref = study_ref
        #: study part id (coil, plunger, return-sleeve, ...) and its stable ref (fixture refs: no stored part rows)
        self.part_id = part_id
        self.part_ref = part_ref
        self.parent_ref = parent_ref
        self.display_name = display_name
        self.role = role
        #: material name as solved (B-H curve or mu_r source in the study)
        self.material = material
        #: field region id in the run's FieldResultSet VTUs (0 = air)
        self.region_id = region_id
        self.moving = moving
        #: rest rectangle in the r-z half plane (m)
        self.r0_m = r0_m
        self.r1_m = r1_m
        self.z0_m = z0_m
        self.z1_m = z1_m
        #: 3-D centre (on the axis) and 2-D section centre (r_mid, z_mid), m
        self.x_m = x_m
        self.y_m = y_m
        self.z_m = z_m
        self.section_x_m = section_x_m
        self.section_y_m = section_y_m
        #: display colour by role (never assigns material)
        self.color = color
        self.display_json = display_json
        self.note = note
