"""
@module mech.objects.mech_gantry.MechGantryLayoutKind
Row class MechGantryLayoutKind of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechGantryLayoutKind(treeObject):
    """A MECHANICAL GANTRY LAYOUT (arc mgt): how the axes are arranged (single axis, Cartesian, CoreXY, H-bot,
    bridge on dual Y). Coupled-belt layouts allow only belt drives on X and Y."""

    @treeObjectInit
    def __init__(self, name='', display_name='', mech_coupling='', xy_motor_count=-1, allowed_xy_drives_json='[]',
                 racking_note='', examples='', is_prior=True, provenance_id='', notes='', manager=None):
        from mech.objects.mech_gantry._shared import MECH_LAYOUT_COUPLINGS
        if mech_coupling and mech_coupling not in MECH_LAYOUT_COUPLINGS:
            raise ValueError('mech_coupling %r not in %s' % (mech_coupling, MECH_LAYOUT_COUPLINGS))
        self.name = name
        self.display_name = display_name
        self.mech_coupling = mech_coupling
        self.xy_motor_count = xy_motor_count
        self.allowed_xy_drives_json = allowed_xy_drives_json
        self.racking_note = racking_note
        self.examples = examples
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
