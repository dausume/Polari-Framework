"""
@module magnetics.magnet_core_seed

mat-3: magnetics' contribution to the ONE material model as seed pairs (new core materials, sections, values),
built from the option seed by magnetics.custom.material_core and upserted by name.

@consumers polariServer seed_pairs (MAGNETICS_SEED_PAIRS), magnetics manifest seedPairs
"""
from magnetics.custom.material_core import core_seed_pairs
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS

MAGNETICS_SEED_PAIRS = core_seed_pairs(SEED_MATERIAL_OPTIONS)
