"""
@module jig_generation.objects.jig.JigKnobSet

Row class JigKnobSet of the jig_generation module (arc jgn).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigKnobSet(treeObject):
    """What it is: ONE VERSIONED SET OF STATED KNOBS a generator reads (JIG, FENCE, PIN, SADDLE, PEG, FOLD-LEAF ...).
    The design hash includes the knobs, so a changed knob is a new version and new hashes; `supersedes_ref` keeps the
    old set readable."""

    @treeObjectInit
    def __init__(self, name: str = '', set_name: str = '', version: str = '', knobs_json: str = '{}', basis: str = 'knob', supersedes_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'knobs:JIG@asm-jig-1'
        self.set_name = set_name  #: 'JIG'
        self.version = version
        self.knobs_json = knobs_json
        self.basis = basis  #: 'knob' (stated) or the source
        self.supersedes_ref = supersedes_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
