"""
@module model_regimes.model_regimes_basis

The INDEX of model_regimes rows (arc mrg): classes live one-per-file under objects/regime/.
"""
from model_regimes.objects.regime._shared import CATEGORIES, MODEL_TYPES, SOLVER_TARGETS, THRESHOLD_TYPES, VALIDATION  # noqa: F401
from model_regimes.objects.regime.PhysicsModelApplicability import PhysicsModelApplicability  # noqa: F401

MODEL_REGIMES_CLASSES = [PhysicsModelApplicability]
