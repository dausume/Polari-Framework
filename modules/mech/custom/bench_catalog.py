"""Part selection for the Assembly Bench. Match features, never part-name substrings."""

import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_FAMILIES, SEED_PART_VARIANTS
from .compatibility import check_pairing, pairings_for

PARAMETERS = ("major_diameter", "pitch", "grip", "key_af", "clearance")
PRESETS = [(8, 2, 6, 12, 0.32), (10, 2.4, 6, 14, 0.32), (12, 3, 8, 16, 0.5)]
METHODS = {
    "thread": ("Thread together", "fastener", True),
    "slide": ("Slide into channel", "groove", True),
    "pass": ("Pass through clearance hole", "none", True),
    "seat": ("Seat in grid", "groove", True),
    "fit": ("Fit shaft into bore", "none", True),
    "mount": ("Seat mating surfaces", "none", True),
    "key": ("Seat keyed insert", "groove", True),
    "mesh": ("Mesh belt teeth", "groove", True),
    "bond": ("Adhesive bond", "adhesive", False),
    "solder": ("Solder lead", "solder", True),
}
# Project-specific interfaces are explicit pairs, including the actual source reference.
DESIGN_PAIRS = [
    (
        "bond",
        "ifm2-ring-carrier",
        "m2-magnet-ring",
        "Ferrite magnet ring",
        "m2-rotor-carrier",
        "Rotor carrier",
    ),
    (
        "solder",
        "ifm0-leads-coil",
        "lavet-v2-leads",
        "Motor leads",
        "lavet-v2-coil",
        "Lavet motor coil",
    ),
]


def fixture_ids(params):
    if not isinstance(params, dict) or set(params) != set(PARAMETERS):
        raise ValueError("Provide diameter, pitch, grip, key width and radial clearance.")
    values = [params[k] for k in PARAMETERS]
    if any(
        type(v) not in (float, int) or abs(v) > 100 or not math.isfinite(v) or round(v, 3) != v
        for v in values
    ):
        raise ValueError(
            "Fixture dimensions must be finite numbers in mm with at most three decimals."
        )
    d, pitch, grip, key, clearance = values
    if not (
        8 <= d <= 12
        and 2 <= pitch <= 3
        and 3 <= grip <= 8
        and 0.15 <= clearance <= 0.55
        and d + 2 * clearance + 2 <= key <= 20
    ):
        raise ValueError(
            "Dimensions exceed the printable thread generator range or key wall allowance."
        )
    suffix = "~".join(format(v, ".12g") for v in values)
    return ["printed-" + role + "~" + suffix for role in ("screw", "insert")]


def fixture_params(part_id):
    if not part_id.startswith(("printed-screw~", "printed-insert~")):
        return None
    fields = part_id.split("~")
    if len(fields) != 6 or len(part_id) > 100:
        raise ValueError("Invalid generated part identifier.")
    params = dict(zip(PARAMETERS, map(float, fields[1:])))
    if part_id not in fixture_ids(params):
        raise ValueError("Invalid generated part identifier.")
    return params


def fixture_macro(part_id):
    params = fixture_params(part_id)
    if params is None:
        raise ValueError("This part has no printable fixture recipe.")
    # Distribute an executable native recipe with its generator, independent of the server.
    source = (Path(__file__).parent / "families/fixture_parts.py").read_text()
    idx = fixture_ids(params).index(part_id)
    return (
        source
        + f"""
doc = App.newDocument('PrintedFixture')
part = doc.addObject('Part::Feature', '{("Thumbscrew", "KeyedInsert")[idx]}')
part.Shape = threaded_pair(**{params!r})[{idx}]
doc.recompute()
if App.GuiUp:
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
"""
    )


def live_rows(manager, cls, seeds):
    result = {r["name"]: r for r in seeds}
    for row in (getattr(manager, "objectTables", {}) or {}).get(cls, {}).values():
        attrs = row if isinstance(row, dict) else vars(row)
        if attrs.get("name"):
            result[attrs["name"]] = attrs
    return result


def part_feature(part, tag, kind, key, role, **dimensions):
    return dict(
        name=f"{part}:{tag}",
        variant_ref=part,
        kind=kind,
        key=key,
        role=role,
        dims_json=json.dumps(dimensions),
    )


