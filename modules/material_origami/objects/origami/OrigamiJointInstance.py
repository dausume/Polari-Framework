"""
@module material_origami.objects.origami.OrigamiJointInstance

Row class OrigamiJointInstance of the material_origami module (arc mor-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiJointInstance(treeObject):
    """What it is:
    ONE JOINT IN AN ASSEMBLY: unit instance A (port) to unit instance B (port; 'datum' = the grid / frame) by a
    OrigamiJointType, where it sits on the load path, how it holds (bearing / clamp), its fastener material and
    isolation (wood at metal), and its position error (D-msj-4). 0 / '' = not stated."""

    @treeObjectInit
    def __init__(self, name: str = '', assembly_ref: str = '', unit_a: str = '', port_a: str = '', unit_b: str = '',
                 port_b: str = '', joint_type_ref: str = '', constrained_dof: int = 0, load_path: str = 'primary',
                 attachment: str = '', fastener_material: str = '', isolated: bool = False,
                 disc_spring_travel_mm: float = 0.0, error_mm: float = 0.0, params_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.assembly_ref = assembly_ref
        self.unit_a = unit_a  #: unit instance id in the assembly's units_json
        self.port_a = port_a
        self.unit_b = unit_b  #: unit instance id, or 'datum'
        self.port_b = port_b
        self.joint_type_ref = joint_type_ref  #: OrigamiJointType
        self.constrained_dof = constrained_dof  #: 0 = the family default (JOINT_FAMILY_DOF)
        self.load_path = load_path  #: LOAD_PATHS
        self.attachment = attachment  #: ATTACHMENTS
        self.fastener_material = fastener_material  #: '' = none / fold-formed
        self.isolated = isolated  #: electrically isolating layer / washers between wood and aluminium
        self.disc_spring_travel_mm = disc_spring_travel_mm  #: pre-set disc spring travel on a friction clamp
        self.error_mm = error_mm  #: position error this joint adds
        self.params_json = params_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
