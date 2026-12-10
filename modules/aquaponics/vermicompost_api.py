"""
@cross-cutting
@module aquaponics.vermicompost_api
@tags @xc:bindings

HTTP surface for aqp-7 vermicompost enrichment:

  GET  /api/aquaponics/compost-bins/{name}/release
        the bed's steady soluble release profile (no flow yet).
  POST /api/aquaponics/compost-loops/{name}/simulate
        body {mode?, hours?} -> per-species enrichment timeline +
        cycle-averaged + pulse peaks + limiting factor; PERSISTS a
        snapshot to enrichment_result_json (saveInstanceInDB).
  GET  /api/aquaponics/compost-loops/{name}/compare-modes?hours=..
        direct vs periodic side by side + an evidence-bearing
        recommendation (knobs-and-suggestions).
  GET  /api/aquaponics/compost-loops/{name}/enriched-water?hours=..
        the enriched water profile the coupled pot draws (base vs
        uplift vs enriched).

Bins / profiles / loops are edited through standard CRUDE
(object-coherence).

@consumers
  - aquaponics frontend (later); scoring via enrichment_result_json
@see /AQUAPONICS_PHASE2_PLAN.md §aqp-7
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.vermicompost_analysis import (
    compare_modes, enriched_water_profile, simulate_enrichment,
    steady_release,
)


from aquaponics.custom import vermicompost_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsCompostAPI(treeObject):
    """aqp-7 vermicompost endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/compost-bins'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/compost-bins/{name}/release', self,
                suffix='release')
            polServer.falconServer.add_route(
                '/api/aquaponics/compost-loops/{name}/simulate', self,
                suffix='simulate')
            polServer.falconServer.add_route(
                '/api/aquaponics/compost-loops/{name}/compare-modes',
                self, suffix='compare')
            polServer.falconServer.add_route(
                '/api/aquaponics/compost-loops/{name}/enriched-water',
                self, suffix='enriched')


    def on_get_release(self, request, response, name):
        _answer(response, read.get_release(self.manager, name=name, **_q(request, ('name',))))

    def on_post_simulate(self, request, response, name):
        _answer(response, read.post_simulate(self.manager, name=name, payload=request.bounded_stream.read()))

    def on_get_compare(self, request, response, name):
        _answer(response, read.get_compare(self.manager, name=name, **_q(request, ('name',))))

    def on_get_enriched(self, request, response, name):
        _answer(response, read.get_enriched(self.manager, name=name, **_q(request, ('name',))))
