"""Register generated part definitions and build a draft for the ordinary Assembly Bench compiler.

pfp-1b (EMBEDDED_PLAN_SET_REVIEW_R1 §3.3, §4): the same builder also WRITES a MechAssembly with its MechPartInstance
and MechJoint rows into the object tree (`write_rows`: rows made with manager= through library_rows._put, one
schedule_persist), and `parametric_assembly` is the AnalysisCall entry point (seeded in mech_furniture_seed as
`mech-parametric-assembly`) that runs a named generator (GENERATORS) from a small parameter set. The assembly name is
keyed by a hash of the parameters, so regenerating with changed parameters makes a NEW assembly and the earlier rows
stay as they were. Parts come from mech-part-from-source (custom/part_source).

Why not compile_design (bench_design) for the rows: it returns row dicts for a Bench snapshot (MechBenchDesign
objects_json), not tree rows; it maps a threaded join to a 'screw' MOTION joint and carries no fastener instances,
so dof_solver could not see a screw-held point fix or its friction-held spin; and it fixes the kind at 'generic'.
`compile()` / `save_copy()` stay for the Bench path; the design built here is still compile-shaped.
"""

# a pure read: runs without the single-writer lease (Dustin 2026-12-10, polariNoCode.analysis_calls)
from polariNoCode.analysis_calls import read_only
import math
import hashlib
import json
from .bench_catalog import Catalog, part_feature
from .bench_design import compile_design, process_plan


