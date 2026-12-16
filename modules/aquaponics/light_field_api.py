"""
@cross-cutting
@module aquaponics.light_field_api
@tags @xc:bindings

HTTP surface for plant-growth-sim phase 8 (2026-07-15) — the direct-
light field engine (aquaponics/custom/light_field.py). Read-only diagnostics;
the actual growth-rate effect happens automatically inside
advance_growth() when a planting's bound PotSystemDefinition names a
light_source_name — these endpoints are for INSPECTING that
computation, not triggering it.

  GET  /api/aquaponics/plantings/{name}/light-absorption
        the full per-bone + per-part absorbed-PPFD breakdown for a
        planting, against its own bound system's light source (or an
        explicit override via ?lightSource=<name>).
  GET  /api/aquaponics/light-spectra/{name}/ppfd
        a spectrum's real computed PPFD at a given broadband
        intensity — the "how much usable light does this spectrum
        actually deliver" diagnostic. Query: ?intensityWm2=<n>
        (default 1000, roughly full outdoor sun).

@consumers
  - aquaponics frontend (a future light-source editor / diagnostic
    view, not yet built)
@see /AQUAPONICS_POT_SHAPE_PLAN.md phase 8
"""

from objectTreeDecorators import treeObject, treeObjectInit
from aquaponics.custom.light_field import _named, per_part_absorption, spectrum_ppfd


from aquaponics.custom import light_field_read as read
from aquaponics.custom.light_field_read import _not_found_or_bad  # noqa: F401  (moved; importers keep the old path)
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class AquaponicsLightFieldAPI(treeObject):
    """Plant-growth-sim phase 8 diagnostic endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/aquaponics/light-field'
        if polServer is not None:
            polServer.falconServer.add_route(
                '/api/aquaponics/plantings/{name}/light-absorption',
                self, suffix='light_absorption')
            polServer.falconServer.add_route(
                '/api/aquaponics/light-spectra/{name}/ppfd', self,
                suffix='ppfd')

    def on_get_light_absorption(self, request, response, name):
        _answer(response, read.get_light_absorption(self.manager, name=name, **_q(request, ('name',))))

    def on_get_ppfd(self, request, response, name):
        _answer(response, read.get_ppfd(self.manager, name=name, **_q(request, ('name',))))
