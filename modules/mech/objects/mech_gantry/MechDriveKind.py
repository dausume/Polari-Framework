"""
@module mech.objects.mech_gantry.MechDriveKind
Row class MechDriveKind of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriveKind(treeObject):
    """A kind of MECHANICAL DRIVE (arc mgt): a speed reducer (planetary, cycloidal, strain-wave, worm, belt
    reduction, capstan), a rotary-to-linear drive (belt, lead screw, ball screw, rack and pinion), a direct
    linear motor, or none. Names are 'mech-drive:<kind>'; gear_type_ref points at the gears module type when one
    exists."""

    @treeObjectInit
    def __init__(self, name='', display_name='', mech_function='', gear_type_ref='', part_family_refs_json='[]',
                 ratio_note='', backlash_note='', back_drivable='depends', efficiency_note='', measured_json='{}',
                 source='', is_prior=True, provenance_id='', notes='', manager=None):
        from mech.objects.mech_gantry._shared import MECH_DRIVE_FUNCTIONS
        if mech_function and mech_function not in MECH_DRIVE_FUNCTIONS:
            raise ValueError('mech_function %r not in %s' % (mech_function, MECH_DRIVE_FUNCTIONS))
        self.name = name
        self.display_name = display_name
        self.mech_function = mech_function
        self.gear_type_ref = gear_type_ref
        self.part_family_refs_json = part_family_refs_json
        self.ratio_note = ratio_note
        self.backlash_note = backlash_note
        self.back_drivable = back_drivable
        self.efficiency_note = efficiency_note
        self.measured_json = measured_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
