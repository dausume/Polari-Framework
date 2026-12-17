"""@module experiment_optimization.objects.experiment._shared - what the experiment rows share (arc exo).

The rows mirror BayBE's core objects (BayBE, Apache-2.0, github.com/emdgroup/baybe): a Campaign with its search space
(parameters), objective (targets) and measurements, so a campaign is a set of referenceable rows and the library
Campaign is built from them on demand (custom/baybe_bridge.py). BayBE needs torch; the deployed Alpine image has no
torch wheel, so the engine is OPTIONAL (Dustin 2026-12-11: "optional local-only engine"): without it the recommend
analysis says so (unknown), and the row checks still run.

Not the tensormath torch engine. tensormath uses torch as a compute device (the third ComputeImplementation of a
tensor operator, resolved through its TORCH_ENGINES_URL worker -> local -> topology ladder). This module never calls
torch: BayBE does, internally (BoTorch / GPyTorch Gaussian processes), and BayBE is found only by a local
`import baybe`. The torch worker (polari-torch-tools) does not carry BayBE. Where both are used on one machine, keep
torch at the worker's pin (2.14.0); see modules/tensormath/README.md.
"""
import json

ENGINE = 'baybe'
PROV = 'exo-1'
PARAMETER_KINDS = ('numerical-continuous', 'numerical-discrete', 'categorical')
TARGET_MODES = ('MAX', 'MIN', 'MATCH')
OBJECTIVES = ('single', 'desirability')
#: verdicts, worst first (as the other making-mechanics modules)
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
#: what a parameter IS (task 2026-12-15): only 'design' parameters are choices an optimiser may make. 'condition' =
#: workload / as-built (load, speed, supply sag, duty, ambient, tolerance case tight / nominal / loose, friction):
#: every candidate is run across them, never chosen. 'numeric' = solver settings (mesh, padding, timestep): a
#: convergence axis, never a design choice.
PARAMETER_ROLES = ('design', 'condition', 'numeric')
#: where a measurement's numbers came from; a simulated number is never shown as measured
EVIDENCE = ('measured', 'simulated', 'derived')
#: a generated candidate's state. rejected = failed a feasibility gate before any solve (reasons kept)
CANDIDATE_STATUSES = ('feasible', 'rejected', 'screened', 'promoted', 'finalist', 'failed-solve')
#: did the run answer? Separate from what it says of the design (Dustin 2026-12-17: "failures should be recordable as
#: successful runs although they are design failures"). refused = a gate could not tell, or the solver refused.
RUN_STATUSES = ('completed', 'refused')
DESIGN_VERDICTS = ('fails', 'unknown', 'meets')
FIDELITIES = ('gate', 'screen', 'refined', 'finalist')
#: hard cap on a deterministic generated block: a larger product is REFUSED (split it into blocks), not truncated
MAX_BLOCK = 512


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
