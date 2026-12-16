"""
@cross-cutting
@module aquaponics.pot_system_api
@tags @xc:bindings

HTTP surface for bound pot systems (aqp-6):

  GET  /api/aquaponics/systems                    every system + refs
  GET  /api/aquaponics/systems/{name}/survival     survival verdict +
                                                   limiting factor
  POST /api/aquaponics/systems/{name}/impact       compute + persist
                                                   lifetime impact
                                                   (scoring reads it)

Environmental-impact SCORING of systems runs through the existing
context-scoring engine:
  GET /api/scoring/concepts/pot-environmental-impact/score

@consumers
  - aquaponics frontend (later) / scoring
@see /AQUAPONICS_MODULE_PLAN.md
"""

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.pot_system_basis import system_impact, system_survival


from aquaponics.custom import pot_system_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsSystemAPI(treeObject):
    """Bound pot-system survival + impact endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/systems'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/systems', self, suffix='systems')
            polServer.falconServer.add_route(
                '/api/aquaponics/systems/{name}/survival', self,
                suffix='survival')
            polServer.falconServer.add_route(
                '/api/aquaponics/systems/{name}/impact', self,
                suffix='impact')


    def on_get_systems(self, request, response):
        _answer(response, read.get_systems(self.manager, **_q(request, ())))

    def on_get_survival(self, request, response, name):
        _answer(response, read.get_survival(self.manager, name=name, **_q(request, ('name',))))

    def on_post_impact(self, request, response, name):
        _answer(response, read.post_impact(self.manager, name=name, payload=request.bounded_stream.read()))

    def on_get_impact(self, request, response, name):
        _answer(response, read.get_impact(self.manager, name=name, **_q(request, ('name',))))
