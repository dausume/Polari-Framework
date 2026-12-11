"""@module experiment_optimization.objects.experiment._shared - what the experiment rows share (arc exo).

The rows mirror BayBE's core objects (BayBE, Apache-2.0, github.com/emdgroup/baybe): a Campaign with its search space
(parameters), objective (targets) and measurements, so a campaign is a set of referenceable rows and the library
Campaign is built from them on demand (custom/baybe_bridge.py). BayBE needs torch; the deployed Alpine image has no
torch wheel, so the engine is OPTIONAL (Dustin 2026-12-11: "optional local-only engine"): without it the recommend
analysis says so (unknown), and the row checks still run.
"""
import json

ENGINE = 'baybe'
PROV = 'exo-1'
PARAMETER_KINDS = ('numerical-continuous', 'numerical-discrete', 'categorical')
TARGET_MODES = ('MAX', 'MIN', 'MATCH')
OBJECTIVES = ('single', 'desirability')
#: verdicts, worst first (as the other making-mechanics modules)
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
