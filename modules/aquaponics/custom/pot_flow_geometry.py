"""Physical dimensions shared by pot-flow simulations and mechanical generation."""

import math
import json

KNOBS = {
    "size_scale",
    "inlet_fraction",
    "outlet_fraction",
    "wick_diameter_mm",
    "mesh_aperture_mm",
}


def rows(manager, kind):
    table = manager.objectTables.get(kind, {})
    return list(table.values()) if isinstance(table, dict) else list(table)


def named(manager, kind, name):
    for row in rows(manager, kind):
        if row.name == name:
            return row
    raise ValueError(f"Unknown {kind}: {name}")


def bounded(value, low, high, field):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{field} must be between {low} and {high}.")
    return float(value)


def cavity_l(g, z0, z1):
    """Volume between two elevations of the inner frustum, measured from the outside base."""
    h, b = g["height"], g["base"]
    a, c = g["bottom_radius"] - g["wall"], g["top_radius"] - g["wall"]
    r0 = a + (c - a) * z0 / h
    r1 = a + (c - a) * z1 / h
    if not b <= z0 <= z1 <= h:
        raise ValueError("Volume interval outside the cavity.")
    return math.pi * (z1 - z0) * (r0 * r0 + r0 * r1 + r1 * r1) / 3e6


def geometry(manager, variant, overrides=None):
    knobs = {k: getattr(variant, k) for k in KNOBS}
    if overrides is not None:
        if not isinstance(overrides, dict) or set(overrides) - KNOBS:
            raise ValueError("Unknown geometry knob.")
        knobs.update(overrides)
    scale = bounded(knobs["size_scale"], 0.65, 1.6, "size_scale")
    inlet = bounded(knobs["inlet_fraction"], 0.03, 0.98, "inlet_fraction")
    outlet = bounded(knobs["outlet_fraction"], 0.06, 0.48, "outlet_fraction")
    if variant.root_feed == "soil-contact" and overrides and "wick_diameter_mm" in overrides:
        raise ValueError("This variant has no wick diameter.")
    wick = bounded(knobs["wick_diameter_mm"], 4, 24, "wick_diameter_mm")
    mesh = bounded(knobs["mesh_aperture_mm"], 0.1, 0.5, "mesh_aperture_mm")
    ports = json.loads(variant.interfaces_json)
    if (
        not isinstance(ports, list)
        or not 1 <= len(ports) <= 2
        or any(p not in ("manual", "tube", "aqueduct") for p in ports)
    ):
        raise ValueError("Use one or two manual, tube or aqueduct inlets.")
    if variant.root_feed not in ("wick", "top", "soil-contact"):
        raise ValueError("Unknown root feed.")
    source = named(manager, "PotDefinition", variant.pot_name)
    from aquaponics.custom.pot_geometry import pot_core_dimensions, validate_pot

    if not validate_pot(manager, source.name).get("valid"):
        raise ValueError("Invalid source pot geometry.")
    core = pot_core_dimensions(source, scale)
    if core["wall_clamped"] or core["base_clamped"]:
        raise ValueError("Scaled vessel is below the pot family minimum thickness.")
    h, b, w, r, rb = [
        core[k] * 10 for k in ("H", "base_th", "wall_th", "top_r", "base_r")
    ]
    if not (
        56 <= min(r, rb) <= max(r, rb) <= 260
        and 100 <= h <= 600
        and 3 <= w <= 18
        and 3 <= b < h / 4
    ):
        raise ValueError("Vessel dimensions outside this hardware family.")
    weir = b + (h - b) * outlet
    tip = b + (h - b) * inlet
    deck = weir + 12
    media_top = h - 32
    if (
        deck + 20 >= media_top
        or (variant.root_feed != "top" and not b + 3 <= tip < weir)
        or (variant.root_feed == "top" and not media_top + 3 < tip < h - 2)
    ):
        raise ValueError(
            "Feed termination must reach the sump for bottom feeding, or clear the medium for top feeding."
        )
    scope = getattr(variant, "cover_scope", "rim")
    if scope not in ("rim", "fill-tube"):
        raise ValueError("Unknown pot cover scope.")
    open_pot = scope == "fill-tube"
    if open_pot:
        if ports != ["manual"] or variant.root_feed == "top":
            raise ValueError(
                "The capped fill tube requires a manually filled bottom reservoir."
            )
        offset = min(r, rb + (r - rb) * tip / h) - w - 13
    else:
        offset = round((r - w) * 0.57, 4)
        if offset < 25 or offset + 10 >= min(r, rb + (r - rb) * tip / h) - w:
            raise ValueError(
                "Feed fittings need clearance from the stem collar and vessel wall."
            )
    feeds = [-offset, offset] if len(ports) == 2 else [offset]
    return dict(
        height=h,
        base=b,
        wall=w,
        top_radius=r,
        bottom_radius=rb,
        ports=ports,
        feed_y=feeds,
        feed=variant.root_feed,
        inlet_z=tip,
        outlet_lip_z=weir,
        outlet_bore=10.0,
        deck_z=deck,
        media_top=media_top,
        **(
            {"soil_pocket": {
                "radius": round((min(r, rb) - w) * 0.24, 3),
                "depth": deck - (b + 2),
                "wall": 2.0,
                "hole_radius": 1.0,
            }}
            if variant.root_feed == "soil-contact" else {"wick_diameter": wick}
        ),
        mesh_aperture=mesh,
        source_pot=source.name,
        **({"cover_scope": scope} if open_pot else {}),
    )
