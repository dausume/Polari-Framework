"""@module plant_composites.objects.composite._shared - vocabularies the plant-composite rows share (arc bpc).

Plan: suite AI-Notes/plans/BINDERLESS_PLANT_COMPOSITES_PLAN.md (rulings D-bpc-1..8), research
BINDERLESS_PLANT_COMPOSITES_RESEARCH.md, evidence BINDERLESS_PROCESS_RULES_EVIDENCE.md (all 2026-12-10).
"""
import json

#: how solid a number or claim is (research report labels). 'via-review' = demonstrated, read through a review only
EVIDENCE = ('demonstrated', 'via-review', 'unverified', 'estimate', 'gap')
#: a feedstock's standing. 'excluded' rows are kept so a check can say WHY (D-bpc-7)
FEEDSTOCK_STATUSES = ('candidate', 'gap', 'excluded')
#: the role a feedstock plays in a board
FEEDSTOCK_ROLES = ('self-bonding-matrix', 'reinforcement', 'interlayer-powder', 'bulk-core', 'face-veneer')
#: process-limit families (D-bpc-4 straw / grass setpoint is lower than wood)
SETPOINT_FAMILIES = ('wood', 'straw-grass', 'any')
#: panel architectures (plan §4)
ARCHITECTURES = ('random-fibre', 'oriented-fibre', 'cross-laminated', 'hybrid-mineral', 'graded', 'veneer-faced')
#: how a byproduct is handled (D-bpc-8)
BYPRODUCT_VERDICTS = ('allowed-captured', 'allowed-under-limit', 'unproven', 'must-not-produce')
#: how a limit stands
LIMIT_STATUSES = ('ruled', 'ruled-numbers-proposed', 'proposed', 'open')
#: verdicts, worst first
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
PROV = 'bpc-1'
CHECKED = '2026-12-11'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
