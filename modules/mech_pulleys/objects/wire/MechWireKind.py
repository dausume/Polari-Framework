"""
@module mech_pulleys.objects.wire.MechWireKind

Row class MechWireKind of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "capable of looming
generic wires ... optimized to different kinds of wires like fiberglass wire or copper wire or
carbon-nanotube-woven-rope"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechWireKind(treeObject):
    """ONE KIND OF WIRE AS A MACHINE HAS TO HANDLE IT: what it is made of, what it carries (power, signal, light,
    tension), and the figures that size whatever feeds, bends, cuts and strips it: how tightly it may be bent, what
    pull it stands, whether it has a cover to strip and how it is cut. A figure nobody has measured or cited is left
    empty, and anything sized from it is then not judged."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', carries_json='[]', core='', cover='',
                 resistivity_ohm_m=None, density_kg_m3=None, min_bend_radius_per_diameter=None,
                 working_pull_n_per_mm2=None, max_twist_rad_per_m=None, friction_on_guide=None, cut_json='{}', strip_json='{}', source_json='{}', status='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: what it carries: any of 'power', 'signal', 'light', 'tension'.
        self.carries_json = carries_json
        #: what the strand is made of, and what covers it ('' = bare).
        self.core = core
        self.cover = cover
        self.resistivity_ohm_m = resistivity_ohm_m
        self.density_kg_m3 = density_kg_m3
        #: the least radius it may be led round, in wire diameters. None = not stated.
        self.min_bend_radius_per_diameter = min_bend_radius_per_diameter
        #: the pull it may be fed and held at, per cross-section. None = not stated (cords: only our own tests).
        self.working_pull_n_per_mm2 = working_pull_n_per_mm2
        #: how much it may be twisted along its length (the arm's twist joints twist a wire led through them). None = not stated.
        self.max_twist_rad_per_m = max_twist_rad_per_m
        #: sliding friction coefficient of the wire on a fixed guide (an eyelet's lip). None = not stated.
        self.friction_on_guide = friction_on_guide
        #: {method, note}: how it is cut (shear, score-and-snap, hot knife ...), as far as known.
        self.cut_json = cut_json
        #: {needed, method, note}: whether there is a cover to take off and how.
        self.strip_json = strip_json
        self.source_json = source_json
        #: 'characterised' | 'partly' | 'not-characterised'.
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
