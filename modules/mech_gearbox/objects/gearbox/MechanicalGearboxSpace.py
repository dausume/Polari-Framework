"""
@module mech_gearbox.objects.gearbox.MechanicalGearboxSpace

Row class MechanicalGearboxSpace of the mech_gearbox module, one class per file. Arc mdg. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearboxSpace(treeObject):
    """WHERE A GEARBOX SIZING SEARCH LOOKS, and the assumptions it sizes with: tooth count ranges, the modules it may
    use, planet counts, how many stages, and the body rules (ring wall, carrier plate, clearances) that turn teeth
    into a length, a diameter and a mass. Every value is a choice someone can change, with why it ends where it does."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', ranges_json='{}', rules_json='{}', basis_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mgs-<what>', e.g. 'mgs-planetary-small'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: {sun_teeth [lo, hi], ring_teeth_max, planet_teeth_min, planets [..], modules_mm [..], stages_max}.
        self.ranges_json = ranges_json
        #: {rim_modules, carrier_plate_face_frac, axial_clearance_mm, face_min_mm, face_per_sun_diameter_max,
        #:  pressure_angle_deg, full_checks_max}.
        self.rules_json = rules_json
        #: {field: why this value}.
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
