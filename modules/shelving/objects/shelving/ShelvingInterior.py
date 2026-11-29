"""
@module shelving.objects.shelving.ShelvingInterior

Row class ShelvingInterior of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingInterior(treeObject):
    """THE INTERIOR OF ONE DESIGN REVISION (one row per shelf space for a shelf unit). name = '<design row>:interior' or
    '<design row>:space-<n>'. From mech's generated layout interior (searched among the generated bodies): the entry
    opening, the clear box open to the front (packing uses it), the floor well and ceiling recess, volumes, and the
    bodies bounding each face."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', space=0, opening_json='{}', clear_box_json='{}', enclosed_box_json='{}',
                 floor_well_json='{}', ceiling_recess_json='{}', volume_l_json='{}', clear_volume_l=-1.0, method='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: 0 for a cubby; the shelf space index for a shelf unit
        self.space = space
        #: JSON: width_mm, height_mm, x/z ranges, depth, bounded_by
        self.opening_json = opening_json
        #: JSON: lo, hi, size, volume_l, bounded_by
        self.clear_box_json = clear_box_json
        #: JSON: the largest empty box anywhere (information)
        self.enclosed_box_json = enclosed_box_json
        #: JSON or {} when none
        self.floor_well_json = floor_well_json
        #: JSON or {} when none
        self.ceiling_recess_json = ceiling_recess_json
        #: JSON: clear_box, floor_well, ceiling_recess, total (L)
        self.volume_l_json = volume_l_json
        #: the clear box volume (L)
        self.clear_volume_l = clear_volume_l
        #: how it was found
        self.method = method
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
