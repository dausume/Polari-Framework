"""
@cross-cutting
@module materialsScience.material_vocabulary

mat-0 (MATERIALS_UNIFICATION_PLAN): the property vocabulary of the ONE material model. Every property a material
section holds has one canonical key (camelCase, as MaterialPropertyMeaning already uses), one SECTION it belongs to,
one canonical unit, and the other spellings live data uses, each with its factor to the canonical unit:

  mech / magnetics properties_json   youngs_modulus_gpa (x1e9), youngs_modulus_mpa (x1e6), yield_mpa, density_kg_m3 ...
  FEM materials                      youngsModulus (Pa), poissonsRatio, thermalConductivity ...
  scale-row parameters_json          thermalConductivity_WmK, densityXerogel_gcm3 (x1000) ...
  typed process columns              melt_point_c, density_kg_m3, specific_heat_j_kgk ...

`canonical(key)` returns (canonical_key, section, factor, unit), or None for an unknown key. The engine
(material_view) never guesses: an unknown spelling is reported, not dropped.

Canonical units are SI, except temperatures, which are degC (as every Polari row records them), and dimensionless
ratios. A property that differs by direction carries `directional=True`; its values name the direction ('1', '2', '3'
for material axes, or 'L', 'R', 'T' for wood), and isotropic values leave it ''.
"""

SECTIONS = {
    'physical': 'Density, moisture and other bulk facts',
    'elastic': 'Stiffness: isotropic or orthotropic constants (FEM reads this)',
    'strength': 'Yield, ultimate, compressive, flexural, elongation, fatigue',
    'tribology': 'Friction and hardness',
    'thermal': 'Conduction, heat capacity, expansion, transition and service temperatures',
    'electrical': 'Resistivity, permittivity, dielectric loss, surface resistance',
    'magnetic': 'Remanence, coercivity, permeability',
    'appearance': 'Rendering surface: colour, metallic, roughness, transmission, ior (per finish)',
    'process': 'One section per process kind (condition = the process): temperatures, speeds, shrinkage',
    'environment': 'Safety, feedstock hazards, flame class, recyclability, status',
    'sourcing': 'Forms, realisation level, bio route, catalogue refs',
    'composition': 'Element mass fractions as a grade specifies them (direction = the element symbol)',
}

