"""
@module maker_kits.objects.kit.KitHandler

Row class KitHandler of the maker_kits module (arc kit-1e), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitHandler(treeObject):
    """What it is:
    SOMETHING THAT HANDLES KIT CONTAINERS - an open-source robot arm with its gripper, or a human hand (D-kit-7: kits
    are handled by both). Holds the numbers a container's grip and access mode are checked against: the rated payload,
    the jaw span, the finger / jaw thickness a slot must pass and the pull force, each with its basis (V maker page,
    I third party, D derived). -1 = not stated, never guessed. open_by_rule says whether the design's licence allows
    commercial use and derivatives (yes | software-only | no)."""

    @treeObjectInit
    def __init__(self, name: str = '', label: str = '', kind: str = '', licence: str = '', open_by_rule: str = '',
                 payload_g: float = -1.0, payload_basis: str = '', jaw_min_mm: float = -1.0,
                 jaw_max_mm: float = -1.0, jaw_basis: str = '', finger_mm: float = -1.0, finger_basis: str = '',
                 pull_N: float = -1.0, pull_basis: str = '', source: str = '', read_on: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: handler-<slug>
        self.label = label
        self.kind = kind  #: robot-arm | human
        self.licence = licence
        self.open_by_rule = open_by_rule
        self.payload_g = payload_g
        self.payload_basis = payload_basis
        self.jaw_min_mm = jaw_min_mm
        self.jaw_max_mm = jaw_max_mm
        self.jaw_basis = jaw_basis
        self.finger_mm = finger_mm
        self.finger_basis = finger_basis
        self.pull_N = pull_N
        self.pull_basis = pull_basis
        self.source = source
        self.read_on = read_on
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
