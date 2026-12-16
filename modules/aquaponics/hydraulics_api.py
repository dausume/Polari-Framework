"""
@cross-cutting
@module aquaponics.hydraulics_api
@tags @xc:bindings

HTTP surface for aqp-3 pot hydraulics:

  GET  /api/aquaponics/hydraulics/capability
        engine presence (local skfem / worker / reservoir-only) —
        honest when absent.
  GET  /api/aquaponics/pots/{name}/drains
        the headline drains-by-gravity verdict + findings. Query:
        ?soil=<name>&water_level_mm=<mm>&fidelity=fem|reservoir
  POST /api/aquaponics/hydraulics/head-field
        {"pot", "soil", "water_level_mm"?, "refine"?} -> the full
        per-node head field (fem fidelity; refuses honestly when no
        solver is reachable — the reservoir model has no field).
  GET  /api/aquaponics/pots/{name}/water-slice
        aquaponics-pot-shape phase 3: a 3-D-positioned triangulated
        mesh of the steady head field, in the same coordinate frame
        the pot's own wall/soil/hole meshes render in — ready to feed
        straight into the frontend's water-flow visualization. Query:
        ?soil=<name>&waterLevelMm=<mm>&refine=<n>

@consumers
  - aquaponics frontend (later phase); aqp-7/aqp-8 couplings
@see /AQUAPONICS_PHASE2_PLAN.md, /AQUAPONICS_POT_SHAPE_PLAN.md (phase 3)
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.hydraulics import (
    build_darcy_payload, run_hydraulics, water_slice_mesh,
)


from aquaponics.custom import hydraulics_read as read
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsHydraulicsAPI(treeObject):
    """aqp-3 hydraulics endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/hydraulics'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/hydraulics/capability', self,
                suffix='capability')
            polServer.falconServer.add_route(
                '/api/aquaponics/pots/{name}/drains', self,
                suffix='drains')
            polServer.falconServer.add_route(
                '/api/aquaponics/hydraulics/head-field', self,
                suffix='headfield')
            polServer.falconServer.add_route(
                '/api/aquaponics/pots/{name}/water-slice', self,
                suffix='water_slice')

    def on_get_capability(self, request, response):
        _answer(response, read.get_capability(self.manager, **_q(request, ())))

    def on_get_drains(self, request, response, name):
        _answer(response, read.get_drains(self.manager, name=name, **_q(request, ('name',))))

    def on_post_headfield(self, request, response):
        _answer(response, read.post_headfield(self.manager, payload=request.bounded_stream.read()))

    def on_get_water_slice(self, request, response, name):
        _answer(response, read.get_water_slice(self.manager, name=name, **_q(request, ('name',))))
