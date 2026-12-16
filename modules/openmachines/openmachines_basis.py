"""
@module openmachines.openmachines_basis

The INDEX of openmachines rows (arc ose, ose-4): classes live one-per-file under objects/open_design/; this file
re-exports them and names the class list.
"""
from openmachines.objects.open_design._shared import (ASSESS_STATES, FILE_FORMATS, FILE_ORIGINS,  # noqa: F401
                                                       GAS_DIRECTIONS, GAS_NAMES, GAS_PHYSICS, GAS_ROLES,
                                                       GAS_STATUSES, GVCS_CATEGORIES, GVCS_STAGES, PROJECT_KINDS,
                                                       PUBLISHERS, SPEC_BASES, SPEC_KINDS)
from openmachines.objects.open_design.OpenDesignProject import OpenDesignProject  # noqa: F401
from openmachines.objects.open_design.OpenDesignSpec import OpenDesignSpec  # noqa: F401
from openmachines.objects.open_design.OpenDesignFile import OpenDesignFile  # noqa: F401
from openmachines.objects.open_design.OpenDesignGasRole import OpenDesignGasRole  # noqa: F401
from openmachines.objects.open_design.MachinePriorityWeights import MachinePriorityWeights  # noqa: F401
from openmachines.objects.open_design.MachinePriority import MachinePriority  # noqa: F401
from openmachines.objects.open_design.MachineModuleGroup import MachineModuleGroup  # noqa: F401
from openmachines.objects.open_design.MachineModuleUse import MachineModuleUse  # noqa: F401
from openmachines.objects.open_design.MachineStockSection import MachineStockSection  # noqa: F401
from openmachines.objects.open_design.MachinePart import MachinePart  # noqa: F401
from openmachines.objects.open_design.MachinePartUse import MachinePartUse  # noqa: F401
from openmachines.objects.open_design.MachineCategory import MachineCategory  # noqa: F401
from openmachines.objects.open_design.MachineCategoryAssignment import MachineCategoryAssignment  # noqa: F401
from openmachines.objects.open_design.MachineModuleParameter import MachineModuleParameter  # noqa: F401
from openmachines.objects.open_design.MachineFootprint import MachineFootprint  # noqa: F401

OPENMACHINES_CLASSES = [OpenDesignProject, OpenDesignSpec, OpenDesignFile, OpenDesignGasRole, MachinePriorityWeights,
                        MachinePriority, MachineModuleGroup, MachineModuleUse,
                        MachineStockSection, MachinePart, MachinePartUse, MachineCategory,
                        MachineCategoryAssignment, MachineModuleParameter, MachineFootprint]
