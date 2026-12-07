"""Choose a constant-area upright passage around a circular keep-out, in mm."""
import hashlib
import json
import math

from .shape_geometry import primitive_properties


def size_channel(area, keepout, z0, z1, round_limit, band_width):
    """Return a MathShapeDefinition of the usable column (native shape units cm)."""
    if min(area, keepout, round_limit, band_width, z1-z0) <= 0:
        raise ValueError("Channel dimensions must be positive.")
    height = (z1 - z0) / 10
    center_z = (z1 + z0) / 20
    radius = math.sqrt(area / math.pi)
    if radius <= round_limit:
        shape = "round"
        kind = "cylinder"
        mouth = keepout + radius
        params = dict(radius=radius/10, center=[0, mouth/10, center_z], height=height, axis="z")
    else:
        band = (keepout + band_width)**2 - keepout**2
        angle = min(360., math.degrees(2 * area / band))
        outer = math.sqrt(keepout**2 + 2 * area / math.radians(angle))
        shape = "ring" if angle == 360 else "arc"
        kind = "annular_sector"
        mouth = (keepout + outer)/2
        params = dict(r_inner=keepout/10, r_outer=outer/10, half_angle_deg=angle/2,
                      azimuth_deg=90, center=[0, 0, center_z], height=height, axis="z")
    encoded = json.dumps(params, sort_keys=True, separators=(",", ":"))
    key = hashlib.sha256((kind + encoded).encode()).hexdigest()[:20]
    definition = dict(name="fill-column-" + key, family="primitive", primitive_kind=kind,
                      display_name="Usable fill column", parameters_json=encoded)
    ml = primitive_properties(kind, params)[0]
    return dict(profile=shape, math_shape=definition, usable_ml=ml,
                area_mm2=ml*1000/(z1-z0), mouth_y_mm=mouth)
