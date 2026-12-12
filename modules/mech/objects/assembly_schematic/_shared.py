"""
@module mech.objects.assembly_schematic._shared

arc msc (MECH_ASSEMBLY_SCHEMATICS_PLAN, Dustin 2026-12-09): the ASSEMBLY SCHEMATIC - which parts join to which, how, and
in what order - with its components, ports and checks. Facet-prefixed `Assembly*` (facet-prefix rule); each row points at
the unprefixed composition bridge (CompositionNode, InterfaceDefinition) so the same node can carry an electronic and a
mechanical schematic component beside this one. Paired concepts: §3b of the plan.
"""
PROV = 'msc-1'
#: a component's solve state, the same words as the electronic SchematicComponent (hwnocode)
SOLVE_STATES = ('unsolved', 'solved', 'blocked', 'stale')
#: a check's status, the same words as SchematicComponentCheck
CHECK_STATUSES = ('placed', 'not-needed', 'needed', 'ok', 'warn', 'refuse', 'undetermined')
