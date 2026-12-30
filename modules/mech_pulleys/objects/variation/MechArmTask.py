"""
@module mech_pulleys.objects.variation.MechArmTask

Row class MechArmTask of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "modulating these
arms in terms of size and motors and capability to suit particular needs"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmTask(treeObject):
    """WHAT AN ARM IS ASKED TO DO, AS FAR AS ITS DRIVES CARE: what it carries at its end, how fast its joints move
    and how quickly they get there, and for how long it must give its most. With the function that turns that, and
    the arm sampled at its poses, into a duty for every joint (the same rated and peak points a drive request
    holds), so a lighter or heavier task asks less or more of every unit instead of the fitted actuator's rating."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', payload_kg=None, carried_json='[]', duty_ref='',
                 parameters_json='{}', status='', is_default=False, not_modelled_json='[]', basis='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: the part carried at the tip, kg.
        self.payload_kg = payload_kg
        #: what else is fitted at the end (an attachment's masses, as robot_mounts gives them).
        self.carried_json = carried_json
        #: 'package.module:function' (sample set with torques, inertias, knobs) -> [{joint, duty [...]}].
        self.duty_ref = duty_ref
        #: {knob: {default, meaning, basis}}: speeds, times.
        self.parameters_json = parameters_json
        #: 'built' | 'proposed'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