# key: (section, unit, directional, {alias: factor_to_unit}, meaning)
VOCAB = {
    # physical
    'density': ('physical', 'kg/m3', False, {'density_kg_m3': 1, 'density': 1, 'densityKgM3': 1, 'specificGravity': 1000,
                                               'density_g_cm3': 1000, 'densityXerogel_gcm3': 1000}, 'Mass per volume'),
    # plant fibres (starter plant set, 2026-12-11): natural moisture content and composition, mass % as reported
    'moistureContent': ('physical', '%', False, {'moisture_content_pct': 1},
                        'Moisture content as reported (mass of water / dry or wet mass, per the source)'),
    'celluloseContent': ('physical', '%', False, {'cellulose_wt_pct': 1}, 'Cellulose content, mass %'),
    'hemicelluloseContent': ('physical', '%', False, {'hemicellulose_wt_pct': 1}, 'Hemicellulose content, mass %'),
    'ligninContent': ('physical', '%', False, {'lignin_wt_pct': 1}, 'Lignin content, mass %'),
    'waterAbsorption': ('physical', '%', False, {'water_absorption_pct': 1}, 'Mass gain at the stated humidity (ISO 62)'),
    # elastic
    'youngsModulus': ('elastic', 'Pa', True, {'youngs_modulus_gpa': 1e9, 'youngs_modulus_mpa': 1e6, 'youngs_modulus_pa': 1,
                                              'youngsModulus': 1, 'youngsModulus_GPa': 1e9, 'E': 1}, 'Tensile stiffness'),
    'poissonsRatio': ('elastic', '-', True, {'poisson_ratio': 1, 'poissonsRatio': 1, 'poissonRatio': 1, 'nu': 1},
                      'Lateral contraction per axial strain (directional: nu_ij = the pair, e.g. "12")'),
    'shearModulus': ('elastic', 'Pa', True, {'shear_modulus_gpa': 1e9, 'shear_modulus_mpa': 1e6, 'G': 1}, 'Shear stiffness'),
    'flexuralModulus': ('elastic', 'Pa', True, {'flexural_modulus_mpa': 1e6, 'bending_modulus_mpa': 1e6},
                        'Bending stiffness from a 3-point test (ISO 178); used as E when no tensile E is held'),
    # strength
    'yieldStrength': ('strength', 'Pa', True, {'yield_mpa': 1e6, 'yield_strength_mpa': 1e6}, '0.2 % proof or yield stress'),
    'tensileStrength': ('strength', 'Pa', True, {'tensile_mpa': 1e6, 'uts_mpa': 1e6}, 'Ultimate tensile stress'),
    'compressiveStrength': ('strength', 'Pa', True, {'compressive_mpa': 1e6, 'compressive_strength_mpa': 1e6},
                            'Ultimate compressive stress'),
    'flexuralStrength': ('strength', 'Pa', True, {'bending_strength_mpa': 1e6, 'flexural_strength_mpa': 1e6},
                         'Bending strength (ISO 178)'),
    'shearStrength': ('strength', 'Pa', True, {'shear_strength_mpa': 1e6}, 'Ultimate shear stress'),
    'elongationAtBreak': ('strength', '%', True, {'elongation_pct': 1, 'tensile_expansion_pct': 1}, 'Strain at break'),
    'enduranceLimitRatio': ('strength', '-', False, {'endurance_limit_ratio': 1}, 'Fatigue limit / UTS'),
    # hard bodies pressed together (arc mfn, 2026-12-30): peak pressures of a round Hertz contact, 1.5 x the mean
    'dentFreePressure': ('strength', 'Pa', False, {'dent_free_mpa': 1e6},
                         'Highest peak contact pressure at which no permanent dent was measured'),
    'dentLimitPressure': ('strength', 'Pa', False, {'dent_limit_mpa': 1e6},
                          'Peak contact pressure that leaves the dent bearings allow (0.00005 x the ball diameter)'),
    'caseDepth': ('strength', 'm', False, {'case_depth_mm': 1e-3}, 'Depth of a hardened skin (the condition says how made)'),
    'fatigueClass': ('strength', 'text', False, {'fatigue_class': 1}, 'Fatigue behaviour category'),
    # a detail category's fatigue resistance (the section condition names the category, e.g. 'aashto-detail-A'):
    # constant-amplitude threshold (stress RANGE; below it, infinite life) and the S-N constant A in N = A / S^3
    'fatigueThreshold': ('strength', 'Pa', False, {'fatigue_threshold_mpa': 1e6},
                         'Constant-amplitude fatigue threshold (stress range) of a detail category'),
    'fatigueDetailConstant': ('strength', 'Pa3', False, {},
                              'S-N detail constant A of a detail category: cycles N = A / (stress range)^3'),
    'slotPullOutForce': ('strength', 'N', False, {'groove_extraction_n': 1}, 'Permissible groove extraction force of a profile'),
    # tribology
    'frictionCoefficient': ('tribology', '-', False, {'friction_coefficient': 1}, 'Typical dry friction coefficient'),
    'frictionTable': ('tribology', 'json', False, {'friction_json': 1}, 'Per counter-material mu_static / mu_kinetic'),
    # mat-11 (interactions): a material against ITSELF is an inherent property of that material (Dustin 2026-11-29),
    # held in its tribology section; the section condition names the material state (printed-XY ...) and, when the
    # contact state is not the default, the state too ('rolling', 'printed-XY+lubricated'; see INTERACTION_KINDS).
    # Two different materials are a relational MaterialInteraction row instead (material_interaction.py).
    'frictionStaticSelf': ('tribology', '-', False, {'mu_static_self': 1}, 'Static friction coefficient of the material '
                           'on itself (self-interaction, kind friction)'),
    'frictionKineticSelf': ('tribology', '-', False, {'mu_kinetic_self': 1}, 'Kinetic (sliding) friction coefficient of '
                            'the material on itself (self-interaction, kind friction)'),
    'hardnessHV': ('tribology', 'HV', False, {'hardness_hv': 1}, 'Vickers hardness'),
    'hardnessHRC': ('tribology', 'HRC', False, {'hardness_hrc': 1}, 'Rockwell C hardness'),
    'hardnessHB': ('tribology', 'HB', False, {'hardness_hb': 1}, 'Brinell hardness'),
    'hardnessShoreA': ('tribology', 'Shore A', False, {'hardness_shore_a': 1}, 'Shore A'),
    'hardnessShoreD': ('tribology', 'Shore D', False, {'hardness_shore_d': 1}, 'Shore D'),
    'hardnessRockwellR': ('tribology', 'HRR', False, {'hardness_rockwell_r': 1}, 'Rockwell R'),
    # thermal
    'thermalConductivity': ('thermal', 'W/m.K', True, {'thermal_conductivity_w_mk': 1, 'thermalConductivity_WmK': 1, 'k': 1,
                                                       'effectiveK': 1}, 'Heat conduction'),
    'specificHeat': ('thermal', 'J/kg.K', False, {'specific_heat_j_kgk': 1, 'specificHeat': 1}, 'Heat capacity per mass'),
    # wood (Wood Handbook ch. 13 Table 13-5): dimensional change per 1 % moisture content change, as a fraction of the
    # dimension (directional: R / T / L); valid over the source's stated moisture range only (the value's note)
    'moistureExpansion': ('physical', '1/%MC', True, {'dimensional_change_coefficient': 1},
                          'Dimensional change per 1 % moisture content change (fraction of the dimension)'),
    'thermalExpansion': ('thermal', '1/K', True, {'alpha_per_k': 1, 'cte_per_k': 1, 'thermalExpansion': 1}, 'Linear CTE'),
    'meltingPoint': ('thermal', 'degC', False, {'melt_point_c': 1, 'melt_temp_c': 1}, 'Melting point'),
    'solidus': ('thermal', 'degC', False, {'solidus_c': 1}, 'Solidus'),
    'liquidus': ('thermal', 'degC', False, {'liquidus_c': 1}, 'Liquidus'),
    'glassTransition': ('thermal', 'degC', False, {'tg_c': 1}, 'Glass transition'),
    'vicatSoftening': ('thermal', 'degC', False, {'vicat_c': 1}, 'Vicat softening temperature (ISO 306)'),
    'heatDeflection': ('thermal', 'degC', False, {'hdt_c': 1}, 'Heat deflection temperature'),
    'softeningPoint': ('thermal', 'degC', False, {'soften_temp_c': 1}, 'Softening point'),
    'maxServiceTemperature': ('thermal', 'degC', False, {'max_service_temp_c': 1}, 'Maximum continuous service temperature'),
    'thermalClass': ('thermal', 'degC', False, {'thermal_class_c': 1}, 'Insulation thermal class: the temperature of a '
                     '20 000 h life (wire enamels, insulation systems)'),
    'latentHeatFusion': ('thermal', 'J/kg', False, {'latent_heat_fusion_j_kg': 1}, 'Latent heat of fusion'),
    'calorificValue': ('thermal', 'J/kg', False, {'calorific_kwh_kg': 3.6e6}, 'Energy content (DIN 51900)'),
    # electrical
    'electricalResistivity': ('electrical', 'ohm.m', False, {'resistivity_ohm_m': 1}, 'Volume resistivity'),
    'temperatureCoefficientResistance': ('electrical', '1/K', False, {'tcr_per_k': 1}, 'Temperature coefficient of resistance at 20 C (pms-4)'),
    'relativePermittivity': ('electrical', '-', False, {'permittivity': 1, 'eps_r': 1}, 'Relative permittivity'),
    'dissipationFactor': ('electrical', '-', False, {'tan_delta': 1}, 'Dielectric loss tangent'),
    'surfaceResistance': ('electrical', 'ohm', False, {'surface_resistance_ohm': 1}, 'Surface resistance (IEC 60093)'),
    # magnetic
    'remanence': ('magnetic', 'T', False, {'b_r_t': 1}, 'Remanent flux density'),
    'coercivity': ('magnetic', 'A/m', False, {'h_c_ka_m': 1e3, 'h_c_a_m': 1}, 'Coercive field'),
    'relativePermeability': ('magnetic', '-', False, {'mu_r_eff': 1, 'mu_r': 1}, 'Relative permeability'),
    # pms-1 (2026-12-22): the intrinsic values the hard-soft hybrid bound reads
    'massSaturationMagnetization': ('magnetic', 'A.m2/kg', False, {'m_s_am2_kg': 1}, 'Saturation magnetisation per unit mass M_s'),
    'specificCoreLoss': ('magnetic', 'W/kg', False, {'core_loss_w_kg': 1}, 'Specific core loss at the B and f stated in the value note (pms-4)'),
    'anisotropyConstantK1': ('magnetic', 'J/m3', False, {'k1_mj_m3': 1e6}, 'First magnetocrystalline anisotropy constant K1'),
    # appearance (condition = finish)
    'baseColorSrgb': ('appearance', 'json', False, {'base_color_srgb': 1}, 'Base colour, sRGB 0..1 triple'),
    'metallic': ('appearance', '-', False, {'metalness': 1}, 'PBR metallic 0..1'),
    'roughness': ('appearance', '-', False, {}, 'PBR roughness 0..1'),
    'transmission': ('appearance', '-', False, {}, 'PBR transmission 0..1'),
    'indexOfRefraction': ('appearance', '-', False, {'ior': 1}, 'Index of refraction'),
    # process (condition = process kind)
    'nozzleTemperature': ('process', 'degC', False, {'print_temp_c': 1, 'nozzle_temp_c': 1}, 'Extrusion / nozzle temperature'),
    'bedTemperature': ('process', 'degC', False, {'bed_temp_c': 1}, 'Bed temperature'),
    'printSpeed': ('process', 'mm/s', False, {'print_speed_mm_s': 1}, 'Print speed'),
    'pourTemperature': ('process', 'degC', False, {'recommended_pour_c': 1}, 'Recommended pour temperature'),
    'solidificationShrinkage': ('process', '%', False, {'solidification_shrink_pct': 1}, 'Linear solidification shrinkage (pattern-maker '
                                'allowance; mat-4: both casting rows state linear %, the earlier "volumetric" meaning '
                                'matched no data)'),
    'dryingTemperature': ('process', 'degC', False, {'drying_temp_c': 1}, 'Drying temperature'),
    'removalTemperature': ('process', 'degC', False, {'removal_temp_c': 1}, 'Removal (burn-out / melt-out) temperature'),
    # dma-8: further printing-process facts held by the printable reference classes
    'dryingTime': ('process', 's', False, {'drying_time_h': 3600, 'drying_time_s': 1}, 'Drying time before processing'),
    'dryingRecommended': ('process', 'text', False, {'drying_recommended': 1}, 'Whether drying before processing is advised (yes | no)'),
    'enclosureRecommended': ('process', 'text', False, {'enclosure_recommended': 1}, 'Whether a heated / closed chamber is advised (yes | no)'),
    'warpingTendency': ('process', 'text', False, {'warping_tendency': 1}, 'Warping tendency while printing (low | medium | high)'),
    # dma-8 (R-16): sustained load on a polymer. ISO 899-1 (tensile creep) / ISO 899-2 (flexural creep)
    'creepModulus': ('elastic', 'Pa', True, {'creep_modulus_mpa': 1e6}, 'Apparent (creep) modulus at a stated stress, '
                     'load duration and temperature (ISO 899); state them in the value conditions'),
    'creepRuptureStrength': ('strength', 'Pa', True, {'creep_rupture_mpa': 1e6}, 'Stress that causes rupture after a stated '
                             'load duration and temperature (ISO 899)'),
    # composition (msd-0, Dustin 2026-12-10: material-use standards check element limits such as Cr >= 16 %)
    'massFraction': ('composition', '%', True, {'mass_fraction_pct': 1, 'wt_pct': 1},
                     'Mass fraction of one element; the direction names the element symbol (Cr, Ni, Mo, C ...); a grade '
                     'window is a range'),
    # environment
    'flameClass': ('environment', 'text', False, {'flame_class': 1}, 'Flame class and standard, e.g. "B2 DIN 4102-1"'),
    'worstFeedstockIarc': ('environment', 'text', False, {'worst_feedstock_iarc': 1}, 'Worst IARC group among feedstocks'),
    'feedstocks': ('environment', 'json', False, {'feedstocks_json': 1}, 'Feedstocks [{name, iarc}]'),
    'polariStatus': ('environment', 'text', False, {'polari_status': 1}, 'polari_preferred | acceptable | legacy_harmful'),
    'endOfLife': ('environment', 'text', False, {'end_of_life': 1}, 'Recycling / disposal route'),
    'caveats': ('environment', 'json', False, {'caveats_json': 1}, 'Caveats list'),
    # sourcing
    'forms': ('sourcing', 'json', False, {'forms_json': 1}, 'Forms it is bought or made in'),
    'realizationLevel': ('sourcing', 'text', False, {'realization_level': 1}, 'How far it is realised (literature ... in hand)'),
    'catalogueRef': ('sourcing', 'text', False, {'item_ref': 1}, 'Catalogue / product reference'),
    'bioOption': ('sourcing', 'text', False, {'bio_option': 1}, 'Whether a bio route exists'),
    # mat-3 (magnetics): what MagneticMaterialOption.properties_json holds beyond the keys above, plus the core-loss
    # coefficients the core-loss requirement asks for (no option holds them yet: they are the named gap)
    'saturationFluxDensity': ('magnetic', 'T', False, {'b_sat_t': 1, 'saturation_t': 1}, 'Saturation flux density B_sat'),
    'curieTemperature': ('magnetic', 'degC', False, {'curie_temp_c': 1}, 'Curie temperature (magnetic order lost)'),
    'maxEnergyProduct': ('magnetic', 'J/m3', False, {'bh_max_kj_m3': 1e3}, 'Maximum energy product (BH)max of a permanent magnet'),
    'steinmetzCoefficient': ('magnetic', 'W/m3', False, {'steinmetz_k': 1}, 'Steinmetz core-loss coefficient k in '
                             'P_v = k f^alpha B^beta (f in Hz, B peak in T, P_v in W/m3); state the frequency band in the conditions'),
    'steinmetzFrequencyExponent': ('magnetic', '-', False, {'steinmetz_alpha': 1}, 'Steinmetz frequency exponent alpha'),
    'steinmetzFluxExponent': ('magnetic', '-', False, {'steinmetz_beta': 1}, 'Steinmetz flux-density exponent beta'),
    'electricalConductivity': ('electrical', 'S/m', False, {'sigma_s_m': 1, 'conductivity_s_m': 1},
                               'Electrical conductivity (the reciprocal of electricalResistivity; eddy currents scale with it)'),
    'failureClass': ('strength', 'text', False, {'failure_class': 1}, 'brittle | ductile: decides the failure criterion '
                     '(max principal stress vs von Mises)'),
    'weibullModulus': ('strength', '-', False, {'weibull_modulus': 1}, 'Weibull modulus m of brittle strength scatter'),
    'crackGrowthExponent': ('strength', '-', False, {'scg_exponent_n': 1}, 'Subcritical crack-growth exponent n '
                            '(allowable = strength x N^(-1/n)); lower is worse'),
    # mat-3 (MSM scale-row L0 values): further facts the L0 MeasuredProperties rows hold
    'openPorosity': ('physical', '-', False, {'open_porosity': 1}, 'Connected (open) void fraction 0..1 water can enter'),
    'hydraulicPermeability': ('physical', 'm2', False, {'hydraulic_permeability': 1}, 'Intrinsic (Darcy) permeability to liquid water'),
    'dielectricStrength': ('electrical', 'V/m', False, {'dielectric_strength_kv_mm': 1e6}, 'Breakdown field strength'),
    'bandGap': ('electrical', 'eV', False, {'bandgap_ev': 1}, 'Electronic band gap. Unit eV (the unit every source uses; '
                '1 eV = 1.602176634e-19 J), an exception to SI like degC'),
    'bandGapType': ('electrical', 'text', False, {'bandgap_type': 1}, 'direct | indirect'),
    'cureTemperature': ('process', 'degC', False, {'cure_temp_c': 1}, 'Cure temperature (condition = the curing process)'),
    'cureTime': ('process', 's', False, {'cure_time_h': 3600}, 'Cure time'),
    'gelationTime': ('process', 's', False, {'gelation_time_h': 3600}, 'Sol-gel gelation time'),
    'workingTime': ('process', 's', False, {'working_time_min': 60}, 'Working (pot) time of a mixed resin: how long it '
                    'stays workable after mixing (condition = the sample mass it was measured on)'),
    # mat-3 (appearance): what Material3DDefinition rows and the mech finish binding hold beyond the PBR keys above
    'opacity': ('appearance', '-', False, {}, 'Render opacity 0..1 (1 = opaque); a preview value, not optical transmission'),
    'emissiveColorSrgb': ('appearance', 'json', False, {}, 'Emissive colour, sRGB 0..1 triple'),
    'emissiveIntensity': ('appearance', '-', False, {'emissive_intensity': 1}, 'Emissive intensity'),
    'renderMaterialRef': ('appearance', 'text', False, {}, 'Material3DDefinition row that renders this finish / phase'),
    'renderTextureRef': ('appearance', 'text', False, {'map_texture_ref': 1}, 'Texture3DDefinition the render material maps'),
    # mat-4 (process sections): facts the casting / waxprint process tables hold (MasterFeedstockDefinition,
    # WaxFeedstockDefinition, DeviceMaterialDefinition) and ThermalProcessingProfile's smoking point
    'nozzleDiameter': ('process', 'm', False, {'nozzle_diameter_mm': 1e-3}, 'Nozzle diameter of the print recipe'),
    'layerHeight': ('process', 'm', False, {'layer_height_mm': 1e-3}, 'Layer height of the print recipe'),
    'pelletDiameter': ('process', 'm', False, {'pellet_diameter_mm': 1e-3}, 'Pellet diameter of a pellet-fed feedstock'),
    'makeRoutes': ('process', 'json', False, {'make_routes_json': 1}, 'Routes a part / master is made by in this material '
                   '(casting MAKE_ROUTES: auger-pellet-print, fdm-voron, cnc ...)'),
    'removalRoute': ('process', 'text', False, {'removal_route': 1}, 'How a sacrificial master leaves the mold '
                     '(melt-out | burn-out | ...)'),
    'removalNotes': ('process', 'text', False, {'removal_notes': 1}, 'Notes on removing a sacrificial master'),
    'minMeltTemperature': ('process', 'degC', False, {'safe_melt_min_c': 1}, 'Lowest melt temperature at which the melt '
                           'flows (below it the melt is too stiff)'),
    'maxMeltTemperature': ('process', 'degC', False, {'safe_melt_max_c': 1}, 'Thermal-degradation / volatilisation ceiling '
                           'of the melt: the hard safety limit a melt gate refuses to cross'),
    'meltViscosity': ('process', 'Pa.s', False, {'viscosity_ref_pa_s': 1}, 'Melt viscosity at meltViscosityTemperature '
                      '(the reference of eta(T) = eta_ref exp(B (1/T - 1/T_ref)))'),
    'meltViscosityTemperature': ('process', 'degC', False, {'viscosity_ref_temp_c': 1}, 'Reference temperature of meltViscosity'),
    'meltViscosityActivation': ('process', 'K', False, {'viscosity_activation_k': 1}, 'Arrhenius B of the melt viscosity '
                                '(eta(T) = eta_ref exp(B (1/T - 1/T_ref)), T in K)'),
    'bedAdhesionFactor': ('process', '-', False, {'bed_adhesion_factor': 1}, 'First-layer adhesion quality 0..1 of a print '
                          'bed surface (waxprint wp-3)'),
    'meltFlowNote': ('process', 'text', False, {'mfi_note': 1}, 'Melt-flow estimate in prose (ranges at temperature, verbatim)'),
    'smokePoint': ('thermal', 'degC', False, {'smoke_point_c': 1}, 'Volatile-emission (smoking) onset; a range when the '
                   'source gives one (thermal_windows no-volatiles rule)'),
}

