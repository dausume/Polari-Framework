"""
@module simulations.limit_state_surface

LimitStateSurface (Dustin 2026-12-06: "let's use limit-state-surface as the object definition for those in the design
spaces"): one failure mode's breaking boundary in one design space. Reliability-engineering meaning: the surface
g(x) = 0 of that mode's limit-state function g (= its margin; g > 0 safe, g < 0 failed). The design envelope of a
design space is where EVERY one of its LimitStateSurface rows has g > 0.

Rows are written by simulations.design_space_rows (from a design_space.Explorer), never seeded. Each row carries
enough to be used without the run that made it: located boundary points with their normals, the masked stretches,
the axis importances, and the margin surrogate (coefficients + feature recipe) from which P(fail) at any point is
recomputed (design_space_rows.p_fail).
@see simulations/design_space.py
"""
from objectTreeDecorators import treeObject, treeObjectInit


class LimitStateSurface(treeObject):
    """One failure mode's limit-state surface g = 0 in one design space."""

    @treeObjectInit
    def __init__(self, name='', design_space_ref='', failure_mode='', margin_unit='', limit_description='',
                 evaluator_ref='', axes_json='[]', fixed_json='{}', boundary_points_json='[]', masked_json='[]',
                 importance_json='[]', switch_effects_json='{}', surrogate_json='{}', space_fractions_json='{}', status='',
                 points_evaluated=0, provenance='', manager=None):
        #: '<design_space_ref>/<failure mode slug>'
        self.name = name
        #: the design space (one evaluator + one material set + one box of axes)
        self.design_space_ref = design_space_ref
        #: the mode as the evaluator names it (e.g. 'thermal: spool pla HDT')
        self.failure_mode = failure_mode
        self.margin_unit = margin_unit
        #: what the limit is and where it comes from (one evaluated detail line, with its citation)
        self.limit_description = limit_description
        #: 'module:function' of the evaluator (per-mode margins)
        self.evaluator_ref = evaluator_ref
        #: [{name, kind, range | values, unit?, log?}]: the normalised coordinates every x below uses
        self.axes_json = axes_json
        #: the fixed inputs (material set, requirement constants)
        self.fixed_json = fixed_json
        #: [{x (normalised), point, normal {axis: direction cosine toward safety}, gradNorm, bracketWidth, pair}]
        self.boundary_points_json = boundary_points_json
        #: [{by: masking mode, at: point id, pair}]: stretches where another mode fails first
        self.masked_json = masked_json
        #: [{axis, meanAbsCos, safeDirection}], largest first: which axes push a design across this boundary
        self.importance_json = importance_json
        #: {discrete axis: {value: {meanDg, minDg, maxDg, n, masked, passesAllAfter}}}: at the boundary points, the
        #: change of THIS mode's margin when a switch (potting, coat, spool count, wire size) takes that value;
        #: passesAllAfter counts boundary points that then pass every mode (a switch that rescues the design)
        self.switch_effects_json = switch_effects_json
        #: {kind 'quadratic', features recipe, coef, sd, r2, n}: g_hat(x), P(fail) = Phi(-g_hat / sd)
        self.surrogate_json = surrogate_json
        #: {likelyFail, uncertain, likelySafe, band}: shares of the whole box for this mode alone
        self.space_fractions_json = space_fractions_json
        #: 'located' (boundary points found) | 'masked' (only masked) | 'no-crossing' (never both sides seen);
        #: '+binary' appended when the margin is pass / fail only (no graded surrogate, normals meaningless)
        self.status = status
        self.points_evaluated = points_evaluated
        self.provenance = provenance
