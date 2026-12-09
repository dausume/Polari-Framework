"""
@module simulations.design_space_definition

DesignSpaceDefinition (mpe-18): ONE explorable design space as a row: its axes, fixed values, monotonic hints, the
evaluator (a pure `module:function(point, **kwargs) -> {ok, modes: {mode: {margin, ok, detail, unit}}, size}`), the
exploration plan the Explorer replays (simulations.design_space), and what a run of it keeps (persist policy).
Runs are DesignSpaceRun rows; evaluated points DesignSpacePoint rows; the breaking boundaries LimitStateSurface rows.
Executed in bounded batches by simulations.design_space_runner (AnalysisDefinition design-space-step), so a killed
process loses at most one batch.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class DesignSpaceDefinition(treeObject):
    """A design space: axes + evaluator + plan + persistence policy."""

    @treeObjectInit
    def __init__(self, name='', description='', family='', evaluator_ref='', evaluator_kwargs_json='{}',
                 axes_json='[]', fixed_json='{}', hints_json='{}', plan_json='[]', size_key_json='{}', tol=0.02,
                 persist_policy_json='{}', provenance='', manager=None):
        self.name = name
        self.description = description
        #: e.g. 'solenoid-round' | 'solenoid-dframe' (free text: what the evaluator models)
        self.family = family
        #: 'module:function' of the pure evaluator; called as fn(point, **evaluator_kwargs)
        self.evaluator_ref = evaluator_ref
        #: keyword arguments for the evaluator (material set, space, field tier on/off ...), JSON
        self.evaluator_kwargs_json = evaluator_kwargs_json
        #: [{name, kind continuous|discrete, range | values, unit?}]
        self.axes_json = axes_json
        #: values held fixed and merged into every evaluated point
        self.fixed_json = fixed_json
        #: {mode: {axis: +1 | -1}}: the declared worse direction, checked against data and dropped when contradicted
        self.hints_json = hints_json
        #: ordered ops the Explorer replays: [{op: seed, n} | {op: explore, n} | {op: creep_all} |
        #: {op: expand, axis, direction} | {op: limit_states, modes?, n_pairs?}]
        self.plan_json = plan_json
        #: how a point's size is scored for 'largest viable': {product: [[size field, power], ...]}
        self.size_key_json = size_key_json
        #: relative bisection tolerance of the boundary searches
        self.tol = tol
        #: default keep policy of its runs: {points: all | deciding | none, fields: keep-files | summary | none}
        self.persist_policy_json = persist_policy_json
        self.provenance = provenance
