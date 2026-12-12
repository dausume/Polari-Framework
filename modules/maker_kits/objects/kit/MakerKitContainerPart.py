"""
@module maker_kits.objects.kit.MakerKitContainerPart

Row class MakerKitContainerPart of the maker_kits module (arc kit-1c), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MakerKitContainerPart(treeObject):
    """What it is:
    ONE PIECE OF A KIT'S CONTAINER - the box, its Gridfinity baseplate or one bin - with what it needs so it can be
    handled and identified (Dustin 2026-12-12: "our kits need to be able to handled by both human and robotic hands, so
    they may need specialized lids or lips and each container needs labeled by it's initial 3d printing process and/or
    engraved if it was instead made using plywood").
    made_by and material come from the piece's own route and material (the bill of materials of the box, the bin and
    baseplate variants); label_method follows from them: printed-in (the label text is part of the same print) or
    laser-engraved (plywood / wood); anything else is a gap. label_text says what the piece holds and how it was made.
    human_grip / robot_grip / lid_or_lip name the feature that does the job, or '' while none is designed (a named gap,
    never assumed); handling_status is 'complete' only when all three are designed."""

    @treeObjectInit
    def __init__(self, name: str = '', kit_ref: str = '', piece_kind: str = '', piece_ref: str = '',
                 made_by: str = '', material: str = '', label_method: str = '', label_text: str = '',
                 human_grip: str = '', robot_grip: str = '', lid_or_lip: str = '', access_mode: str = '',
                 grip_options_json: str = '[]', handling_status: str = '',
                 gaps_json: str = '[]', is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: '<kit>@r<revision>|<piece>'
        self.kit_ref = kit_ref  #: MakerKit.current_ref
        self.piece_kind = piece_kind  #: box | baseplate | bin
        self.piece_ref = piece_ref  #: ShelvingDesign / ShelvingGridLayout / ShelvingBinPlacement row
        self.made_by = made_by  #: print | plywood | ... (from the piece's route and material)
        self.material = material
        self.label_method = label_method  #: LABEL_METHODS, or '' (a gap)
        self.label_text = label_text
        self.human_grip = human_grip  #: the feature, or '' while none is designed
        self.robot_grip = robot_grip
        self.lid_or_lip = lid_or_lip
        self.access_mode = access_mode  #: ACCESS_MODES (D-kit-9)
        self.grip_options_json = grip_options_json  #: KitGripOption names chosen for its access mode
        self.handling_status = handling_status  #: complete | features missing
        self.gaps_json = gaps_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
