"""
@module mech_axis_specs.mech_axis_specs_basis

The INDEX of mech_axis_specs rows (arc mas-1): classes live one-per-file under objects/axis/.
"""
from mech_axis_specs.objects.axis.MechMotionSpec import MechMotionSpec  # noqa: F401
from mech_axis_specs.objects.axis.MechAxisConcept import MechAxisConcept  # noqa: F401
from mech_axis_specs.objects.axis.MechConceptElement import MechConceptElement  # noqa: F401
from mech_axis_specs.objects.axis.MechCandidateMatch import MechCandidateMatch  # noqa: F401
from mech_axis_specs.objects.axis.MechLockKind import MechLockKind  # noqa: F401
from mech_axis_specs.objects.axis.MechLockDesign import MechLockDesign  # noqa: F401
from mech_axis_specs.objects.axis.MechLiftRoute import MechLiftRoute  # noqa: F401
from mech_axis_specs.objects.axis.MechRouteFit import MechRouteFit  # noqa: F401
from mech_axis_specs.objects.axis.MechSpeedLimiter import MechSpeedLimiter  # noqa: F401
from mech_axis_specs.objects.axis.MechRollingPair import MechRollingPair  # noqa: F401
from mech_axis_specs.objects.axis.MechTransferRoute import MechTransferRoute  # noqa: F401
from mech_axis_specs.objects.axis.MechLiftSequence import MechLiftSequence  # noqa: F401
from mech_axis_specs.objects.axis.MechDriveOption import MechDriveOption  # noqa: F401
from mech_axis_specs.objects.axis.MechScaleStudy import MechScaleStudy  # noqa: F401
from mech_axis_specs.objects.axis.MechTensionTest import MechTensionTest  # noqa: F401
from mech_axis_specs.objects.axis.MechGantryFrame import MechGantryFrame  # noqa: F401

MECH_AXIS_SPECS_CLASSES = [MechMotionSpec, MechAxisConcept, MechConceptElement, MechCandidateMatch, MechLockKind,
                           MechLockDesign, MechLiftRoute, MechRouteFit,
                           MechSpeedLimiter, MechRollingPair, MechTransferRoute, MechLiftSequence,
                           MechDriveOption, MechScaleStudy, MechTensionTest, MechGantryFrame]
