# model_regimes: which physics model a design needs (arc mrg)

Every physics model carries its domain of applicability as data. A `PhysicsModelApplicability` row holds:
- the model's regime number, an EquationDefinition (dimensionless where possible);
- its bands;
- a log-smoothstep activation, a(Π) = 3u² − 2u³ on the log scale;
- the escalation level;
- the successor model, or a named gap;
- the kind of threshold each number is: a calculated crossover, a representative material property, or an
  engineering heuristic.

`model-regime-check` evaluates the registry against stated values. For each model it reports the regime number, the
band, the activation and a decision: baseline sufficient, correction considered, escalate, or successor applied.

Rules (plan `AI-Notes/plans/MODEL_REGIMES_PLAN.md`, D-mrg-7..14):
- Applicability, contribution and sensitivity are separate metrics.
- Activation selects or escalates models. It never blends alternative models; additive mechanisms are summed.
- Material constants (mean free path, anisotropy, hysteresis energy) are inputs with their own sources, never stored
  in the registry.
- Frequencies are taken in the frame of the affected part.
- A model whose inputs are missing is "not evaluated": unknown stays unknown.

First users: the axial-flux motor cards (`motors-axf-regime-check`).
