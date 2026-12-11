"""
@module material_standards.objects.standard.MaterialUseEvidence

Row class MaterialUseEvidence of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseEvidence(treeObject):
    """What it is: ONE PIECE OF EVIDENCE THAT A MATERIAL OR FEEDSTOCK MEETS A REQUIREMENT - a supplier declaration of
    compliance, a test report, a registration (e.g. a lubricant's incidental-contact registration). A `declaration`
    requirement reads `needs-evidence` until one of these names it. `subject_ref` is a core material or a
    MaterialFeedstock (a food-contact grade is a feedstock condition)."""

    @treeObjectInit
    def __init__(self, name: str = '', requirement_ref: str = '', subject_ref: str = '', kind: str = 'declaration',
                 document: str = '', issued: str = '', expires: str = '', holder: str = '', basis: str = 'cited',
                 source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.requirement_ref = requirement_ref  #: MaterialUseRequirement
        self.subject_ref = subject_ref      #: core material or feedstock name
        self.kind = kind                    #: declaration | test-report | registration | certificate
        self.document = document            #: document id / title
        self.issued = issued
        self.expires = expires
        self.holder = holder                #: who issued it (supplier, lab, registrar)
        self.basis = basis
        self.source = source                #: where the document is kept
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
