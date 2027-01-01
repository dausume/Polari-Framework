"""
@module maker_kits.objects.kit.KitStorageDesign

Row class KitStorageDesign of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitStorageDesign(treeObject):
    """ONE STORE WORKED OUT BY kit-storage-search AND KEPT: what was asked, what came out, what it costs and what nobody has checked. Computed; whether it was built is for the maker to say in notes."""

    @treeObjectInit
    def __init__(self, name='', current_ref='', title='', asked_json='{}', verdict='', form='', why_this_form='', arrangement='', material='', boxes=None, drawers=None, wide_mm=None, deep_mm=None, high_mm=None, empty_and_full_kg='', kinds=None, pieces=None, total_usd=None, sheet_usd=None, trays_usd=None, drawers_opened='', built_by='', refused_json='{}', not_checked_json='[]', result_json='{}', reached='', top_use='', handover='', assembly_ref='', tray_place_ref='', is_prior=False, provenance_id='', notes='', manager=None):
        #: 'store:<title>'
        self.name = name
        #: <name>@r<revision>: what its KitStoragePlace rows point to; older places stay behind an older revision
        self.current_ref = current_ref
        self.title = title
        #: JSON of the search inputs that were given
        self.asked_json = asked_json
        #: found | nothing passes
        self.verdict = verdict
        #: kit: carried boxes | bench: drawers under the top the thing is put together on
        self.form = form
        self.why_this_form = why_this_form
        self.arrangement = arrangement
        self.material = material
        self.boxes = boxes
        self.drawers = drawers
        self.wide_mm = wide_mm
        self.deep_mm = deep_mm
        #: of one box, or of the bench
        self.high_mm = high_mm
        #: of the heaviest box
        self.empty_and_full_kg = empty_and_full_kg
        self.kinds = kinds
        self.pieces = pieces
        #: sheet and trays; no work, no screws, no slides
        self.total_usd = total_usd
        self.sheet_usd = sheet_usd
        self.trays_usd = trays_usd
        #: for one build, per product
        self.drawers_opened = drawers_opened
        #: which analysis judged the panels
        self.built_by = built_by
        #: why the other sizes fell out, and how many
        self.refused_json = refused_json
        self.not_checked_json = not_checked_json
        #: the whole answer
        self.result_json = result_json
        #: what the arm on its carriage gets at, by its poses; blank = not asked
        self.reached = reached
        #: workspace: the product is put together on its top | storage only | blank = kept before this was recorded
        self.top_use = top_use
        #: how what is taken out comes to where it is put together: on the same top | a person carries it | a machine carries it | not settled
        self.handover = handover
        #: the assembly plan or simulation that starts from what this store hands out; blank = there is none
        self.assembly_ref = assembly_ref
        #: KitTrayPlace on its top; what comes there: KitTrayLoad rows with this design's current_ref
        self.tray_place_ref = tray_place_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
