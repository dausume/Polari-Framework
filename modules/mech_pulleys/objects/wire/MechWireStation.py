"""
@module mech_pulleys.objects.wire.MechWireStation

Row class MechWireStation of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "the loom itself
should be able to be mounted on the gantry so we do not have weight"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechWireStation(treeObject):
    """ONE KIND OF STATION OF A WIRE FEED THAT RESTS ON THE GANTRY: a spool that holds the wire, a take-up that
    absorbs the change of wire length in the arm, a feed drive. Holds the function that sizes it for a wire and a
    feed, its knobs and what it leaves out. Another way of doing the same job is another row."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', station='', model_ref='', parameters_json='{}', status='',
                 is_default=False, not_modelled_json='[]', basis='', is_prior=False, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: 'spool' | 'take-up' | 'feed drive'.
        self.station = station
        #: 'package.module:function' (wire row | None, diameter mm, feed check, knobs) -> dict. '' = not built.
        self.model_ref = model_ref
        self.parameters_json = parameters_json
        #: 'built' | 'proposed'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
