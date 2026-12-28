"""
@module controlspace.objects.control.ControlRun

Row class ControlRun of the controlspace module, one class per file (CONTROL_SPACE_PLAN cs-4a).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlRun(treeObject):
    """What it is: one kept trial of a control design against a control-plant: what was asked, what the loop did, and how
    far each stated requirement was met or missed. A trial that misses a requirement is kept exactly like one
    that meets it: the misses are what map which designs work.

    Fields: `design_name` and `design_rev` say which design, at which revision, was tried; `control_plant_name` against
    what. `inputs_json` is the trial as asked (setpoint, duration, limits). `metrics_json` is the measured
    response: rise time, overshoot (a fraction of the step), settling time, steady-state error; a value that never
    happened is null, not 0. `margins_json` has, for each limit that was stated, the limit minus the measured value
    (negative = missed). `verdict` is `met`, `missed`, or empty when no limit was stated (nothing to judge
    against). `fixed_json` compares the design in the firmware's fixed point with the float reference on the same
    trial (worst difference, in counts), present only when the design states its fraction bits. `trace_json` is the
    response itself, thinned to at most 200 points.

    A run of kind `tuning` (cs-8) is one SEARCH: `inputs_json` holds the search as asked (which numbers, which
    values, the objective, the limits), which design owns each tuned number and what it was, and `apply`, the best
    candidate's numbers (empty when none met the limits). `trace_json` is then the table of EVERY candidate
    (its numbers, verdict met / missed / diverged, metrics, margins); `metrics_json` and `margins_json` are the
    best candidate's; `verdict` is `met` when some candidate met the limits.

    A run of kind `lqr-tuning` is a search over LQR weights on a control-plant's linear model: no design (`design_name`
    empty); `inputs_json` holds the weights searched and the best candidate's weights and gain row.

    Related concepts: ControlDesign, ControlPlant.
    """

    @treeObjectInit
    def __init__(self, name: str = '', design_name: str = '', design_rev: int = 0, control_plant_name: str = '',
                 kind: str = '', inputs_json: str = '{}', metrics_json: str = '{}', margins_json: str = '{}',
                 verdict: str = '', fixed_json: str = '{}', trace_json: str = '[]', ran_at: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.design_name = design_name
        self.design_rev = design_rev
        self.control_plant_name = control_plant_name
        self.kind = kind  # step-response | tuning | lqr-tuning
        self.inputs_json = inputs_json
        self.metrics_json = metrics_json
        self.margins_json = margins_json
        self.verdict = verdict  # met | missed | '' (no limit stated)
        self.fixed_json = fixed_json
        self.trace_json = trace_json
        self.ran_at = ran_at
        self.notes = notes
