"""Assembly Bench routes. All joins are validated against the current feature catalog."""

import json
from .custom.bench_catalog import Catalog, fixture_macro
from .custom.bench_design import compile_design, process_plan, short_id
from .custom import bench_store as store
from .custom.chassis.process import replay


def save_design(catalog, design, revision, definitions=(), manager=None):
    rows = compile_design(catalog, design)
    process = process_plan(rows)
    rev = store.save(design, rows, revision, definitions, manager=manager)
    return {"revision": rev, "objects": rows, "process": process}


class AssemblyBenchAPI:
    def __init__(self, polServer):
        self.manager = polServer.manager
        app = polServer.falconServer
        base = "/api/mech/assembly-bench"
        for path, suffix in [
            ("/parts", "parts"),
            ("/parts/{part}", "inspect"),
            ("/parts/{part}/cad", "cad"),
            ("/fixture", "fixture"),
            ("/designs", "designs"),
            ("/designs/{key}", "design"),
            ("/compile", "compile"),
            ("/replay", "replay"),
        ]:
            app.add_route(base + path, self, suffix=suffix)

    def catalog(self):
        catalog = Catalog(self.manager)
        store.restore_catalog(catalog, manager=self.manager)
        return catalog

    @staticmethod
    def body(req):
        if (req.content_type or "").split(";")[0].lower() != "application/json":
            raise ValueError("Use application/json for bench requests.")
        raw = req.bounded_stream.read(262145)
        if len(raw) > 262144:
            raise ValueError("Design exceeds 256 KiB.")
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError("Expected an object.")
        return obj

    @staticmethod
    def fail(resp, e):
        resp.status = "409 Conflict" if isinstance(e, store.RevisionConflict) else "400 Bad Request"
        resp.media = {"error": str(e)}

    def on_get_parts(self, req, resp):
        catalog = self.catalog()
        for part in store.live_fixture_ids(manager=self.manager):
            catalog.resolve(part)
        resp.media = {"parts": [catalog.summary(k) for k in catalog.parts]}

    def on_post_inspect(self, req, resp, part):
        try:
            drafts = self.body(req).get("fixtures")
            if not isinstance(drafts, list) or len(drafts) > 500:
                raise ValueError("Use up to 500 generated fixture references.")
            self.inspect(resp, part, drafts)
        except (ValueError, TypeError) as e:
            self.fail(resp, e)

    def on_get_inspect(self, req, resp, part):
        self.inspect(resp, part, [])

    def inspect(self, resp, part, drafts):
        try:
            catalog = self.catalog()
            for key in store.live_fixture_ids(manager=self.manager) + drafts:
                catalog.resolve(key)
            resp.media = {**catalog.inspect(part), "used_by": store.used_by(part, manager=self.manager)}
        except ValueError as e:
            self.fail(resp, e)

    def on_get_cad(self, req, resp, part):
        try:
            resp.text = fixture_macro(part)
            resp.content_type = "text/plain"
            resp.set_header("Content-Disposition", f'attachment; filename="{part}.FCMacro"')
        except ValueError as e:
            self.fail(resp, e)

    def on_post_fixture(self, req, resp):
        try:
            catalog = self.catalog()
            screw, insert = catalog.add_fixture(self.body(req))
            resp.media = dict(screw=catalog.summary(screw), insert=catalog.summary(insert))
        except (ValueError, TypeError) as e:
            self.fail(resp, e)

    def on_post_compile(self, req, resp):
        try:
            rows = compile_design(self.catalog(), self.body(req))
            resp.media = {"objects": rows, "process": process_plan(rows)}
        except (TypeError, ValueError) as e:
            self.fail(resp, e)

    def on_post_replay(self, req, resp):
        try:
            rows = compile_design(self.catalog(), self.body(req))
            states = replay(process_plan(rows))["states"]
            resp.media = {
                "steps": [state["operation_id"] for state in states],
                "physical_completion_verified": False,
            }
        except (ValueError, TypeError) as e:
            self.fail(resp, e)

    def on_get_designs(self, req, resp):
        resp.media = {"designs": store.saved(manager=self.manager)}

    def on_get_design(self, req, resp, key):
        try:
            snapshot = store.load(short_id(key), manager=self.manager)
            resp.media = {**snapshot, "process": process_plan(snapshot["objects"])}
        except KeyError:
            resp.status = "404 Not Found"
            resp.media = {"error": "Assembly not found."}
        except ValueError as e:
            self.fail(resp, e)

    def on_put_design(self, req, resp, key):
        try:
            data = self.body(req)
            design = data.get("design")
            if not isinstance(design, dict) or design.get("id") != short_id(key):
                raise ValueError("Assembly identity mismatch.")
            resp.media = save_design(self.catalog(), design, data.get("revision"), manager=self.manager)
        except (TypeError, ValueError) as e:
            self.fail(resp, e)
