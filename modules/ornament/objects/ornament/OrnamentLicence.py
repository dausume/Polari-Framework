"""
@module ornament.objects.ornament.OrnamentLicence

Row class OrnamentLicence of the ornament module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrnamentLicence(treeObject):
    """A LICENCE OR STATUS UNDER WHICH A SOURCE MAY BE USED FOR ANYTHING, sold things included. One that is not here is not open to us."""

    @treeObjectInit
    def __init__(self, name='', display_name='', needs_credit='', share_alike='', url='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: yes | no
        self.needs_credit = needs_credit
        #: yes: what is made from it must carry the same licence
        self.share_alike = share_alike
        #: its text
        self.url = url
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