# mat-11: the open vocabulary of INTERACTION physics between two materials (MaterialInteraction.kind). Each kind names
# its properties: (unit, meaning, self-interaction VOCAB key or None). A material against itself reads the self key
# (an inherent material property); two materials read relational rows. Only friction holds data so far; the other kinds
# are documented so later domains (thermal contact, galvanic, mold-metal) add rows without a new shape.
INTERACTION_KINDS = {
    'friction': dict(description='Dry / lubricated / rolling contact friction between two surfaces', properties={
        'mu_static': ('-', 'Static friction coefficient (onset of sliding)', 'frictionStaticSelf'),
        'mu_kinetic': ('-', 'Kinetic friction coefficient (while sliding)', 'frictionKineticSelf')}),
    'restitution': dict(description='Impact: rebound velocity / approach velocity', properties={
        'coefficient': ('-', 'Coefficient of restitution', None)}),
    'adhesion': dict(description='Bond across an interface (layer bonding, glue line, coating, print bed)', properties={
        'strength': ('Pa', 'Interface (adhesive / layer) strength', None)}),
    'thermal-contact': dict(description='Heat flow across a contact (thermal contact conductance)', properties={
        'conductance': ('W/m2.K', 'Interface (contact) heat transfer coefficient', None)}),
    'galvanic': dict(description='Electrochemical compatibility of two metals in an electrolyte', properties={
        'potential_difference': ('V', 'Corrosion-potential difference in the stated electrolyte', None),
        'compatibility': ('text', 'Compatibility class from the stated table', None)}),
    'mold-metal': dict(description='A melt against a mold / master material (wetting, reaction, heat transfer)', properties={
        'compatibility': ('text', 'Compatibility statement', None)}),
}
# contact states (MaterialInteraction.state; '' = as the source states it, normally dry)
INTERACTION_STATES = {'': 'as the source states it (normally dry)', 'dry': 'dry, clean', 'lubricated': 'lubricated',
                      'rolling': 'rolling contact (ball / roller in raceway)'}


