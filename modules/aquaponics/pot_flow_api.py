"""Polari aquaponics endpoints for modular hardware and reduced tower studies."""

from pathlib import Path
import json
from aquaponics.custom.pot_flow_geometry import named, rows, geometry, hydraulic_family
from moduleService.module_loading import feature_available
from aquaponics.custom.tower_flow import compare, run
import falcon


def hardware(manager, name, knobs=None):
    if not feature_available("mech"):
        raise falcon.HTTPServiceUnavailable(
            title="Enable the mech module to generate an assembly."
        )
    from aquaponics.custom.pot_components import build

    return build(manager, named(manager, "PotFlowVariant", name), knobs)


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
        resp.media = {
            "scenarios": [
                dict(
                    name=s.name,
                    title=s.display_name,
                    scenario=json.loads(s.scenario_json),
                    candidates=json.loads(s.candidates_json),
                    objective=s.objective,
                )
                for s in rows(self.manager, "PotFlowScenario")
            ]
        }

    def on_get_variants(self, req, resp):
        resp.media = {
            "variants": [
                dict(
                    name=v.name,
                    title=v.display_name,
                    pot=v.pot_name,
                    root_feed=v.root_feed,
                    hydraulic_model=hydraulic_family(v.root_feed),
                    interfaces=json.loads(v.interfaces_json),
                )
                for v in rows(self.manager, "PotFlowVariant")
            ]
        }

    def on_post_geometry(self, req, resp, name):
        self.answer(resp, lambda: geometry(self.manager, named(self.manager, "PotFlowVariant", name), req.media))

    def on_get_assembly(self, req, resp, name):
        self.answer(resp, lambda: self.assembly(name))

    def on_post_assembly(self, req, resp, name):
        self.answer(resp, lambda: self.assembly(name, req.media))

    def assembly(self, name, knobs=None):
        g, a = hardware(self.manager, name, knobs)
        return dict(geometry=g, **a.compile(self.manager))

    def on_post_bench(self, req, resp, name, key):
        if not feature_available("mech"):
            raise falcon.HTTPServiceUnavailable(
                title="Enable the mech module to save assemblies."
            )
        from mech.custom.bench_store import RevisionConflict

        try:
            _, assembly = hardware(self.manager, name, req.media)
            resp.media = assembly.save_copy(self.manager, key)
        except RevisionConflict as exc:
            resp.status = falcon.HTTP_409
            resp.media = {"error": str(exc)}
        except (ValueError, TypeError, KeyError) as exc:
            self.error(resp, exc)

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

    def answer(self, resp, action):
        try:
            resp.media = action()
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            self.error(resp, exc)

    def on_post_soil_pulse(self, req, resp, name):
        from aquaponics.custom.soil_pulse import simulate
        def solve():
            spec = req.media
            if not isinstance(spec, dict):
                raise ValueError("A soil pulse scenario is required.")
            g = geometry(self.manager, named(self.manager, "PotFlowVariant", name), spec.get("knobs"))
            if "channel" in g:
                defaults = {k: g["channel"][k] for k in ("initial_vol", "medium", "residual_vol", "alpha_per_mm", "n")}
                spec = {"primed": True, **defaults, **spec}
            medium = named(self.manager, "SoilDefinition", spec["medium"])
            return simulate(g, medium, spec)
        self.answer(resp, solve)

    def on_post_simulate(self, req, resp):
        self.answer(resp, lambda: run(self.manager, req.media))

    def on_post_compare(self, req, resp):
        self.answer(
            resp,
            lambda: dict(
                ranked=compare(
                    self.manager,
                    req.media["scenario"],
                    req.media["candidates"],
                    req.media.get("objective", "worst_nutrient"),
                )
            ),
        )
