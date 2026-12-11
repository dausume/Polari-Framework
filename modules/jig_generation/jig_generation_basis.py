"""
@module jig_generation.jig_generation_basis

The INDEX of jig_generation rows: classes live one-per-file under objects/jig/; this file re-exports them and names the
class list (arc jgn).
"""
from jig_generation.objects.jig._shared import (BUILD_STATUSES, MOUNT_KINDS, ROUTES, STAGES,  # noqa: F401
                                               SUPPORT_KINDS, VERDICTS)
from jig_generation.objects.jig.JigFamily import JigFamily  # noqa: F401
from jig_generation.objects.jig.JigStrategy import JigStrategy  # noqa: F401
from jig_generation.objects.jig.JigKnobSet import JigKnobSet  # noqa: F401
from jig_generation.objects.jig.JigDesign import JigDesign  # noqa: F401
from jig_generation.objects.jig.JigVariant import JigVariant  # noqa: F401
from jig_generation.objects.jig.JigWorkSupport import JigWorkSupport  # noqa: F401
from jig_generation.objects.jig.JigMountInterface import JigMountInterface  # noqa: F401

JIG_GENERATION_CLASSES = [JigFamily, JigStrategy, JigKnobSet, JigDesign, JigVariant, JigWorkSupport, JigMountInterface]
