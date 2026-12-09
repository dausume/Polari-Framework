"""
@module materialsScience.electrical_steel_laminations

Non-oriented electrical steel sheet (M400-50A) + insulation / self-bonding coats: cited values for the laminated
core model (mpe-17 V4). Gaps are stated, never filled.

Sources (fetched 2026-12-06)
  TK-PC    thyssenkrupp powercore NO product range, April 2022 issue
  TK-STAB  thyssenkrupp stabolit insulation coatings, Sept 2022 v0
  AM       ArcelorMittal Europe catalogue D20 / D28 (last update 2026-03-26), industry.arcelormittal.com
  VA       voestalpine isovac range of supply, Jan 2026; Backlack processing guidelines v3 (2023-02-01)
Gaps: plain M400-50A resistivity (only SIJ M400-50A HP: 33.4e-8 ohm m; a 42 uohm cm Tata figure is UNVERIFIED and
not used); stacking factor per coating type / thickness (none published; only the grade minimum 0.96).
"""

M400_50A = {
    'thickness_m': (0.50e-3, 'TK-PC row M400-50A'),
    'density_kg_m3': (7700.0, 'TK-PC; AM D20 "Conventional density 7.70"'),
    'loss_W_kg_1p5T_50Hz_max': (4.00, 'TK-PC; AM D20 guaranteed'),
    'loss_W_kg_1p0T_50Hz': (1.70, 'TK-PC max; AM indicative'),
    'J_min_T': ({2500.0: 1.53, 5000.0: 1.63, 10000.0: 1.73}, 'TK-PC; AM D20 guaranteed minimum polarisation'),
    'J_typ_T': ({2500.0: 1.58, 5000.0: 1.66, 10000.0: 1.78}, 'VA isovac 400-50 A typical'),
    'stacking_factor_min': (0.96, 'AM D20 "Min stacking factor ... Guaranteed 0.96" (unit "(mm)" is a site error)'),
    'resistivity_ohm_m': (4.6e-7, 'pyleecan M400-50A.json elec.rho (Apache-2.0; origin unstated, unit not written: '
                                  'SI convention) = the value engines/bh_curves already carries; no manufacturer '
                                  'publishes it for plain M400-50A (SIJ HP variant 33.4e-8 is a different grade)'),
}

#: insulation coats (EN 10342 class): thickness per side (m, range) and continuous temperature (C)
COATINGS = {
    'C3': {'per_side_m': (0.5e-6, 5.0e-6), 'continuous_C': 180.0, 'organic': True,
           'source': 'TK-STAB stabolit 10 "180 C permanently in air"; AM D28 C3 180/600'},
    'C5': {'per_side_m': (0.5e-6, 4.0e-6), 'continuous_C': 210.0, 'organic': False,
           'source': 'TK-STAB stabolit 20 "210 C"; AM D28 C5(T) 210/600, C5(G) 250/850'},
    'C6': {'per_side_m': (3.0e-6, 10.0e-6), 'continuous_C': 180.0, 'organic': False,
           'source': 'AM D28 C6 180/540, 4-10 um; VA C-6 3-8 um'},
}

#: self-bonding (Backlack) coats: the industrial "epoxy between every sheet"
BONDING = {
    'stabolit-70': {'per_side_m': (3.0e-6, 6.0e-6), 'service_C': 150.0, 'short_C': 200.0,
                    'cure': '2 min 200 C ... 1 h 180 C or 2 h 140 C, 150-300 N/cm^2',
                    'peel_N_mm_M400_50A': 4.0, 'note': 'bond softer above 100 C', 'source': 'TK-STAB stabolit 70'},
    'backlack-v': {'per_side_m': (3.0e-6, 5.0e-6), 'service_C': None, 'cure': '130-150 C final, >= 60-120 min, '
                   '0.5-1 MPa', 'source': 'VA Backlack guidelines v3'},
}


def stack_factor(sheet_t_m, coat_per_side_m, sides=2):
    """Geometric stacking factor of a coated stack: steel / (steel + coats). A LOWER bound on the real one is
    the grade minimum 0.96 for the mill coat; a hand-applied epoxy coat (tens of um) is set by its thickness."""
    return sheet_t_m / (sheet_t_m + sides * coat_per_side_m)


def homogenised_b(b_steel_T, h_A_m, sf):
    """Flux density across a stack along the sheets: B_eff = SF B_steel(H) + (1 - SF) mu0 H (parallel path)."""
    mu0 = 4e-7 * 3.141592653589793
    return sf * b_steel_T + (1.0 - sf) * mu0 * h_A_m


def eddy_time_constant_s(mu_r, resistivity_ohm_m, size_m, shape='slab'):
    """First-mode magnetic diffusion time constant (the slowest decay of a field step into a conductor):
      slab of thickness t (field entering both faces)   tau = mu sigma (t / pi)^2
      solid cylinder of radius r (axial field)          tau = mu sigma (r / 2.4048)^2   (first zero of J0)
    mu = mu_r mu0: with the INITIAL mu_r this is an upper bound (saturation lowers mu). Refused without resistivity."""
    if resistivity_ohm_m is None:
        return None
    mu0 = 4e-7 * 3.141592653589793
    mu_sigma = mu_r * mu0 / resistivity_ohm_m
    if shape == 'slab':
        return mu_sigma * (size_m / 3.141592653589793) ** 2
    if shape == 'cylinder':
        return mu_sigma * (size_m / 2.404825557695773) ** 2
    raise ValueError("shape is 'slab' or 'cylinder'")
