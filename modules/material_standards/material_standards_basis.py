"""
@module material_standards.material_standards_basis

The INDEX of material_standards rows (design §7): classes live one-per-file under objects/standard/; this file re-exports
them and names the class list (arc msd).
"""
from material_standards.objects.standard._shared import (BASES, CHECK_KINDS, EDITION_STATUSES,  # noqa: F401
                                                          READ_STATUSES, STANDARD_KINDS, VERDICTS, WORDING)
from material_standards.objects.standard.MaterialUseStandard import MaterialUseStandard  # noqa: F401
from material_standards.objects.standard.MaterialUseStandardEdition import MaterialUseStandardEdition  # noqa: F401
from material_standards.objects.standard.MaterialUseContext import MaterialUseContext  # noqa: F401
from material_standards.objects.standard.MaterialUseRequirement import MaterialUseRequirement  # noqa: F401
from material_standards.objects.standard.MaterialUseEvidence import MaterialUseEvidence  # noqa: F401
from material_standards.objects.standard.MaterialUseAssignment import MaterialUseAssignment  # noqa: F401

MATERIAL_STANDARDS_CLASSES = [MaterialUseStandard, MaterialUseStandardEdition, MaterialUseContext,
                              MaterialUseRequirement, MaterialUseEvidence, MaterialUseAssignment]
