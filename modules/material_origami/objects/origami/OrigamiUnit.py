"""
@module material_origami.objects.origami.OrigamiUnit

Row class OrigamiUnit of the material_origami module (arc mor-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiUnit(treeObject):
    """What it is:
    ONE REUSABLE FOLDED BUILDING BLOCK: its sheets (OrigamiSheet rows, whose OrigamiFoldLine rows are its folds), the
    fold order, its named ports (joint sites) and what it is for: structure, a damper or a crush fuse."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', role: str = 'structure', sheet_refs_json: str = '[]',
                 fold_sequence_json: str = '[]', ports_json: str = '[]', envelope_json: str = '{}',
                 mass_g: float = 0.0, is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'unit:<kebab>'
        self.display_name = display_name
        self.role = role  #: UNIT_ROLES
        self.sheet_refs_json = sheet_refs_json  #: OrigamiSheet names
        self.fold_sequence_json = fold_sequence_json  #: ordered OrigamiFoldLine names (+ jig strategy per fold)
        self.ports_json = ports_json  #: [{'name', 'kind': edge/face/hole, 'frame', 'joint_types': [...]}]
        self.envelope_json = envelope_json  #: folded bounding box, mm
        self.mass_g = mass_g
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
