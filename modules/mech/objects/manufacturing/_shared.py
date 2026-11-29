"""@module mech.objects.manufacturing._shared — what the manufacturing capability rows share (vocabularies).
DATA_MODEL_ALIGNMENT_PLAN §1a (F2), EMBEDDED_PLAN_SET_REVIEW_R1 R-7 / R-11, slice dma-3."""

from composition.objects.routing._shared import OPERATION_KINDS as _ROUTING_KINDS

#: What a capability does to a part. The first four are composition's routing operation kinds (one vocabulary,
#: not a copy); `procure` is a supplier offering modelled as a capability (R-11): its limits are the sizes,
#: cut-to-length, tolerance and lead time the supplier offers.
OPERATION_KINDS = tuple(dict.fromkeys(tuple(_ROUTING_KINDS) + ('procure',)))

#: Examples of `process` names, not a closed list (a new tool names its own process).
PROCESS_EXAMPLES = ('fdm-print', 'saw-cut', 'drill', 'tap', 'hand-assembly', 'torque-driver')

#: ManufacturingLimit.group. The four groups of §1a, plus `lead-time` (procure rows, R-11), `force-torque`
#: (drivers, presses) kept for later slices, and `rate` (Dustin 2026-11-29, "go with your recommendations": a
#: process rate of the device, e.g. key deposition_rate_g_per_h, read by mech-bom-cost's print-time account).
LIMIT_GROUPS = ('material', 'dimension', 'scale', 'tolerance', 'lead-time', 'force-torque', 'rate')

#: ManufacturingLimit.kind: a number (`value`), an interval (`low` .. `high`, e.g. a temperature window) or
#: text (`text_value`: a material name, a fit class, an orientation list).
LIMIT_KINDS = ('value', 'range', 'text')

#: ManufacturingLimit.basis (derive-or-cite; same words as MaterialPropertyValue.basis).
BASES = ('cited', 'measured', 'derived', 'knob', 'undetermined')

#: A limit counts as cited only with one of these bases, a non-empty source and is_prior False
#: (materialsScience.material_coverage.TRUSTED uses the same pair).
TRUSTED_BASES = ('measured', 'cited')
