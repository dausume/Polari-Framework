"""Revolve an editable axial/radial section. Lengths and radii are in mm."""
import math


def shape(recipe):
    import FreeCAD as App
    import Part

    if recipe['schema'] != 'polari.turned-section.v1' or recipe['units'] != 'mm':
        raise ValueError('Expected a millimetre turned section')
    origin = App.Vector(*recipe['origin_mm'])
    axis = App.Vector(*recipe['axis'])
    radial = App.Vector(*recipe['radial'])
    if not all(math.isfinite(v) for vector in (origin, axis, radial) for v in vector):
        raise ValueError('Expected finite frame coordinates')
    if max(abs(axis.Length - 1), abs(radial.Length - 1), abs(axis.dot(radial))) > 1e-9:
        raise ValueError('Expected an orthonormal section frame')

    def point(pair):
        station, radius = pair
        if not all(map(math.isfinite, pair)) or radius < -1e-7:
            raise ValueError('Invalid axial station or radius')
        return origin + axis * station + radial * max(radius, 0.)

    edges = []
    for segment in recipe['segments']:
        points = [point(pair) for pair in segment]
        if len(points) == 2:
            edges.append(Part.makeLine(*points))
        elif len(points) == 3:
            edges.append(Part.Arc(*points).toShape())
        else:
            raise ValueError('Expected line endpoints or three circular arc points')
    wire = Part.Wire(edges)
    if not wire.isClosed() or not wire.isValid():
        raise ValueError('Invalid section boundary')
    face = Part.Face(wire)
    if not face.isValid() or face.Area <= 0:
        raise ValueError('Invalid section face')
    result = face.revolve(origin, axis, 360)
    if len(result.Solids) != 1 or not result.isValid() or result.Volume <= 0:
        raise ValueError('Invalid revolved solid')
    return result


def extract(solid):
    """Sample analytic line/arc parameters from a meridional half-section."""
    import FreeCAD as App
    import Part

    surfaces = [face.Surface for face in solid.Faces]
    cylinder = next((s for s in surfaces if type(s).__name__ == 'Cylinder'), None)
    if cylinder is None:
        raise ValueError('Missing cylindrical datum')
    origin, axis = cylinder.Center, cylinder.Axis
    for s in surfaces:
        if type(s).__name__ not in ('Plane', 'Cylinder', 'Cone', 'Toroid', 'Sphere'):
            raise ValueError('Unsupported source surface')
        if type(s).__name__ != 'Sphere' and axis.cross(s.Axis).Length > 1e-6:
            raise ValueError('Nonparallel source axis')
    seed = min((App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)),
               key=lambda v: abs(axis.dot(v)))
    radial = axis.cross(seed)
    radial.normalize()
    extent = 2 * (solid.BoundBox.DiagonalLength + (solid.CenterOfMass - origin).Length + 1)
    low, high = origin - axis * extent, origin + axis * extent
    reach = radial * extent
    patch = Part.Face(Part.makePolygon([low, high, high + reach, low + reach, low]))
    section = solid.common(patch)
    if len(section.Faces) != 1 or len(section.Faces[0].Wires) != 1:
        raise ValueError('Expected a single meridional region without enclosed cavities')

    segments = []
    for edge in section.Faces[0].OuterWire.OrderedEdges:
        a, b = edge.FirstParameter, edge.LastParameter
        if edge.Orientation == 'Reversed':
            a, b = b, a
        kind = type(edge.Curve).__name__
        if kind not in ('Line', 'Circle'):
            raise ValueError('Unsupported meridional curve')
        segment = []
        for t in ([a, b] if kind == 'Line' else [a, (a+b)/2, b]):
            delta = edge.valueAt(t) - origin
            segment.append([delta.dot(axis), delta.dot(radial)])
        segments.append(segment)
    return dict(schema='polari.turned-section.v1', units='mm', origin_mm=list(origin),
                axis=list(axis), radial=list(radial), segments=segments)
