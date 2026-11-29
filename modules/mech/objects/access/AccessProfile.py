"""
@module mech.objects.access.AccessProfile

Row class AccessProfile of the mech module, one class per file. EMBEDDED_PLAN_SET_REVIEW_R1 R-9 (a named profile,
optional owner_sub) and R-10 (held sign-offs as a list on the profile), slice dma-6. The class docstring below is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AccessProfile(treeObject):
    """ONE NAMED SET OF TOOL ACCESS: a person, a workspace or a sample profile ('dustin', 'starter-voron-0.2',
    'makerspace-member'). It works with no login (R-9); `owner_sub` ties it to a Keycloak user when there is one.
    It holds the sign-offs the profile has (R-10) and the route policy feasibility applies. Which tools it can
    use are ToolAccess rows naming this profile. mech seeds no profiles (sample profiles live in shopprofiles)."""

    @treeObjectInit
    def __init__(self, name='', label='', owner_sub='', held_signoffs_json='[]', route_policy='makerspace-first',
                 description='', is_prior=False, provenance_id='', notes='', manager=None):
        #: Profile id, e.g. 'dustin'. ToolAccess.profile_ref names it.
        self.name = name
        #: Title shown on pages.
        self.label = label
        #: Keycloak `sub` of the owner ('' = a sample or shared profile; R-9).
        self.owner_sub = owner_sub
        #: JSON list of sign-off names held, e.g. ["nova-labs/FDM 101 (3D_S01)"] (R-10). Matched exactly against
        #: ToolAccess.signoff_required and prerequisite_signoffs_json.
        self.held_signoffs_json = held_signoffs_json
        #: makerspace-first | owned-first  (_shared.ROUTE_POLICIES)
        self.route_policy = route_policy
        #: Plain words: who this profile is and what it is for.
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
