"""
@module mech_fasteners.objects.fastener.MechJointCase

Row class MechJointCase of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechJointCase(treeObject):
    """ONE SCREWED JOINT OF A THING TO BUILD, as its screws feel it: the load on one screw, its angle, how long it stays on, what the
    screw goes through and what room there is. The loads are given by whoever lays the thing out, with their basis."""

    @treeObjectInit
    def __init__(self, name='', display_name='', unit_ref='', count=None, at_mm_json='[]', load_n=None,
                 load_angle_deg=0.0, lever_mm=0.0, years=None, axis_from_vertical_deg=None, head_up='',
                 nut_can_turn='', stack_json='[]', room_json='{}', not_stated_json='[]', source='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the thing it belongs to
        self.unit_ref = unit_ref
        #: screws in it
        self.count = count
        #: where they are along the joint, mm, from its datum
        self.at_mm_json = at_mm_json
        #: on the worst screw; None = not worked out
        self.load_n = load_n
        #: 0 along the screw, 90 sideways
        self.load_angle_deg = load_angle_deg
        self.lever_mm = lever_mm
        #: how long it stays on; 0 = minutes
        self.years = years
        self.axis_from_vertical_deg = axis_from_vertical_deg
        #: yes | no
        self.head_up = head_up
        #: yes | no: can the nut be turned by hand or tool
        self.nut_can_turn = nut_can_turn
        #: from the head on: [{part, thickness_mm, grain}] (grain: a MechMaterialGrain)
        self.stack_json = stack_json
        #: free room, mm: {head_hole_d, head_sunk, hole_d, nut_slot, edge_out, edge_in}
        self.room_json = room_json
        #: what nobody worked out
        self.not_stated_json = not_stated_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
