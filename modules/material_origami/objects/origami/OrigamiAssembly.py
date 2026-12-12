"""
@module material_origami.objects.origami.OrigamiAssembly

Row class OrigamiAssembly of the material_origami module (arc mor-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiAssembly(treeObject):
    """What it is:
    ONE GRAPH OF JOINED UNITS: nodes are OrigamiUnit instances (plus 'datum' for the grid / frame), edges are
    OrigamiJointInstance rows. Carries the D-msj-4 self-location data (datum kind, allowed error, closure member) and
    the service environment the wood-at-metal hard limits are checked against. 0 = not stated."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', units_json: str = '[]', datum_kind: str = 'grid',
                 grid_ref: str = '', allowed_error_mm: float = 0.0, closure_unit: str = '',
                 intended_mobility: int = 0, wood_mc_max_pct: float = 0.0, max_temp_C: float = 0.0,
                 environment_class: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'asm:<kebab>'
        self.display_name = display_name
        self.units_json = units_json  #: [{'id': instance id, 'unit_ref': OrigamiUnit name, 'pose': ..., 'cell': ...}]
        self.datum_kind = datum_kind  #: DATUM_KINDS
        self.grid_ref = grid_ref  #: the jig_generation placement plate, when datum_kind = grid
        self.allowed_error_mm = allowed_error_mm  #: position error the assembly may accumulate
        self.closure_unit = closure_unit  #: the unit instance cut / fitted last to close loops (D-msj-4)
        self.intended_mobility = intended_mobility  #: DOF the assembly is meant to keep (0 = a rigid structure)
        self.wood_mc_max_pct = wood_mc_max_pct  #: highest wood moisture content in service
        self.max_temp_C = max_temp_C  #: highest wood surface temperature in service, incl. self-heating
        self.environment_class = environment_class
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
