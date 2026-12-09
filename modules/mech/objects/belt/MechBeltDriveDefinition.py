"""An adjustable two-pulley drive referencing the existing parts catalogue."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBeltDriveDefinition(treeObject):
    """A design definition, never a qualification or a simulation result.

    Existing MechAssembly/MechPartInstance rows own bearings, materials and
    manufacturing choices. MotorDesignDefinition owns motor topology. Keep
    references here rather than duplicating those objects. Unknown dimensions
    remain None and the geometry operation refuses until they are supplied.
    """

    @treeObjectInit
    def __init__(self, name='', revision='', driver='', driven='', belt='',
                 center_min_m=None, center_max_m=None, installation_relief_m=None,
                 driver_shaft_diameter_m=None, driven_shaft_diameter_m=None,
                 assembly_ref='', motor_design_ref='', load_case_ref='',
                 evidence_json='{}', provenance_id='', notes='', manager=None):
        self.name = name
        self.revision = revision
        self.driver = driver
        self.driven = driven
        self.belt = belt
        self.center_min_m = center_min_m
        self.center_max_m = center_max_m
        self.installation_relief_m = installation_relief_m
        self.driver_shaft_diameter_m = driver_shaft_diameter_m
        self.driven_shaft_diameter_m = driven_shaft_diameter_m
        self.assembly_ref = assembly_ref
        self.motor_design_ref = motor_design_ref
        self.load_case_ref = load_case_ref
        # Conditions, method, source revision and evidence status; no defaults
        # imply measurements or component ratings.
        self.evidence_json = evidence_json
        self.provenance_id = provenance_id
        self.notes = notes
