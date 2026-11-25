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


def hydraulic_family(feed):
    if feed == "soil-contact":
        return "bottom-feed"
    if feed in ("surface-through", "buried-through"):
        return "aqueduct"
    return "wick-reservoir" if feed == "wick" else "top-fed-sump"


def geometry(manager, variant, overrides=None):
    from .bottom_feed_design import DESIGN_FIELDS, design_channel
    knobs = {k: getattr(variant, k) for k in KNOBS}
    if overrides is not None:
        if not isinstance(overrides, dict) or set(overrides) - KNOBS - DESIGN_FIELDS:
            raise ValueError("Unknown geometry knob.")
        if DESIGN_FIELDS.intersection(overrides) and (variant.root_feed != "soil-contact" or "target_pct" not in overrides):
            raise ValueError("Saturation design inputs require a bottom-feed pot and a target percentage.")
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
    if variant.root_feed not in ("wick", "top", "soil-contact", "surface-through", "buried-through"):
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
    bottom = variant.root_feed == "soil-contact"
    if bottom and overrides and {"inlet_fraction", "outlet_fraction"} & overrides.keys():
        raise ValueError("Bottom-feed geometry uses a closed distribution chamber.")
    weir = b + (h - b) * outlet
    tip = b + (h - b) * inlet
    deck = b + 6 if bottom else weir + 12
    if bottom:
        tip = b + 2
    media_top = h - 32
    through = hydraulic_family(variant.root_feed) == "aqueduct"
    if through and not b + 3 < weir < min(tip - 10, media_top - 10):
        raise ValueError("The screened outlet must be in soil below the inlet.")
    if variant.root_feed == "buried-through" and tip >= media_top:
        raise ValueError("Buried inlet must terminate inside the soil.")
    if (
        deck + 20 >= media_top
        or (variant.root_feed == "wick" and not b + 3 <= tip < weir)
        or (variant.root_feed in ("top", "surface-through") and not media_top + 3 < tip < h - 2)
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
    g = dict(
        height=h,
        base=b,
        wall=w,
        top_radius=r,
        bottom_radius=rb,
        ports=ports,
        feed_y=feeds,
        feed=variant.root_feed,
        inlet_z=tip,
        **({} if bottom else {"outlet_lip_z": weir, "outlet_bore": 10.0}),
        **({"soil_base_z": b} if through else {"deck_z": deck}),
        media_top=media_top,
        **(
            {"distributor": {"holes": 12, "hole_radius": 1.5, "plate_mm": 3.0,
                             "tube_bore_radius": 5.0, "tube_outer_radius": 8.0}}
            if bottom else {"wick_diameter": wick}
        ),
        mesh_aperture=mesh,
        source_pot=source.name,
        **({"cover_scope": scope} if open_pot else {}),
    )
    if overrides and "target_pct" in overrides:
        g["channel"] = design_channel(manager, g, overrides)
        g["feed_y"] = [g["channel"]["mouth_y_mm"]]
    return g
