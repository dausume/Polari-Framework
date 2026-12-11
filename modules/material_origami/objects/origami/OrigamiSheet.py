"""
@module material_origami.objects.origami.OrigamiSheet

Row class OrigamiSheet of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiSheet(treeObject):
    """What it is: ONE FLAT BLANK to be cut and folded: its material (alloy family + temper), thickness, grain
    direction, outline (a MathShape row) and the cut routes that can make it. `fold_json` holds the blank's crease
    pattern as a FOLD v1.2 frame (MIT spec, edemaine/fold), with Polari keys under the `polari:` namespace; its fold
    lines are also OrigamiFoldLine rows, which the checks read."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', sheet_kind: str = 'metal', material_key: str = '',
                 material_ref: str = '', temper: str = '', thickness_mm: float = 0.0, grain_dir_json: str = '[]',
                 outline_shape_ref: str = '', cut_route_refs_json: str = '[]', fold_json: str = '{}',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.sheet_kind = sheet_kind            #: SHEET_KINDS
        self.material_key = material_key
        self.material_ref = material_ref
        self.temper = temper
        self.thickness_mm = thickness_mm
        self.grain_dir_json = grain_dir_json    #: unit vector in the sheet frame ([] = not stated)
        self.outline_shape_ref = outline_shape_ref
        self.cut_route_refs_json = cut_route_refs_json  #: ManufacturingCapability names (laser / CNC / shear)
        self.fold_json = fold_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
