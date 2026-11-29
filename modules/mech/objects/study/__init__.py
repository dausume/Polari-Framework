"""
@module mech.objects.study

The beam strategy study rows of mech, one class per file: MechBeamStudy (one study of one beam duty at one input
revision) and MechBeamStrategyResult (one strategy's kept result in that study). mech-beam-strategy-study,
EMBEDDED_PLAN_SET_REVIEW_R1 §8 (Dustin 2026-11-28: "try multiple strategies ... and keep the different results").
"""
from mech.objects.study.MechBeamStudy import MechBeamStudy  # noqa: F401
from mech.objects.study.MechBeamStrategyResult import MechBeamStrategyResult  # noqa: F401
