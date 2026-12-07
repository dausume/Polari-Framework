"""
@module mech.objects.access.ToolAccess

Row class ToolAccess of the mech module, one class per file. DATA_MODEL_ALIGNMENT_PLAN §1a "Tool access is per
user, not per tool", EMBEDDED_PLAN_SET_REVIEW_R1 R-9 / R-10, slice dma-6. The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ToolAccess(treeObject):
    """ONE PROFILE'S ACCESS TO ONE CAPABILITY. The capability row says what a tool can do (the same for
    everyone); this row says whether and how one AccessProfile can use it: owned (with a state), shared-access at
    a venue (with the sign-off it needs), self-manufacturable (a tool to make first), purchasable, or catalog
    (known, no route to it). Feasibility for a profile reads these rows to build its scenarios (_shared.SCENARIOS).
    Venues are named, not imported (a zones SiteDefinition name when zones is loaded; R-10)."""

    @treeObjectInit
    def __init__(self, name='', profile_ref='', capability_ref='', access_kind='catalog', state='', venue_ref='',
                 signoff_required='', prerequisite_signoffs_json='[]', is_prior=False, provenance_id='', notes='',
                 manager=None):
        #: '<profile>:<capability>'.
        self.name = name
        #: AccessProfile name.
        self.profile_ref = profile_ref
        #: ManufacturingCapability name (by name; the row may live in another module, e.g. voron).
        self.capability_ref = capability_ref
        #: owned | shared-access | self-manufacturable | purchasable | catalog  (_shared.ACCESS_KINDS)
        self.access_kind = access_kind
        #: For owned: operational | ready | commissioning | unassembled | down | unconfirmed  (_shared.OWNED_STATES)
        self.state = state
        #: Venue name for shared-access, e.g. 'nova-labs' ('' = none).
        self.venue_ref = venue_ref
        #: The sign-off that unlocks this tool at the venue ('' = none needed). Compared with the profile's
        #: held_signoffs_json by exact name.
        self.signoff_required = signoff_required
        #: JSON list of sign-offs that must be held before signoff_required can be taken (e.g. FDM 101 before XL).
        self.prerequisite_signoffs_json = prerequisite_signoffs_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
