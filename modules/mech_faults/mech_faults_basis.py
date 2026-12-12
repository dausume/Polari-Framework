"""
@module mech_faults.mech_faults_basis

The INDEX of mech_faults rows (arc mfd): classes live one-per-file under objects/faults/.
"""
from mech_faults.objects.faults._shared import CONSEQUENCES, REVISION_KINDS, SENSING, STATUSES, SUBJECT_KINDS  # noqa: F401
from mech_faults.objects.faults.MechFaultRule import MechFaultRule  # noqa: F401
from mech_faults.objects.faults.MechFaultDerivation import MechFaultDerivation  # noqa: F401
from mech_faults.objects.faults.MechFaultCandidate import MechFaultCandidate  # noqa: F401
from mech_faults.objects.faults.MechFaultScore import MechFaultScore  # noqa: F401

MECH_FAULTS_CLASSES = [MechFaultRule, MechFaultDerivation, MechFaultCandidate, MechFaultScore]
