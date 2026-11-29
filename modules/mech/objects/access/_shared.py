"""@module mech.objects.access._shared — what the tool-access rows share (vocabularies).
DATA_MODEL_ALIGNMENT_PLAN §1a "Tool access is per user, not per tool", EMBEDDED_PLAN_SET_REVIEW_R1 R-9 / R-10,
slice dma-6."""

#: ToolAccess.access_kind (DATA_MODEL_ALIGNMENT_PLAN §1a table).
ACCESS_KINDS = ('owned', 'shared-access', 'self-manufacturable', 'purchasable', 'catalog')

#: ToolAccess.state for an owned tool. The plan's four (unassembled / commissioning / operational / down), `ready`
#: as a synonym of operational, and `unconfirmed` for an owned tool whose state nobody has stated yet (the SV08,
#: D-dma-3 "state to confirm"): it is NOT counted as usable now.
OWNED_STATES = ('operational', 'ready', 'commissioning', 'in-parts', 'partly-assembled', 'unassembled', 'down',
                'unconfirmed')

#: Readiness of a tool or asset, in plain words (Dustin 2026-11-28: "have a status for Readiness of different
#: tools/assets, and have one of those be 'in parts, no assembly yet'"). ToolAccess.state holds the key. `unassembled`
#: is kept as an older spelling of `in-parts`, and `ready` of `operational`; nothing seeded before is invalidated.
READINESS = {
    'in-parts': 'In parts, no assembly yet',
    'partly-assembled': 'Partly assembled',
    'commissioning': 'Assembled, being set up and tested',
    'operational': 'Working',
    'down': 'Was working, currently broken',
    'unconfirmed': 'Nobody has stated its state',
    'unassembled': 'In parts, no assembly yet',
    'ready': 'Working',
}

#: Owned states usable in the `now` scenario.
READY_STATES = ('operational', 'ready')

#: Feasibility scenarios, each widening the one before it (cumulative, in this order):
#:   now                 owned tools in a READY state + shared-access tools whose sign-offs are all held
#:   after-sign-offs     + shared-access tools needing a sign-off not held (each named)
#:   once-built          + owned tools not in a READY state (unassembled kit, commissioning, down, unconfirmed)
#:   after-buying        + purchasable tools
#:   after-making-tools  + self-manufacturable tools
#: `catalog` access is in no scenario: it answers "which tool would" (the tool gap) only.
SCENARIOS = ('now', 'after-sign-offs', 'once-built', 'after-buying', 'after-making-tools')

#: AccessProfile.route_policy (DATA_MODEL_ALIGNMENT_PLAN §1a "Default route policy"):
#:   makerspace-first  fewest pieces wins, so a makerspace's larger bed is used wherever it helps; on equal pieces
#:                     the owned machine is the choice (no travel) -- the plan's "owned printers are the fallback,
#:                     or the choice when the part fits them equally well"
#:   owned-first       an owned machine whenever one can make the part at all; others only when none can
ROUTE_POLICIES = ('makerspace-first', 'owned-first')
