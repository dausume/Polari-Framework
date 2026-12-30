"""
@module mech_pulleys.objects.bay.MechDriveBay

Row class MechDriveBay of the mech_pulleys module, one class per file. Arc mpl. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriveBay(treeObject):
    """THE DRIVE UNITS OF ONE ARM, PLACED: every unit as a box with where it sits, which way it lies and what it
    rests on (the gantry, or a link of the arm), the room the gantry units take, what swings with the arm and how
    far, what that adds to the joints that carry it, and whether anything meets anything else."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', arm_ref='', layout_ref='', knobs_json='{}',
                 units_json='{}', boxes_json='[]', check_json='{}', svg_text='', status='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.arm_ref = arm_ref
        #: the MechDriveBayLayout that placed it, with the knob values used.
        self.layout_ref = layout_ref
        self.knobs_json = knobs_json
        #: what was placed, as given: {joint1 {...}, joint2_halves {...}, cords [{...}]}.
        self.units_json = units_json
        #: [{name, rests_on, center_mm, long_axis, length_mm, across_mm, mass_kg, drives}] in the base frame.
        self.boxes_json = boxes_json
        #: {gantry_envelope_mm, swing, added_to_joints, clashes, not_modelled}.
        self.check_json = check_json
        #: two views of the bay, drawn from boxes_json.
        self.svg_text = svg_text
        #: 'clear' | 'clash'.
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
