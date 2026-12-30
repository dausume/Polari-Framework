"""
@module mech_fasteners.objects.fastener.MechScrewBuild

Row class MechScrewBuild of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewBuild(treeObject):
    """A SCREW AS MADE: a catalogue size (MechPartVariant) in one material and one condition of it, with the strength class it is
    marked with when it carries one. The catalogue row gives the geometry, this row links it to what it is made of, so the
    screw can be rendered, weighed and judged. A catalogue row alone can also be rendered: it then has no mass and no
    strength."""

    @treeObjectInit
    def __init__(self, name='', display_name='', variant_ref='', drive_ref='', drive_depth_mm=None, drive_mouth_d_mm=None, bed_flat_mm=None, material_ref='',
                 material_condition='', strength_class='', finish_ref='', basis='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        #: '<variant>--<material>'
        self.name = name
        self.display_name = display_name
        #: the MechPartVariant (a screw)
        self.variant_ref = variant_ref
        #: a MechDriveGeometry when the catalogue row does not state its recess (a cross recess, a six-lobe one);
        #: empty = the socket dimensions of the catalogue row itself
        self.drive_ref = drive_ref
        #: depth of that recess, mm; None = the catalogue row's, else the drive row's
        self.drive_depth_mm = drive_depth_mm
        #: across the wings of a phillips recess at the head's surface, mm: it sets the depth
        self.drive_mouth_d_mm = drive_mouth_d_mm
        #: one flat along head and thread, this far from the axis, mm (to lie on a print bed); None = none
        self.bed_flat_mm = bed_flat_mm
        #: a material (core name or option row)
        self.material_ref = material_ref
        #: the condition the part is in ('quenched and tempered 8.8'); empty = as the material row states
        self.material_condition = material_condition
        #: property class as marked ('8.8', 'A2-70'); empty = not marked, never assumed
        self.strength_class = strength_class
        #: a coating material, or empty
        self.finish_ref = finish_ref
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
