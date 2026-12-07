"""Compile a bench design into occurrence-level join operations and nested composition nodes."""

import json
import math
import re
from .bench_catalog import METHODS
from .chassis import process


def short_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("Invalid assembly, occurrence or step identifier.")
    return value


def named(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        raise ValueError("Use a name between 1 and 120 characters.")
    return value.strip()


def ground_occurrence(design, occurrences):
    """The fixed body the DOF count is relative to: the design's `ground` occurrence, else its first occurrence.

    mech's dof_solver refuses an assembly with no ground_instance, so a design that does not name one still gets the first
    occurrence; `ground_basis` says which of the two happened, so a page never presents the default as a choice."""
    ground = design.get("ground")
    if ground is None:
        return next(iter(occurrences), None)
    if short_id(ground) not in occurrences:
        raise ValueError("The ground must be one of the design's occurrences.")
    return ground


def ground_basis(design):
    return "named" if design.get("ground") is not None else "first-occurrence-default"


def compile_design(catalog, design):
    if not isinstance(design, dict) or set(design) - {"ground"} != {"id", "name", "parts", "steps"}:
        raise ValueError("Expected an assembly design.")
    scope = "bench-" + short_id(design.get("id"))
    title = named(design.get("name"))
    parts, steps = design.get("parts"), design.get("steps")
    if (
        not isinstance(parts, list)
        or not isinstance(steps, list)
        or len(parts) > 500
        or len(steps) > 500
    ):
        raise ValueError("Design supports up to 500 occurrences and steps.")
    rows = {
        k: []
        for k in (
            "MechAssembly",
            "MechPartInstance",
            "PartComponentDefinition",
            "RoutingDefinition",
            "RoutingOperation",
            "CompositionNode",
            "InterfaceDefinition",
            "MechJoint",
            "FunctionalPartDefinition",
            "ConstructionVariantDefinition",
        )
    }
    instances = {}
    owners = {}
    group_members = {}
    used_features = set()
    ids = set()

    def member(ref):
        return dict(ref=ref, kind="node" if ref in group_members else "component", quantity=1)

    for item in parts:
        if not isinstance(item, dict) or set(item) - {"placement"} != {"id", "part"}:
            raise ValueError("Invalid part occurrence.")
        key = short_id(item.get("id"))
        if key in instances:
            raise ValueError("Duplicate occurrence.")
        part = item.get("part")
        catalog.resolve(part)
        instances[key] = part
        component = scope + "/component/" + key
        owners[key] = component
        rows["PartComponentDefinition"].append(
            dict(name=component, display_name=catalog.summary(part)["name"], shape_units="mm")
        )
        placement = item.get("placement")
        if "placement" in item:
            if not isinstance(placement, dict) or set(placement) != {
                "origin",
                "rotation",
            }:
                raise ValueError("Placement requires an origin and quaternion.")
            for field, length in (("origin", 3), ("rotation", 4)):
                coords = placement[field]
                if (
                    not isinstance(coords, list)
                    or len(coords) != length
                    or not all(
                        type(v) in (float, int) and abs(v) < 1e9 and math.isfinite(v)
                        for v in coords
                    )
                ):
                    raise ValueError("Invalid placement coordinates.")
            if not math.isclose(
                sum(v * v for v in placement["rotation"]), 1, abs_tol=1e-6
            ):
                raise ValueError("Placement rotation must be a unit quaternion.")
        rows["MechPartInstance"].append(
            dict(
                name=scope + "/part/" + key,
                assembly_ref=scope,
                variant_ref=part,
                component_ref=component,
                **(
                    {
                        "placement_json": json.dumps(
                            {**placement, "placement_basis": "given"}
                        )
                    }
                    if placement
                    else {}
                ),
            )
        )
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict) or set(step) - {"tool_use"} != {
            "id",
            "a",
            "b",
            "fa",
            "fb",
            "method",
        }:
            raise ValueError("Invalid join.")
        use = step.get("tool_use")
        if "tool_use" in step:
            if not isinstance(use, dict) or set(use) != {
                "method",
                "tool_refs",
                "approach",
                "workholding",
                "acceptance",
            }:
                raise ValueError("Provide a complete hand or tool plan.")
            refs = use["tool_refs"]
            if (
                not isinstance(refs, list)
                or len(refs) > 16
                or any(not isinstance(t, str) or not t.strip() or len(t) > 120 for t in refs)
            ):
                raise ValueError("Use up to 16 named tools.")
            for field in ("approach", "workholding", "acceptance"):
                if not isinstance(use[field], str) or len(use[field]) > 500:
                    raise ValueError("Tool instructions must be text up to 500 characters.")
        key = short_id(step.get("id"))
        if key in ids:
            raise ValueError("Duplicate join ID.")
        ids.add(key)
        a, b = short_id(step.get("a")), short_id(step.get("b"))
        if a not in instances or b not in instances or a == b:
            raise ValueError("A join requires two different, existing occurrences.")
        fa, fb = step.get("fa"), step.get("fb")
        if not all(isinstance(f, str) and f in catalog.features for f in (fa, fb)):
            raise ValueError("Unknown part feature.")
        match = catalog.mate(instances[a], fa, instances[b], fb)
        if match["method"] != step.get("method"):
            raise ValueError("Method does not match the two selected features.")
        reserved = {a: match["reserves"], b: match["mate_reserves"]}
        for occ, features in reserved.items():
            for feature in features:
                if (occ, feature) in used_features:
                    raise ValueError("This feature is already joined on that occurrence.")
                used_features.add((occ, feature))
        left, right = owners[a], owners[b]
        if left == right:
            raise ValueError("These occurrences already belong to the same subassembly.")
        output = scope + "/node/" + key
        interface = scope + "/interface/" + key
        op = scope + "/join/" + key
        inputs = []
        for ref, occ, feature in [(left, a, fa), (right, b, fb)]:
            inputs.append(
                dict(
                    kind="assembly" if ref in group_members else "part",
                    ref=ref if ref in group_members else scope + "/part/" + occ,
                    occurrence_ref=scope + "/part/" + occ,
                    feature_ref=feature,
                    reserved_features=reserved[occ],
                )
            )
        rows["CompositionNode"].append(
            dict(
                name=output,
                display_name=f"{index}. " + match["label"],
                members_json=json.dumps([member(left), member(right)]),
            )
        )
        kind = {
            "pass": "cylindrical",
            "thread": "screw",
            "fit": "cylindrical",
            "seat": "grid",
            "mount": "fixed",
            "mesh": "belt",
            "key": "slider",
            "slide": "slider",
            "bond": "fixed",
            "solder": "fixed",
        }[match["method"]]
        pitch = 0
        if kind == "screw":
            for feature in (fa, fb):
                if catalog.features[feature]["kind"] == "thread":
                    pitch = json.loads(catalog.features[feature]["dims_json"]).get("pitch") or pitch
        rows["MechJoint"].append(
            dict(
                name=scope + "/joint/" + key,
                assembly_ref=scope,
                kind=kind,
                instance_a=inputs[0]["occurrence_ref"],
                instance_b=inputs[1]["occurrence_ref"],
                feature_a=fa,
                feature_b=fb,
                interface_ref=interface,
                ratio=pitch,
                notes="Nominal assembly motion. Placement, retention and load capacity require separate qualification.",
            )
        )
        _, retention, separable = METHODS[match["method"]]
        rows["InterfaceDefinition"].append(
            dict(
                name=interface,
                node_ref=output,
                member_a=left,
                member_b=right,
                retention_scheme=retention,
                designed_separable=separable,
                realization_level="theoretical",
            )
        )
        rows["RoutingOperation"].append(
            dict(
                name=op,
                routing_ref=scope + "/route",
                sequence=index,
                kind="join",
                summary=match["label"],
                join_method=match["method"],
                tool_use_json=json.dumps(use or {}),
                join_inputs_json=json.dumps(inputs),
                join_output_node_ref=output,
                capability_rung_ref="T0"
                if (not use or use["method"] == "hand")
                and match["method"] == "thread"
                and all(catalog.summary(instances[k])["generated"] for k in (a, b))
                else "",
                notes="Planned operation; physical fit and tool access unverified.",
            )
        )
        group_members[output] = group_members.get(left, [a]) + group_members.get(right, [b])
        for occ in group_members[output]:
            owners[occ] = output
    roots = list(dict.fromkeys(owners.values()))
    if len(roots) == 1 and roots[0] in group_members:
        root = roots[0]
    else:
        root = scope + "/root"
        rows["CompositionNode"].append(
            dict(name=root, display_name=title, members_json=json.dumps([member(r) for r in roots]))
        )
    ground = ground_occurrence(design, instances)
    rows["MechAssembly"].append(
        dict(name=scope, display_name=title, kind="generic", node_ref=root,
             ground_instance=scope + "/part/" + ground if ground else "")
    )
    rows["FunctionalPartDefinition"].append(dict(name=scope + "/function", display_name=title))
    rows["ConstructionVariantDefinition"].append(
        dict(
            name=scope + "/variant",
            display_name=title,
            functional_ref=scope + "/function",
            node_ref=root,
            routing_ref=scope + "/route",
        )
    )
    rows["RoutingDefinition"].append(
        dict(
            name=scope + "/route",
            display_name=title,
            variant_ref=scope + "/variant",
            per_unit="assembly",
        )
    )
    # Carry the selected definitions alongside their occurrences so math-generated variants
    # retain their dimensions, feature keys, and provenance outside the picker.
    variant_ids = set(instances.values())
    variant_fields = (
        "name",
        "family_ref",
        "size_key",
        "designation",
        "axis_values_json",
        "dims_json",
        "length_mm",
        "mass_g",
        "mass_g_basis",
        "item_ref",
        "is_prior",
        "provenance_id",
        "notes",
    )
    feature_fields = (
        "name",
        "variant_ref",
        "kind",
        "key",
        "role",
        "origin_json",
        "axis_json",
        "extent_mm",
        "dims_json",
        "dof_free_json",
        "load_rating_json",
        "basis",
        "is_prior",
        "provenance_id",
        "notes",
    )
    features = [f for f in catalog.features.values() if f["variant_ref"] in variant_ids]
    rows["MechFeature"] = [{k: f[k] for k in feature_fields if k in f} for f in features]
    rows["MechPartVariant"] = []
    for part in dict.fromkeys(instances.values()):
        row = catalog.parts[part]
        variant = {k: row[k] for k in variant_fields if k in row}
        variant["interfaces_json"] = json.dumps(
            [f["name"] for f in features if f["variant_ref"] == part]
        )
        rows["MechPartVariant"].append(variant)
    family_fields = ('name','display_name','category','standard','standard_url','generator','generator_version',
                     'material_default_ids_json','dimension_source_ref','provenance_id','notes')
    rows['MechPartFamily']=[]
    for family in dict.fromkeys(row.get('family_ref') for row in rows['MechPartVariant']):
        if family:
            source = catalog.families.get(family,dict(name=family,display_name=family))
            rows['MechPartFamily'].append({k:source[k] for k in family_fields if k in source})
    return rows


def process_plan(rows):
    """Project the same routing to the existing Voron process replay contract."""
    tools, operations, producers = set(), [], {}
    for step in rows["RoutingOperation"]:
        inputs = json.loads(step["join_inputs_json"])
        parents = [i["ref"] for i in inputs if i["kind"] == "assembly"]
        output = step["join_output_node_ref"]
        operation = dict(
            id=step["name"],
            kind="engage",
            requires=[producers[p] for p in parents],
            part_refs=[i["occurrence_ref"] for i in inputs],
            preconditions={p: True for p in parents},
            effects={output: True},
            evidence=[i["feature_ref"] for i in inputs],
        )
        use = json.loads(step.get("tool_use_json", "{}"))
        if use:
            operation["tool_use"] = use
            tools.update(use["tool_refs"])
        operations.append(operation)
        producers[output] = step["name"]
    return process.validate(
        dict(
            schema=process.SCHEMA,
            assembly_ref=rows["MechAssembly"][0]["name"],
            part_refs=[p["name"] for p in rows["MechPartInstance"]],
            tool_refs=sorted(tools),
            operations=operations,
            initial_facts={},
        )
    )
