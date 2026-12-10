"""
@cross-cutting
@module aquaponics.water_batch_api
@tags @xc:bindings

HTTP surface for plant-growth-sim phase 10 (2026-07-15) — water
batching + real nutrient uptake. Read-only diagnostics; the actual
growth-rate effect happens automatically inside advance_growth() when
a planting's bound PotSystemDefinition names a
water_batch_schedule_name — these endpoints are for INSPECTING that
resolution, not triggering it.

  GET  /api/aquaponics/water-batches/{name}/active?elapsedDays=<n>
        which batch (and WaterDefinition) governs a pot at a given
        elapsed time — sweep this over a range to see a full cycle.
  GET  /api/aquaponics/plantings/{name}/nutrient-availability
        the real per-species Liebig breakdown for a planting's
        CURRENT active water source (batch-resolved if a schedule is
        bound, else the system's static water_name).

@consumers
  - aquaponics frontend (a future water-schedule editor/diagnostic
    view, not yet built)
@see /AQUAPONICS_POT_SHAPE_PLAN.md phase 10
"""

from datetime import datetime, timezone

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.nutrient_uptake import _named, nutrient_availability_factor
from aquaponics.water_batch_basis import active_batch


from aquaponics.custom import water_batch_read as read
from aquaponics.custom.water_batch_read import _not_found_or_bad  # noqa: F401  (moved; importers keep the old path)
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsWaterBatchAPI(treeObject):
    """Plant-growth-sim phase 10 diagnostic endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/water-batch'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/water-batches/{name}/active', self,
                suffix='active')
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}/nutrient-availability',
                self, suffix='nutrient_availability')

    def on_get_active(self, request, response, name):
        _answer(response, read.get_active(self.manager, name=name, **_q(request, ('name',))))

    def on_get_nutrient_availability(self, request, response, name):
        _answer(response, read.get_nutrient_availability(self.manager, name=name, **_q(request, ('name',))))
