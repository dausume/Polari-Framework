"""Vertical, cross-section-averaged variably saturated flow (mm, hours, mL).
Cell-centred finite volumes, upward-positive Darcy flux, van Genuchten–Mualem
retention/conductivity. Separate finite standpipe and through-soil boundaries.
"""

import math
from .pot_flow_geometry import bounded, cavity_l, hydraulic_family


def simulate(g, medium, spec):
    import numpy as np
    from scipy.integrate import solve_ivp

    family = hydraulic_family(g["feed"])
    if family not in ("bottom-feed", "aqueduct"):
        raise ValueError("Select a bottom-feed or through-soil aqueduct variant.")
    bottom = family == "bottom-feed"
    hours = bounded(spec.get("hours", 6), 0.01, 72, "hours")
    cells = spec.get("cells", 80)
    if type(cells) is not int or not 16 <= cells <= 240:
        raise ValueError("cells must be an integer between 16 and 240.")
    saturated = bounded(medium.saturation_vol, 0.05, 0.9, "saturation_vol")
    residual = bounded(spec["residual_vol"], 0, saturated - 0.01, "residual_vol")
    initial = bounded(spec["initial_vol"], residual + 0.001, saturated, "initial_vol")
    alpha = bounded(spec["alpha_per_mm"], 0.0001, 1, "alpha_per_mm")
    n = bounded(spec["n"], 1.15, 5, "n")
    ks = bounded(medium.hydraulic_conductivity_mm_hr, 0.001, 10000, "conductivity")
    m = 1 - 1 / n
    # Small positive saturated storage regularizes inversion at positive head.
    specific_storage = 1e-6
    channel = g.get("channel")
    tube_r = 8.0
    if bottom:
        d = g["distributor"]
        tube_r = 0 if channel else d["tube_outer_radius"]
        floor = g["deck_z"] + d["plate_mm"]
    else:
        floor = g["soil_base_z"]
    edges = np.linspace(floor, g["media_top"], cells + 1)
    dz = edges[1] - edges[0]
    z = (edges[1:] + edges[:-1]) / 2
    radii = g["bottom_radius"] - g["wall"] + (g["top_radius"] - g["bottom_radius"]) * edges / g["height"]
    areas = math.pi * radii**2
    volumes = math.pi * dz / 3 * (radii[:-1]**2 + radii[:-1]*radii[1:] + radii[1:]**2)
    volumes -= math.pi * tube_r**2 * np.maximum(0, edges[1:] - np.maximum(edges[:-1], g["inlet_z"]))
    areas -= np.where(edges >= g["inlet_z"], math.pi*tube_r**2, 0)
    initial_storage = initial * volumes
    info = {}
    dose = spec.get("dose_ml")
    if bottom:
        bore = math.pi * d["tube_bore_radius"]**2
        if channel:
            bore = channel["area_mm2"]
        openings = d["holes"] * math.pi * d["hole_radius"]**2
        contact_path = bounded(spec.get("contact_path_mm", d["plate_mm"]), 0.1, 100, "contact_path_mm")
        prime = (1000*cavity_l(g, g["base"], g["deck_z"])
                 - math.pi*(tube_r**2 - d["tube_bore_radius"]**2)*(g["deck_z"] - g["inlet_z"])/1000
                 + (bore + openings)*d["plate_mm"]/1000)
        # The deck is bonded onto a 2 mm high annular ledge inside the chamber.
        deck_z = g["deck_z"]
        inner = g["bottom_radius"] - g["wall"] + (g["top_radius"] - g["bottom_radius"])*deck_z/g["height"]
        prime -= (1000*cavity_l(g, deck_z-2, deck_z)
                  - 2*math.pi*(inner-4)**2/1000)
        if channel:
            # External chamber from its inner base to the soil datum, plus the plenum.
            # The short spigot-to-shell junction is approximated as a straight circular bore.
            prime = (1000*cavity_l(g, g["base"], deck_z-2) + 2*math.pi*(inner-4)**2/1000
                     + (bore*(floor-g["base"]-1) + openings*d["plate_mm"])/1000)
            prime += math.pi * 1.5**2 * (max(g["top_radius"], g["bottom_radius"])+3-inner)/1000
        # The reference fill mark is the top of the straight tube below the funnel.
        column_capacity = bore * (g["height"] - floor) / 1000
        primed = spec["primed"]
        if type(primed) is not bool:
            raise ValueError("primed must be true or false.")
        deficit = 0 if primed else prime
        dose = bounded(dose if dose is not None else deficit + column_capacity,
                       0, deficit + column_capacity + 1e-9, "dose_ml")
        column = max(0, dose - deficit)
        retained = min(deficit, dose)
        info.update(contact_path_mm=contact_path, prime_ml=prime, priming_dose_retained_ml=retained,
                    full_column_ml=column_capacity, initial_head_mm=1000*column/bore,
                    initial_gauge_kpa=9.80665*column/bore,
                    after_column_empties="closed boundary; further withdrawal from the chamber is excluded")
    else:
        dose = bounded(dose, 0, 10000, "dose_ml")
        duration = bounded(spec["delivery_hours"], 0.001, hours, "delivery_hours")
        inlet = min(cells-1, max(0, int((g["inlet_z"] - floor)/dz)))
        lip = g["outlet_lip_z"]
        outlet = min(cells-1, max(0, int((lip + g["outlet_bore"]/2 - floor)/dz)))
        outlet_area = math.pi * (g["outlet_bore"]/2)**2
        distance = bounded(spec["outlet_path_mm"], 1, 500, "outlet_path_mm")
        column = dose
        retained = 0
        info.update(inlet_elevation_mm=g["inlet_z"], outlet_lip_mm=lip,
                    outlet_path_mm=distance, delivery_hours=duration)

    def derivative(active):
        def rhs(t, y):
            theta = y[:-2]
            se = np.clip((theta - residual)/(saturated - residual), 1e-7, 1.)
            head = -((se**(-1/m)-1)**(1/n))/alpha + np.maximum(0, theta-saturated)/specific_storage
            k = ks * np.sqrt(se) * (1 - (1-se**(1/m))**m)**2
            faces = np.zeros(cells+1)
            conduct = 2*k[:-1]*k[1:] / np.maximum(k[:-1]+k[1:], 1e-30)
            faces[1:-1] = -areas[1:-1]*conduct*(1+np.diff(head)/dz)
            flow = faces[:-1]-faces[1:]
            supplied = drained = 0.
            if bottom and active:
                head_drop = max(0, y[-2])*1000/bore - head[0] - dz/2
                # Effective soil entrance resistance in series with the first half-cell.
                resistance = contact_path/openings + dz/(2*areas[0])
                supplied = k[0]*max(0, head_drop)/resistance
                flow[0] += supplied
            elif not bottom:
                supplied = dose*1000/duration if active else 0.
                flow[inlet] += supplied
                # Local screened side seepage face discharges only under positive head.
                drained = outlet_area*k[outlet]*max(0, head[outlet])/distance
                flow[outlet] -= drained
            return np.r_[flow / volumes, -supplied/1000, drained/1000]
        return rhs

    state = np.r_[np.full(cells, initial), column, 0.]
    def empty(t, y):
        return y[-2]
    empty.terminal = True
    empty.direction = -1
    def bottom_jacobian(rhs):
        """Difference disjoint three-cell stencils together, including the channel balance."""
        from scipy.sparse import diags
        def jac(t, y):
            base_rate = rhs(t, y)
            lower = np.zeros(cells-1)
            main = np.zeros(cells)
            upper = np.zeros(cells-1)
            # A bounded perturbation also works when a steady flux is identically zero.
            step = 1e-9
            for group in range(3):
                indices = np.arange(group, cells, 3)
                perturbed = y.copy()
                perturbed[indices] += step
                slopes = (rhs(t, perturbed) - base_rate)/step
                main[indices] = slopes[indices]
                right = indices[indices < cells-1]
                left = indices[indices > 0]
                lower[right] = slopes[right+1]
                upper[left-1] = slopes[left-1]
                if group == 0:
                    channel_from_soil = slopes[cells]
            matrix = diags([np.r_[lower, 0., 0.], np.r_[main, 0., 0.], np.r_[upper, 0., 0.]],
                           [-1, 0, 1], shape=(cells+2, cells+2), format="lil")
            perturbed = y.copy()
            water_step = max(1e-7, abs(y[cells])*1e-7)
            perturbed[cells] += water_step
            slopes = (rhs(t, perturbed) - base_rate)/water_step
            matrix[cells, 0] = channel_from_soil
            matrix[0, cells] = slopes[0]
            matrix[cells, cells] = slopes[cells]
            return matrix.tocsc()
        return jac

    segments = []
    def integrate(begin, end, active):
        rhs = derivative(active)
        sol = solve_ivp(rhs, (begin, end), state, method="BDF",
                        events=empty if bottom and active else None,
                        dense_output=True, jac=bottom_jacobian(rhs) if bottom else None, rtol=2e-6, atol=1e-9)
        if not sol.success:
            raise ValueError("Soil flow integration failed: " + sol.message)
        segments.append(sol)
        return sol.y[:, -1].copy(), sol.t[-1]

    active_end = 0.
    if column > 0:
        state, active_end = integrate(0, hours if bottom else duration, True)
    if active_end < hours:
        state, _ = integrate(active_end, hours, False)
    samples = []
    for t in sorted({0., hours, *(h for h in (1/60, 5/60, 0.25, 1., 3., 6., 12., 24.) if h < hours)}):
        y = next(s for s in segments if s.t[-1] >= t).sol(t)
        theta = y[:-2]
        gain = float(np.sum(theta*volumes - initial_storage)/1000)
        samples.append(dict(hours=t, soil_gain_ml=gain, remaining_dose_ml=max(0., y[-2]),
                            outlet_ml=y[-1], balance_error_ml=dose-retained-y[-2]-y[-1]-gain,
                            saturated_pct=float(100*volumes[theta >= saturated].sum()/volumes.sum()),
                            saturated_soil_ml=float(volumes[theta >= saturated].sum()/1000),
                            near_saturated_soil_ml=float(volumes[theta >= 0.95*saturated].sum()/1000),
                            theta_vol=theta.tolist()))
    return dict(model=family, medium=medium.name, dose_ml=dose, boundary=info,
                scenario=spec, cell_centres_z_mm=z.tolist(), samples=samples,
                cell_volume_ml=(volumes/1000).tolist(), saturation_vol=saturated,
                assumptions="1D layer averages; homogeneous medium; no evaporation or plant uptake; no surface ponding model",
                active_input_end_hr=active_end)