def revision(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()[:20]


def quaternion(rotation):
    """[w, x, y, z] unit quaternion of a 3x3 row-major rotation matrix (a 4-list is returned normalised)."""
    r = [float(v) for row in rotation for v in (row if isinstance(row, (list, tuple)) else [row])]
    if len(r) == 4:
        n = math.sqrt(sum(v * v for v in r))
        return [v / n for v in r]
    m = [r[0:3], r[3:6], r[6:9]]
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [s / 4, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s]
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = [(m[2][1] - m[1][2]) / s, s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s]
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = [(m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s]
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = [(m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4]
    return [round(v, 12) + 0.0 for v in q]


class ParametricAssembly:
    def __init__(self, name, title):
        self.design = dict(id=name, name=title, parts=[], steps=[])
        self.variants = {}
        self.interfaces = {}
        # pfp-1b: what write_rows needs beyond the Bench design
        self.roles = {}          # occurrence -> 'body' | 'fastener'
        self.joints = []         # fasten() specs, in order

    def part(
        self,
        occurrence,
        family,
        dimensions,
        source,
        placement=(0, 0, 0),
        existing=None,
        rotation_deg=0,
        rotation=None,
        role="body",
    ):
        """rotation (pfp-1b, optional): a 3x3 row-major matrix or a [w, x, y, z] quaternion; overrides
        rotation_deg (a turn about Z). role: 'body' or 'fastener' (write_rows only)."""
        part = existing or family + "~" + revision([source, dimensions])
        if not existing:
            self.variants[part] = dict(
                family=family, dimensions=dimensions, source=source
            )
        angle = math.radians(rotation_deg) / 2
        quat = [math.cos(angle), 0, 0, math.sin(angle)]
        if rotation is not None:
            quat = quaternion(rotation)
        pose = dict(origin=list(placement), rotation=quat)
        self.design["parts"].append(dict(id=occurrence, part=part, placement=pose))
        self.roles[occurrence] = role
        return part

    def feature(self, variant, tag, kind, key, role):
        feature = part_feature(variant, tag, kind, key, role)
        self.interfaces[feature["name"]] = feature
        return feature["name"]

    def join(self, name, first, second, method, first_feature, second_feature):
        self.design["steps"].append(
            dict(
                id=name,
                a=first,
                b=second,
                method=method,
                fa=first_feature,
                fb=second_feature,
            )
        )

    def register(self, catalog):
        for part, spec in self.variants.items():
            catalog.add_part(
                part,
                spec["family"].replace("-", " ").capitalize(),
                spec["family"],
                spec["dimensions"],
                spec["source"],
            )
        catalog.features.update(self.interfaces)

    def compile(self, manager=None):
        catalog = Catalog(manager)
        self.register(catalog)
        rows = compile_design(catalog, self.design)
        return dict(design=self.design, objects=rows, process=process_plan(rows))

    def save_copy(self, manager, design_id):
        """Publish the generator's immutable parts and features with the new Bench snapshot."""
        from mech.custom.bench_analyses import save_design

        catalog = Catalog(manager)
        self.register(catalog)
        definitions = [
            ("MechPartVariant", catalog.parts[part]) for part in self.variants
        ]
        definitions.extend(
            ("MechFeature", feature) for feature in self.interfaces.values()
        )
        design = dict(self.design, id=design_id)
        return dict(design=design, **save_design(catalog, design, 0, definitions, manager=manager))

    # ---- pfp-1b: tree rows ----------------------------------------------------------------------------------------

    def fasten(self, name, kind, first, first_feature, second, second_feature, fasteners=(), origin=None,
               valid=True, invalid_reason="", notes="", limits=None):
        """One MechJoint spec between two occurrences. fasteners = fastener occurrences that realise it (a screw);
        origin = the joint location in assembly mm (dof_solver tells fastener positions apart by it). A joint the
        parts cannot make is kept with valid=False and the reason, so the count and the page both show it."""
        self.joints.append(dict(name=name, kind=kind, a=first, fa=first_feature, b=second, fb=second_feature,
                                fasteners=list(fasteners), origin=origin, valid=valid,
                                invalid_reason=invalid_reason, notes=notes, limits=dict(limits or {})))

    def assembly_rows(self, assembly, kind="generic", ground="", parameters=None, generator="",
                      generator_version="", notes="", provenance_id="pfp-1b"):
        """-> {MechAssembly: [fields], MechPartInstance: [...], MechJoint: [...]} (pure; names
        '<assembly>/part/<occurrence>' and '<assembly>/joint/<name>', as the Bench names them)."""
        import json
        from mech.objects.assembly._shared import ASSEMBLY_KINDS

        def inst(occ):
            return "%s/part/%s" % (assembly, occ)

        parts = [dict(name=inst(p["id"]), assembly_ref=assembly, variant_ref=p["part"], component_ref="",
                      placement_json=json.dumps(dict(p["placement"], placement_basis="given"), sort_keys=True),
                      quantity_role=self.roles.get(p["id"], "body"), quantity=1, is_prior=True,
                      provenance_id=provenance_id)
                 for p in self.design["parts"]]
        joints = []
        for j in self.joints:
            limits = {"origin": [round(v, 6) for v in j["origin"]]} if j["origin"] is not None else {}
            limits.update(j.get("limits") or {})        # mpe-9: travel limits etc. (absent = as before)
            joints.append(dict(name="%s/joint/%s" % (assembly, j["name"]), assembly_ref=assembly, kind=j["kind"],
                               instance_a=inst(j["a"]), feature_a=j["fa"], instance_b=inst(j["b"]),
                               feature_b=j["fb"], interface_ref="", dof_json="",
                               limits_json=json.dumps(limits, sort_keys=True), ratio=0.0, preload_json="{}",
                               fastener_refs_json=json.dumps([inst(f) for f in j["fasteners"]]),
                               valid=bool(j["valid"]), invalid_reason=j["invalid_reason"], notes=j["notes"],
                               is_prior=True, provenance_id=provenance_id))
        head = dict(name=assembly, display_name=self.design["name"],
                    kind=kind if kind in ASSEMBLY_KINDS else "generic", system_ref="", node_ref="",
                    ground_instance=inst(ground) if ground else "",
                    parameters_json=json.dumps(parameters or {}, sort_keys=True), generator=generator,
                    generator_version=generator_version, notes=notes, provenance="parametric_assembly.write_rows",
                    is_prior=True, provenance_id=provenance_id)
        return {"MechAssembly": [head], "MechPartInstance": parts, "MechJoint": joints}

    def write_rows(self, manager, assembly, **kwargs):
        """Write assembly_rows into the tree (manager= construction via library_rows._put; one schedule_persist).
        An assembly of that name that already exists is left exactly as it is (created False): a name is a hash of
        the parameters, so the same name means the same assembly."""
        from mech import mech_assembly_basis as basis
        from mech.custom.library_rows import _all, _g, _persist, _put

        rows = self.assembly_rows(assembly, **kwargs)
        if any(_g(r, "name") == assembly for r in _all(manager, "MechAssembly")):
            return dict(created=False, rows=rows)
        for cls in ("MechAssembly", "MechPartInstance", "MechJoint"):
            for fields in rows[cls]:
                _put(manager, getattr(basis, cls), fields)
        _persist(manager, "mech-parametric-assembly")
        return dict(created=True, rows=rows)


# ---- pfp-1b: the analysis ------------------------------------------------------------------------------------------

#: generator key -> 'module:function'; function(manager, **parameters) -> dict (ok, assembly, ...).
GENERATORS = {
    "open-frame": "mech.custom.furniture_frames:open_frame",
    # pfp-2 / pfp-3 (test shelving, Dustin 2026-11-28): custom/furniture_units; appended, nothing above changes
    "cubby": "mech.custom.furniture_units:cubby",
    "shelf-unit": "mech.custom.furniture_units:shelf_unit",
    # mpe-9 (Dustin 2026-12-06): generated solenoid actuators (materialsScience.solenoid_geometry); appended
    "solenoid-actuator": "mech.custom.solenoid_assembly:solenoid_actuator",
}


@read_only
def parametric_assembly(manager, generator="open-frame", parameters_json="", **parameters):
    """mech-parametric-assembly: run a named assembly generator (GENERATORS) from a small parameter set; it writes
    MechAssembly + MechPartInstance + MechJoint rows (a new assembly per parameter hash) and returns its summary.
    parameters_json (a JSON object) and keyword parameters are merged, keywords winning."""
    import importlib
    import json

    if generator not in GENERATORS:
        return dict(ok=False, error="unknown generator %r" % generator,
                    suggestion=dict(knob="generator", evidence=sorted(GENERATORS)))
    try:
        merged = dict(json.loads(parameters_json) if parameters_json else {}, **parameters)
    except (TypeError, ValueError) as exc:
        return dict(ok=False, error="parameters_json is not a JSON object: %s" % exc,
                    suggestion=dict(knob="parameters_json"))
    mod, fn = GENERATORS[generator].split(":")
    return getattr(importlib.import_module(mod), fn)(manager, **merged)
