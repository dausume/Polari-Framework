"""Named configurations of one pot body. Inputs specify independently plumbable ports."""

import json


def variant(name, title, feed, interfaces, inlet, outlet):
    return dict(
        name=name,
        display_name=title,
        pot_name="demo-herb-pot",
        root_feed=feed,
        interfaces_json=json.dumps(interfaces),
        size_scale=1.0,
        inlet_fraction=inlet,
        outlet_fraction=outlet,
        wick_diameter_mm=10.0,
        mesh_aperture_mm=0.30,
    )


SEED_POT_FLOW_VARIANTS = [
    variant(
        "manual-wick",
        "Manual screened fill • wick reservoir",
        "wick",
        ["manual"],
        0.10,
        0.18,
    ),
    variant("tube-wick", "Tube-fed • wick reservoir", "wick", ["tube"], 0.10, 0.18),
    variant(
        "aqueduct-top",
        "Covered aqueduct • top-fed medium",
        "top",
        ["aqueduct"],
        0.92,
        0.12,
    ),
    variant(
        "hybrid-wick",
        "Manual or tube fill • wick reservoir",
        "wick",
        ["manual", "tube"],
        0.10,
        0.18,
    ),
    variant(
        "dual-top",
        "Tubing and aqueduct • top-fed medium",
        "top",
        ["tube", "aqueduct"],
        0.92,
        0.12,
    ),
    variant("aqueduct-surface-entry", "Aqueduct • surface inlet and low soil outlet",
            "surface-through", ["aqueduct"], 0.92, 0.08),
    variant("aqueduct-buried-entry", "Aqueduct • buried inlet and low soil outlet",
            "buried-through", ["aqueduct"], 0.55, 0.08),
    dict(
        variant(
            "open-manual-wick",
            "Open soil • cord wick and capped fill tube",
            "wick",
            ["manual"],
            0.10,
            0.18,
        ),
        cover_scope="fill-tube",
    ),
    dict(
        variant(
            "open-manual-bottom-fed",
            "Bottom-feed • manual fill beneath the soil plate",
            "soil-contact",
            ["manual"],
            0.10,
            0.18,
        ),
        cover_scope="fill-tube",
    ),
]


def _study(name, title, variants, network, plants, sources, return_to=None):
    trial = dict(
        hours=72,
        step_minutes=30,
        network=network,
        tier_spacing_mm=500,
        initial_root_fraction=0,
        vpd_kpa=1,
        tiers=[dict(plant=p, variant=variants[0]) for p in plants],
        sources=sources,
        return_to=return_to,
        medium="coir-perlite-mix",
    )
    candidates = [
        dict(variant=v, knobs={"size_scale": scale})
        for v in variants
        for scale in (0.8, 1.0, 1.2)
    ]
    if return_to is not None:
        candidates += [
            dict(c, plants=["dwarf-pepper", "sweet-basil", "sweet-basil"])
            for c in candidates
        ]
    return dict(
        name=name,
        display_name=title,
        scenario_json=json.dumps(trial),
        candidates_json=json.dumps(candidates),
        objective="worst_nutrient",
    )


_MANUAL = dict(
    water="hydroponic-reservoir",
    capacity_l=5,
    dose_l=0.45,
    interval_hours=12,
    port=0,
    interface="manual",
)
_TUBE = dict(
    water="hydroponic-reservoir",
    capacity_l=10,
    dose_l=3,
    interval_hours=12,
    duration_hours=3,
    source_surface_z_mm=1650,
    port=0,
    interface="tube",
)
_CHANNEL = dict(
    water="tilapia-aquaponic-loop",
    capacity_l=8,
    dose_l=2.4,
    interval_hours=12,
    duration_hours=2,
    start_hour=6,
    source_surface_z_mm=1650,
    port=1,
    interface="aqueduct",
)
_PLANTS = ["sweet-basil", "dwarf-pepper", "sweet-basil"]
SEED_POT_FLOW_SCENARIOS = [
    _study(
        "hand-watered-herb",
        "Hand-watered basil",
        ["manual-wick", "hybrid-wick"],
        "parallel",
        ["sweet-basil"],
        [_MANUAL],
    ),
    _study(
        "one-feed-tower",
        "Tube-fed mixed tower",
        ["tube-wick", "dual-top"],
        "cascade",
        _PLANTS,
        [_TUBE],
    ),
    _study(
        "two-feed-return",
        "Two-source tower with return to the first tank",
        ["dual-top"],
        "cascade",
        _PLANTS,
        [_TUBE, _CHANNEL],
        0,
    ),
]
