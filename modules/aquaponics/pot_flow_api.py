"""Polari aquaponics endpoints for modular hardware and reduced tower studies."""

from pathlib import Path
import json
from aquaponics.custom.pot_flow_geometry import named, rows, geometry, hydraulic_family
from moduleService.module_loading import feature_available
from aquaponics.custom.tower_flow import compare, run
import falcon


def expose_parts(manager):
    """Mech consumes the generic provider; it never imports aquaponics."""
    providers = vars(manager).setdefault("_assembly_bench_providers", {})

    def provide(catalog):
        from aquaponics.custom.pot_components import build

        for variant in rows(manager, "PotFlowVariant"):
            try:
                _, assembly = build(manager, variant)
            except (ValueError, TypeError, AttributeError, KeyError):
                # Editable drafts can be incomplete. A direct variant request reports the error.
                continue
            assembly.register(catalog)

    providers["aquaponics"] = provide


from aquaponics.custom import pot_flow_read as read
from aquaponics.custom.pot_flow_read import hardware  # noqa: F401  (moved; importers keep the old path)
from aquaponics.custom.read_shim import door_query as _q, door_answer as _answer

class PotFlowAPI:
    def __init__(self, polServer):
        self.manager = polServer.manager
        expose_parts(self.manager)
        base = "/api/aquaponics/pot-flow"
        for path, suffix in [
            ("/scenarios", "scenarios"),
            ("/variants", "variants"),
            ("/variants/{name}", "assembly"),
            ("/variants/{name}/geometry", "geometry"),
            ("/variants/{name}/cad", "cad"),
            ("/variants/{name}/bench/{key}", "bench"),
            ("/variants/{name}/soil-pulse", "soil_pulse"),
            ("/simulate", "simulate"),
            ("/compare", "compare"),
        ]:
            polServer.falconServer.add_route(base + path, self, suffix=suffix)

    def on_get_scenarios(self, req, resp):
        _answer(resp, read.get_scenarios(self.manager, **_q(req, ())))

    def on_get_variants(self, req, resp):
        _answer(resp, read.get_variants(self.manager, **_q(req, ())))

    def on_post_geometry(self, req, resp, name):
        _answer(resp, read.post_geometry(self.manager, name=name, payload=lambda: req.media))

    def on_get_assembly(self, req, resp, name):
        _answer(resp, read.get_assembly(self.manager, name=name, **_q(req, ('name',))))

    def on_post_assembly(self, req, resp, name):
        _answer(resp, read.post_assembly(self.manager, name=name, payload=lambda: req.media))


    def on_post_bench(self, req, resp, name, key):
        _answer(resp, read.post_bench(self.manager, name=name, key=key, payload=lambda: req.media))

    def on_get_cad(self, req, resp, name):
        self.cad(resp, name)

    def on_post_cad(self, req, resp, name):
        self.cad(resp, name, req.media)

    def cad(self, resp, name, knobs=None):
        try:
            _, a = hardware(self.manager, name, knobs)
            from mech.custom.assembly_cad import freecad_macro

            resp.text = freecad_macro(
                a, (Path(__file__).parent / "custom/pot_flow_cad.py").read_text()
            )
            resp.content_type = "text/plain"
            resp.set_header(
                "Content-Disposition",
                'attachment; filename="' + a.design["id"] + '.FCMacro"',
            )
        except (ValueError, TypeError, KeyError) as exc:
            self.error(resp, exc)

    @staticmethod
    def error(resp, exc):
        resp.status = "400 Bad Request"
        resp.media = {"error": str(exc)}


    def on_post_soil_pulse(self, req, resp, name):
        _answer(resp, read.post_soil_pulse(self.manager, name=name, payload=lambda: req.media))

    def on_post_simulate(self, req, resp):
        _answer(resp, read.post_simulate(self.manager, payload=lambda: req.media))

    def on_post_compare(self, req, resp):
        _answer(resp, read.post_compare(self.manager, payload=lambda: req.media))
