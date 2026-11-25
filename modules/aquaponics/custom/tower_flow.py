"""Conservative event-driven irrigation with two mixed compartments per pot.

Root water is the plant-available stock above wilting point. Excess drains to
the sump; excess over its outlet lip is routed or collected. Flow through a
wick uses a scenario-calibratable conductivity multiplier and unit gradient.
"""

import copy
import json
import math
from collections import defaultdict
from .pot_flow_geometry import bounded, cavity_l, geometry, named, rows
from .water_level import evaporation_rate_ml_hr, transpiration_rate_ml_hr


class Solution:
    def __init__(self, litres=0, concentrations=None):
        self.l = litres
        self.m = defaultdict(
            float, {s: c * litres for s, c in (concentrations or {}).items()}
        )

    def transfer(self, target, litres):
        amount = min(self.l, max(0.0, litres))
        if amount <= 0:
            return
        fraction = amount / self.l
        for s in self.m:
            mg = self.m[s] * fraction
            target.m[s] += mg
            self.m[s] -= mg
        self.l -= amount
        target.l += amount


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Invalid {name}.")
    return value


def source_stock(manager, spec):
    row = named(manager, "WaterDefinition", spec["water"])
    profile = named(manager, "NutrientProfile", row.nutrient_profile_name)
    if profile.basis != "water-mg-per-L":
        raise ValueError("Source must be in mg/L.")
    concentrations = {
        k: bounded(v, 0, 1e5, k)
        for k, v in json.loads(profile.concentrations_json).items()
        if not k.startswith("dissolved-")
    }
    return Solution(bounded(spec["capacity_l"], 0, 5000, "capacity_l"), concentrations)


