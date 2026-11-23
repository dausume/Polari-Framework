"""Reusable FreeCAD generators. Local XY is the bearing plane, +Z points out."""
import math
import FreeCAD as App
import Part

V = App.Vector
PITCH = 2.4
HEX_AF = 14.0
CLEARANCE = 0.32


def polygon(points):
    vertices = [V(x, y, 0) for x, y in points]
    return Part.Face(Part.makePolygon(vertices + vertices[:1]))


def hex_face(across_flats):
    radius = across_flats / math.sqrt(3)
    return polygon([(radius * math.cos(math.radians(i * 60)),
                     radius * math.sin(math.radians(i * 60))) for i in range(6)])


def blank(face, thickness, round_holes=(), hex_holes=()):
    """Sheet stock or printed plate from a contour and mating-hole pattern."""
    if thickness <= 0:
        raise ValueError('Thickness must be positive')
    for x, y, diameter in round_holes:
        circle = Part.Wire([Part.makeCircle(diameter / 2, V(x, y, 0))])
        face = face.cut(Part.Face(circle))
    for x, y, across_flats in hex_holes:
        face = face.cut(hex_face(across_flats).translated(V(x, y, 0)))
    return face.extrude(V(0, 0, thickness)).removeSplitter()


def rect(width, depth, x=0, y=0):
    return polygon([(x,y),(x+width,y),(x+width,y+depth),(x,y+depth)])


def thread_tool(major_diameter, pitch, clearance, length):
    """Sweep one truncated trapezoid for both the external ridge and the internal cutter."""
    crest = major_diameter / 2 + clearance
    root = crest - pitch / 2.4
    half_base, half_tip = pitch * .375, pitch * 11 / 120
    # Extend two full turns below the nose for both tools to share a phase origin.
    start = -length - 2 * pitch
    height = length + pitch * 4 - .4
    helix = Part.makeHelix(pitch, height, root)
    buried = root - pitch / 15
    profile = [(buried, -half_base), (crest, -half_tip),
               (crest, half_tip), (buried, half_base)]
    points = [V(r, 0, z) for r, z in profile]
    wire = Part.makePolygon(points + points[:1])
    ridge = Part.Wire(helix.Edges).makePipeShell([wire], True, True)
    core = Part.makeCylinder(root, height)
    return core.fuse(ridge).translated(V(0, 0, start))


def threaded_pair(grip=6, clearance=CLEARANCE, *, major_diameter=10, pitch=PITCH, key_af=HEX_AF):
    """Return matching knob and removable insert, in their common zero-engagement phase.

    Dimensions in mm. Grip is the keyed host thickness. Clearance is radial.
    This is a printable coarse profile, with no assigned ISO thread or load rating.
    """
    if not 3 <= grip <= 8 or not .15 <= clearance <= .55:
        raise ValueError('Outside supported grip or radial clearance range')
    if not 8 <= major_diameter <= 12 or not 2 <= pitch <= 3:
        raise ValueError('Outside supported diameter or pitch range')
    if not major_diameter + 2 * clearance + 2 <= key_af <= 20:
        raise ValueError('Key dimensions must leave at least 1 mm of sidewall')
    flange_height = 4
    length = grip + flange_height
    plug = hex_face(key_af).extrude(V(0, 0, grip - .2)).translated(V(0, 0, -grip))
    flange = Part.makeCylinder(key_af / 2 + 2.4, flange_height, V(0, 0, -length))
    cavity = thread_tool(major_diameter, pitch, clearance, length)
    insert = plug.fuse(flange).cut(cavity).removeSplitter()
    major_radius = major_diameter / 2
    shank = thread_tool(major_diameter, pitch, 0, length)
    lead = pitch * .5625
    tail = V(0, 0, -length)
    nose = Part.makeCone(major_radius - pitch / 1.92, major_radius + .1, lead, tail)
    body = Part.makeCylinder(major_radius + .1, length - lead, V(0, 0, -length + lead))
    head = hex_face(key_af + 2).extrude(V(0, 0, 4))
    knob = shank.common(nose.fuse(body)).fuse(head).removeSplitter()
    return knob, insert
