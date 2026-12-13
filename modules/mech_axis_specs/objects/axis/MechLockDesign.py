"""
@module mech_axis_specs.objects.axis.MechLockDesign

Row class MechLockDesign of the mech_axis_specs module (arc mas-7), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLockDesign(treeObject):
    """What it is:
    ONE CONCRETE LOCK FOR ONE MOTION SPEC: a MechLockKind with its geometry (geometry_json, the kind's keys, mm),
    the material of the part that carries the load (material_ref: pin, pawl, screw) and of its seat (seat_material_ref:
    the plate the pin sits in, the ratchet, the nut) as MechMaterialOption names. The hold load comes from the spec
    (the largest m g sin(incline) + process force over its ranges) unless hold_load_N is given (> 0).
    spring_engaged: a spring engages it and power releases it (D-mas-10; required unless the kind holds by itself).
    mas-lock-check writes status (the worst of its checks: fails / unknown / derived-ok / proven) and result_json
    (every check with its margin, the drop a fail-safe catch must absorb, the gaps, the proof test)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind_ref: str = '', spec_ref: str = '',
                 hold_load_N: float = -1.0, geometry_json: str = '{}', material_ref: str = '',
                 seat_material_ref: str = '', spring_engaged: bool = True, safety_factor: float = 2.0,
                 status: str = 'unchecked', result_json: str = '{}', proof_ref: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.kind_ref = kind_ref
        self.spec_ref = spec_ref
        self.hold_load_N = hold_load_N
        self.geometry_json = geometry_json
        self.material_ref = material_ref
        self.seat_material_ref = seat_material_ref
        self.spring_engaged = spring_engaged
        self.safety_factor = safety_factor
        self.status = status
        self.result_json = result_json
        self.proof_ref = proof_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
