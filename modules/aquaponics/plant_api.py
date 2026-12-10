"""
@cross-cutting
@module aquaponics.plant_api
@tags @xc:bindings

HTTP surface for per-part plant analysis (aqp-4):

  GET /api/aquaponics/plants                    every plant + its parts
  GET /api/aquaponics/plants/{name}/capture     permanent carbon +
                                                nutrient capture, per
                                                part by volume
  GET /api/aquaponics/plants/{name}/budget      net CO2/O2 + nutrient
                                                flux, survival bands,
                                                lifetime estimate

Plants + parts are edited via CRUDE (object-coherence).

@consumers
  - aquaponics frontend (later phase) / aqp-6 scoring
@see /AQUAPONICS_MODULE_PLAN.md
"""

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.plant_analysis import (
    plant_gas_nutrient_budget, plant_lifetime_capture,
)


from aquaponics.custom import plant_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsPlantAPI(treeObject):
    """Per-part plant analysis endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/plants'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/plants', self, suffix='plants')
            polServer.falconServer.add_route(
                '/api/aquaponics/plants/{name}/capture', self,
                suffix='capture')
            polServer.falconServer.add_route(
                '/api/aquaponics/plants/{name}/budget', self,
                suffix='budget')


    def on_get_plants(self, request, response):
        _answer(response, read.get_plants(self.manager, **_q(request, ())))

    def on_get_capture(self, request, response, name):
        _answer(response, read.get_capture(self.manager, name=name, **_q(request, ('name',))))

    def on_get_budget(self, request, response, name):
        _answer(response, read.get_budget(self.manager, name=name, **_q(request, ('name',))))
