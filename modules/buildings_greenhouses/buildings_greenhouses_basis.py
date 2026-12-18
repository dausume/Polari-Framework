"""
@module buildings_greenhouses.buildings_greenhouses_basis

The INDEX of buildings_greenhouses rows (arc bld).

@consumers buildings_greenhouses.buildings_greenhouses_seed, polariServer
"""
from buildings_greenhouses.objects.greenhouse import GreenhouseModel, GreenhouseModule  # noqa: F401

BUILDINGS_GREENHOUSES_CLASSES = [GreenhouseModel, GreenhouseModule]
