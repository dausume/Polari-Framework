"""Regression coverage for selectable mates, operation lineage and stored reverse links."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import falcon
from falcon.testing import TestClient

from mech.bench_api import AssemblyBenchAPI
from mech.custom.bench_catalog import Catalog, PARAMETERS, PRESETS

BASE = "/api/mech/assembly-bench"
SCREW = "printed-screw~10~2.4~6~14~0.32"
INSERT = "printed-insert~10~2.4~6~14~0.32"


def design(parts, joins):
    return dict(
        id="rack",
        name="Rack joint",
        parts=[dict(id=key, part=part) for key, part in parts],
        steps=[
            dict(id="step" + str(n), a=a, b=b, fa=fa, fb=fb, method=method)
            for n, (a, b, fa, fb, method) in enumerate(joins)
        ],
    )


def rack():
    return design(
        [("panel", "rack-cheek"), ("insert", INSERT), ("screw", SCREW)],
        [
            ("panel", "insert", "rack-cheek:key", INSERT + ":key", "key"),
            ("screw", "insert", SCREW + ":thread", INSERT + ":thread", "thread"),
        ],
    )


class AssemblyBenchTest(unittest.TestCase):
    #: the manager the Bench runs with; bench_rows_selftest reruns this whole suite with a stub object tree and
    #: POLARI_BENCH_STORE=rows to prove the row store answers exactly like the SQLite one
    STORE_ENV = {'POLARI_BENCH_STORE': 'sqlite'}

    @staticmethod
    def make_manager():
        return None

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(
            os.environ,
            POLARI_ASSEMBLY_BENCH_DB=str(Path(temp.name) / "bench.sqlite"),
            POLARI_MECHANICAL_LIBRARY_DIR="",
            **self.STORE_ENV,
        )
        env.start()
        self.addCleanup(env.stop)
        app = falcon.App()
        self.manager = self.make_manager()
        AssemblyBenchAPI(SimpleNamespace(manager=self.manager, falconServer=app))
        self.client = TestClient(app)

    def compile(self, body):
        return self.client.simulate_post(BASE + "/compile", json=body)

    def save(self, body, revision):
        return self.client.simulate_put(
            BASE + "/designs/" + body["id"], json=dict(design=body, revision=revision)
        )

    def inspect(self, part):
        return self.client.simulate_get(BASE + "/parts/" + part).json

    def test_nested_joins(self):
        result = self.compile(rack())
        self.assertEqual(result.status_code, 200, result.text)
        rows = result.json["objects"]
        first, second = rows["RoutingOperation"]
        inputs = json.loads(second["join_inputs_json"])
        self.assertEqual(inputs[1]["ref"], first["join_output_node_ref"])
        self.assertEqual(inputs[1]["kind"], "assembly")
        self.assertEqual(inputs[1]["occurrence_ref"], "bench-rack/part/insert")
        self.assertEqual(rows["MechAssembly"][0]["node_ref"], second["join_output_node_ref"])
        self.assertEqual(rows["MechJoint"][1]["ratio"], 2.4)
        self.assertEqual(
            rows["MechJoint"][1]["interface_ref"], rows["InterfaceDefinition"][1]["name"]
        )
        self.assertEqual(
            rows["RoutingDefinition"][0]["variant_ref"],
            rows["ConstructionVariantDefinition"][0]["name"],
        )

    def test_saved_many_to_many_and_atomic_revision(self):
        body = rack()
        self.assertEqual(self.save(body, 0).status_code, 200)
        second = rack()
        second["id"] = "pot"
        second["parts"][0]["part"] = "lid-bridge"
        second["steps"][0]["fa"] = "lid-bridge:key"
        self.assertEqual(self.save(second, 0).status_code, 200)
        used = self.inspect(INSERT)["used_by"]
        self.assertEqual({r["id"] for r in used}, {"rack", "pot"})
        self.assertEqual([j["method"] for j in used[0]["joins"]], ["key", "thread"])
        self.assertEqual(self.save(body, 0).status_code, 409)
        body["steps"][1]["fa"] = "rack-cheek:key"
        self.assertEqual(self.save(body, 1).status_code, 400)
        self.assertEqual(self.client.simulate_get(BASE + "/designs/rack").json["revision"], 1)
        self.assertEqual(self.save(design([], []), 1).status_code, 200)
        self.assertEqual([r["id"] for r in self.inspect(INSERT)["used_by"]], ["pot"])

    def test_generator_and_cad(self):
        params = dict(zip(PARAMETERS, PRESETS[0]), major_diameter=9, key_af=13)
        result = self.client.simulate_post(BASE + "/fixture", json=params).json
        screw, insert = (result[k]["id"] for k in ("screw", "insert"))
        for first, second in [(screw, insert), (insert, screw)]:
            mates = self.inspect(first)["mates"]
            self.assertEqual([m["part"] for m in mates if m["method"] == "thread"], [second])
            cad = self.client.simulate_get(BASE + "/parts/" + first + "/cad")
            self.assertEqual(cad.status_code, 200)
            self.assertIn("'major_diameter': 9", cad.text)
            compile(cad.text, "download.FCMacro", "exec")
        self.assertEqual(
            self.client.simulate_post(BASE + "/fixture", json={**params, "pitch": 20}).status_code,
            400,
        )
        self.assertEqual(self.client.simulate_get(BASE + "/parts/rack-cheek/cad").status_code, 400)

    def test_feature_ownership_reuse_and_method(self):
        for replacement in [
            dict(a="insert"),
            dict(fa="rack-cheek:key"),
            dict(method="bond"),
            dict(fb="printed-insert~8~2~6~12~0.32:thread"),
        ]:
            body = rack()
            body["steps"][1].update(replacement)
            self.assertEqual(self.compile(body).status_code, 400, replacement)
        body = rack()
        body["parts"].append(dict(id="another", part=SCREW))
        body["steps"].append({**body["steps"][1], "a": "another", "id": "repeat"})
        self.assertEqual(self.compile(body).status_code, 400)

    def test_grid_footprint_and_overlap(self):
        bin_id, plate = "gridfinity-bin-2x2x6", "gridfinity-baseplate-2x3"
        mates = [m for m in self.inspect(bin_id)["mates"] if m["method"] == "seat"]
        self.assertFalse(any(m["part"] == "gridfinity-baseplate-1x1" for m in mates))
        self.assertEqual(
            {m["mate_feature"] for m in mates if m["part"] == plate},
            {plate + ":cell:0,0", plate + ":cell:0,1"},
        )
        join = ("bin", "plate", bin_id + ":cell:0,0", plate + ":cell:0,0", "seat")
        body = design([("bin", bin_id), ("plate", plate), ("other", bin_id)], [join])
        self.assertEqual(self.compile(body).status_code, 200)
        body["steps"].append(
            dict(
                id="overlap",
                a="other",
                b="plate",
                fa=bin_id + ":cell:0,0",
                fb=plate + ":cell:0,1",
                method="seat",
            )
        )
        self.assertEqual(self.compile(body).status_code, 400)

    def test_live_declared_interfaces_are_many_to_many(self):
        parts = {
            name: SimpleNamespace(name=name, display_name=name)
            for name in ("carrier", "plate", "tab")
        }
        interfaces = {
            name: SimpleNamespace(
                name=name, member_a="carrier", member_b=mate, retention_scheme="adhesive"
            )
            for name, mate in [("join-plate", "plate"), ("join-tab", "tab")]
        }
        catalog = Catalog(
            SimpleNamespace(
                objectTables={"PartComponentDefinition": parts, "InterfaceDefinition": interfaces}
            )
        )
        mates = catalog.inspect("carrier")["mates"]
        self.assertEqual({m["part"] for m in mates}, {"plate", "tab"})
        self.assertEqual(len({m["feature"] for m in mates}), 2)

    def test_pinned_voron_mounts_bind_each_clearance_bore(self):
        from mech.custom.bench_rail_interfaces import RAIL_MOUNTS, register_mounts

        catalog = Catalog()
        group = RAIL_MOUNTS[0]
        parts = [f"voron-0.2-pd-{pd}" for pd, _ in group]
        rail, screw, nut = parts
        for part in parts:
            catalog.add_part(part, part, "Voron", {}, "test")
        hashes = {part: {digest} for part, (_, digest) in zip(parts, group)}
        register_mounts(catalog, {**hashes, screw: {"different-source"}})
        self.assertEqual(catalog.inspect(rail)["mates"], [])
        register_mounts(catalog, hashes)
        bores = catalog.inspect(rail)["mates"]
        self.assertEqual(len(bores), 10)
        self.assertEqual({m["method"] for m in bores}, {"pass"})
        self.assertEqual({m["part"] for m in bores}, {screw})
        mate = catalog.inspect(nut)["mates"][0]
        self.assertEqual((mate["method"], mate["part"]), ("thread", screw))
        from mech.custom.bench_design import compile_design

        body = design(
            [("r", rail), ("s", screw), ("n", nut)],
            [
                ("r", "s", bores[0]["feature"], bores[0]["mate_feature"], "pass"),
                ("n", "s", mate["feature"], mate["mate_feature"], "thread"),
            ],
        )
        objects = compile_design(catalog, body)
        self.assertEqual(objects["MechJoint"][1]["ratio"], 0.4)
        self.assertEqual(
            json.loads(objects["RoutingOperation"][1]["join_inputs_json"])[1]["kind"], "assembly"
        )

    def test_draft_fixture_visible_from_host(self):
        fixture = "printed-screw~9~2~6~14~0.32"
        result = self.client.simulate_post(BASE + "/parts/rack-cheek", json={"fixtures": [fixture]})
        self.assertIn(fixture.replace("screw", "insert"), [m["part"] for m in result.json["mates"]])
        self.assertEqual(self.inspect("rack-cheek")["used_by"], [])

    def test_process_replay_and_legacy_report(self):
        from composition.routing_basis import RoutingDefinition, RoutingOperation, routing_report
        from mech.custom.chassis.process import replay

        body = rack()
        use = dict(
            method="tool",
            tool_refs=["hex key"],
            approach="Approach from the head side",
            workholding="Support the panel",
            acceptance="Check seating",
        )
        body["steps"][1]["tool_use"] = use
        response = self.compile(body)
        self.assertEqual(response.status_code, 200, response.text)
        plan = response.json["process"]
        playback = self.client.simulate_post(BASE + "/replay", json=body).json
        self.assertEqual(playback["steps"], [op["id"] for op in plan["operations"]])
        self.assertEqual(plan["operations"][1]["tool_use"], use)
        self.assertEqual(plan["operations"][1]["requires"], [plan["operations"][0]["id"]])
        self.assertFalse(replay(plan)["states"][-1]["physical_completion_verified"])
        rows = response.json["objects"]
        route = RoutingDefinition(**rows["RoutingDefinition"][0])
        operations = [RoutingOperation(**r) for r in rows["RoutingOperation"]]
        old = SimpleNamespace(name="old", kind="join", sequence=0, routing_ref=route.name)
        mgr = SimpleNamespace(
            objectTables={
                "RoutingDefinition": {route.name: route},
                "RoutingOperation": {op.name: op for op in [old, *operations]},
            }
        )
        report = routing_report(mgr, route.name)
        self.assertNotIn("inputs", report["steps"][0])
        self.assertEqual(report["steps"][2]["toolUse"], use)
        self.assertEqual(report["steps"][2]["outputNode"], rows["MechAssembly"][0]["node_ref"])
        use["method"] = "hand"
        self.assertEqual(self.save(body, 0).status_code, 400)

    def test_clearance_does_not_consume_screw_thread(self):
        screw = "iso4762-M2x8"
        rail = "rail-mgn-7C-L300"
        mates = self.inspect(screw)["mates"]
        clearance = next(m for m in mates if m["mate_feature"] == rail + ":rail-holes")
        self.assertEqual(clearance["method"], "pass")
        self.assertEqual(clearance["reserves"], [])
        nut = next(m for m in mates if m["method"] == "thread" and m["part"].startswith("iso4032-"))
        body = design(
            [("s", screw), ("r", rail), ("n", nut["part"])],
            [
                ("s", "r", clearance["feature"], clearance["mate_feature"], "pass"),
                ("s", "n", nut["feature"], nut["mate_feature"], "thread"),
            ],
        )
        rows = self.compile(body).json["objects"]
        self.assertEqual([j["ratio"] for j in rows["MechJoint"]], [0, 0.4])
        self.assertEqual(len(rows["MechPartVariant"]), 3)

    def test_declared_process_pairs_only(self):
        for part, method in [("m2-magnet-ring", "bond"), ("lavet-v2-leads", "solder")]:
            mates = self.inspect(part)["mates"]
            self.assertEqual(len(mates), 1)
            m = mates[0]
            body = design(
                [("a", part), ("b", m["part"])],
                [("a", "b", m["feature"], m["mate_feature"], method)],
            )
            self.assertEqual(self.compile(body).status_code, 200)
        self.assertEqual(self.client.simulate_get(BASE + "/parts/missing").status_code, 400)


if __name__ == "__main__":
    unittest.main()
