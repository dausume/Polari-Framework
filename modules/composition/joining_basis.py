"""
@module composition.joining_basis

join-1: the joining rows. The joint itself stays composition's InterfaceDefinition; these rows say which ways of holding
it are possible, by whose rules, and what a check found. Suite plan: JOINING_AND_WELDING_PLAN.md.

@consumers composition.composition_seed, composition.custom.joining, polariServer
"""
from composition.objects.joining import (  # noqa: F401
    JoinCriterion, JoinDetailClass, JoinEvaluation, JoinProcess, JoinProcessFact, JoinRequirement, JoinSource, JoinToolRequirement,
)
