"""
@module mech_pulleys.objects.variation.MechArmVariationAxis

Row class MechArmVariationAxis of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "developing
out what coherent ways of varying are for a robot arm are important"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmVariationAxis(treeObject):
    """ONE COHERENT WAY OF VARYING AN ARM: something that can be chosen differently (where a joint's drive sits, how
    many units share a joint, how many motors a unit holds, which joints share one box design, the payload, the
    arm's size), the values it can take, and WHAT IT DRAGS ALONG: everything that has to be worked out again, in
    order, when it changes. A change that redoes all it drags leaves a consistent arm; one that does not leaves
    numbers that no longer belong together."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', level='', values_json='[]', drags_json='[]', status='',
                 basis='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: 'joint' (chosen joint by joint) | 'unit' | 'arm' (one choice for the whole arm).
        self.level = level
        #: the values it takes: [{value, meaning}] or {from, to, unit}.
        self.values_json = values_json
        #: [{redo, with, why}] in order: the analyses to run again and why this choice reaches them.
        self.drags_json = drags_json
        #: 'built' (every step it drags can be run) | 'partly' | 'proposed'.
        self.status = status
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
