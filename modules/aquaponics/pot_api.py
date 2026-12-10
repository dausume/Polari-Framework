"""
@cross-cutting
@module aquaponics.pot_api
@tags @xc:bindings

HTTP surface for pot geometry (aqp-1), PeersAPI pattern:

  GET  /api/aquaponics/pots                 every PotDefinition +
                                            its hole counts
  GET  /api/aquaponics/pots/{name}/validate the gravity + geometry
                                            report (findings name
                                            their knobs)
  POST /api/aquaponics/pots/{name}/generate-holes
                                            preview a valid hole set
                                            from tunable knobs (count,
                                            diameters, heights) — a
                                            PREVIEW, does not persist

Pots + holes are edited through standard CRUDE on PotDefinition /
PotHole rows (object-coherence).

@consumers
  - aquaponics frontend (later phase)
@see /AQUAPONICS_MODULE_PLAN.md
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.pot_geometry import generate_holes, validate_pot


from aquaponics.custom import pot_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsPotAPI(treeObject):
    """Pot geometry endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/pots'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/pots', self, suffix='pots')
            polServer.falconServer.add_route(
                '/api/aquaponics/pots/{name}/validate', self,
                suffix='validate')
            polServer.falconServer.add_route(
                '/api/aquaponics/pots/{name}/generate-holes', self,
                suffix='generate')


    def on_get_pots(self, request, response):
        _answer(response, read.get_pots(self.manager, **_q(request, ())))

    def on_get_validate(self, request, response, name):
        _answer(response, read.get_validate(self.manager, name=name, **_q(request, ('name',))))

    def on_post_generate(self, request, response, name):
        _answer(response, read.post_generate(self.manager, name=name, payload=request.bounded_stream.read()))
