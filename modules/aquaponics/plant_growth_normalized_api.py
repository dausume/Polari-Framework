"""
@cross-cutting
@module aquaponics.plant_growth_normalized_api
@tags @xc:bindings

HTTP surface for plant-growth-sim phase 1 (2026-07-15) — the
free-soil/constrained-limits stages, the per-part PotPlanting instance
state, and the animation-bones skeleton generator. Read endpoints only
except /advance (the one state-mutating action, matching aqp-8's own
grow/advance-style POST convention) — everything else is a pure
derived read over plant_growth_normalized.py / plant_skeleton.py, no
new business logic here.

  GET  /api/aquaponics/plants/{name}/free-soil-constants
        Stage 1 — species' unconfined reference maximums, per part.
  GET  /api/aquaponics/pots/{name}/plants/{plant_name}/constrained-limits
        Stage 2 — Stage 1 run through this pot's real geometry;
        the survives/declines verdict + a per-part ceiling.
  GET  /api/aquaponics/plantings/{name}
        one PotPlanting's current state: overall + per-part
        normalized growth, and both SHAPE-equation profiles
        (current_root_profile / current_canopy_profile).
  POST /api/aquaponics/plantings/{name}/advance
        {"dtDays", "waterSupplyFactor"?, "soilSupplyFactor"?} ->
        advances every part's normalized growth by dtDays of real
        time and persists it (the one mutating action here).
  GET  /api/aquaponics/plantings/{name}/skeleton
        the animation-bones vector graph (plant_skeleton.
        generate_skeleton) — ready to feed a future pot-plant
        SimSpace geometry, same "live-computed" pattern as
        aquaponics.custom.hydraulics.water_slice_mesh. Query:
        ?maxGenerations=<n>&maxBones=<n>
  GET  /api/aquaponics/plantings/{name}/stress
        phase 7 — every part's per-stress-type breakdown (Liebig's-
        Law-combined) against the planting's bound PotSystemDefinition
        (PotPlanting.system_name) — the diagnostic view for "how are
        these equations behaving for this part, right now."
  GET  /api/aquaponics/stress-curves/{name}/sweep
        phase 7 — Tier-A trapezoid curves only: samples factor-vs-
        input across the curve's own [min, max] range, independent of
        any live data row — the "look through and evaluate how these
        are functioning" curve-shape diagnostic. Query:
        ?steps=<n> (default 20). Tier-B (equation_ref set) curves
        refuse here — sweep those via the no-code matrix-equation
        editor's own run-overlay instead (see plant_stress.sweep_curve
        docstring for why this isn't duplicated).

@consumers
  - aquaponics frontend (a future pot-plant SimSpace geometry view,
    not yet built)
@see /AQUAPONICS_POT_SHAPE_PLAN.md phase 6
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.plant_growth_normalized_basis import (
    _named, advance_growth, constrained_limits, current_canopy_profile,
    current_root_profile, free_soil_constants, overall_normalized_growth,
)
from aquaponics.custom.plant_skeleton import (
    DEFAULT_MAX_BONES, DEFAULT_MAX_GENERATIONS, generate_skeleton,
)
from aquaponics.plant_stress_basis import (
    combined_stress_factor, part_stress_factors, sweep_curve,
)


from aquaponics.custom import plant_growth_normalized_read as read
from aquaponics.custom.plant_growth_normalized_read import _not_found_or_bad  # noqa: F401  (moved; importers keep the old path)
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsPlantGrowthNormalizedAPI(treeObject):
    """Plant-growth-sim phase 1 endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/plant-growth-normalized'
        if polServer is not None:
            # Falcon's compiled router requires the SAME field name for
            # every route sharing a trie node — 'plants/{name}/...' and
            # 'pots/{name}/...' already exist (plant_api.py, pot_api.py,
            # hydraulics_api.py), so both outer segments here MUST also
            # be {name}, not {plant_name}/{pot_name}, or add_route raises
            # falcon.routing.compiled.UnacceptableRouteError at boot.
            polServer.falconServer.add_route(
                '/api/aquaponics/plants/{name}/'
                'free-soil-constants', self, suffix='free_soil')
            polServer.falconServer.add_route(
                '/api/aquaponics/pots/{name}/plants/{plant_name}/'
                'constrained-limits', self, suffix='constrained')
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}', self,
                suffix='planting')
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}/advance', self,
                suffix='advance')
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}/skeleton', self,
                suffix='skeleton')
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}/stress', self,
                suffix='stress')
            polServer.falconServer.add_route(
                '/api/aquaponics/stress-curves/{name}/sweep', self,
                suffix='sweep')

    def on_get_free_soil(self, request, response, name):
        _answer(response, read.get_free_soil(self.manager, name=name, **_q(request, ('name',))))

    def on_get_constrained(self, request, response, name, plant_name):
        _answer(response, read.get_constrained(self.manager, name=name, plant_name=plant_name, **_q(request, ('name', 'plant_name'))))

    def on_get_planting(self, request, response, name):
        _answer(response, read.get_planting(self.manager, name=name, **_q(request, ('name',))))

    def on_post_advance(self, request, response, name):
        _answer(response, read.post_advance(self.manager, name=name, payload=request.bounded_stream.read()))

    def on_get_skeleton(self, request, response, name):
        _answer(response, read.get_skeleton(self.manager, name=name, **_q(request, ('name',))))

    def on_get_stress(self, request, response, name):
        _answer(response, read.get_stress(self.manager, name=name, **_q(request, ('name',))))

    def on_get_sweep(self, request, response, name):
        _answer(response, read.get_sweep(self.manager, name=name, **_q(request, ('name',))))
