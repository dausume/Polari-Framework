"""
@module source_library.objects.document.SourceDocumentUse

Row class SourceDocumentUse of the source_library module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SourceDocumentUse(treeObject):
    """What it is: one document standing behind one thing, and for what.
    Related concepts: document_ref names a SourceDocument; target_class and target_ref name the row it serves, for the
    economic loop SupplyChainDefinition and '<chain>:<thing>'.
    How it is measured or derived: written when somebody has opened the document for this purpose."""

    @treeObjectInit
    def __init__(self, name: str = '', document_ref: str = '', target_class: str = '', target_ref: str = '',
                 what_for: str = '', finding_ref: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.document_ref = document_ref
        self.target_class = target_class
        self.target_ref = target_ref
        self.what_for = what_for
        self.finding_ref = finding_ref  #: id in the loop's findings (supplychain custom/loop_data), '' = none
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
