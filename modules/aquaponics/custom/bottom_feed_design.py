"""Size a full, vented perimeter channel for a primed pot at hydrostatic equilibrium."""
import math
from .pot_flow_geometry import bounded, cavity_l, named

DESIGN_FIELDS = {"target_pct", "medium", "initial_vol", "residual_vol", "alpha_per_mm", "n"}


def design_channel(manager, g, inputs):
    from scipy.integrate import quad
    from scipy.optimize import brentq
    from mathshapes.custom.perimeter_channel import size_channel

    target = bounded(inputs["target_pct"], 1, 95, "target_pct")
    medium = named(manager, "SoilDefinition", inputs.get("medium", "coir-perlite-mix"))
    sat = bounded(medium.saturation_vol, 0.05, 0.9, "saturation_vol")
    residual = bounded(inputs.get("residual_vol", 0.06), 0, sat-0.01, "residual_vol")
    initial = bounded(inputs.get("initial_vol", medium.field_capacity_vol), residual+0.001, sat, "initial_vol")
    alpha = bounded(inputs.get("alpha_per_mm", 0.012), 0.0001, 1, "alpha_per_mm")
    n = bounded(inputs.get("n", 1.65), 1.15, 5, "n")
    floor = g["deck_z"] + g["distributor"]["plate_mm"]
    top = g["media_top"]
    soil_ml = 1000*cavity_l(g, floor, top)
    level = brentq(lambda z: 1000*cavity_l(g, floor, z) - soil_ml*target/100, floor, top)
    def water_gain(z):
        head = level-z
        theta = residual + (sat-residual)*(1+(alpha*max(0, -head))**n)**(1/n-1)
        theta += 1e-6*max(0, head)  # same saturated specific storage as soil_pulse
        radius = g["bottom_radius"]-g["wall"] + (g["top_radius"]-g["bottom_radius"])*z/g["height"]
        return math.pi*radius**2*(theta-initial)
    gain = quad(water_gain, floor, top, points=[level])[0]
    area = gain/(g["height"]-level)
    if area < math.pi*5**2:
        raise ValueError("The starting medium is too wet for this target using a full tube and the 10 mm fill fitting.")
    r = max(g["bottom_radius"], g["top_radius"])
    channel = size_channel(area, r+3, floor, g["height"], 0.20*r, max(14., 0.16*r))
    return dict(**channel, target_pct=target, medium=medium.name, soil_ml=soil_ml,
                initial_vol=initial, saturation_vol=sat, residual_vol=residual, n=n, alpha_per_mm=alpha,
                equilibrium_gain_ml=gain/1000, equilibrium_level_mm=level, wall_mm=2.0)
