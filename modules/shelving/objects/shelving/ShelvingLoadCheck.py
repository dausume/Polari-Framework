"""
@module shelving.objects.shelving.ShelvingLoadCheck

Row class ShelvingLoadCheck of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingLoadCheck(treeObject):
    """ONE PANEL CHECK OF ONE DESIGN REVISION (mech-panel-load-check). name = '<design row>:load:<panel>@r<revision>'
    (revision of the check inputs and its result). How the panel is held (read from the geometry), the material /
    condition / thickness / span used, each check's allowable load, the governing check and allowable, the grade, the
    gaps and the knobs used."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', revision='', panel='', supports_json='{}', material='', condition='',
                 thickness_mm=-1.0, span_json='{}', load_kg=0.0, point_kg=0.0, checks_json='[]',
                 allowable_by_check_json='[]', governing='', allowable_kg=-1.0, allowable_strength_kg=-1.0, grade='',
                 gaps_json='{}', knobs_json='{}', words='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: sha256[:12] of the check inputs and result
        self.revision = revision
        #: panel occurrence (bottom, top, a shelf tile)
        self.panel = panel
        #: JSON: mode, spans, bodies, joints as read from the geometry
        self.supports_json = supports_json
        #: core material
        self.material = material
        #: printed condition used
        self.condition = condition
        #: panel thickness
        self.thickness_mm = thickness_mm
        #: JSON: clear, bearing, effective span and the rule
        self.span_json = span_json
        #: uniform load the check was run at
        self.load_kg = load_kg
        #: central point load
        self.point_kg = point_kg
        #: JSON list of every check
        self.checks_json = checks_json
        #: JSON [{check, allowable_kg}]
        self.allowable_by_check_json = allowable_by_check_json
        #: the check that limits the load
        self.governing = governing
        #: allowable uniform load (kg); -1 = not evaluated
        self.allowable_kg = allowable_kg
        #: allowable by strength / bearing / draw-in only
        self.allowable_strength_kg = allowable_strength_kg
        #: valid | provisional | invalid
        self.grade = grade
        #: JSON: priors, knobs, missing, and the always-named gaps
        self.gaps_json = gaps_json
        #: JSON: safety_factor, deflection_ratio and the span convention
        self.knobs_json = knobs_json
        #: one line
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
