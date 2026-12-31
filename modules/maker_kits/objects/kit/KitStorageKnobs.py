"""
@module maker_kits.objects.kit.KitStorageKnobs

Row class KitStorageKnobs of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitStorageKnobs(treeObject):
    """THE CHOICES BEHIND kit-storage-search: sizes tried, heights, limits, the bench. The row 'knobs:<version>' is what a search uses; a call may still state its own values."""

    @treeObjectInit
    def __init__(self, name='', knobs_json='{}', basis_json='{}', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.knobs_json = knobs_json
        #: JSON {knob: where its value comes from}
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