class Catalog:
    def __init__(self, manager=None):
        self.parts = live_rows(manager, "MechPartVariant", SEED_PART_VARIANTS)
        self.features = live_rows(manager, "MechFeature", SEED_FEATURES)
        self.families = live_rows(manager, "MechPartFamily", SEED_PART_FAMILIES)
        self.manager = SimpleNamespace(
            objectTables={
                "MechPartVariant": self.parts,
                "MechFeature": self.features,
                "MechPartFamily": self.families,
            }
        )
        source_dir = os.getenv("POLARI_MECHANICAL_LIBRARY_DIR")
        if source_dir:
            from .mechanical_categories import categories

            source_hashes = {}
            for category in categories(source_dir)["categories"]:
                for row in category["parts"]:
                    part = "voron-0.2-" + row["id"]
                    self.add_part(part, row["name"], category["title"], {}, part)
                    self.parts[part]["definition_refs"] = row["definition_refs"]
                    self.parts[part]["definition_status"] = row["status"]
                    source_hashes[part] = {
                        ref["sha256"] for ref in row["source_refs"] if ref["format"] == "STEP"
                    }
            from .bench_rail_interfaces import register_mounts

            register_mounts(self, source_hashes)
        components = live_rows(manager, "PartComponentDefinition", [])
        instances = live_rows(manager, "MechPartInstance", [])
        variants = {}
        for item in instances.values():
            if item.get("variant_ref") in self.parts:
                variants.setdefault(item.get("component_ref"), set()).add(item["variant_ref"])
        for method, source, a, aname, b, bname in DESIGN_PAIRS:
            for part, label in [(a, aname), (b, bname)]:
                if part not in self.parts:
                    self.add_part(part, label, "Motor assemblies", {}, source)
            self.add_declared_pair(source, method, a, b)
        for source, interface in live_rows(manager, "InterfaceDefinition", []).items():
            method = {"adhesive": "bond", "solder": "solder"}.get(interface.get("retention_scheme"))
            if not method:
                continue
            endpoints = []
            for field in ("member_a", "member_b"):
                ref = interface.get(field)
                candidates = variants.get(ref, set())
                if ref in self.parts:
                    endpoints.append(ref)
                elif len(candidates) == 1:
                    endpoints.extend(candidates)
                elif ref in components and not candidates:
                    self.add_part(
                        ref,
                        components[ref].get("display_name") or ref,
                        "Composition parts",
                        {},
                        source,
                    )
                    endpoints.append(ref)
            if len(endpoints) == 2 and endpoints[0] != endpoints[1]:
                self.add_declared_pair(source, method, *endpoints)
        for part, name in [
            ("rack-cheek", "Rack end cheek"),
            ("lid-bridge", "Pot lid splice bridge"),
        ]:
            self.add_part(
                part,
                name,
                "Sheet and printed fixtures",
                {"grip": 6, "keyway_af": 14.5},
                "component-shelves",
            )
            self.add_feature(part, "key", "keyed-fixture-14-6", "socket")
        for values in PRESETS:
            self.add_fixture(dict(zip(PARAMETERS, values)))

        for provide in getattr(manager, "_assembly_bench_providers", {}).values():
            provide(self)

    def add_declared_pair(self, source, method, first, second):
        for part, role in [(first, "male"), (second, "socket")]:
            feature = part_feature(part, f"{method}:{source}", method, source, role)
            self.features[feature["name"]] = feature

    def add_part(self, part, name, family, dims, source):
        self.parts[part] = dict(
            name=part,
            designation=name,
            family_ref=family,
            dims_json=json.dumps(dims),
            provenance_id=source,
        )

    def add_feature(self, part, kind, key, role, **dims):
        feature = part_feature(part, kind, kind, key, role, **dims)
        self.features[feature["name"]] = feature

    def add_fixture(self, params):
        screw, insert = fixture_ids(params)
        for part, label, role in [
            (screw, "thumbscrew", "male"),
            (insert, "threaded insert", "female"),
        ]:
            self.add_part(
                part,
                f"{params['major_diameter']:g} mm printed {label}",
                "Printable fixtures",
                params,
                "fixture_parts.threaded_pair",
            )
            self.add_feature(
                part,
                "thread",
                "fixture-thread~" + screw.split("~", 1)[1],
                role,
                d=params["major_diameter"],
                pitch=params["pitch"],
            )
        self.add_feature(
            insert, "key", f"keyed-fixture-{params['key_af']:g}-{params['grip']:g}", "male"
        )
        return screw, insert

    def resolve(self, part):
        if not isinstance(part, str):
            raise ValueError("Invalid part ID.")
        if part not in self.parts:
            params = fixture_params(part)
            if params is None:
                raise ValueError("Unknown part: " + part[:120])
            self.add_fixture(params)
        return self.parts[part]

    def summary(self, part):
        row = self.resolve(part)
        return dict(
            id=part,
            name=row.get("designation") or part,
            family=row.get("family_ref") or "Unassigned",
            dimensions=json.loads(row.get("dims_json") or "{}"),
            source=row.get("provenance_id", ""),
            generated=fixture_params(part) is not None,
            definition_status=row.get("definition_status", ""),
            definition_refs=row.get("definition_refs", []),
        )

    def grid_cells(self, a, b):
        """Return the unrotated footprint on both parts, anchored at the bin origin."""
        bin_feature, plate_feature = a, b
        if self.parts[a["variant_ref"]].get("family_ref") == "gridfinity-baseplate":
            bin_feature, plate_feature = b, a
        bin_id, plate_id = bin_feature["variant_ref"], plate_feature["variant_ref"]
        if (
            self.parts[bin_id].get("family_ref") != "gridfinity-bin"
            or self.parts[plate_id].get("family_ref") != "gridfinity-baseplate"
            or bin_feature["name"] != bin_id + ":cell:0,0"
        ):
            return {}
        bin_axes = json.loads(self.parts[bin_id].get("axis_values_json") or "{}")
        anchor = plate_feature["name"].removeprefix(plate_id + ":cell:").split(",")
        if len(anchor) != 2 or not all(i.isdigit() for i in anchor):
            return {}
        col, row = map(int, anchor)
        cells = [
            (x, y)
            for x in range(bin_axes.get("grid_x", 0))
            for y in range(bin_axes.get("grid_y", 0))
        ]
        if not cells:
            return {}
        footprint = {
            bin_id: [f"{bin_id}:cell:{x},{y}" for x, y in cells],
            plate_id: [f"{plate_id}:cell:{col + x},{row + y}" for x, y in cells],
        }
        if all(feature in self.features for group in footprint.values() for feature in group):
            return footprint
        return {}

    def method(self, a, b):
        kinds = {a["kind"], b["kind"]}
        if a["kind"] == b["kind"] and a["kind"] in ("bond", "solder", "key"):
            return a["kind"]
        if kinds == {"mount_face"}:
            return "mount"
        if "thread" in kinds and kinds <= {"thread", "hole_pattern"}:
            if any(f["kind"] == "hole_pattern" and f["role"] == "socket" for f in (a, b)):
                return "pass"
            return "thread"
        if len(kinds) == 1 and a["kind"] in ("slot", "rail"):
            return "slide"
        if kinds == {"shaft", "bore"}:
            return "fit"
        if kinds == {"belt_tooth"}:
            return "mesh"
        if kinds == {"grid_cell"} and self.grid_cells(a, b):
            return "seat"
        return None

    def mate(self, part, fa, other, fb):
        self.resolve(part)
        self.resolve(other)
        res = check_pairing(self.manager, part, fa, other, fb)
        if not res["ok"]:
            raise ValueError(res["reason"])
        a, b = self.features[fa], self.features[fb]
        method = self.method(a, b)
        if not method:
            raise ValueError("No intended join method is registered for this feature pair.")
        footprint = self.grid_cells(a, b) if method == "seat" else {}

        def reserves(feature):
            if feature["role"] == "channel" or (method == "pass" and feature["kind"] == "thread"):
                return []
            return footprint.get(feature["variant_ref"], [feature["name"]])

        return dict(
            reserves=reserves(a),
            mate_reserves=reserves(b),
            part=other,
            name=self.summary(other)["name"],
            feature=fa,
            mate_feature=fb,
            method=method,
            label=METHODS[method][0],
            interface_key=a["key"],
            engagement=res["engagement"],
        )

    def inspect(self, part):
        summary = self.summary(part)
        options = []
        for fa, others in pairings_for(self.manager, part, include_self=True).items():
            for other, features in others.items():
                if other not in self.parts:
                    continue
                for fb in features:
                    if self.method(self.features[fa], self.features[fb]):
                        options.append(self.mate(part, fa, other, fb))
        features = [
            dict(id=f["name"], kind=f["kind"], key=f["key"], role=f["role"])
            for f in self.features.values()
            if f["variant_ref"] == part
        ]
        return dict(part=summary, features=features, mates=options)
