"""
@cross-cutting
@module aquaponics.plant_growth_simplified_api
@tags @xc:bindings

HTTP surface for the SIMPLIFIED/AGGREGATE growth model (renamed +
rebuilt 2026-07-15 — see aquaponics/custom/plant_growth_simplified.py's own
module docstring for the full "one real model + a distilled aggregate
wrapper" design):

  POST /api/aquaponics/plants/{name}/grow
        body {days?, dtDays?, supplyFactor?, supplyFactorByPart?,
        count?} -> per-part volume trajectory (evaluated directly from
        the real detailed model's closed-form curve, no per-tick
        iteration) + survival verdict + the abstract interaction
        estimate. count scales the result across a POPULATION of
        identical individuals.
  GET  /api/aquaponics/plants/{name}/interactions?days=..
        the volume-based interaction estimate at the end of a nominal
        (unconstrained) grow run — an ABSTRACT prior, not the real
        computed transport (see aquaponics.plant_growth_normalized_basis.
        transport_factor for that).

Growth-rate CONSTANTS are edited through standard CRUDE on
PlantGrowthModel rows, same as before — this endpoint just reads them
via the detailed model now instead of duplicating its own lookup.

@consumers
  - aquaponics frontend (later); mass/aggregate-scale scoring reads
@see /AQUAPONICS_POT_SHAPE_PLAN.md phase 9
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.plant_growth_simplified import grow


from aquaponics.custom import plant_growth_simplified_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsPlantGrowthSimplifiedAPI(treeObject):
    """Simplified/aggregate growth endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/plants'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/plants/{name}/grow', self,
                suffix='grow')
            polServer.falconServer.add_route(
                '/api/aquaponics/plants/{name}/interactions', self,
                suffix='interactions')

    def on_post_grow(self, request, response, name):
        _answer(response, read.post_grow(self.manager, name=name, payload=request.bounded_stream.read()))

    def on_get_interactions(self, request, response, name):
        _answer(response, read.get_interactions(self.manager, name=name, **_q(request, ('name',))))
