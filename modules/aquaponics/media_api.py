"""
@cross-cutting
@module aquaponics.media_api
@tags @xc:bindings

HTTP surface for soil / water / nutrient profiles (aqp-2):

  GET /api/aquaponics/nutrient-profiles/{name}/analyze  species vs
                                            typical ranges + N:P:K
  GET /api/aquaponics/soils/{name}/capacity  plant-available water +
                                            drainage + scales
  GET /api/aquaponics/waters/{name}/summary  state + source +
                                            dissolved gases + nutrient
                                            balance

Definitions are edited via standard CRUDE (object-coherence).

@consumers
  - aquaponics frontend (later phase)
@see /AQUAPONICS_MODULE_PLAN.md
"""

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.media_analysis import (
    analyze_nutrient_profile, soil_water_capacity, water_summary,
)


from aquaponics.custom import media_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsMediaAPI(treeObject):
    """Soil / water / nutrient analysis endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/media'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/nutrient-profiles/{name}/analyze',
                self, suffix='analyze')
            polServer.falconServer.add_route(
                '/api/aquaponics/soils/{name}/capacity', self,
                suffix='soil')
            polServer.falconServer.add_route(
                '/api/aquaponics/waters/{name}/summary', self,
                suffix='water')

    def on_get_analyze(self, request, response, name):
        _answer(response, read.get_analyze(self.manager, name=name, **_q(request, ('name',))))

    def on_get_soil(self, request, response, name):
        _answer(response, read.get_soil(self.manager, name=name, **_q(request, ('name',))))

    def on_get_water(self, request, response, name):
        _answer(response, read.get_water(self.manager, name=name, **_q(request, ('name',))))