def interaction_property(kind, prop):
    """Canonical interaction property of a kind from its own name or its self-interaction VOCAB key, else None."""
    spec = INTERACTION_KINDS.get(kind)
    if spec is None:
        return None
    if prop in spec['properties']:
        return prop
    for k, (_u, _m, self_key) in spec['properties'].items():
        if self_key and prop in ([self_key] + list(VOCAB[self_key][3])):
            return k
    return None


_INDEX = {}
for _k, (_sec, _unit, _dir, _aliases, _m) in VOCAB.items():
    _INDEX[_k] = (_k, _sec, 1.0, _unit)
    for _a, _f in _aliases.items():
        _INDEX.setdefault(_a, (_k, _sec, float(_f), _unit))


def canonical(key):
    """(canonical_key, section, factor_to_canonical_unit, unit) or None for an unknown spelling."""
    return _INDEX.get(key)


def meaning_rows():
    """Vocabulary as MaterialPropertyMeaning seed rows (section / canonical unit / unit-aware aliases)."""
    import json
    rows = []
    for k, (sec, unit, directional, aliases, meaning) in VOCAB.items():
        rows.append(dict(name=k, display_name=k, units=unit, meaning=meaning, section=sec, canonical_unit=unit,
                         directional='yes' if directional else 'no', aliases_json=json.dumps(sorted(aliases)),
                         unit_aliases_json=json.dumps(aliases, sort_keys=True), provenance_id='mat-0-vocabulary'))
    return rows


