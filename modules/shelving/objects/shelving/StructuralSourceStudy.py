"""
@module shelving.objects.shelving.StructuralSourceStudy

Row class StructuralSourceStudy of the shelving module, one class per file (Structural Shelving case studies, Dustin 2026-12-30). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructuralSourceStudy(treeObject):
    """ONE PUBLISHED TEST, made for bridges, buildings or in a laboratory, and what it can say about a small shelf. The way a thing fails carries over; its strength figure does not, unless size, shape, grain,
    reinforcement and loading are alike (custom.scale_transfer.transfer names what differs)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', material='', reinforcement='', size_mm_json='null', loading='', first_crack_mpa=None, most_mpa=None, scatter='',
                 teaches='', differs_json='[]', strength_usable=False, cite='', read='', search_text='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.material = material
        self.reinforcement = reinforcement
        #: JSON [span, width, thickness], mm
        self.size_mm_json = size_mm_json
        #: three points | four points
        self.loading = loading
        #: bending stress when it first cracked; None = not stated or not read
        self.first_crack_mpa = first_crack_mpa
        #: the most it bore
        self.most_mpa = most_mpa
        self.scatter = scatter
        #: what it shows that holds at our size too
        self.teaches = teaches
        #: JSON [words]: in what the test differs from our part
        self.differs_json = differs_json
        #: True only when nothing differs; even then our own pieces decide
        self.strength_usable = strength_usable
        self.cite = cite
        #: whole | part | abstract: how far we read it
        self.read = read
        self.search_text = search_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
