"""
@module model_regimes.objects.regime.PhysicsModelApplicability

Row class PhysicsModelApplicability of the model_regimes module (arc mrg, D-mrg-8).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PhysicsModelApplicability(treeObject):
    """What it is:
    ONE PHYSICS MODEL'S DOMAIN OF APPLICABILITY: the dimensionless regime number that decides whether the model is
    needed (an EquationDefinition row), the bands of that number with their classification, the log-smoothstep
    activation (start, full: a = 3u^2 - 2u^3 on the log scale; start > full means it activates as the number FALLS),
    the level at which it escalates to its successor, and what kind of threshold each number is (calculated
    crossover, representative material property, or engineering heuristic). Activation SELECTS a model or asks for
    more fidelity; it never blends alternative models (D-mrg-9). Outside the baseline's domain the baseline is not
    false, it is the wrong model for the state (tensortree validity semantics)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', category: str = 'conductor', model_type: str = 'correction',
                 baseline_model: str = '', regime_name: str = '', regime_equation: str = '',
                 required_inputs_json: str = '[]', bands_json: str = '[]', activation_start: float = 0.0,
                 activation_full: float = 0.0, escalate_at: float = 0.5, successor: str = '',
                 solver_hint_json: str = '{}', outputs_json: str = '[]',
                 threshold_type: str = 'engineering-heuristic', validation_status: str = 'heuristic',
                 basis: str = '', source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: model id, e.g. 'conductor.skin_effect.round_wire'
        self.display_name = display_name
        self.category = category  #: CATEGORIES
        self.model_type = model_type  #: MODEL_TYPES
        self.baseline_model = baseline_model  #: the model this one corrects or replaces
        self.regime_name = regime_name  #: e.g. 'wire radius / skin depth'
        self.regime_equation = regime_equation  #: EquationDefinition computing the regime number
        self.required_inputs_json = required_inputs_json  #: [{symbol, meaning, unit}]: the equation's bindings
        self.bands_json = bands_json  #: [{max, classification}] ascending; the last band is open above
        self.activation_start = activation_start  #: regime number where activation begins (a = 0)
        self.activation_full = activation_full  #: regime number of full activation (a = 1)
        self.escalate_at = escalate_at  #: activation at or above which the successor is required (knob)
        self.successor = successor  #: model / analysis to switch to, or 'gap: <what is missing>'
        self.solver_hint_json = solver_hint_json  #: what the successor needs from the mpe resolver (linearity, time_mode)
        self.outputs_json = outputs_json
        self.threshold_type = threshold_type  #: THRESHOLD_TYPES (band edges vs the formula itself, see basis)
        self.validation_status = validation_status  #: VALIDATION
        self.basis = basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
