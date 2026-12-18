"""@module composition.objects.joining._shared - the words the joining rows share (arc join)."""

JOIN_FAMILIES = ('arc-weld', 'resistance-weld', 'friction-weld', 'beam-weld', 'braze', 'bolt', 'rivet', 'seam', 'adhesive')
JOINT_FORMS = ('butt', 'fillet-t', 'lap', 'corner', 'cruciform', 'end-to-end', 'stud')
CHECK_KINDS = ('limit', 'pair-listed', 'fatigue-damage')
QUANTITIES = ('gap_mm', 'mismatch_mm', 'peaking_deg', 'carbon_equivalent', 'material_pair',
              'throat_stress_mpa', 'fatigue_damage')
#: where a fatigue stress acts: in the joined part beside the weld, or on the weld's own throat
STRESS_AT = ('member', 'throat')
LOAD_DIRECTIONS = ('transverse', 'longitudinal')
TOOL_KINDS = ('machine', 'force', 'power', 'speed', 'consumable', 'tooling', 'inspection', 'record')
#: what ranking reads about a process beyond its life (join-4), and the levels of each, best first
FACT_ASPECTS = ('flaw-detection', 'repair')
FACT_LEVELS = {'flaw-detection': ('non-destructive', 'destructive-only'), 'repair': ('in-place', 'remake')}
#: did the run finish? A design that fails its criteria is still 'completed' (Dustin 2026-12-17, D-join-2).
RUN_STATUSES = ('completed', 'refused', 'error')
#: what a criterion says about the design, worst first
VERDICTS = ('fails', 'unknown', 'meets', 'not-applicable')
#: the row and column names of IS 15728 (= ISO 15620) Annex C, plus nothing of ours
MATERIAL_GROUPS = (
    'aluminium and aluminium alloys', 'aluminium PM', 'cast iron', 'hard metal, tool steel', 'copper and copper alloys',
    'magnesium and magnesium alloys', 'molybdenum PM', 'nickel and nickel alloys', 'nickel alloys PM', 'niobium',
    'steel, unalloyed', 'steel, low-alloyed', 'steel, high-alloyed (ferritic)', 'steel, high-alloyed (austenitic)',
    'steel casting', 'steel PM', 'free cutting steel', 'titanium and titanium alloys', 'tungsten PM', 'tungsten copper PM')
