"""
@module ornament.objects.ornament.OrnamentTheme

Row class OrnamentTheme of the ornament module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrnamentTheme(treeObject):
    """A STYLE FOR A WHOLE SHELF: which pattern goes on which of its faces."""

    @treeObjectInit
    def __init__(self, name='', display_name='', what='', order=None, faces_json='{}', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.what = what
        self.order = order
        #: {top | side | back | drawer | plate: OrnamentPattern}
        self.faces_json = faces_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