def run(manager, scenario):
    tiers = scenario["tiers"]
    sources = scenario["sources"]
    if (
        not isinstance(tiers, list)
        or not 1 <= len(tiers) <= 16
        or not isinstance(sources, list)
        or not 1 <= len(sources) <= 2
    ):
        raise ValueError("Use 1–16 tiers and 1–2 water sources.")
    hours = integer(scenario["hours"], 1, 24 * 30, "hours")
    minutes = integer(scenario.get("step_minutes", 30), 5, 60, "step_minutes")
    if 60 % minutes:
        raise ValueError("step_minutes must divide an hour.")
    dt = minutes / 60
    network = scenario["network"]
    if network not in ("cascade", "parallel"):
        raise ValueError("Choose cascade or parallel routing.")
    spacing = bounded(scenario.get("tier_spacing_mm", 450), 50, 3000, "tier_spacing_mm")
    vpd = bounded(scenario.get("vpd_kpa", 1), 0, 6, "vpd_kpa")
    media = named(manager, "SoilDefinition", scenario.get("medium", "coir-perlite-mix"))
    capacity_fraction = bounded(
        media.field_capacity_vol - media.wilting_point_vol,
        0.001,
        1,
        "available pore fraction",
    )
    conductivity = bounded(
        media.hydraulic_conductivity_mm_hr, 0, 1e5, "medium conductivity"
    )
    wick_factor = bounded(scenario.get("wick_factor", 1), 0, 100, "wick_factor")
    start = bounded(
        scenario.get("initial_root_fraction", 0), 0, 1, "initial_root_fraction"
    )
    roots = {r.plant_name: r for r in rows(manager, "PlantPart") if r.part == "root"}
    pots = []
    for tier in tiers:
        v = named(manager, "PotFlowVariant", tier["variant"])
        g = geometry(manager, v, tier.get("knobs"))
        if g["feed"] == "soil-contact":
            raise ValueError("Use the bottom-feed dose model for this closed pot.")
        if "soil_base_z" in g:
            raise ValueError("Use the aqueduct soil-throughflow model for this pot.")
        plant = named(manager, "PlantDefinition", tier["plant"])
        if plant.name not in roots:
            raise ValueError("Plant root flux missing.")
        needs = {
            k: bounded(f["needed"], 0, 1e6, k)
            for k, f in json.loads(roots[plant.name].flux_json).items()
            if f["direction"] == "in" and k not in ("o2", "co2") and f["needed"] > 0
        }
        if not needs:
            raise ValueError("Plant root nutrient demand is unspecified.")
        root_cap = cavity_l(g, g["deck_z"] + 3, g["media_top"]) * capacity_fraction
        sump_cap = cavity_l(g, g["base"], g["outlet_lip_z"])
        # Exclude immersed feed columns and wick envelopes from sump storage.
        if g["feed"] == "wick":
            sump_cap -= (
                math.pi
                * (
                    len(g["ports"]) * 8**2 * (g["outlet_lip_z"] - g["inlet_z"])
                    + (g["wick_diameter"] / 2) ** 2
                    * (g["outlet_lip_z"] - g["base"] - 1)
                )
                / 1e6
            )
        if sump_cap <= 0:
            raise ValueError("No positive liquid storage.")
        if pots and (
            spacing <= g["height"] + 24
            or (
                network == "cascade"
                and spacing + pots[-1]["g"]["outlet_lip_z"] <= g["height"] + 24
            )
        ):
            raise ValueError(
                "Tier spacing leaves insufficient vessel or gravity-feed clearance."
            )
        if (
            pots
            and network == "cascade"
            and all(mode == "manual" for mode in g["ports"])
        ):
            raise ValueError("A downstream cascade tier needs a tower inlet.")
        canopy = bounded(
            tier.get("leaf_area_m2", math.pi * (plant.mature_canopy_mm / 2000) ** 2),
            0,
            8,
            "leaf area",
        )
        hourly = (
            transpiration_rate_ml_hr(
                vpd,
                canopy,
                bounded(tier.get("stomatal_factor", 0.75), 0, 1, "stomatal_factor"),
            )
            / 1000
        )
        if hourly <= 0:
            raise ValueError("Use positive transpiration demand for this comparison.")
        evaporation = 0.0
        if g.get("cover_scope") == "fill-tube":
            radius = (
                g["bottom_radius"]
                + (g["top_radius"] - g["bottom_radius"]) * g["media_top"] / g["height"]
                - g["wall"]
            )
            exposed_m2 = math.pi * (radius**2 - 8**2) / 1e6
            evaporation = evaporation_rate_ml_hr(vpd, exposed_m2) / 1000
        pots.append(
            dict(
                g=g,
                variant=v.name,
                plant=plant.name,
                root_cap=root_cap,
                sump_cap=sump_cap,
                root=Solution(root_cap * start),
                sump=Solution(),
                needs=needs,
                uptake=defaultdict(float),
                hourly=hourly,
                evaporation=evaporation,
                evaporated=0.0,
                used=0.0,
                dry_hours=0.0,
                out=0.0,
            )
        )
    stocks = [source_stock(manager, s) for s in sources]
    rates = []
    for spec in sources:
        integer(spec["interval_hours"], 1, 720, "interval_hours")
        integer(spec.get("start_hour", 0), 0, 719, "start_hour")
        bounded(spec["dose_l"], 0.001, 100, "dose_l")
        duration = integer(
            spec.get("duration_hours", 1), 1, spec["interval_hours"], "duration_hours"
        )
        if spec["interface"] == "manual":
            rates.append(None)
        else:
            head = bounded(
                spec.get("source_surface_z_mm", 0), 0, 1e5, "minimum supply waterline"
            )
            inlet_top = (len(pots) - 1) * spacing + pots[0]["g"]["height"] + 24
            if head <= inlet_top:
                raise ValueError(
                    "Minimum supply waterline or equivalent pumped head must clear the highest receiving port."
                )
            source = named(manager, "WaterDefinition", spec["water"])
            rates.append(
                min(
                    bounded(source.flow_rate_l_per_hr, 0, 10000, "source rate"),
                    spec["dose_l"] / duration,
                )
            )
        slot = integer(spec.get("port", 0), 0, 1, "port")
        for pot in pots[:1] if network == "cascade" else pots:
            if (
                slot >= len(pot["g"]["ports"])
                or pot["g"]["ports"][slot] != spec["interface"]
            ):
                raise ValueError(
                    f"Source requires an available {spec['interface']} inlet at port {slot}."
                )
    if len({s.get("port", 0) for s in sources}) != len(sources):
        raise ValueError("Use distinct ports for two independent feeds.")
    return_to = scenario.get("return_to")
    if return_to is not None:
        integer(return_to, 0, len(stocks) - 1, "return_to")
    catch = Solution()
    initial = sum(s.l for s in stocks) + sum(p["root"].l for p in pots)
    mg0 = defaultdict(float)
    for s in stocks:
        for k, v in s.m.items():
            mg0[k] += v
    delivery = [0.0 for _ in sources]
    for tick in range(hours * 60 // minutes):
        feed = [Solution() for p in pots]
        for i, s in enumerate(sources):
            offset = tick * minutes - s.get("start_hour", 0) * 60
            phase = offset % (s["interval_hours"] * 60)
            if (
                offset < 0
                or (rates[i] is None and phase != 0)
                or phase >= s.get("duration_hours", 1) * 60
            ):
                continue
            targets = feed[:1] if network == "cascade" else feed
            dose = min(s["dose_l"] if rates[i] is None else rates[i] * dt, stocks[i].l)
            delivery[i] += dose
            for batch in targets:
                stocks[i].transfer(batch, dose / len(targets))
        returned = Solution() if return_to is not None else catch
        for j, p in enumerate(pots):
            root, sump, g = p["root"], p["sump"], p["g"]
            target = root if g["feed"] == "top" else sump
            feed[j].transfer(target, feed[j].l)
            root.transfer(sump, root.l - p["root_cap"])
            if g["feed"] == "wick":
                # mm/h times mm² gives mm³/h. Limit uptake by the root storage deficit.
                q = (
                    conductivity
                    * math.pi
                    * (g["wick_diameter"] / 2) ** 2
                    * wick_factor
                    / 1e6
                )
                sump.transfer(root, min(q * dt, p["root_cap"] - root.l))
            dest = (
                feed[j + 1] if network == "cascade" and j + 1 < len(pots) else returned
            )
            overflow = max(0.0, sump.l - p["sump_cap"])
            sump.transfer(dest, overflow)
            p["out"] += overflow
            want = p["hourly"] * dt
            # Share available root water between plant uptake and exposed-surface loss.
            loss = p["evaporation"] * dt
            available = min(1.0, root.l / (want + loss))
            evaporated = loss * available
            root.l -= evaporated
            p["evaporated"] += evaporated
            used = min(want, root.l) if loss == 0 else min(want * available, root.l)
            root.l -= used
            p["used"] += used
            p["dry_hours"] += dt * (1 - used / want)
            for k, rate in p["needs"].items():
                mg = min(root.m[k], rate * dt / 24 * (used / want))
                root.m[k] -= mg
                p["uptake"][k] += mg
        if return_to is not None:
            tank = stocks[return_to]
            returned.transfer(tank, max(0, sources[return_to]["capacity_l"] - tank.l))
            returned.transfer(catch, returned.l)
    metrics = []
    for p in pots:
        fractions = {
            k: p["uptake"][k] / (rate * hours / 24) for k, rate in p["needs"].items()
        }
        metrics.append(
            dict(
                variant=p["variant"],
                plant=p["plant"],
                water_served=p["used"] / (p["hourly"] * hours),
                nutrient_served=fractions,
                uptake_mg=dict(p["uptake"]),
                dry_equivalent_hours=p["dry_hours"],
                root_capacity_l=p["root_cap"],
                retained_capacity_l=p["sump_cap"],
                evaporated_l=p["evaporated"],
                root_remaining_l=p["root"].l,
                sump_remaining_l=p["sump"].l,
                overflow_l=p["out"],
            )
        )
    final = [*stocks, catch, *[p[k] for p in pots for k in ("root", "sump")]]
    residuals = {
        k: mg0[k] - sum(s.m[k] for s in final) - sum(p["uptake"][k] for p in pots)
        for k in set(mg0).union(*(p["needs"] for p in pots))
    }
    return dict(
        tiers=metrics,
        worst_water=min(p["water_served"] for p in metrics),
        worst_nutrient=min(min(p["nutrient_served"].values()) for p in metrics),
        catch_l=catch.l,
        catch_mg=dict(catch.m),
        source_delivered_l=delivery,
        source_remaining_l=[s.l for s in stocks],
        source_remaining_mg=[dict(s.m) for s in stocks],
        water_residual_l=initial
        - sum(s.l for s in final)
        - sum(p["used"] + p["evaporated"] for p in pots),
        nutrient_residual_mg=residuals,
    )


def compare(manager, scenario, candidates, objective="worst_nutrient"):
    if objective not in ("worst_nutrient", "worst_water", "catch_l"):
        raise ValueError("Unknown ranking objective.")
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 32:
        raise ValueError("Use 1–32 candidates.")
    if not isinstance(scenario, dict) or not isinstance(scenario.get("tiers"), list):
        raise ValueError("Missing scenario tiers.")
    # Apply a single candidate recipe to every tier while preserving the planting configuration.
    work = (
        len(candidates)
        * len(scenario["tiers"])
        * integer(scenario["hours"], 1, 720, "hours")
        * 60
        / integer(scenario.get("step_minutes", 30), 5, 60, "step_minutes")
    )
    if work > 250000:
        raise ValueError("Reduce candidates, tiers or time resolution for this run.")
    results = []
    for c in candidates:
        if not isinstance(c, dict) or not {"variant"} <= set(c) <= {
            "variant",
            "knobs",
            "plants",
        }:
            raise ValueError(
                "Each candidate needs a variant and may override dimensions and plants."
            )
        trial = copy.deepcopy(scenario)
        plants = c.get("plants")
        if plants is not None and (
            not isinstance(plants, list) or len(plants) != len(trial["tiers"])
        ):
            raise ValueError(
                "Specify one plant name for each tier, ordered from top to bottom."
            )
        for index, t in enumerate(trial["tiers"]):
            t.update(variant=c["variant"], knobs=c.get("knobs", {}))
            if plants is not None:
                t["plant"] = plants[index]
        results.append(dict(candidate=c, result=run(manager, trial)))
    return sorted(
        results,
        key=lambda r: round(r["result"][objective], 12),
        reverse=objective != "catch_l",
    )