def merge_meaning_seeds(seeds):
    """Base MaterialPropertyMeaning seeds + the vocabulary: existing names gain section / canonical unit / unit
    aliases (when empty); vocabulary keys not seeded yet are appended."""
    import json
    by_name = {}
    out = []
    for s in seeds:
        s = dict(s)
        by_name[s['name']] = s
        out.append(s)
    for row in meaning_rows():
        s = by_name.get(row['name'])
        if s is None:
            out.append(row)
            continue
        for k in ('section', 'canonical_unit', 'directional', 'unit_aliases_json'):
            if not s.get(k) or s.get(k) in ('{}', 'no'):
                s[k] = row[k]
        merged = sorted(set(json.loads(s.get('aliases_json') or '[]')) | set(json.loads(row['aliases_json'])))
        s['aliases_json'] = json.dumps(merged)
    return out


def upgrade_meaning_rows(manager):
    """Additive-only: fill section / canonical unit / unit aliases on EXISTING meaning rows where empty, then let
    Polari persist (schedule_persist). Returns the number of rows changed."""
    table = (getattr(manager, 'objectTables', None) or {}).get('MaterialPropertyMeaning') or {}
    rows = {r['name']: r for r in meaning_rows()}
    changed = 0
    for row in (table.values() if isinstance(table, dict) else table):
        want = rows.get(getattr(row, 'name', ''))
        if not want:
            continue
        touched = False
        for k in ('section', 'canonical_unit', 'unit_aliases_json'):
            if not (getattr(row, k, '') or '') or getattr(row, k, '') == '{}':
                setattr(row, k, want[k])
                touched = True
        if touched:
            changed += 1
    if changed:
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='mat-0 meaning vocabulary')
        except Exception:                                            # selftest stub managers have no persistence
            pass
    return changed
