"""
@cross-cutting
@module aquaponics.atmosphere_api
@tags @xc:bindings

HTTP surface for atmospheric conditions + gas exchange (aqp-5):

  GET /api/aquaponics/atmospheres/{name}/state   VPD, CO2 density,
                                                 light, findings
  GET /api/aquaponics/atmospheres/{name}/exchange?plant=...
                                                 plant↔air CO2/O2
                                                 coupling verdict

@consumers
  - aquaponics frontend (later) / aqp-6
@see /AQUAPONICS_MODULE_PLAN.md
"""

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.atmosphere_analysis import (
    atmosphere_state, environment_gas_exchange,
)


from aquaponics.custom import atmosphere_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsAtmosphereAPI(treeObject):
    """Atmospheric condition + gas-exchange endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/atmospheres'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/atmospheres/{name}/state', self,
                suffix='state')
            polServer.falconServer.add_route(
                '/api/aquaponics/atmospheres/{name}/exchange', self,
                suffix='exchange')

    def on_get_state(self, request, response, name):
        _answer(response, read.get_state(self.manager, name=name, **_q(request, ('name',))))

    def on_get_exchange(self, request, response, name):
        _answer(response, read.get_exchange(self.manager, name=name, **_q(request, ('name',))))
