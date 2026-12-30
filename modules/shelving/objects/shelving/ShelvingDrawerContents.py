"""
@module shelving.objects.shelving.ShelvingDrawerContents

Row class ShelvingDrawerContents of the shelving module, one class per file (Dustin 2026-12-30: drawer fronts that show what is in the drawer, made from the
real part; and accountability for what is in every shelf). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingDrawerContents(treeObject):
    """WHAT ONE DRAWER IS THERE TO HOLD, said once. The front of the drawer (picture, name, label code: printed_unit_marks.front_of) and the kit check before an
    assembly (assembly_orchestrator ao_kit) both read it (shelving.custom.drawer_contents), so that label and check cannot say different things. It says what
    SHOULD be in the drawer; what is in it is counted, never read from here."""

    @treeObjectInit
    def __init__(self, name='', use='', unit_ref='', place='', part_name='', label_code='', part_analysis='', part_inputs_json='{}', view='', roll_deg='',
                 also_json='[]', same_scale='', dims='', show='', words='', need=0,
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: '<unit>:<place>'
        self.name = name
        #: parts | casual: what the shelf is for. Only a drawer of parts shows its contents; casual shelves take themes (Dustin 2026-12-30)
        self.use = use
        #: the shelf unit it belongs to, by name
        self.unit_ref = unit_ref
        #: the drawer's place in the unit, e.g. 'column 1, layer 2'
        self.place = place
        #: what a person reads on the front, e.g. 'M6 x 18'
        self.part_name = part_name
        #: the code the cameras read, without its check character (letters, digits, dashes; no I, no O)
        self.label_code = label_code
        #: the analysis that makes the part and what it is asked (JSON): any generator whose answer holds a solid
        self.part_analysis = part_analysis
        self.part_inputs_json = part_inputs_json
        #: how the part is seen on the front; '' = chosen by its shape; several with commas ('side, cut') stand next to each other
        self.view = view
        self.roll_deg = roll_deg
        #: JSON [{analysis, inputs, piece, view}]: further parts shown beside it, e.g. a screw's nut; same_scale 'yes' | 'no' ('' = yes)
        self.also_json = also_json
        self.same_scale = same_scale
        #: dims: yes | all | no, the figures on the drawing ('' = yes, exact); show: one | ends | all, how many of a set are drawn ('' = by room)
        self.dims = dims
        self.show = show
        #: name and code | code | none ('' = name and code): what stands with the picture; a kit's drawer always bears its code
        self.words = words
        #: how many of the part the plan takes from this drawer (0 = it is no kit's drawer)
        self.need = need
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
