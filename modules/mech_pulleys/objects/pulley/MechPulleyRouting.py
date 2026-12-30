"""
@module mech_pulleys.objects.pulley.MechPulleyRouting

Row class MechPulleyRouting of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-28: "solve how to
put together a pulley system that adapts and stays a valid solution for each of the samples"). The class docstring is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPulleyRouting(treeObject):
    """ONE RULE FOR LEADING CORDS FROM A DRUM AT THE BASE TO A JOINT FURTHER ALONG AN ARM: the function that lays the
    pulleys and guides out from the arm row, its knobs (sizes, offsets, limits), which driven joints it can serve and
    what it leaves out. Another way of routing is another row, not a branch in the code."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', route_ref='', parameters_json='{}', limits_json='{}',
                 tensioner_json='{}', search_json='{}', driven_kind='', serves='', status='', is_default=False, not_modelled_json='[]', basis='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mpr-<rule>'.
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' (arm row, driven joint, knobs) -> (layout, None) | (None, why).
        self.route_ref = route_ref
        #: {knob: {default, meaning, basis}}: sizes and offsets of the layout.
        self.parameters_json = parameters_json
        #: {wrap_min_rad, wrap_max_rad, fleet_max_rad, basis}: what a pose must keep to be valid.
        self.limits_json = limits_json
        #: {travel_mm, pretension_n, basis}: the tensioner a system laid out this way carries.
        self.tensioner_json = tensioner_json
        #: {candidates {knob: [values]}, rank [what to prefer, in order], basis}: what mech-pulley-search tries.
        self.search_json = search_json
        #: 'bend' | 'twist': the kind of driven joint the rule serves ('' = any).
        self.driven_kind = driven_kind
        #: in words: which driven joints the rule can serve.
        self.serves = serves
        #: 'built' | 'named'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
