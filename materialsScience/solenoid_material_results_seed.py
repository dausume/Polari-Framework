"""
@module materialsScience.solenoid_material_results_seed

Seed rows of Codex's saved solenoid material screening (DesignSpaceDefinition / Run / Point), generated 2026-12-10 by
solenoid_material_results.study_rows from the three saved JSON studies in materialsScience/data. Regenerate with
study_rows() whenever the producer runs again; the rows, not the files, are what the page reads.
"""

SEED_SOLENOID_STUDIES = {'DesignSpaceDefinition': [{'name': 'solenoid-material-comparison',
                            'description': 'Fixed-geometry solenoid core x case-gap-fill screening (steady thermal '
                                           'network + nonlinear static force)',
                            'family': 'solenoid-round',
                            'evaluator_ref': 'materialsScience.solenoid_material_compare:compare',
                            'evaluator_kwargs_json': '{}',
                            'axes_json': '[{"name": "core", "kind": "discrete", "values": ["electrical-steel", '
                                         '"low-carbon-steel"]}, {"name": "case_gap_fill", "kind": "discrete", '
                                         '"values": ["air", "epoxy-832c"]}]',
                            'fixed_json': '{"operating_point": {"ambient_C": 20.0, "duty": 0.2, "period_s": 1.0, '
                                          '"series_resistance_20C_ohm": 13.122750354600003, "stroke_mm": 6.0, '
                                          '"voltage_V": 12.0}, "source_plan": "viab-3spool-brass-codex-review"}',
                            'hints_json': '{}',
                            'plan_json': '[]',
                            'size_key_json': '{}',
                            'tol': 0.02,
                            'persist_policy_json': '{}',
                            'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'},
                           {'name': 'solenoid-thermal-alternatives',
                            'description': 'Thermal material redesign: conductivity-only sensitivity at unchanged '
                                           'geometry; not qualification',
                            'family': 'solenoid-round',
                            'evaluator_ref': 'materialsScience.solenoid_material_compare:thermal_alternatives',
                            'evaluator_kwargs_json': '{}',
                            'axes_json': '[{"name": "id", "kind": "discrete", "values": ["current-air", '
                                         '"case-potting", "all-gap-potting", "geopolymer-shells-low-k", '
                                         '"geopolymer-shells-high-k", "dense-alumina-shells"]}]',
                            'fixed_json': '{}',
                            'hints_json': '{}',
                            'plan_json': '[]',
                            'size_key_json': '{}',
                            'tol': 0.02,
                            'persist_policy_json': '{}',
                            'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'},
                           {'name': 'solenoid-cooler-candidate',
                            'description': 'Cooler candidate: static force potential; not proof of pull-in within '
                                           'the pulse',
                            'family': 'solenoid-round',
                            'evaluator_ref': 'materialsScience.solenoid_material_compare:cooler_candidate',
                            'evaluator_kwargs_json': '{}',
                            'axes_json': '[{"name": "id", "kind": "discrete", "values": '
                                         '["electrical-steel-geopolymer-potted"]}]',
                            'fixed_json': '{"source_plan": "viab-3spool-brass-codex-review"}',
                            'hints_json': '{}',
                            'plan_json': '[]',
                            'size_key_json': '{}',
                            'tol': 0.02,
                            'persist_policy_json': '{}',
                            'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'}],
 'DesignSpaceRun': [{'name': 'solenoid-material-comparison--saved',
                     'definition_ref': 'solenoid-material-comparison',
                     'state': 'complete',
                     'evaluated': 4,
                     'viable': 0,
                     'stored_points': 4,
                     'report_json': '{"blocked_candidates": [{"material": "aluminosilicate-ceramic", "reason": "Need '
                                    'exact fired recipe, shrinkage, strength, dielectric and thermal data plus '
                                    'manufacturable geometry"}, {"material": "geopolymer-silica-insulation", '
                                    '"reason": "Need humidity-dependent dielectric/creep and thermal properties"}, '
                                    '{"material": "iron-mineral-composites", "reason": "Need own-formulation B-H '
                                    'curve, conductivity and mechanical properties"}, {"material": '
                                    '"soft-ferrite-ceramic", "reason": "Need exact grade B-H(T), losses and '
                                    'impact-qualified plunger design"}, {"material": "aluminium-winding", "reason": '
                                    '"Requires conductor-grade properties, insulation, terminations and coil-pack '
                                    'redesign; copper engine constants cannot be reused"}], "certified": false, '
                                    '"limitations": ["Saved closed-hole geometry, not the unintegrated open-groove '
                                    'revision", "Fixed winding and geometry: thermal network steady state, nonlinear '
                                    'static force at 0/50/100% stroke", "Not a transient pull-in or week-long '
                                    'lifetime result; static hot current neglects L/R current rise", "Low-carbon '
                                    'steel B-H curve is an assumed comparator, not measured scrap", "Electrical '
                                    'steel uses M400-50A B-H; solid geometry here is not a validated lamination '
                                    'assembly", "No mount load path, housing buckling, enamel abrasion or printed '
                                    'support creep qualification", "Epoxy thermal benefit does not establish '
                                    'adhesion, cure compatibility or local manufacturing", "Inter-shell air gaps and '
                                    'PLA layers are held fixed in the core comparison; case-gap fill alone varies. '
                                    'Separate thermal sensitivity changes those layers."], "operating_point": '
                                    '{"ambient_C": 20.0, "duty": 0.2, "period_s": 1.0, "series_resistance_20C_ohm": '
                                    '13.122750354600003, "stroke_mm": 6.0, "voltage_V": 12.0}, "schema": '
                                    '"polari.solenoid-material-comparison.v1", "source_plan": '
                                    '"viab-3spool-brass-codex-review", "source_sha256": '
                                    '"0d592ba16fdb26a541f6571624e479cd56173738b29c02dca9d83dbca73c2547"}',
                     'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'},
                    {'name': 'solenoid-thermal-alternatives--saved',
                     'definition_ref': 'solenoid-thermal-alternatives',
                     'state': 'complete',
                     'evaluated': 6,
                     'viable': 0,
                     'stored_points': 6,
                     'report_json': '{"certified": false, "source": "solenoid_thermal_alternatives.json"}',
                     'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'},
                    {'name': 'solenoid-cooler-candidate--saved',
                     'definition_ref': 'solenoid-cooler-candidate',
                     'state': 'complete',
                     'evaluated': 1,
                     'viable': 0,
                     'stored_points': 1,
                     'report_json': '{"certified": false, "source_plan": "viab-3spool-brass-codex-review", '
                                    '"source_sha256": '
                                    '"0d592ba16fdb26a541f6571624e479cd56173738b29c02dca9d83dbca73c2547"}',
                     'provenance': 'solenoid-material-results-1 (from Codex saved studies 2026-12-09/10)'}],
 'DesignSpacePoint': [{'name': 'solenoid-material-comparison--saved--p0',
                       'run_ref': 'solenoid-material-comparison--saved',
                       'idx': 0,
                       'key_json': '[0]',
                       'point_json': '{"case_gap_fill": "air", "core": "low-carbon-steel"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'screening only',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_copper_power_W": 1.407646725581561, "case_gap_fill": "air", "core": '
                                     '"low-carbon-steel", "force_min_N": 0.17960456619427628, "force_samples": '
                                     '[{"force_N": 0.17960456619427628, "peakB_T": 1.8127857042656854, "x_m": 0.0}, '
                                     '{"force_N": 0.5500911619606303, "peakB_T": 1.868644484467715, "x_m": 0.003}, '
                                     '{"force_N": 12.538847948380155, "peakB_T": 2.1741878959138163, "x_m": 0.006}], '
                                     '"hot_current_A": 0.586519468992317, "hotspot_C": 186.73613278108326, "id": '
                                     '"low-carbon-steel:air", "material_basis": "ASSUMED for the demo (not cited): '
                                     'no low-carbon-steel core row yet (orl-9)", "qualification": "unknown", '
                                     '"status": "screening only"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-material-comparison--saved--p1',
                       'run_ref': 'solenoid-material-comparison--saved',
                       'idx': 1,
                       'key_json': '[1]',
                       'point_json': '{"case_gap_fill": "air", "core": "electrical-steel"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'screening only',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_copper_power_W": 1.407646725581561, "case_gap_fill": "air", "core": '
                                     '"electrical-steel", "force_min_N": 0.20904740938396782, "force_samples": '
                                     '[{"force_N": 0.20904740938396782, "peakB_T": 1.568345762167575, "x_m": 0.0}, '
                                     '{"force_N": 0.6230677680202041, "peakB_T": 1.6312461540683103, "x_m": 0.003}, '
                                     '{"force_N": 13.97765681762974, "peakB_T": 2.181437739656599, "x_m": 0.006}], '
                                     '"hot_current_A": 0.586519468992317, "hotspot_C": 186.73613278108326, "id": '
                                     '"electrical-steel:air", "material_basis": "modules/magnetics/magnet_seed.py '
                                     'opt-electrical-steel mu_r_eff (literature-est); resistivity absent on the row '
                                     '(electrical-steel:note:3)", "qualification": "unknown", "status": "screening '
                                     'only"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-material-comparison--saved--p2',
                       'run_ref': 'solenoid-material-comparison--saved',
                       'idx': 2,
                       'key_json': '[2]',
                       'point_json': '{"case_gap_fill": "epoxy-832c", "core": "low-carbon-steel"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'screening only',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_copper_power_W": 1.4708850502612305, "case_gap_fill": "epoxy-832c", '
                                     '"core": "low-carbon-steel", "force_min_N": 0.19550925510962233, '
                                     '"force_samples": [{"force_N": 0.19550925510962233, "peakB_T": '
                                     '1.84813292779766, "x_m": 0.0}, {"force_N": 0.5984986091624838, "peakB_T": '
                                     '1.9012413253098015, "x_m": 0.003}, {"force_N": 13.342799325399167, "peakB_T": '
                                     '2.1943829074446217, "x_m": 0.006}], "hot_current_A": 0.6128687709421793, '
                                     '"hotspot_C": 170.7792834820159, "id": "low-carbon-steel:epoxy-832c", '
                                     '"material_basis": "ASSUMED for the demo (not cited): no low-carbon-steel core '
                                     'row yet (orl-9)", "qualification": "unknown", "status": "screening only"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-material-comparison--saved--p3',
                       'run_ref': 'solenoid-material-comparison--saved',
                       'idx': 3,
                       'key_json': '[3]',
                       'point_json': '{"case_gap_fill": "epoxy-832c", "core": "electrical-steel"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'screening only',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_copper_power_W": 1.4708850502612305, "case_gap_fill": "epoxy-832c", '
                                     '"core": "electrical-steel", "force_min_N": 0.22786225023677464, '
                                     '"force_samples": [{"force_N": 0.22786225023677464, "peakB_T": '
                                     '1.6032185254225368, "x_m": 0.0}, {"force_N": 0.6781105127355864, "peakB_T": '
                                     '1.676151591417963, "x_m": 0.003}, {"force_N": 14.631897854604254, "peakB_T": '
                                     '2.2036757677168954, "x_m": 0.006}], "hot_current_A": 0.6128687709421793, '
                                     '"hotspot_C": 170.7792834820159, "id": "electrical-steel:epoxy-832c", '
                                     '"material_basis": "modules/magnetics/magnet_seed.py opt-electrical-steel '
                                     'mu_r_eff (literature-est); resistivity absent on the row '
                                     '(electrical-steel:note:3)", "qualification": "unknown", "status": "screening '
                                     'only"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p0',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 0,
                       'key_json': '[0]',
                       'point_json': '{"id": "current-air"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.16210976553050918, "duty_at_target": '
                                     '0.0157706409227103, "gap_property_basis": "unchanged air", '
                                     '"hot_current_at_target_A": 0.856601021718069, "hotspot_at_original_duty_C": '
                                     '186.7361327810833, "id": "current-air", "qualification": "unknown: '
                                     'conductivity sensitivity only; no ceramic manufacturing or lifetime proof", '
                                     '"screening_target_C": 40.0, "shell_conductivity_W_mK": null, '
                                     '"shell_property_basis": "unchanged PLA shell thermal layers"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p1',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 1,
                       'key_json': '[1]',
                       'point_json': '{"id": "case-potting"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.187476866242327, "duty_at_target": '
                                     '0.018208836670964956, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.8579939767251841, "hotspot_at_original_duty_C": '
                                     '170.7792834820159, "id": "case-potting", "qualification": "unknown: '
                                     'conductivity sensitivity only; no ceramic manufacturing or lifetime proof", '
                                     '"screening_target_C": 40.0, "shell_conductivity_W_mK": null, '
                                     '"shell_property_basis": "unchanged PLA shell thermal layers"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p2',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 2,
                       'key_json': '[2]',
                       'point_json': '{"id": "all-gap-potting"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.2740369497122069, "duty_at_target": '
                                     '0.026595304952934384, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.858663306039572, "hotspot_at_original_duty_C": '
                                     '132.01100238237956, "id": "all-gap-potting", "qualification": "unknown: '
                                     'conductivity sensitivity only; no ceramic manufacturing or lifetime proof", '
                                     '"screening_target_C": 40.0, "shell_conductivity_W_mK": null, '
                                     '"shell_property_basis": "unchanged PLA shell thermal layers"}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p3',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 3,
                       'key_json': '[3]',
                       'point_json': '{"id": "geopolymer-shells-low-k"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.3016297636390247, "duty_at_target": '
                                     '0.02927170554175973, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.8587068355387092, "hotspot_at_original_duty_C": '
                                     '123.58650930653829, "id": "geopolymer-shells-low-k", "qualification": '
                                     '"unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime '
                                     'proof", "screening_target_C": 40.0, "shell_conductivity_W_mK": 0.8, '
                                     '"shell_property_basis": "Literature-typical for metakaolin geopolymer paste; '
                                     "fly-ash/slag variants differ. Partial until Dustin's own mixes are "
                                     'measured."}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p4',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 4,
                       'key_json': '[4]',
                       'point_json': '{"id": "geopolymer-shells-high-k"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.30343213903390015, "duty_at_target": '
                                     '0.02944651641882956, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.858709778314871, "hotspot_at_original_duty_C": '
                                     '123.08154877539869, "id": "geopolymer-shells-high-k", "qualification": '
                                     '"unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime '
                                     'proof", "screening_target_C": 40.0, "shell_conductivity_W_mK": 1.0, '
                                     '"shell_property_basis": "Literature-typical for metakaolin geopolymer paste; '
                                     "fly-ash/slag variants differ. Partial until Dustin's own mixes are "
                                     'measured."}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-thermal-alternatives--saved--p5',
                       'run_ref': 'solenoid-thermal-alternatives--saved',
                       'idx': 5,
                       'key_json': '[5]',
                       'point_json': '{"id": "dense-alumina-shells"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime proof',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"average_power_at_target_W": 0.3106121965569126, "duty_at_target": '
                                     '0.030142888193950057, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.8587216177337401, "hotspot_at_original_duty_C": '
                                     '121.11946209540571, "id": "dense-alumina-shells", "qualification": "unknown: '
                                     'conductivity sensitivity only; no ceramic manufacturing or lifetime proof", '
                                     '"screening_target_C": 40.0, "shell_conductivity_W_mK": 30.0, '
                                     '"shell_property_basis": "Dense ~99.5% alumina, literature-typical; '
                                     'porosity/purity move everything."}',
                       'eval_s': 0.0,
                       'deciding': True},
                      {'name': 'solenoid-cooler-candidate--saved--p0',
                       'run_ref': 'solenoid-cooler-candidate--saved',
                       'idx': 0,
                       'key_json': '[0]',
                       'point_json': '{"id": "electrical-steel-geopolymer-potted"}',
                       'origin': 'seed',
                       'parent': -1,
                       'note': 'static force potential only',
                       'ok': False,
                       'first_failure': '',
                       'modes_json': '{}',
                       'size_json': '{}',
                       'extra_json': '{"core": "electrical-steel", "force_samples": [{"force_N": '
                                     '0.42610597138424344, "peakB_T": 1.9640943254659564, "x_m": 0.0}, {"force_N": '
                                     '1.2415316283434503, "peakB_T": 2.034236974744544, "x_m": 0.003}, {"force_N": '
                                     '19.78665533023988, "peakB_T": 2.329218878854522, "x_m": 0.006}], "id": '
                                     '"electrical-steel-geopolymer-potted", "limitations": ["Static force at '
                                     'thermal-model current; not force achieved in the proposed pulse", "Duty '
                                     'selected for a 40 C steady hotspot screening target, not a certified service '
                                     'limit", "Geopolymer conductivity is a literature bound, not a tested recipe", '
                                     '"All gaps modeled filled with epoxy; epoxy localizability is unresolved", '
                                     '"Electrical steel grade and processing, dielectric/moisture behavior, '
                                     'tolerances and creep need qualification", "Saved closed-hole geometry; no '
                                     'open-groove assembly qualification"], "pulse_ms": 29.27170554175973, '
                                     '"qualification": "unknown", "schema": "polari.solenoid-cooler-candidate.v1", '
                                     '"solver_error": null, "solver_ok": true, "source_plan": '
                                     '"viab-3spool-brass-codex-review", "source_sha256": '
                                     '"0d592ba16fdb26a541f6571624e479cd56173738b29c02dca9d83dbca73c2547", '
                                     '"static_force_min_N": 0.42610597138424344, "thermal": '
                                     '{"average_power_at_target_W": 0.3016297636390247, "duty_at_target": '
                                     '0.02927170554175973, "gap_property_basis": "MG Chemicals, 832C Translucent '
                                     'Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
                                     '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, read 2026-12-06)", '
                                     '"hot_current_at_target_A": 0.8587068355387092, "hotspot_at_original_duty_C": '
                                     '123.58650930653829, "id": "geopolymer-shells-low-k", "qualification": '
                                     '"unknown: conductivity sensitivity only; no ceramic manufacturing or lifetime '
                                     'proof", "screening_target_C": 40.0, "shell_conductivity_W_mK": 0.8, '
                                     '"shell_property_basis": "Literature-typical for metakaolin geopolymer paste; '
                                     "fly-ash/slag variants differ. Partial until Dustin's own mixes are "
                                     'measured."}}',
                       'eval_s': 0.0,
                       'deciding': True}]}


def solenoid_results_seed_pairs():
    from simulations.design_space_definition import DesignSpaceDefinition
    from simulations.design_space_run import DesignSpaceRun
    from simulations.design_space_point import DesignSpacePoint
    return [('DesignSpaceDefinition', DesignSpaceDefinition, SEED_SOLENOID_STUDIES['DesignSpaceDefinition']),
            ('DesignSpaceRun', DesignSpaceRun, SEED_SOLENOID_STUDIES['DesignSpaceRun']),
            ('DesignSpacePoint', DesignSpacePoint, SEED_SOLENOID_STUDIES['DesignSpacePoint'])]
