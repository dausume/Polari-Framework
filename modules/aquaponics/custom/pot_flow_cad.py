"""FreeCAD solid builders. Dimensions are in millimetres; component origins come from the bench."""

import math
import FreeCAD as App
import Part


def cylinder(r, h, x=0, y=0, z=0):
    return Part.makeCylinder(r, h, App.Vector(x, y, z))


def cone(rb, rt, h, z=0):
    if abs(rb - rt) < 1e-9:
        return cylinder(rb, h, z=z)
    return Part.makeCone(rb, rt, h, App.Vector(0, 0, z))


def ring(ro, ri, h):
    return cylinder(ro, h).cut(cylinder(ri, h))


def flange(r, bolts, thick):
    # A continuous flange makes the external clamping lands independent of pot taper.
    return cylinder(math.hypot(*bolts[0]) + 12, thick)


def component_shape(family, d):
    if family == "pot-body":
        h, b, w, rt, rb = (d[k] for k in ("height", "base", "wall", "rt", "rb"))
        radius = lambda z: rb + (rt - rb) * z / h
        body = cone(rb, rt, h)
        if d.get("bolts"):
            body = body.fuse(
                flange(rt, d["bolts"], 6).translated(App.Vector(0, 0, h - 6))
            )
        body = body.cut(cone(radius(b) - w, radius(h + 1) - w, h + 1 - b, b))
        if "guide_y" in d:
            y = d["guide_y"]
            # A local rim lug carries the fill tube. The rest of the soil surface is open.
            pad = cylinder(11, 3, y=y, z=h - 3)
            arm = Part.makeBox(18, rt - y, 3, App.Vector(-9, y, h - 3))
            lug = pad.fuse(arm).common(cone(rb, rt, h))
            body = body.fuse(lug).cut(cylinder(8.15, 3, y=y, z=h - 3))
        shelf = cylinder(radius(d["deck"]) - w + 1, 2, z=d["deck"] - 2).cut(
            cylinder(radius(d["deck"]) - w - 4, 2, z=d["deck"] - 2)
        )
        body = body.fuse(shelf)
        for x, y in d.get("bolts", []):
            body = body.cut(
                hex_face(14.5)
                .extrude(App.Vector(0, 0, 8))
                .translated(App.Vector(x, y, h - 7))
            )
        z = d["overflow_z"]
        bore = Part.makeCylinder(
            7.15, rt + rb, App.Vector(0, 0, z), App.Vector(1, 0, 0)
        )
        return body.cut(bore)
    if family == "clamp-lid":
        lid = flange(d["radius"], d["bolts"], 3).cut(cylinder(10, 3))
        for x, y in d["bolts"]:
            lid = lid.cut(cylinder(5.4, 3, x, y))
        for y in d["feed_y"]:
            lid = lid.cut(cylinder(8.15, 3, y=y))
        return lid
    if family == "rim-gasket":
        return ring(d["ro"], d["ri"], 1)
    if family == "slit-stem-diaphragm":
        return cylinder(d["radius"], 1).cut(
            Part.makeBox(16, d["slit"], 1, App.Vector(-8, -d["slit"] / 2, 0))
        )
    if family == "media-deck":
        deck = cylinder(d["radius"], 3)
        if d["wick"]:
            deck = deck.cut(cylinder(d["wick"] / 2 + 0.15, 3))
        for y in d["feed_y"]:
            deck = deck.cut(cylinder(8.3, 3, y=y))
        for i in range(12):
            phi = 2 * math.pi * (i + 0.5) / 12
            deck = deck.cut(
                cylinder(
                    1.5,
                    3,
                    0.78 * d["radius"] * math.cos(phi),
                    0.78 * d["radius"] * math.sin(phi),
                )
            )
        if "soil_pocket" in d:
            pocket = d["soil_pocket"]
            r, depth, wall = (pocket[k] for k in ("radius", "depth", "wall"))
            # A continuous column of planting medium fills this recess from above.
            deck = deck.fuse(cylinder(r, depth, z=-depth))
            deck = deck.cut(cylinder(r - wall, depth + 3 - wall, z=wall-depth))
            holes = [(0, 0)] + [
                (0.62 * r * math.cos(i * math.pi / 3), 0.62 * r * math.sin(i * math.pi / 3))
                for i in range(6)
            ]
            for x, y in holes:
                deck = deck.cut(cylinder(pocket["hole_radius"], wall, x, y, -depth))
            deck = deck.removeSplitter()
        return deck
    if family == "capillary-wick":
        return cylinder(d["diameter"] / 2, d["length"])
    if family == "feed-drop":
        return ring(8, 5, d["length"]).fuse(
            ring(10, 5, 1).translated(App.Vector(0, 0, d["length"]))
        )
    if family == "feed-manual":
        return cone(10, 17, 12).cut(cone(5, 15, 12))
    if family == "tapered-fill-stopper":
        depth, radius = d["depth"], d["mouth_radius"]
        plug = cone(d["nose_radius"], radius, depth)
        return plug.fuse(cylinder(radius + 3, 3, z=depth)).fuse(
            cylinder(5, 7, z=depth + 3)
        )
    if family == "feed-tube":
        return ring(6, 5, 17).fuse(ring(10, 5, 2))
    if family == "feed-aqueduct":
        # Receiving box with an open upper edge toward the upstream channel; base drains into screen.
        box = Part.makeBox(24, 30, 16, App.Vector(-12, -15, 0))
        cavity = Part.makeBox(20, 26, 16, App.Vector(-10, -13, 2))
        notch = Part.makeBox(14, 5, 7, App.Vector(-7, 12, 10))
        return box.cut(cavity).cut(notch).cut(cylinder(5, 3))
    if family == "overflow-tail":
        tail = ring(7, 5, d["length"])
        tail.rotate(App.Vector(), App.Vector(0, 1, 0), 90)
        return tail
    if family in ("inlet-screen", "outlet-screen"):
        # Procurement envelopes for woven mesh. The aperture is a specification, not a solid hydraulic plug.
        screen = cylinder(d["radius"], 0.5)
        if family == "outlet-screen":
            screen.rotate(App.Vector(), App.Vector(0, 1, 0), 90)
        return screen
    raise ValueError("Unknown part family " + family)
