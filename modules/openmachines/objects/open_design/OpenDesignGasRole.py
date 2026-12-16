"""
@module openmachines.objects.open_design.OpenDesignGasRole

Row class OpenDesignGasRole of the openmachines module (arc gas, D-gas-1).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OpenDesignGasRole(treeObject):
    """What it is: ONE GAS OR FUEL STREAM AN OPEN DESIGN'S PAGE STATES. It records what the machine does with it:
    produce, condition, convert, split, store or use, and whether the stream comes in or goes out. For example, the
    charcoal gasifier puts out producer gas made from charcoal, and the Babington burner takes in waste oil. It carries
    the page and the exact quote, and the purity or composition only when that page states it. `process_hint` names
    the materials-science physics the stream belongs to; econ owns those processes (D-gas-1) and links machines to
    them by capability name. These are the publisher's claims, never our measurements; no typical composition is ever
    filled in."""

    @treeObjectInit
    def __init__(self, name: str = '', project_ref: str = '', role: str = '', direction: str = '', gas: str = '',
                 feed: str = '', process_hint: str = '', composition: str = '', status: str = '', source: str = '',
                 quote: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                  #: '<project>:<role>:<direction>:<gas>'
        self.project_ref = project_ref    #: OpenDesignProject name
        self.role = role                  #: one of GAS_ROLES
        self.direction = direction        #: one of GAS_DIRECTIONS
        self.gas = gas                    #: one of GAS_NAMES, or 'other:<kebab>'
        self.feed = feed                  #: what it is made from, as the page says ('charcoal', 'manure', 'water')
        self.process_hint = process_hint  #: one of GAS_PHYSICS (econ's RefinementPhysics name, proposed)
        self.composition = composition    #: purity / fractions only as the page states them; '' = not stated
        self.status = status              #: one of GAS_STATUSES
        self.source = source              #: page URL (read <date>)
        self.quote = quote                #: the exact text on the page that states the stream
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
