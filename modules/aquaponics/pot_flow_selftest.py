"""Cross-module regression tests for sized assemblies and conservative nutrient/water replay."""

import tempfile
import os
from unittest.mock import patch
from types import SimpleNamespace as Row
import unittest
import falcon
from falcon.testing import TestClient

from aquaponics.pot_seed import SEED_POTS, SEED_POT_HOLES
from aquaponics.pot_flow_seed import SEED_POT_FLOW_VARIANTS, SEED_POT_FLOW_SCENARIOS
from aquaponics.plant_seed import SEED_PLANTS, SEED_PLANT_PARTS
from aquaponics.media_seed import SEED_NUTRIENT_PROFILES, SEED_SOILS, SEED_WATERS
from aquaponics.pot_flow_api import PotFlowAPI, hardware
from aquaponics.custom.tower_flow import run, compare
from moduleService.module_loading import feature_available


def fixture():
    groups = dict(
        PotDefinition=SEED_POTS,
        PotHole=SEED_POT_HOLES,
        PotFlowVariant=SEED_POT_FLOW_VARIANTS,
        PotFlowScenario=SEED_POT_FLOW_SCENARIOS,
        PlantPart=SEED_PLANT_PARTS,
        PlantDefinition=SEED_PLANTS,
        NutrientProfile=SEED_NUTRIENT_PROFILES,
        SoilDefinition=SEED_SOILS,
        WaterDefinition=SEED_WATERS,
    )
    return Row(
        objectTables={
            cls: {r["name"]: Row(**r) for r in data} for cls, data in groups.items()
        }
    )


def example(variant="dual-top"):
    return dict(
        hours=72,
        step_minutes=30,
        network="cascade",
        tier_spacing_mm=500,
        initial_root_fraction=0.15,
        tiers=[
            dict(plant=p, variant=variant)
            for p in ["sweet-basil", "dwarf-pepper", "sweet-basil"]
        ],
        sources=[
            dict(
                water="hydroponic-reservoir",
                source_surface_z_mm=1600,
                duration_hours=3,
                capacity_l=12,
                dose_l=3,
                interval_hours=12,
                port=0,
                interface="tube",
            ),
            dict(
                water="tilapia-aquaponic-loop",
                source_surface_z_mm=1600,
                duration_hours=2,
                capacity_l=9,
                dose_l=2.2,
                interval_hours=12,
                start_hour=6,
                port=1,
                interface="aqueduct",
            ),
        ],
    )


