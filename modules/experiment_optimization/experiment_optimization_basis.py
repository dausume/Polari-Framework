"""
@module experiment_optimization.experiment_optimization_basis

The INDEX of experiment_optimization rows: classes live one-per-file under objects/experiment/ (each mirrors one BayBE
concept); this file re-exports them and names the class list (arc exo).
"""
from experiment_optimization.objects.experiment._shared import (ENGINE, OBJECTIVES, PARAMETER_KINDS,  # noqa: F401
                                                                TARGET_MODES, VERDICTS, PARAMETER_ROLES, EVIDENCE,
                                                                CANDIDATE_STATUSES)
from experiment_optimization.objects.experiment.ExperimentCampaign import ExperimentCampaign  # noqa: F401
from experiment_optimization.objects.experiment.ExperimentCandidate import ExperimentCandidate  # noqa: F401
from experiment_optimization.objects.experiment.ExperimentMeasurement import ExperimentMeasurement  # noqa: F401
from experiment_optimization.objects.experiment.ExperimentParameter import ExperimentParameter  # noqa: F401
from experiment_optimization.objects.experiment.ExperimentTarget import ExperimentTarget  # noqa: F401
from experiment_optimization.objects.experiment.StudyApproach import StudyApproach  # noqa: F401
from experiment_optimization.objects.experiment.StudyMeasure import StudyMeasure  # noqa: F401
from experiment_optimization.objects.experiment.Study import Study  # noqa: F401
from experiment_optimization.objects.experiment.StudyTry import StudyTry  # noqa: F401
from experiment_optimization.objects.experiment.StudyFinding import StudyFinding  # noqa: F401

EXPERIMENT_OPTIMIZATION_CLASSES = [ExperimentCampaign, ExperimentParameter, ExperimentTarget, ExperimentMeasurement,
                                   ExperimentCandidate, StudyApproach, StudyMeasure, Study, StudyTry, StudyFinding]
