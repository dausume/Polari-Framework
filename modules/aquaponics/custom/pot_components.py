"""Dimensioned vessel, feed path and barrier parts for both CAD and water balances."""

import math
from mech.custom.bench_catalog import PARAMETERS, PRESETS, fixture_ids
from mech.custom.parametric_assembly import ParametricAssembly, revision

VERSION = "pot-flow-1"
from .pot_flow_geometry import geometry


def build(manager, variant, overrides=None):
    g = geometry(manager, variant, overrides)
    r, h, b, w = g["top_radius"], g["height"], g["base"], g["wall"]
    rb = g["bottom_radius"]
    deck = g.get("deck_z")
    tip = g["inlet_z"]
    feeds = g["feed_y"]
    open_pot = g.get("cover_scope") == "fill-tube"
    bottom = "distributor" in g
    channel = g.get("channel")
    connection = {}
    if channel:
        connection = dict(port_y=min(rb + (r-rb)*z/h for z in (b, b+6)) - w - 5,
                          port_end=max(rb, r) + 7, port_z=b+3)
    bolt_r = r + 13
    bolts = [
        [round(bolt_r * math.cos(a), 5), round(bolt_r * math.sin(a), 5)]
        for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)
    ]
    aid = "pot-" + revision([variant.name, g, VERSION])
    title = f"Bottom-feed pot • {channel['target_pct']:g}% saturated soil" if channel else variant.display_name
    assembly = ParametricAssembly(aid, title)
    ids = {}

    def part(occ, family, dims, xyz=(0, 0, 0)):
        ids[occ] = assembly.part(occ, family, dims, VERSION, xyz)

    def seat(parent, child, key, site=None, bond=False):
        site = site or child
        kind = "bond" if bond else "mount_face"
        fa = assembly.feature(ids[parent], site, kind, key, "socket")
        fb = assembly.feature(ids[child], "mount", kind, key, "male")
        assembly.join(
            "seat-" + child, parent, child, "bond" if bond else "mount", fa, fb
        )

    part(
        "body",
        "pot-body",
        dict(
            height=h,
            base=b,
            wall=w,
            rt=r,
            rb=rb,
            **(connection if channel else ({"guide_y": feeds[0]} if open_pot else {"bolts": bolts})),
            **({"deck": deck} if deck is not None else {}),
            **({} if bottom else {"overflow_z": g["outlet_lip_z"] + 5}),
            bore=10,
        ),
    )
    rim_key = "rim-" + revision([r, w, bolts])
    if deck is not None:
        deck_r = min(rb + (r - rb) * z / h for z in (deck, deck + 3)) - w - 0.4
        part(
            "deck",
            "media-deck",
            dict(
                radius=deck_r,
                wick=g["wick_diameter"] if g["feed"] == "wick" else 0,
                feed_y=feeds if g["feed"] != "top" and not channel else [],
                **({"distributor": g["distributor"]} if bottom else {}),
            ),
            (0, 0, deck),
        )
        seat("body", "deck", "deck-" + revision([deck_r]), bond=bottom)
    if g["feed"] == "wick":
        part(
            "wick",
            "capillary-wick",
            dict(diameter=g["wick_diameter"], length=deck + 12 - b - 1),
            (0, 0, b + 1),
        )
        seat("deck", "wick", "wick-" + str(g["wick_diameter"]))
    if not open_pot:
        part("gasket", "rim-gasket", dict(ro=r, ri=r - w), (0, 0, h))
        seat("body", "gasket", rim_key)
        part(
            "lid", "clamp-lid", dict(radius=r, bolts=bolts, feed_y=feeds), (0, 0, h + 1)
        )
        seat("gasket", "lid", "lid-" + rim_key)
        part("collar", "slit-stem-diaphragm", dict(radius=15, slit=0.2), (0, 0, h + 4))
        seat("lid", "collar", "bonded-stem-flange-30", bond=True)
        fixture = dict(zip(PARAMETERS, PRESETS[1]))
        screw, insert = fixture_ids(fixture)
        for i, (x, y) in enumerate(bolts):
            ins, knob = f"insert-{i}", f"knob-{i}"
            assembly.part(ins, "", {}, VERSION, (x, y, h), existing=insert)
            assembly.part(
                knob,
                "",
                {},
                VERSION,
                (x, y, h + 4),
                existing=screw,
                rotation_deg=360 * 4 / fixture["pitch"],
            )
            socket = assembly.feature(
                ids["body"], ins, "key", "keyed-fixture-14-6", "socket"
            )
            assembly.join("key-" + ins, "body", ins, "key", socket, insert + ":key")
            assembly.join(
                "turn-" + knob,
                ins,
                knob,
                "thread",
                insert + ":thread",
                screw + ":thread",
            )
    for i, (mode, y) in enumerate(zip(g["ports"], feeds)):
        port = f"inlet-{i}"
        seat_z = h if open_pot else h + 4
        screen_parent = port
        if channel:
            profile = dict(definition=channel["math_shape"], wall=channel["wall_mm"])
            key = channel["math_shape"]["name"]
            part(port, "perimeter-feed", dict(**profile, **connection, base=b, height=h))
            seat("body", port, "bottom-feed-spigot-4.8", bond=True)
            part("channel-cover", "perimeter-cover", dict(**profile, mouth_y=y), (0, 0, h))
            seat(port, "channel-cover", key + "-cover", bond=True)
            screen_parent = "channel-cover"
        else:
            part(port, "feed-drop", dict(length=seat_z - tip), (0, y, tip))
            support = "deck" if bottom else ("body" if open_pot else "lid")
            seat(support, port, "feed-drop-seat-16", bond=True)
        screen = f"screen-{i}"
        part(
            screen,
            "inlet-screen",
            dict(radius=6.9, aperture=g["mesh_aperture"]),
            (0, y, seat_z + 1),
        )
        seat(screen_parent, screen, "screen-seat-13.8", bond=True)
        adapter = f"adapter-{i}"
        part(adapter, "feed-" + mode, dict(bore=10), (0, y, seat_z + 1.5))
        seat(screen_parent, adapter, "adapter-seat-16", bond=True)
        if open_pot:
            # A removable elastomer stopper seats only against the funnel's upper bore.
            part(
                "fill-cap",
                "tapered-fill-stopper",
                dict(mouth_radius=15, nose_radius=10, depth=6, **({"vent_radius": 1} if bottom else {})),
                (0, y, seat_z + 1.5 + 12 - 6),
            )
            seat(adapter, "fill-cap", "tapered-funnel-30x20x6")
    if bottom:
        return g, assembly
    z = g["outlet_lip_z"] + 5
    part(
        "overflow",
        "overflow-tail",
        dict(length=w + 20, bore=10),
        (rb + (r - rb) * z / h - w - 1, 0, z),
    )
    seat("body", "overflow", "overflow-socket-14", bond=True)
    part(
        "exit-screen",
        "outlet-screen",
        dict(radius=4.98, aperture=g["mesh_aperture"]),
        (rb + (r - rb) * z / h + (6 if deck is not None else -w - 1), 0, z),
    )
    seat("overflow", "exit-screen", "outlet-screen-seat-10", bond=True)
    return g, assembly