class PotFlowTests(unittest.TestCase):
    def setUp(self):
        gate = patch("aquaponics.custom.pot_flow_read.feature_available", return_value=True)  # the gates live in the read (cea-5)
        gate.start()
        self.addCleanup(gate.stop)
        self.manager = fixture()
        app = falcon.App()
        PotFlowAPI(Row(manager=self.manager, falconServer=app))
        self.client = TestClient(app)
        self.base = "/api/aquaponics/pot-flow"

    def test_finite_bottom_dose_and_aqueduct_boundaries(self):
        base = self.base + "/variants/"
        def pulse(key, **kwargs):
            spec = dict(medium="coir-perlite-mix", initial_vol=0.30, residual_vol=0.06,
                        alpha_per_mm=0.012, n=1.65, cells=32, hours=0.5)
            result = self.client.simulate_post(base + key + "/soil-pulse", json={**spec, **kwargs})
            self.assertEqual(result.status_code, 200, result.text[:300])
            r = result.json
            self.assertLess(max(abs(s["balance_error_ml"]) for s in r["samples"]), 1e-5)
            return r

        key = "open-manual-bottom-fed"
        dry = pulse(key, primed=False, dose_ml=10)
        self.assertAlmostEqual(dry["samples"][-1]["soil_gain_ml"], 0)
        wet = pulse(key, primed=True, dose_ml=1, hours=12)
        self.assertAlmostEqual(wet["samples"][-1]["soil_gain_ml"], 1, places=4)
        self.assertEqual(wet["samples"][-1]["outlet_ml"], 0)
        for variant in ("aqueduct-surface-entry", "aqueduct-buried-entry"):
            r = pulse(variant, initial_vol=0.65, dose_ml=5, delivery_hours=0.1, outlet_path_mm=40)
            self.assertEqual(r["model"], "aqueduct")
            self.assertGreater(r["samples"][-1]["outlet_ml"], 0)
            self.assertGreater(r["boundary"]["inlet_elevation_mm"], r["boundary"]["outlet_lip_mm"])

    def test_sized_channels_round_arc_and_ring(self):
        from mathshapes.custom.shape_geometry import primitive_properties
        import json
        path = self.base + "/variants/open-manual-bottom-fed"
        for target, shape in ((1, "round"), (20, "arc"), (95, "ring")):
            knobs = {"target_pct": target}
            post = self.client.simulate_post(path+"/geometry", json=knobs)
            self.assertEqual(post.status_code, 200, post.text)
            g = post.json
            c = g["channel"]
            self.assertEqual(c["profile"], shape)
            row = c["math_shape"]
            volume = primitive_properties(row["primitive_kind"], json.loads(row["parameters_json"]))[0]
            self.assertAlmostEqual(volume, c["usable_ml"])
            plan = self.client.simulate_post(path, json=knobs).json
            self.assertEqual(plan["geometry"], g)
            self.assertIn(row["name"], str(plan["objects"]["MechPartVariant"]))
            if shape != "arc":
                r = self.client.simulate_post(path+"/soil-pulse", json={"knobs": knobs, "cells": 100, "hours": 24})
                self.assertEqual(r.status_code, 200, r.text[:250])
                last = r.json["samples"][-1]
                self.assertAlmostEqual(last["saturated_pct"], target, delta=1.01)
                self.assertAlmostEqual(last["soil_gain_ml"], c["equilibrium_gain_ml"], delta=0.5)
                self.assertLess(abs(last["balance_error_ml"]), 1e-5)
        for value in (0.99, 95.01, True, None):
            self.assertEqual(self.client.simulate_post(path+"/geometry", json={"target_pct": value}).status_code, 400)
        other = self.base + "/variants/aqueduct-buried-entry/geometry"
        self.assertEqual(self.client.simulate_post(other, json={"target_pct": 50}).status_code, 400)

    @unittest.skipUnless(feature_available("mech"), "requires mech")
    def test_each_family_uses_real_bench_compiler(self):
        from mech.custom.bench_catalog import Catalog
        from mech.custom.bench_design import compile_design
        from mech.custom.chassis.process import replay

        cat = Catalog(self.manager)
        for v in SEED_POT_FLOW_VARIANTS:
            doc = self.client.simulate_get(self.base + "/variants/" + v["name"])
            self.assertEqual(doc.status_code, 200, doc.text[:400])
            data = doc.json
            rows = compile_design(cat, data["design"])
            self.assertEqual(
                rows["MechPartInstance"], data["objects"]["MechPartInstance"]
            )
            self.assertEqual(
                len(rows["RoutingOperation"]), len(rows["MechPartInstance"]) - 1
            )
            self.assertTrue(
                all(
                    not s["physical_completion_verified"]
                    for s in replay(data["process"])["states"]
                )
            )
            labels = {part["id"] for part in data["design"]["parts"]}
            if v.get("cover_scope") == "fill-tube":
                self.assertTrue(
                    {"fill-cap", "inlet-0"} <= labels
                )
                self.assertEqual("wick" in labels, v["root_feed"] == "wick")
                if v["root_feed"] == "soil-contact":
                    g = data["geometry"]
                    self.assertTrue({"overflow", "exit-screen"}.isdisjoint(labels))
                    self.assertLess(g["base"], g["inlet_z"])
                    self.assertLess(g["inlet_z"], g["deck_z"])
                else:
                    self.assertLess(data["geometry"]["inlet_z"], data["geometry"]["outlet_lip_z"])
                self.assertTrue({"lid", "gasket", "collar"}.isdisjoint(labels))
            else:
                self.assertTrue({"lid", "gasket", "collar", "knob-0"} <= labels)
            self.assertEqual(
                rows["MechAssembly"][0]["node_ref"],
                rows["RoutingOperation"][-1]["join_output_node_ref"],
            )
            macro = self.client.simulate_get(
                self.base + "/variants/" + v["name"] + "/cad"
            )
            self.assertEqual(macro.status_code, 200, macro.text[:300])
            compile(macro.text, "download.FCMacro", "exec")

    @unittest.skipUnless(feature_available("mech"), "requires mech")
    def test_growth_and_shared_parts(self):
        g, a = hardware(self.manager, "dual-top")
        h, b = hardware(self.manager, "dual-top", {"size_scale": 1.2})
        self.assertAlmostEqual(h["height"], 1.2 * g["height"])
        self.assertNotEqual(a.design["id"], b.design["id"])
        defs = lambda plan: {p["id"]: p["part"] for p in plan.design["parts"]}
        self.assertNotEqual(defs(a)["lid"], defs(b)["lid"])
        self.assertEqual(defs(a)["knob-0"], defs(b)["knob-0"])
        self.assertEqual(
            next(
                o["placement"]["origin"][2]
                for o in a.design["parts"]
                if o["id"] == "lid"
            ),
            g["height"] + 1,
        )
        self.assertEqual(
            next(
                o["placement"]["origin"][2]
                for o in b.design["parts"]
                if o["id"] == "lid"
            ),
            h["height"] + 1,
        )
        with self.assertRaises(ValueError):
            hardware(self.manager, "dual-top", {"inlet_fraction": 0.1})

    @unittest.skipUnless(feature_available("mech"), "requires mech")
    def test_saved_candidate_is_searchable_after_generator_changes(self):
        from mech.custom.bench_client import AnalysisClient   # the bench_api door was retired 2026-12-09

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"POLARI_ASSEMBLY_BENCH_DB": tmp + "/trial.sqlite"}),
        ):
            path = self.base + "/variants/manual-wick/bench/test-copy"
            saved = self.client.simulate_post(path, json={"size_scale": 0.85})
            self.assertEqual(saved.status_code, 200, saved.text[:300])
            self.assertEqual(
                self.client.simulate_post(path, json={"size_scale": 1}).status_code, 409
            )
            design = saved.json["design"]
            client = AnalysisClient(self.manager)       # one object tree, as on a server
            prefix = "/api/mech/assembly-bench"
            self.assertEqual(
                client.simulate_post(prefix + "/replay", json=design).status_code, 200
            )
            body = next(p["part"] for p in design["parts"] if p["id"] == "body")
            inspected = client.simulate_get(prefix + "/parts/" + body).json
            self.assertTrue(inspected["mates"])
            self.assertEqual(inspected["used_by"][0]["id"], "test-copy")

    def test_native_studies_and_independent_module_gate(self):
        studies = self.client.simulate_get(self.base + "/scenarios").json["scenarios"]
        self.assertEqual(len(studies), 3)
        with patch("aquaponics.custom.pot_flow_read.feature_available", return_value=False):  # hardware()'s gate moved there (cea-5)
            study = next(s for s in studies if s["name"] == "two-feed-return")
            result = self.client.simulate_post(self.base + "/compare", json=study)
            self.assertEqual(result.status_code, 200, result.text[:300])
            self.assertEqual(
                self.client.simulate_get(
                    self.base + "/variants/manual-wick"
                ).status_code,
                503,
            )
        for candidate in result.json["ranked"]:
            if "plants" in candidate["candidate"]:
                self.assertEqual(
                    [t["plant"] for t in candidate["result"]["tiers"]],
                    candidate["candidate"]["plants"],
                )
        low = example()
        low["sources"][0]["source_surface_z_mm"] = 0
        self.assertEqual(
            self.client.simulate_post(self.base + "/simulate", json=low).status_code,
            400,
        )

    def test_species_and_water_balance(self):
        for network in ("parallel", "cascade"):
            for ret in (None, 0):
                r = run(self.manager, dict(example(), network=network, return_to=ret))
                self.assertLess(abs(r["water_residual_l"]), 1e-9)
                self.assertLess(max(map(abs, r["nutrient_residual_mg"].values())), 1e-8)
                for t in r["tiers"]:
                    self.assertTrue(0 <= t["water_served"] <= 1.000001)
                    self.assertGreaterEqual(min(t["nutrient_served"].values()), 0)
                if ret == 0:
                    self.assertLessEqual(
                        r["source_remaining_l"][0],
                        example()["sources"][0]["capacity_l"] + 1e-9,
                    )

    def test_control_and_ranking(self):
        s = example()
        for src in s["sources"]:
            src["capacity_l"] = 0
        s["initial_root_fraction"] = 0
        dry = run(self.manager, s)
        self.assertEqual(dry["worst_water"], 0)
        self.assertEqual(dry["worst_nutrient"], 0)
        s = example()
        ranked = compare(
            self.manager,
            s,
            [dict(variant="dual-top", knobs={"size_scale": k}) for k in (0.75, 1, 1.2)],
        )
        self.assertEqual(
            ranked,
            sorted(ranked, key=lambda r: r["result"]["worst_nutrient"], reverse=True),
        )
        s["sources"][1]["port"] = 0
        self.assertEqual(
            self.client.simulate_post(self.base + "/simulate", json=s).status_code, 400
        )
        self.assertEqual(
            self.client.simulate_post(
                self.base + "/simulate", json=dict(example(), tier_spacing_mm=10)
            ).status_code,
            400,
        )


if __name__ == "__main__":
    unittest.main()
