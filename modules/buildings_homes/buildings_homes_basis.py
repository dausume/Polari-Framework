"""
@module buildings_homes.buildings_homes_basis

The INDEX of buildings_homes rows (arc bld).

@consumers buildings_homes.buildings_homes_seed, polariServer
"""
from buildings_homes.objects.home import HomeModel  # noqa: F401

BUILDINGS_HOMES_CLASSES = [HomeModel]
