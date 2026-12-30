"""
@module magnetics.magnet_core_seed

mat-3: magnetics' contribution to the ONE material model as seed pairs (new core materials, sections, values),
built from the option seed by magnetics.custom.material_core and upserted by name.

@consumers polariServer seed_pairs (MAGNETICS_SEED_PAIRS), magnetics manifest seedPairs
"""
from magnetics.custom.material_core import core_seed_pairs
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS

MAGNETICS_SEED_PAIRS = core_seed_pairs(SEED_MATERIAL_OPTIONS)

# arc mcl: magnetic behaviour classes, profiles, motor part slots, composite rules + their analyses
from magnetics.magnetic_class_seed import MAGNETIC_CLASS_SEED_PAIRS  # noqa: E402
MAGNETICS_SEED_PAIRS = list(MAGNETICS_SEED_PAIRS) + MAGNETIC_CLASS_SEED_PAIRS
from magnetics.magnetics_read_seed import MAGNETICS_READ_SEED_PAIRS  # noqa: E402  (cea-3, 2026-12-09)
MAGNETICS_SEED_PAIRS = list(MAGNETICS_SEED_PAIRS) + MAGNETICS_READ_SEED_PAIRS
# pms-1 (2026-12-22): the hard-soft hybrid ceiling as an analysis row
from polariNoCode.analysis_calls import AnalysisDefinition  # noqa: E402
from magnetics.custom.hybrid_bound import SEED_HYBRID_ANALYSES  # noqa: E402
MAGNETICS_SEED_PAIRS = list(MAGNETICS_SEED_PAIRS) + [('AnalysisDefinition', AnalysisDefinition, SEED_HYBRID_ANALYSES)]
# pms-3 (2026-12-22): which press tier a material needs
from magnetics.custom.press_tiers import SEED_PRESS_TIER_ANALYSES  # noqa: E402
MAGNETICS_SEED_PAIRS = list(MAGNETICS_SEED_PAIRS) + [('AnalysisDefinition', AnalysisDefinition, SEED_PRESS_TIER_ANALYSES)]
