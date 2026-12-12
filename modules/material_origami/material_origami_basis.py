"""
@module material_origami.material_origami_basis

The INDEX of material_origami rows: classes live one-per-file under objects/origami/; this file re-exports them and
names the class list (arc mor).
"""
from material_origami.objects.origami._shared import (BASIS_KINDS, BASIS_STATUSES, FOLD_ASSIGNMENTS,  # noqa: F401
                                                      JOINT_FAMILIES, LINE_PATTERN_KINDS, ROUTES, SHEET_KINDS,
                                                      SOURCE_LABELS, VERDICTS)
from material_origami.objects.origami.OrigamiLinePattern import OrigamiLinePattern  # noqa: F401
from material_origami.objects.origami.OrigamiFoldCapability import OrigamiFoldCapability  # noqa: F401
from material_origami.objects.origami.OrigamiJointType import OrigamiJointType  # noqa: F401
from material_origami.objects.origami.OrigamiJointCapability import OrigamiJointCapability  # noqa: F401
from material_origami.objects.origami.OrigamiSheet import OrigamiSheet  # noqa: F401
from material_origami.objects.origami.OrigamiFoldLine import OrigamiFoldLine  # noqa: F401
from material_origami.objects.origami.OrigamiUnit import OrigamiUnit  # noqa: F401
from material_origami.objects.origami.OrigamiAssembly import OrigamiAssembly  # noqa: F401
from material_origami.objects.origami.OrigamiJointInstance import OrigamiJointInstance  # noqa: F401
from material_origami.objects.origami.OrigamiDampingElement import OrigamiDampingElement  # noqa: F401
from material_origami.objects.origami.OrigamiCrushFuse import OrigamiCrushFuse  # noqa: F401

MATERIAL_ORIGAMI_CLASSES = [OrigamiLinePattern, OrigamiFoldCapability, OrigamiJointType, OrigamiJointCapability,
                            OrigamiSheet, OrigamiFoldLine, OrigamiUnit, OrigamiAssembly, OrigamiJointInstance,
                            OrigamiDampingElement, OrigamiCrushFuse]
