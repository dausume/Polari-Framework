"""
@module polariApiServer.feature_imports

dyn-1 (DYNAMIC_MODULES_PLAN): the guarded feature-import blocks
of polariServer.py as DATA. One entry per original block, in the
original order (a module may have several entries — they merge
at un-stub time). This table is CORE-RESIDENT on purpose: it
describes what to stub when a module's code is ABSENT, so it
cannot live in the module's own directory.

Consumed by moduleService.module_loading.import_feature_blocks
(boot) and unstub_feature_module (live admission, dyn-2/4).
The drift guard (moduleService.selftest_lazy_imports) pins this
file's invariants; extend entries here, never re-inline imports
in polariServer.py.
"""

FEATURE_IMPORT_BLOCKS = (
    ('scoring', (
        ('scoring.scoring_basis', (
            'ContextualizedValue', 'ScoreContext', 'ScoreSubject',
            'ScoreTerm',
        )),
        ('scoring.score_concept_basis', (
            'ScoreConcept',
        )),
        ('scoring.score_group_basis', (
            'ScoreGroup',
        )),
        ('scoring.agreement_policy_basis', (
            'AgreementPolicy', 'SEED_AGREEMENT_POLICIES',
        )),
        ('scoring.scoring_seed', (
            'SEED_CONTEXTUALIZED_VALUES', 'SEED_SCORE_CONCEPTS',
            'SEED_SCORE_CONTEXTS', 'SEED_SCORE_GROUPS',
            'SEED_SCORE_SUBJECTS', 'SEED_SCORE_TERMS',
        )),
        ('scoring.assertions_basis', (
            'AssertionValidityVote', 'ScoreAssertion',
        )),
        ('scoring.contributors_basis', (
            'Contributor', 'SEED_CONTRIBUTORS',
        )),
        ('scoring.evidence_basis', (
            'EvidencePolicy', 'MediaEvidence', 'SEED_EVIDENCE_POLICIES',
        )),
        ('scoring.assertion_seed', (
            'SEED_MEDIA_EVIDENCE', 'SEED_POLICY_SUBJECTS',
            'SEED_SCORE_ASSERTIONS', 'SEED_VALIDITY_VOTES',
        )),
        ('scoring.policy_votes_basis', (
            'PolicyVote', 'SEED_COHORT_GROUPS', 'SEED_POLICY_VOTES',
            'SEED_POLITICIAN_SUBJECTS',
        )),
        ('scoring.worldview_elections_basis', (
            'SEED_ASSEMBLY_GROUPS', 'SEED_WORLDVIEW_BALLOTS',
            'SEED_WORLDVIEW_ELECTIONS', 'WorldviewBallot',
            'WorldviewElection',
        )),
        ('scoring.housing_affordability_seed', (
            'SEED_HOUSING_BALLOTS', 'SEED_HOUSING_CONTEXTUALIZED_VALUES',
            'SEED_HOUSING_CONTRIBUTORS', 'SEED_HOUSING_ELECTIONS',
            'SEED_HOUSING_SCORE_CONCEPTS', 'SEED_HOUSING_SCORE_GROUPS',
            'SEED_HOUSING_SCORE_TERMS',
        )),
        ('scoring.group_display_vote_basis', (
            'GroupDisplayBallot', 'GroupDisplayVote',
            'SEED_GROUP_DISPLAY_BALLOTS', 'SEED_GROUP_DISPLAY_VOTES',
            'SEED_GROUP_DISPLAYS',
        )),
        ('scoring.logic_fork_vote_basis', (
            'DecisionProcedureEdge', 'LogicForkBallot',
            'LogicForkCriterion', 'LogicForkVote',
            'SEED_DECISION_PROCEDURE_EDGES', 'SEED_LOGIC_FORK_BALLOTS',
            'SEED_LOGIC_FORK_CONTRIBUTORS', 'SEED_LOGIC_FORK_CRITERIA',
            'SEED_LOGIC_FORK_VOTES',
        )),
        ('scoring.system_choice_implications_basis', (
            'SEED_IMPLICATION_ASSERTIONS',
            'SEED_IMPLICATION_CONTEXTUALIZED_VALUES',
            'SEED_IMPLICATION_SCORE_TERMS', 'SEED_IMPLICATION_SUBJECTS',
            'SEED_IMPLICATION_VALIDITY_VOTES',
            'SEED_INTERPRETATION_BALLOTS', 'SEED_INTERPRETATION_ELECTIONS',
            'SEED_INTERPRETATION_SCORE_CONCEPTS',
            'SEED_INTERPRETATION_SCORE_GROUPS',
            'SEED_SYSTEM_CHOICES_IN_FORCE', 'SystemChoiceInForce',
        )),
        ('scoring.policy_drafts_basis', (
            'PolicyDraft',
        )),
        ('scoring.venue_patterns_basis', (
            'SEED_VENUE_PATTERNS', 'VenueActionRecord',
            'VenueMismatchPattern',
        )),
        ('scoring.data_gathering_basis', (
            'DataGatheringSolution', 'StepCredibilityAssertion',
        )),
        ('scoring.assertion_credibility_basis', (
            'AssertionCredibilityVote',
        )),
        ('scoring.policy_intent_basis', (
            'PolicyIntent',
        )),
        ('scoring.term_competition_basis', (
            'TermProposal', 'TermRelationAssertion', 'TermScopeVote',
        )),
        ('scoring.credibility_bases_basis', (
            'ClaimAttestation', 'CredibilityClaim',
            'QualificationRelevanceVote', 'StanceBasis',
        )),
        ('scoring.term_proofs_basis', (
            'DataManipulationPattern', 'ProofRebuttal', 'ProofVote',
            'SEED_MANIPULATION_PATTERNS', 'TermProof',
        )),
        ('scoring.legislation_basis', (
            'LegislationProvision', 'LegislationRecord',
            'LegislativeVoteEvent',
        )),
    )),
    ('dmvdata', (
        ('dmvdata.legis_sources_seed', (
            'SEED_LEGIS_DOMAINS', 'SEED_LEGIS_ENDPOINTS',
            'SEED_LEGIS_GOV_SOURCES',
        )),
    )),
    ('scoring', (
        ('scoring.court_case_basis', (
            'CourtCase',
        )),
        ('scoring.group_authority_basis', (
            'GroupAuthorityGrant', 'GroupInstanceBinding',
            'InstanceAuthorityGrant', 'TermAvailabilitySignal',
        )),
    )),
    ('zones', (
        ('zones.zone_basis', (
            'SEED_SITES', 'SEED_ZONE_POINTS', 'SEED_ZONES',
            'SiteDefinition', 'ZoneDefinition', 'ZoneEstimateRecord',
            'ZonePoint',
        )),
    )),
    ('hwdigital', (
        ('hwdigital.logic_basis', (
            'LogicBlockDesign', 'LogicBlockNode', 'SEED_LOGIC_DESIGNS',
            'SEED_LOGIC_NODES',
        )),
    )),
    ('electrodevice', (
        ('electrodevice.circuit_basis', (
            'CircuitComponentDefinition', 'CircuitDefinition',
            'CircuitNetDefinition', 'SEED_CIRCUIT_COMPONENTS',
            'SEED_CIRCUIT_NETS', 'SEED_CIRCUITS',
            'CircuitState', 'CircuitStateTransition',   # cst-0: the circuit states of a config + the moves between them (derived, never seeded)
        )),
        ('electrodevice.breadboard_basis', (
            'BoardJumper', 'BreadboardDefinition', 'ComponentPlacement',
            'SEED_BREADBOARDS', 'SEED_JUMPERS', 'SEED_PLACEMENTS',
        )),
        # lay-0/lay-1: the board family (models, boards on the bench), wire colour schemes, a person's layout edits
        ('electrodevice.layout_basis', (
            'BoardModel', 'BreadboardLayout', 'BoardOutline', 'BoardRating', 'BenchBoard', 'WireColorScheme', 'LayoutEdit',
            'SEED_BOARD_MODELS', 'SEED_BREADBOARD_LAYOUTS', 'SEED_BOARD_OUTLINES', 'SEED_BOARD_RATINGS',
            'SEED_BENCH_BOARDS_ALL', 'SEED_WIRE_COLOR_SCHEMES',
        )),
    )),
    ('scoring', (
        ('scoring.dmv_col_seed', (
            'SEED_DMV_GEO_CONTEXTS', 'SEED_DMV_SUBJECTS', 'SEED_DMV_TERMS',
            'SEED_DMV_TIMEFRAMES', 'SEED_ESCAPE_COST_CATEGORIES',
            'SEED_ESCAPE_COST_TERMS', 'SEED_PERSONA_CONTEXTS',
            'SEED_STATUTE_VALUES',
        )),
    )),
    ('dmvdata', (
        ('dmvdata.source_seed', (
            'SEED_API_DOMAINS', 'SEED_API_ENDPOINTS',
        )),
        ('dmvdata.gov_sources_basis', (
            'GovSource', 'SEED_GOV_SOURCES', 'SourceRetrieval',
        )),
        ('dmvdata.cross_validation_basis', (
            'RetrievalConfirmation', 'SEED_PROVIDER_CONCEPT',
            'SEED_PROVIDER_TERMS',
        )),
        ('dmvdata.legal_sources_basis', (
            'AcademicSource', 'CompanySource', 'IndividualSource',
            'JournalisticSource', 'NonProfitSource',
            'PoliticalGroupSource', 'SEED_COMPANY_SOURCES',
            'SEED_INDIVIDUAL_SOURCES', 'SEED_NONPROFIT_SOURCES',
            'SEED_POLITICAL_SOURCES',
        )),
    )),
    ('electrodevice', (
        ('electrodevice.level_bridge_basis', (
            'PinBindingDefinition', 'SEED_PIN_BINDINGS',
        )),
    )),
    ('scoring', (
        ('scoring.media_accuracy_basis', (
            'AccuracyPolicy', 'FactualClaim', 'SEED_ACCURACY_POLICIES',
            'SEED_FACTUAL_CLAIMS', 'SEED_MEDIA_OUTLETS',
        )),
        ('scoring.group_bias_basis', (
            'BiasPolicy', 'SEED_BIAS_POLICIES',
        )),
        ('scoring.survival_costs_basis', (
            'CostCategory', 'SEED_COST_CATEGORIES', 'SEED_COST_TERMS',
            'SEED_SURVIVAL_PROFILES', 'SurvivalCostProfile',
        )),
    )),
    ('aquaponics', (
        ('aquaponics.pot_basis', (
            'PotDefinition', 'PotHole', 'PotFlowVariant', 'PotFlowScenario',
        )),
        ('aquaponics.pot_flow_seed', ('SEED_POT_FLOW_VARIANTS','SEED_POT_FLOW_SCENARIOS')),
        # cpc-4: the pot-flow study's analyses + solutions (read by the configured /display/pot-flow)
        ('aquaponics.pot_flow_analysis_seed', ('AQUAPONICS_SEED_PAIRS',)),
        ('aquaponics.pot_seed', (
            'SEED_POTS', 'SEED_POT_HOLES',
        )),
    )),
    ('waxprint', (
        ('waxprint.waxprint_basis', (
            'DeviceMaterialDefinition', 'PrinterAssemblyDefinition',
            'WaxFeedstockDefinition', 'PrintConditionDefinition',
            'WaxReclaimBatch', 'MoldLifecycleRecord',
        )),
        ('waxprint.waxprint_seed', (
            'SEED_DEVICE_MATERIALS', 'SEED_FEEDSTOCKS', 'SEED_ASSEMBLIES',
            'SEED_CONDITIONS', 'SEED_WAXPRINT_MODULES',
        )),
        ('waxprint.sim_state_basis', (
            'WaxPrintSimState',
        )),
        ('waxprint', (
            'sim_seed',
        )),
        ('waxprint.sim_seed', (
            'SEED_WAXPRINT_STATE_ROWS', 'SEED_WAXPRINT_PAGE_DISPLAYS',
        )),
        # mat-4 / mat-5: feedstock + device-part facts in the one core model
        ('waxprint.custom.material_process', ('WAXPRINT_CORE_SEED_PAIRS',)),
    )),
    ('pspp', (
        ('pspp.evidence_methods_basis', (
            'EvidenceMethod', 'SEED_EVIDENCE_METHODS',
        )),
        ('pspp.claims_basis', (
            'PropertyClaim', 'StructureClaim', 'ValidationClaim',
        )),
        ('pspp.digitized_datasets_basis', (
            'DigitizedDataset',
        )),
        ('pspp.datasets_seed', (
            'SEED_DIGITIZED_DATASETS',
        )),
        ('pspp.material_states_basis', (
            'MaterialState', 'ProcessingStage', 'SEED_PROCESSING_STAGES',
        )),
        ('pspp.pspp_page', (
            'SEED_PSPP_PAGE_DISPLAYS',
        )),
        ('pspp.material_structure_basis', (
            'ScaleStructureDefinition',
        )),
        ('pspp.reaction_windows_basis', (
            'ReactionWindow', 'SEED_REACTION_WINDOWS',
        )),
        ('pspp.threshold_windows_basis', (
            'ThresholdReactionWindow', 'SEED_THRESHOLD_WINDOWS',
        )),
        ('pspp.benchmark_cases_basis', (
            'BenchmarkCase', 'SEED_BENCHMARK_CASES',
        )),
        ('pspp.material_processes_basis', (
            'MaterialProcessDefinition', 'MaterialProcessExecution',
            'SEED_PROCESS_DEFINITIONS',
        )),
        ('pspp.cmc_library_seed', (
            'SEED_CMC_PROCESS_DEFINITIONS', 'SEED_CMC_PROCESSING_STAGES',
            'SEED_CMC_PROPERTY_MEANINGS',
        )),
        ('pspp.consolidation_seed', (
            'SEED_CONSOLIDATION_PROCESS_DEFINITIONS',
        )),
        ('pspp.exposure_scenarios_basis', (
            'ExposureScenario', 'SEED_EXPOSURE_SCENARIOS',
        )),
        ('pspp.performance_scenarios_basis', (
            'MaterialPerformanceScenario',
        )),
        ('pspp.scale_transfers_basis', (
            'ScaleTransferDefinition', 'SEED_SCALE_TRANSFERS',
        )),
        ('pspp.reaction_network_basis', (
            'ChemicalSpecies', 'ReactionRule', 'SEED_CHEMICAL_SPECIES',
            'SEED_REACTION_RULES',
        )),
        ('pspp.custom.solgel_network', (
            'SOLGEL_CHEMICAL_SPECIES', 'SOLGEL_REACTION_RULES',
            'SOLGEL_THRESHOLD_WINDOWS',
        )),
        ('pspp.custom.solgel_process', (
            'SOLGEL_DIGITIZED_DATASETS', 'SOLGEL_PROCESSING_STAGES',
        )),
        ('pspp.solgel_sourcing_basis', (
            'PrecursorSource', 'SEED_PRECURSOR_SOURCES',
        )),
        ('pspp.sintering_seed', (
            'SEED_SINTERING_DATASETS',
        )),
        ('pspp.ceramics_samples_basis', (
            'CeramicSample', 'SEED_CERAMIC_SAMPLES',
            'SEED_CERAMICS_DATASETS',
        )),
        ('pspp.ceramics_ladder_basis', (
            'LadderRung', 'SEED_LADDER_RUNGS',
        )),
        ('pspp.research_tools_basis', (
            'ResearchTool', 'SEED_RESEARCH_TOOLS',
        )),
        ('pspp.characterization_seed', (
            'SEED_CHARACTERIZATION_DATASETS',
        )),
        ('pspp.custom.glass_refinement', (
            'GLASS_DIGITIZED_DATASETS', 'GLASS_THRESHOLD_WINDOWS',
        )),
    )),
    ('foodstate', (
        ('foodstate.food_contracts_basis', (
            'FoodDomainContract', 'SEED_FOOD_DOMAIN_CONTRACTS',
        )),
        ('foodstate.food_pspp_seed', (
            'SEED_FOOD_EVIDENCE_METHODS', 'SEED_FOOD_PROCESSES',
            'SEED_FOOD_STAGES',
        )),
        ('foodstate.food_materials_basis', (
            'FoodMaterial', 'build_food_material_seeds',
        )),
        ('foodstate.custom.food_composition', (
            'build_composition_claim_seeds', 'vendor_food_index',
        )),
        ('foodstate.food_ph_seed', (
            'SEED_FOOD_PH_CLAIMS',
        )),
        ('foodstate.food_acid_seed', (
            'SEED_FOOD_ACID_CLAIMS',
        )),
    )),
    ('aquaponics', (
        ('aquaponics.pot_materials_seed', (
            'SEED_POT_MATERIALS', 'SEED_POT_PROPERTY_MEANINGS',
            'SEED_POT_SCALE_DEFINITIONS',
        )),
        ('aquaponics.growth_media_basis', (
            'NutrientProfile', 'NutrientSpecies', 'SoilDefinition',
            'WaterDefinition',
        )),
        ('aquaponics.media_seed', (
            'SEED_NUTRIENT_PROFILES', 'SEED_NUTRIENT_SPECIES',
            'SEED_SOILS', 'SEED_WATERS',
        )),
        ('aquaponics.plant_basis', (
            'PlantDefinition', 'PlantPart',
        )),
        ('aquaponics.plant_seed', (
            'SEED_PLANTS', 'SEED_PLANT_PARTS',
        )),
        ('aquaponics.atmosphere_basis', (
            'AtmosphereDefinition',
        )),
        ('aquaponics.atmosphere_seed', (
            'SEED_ATMOSPHERES',
        )),
        ('aquaponics.pot_system_basis', (
            'PotSystemDefinition',
        )),
        ('aquaponics.pot_system_seed', (
            'SEED_AQP_CONTEXTUALIZED_VALUES', 'SEED_AQP_SCORE_CONCEPTS',
            'SEED_AQP_SCORE_SUBJECTS', 'SEED_AQP_SCORE_TERMS',
            'SEED_POT_SYSTEMS',
        )),
        ('aquaponics.vermicompost_basis', (
            'CompostBinDefinition', 'CompostLoopDefinition',
            'VermicompostProfile',
        )),
        ('aquaponics.vermicompost_seed', (
            'SEED_COMPOST_BINS', 'SEED_COMPOST_LOOPS',
            'SEED_ENRICH_CONTEXTUALIZED_VALUES',
            'SEED_ENRICH_SCORE_CONCEPTS', 'SEED_ENRICH_SCORE_SUBJECTS',
            'SEED_ENRICH_SCORE_TERMS', 'SEED_VERMICOMPOST_PROFILES',
        )),
        ('aquaponics.plant_growth_basis', (
            'PlantGrowthModel',
        )),
        ('aquaponics.plant_growth_seed', (
            'SEED_PLANT_GROWTH_MODELS',
        )),
    )),
    ('household', (
        ('household.household_basis', (
            'HOUSEHOLD_CLASSES', 'HOUSEHOLD_SEED_PAIRS',
        )),
    )),
    ('mealoptions', (
        ('mealoptions', (
            'MEALOPTIONS_CLASSES', 'MEALOPTIONS_SEED_PAIRS',
        )),
    )),
    ('nutrition', (
        ('nutrition.nutrient_basis', (
            'DietaryNutrient', 'NutrientReference',
        )),
        ('nutrition.nutrient_seed', (
            'SEED_DIETARY_NUTRIENTS', 'SEED_NUTRIENT_REFERENCES',
        )),
        ('nutrition.person_basis', (
            'PersonProfile',
        )),
        ('nutrition.household_basis', (
            'HouseholdProfile',
        )),
        ('nutrition.person_seed', (
            'SEED_HOUSEHOLDS', 'SEED_PERSONS',
        )),
        ('nutrition.food_basis', (
            'FoodItem', 'NutrientContent',
        )),
        ('nutrition.food_seed', (
            'SEED_FOOD_ITEMS', 'SEED_NUTRIENT_CONTENTS',
        )),
        ('nutrition.fdc_seed', (
            'SEED_FDC_FOOD_ITEMS', 'SEED_FDC_NUTRIENT_CONTENTS',
        )),
        ('nutrition.threshold_basis', (
            'EatingPatternDefinition', 'PersonThreshold',
            'SEED_EATING_PATTERNS',
        )),
        ('nutrition.tolerance_basis', (
            'ToleranceThreshold', 'SEED_TOLERANCE_THRESHOLDS',
        )),
        ('nutrition.meal_basis', (
            'MealPlanDefinition', 'MealEntry', 'SEED_MEAL_PLANS',
            'SEED_MEAL_ENTRIES',
        )),
        ('nutrition.activity_basis', (
            'ActivityDefinition', 'ActivityLog',
            'SEED_ACTIVITY_DEFINITIONS',
        )),
        ('nutrition.weight_basis', (
            'WeightObservation', 'SEED_WEIGHT_OBSERVATIONS',
        )),
        ('nutrition.fulfillment_basis', (
            'GardenPlanDefinition', 'SEED_GARDEN_PLANS',
        )),
        ('nutrition.workflow_basis', (
            'KitchenTool', 'MethodPreference', 'ToolAdvisorDismissal',
        )),
        ('nutrition.market_basis', (
            'SourceLocation', 'PriceObservation', 'UnitWeightPrior',
            'SEED_SOURCE_LOCATIONS', 'SEED_PRICE_OBSERVATIONS',
            'SEED_UNIT_WEIGHTS',
        )),
        ('nutrition.pantry_basis', (
            'PantryItem', 'SEED_PANTRY_ITEMS',
        )),
        ('nutrition.logistics_basis', (
            'LOGISTICS_CLASSES', 'LOGISTICS_SEED_PAIRS',
        )),
        ('nutrition.custom.logistics_analysis', (
            'MEAL_STEP_BUILDERS',
        )),
        ('nutrition.shoptrip_basis', (
            'SHOPTRIP_CLASSES', 'SHOPTRIP_SEED_PAIRS',
        )),
        ('nutrition.account_basis', (
            'UserAccountLink', 'SEED_USER_ACCOUNT_LINKS',
        )),
        ('nutrition.intake_basis', (
            'IntakeRecord', 'DailyIntakeMetric', 'PeriodIntakeMetric',
            'SEED_INTAKE_RECORDS',
        )),
        ('nutrition.exclusion_basis', (
            'FoodAllergenFlag', 'PersonExclusion',
            'SEED_FOOD_ALLERGEN_FLAGS', 'SEED_PERSON_EXCLUSIONS',
        )),
        ('nutrition.condition_basis', (
            'StatedCondition', 'ConditionSteering',
            'SEED_STATED_CONDITIONS', 'SEED_CONDITION_STEERINGS',
        )),
        ('nutrition.budget_basis', (
            'PlanBudget', 'SEED_PLAN_BUDGETS',
        )),
        ('nutrition.waste_basis', (
            'WasteRecord', 'SEED_WASTE_RECORDS',
        )),
        ('nutrition.rating_basis', (
            'MealRating', 'SEED_MEAL_RATINGS',
        )),
    )),
    ('plant_morphology', (
        ('plant_morphology.organ_basis', (
            'OrganModel', 'RootSystemModel',
        )),
        ('plant_morphology.morphology_seed', (
            'SEED_ORGAN_MODELS', 'SEED_ROOT_MODELS',
        )),
    )),
    ('aquaponics', (
        ('aquaponics.plant_growth_normalized_basis', (
            'PotPlanting',
        )),
        ('aquaponics.plant_growth_normalized_seed', (
            'SEED_POT_PLANTINGS',
        )),
        ('aquaponics.plant_stress_basis', (
            'StressResponseCurve',
        )),
        ('aquaponics.plant_stress_seed', (
            'SEED_STRESS_CURVES',
        )),
        ('aquaponics.light_basis', (
            'LightSourceDefinition', 'LightSpectrumDefinition',
        )),
        ('aquaponics.light_seed', (
            'SEED_LIGHT_SOURCES', 'SEED_LIGHT_SPECTRA',
        )),
        ('aquaponics.water_batch_basis', (
            'WaterBatchSchedule',
        )),
        ('aquaponics.water_batch_seed', (
            'SEED_WATER_BATCH_SCHEDULES',
        )),
    )),
    ('mathshapes', (
        ('mathshapes.shape_basis', (
            'MathShapeDefinition',
            # ms-anchor: the anchored offset tool's rows
            'ShapeAnchor', 'AnchoredOffset',
        )),
        ('mathshapes.shape_seed', (
            'SEED_MATH_SHAPES',
        )),
        ('mathshapes.shape_anchor_seed', (
            'SEED_SHAPE_ANCHORS', 'SEED_ANCHORED_OFFSETS',
            # the engine as rows: analyses + one solution each
            'SEED_SHAPE_ANCHOR_ANALYSES', 'SEED_SHAPE_ANCHOR_SOLUTIONS',
            # the rows above, as seed triples polariServer's seed_pairs actually applies
            'SHAPE_ANCHOR_SEED_PAIRS',
        )),
        ('mathshapes.tower_basis', (
            'AquaponicTowerDefinition',
        )),
        ('mathshapes.tower_seed', (
            'SEED_TOWERS',
        )),
        ('mathshapes.cad_basis', (
            'ImportedCadObject',
        )),
    )),
    ('tanks', (
        ('tanks.tank_basis', (
            'AquacultureSpecies', 'TankDefinition',
            'TankSubstrateDefinition', 'TankSystemDefinition',
        )),
        ('tanks.tank_seed', (
            'SEED_AQUACULTURE_SPECIES', 'SEED_TANK_SUBSTRATES',
            'SEED_TANK_SYSTEMS', 'SEED_TANKS',
        )),
    )),
    ('microalgae', (
        ('microalgae.reactor_basis', (
            'AlgaeStrain', 'AlgaeReactorDefinition',
        )),
        ('microalgae.reactor_seed', (
            'SEED_ALGAE_REACTORS', 'SEED_ALGAE_STRAINS',
        )),
        ('microalgae.integrated_basis', (
            'IntegratedLoopDefinition',
        )),
        ('microalgae.integrated_seed', (
            'SEED_INTEGRATED_LOOPS',
        )),
    )),
    ('biomining', (
        ('biomining.biomining_basis', (
            'BioextractionAgent', 'BiomineralProduct',
            'BiomineSystemDefinition',
        )),
        ('biomining.biomining_seed', (
            'SEED_BIOEXTRACTION_AGENTS', 'SEED_BIOMINERAL_PRODUCTS',
            'SEED_BIOMINE_SYSTEMS',
        )),
        ('biomining.optical_seed', (
            'SEED_OPTICAL_AGENTS', 'SEED_OPTICAL_BIOMINE_SYSTEMS',
            'SEED_OPTICAL_PRODUCTS',
        )),
    )),
    ('biomining', (
        ('biomining.alloy_seed', (
            'SEED_ALLOY_AGENTS', 'SEED_ALLOY_BIOMINE_SYSTEMS',
            'SEED_ALLOY_PRODUCTS',
        )),
    )),
    ('video', (
        ('video.video_basis', (
            'VideoAsset',
        )),
    )),
    ('bizops', (
        ('bizops.bizops_basis', (
            'BusinessStageDefinition', 'BusinessUpgradeStep',
            'BusinessProfile', 'LocalEconomyMilestone',
            'ProcessWorkflowDefinition', 'ProductOrder',
            'MarketSessionRecord', 'ProductionRunRecord',
            'PartnershipAgreement', 'BusinessRiskNote',
            'ComplianceRequirement', 'ComplianceRecord',
            'QualityCheckDefinition', 'QualityCheckRecord',
        )),
        ('bizops.bizops_seed', (
            'SEED_BUSINESS_STAGES', 'SEED_BUSINESS_UPGRADES',
            'SEED_BUSINESS_PROFILES', 'SEED_ECONOMY_MILESTONES',
            'SEED_PROCESS_WORKFLOWS', 'SEED_RISK_NOTES',
            'SEED_PARTNERSHIPS', 'SEED_COMPLIANCE_REQUIREMENTS',
            'SEED_QUALITY_CHECKS',
        )),
    )),
    ('composition', (
        ('composition.archetype_basis', (
            'PartArchetypeDefinition',
        )),
        ('composition.component_basis', (
            'PartComponentDefinition',
        )),
        ('composition.design_matrix_basis', (
            'DesignMatrixDefinition',
        )),
        ('composition.failure_modes_basis', (
            'FailureModeDefinition',
        )),
        ('composition.functional_basis', (
            'ConstructionVariantDefinition', 'FunctionalPartDefinition',
        )),
        ('composition.interface_basis', (
            'InterfaceDefinition',
        )),
        ('composition.joining_basis', (
            'JoinCriterion', 'JoinDetailClass', 'JoinEvaluation', 'JoinProcess',
            'JoinProcessFact', 'JoinRequirement', 'JoinSource', 'JoinToolRequirement',
        )),
        ('composition.node_basis', (
            'CompositionNode',
        )),
        ('composition.routing_basis', (
            'RoutingDefinition', 'RoutingOperation',
        )),
    )),
    ('magnetics', (
        ('magnetics.magnet_basis', (
            'MagneticMaterialOption', 'MagneticPowderDefinition',
            'MaterialUseRole',
            # arc mcl
            'MagneticBehaviourClass', 'MaterialMagneticProfile', 'MotorPartSlot', 'MagneticCompositeRule',
        )),
        ('magnetics.magnet_seed', (
            'SEED_MAGNETIC_POWDERS', 'SEED_MATERIAL_OPTIONS',
            'SEED_USE_ROLES',
        )),
        ('magnetics.magnet_circuit_basis', (
            'FluxNodeDefinition', 'MagneticCircuitDefinition',
            'MagneticElementDefinition', 'SEED_FLUX_NODES',
            'SEED_MAGNETIC_CIRCUITS', 'SEED_MAGNETIC_ELEMENTS',
        )),
        ('magnetics.magnet_block_basis', (
            'BlockLayoutDefinition', 'BlockPlacement', 'BlockSizeVariant',
            'JointMortarAssignment', 'SEED_BLOCK_LAYOUTS',
            'SEED_BLOCK_PLACEMENTS', 'SEED_BLOCK_VARIANTS',
            'SEED_JOINT_MORTARS',
        )),
        ('magnetics.field_view_basis', (
            'FieldThresholdBand', 'FieldViewDefinition', 'FieldViewGroup',
            'SEED_FIELD_BANDS', 'SEED_FIELD_GROUPS', 'SEED_FIELD_VIEWS',
        )),
        # mat-3: the options' materials in the one core model (new core materials, sections, values)
        ('magnetics.magnet_core_seed', ('MAGNETICS_SEED_PAIRS',)),
    )),
    ('motors', (
        ('motors.stepper_seed', ('MOTORS_SEED_PAIRS',)),
        ('motors.motor_basis', (
            'MotorDesignDefinition', 'MotorVerificationRun',
            'SEED_MOTOR_DESIGNS',
            # arc mcd
            'MotorCapabilityCard', 'MotorCatalogEntry', 'MotorKindDefinition', 'MotorForcePrincipleDefinition',
            'MotorBaseSource', 'SolenoidTaskDefinition',
            # arc mrg (mrg-3v): variant axes and every evaluated combination
            'MotorVariantAxis', 'MotorVariantRun',
            # arc mfv (mfv-8): rendered field view assets
            'MotorFieldRender',
            'MotorTransientRun',
        )),
        ('motors.motor_shapes_seed', (
            'SEED_LAVET_PART_SHAPES', 'SEED_LAVET_SIM_SPACES',
            'SEED_LAVET_V2_PART_SHAPES', 'SEED_LAVET_V2_SIM_SPACES',
            'SEED_M1_PART_SHAPES', 'SEED_M1_SIM_SPACES',
            'SEED_M2_PART_SHAPES', 'SEED_M2_SIM_SPACES',
            'SEED_M3_PART_SHAPES', 'SEED_M3_SIM_SPACES',
            'SEED_MOTOR_MATERIALS_3D', 'SEED_MOTOR_PART_SHAPES',
            'SEED_MOTOR_SIM_SPACES',
        )),
        ('motors.motor_parts_basis', (
            'MotorPartDefinition', 'SEED_MOTOR_PARTS',
        )),
        ('motors.physics_equations_seed', (
            'SEED_EQUATION_ROWS',
        )),
        ('motors.motor_drive_basis', (
            'MotorControllerProfile', 'PhaseBindingDefinition',
            'SEED_CONTROLLER_PROFILES', 'SEED_PHASE_BINDINGS',
        )),
        ('motors.motor_control_basis', (
            'MotorModelRevision', 'ControlAlgorithmDefinition', 'FirmwareBuildProfile', 'BoardPinBinding',
            'PowerStageProfile', 'ValidatedOperatingEnvelope', 'ControllerCompatibilityRun',
        )),
        ('motors.scale_goals_basis', (
            'ClockScaleDefinition', 'MotorGoalSpec',
        )),
        ('motors.clock_views_basis', (
            'ClockViewDefinition',
        )),
        ('motors.clock_scene_basis', (
            'ClockSceneLayerDefinition',
        )),
        ('motors.m1_positioning_basis', (
            'PrinterAxisRequirement',
        )),
        ('motors.m2_lift_basis', (
            'CrucibleHoistRequirement',
        )),
    )),
    ('meshassets', (
        ('meshassets.mesh_asset_basis', (
            'MeshAssetReference', 'MeshAssetSource', 'OrganMeshChoice',
        )),
        ('meshassets.mesh_asset_seed', (
            'SEED_MESH_ASSETS', 'SEED_MESH_SOURCES',
        )),
    )),
    ('gears', (
        ('gears.gear_basis', (
            'GearDefinition', 'GearMeshDefinition', 'GearTrainDefinition',
            'GearTypeDefinition', 'GearVerificationRun', 'GearRatingBasis',
            'ShaftNodeDefinition',
        )),
        ('gears.gear_seed', (
            'SEED_GEAR_MESHES', 'SEED_GEAR_TRAINS', 'SEED_GEAR_TYPES',
            'SEED_GEARS', 'SEED_SHAFT_NODES',
        )),
    )),
    ('mech', (
        ('mech.mech_catalog_basis', (
            'DimensionSource', 'MechFeature', 'MechPartFamily',
            'MechPartVariant',
            'MechFeatureKind',   # dma-1: the feature-kind vocabulary as rows
            'MechFastenerPreference',   # gdt-18b: the screw family a joint kind uses, as a row
        )),
        ('mech.mech_catalog_seed', (
            'SEED_DIMENSION_SOURCES', 'SEED_FEATURES', 'SEED_PART_FAMILIES',
            'SEED_PART_VARIANTS',
        )),
        ('mech.mech_material_basis', (
            'MechMaterialOption', 'MechMaterialPreference', 'RenderingMaterial',
        )),
        ('mech.mech_material_seed', (
            'SEED_MECH_MATERIAL_OPTIONS', 'SEED_MECH_MATERIAL_PREFERENCES',
        )),
        ('mech.mech_assembly_basis', (
            'MechAssembly', 'MechConflict', 'MechContact', 'MechJoint',
            'MechPartInstance',
        )),
        ('mech.mech_assembly_seed', (
            'SEED_MECH_ASSEMBLIES', 'SEED_MECH_CONTACTS', 'SEED_MECH_JOINTS',
            'SEED_MECH_PART_INSTANCES',
        )),
        ('mech.mech_motion_basis', (
            'MechLoadCase', 'MechMotionCase', 'MechMotionRun',
            'MechMotionSimState', 'MechMotionVector',
        )),
        ('mech.mech_motion_seed', (
            'SEED_MECH_LOAD_CASES', 'SEED_MECH_MOTION_CASES',
            'SEED_MECH_MOTION_CONTACTS', 'SEED_MECH_SIM_DEFINITIONS',
        )),
        ('mech.mech_analysis_seed', (
            'SEED_MECH_ANALYSES', 'SEED_MECH_SOLUTIONS',
        )),
        # every mech seed (catalog, materials, assemblies, motion, analyses, visualization) as the triples seed_pairs applies
        ('mech.mech_motion_seed', ('MECH_SEED_PAIRS',)),
        # part-success requirements (2026-12-10, Codex's contract as rows): requirement + result rows, read-only check;
        # rows ride MECH_SEED_PAIRS (mech_motion_seed)
        ('mech.mech_part_requirements_basis', ('MechPartRequirement', 'MechPartRequirementResult')),
        # display and recording (econ, 2026-11-22): the Render* rows and /display/mech-rendering
        ('mech.mech_visualization_basis', (
            'RenderModeDefinition', 'RenderBenchmark', 'RenderSourceModel', 'RenderPartOverride', 'RenderControl',
            'RenderCamera', 'RenderRecordingJob', 'RenderResourceBudget', 'RenderFidelityLevel',
            'RenderAggregationPolicy', 'RenderSession', 'RenderPartAsset', 'RenderAssessment',
        )),
        # the Assembly Bench store as rows (POLARI_BENCH_STORE=rows; custom/bench_rows)
        ('mech.mech_bench_basis', ('MechBenchDesign', 'MechBenchGeneratedPart')),
        # the parts library as rows (mech-run-library-refresh; custom/library_rows)
        ('mech.mech_library_basis', ('MechLibrarySource', 'MechLibraryCategory', 'MechLibrarySourcePart',
                                     'MechLibraryDefinition', 'MechImplementationGroup', 'MechImplementation')),
        ('mech.mech_visualization_page', ('SEED_MECH_RENDER_PAGE_DISPLAYS',)),
        ('mech.mech_library_page', ('SEED_MECH_LIBRARY_PAGE_DISPLAYS',)),
        # configurable extrusion profiles as rows (custom/extrusion_rows) + their page; mat-9's material-model page.
        # These were in mech's polari-app.json `imports` but never threaded here, so the classes never came online.
        ('mech.mech_extrusion_basis', (
            'MechExtrusionSystem', 'MechExtrusionSideKind', 'MechExtrusionSupportKind', 'MechExtrusionProfile',
            'MechExtrusionElement', 'MechExtrusionParameter', 'MechExtrusionSlot', 'MechExtrusionBeam',
            'MechExtrusionSegment', 'MechExtrusionTransition', 'MechExtrusionSlotRun', 'MechExtrusionSegmentCell',
            'MechExtrusionFitting',
        )),
        ('mech.mech_extrusion_page', ('SEED_MECH_EXTRUSION_PAGE_DISPLAYS',)),
        ('mech.mech_material_model_page', ('SEED_MATERIAL_MODEL_PAGE_DISPLAYS',)),
        # dma-3: manufacturing capabilities + their limits; dma-4: the route extension row; cft-2/cft-4/pfp-1/pfp-1b/
        # agg-0 analyses; dma-6: access profiles + tool access. Their rows ride MECH_SEED_PAIRS (mech_motion_seed).
        ('mech.mech_capability_basis', ('ManufacturingCapability', 'ManufacturingLimit')),
        ('mech.mech_capability_seed', ('SEED_CAPABILITY_ANALYSES', 'SEED_CAPABILITY_SOLUTIONS')),
        ('mech.mech_route_basis', ('MechAssemblyOperation', 'MechAssemblyRun')),
        # asi-0/0a/2/2a: the assembly-step engine (analyses + step-kind solutions; MechAssemblyRun proof rows)
        ('mech.mech_assembly_steps_seed', ('SEED_ASSEMBLY_STEPS_ANALYSES', 'SEED_ASSEMBLY_STEPS_SOLUTIONS',
                                           'SEED_STEP_KIND_SOLUTIONS')),
        ('mech.mech_route_seed', ('SEED_ROUTE_ANALYSES', 'SEED_ROUTE_SOLUTIONS')),
        ('mech.mech_reactions_seed', ('SEED_REACTIONS_ANALYSES', 'SEED_REACTIONS_SOLUTIONS')),
        ('mech.mech_joint_fastening_seed', ('SEED_JOINT_FASTENING_ANALYSES', 'SEED_JOINT_FASTENING_SOLUTIONS')),
        ('mech.mech_access_basis', ('AccessProfile', 'ToolAccess')),
        ('mech.mech_access_seed', ('SEED_ACCESS_ANALYSES', 'SEED_ACCESS_SOLUTIONS')),
        ('mech.mech_furniture_seed', ('SEED_FURNITURE_ANALYSES', 'SEED_FURNITURE_SOLUTIONS')),
        ('mech.mech_lattice_rules_seed', ('SEED_LATTICE_RULES_ANALYSES', 'SEED_LATTICE_RULES_SOLUTIONS')),
        ('mech.mech_beam_split_seed', ('SEED_BEAM_SPLIT_ANALYSES', 'SEED_BEAM_SPLIT_SOLUTIONS')),
        # beam strategy study (EMBEDDED_PLAN_SET_REVIEW_R1 §8): its two kept-result classes + its analyses
        ('mech.mech_study_basis', ('MechBeamStudy', 'MechBeamStrategyResult')),
        ('mech.mech_beam_strategy_seed', ('SEED_BEAM_STRATEGY_ANALYSES', 'SEED_BEAM_STRATEGY_SOLUTIONS')),
        # the test shelving (EMBEDDED_PLAN_SET_REVIEW_R1 agg-1 / pfp-2 / pfp-3): analyses only, no new row class
        ('mech.mech_shelving_seed', ('SEED_SHELVING_ANALYSES', 'SEED_SHELVING_SOLUTIONS')),
        ('mech.mech_belt_seed', ('SEED_BELT_ANALYSES', 'SEED_BELT_SOLUTIONS')),
        ('mech.mech_belt_basis', ('MechBeltDriveDefinition', 'MechBeltSearchSpec', 'MechBeltSearchRun')),
        # arc mgt: mechanical drives / guides / gantry layouts / gantries
        ('mech.mech_gantry_basis', ('MechDriveKind', 'MechLinearGuideKind', 'MechGantryLayoutKind',
                                    'MechGantryDefinition', 'MechAxisDriveTrain')),
        ('mech.mech_network_basis', ('MechNetworkElementKind', 'MechNetwork', 'MechNetworkLevel', 'MechNetworkNode', 'MechNetworkElement', 'MechSchematicView',
                                     'MechNetworkPartGroup', 'MechSchematicViewKind', 'MechNetworkSimRun',
                                     'MechSchematicComponent', 'MechSchematicComponentPart', 'MechSchematicPort',
                                     'MechSchematicCheck')),
        ('mech.mech_motor_mount_basis', ('MechMotorMountStandard',)),
        # arc msc: assembly schematics (rows seeded through MECH_SEED_PAIRS)
        ('mech.mech_assembly_schematic_basis', ('AssemblySchematic', 'AssemblySchematicComponent', 'AssemblySchematicPort',
                                                'AssemblySchematicCheck', 'AssemblySchematicView')),
    )),
    # the Mechanical assembly app (modules/mechanical): its result rows (written by its two engines), one page over mech
    ('mechanical', (
        ('mechanical.mechanical_app_basis', (
            'MechAppPiece', 'MechAppEngine', 'MechDesignSummary', 'MechDesignCheck', 'MechDesignStep', 'MechDesignFreedom',
        )),
        ('mechanical.mechanical_seed', ('MECHANICAL_SEED_PAIRS',)),
        ('mechanical.mechanical_page', ('SEED_MECHANICAL_PAGE_DISPLAYS',)),
    )),
    # dma-6: optional sample tool-access profiles + the Nova Labs fleet. Owns no classes: every row is one of mech's
    # (by name), so its pairs must sit in the boot seed literal - the manifest-admission path (sap-3) only runs on a
    # live POST /modules/shopprofiles/admit, and that is a no-op for an enabled module with no classes of its own.
    ('shopprofiles', (
        ('shopprofiles.shopprofiles_seed', (
            'SHOPPROFILES_SEED_PAIRS', 'SEED_SHOP_CAPABILITIES', 'SEED_SHOP_LIMITS', 'SEED_SHOP_PROFILES',
            'SEED_SHOP_TOOL_ACCESS',
        )),
    )),
    # ose-1 (OSE_MACHINES_SURVEY): open machine designs. Owns no classes (rows of mech's, by name), so like
    # shopprofiles its pairs sit in the boot seed literal.
    ('openmachines', (
        ('openmachines.openmachines_seed', (
            'OPENMACHINES_SEED_PAIRS', 'SEED_OPEN_CAPABILITIES', 'SEED_OPEN_LIMITS',
        )),
    )),
    # engineered_items (arc eit, Dustin 2026-12-08 "put together the engineered item"): one real thing named once
    # with discipline facets as a tree over rows other modules hold (by name only; imports no domain module)
    ('engineered_items', (
        ('engineered_items.engineered_items_basis', (
            'EngineeredItem', 'EngineeredItemFacet', 'EngineeredItemDiscipline', 'EngineeredItemFacetTemplate',
            'EngineeredItemLinkRule', 'EngineeredItemAlias', 'EngineeredItemMetric', 'EngineeredItemTest',
            'EngineeredItemTestReading', 'ENGINEERED_ITEMS_CLASSES',
        )),
        ('engineered_items.engineered_items_seed', ('ENGINEERED_ITEMS_SEED_PAIRS',)),
    )),
    # material_standards (arc msd, Dustin 2026-12-10 "a materials use standards dedicated module"): standards that limit
    # which materials may be used where, with dated, sourced editions; read-only checks a part's material against them
    ('material_standards', (
        ('material_standards.material_standards_basis', (
            'MaterialUseStandard', 'MaterialUseStandardEdition', 'MaterialUseContext', 'MaterialUseRequirement',
            'MaterialUseEvidence', 'MaterialUseAssignment', 'MATERIAL_STANDARDS_CLASSES',
        )),
        ('material_standards.material_standards_seed', ('MATERIAL_STANDARDS_SEED_PAIRS',)),
    )),
    # material_origami (arc mor, Dustin 2026-12-10, D-msj-6): cut-and-fold sheets - fold-line patterns, fold capability
    # per material, joint types for joining folded units, each with its cited basis; read-only fold and joint checks
    ('material_origami', (
        ('material_origami.material_origami_basis', (
            'OrigamiLinePattern', 'OrigamiFoldCapability', 'OrigamiJointType', 'OrigamiJointCapability',
            'OrigamiSheet', 'OrigamiFoldLine', 'OrigamiUnit', 'OrigamiAssembly', 'OrigamiJointInstance',
            'OrigamiDampingElement', 'MATERIAL_ORIGAMI_CLASSES',
        )),
        ('material_origami.material_origami_seed', ('MATERIAL_ORIGAMI_SEED_PAIRS',)),
    )),
    # source_library (Dustin 2026-12-31: "modules specifically for storing these documents or at least links and sources")
    ('source_library', (
        ('source_library.source_library_basis', ('SourceDocument', 'SourceDocumentUse', 'SOURCE_LIBRARY_CLASSES')),
        ('source_library.source_library_seed', ('SOURCE_LIBRARY_SEED_PAIRS',)),
    )),
    # mech_protection (arc mpr, Dustin 2026-12-11: "make shear pins something in that as well and possibly account
    # for other machine fault systems"): guard kinds + fitted guards; guard, load-path and shear-pin checks.
    ('mech_protection', (
        ('mech_protection.mech_protection_basis', ('MechFaultGuardKind', 'MechFaultGuard', 'MECH_PROTECTION_CLASSES')),
        ('mech_protection.mech_protection_seed', ('MECH_PROTECTION_SEED_PAIRS',)),
    )),
    # mech_faults (arc mfd, Dustin 2026-12-11: "deriving from mechanical schematics what potential faults exist and
    # under what conditions they would occur"): fault rules, derivation runs, candidates, stated FMEA scores.
    ('mech_faults', (
        ('mech_faults.mech_faults_basis', ('MechFaultRule', 'MechFaultDerivation', 'MechFaultCandidate',
                                           'MechFaultScore', 'MECH_FAULTS_CLASSES')),
        ('mech_faults.mech_faults_seed', ('MECH_FAULTS_SEED_PAIRS',)),
    )),
    # mech_press (arc mfd, mfd-4, D-mfd-5: "both electric and by hand solutions that can solve large press cases"):
    # datasheet press components and press designs; the press check and the family generator.
    ('mech_press', (
        ('mech_press.mech_press_basis', ('MechPressComponent', 'MechPressDesign', 'MECH_PRESS_CLASSES')),
        ('mech_press.mech_press_seed', ('MECH_PRESS_SEED_PAIRS',)),
    )),
    # thermal_schematics (arc tsc, Dustin 2026-12-12: "A Thermal Schematic and Thermal Bench is likely something we need
    # in general"): lumped thermal networks, required temperature windows, runs; the Thermal Bench page.
    ('thermal_schematics', (
        ('thermal_schematics.thermal_schematics_basis', (
            'ThermalElementKind', 'ThermalEnvironment', 'ThermalSchematic', 'ThermalNode', 'ThermalElement',
            'ThermalWindow', 'ThermalRun', 'THERMAL_SCHEMATICS_CLASSES')),
        ('thermal_schematics.thermal_schematics_seed', ('THERMAL_SCHEMATICS_SEED_PAIRS',)),
    )),
    # worksites (arc wks, Dustin 2026-12-12: "a worksite/workshop defining object ... including what machines you have
    # and what policies there may be that restrict things further"): conditions set by hand, machines, certifications,
    # policies; worksite-check.
    ('worksites', (
        ('worksites.worksites_basis', ('Worksite', 'WorksiteCondition', 'WorksiteMachine', 'WorksiteCertification',
                                       'WorksitePolicy', 'WorksiteMembershipTier', 'WorksiteMembership',
                                       'PersonAvailability', 'WORKSITES_CLASSES')),
        ('worksites.worksites_seed', ('WORKSITES_SEED_PAIRS',)),
    )),
    # buildings + buildings_homes (arc bld, Dustin 2026-12-18: "building architecture should likely be it's own module
    # we put eco-homes into"; "homes and greenhouses can be different submodules"): a building, its systems, its buy
    # list and non-material costs; one sub-module per kind of building.
    ('buildings', (
        ('buildings.buildings_basis', ('Building', 'BuildingSystem', 'BuildingOrder', 'BuildingOrderLine',
                                       'BuildingCostLine', 'BuildingSource', 'BuildingStandardSize', 'BuildingProduct',
                                       'BUILDINGS_CLASSES')),
        ('buildings.buildings_seed', ('BUILDINGS_SEED_PAIRS',)),
    )),
    ('buildings_homes', (
        ('buildings_homes.buildings_homes_basis', ('HomeModel', 'BUILDINGS_HOMES_CLASSES')),
        ('buildings_homes.buildings_homes_seed', ('BUILDINGS_HOMES_SEED_PAIRS',)),
    )),
    # buildings_greenhouses (arc bld, slice bld-4, Dustin 2026-12-18: "Greenhouses submodule may be good for now"):
    # what a greenhouse is beyond any building, the modules a modular one is built from, OSE's greenhouses.
    ('buildings_greenhouses', (
        ('buildings_greenhouses.buildings_greenhouses_basis', ('GreenhouseModel', 'GreenhouseModule',
                                                               'BUILDINGS_GREENHOUSES_CLASSES')),
        ('buildings_greenhouses.buildings_greenhouses_seed', ('BUILDINGS_GREENHOUSES_SEED_PAIRS',)),
    )),
    # buildings_structure (arc bld, slice bld-6, Dustin 2026-12-18: "Go ahead and start with pynite"): the structure
    # engine (Pynite, MIT), the published beam cases it must reproduce first, and member cases to run through it.
    ('buildings_structure', (
        ('buildings_structure.buildings_structure_basis', ('StructureProof', 'StructureMemberCase',
                                                           'BUILDINGS_STRUCTURE_CLASSES')),
        ('buildings_structure.buildings_structure_seed', ('BUILDINGS_STRUCTURE_SEED_PAIRS',)),
    )),
    # buildings_ground (arc bld, slice bld-7): bearing capacity of soil under a shallow foundation by the formulae of
    # EM 1110-1-1905, proved on the manual's own worked examples before anything is answered. No outside engine.
    ('buildings_ground', (
        ('buildings_ground.buildings_ground_basis', ('GroundProof', 'BUILDINGS_GROUND_CLASSES')),
        ('buildings_ground.buildings_ground_seed', ('BUILDINGS_GROUND_SEED_PAIRS',)),
    )),
    # controlspace (CONTROL_SPACE_PLAN cs-2, Dustin 2026-12-24): control loops as no-code block diagrams, and
    # ControlLoopState, the state object that commands a built loop on a real board, in the twin and in simReal.
    ('controlspace', (
        ('controlspace.controlspace_basis', ('ControlDesign', 'ControlNode', 'ControlLoopState', 'ControlPlant',
                                             'ControlRun', 'ControlBinding', 'ControlProgramPart', 'ControlTimingProfile',
                                             'CONTROLSPACE_CLASSES')),
        ('controlspace.controlspace_seed', ('CONTROLSPACE_SEED_PAIRS',)),
    )),
    # robot_mounts (Dustin 2026-12-28): how a mechanical drive unit reaches one axis of a robot arm.
    ('robot_mounts', (
        ('robot_mounts.robot_mounts_basis', ('RoboticJointMount', 'JointMechanicalDriveMount',
                                             'RoboticCableBoxJointMount', 'RoboticSwitchedJointMount',
                                             'RoboticArmState', 'SwitchedJointSleeveMechanism', 'RoboticArmController',
                                             'RoboticToolCoupling', 'RoboticToolHead', 'RoboticToolStation',
                                             'ROBOT_MOUNTS_CLASSES')),
        ('robot_mounts.robot_mounts_seed', ('ROBOT_MOUNTS_SEED_PAIRS',)),
    )),
    # maker_projects (arc prj, Dustin 2026-12-12: a "Project Management" page that assesses a project's viability and
    # what people need to do to make it viable): projects, members, needs, tool acquisition options, assessments.
    ('maker_projects', (
        ('maker_projects.maker_projects_basis', ('MakerProject', 'MakerProjectMember', 'MakerProjectNeed',
                                                 'ToolAcquisitionOption', 'MakerProjectAssessment',
                                                 'MAKER_PROJECTS_CLASSES')),
        ('maker_projects.maker_projects_seed', ('MAKER_PROJECTS_SEED_PAIRS',)),
    )),
    # maker_kits (arc kit, Dustin 2026-12-12: "Maker-Kits in themselves should be something we start implementing as
    # it's own module ... using the various shelving work"): kits and their lines; boxes and bins are shelving rows.
    ('maker_kits', (
        ('maker_kits.maker_kits_basis', ('MakerKit', 'MakerKitLine', 'MakerKitContainerPart',
                                           'MAKER_KITS_CLASSES')),
        ('maker_kits.maker_kits_seed', ('MAKER_KITS_SEED_PAIRS',)),
    )),
    # tolerancing (arc gdt, Dustin 2026-12-15: "splice together a Polari GD&T ... ensure it stays metric oriented"):
    # toleranced sizes, datums, feature control frames, fits, stacks, ISO metric threads; every rule cited to free
    # standards (IS 919, IS 8000, IS 14962).
    ('tolerancing', (
        ('tolerancing.tolerancing_basis', ('TolSource', 'TolSizeTolerance', 'TolDatum', 'TolFeatureControl', 'TolFit',
                                           'TolStack', 'TolProcessCapability', 'TolThreadTolerance', 'TolGeneralTolerance',
                                           'TOLERANCING_CLASSES')),
        ('tolerancing.tolerancing_seed', ('TOLERANCING_SEED_PAIRS',)),
    )),
    # mech_belts / mech_rails (arcs mbl / mrl, Dustin 2026-12-12: "Should we perhaps have something dedicated to belts
    # and pulleys ... look for more broad open standards"): cited reference rows and read-only checks.
    ('mech_belts', (
        ('mech_belts.mech_belts_basis', ('MechBeltReference', 'MECH_BELTS_CLASSES')),
        ('mech_belts.mech_belts_seed', ('MECH_BELTS_SEED_PAIRS',)),
    )),
    ('mech_rails', (
        ('mech_rails.mech_rails_basis', ('MechRailReference', 'MECH_RAILS_CLASSES')),
        ('mech_rails.mech_rails_seed', ('MECH_RAILS_SEED_PAIRS',)),
    )),
    # mech_axis_specs (arc mas, Dustin 2026-12-12: "define abstract schematics of linear rails and pulleys and belts
    # meant to move particular things with particular ranges of forces"): specs, concepts, envelopes, candidate matches.
    ('mech_axis_specs', (
        ('mech_axis_specs.mech_axis_specs_basis', ('MechMotionSpec', 'MechAxisConcept', 'MechConceptElement',
                                                   'MechCandidateMatch', 'MECH_AXIS_SPECS_CLASSES')),
        ('mech_axis_specs.mech_axis_specs_seed', ('MECH_AXIS_SPECS_SEED_PAIRS',)),
    )),
    # model_regimes (arc mrg, Dustin 2026-12-13: "every physical model should have a quantitative domain of
    # applicability"): the physics-model registry and the regime check.
    ('model_regimes', (
        ('model_regimes.model_regimes_basis', ('PhysicsModelApplicability', 'MODEL_REGIMES_CLASSES')),
        ('model_regimes.model_regimes_seed', ('MODEL_REGIMES_SEED_PAIRS',)),
    )),
    # mech_gearbox / mech_encoders (arc mdg, Dustin 2026-12-27: gearbox and encoder work native in Polari, integrated with
    # the gear modules): gearboxes checked and sized, the gear generator; position sensing checked and sized.
    ('mech_gearbox', (
        ('mech_gearbox.mech_gearbox_basis', (
            'MechanicalGearboxDefinition', 'MechanicalGearboxSpace', 'MechanicalGearboxCandidate',
            'MechanicalGearDrawing', 'MechanicalGearToothGenerator', 'MECH_GEARBOX_CLASSES',
        )),
        ('mech_gearbox.mech_gearbox_seed', ('MECH_GEARBOX_SEED_PAIRS',)),
    )),
    ('mech_encoders', (
        ('mech_encoders.mech_encoders_basis', (
            'MechanicalEncoderDefinition', 'MechanicalEncoderSpace', 'MechanicalEncoderCandidate',
            'MechanicalEncoderGenerator',
            'MECH_ENCODERS_CLASSES',
        )),
        ('mech_encoders.mech_encoders_seed', ('MECH_ENCODERS_SEED_PAIRS',)),
    )),
    # mech_fasteners (arc mfn, Dustin 2026-12-30): screws and driver bits linked to a material and a geometry, drawn on request.
    ('mech_fasteners', (
        ('mech_fasteners.mech_fasteners_basis', (
            'MechDriveGeometry', 'MechCutterGeometry', 'MechScrewBuild', 'MechToolBit', 'MechBitShank', 'MechBitHolder',
            'MechFastenerGenerator', 'MechPrintedPlastic', 'MechPrintedScrewRule', 'MechPrintedScrewTest',
            'MechPrintStrategy', 'MechMaterialGrain', 'MechScrewAdvice', 'MechThreadKind', 'MechJointCase', 'MechSlotProfile',
            'MECH_FASTENERS_CLASSES',
        )),
        ('mech_fasteners.mech_fasteners_seed', ('MECH_FASTENERS_SEED_PAIRS',)),
    )),
    # ornament (arc orn, Dustin 2026-12-30): open ornaments with proven origins; engravings of our own parts on request.
    ('ornament', (
        ('ornament.ornament_basis', ('OrnamentLicence', 'OrnamentSource', 'OrnamentTheme', 'OrnamentPattern', 'OrnamentPartDimensions', 'ORNAMENT_CLASSES')),
        ('ornament.ornament_seed', ('ORNAMENT_SEED_PAIRS',)),
    )),
    # mech_pulleys (arc mpl, Dustin 2026-12-28): arm skeletons and pose samples, cord and pulley systems.
    ('mech_pulleys', (
        ('mech_pulleys.mech_pulleys_basis', (
            'MechArmDefinition', 'MechArmSampling', 'MechArmSampleSet', 'MechPulleyRouting', 'MechPulleySystem',
            'MechDriveBayLayout', 'MechDriveBay', 'MechArmVariationAxis', 'MechArmDriveArrangement',
            'MechArmSupplyRule', 'MechArmTask', 'MechArmDrivePlanRule', 'MechArmJointDrive', 'MechArmBuild', 'MechWireKind', 'MechWireFeed', 'MechWireStation',
            'MECH_PULLEYS_CLASSES',
        )),
        ('mech_pulleys.mech_pulleys_seed', ('MECH_PULLEYS_SEED_PAIRS',)),
    )),
    # mech_screw (arc msr, Dustin 2026-12-10, D-msr-1): thread forms / sizes, screw shafts, nuts (plain, anti-backlash,
    # recirculating ball) with their expired-patent mechanisms; read-only screw-axis checks. Requires mech.
    ('mech_screw', (
        ('mech_screw.mech_screw_basis', (
            'MechThreadForm', 'MechThreadSize', 'MechScrewShaft', 'MechScrewNut', 'MechScrewNutMechanism',
            'MechScrewEndFixity', 'MechScrewPartRating', 'MECH_SCREW_CLASSES',
        )),
        ('mech_screw.mech_screw_seed', ('MECH_SCREW_SEED_PAIRS',)),
    )),
    # jig_generation (arc jgn, Dustin 2026-12-10, D-msj-6 / D-plw-14): jigs as math-defined generated designs - families,
    # strategies with hand + machine routes, versioned knob sets; seeded from mech's assembly_jigs. Requires mech.
    ('jig_generation', (
        ('jig_generation.jig_generation_basis', (
            'JigFamily', 'JigStrategy', 'JigKnobSet', 'JigDesign', 'JigVariant', 'JigWorkSupport', 'JigMountInterface',
            'JIG_GENERATION_CLASSES',
        )),
        ('jig_generation.jig_generation_seed', ('JIG_GENERATION_SEED_PAIRS',)),
    )),
    # plant_composites (arc bpc, Dustin 2026-12-10/11, D-bpc-1..8): binderless plant-fibre boards - feedstocks (rice
    # excluded, D-bpc-7), published results, process limits (D-bpc-4/8), byproducts, levels, layups, press runs; test
    # methods seeded as material_standards rows. Requires material_standards.
    ('plant_composites', (
        ('plant_composites.plant_composites_basis', (
            'PlantCompositeFeedstock', 'PlantCompositeBenchmark', 'PlantCompositeProcessLimit',
            'PlantCompositeByproduct', 'PlantCompositeLevel', 'PlantCompositeLayup', 'PlantCompositePly',
            'PlantCompositePressRun', 'PlantCompositeInterface', 'PLANT_COMPOSITES_CLASSES',
        )),
        ('plant_composites.plant_composites_seed', ('PLANT_COMPOSITES_SEED_PAIRS',)),
    )),
    # laminate_mechanics (arc lmc, Dustin 2026-12-11: "wrapping the objects as tree objects so we can make them into
    # reference objects"): composipy's core objects as rows - ply materials, laminates, plates, load cases; read-only
    # A / B / D, buckling and maximum-stress analyses. Engine: composipy (MIT).
    ('laminate_mechanics', (
        ('laminate_mechanics.laminate_mechanics_basis', (
            'LaminateOrthotropicMaterial', 'LaminateIsotropicMaterial', 'LaminateProperty', 'LaminatePlateStructure',
            'LaminateStrengthCase', 'LAMINATE_MECHANICS_CLASSES',
        )),
        ('laminate_mechanics.laminate_mechanics_seed', ('LAMINATE_MECHANICS_SEED_PAIRS',)),
    )),
    # experiment_optimization (arc exo, Dustin 2026-12-11: BayBE as an "optional local-only engine"): campaigns,
    # parameters, targets and measurements as rows; campaign check (no engine) and recommend (BayBE when installed).
    ('experiment_optimization', (
        ('experiment_optimization.experiment_optimization_basis', (
            'ExperimentCampaign', 'ExperimentParameter', 'ExperimentTarget', 'ExperimentMeasurement',
            'ExperimentCandidate', 'EXPERIMENT_OPTIMIZATION_CLASSES',
        )),
        ('experiment_optimization.experiment_optimization_seed', ('EXPERIMENT_OPTIMIZATION_SEED_PAIRS',)),
    )),
    # shelving (Dustin 2026-11-29: "make a module for shelving specifically that stores that data"): kept results
    # of mech's cubby / shelf-unit generators and checks. Requires mech; refers to it by name only.
    ('shelving', (
        ('shelving.shelving_basis', (
            'ShelvingCostResult', 'ShelvingDesign', 'ShelvingInterior', 'ShelvingLoadCheck', 'ShelvingOptionResult', 'ShelvingOptionStudy', 'ShelvingStowageResult',
        )),
        ('shelving.shelving_seed', ('SHELVING_SEED_PAIRS', 'SEED_SHELVING_ANALYSES', 'SEED_SHELVING_SOLUTIONS')),
        # Gridfinity in the shelf spaces: the grid per space and the bins placed (shelving-gridfinity-record)
        ('shelving.objects.shelving.ShelvingGridLayout', ('ShelvingGridLayout',)),
        ('shelving.objects.shelving.ShelvingBinPlacement', ('ShelvingBinPlacement',)),
        ('shelving.shelving_gridfinity_seed', ('SEED_SHELVING_GRIDFINITY_ANALYSES',
                                               'SEED_SHELVING_GRIDFINITY_SOLUTIONS')),
        # reusable scenarios: a requirement row + the ordered support-option search (shelving-design-for-scenario)
        ('shelving.objects.shelving.ShelvingScenario', ('ShelvingScenario',)),
        ('shelving.shelving_scenario_seed', ('SEED_SHELVING_SCENARIO_ANALYSES', 'SEED_SHELVING_SCENARIO_SOLUTIONS')),
        # printed stand-ins for plywood, extrusion and formed steel, and the real partners they owe
        ('shelving.objects.shelving.ShelvingEmulation', ('ShelvingEmulation',)),
        ('shelving.objects.shelving.ShelvingDrawerContents', ('ShelvingDrawerContents',)),
        ('shelving.shelving_emulation_seed', ('SEED_SHELVING_EMULATIONS',)),
        # Structural Shelving: case studies of small shelves in many materials, their test pieces and search ranges
        ('shelving.objects.shelving.StructuralCaseStudy', ('StructuralCaseStudy',)),
        ('shelving.objects.shelving.StructuralSample', ('StructuralSample',)),
        ('shelving.objects.shelving.StructuralParameterRange', ('StructuralParameterRange',)),
        ('shelving.objects.shelving.StructuralSourceStudy', ('StructuralSourceStudy',)),
        ('shelving.objects.shelving.StructuralSizePoint', ('StructuralSizePoint',)),
    )),
    ('climate', (
        ('climate.climate_basis', (
            'AtmosphericObservation', 'AtmosphericSeriesDefinition',
            'AmbientSettingProfile', 'AtmosphericTrendFit',
            'BiomarkerCycleObservation', 'CO2HealthThreshold',
            'CarbonSinkSeries', 'ExposureProjection',
            'HealthSymptomDefinition', 'HumanEraDefinition',
            'IndoorSpaceProfile', 'ObservedLevelReference',
            'SymptomOnsetClaim', 'PopulationBiomarkerSeries',
            'SourceCoverageSpan',
        )),
        ('climate.co2_thresholds_seed', (
            'SEED_CO2_THRESHOLDS',
        )),
        ('climate.co2_indoor_seed', (
            'SEED_INDOOR_SPACES',
        )),
        ('climate.climate_history_seed', (
            'SEED_HUMAN_ERAS',
        )),
        ('climate.climate_series_seed', (
            'SEED_CLIMATE_SERIES',
        )),
        ('climate.sim_binding_basis', (
            'AtmosphereSeriesBinding', 'SEED_ATMOSPHERE_BINDINGS',
        )),
        ('climate.climate_compress_basis', (
            'SeriesCompressionRecord',
        )),
    )),
    ('odooconnect', (
        ('odooconnect.odoo_basis', (
            'OdooInstanceConfig',
        )),
        ('odooconnect.odoo_bindings_basis', (
            'OdooModelBinding', 'OdooSyncReceipt', 'SEED_ODOO_BINDINGS',
        )),
        ('odooconnect.odoo_scenarios_basis', (
            'BusinessScenarioDefinition', 'SEED_BUSINESS_SCENARIOS',
        )),
        ('odooconnect.odoo_seed', (
            'SEED_ODOO_INSTANCES',
        )),
    )),
    ('waxsupply', (
        ('waxsupply.wax_basis', (
            'WaxSourceDefinition',
        )),
        ('waxsupply.wax_seed', (
            'SEED_WAX_SOURCES',
        )),
    )),
    ('casting', (
        ('casting.casting_basis', (
            'CastingMaterialThermalProfile', 'MasterFeedstockDefinition',
            'MoldDefinition',
        )),
        ('casting.fill_sim_basis', (
            'MoldFillSimState',
        )),
        ('casting.interventions_basis', (
            'FillInterventionDefinition',
        )),
        ('casting.demold_basis', (
            'DemoldPlanDefinition',
        )),
        ('casting.coatings_basis', (
            'CastingRunRecord', 'MoldCoatingDefinition',
        )),
        ('casting.nesting_wizard_basis', (
            'NestingPlanDefinition',
        )),
        ('casting.sim_seed', (
            'SEED_CASTING_PAGE_DISPLAYS',
        )),
        ('casting.chain_basis', (
            'CastingStageDefinition', 'MoldNestingChain',
        )),
        ('casting.sprue_basis', (
            'SprueSetInstance', 'SprueStrategyDefinition',
        )),
        ('casting.casting_seed', (
            'SEED_CASTING_MODULES', 'seed_casting',
        )),
    )),
    ('supplychain', (
        ('supplychain.chain_basis', (
            'SupplyChainDefinition', 'SupplyFlow', 'SupplyNode',
        )),
        ('supplychain.chain_seed', (
            'SEED_SUPPLY_CHAINS', 'SEED_SUPPLY_FLOWS', 'SEED_SUPPLY_NODES',
        )),
        # w-1/w-2: the economic loop, first wheel and round 3, with its read-only analyses
        ('supplychain.loop_seed', ('SUPPLYCHAIN_SEED_PAIRS',)),
        ('supplychain.sourcing_basis', (
            'PriceCitation', 'ProductFormula', 'ProductInputRequirement',
            'SourcePreferencePolicy', 'SupplySourceProfile',
        )),
        ('supplychain.sourcing_seed', (
            'SEED_PRICE_CITATIONS', 'SEED_PRODUCT_FORMULAS',
            'SEED_PRODUCT_REQUIREMENTS', 'SEED_SOURCE_POLICIES',
            'SEED_SUPPLY_SOURCES',
        )),
    )),
    ('polariapps', (
        ('polariapps.apps_basis', (
            'AppDeploymentPlan', 'PolariAppDefinition',
        )),
        ('polariapps.apps_seed', (
            'SEED_POLARI_APPS',
        )),
        ('polariapps.apps_permissions_basis', (
            'AppPermissionProfile', 'SEED_PERMISSION_PROFILES',
        )),
        ('polariapps.apps_roles_basis', (
            'RoleAppBinding', 'UserAppPreference',
        )),
        # ct-8 (design §6): security decisions per app × version.
        ('polariapps.apps_security_basis', (
            'SecurityDecision',
        )),
        ('polariapps.apps_page', (
            'SEED_APPS_PAGE_DISPLAYS',
        )),
    )),
    ('appstore', (
        ('appstore.appstore_basis', (
            'AppShellDefinition', 'ShellArtifact', 'ShellEnrollment',
            'ShellInstallation', 'AppEdgeBehavior',
        )),
        ('appstore.appstore_seed', (
            'SEED_APP_SHELLS', 'SEED_AI_TOOLS', 'SEED_EDGE_BEHAVIORS',
        )),
        ('appstore.appstore_page', (
            'SEED_APPSTORE_PAGE_DISPLAYS',
        )),
        ('appstore.appstore_ai_basis', (
            'AiToolDefinition',
        )),
        ('appstore.appstore_hosting_basis', (
            'RemoteHostingOption', 'SEED_REMOTE_HOSTING',
        )),
        ('appstore.appstore_forks_basis', (
            'ForkPin', 'SEED_FORK_PINS',
        )),
    )),
    ('islemesh', (
        ('islemesh.islemesh_basis', (
            'IsleApp', 'IsleAppService', 'IsleCatalogEntry', 'IsleDevice',
            'IsleEngine', 'IsleIngestReceipt', 'IsleNetworkLink', 'IsleProtocolPermit',
            'IsleStorageDrive', 'IsleStoragePartition',
            'IsleStoragePlacementView', 'IsleStorageReceipt', 'IsleStorageVolume', 'IsleStorageWitness',
            'IsleUplink', 'MeshAppRealization',
        )),
        ('islemesh.islemesh_catalog', (
            'SEED_CATALOG',
        )),
        ('islemesh.islemesh_page', (
            'SEED_ISLEMESH_PAGE_DISPLAYS',
        )),
    )),
    ('techtree', (
        ('techtree.techtree_basis', (
            'TechDependencyEdge', 'TechNode', 'TechSegment',
            'TechSegmentAssignment', 'TechTreeDefinition',
        )),
        ('techtree.techtree_content_basis', (
            'BusinessModelDefinition', 'BusinessOutcome',
            'PolicyDefinition', 'RealArtifact',
        )),
        ('techtree.techtree_seed', (
            'SEED_BUSINESS_MODELS', 'SEED_OSEB_POLARI_MODULES',
            'SEED_POLICY_DEFINITIONS', 'SEED_REAL_ARTIFACTS',
            'SEED_TECH_NODES', 'SEED_TECH_SEGMENT_ASSIGNMENTS',
            'SEED_TECH_TREE_DEFINITIONS',
        )),
    )),
    # osc-0..8 (OSCILLOSCOPE_PLAN): instrument models, endpoints, channels, captures - scaffolded as a manifest-admitted project and never threaded
    # here, so a normal boot never brought it up (the workbench's Instruments step had no doors); threaded like every built-in module 2026-10-29
    ('instruments', (
        ('instruments.instruments_basis', ('Instrument', 'InstrumentEndpoint', 'ScopeChannel', 'WaveformCapture', 'InstrumentAccuracy')),
        ('instruments.instruments_seed', ('INSTRUMENTS_SEED_PAIRS',)),
        ('instruments.instruments_page', ('SEED_INSTRUMENTS_PAGE_DISPLAYS', 'SEED_INSTRUMENTS_GRAPHS')),
    )),
    ('testing', (
        ('testing.capability_basis', (
            'CapabilityCheck', 'CheckRun',
        )),
        ('testing.testing_seed', (
            'SEED_CAPABILITY_CHECKS',
        )),
        ('testing.coverage_basis', (
            'StandardComputerBudget', 'AppHierarchyNode', 'ModuleCoverage',
            'AppBenchmark', 'TestCoveragePlan', 'SEED_STANDARD_COMPUTER_BUDGETS',
        )),
        ('testing.coverage_page', (
            'SEED_TESTING_COVERAGE_PAGE_DISPLAYS',
        )),
    )),
    ('grpcbridge', (
        ('grpcbridge.contract_basis', (
            'GrpcExposure', 'ProtoContractVersion',
        )),
        ('grpcbridge.java_bridge_basis', (
            'HardwareBridgeDefinition',
        )),
        ('grpcbridge.hwsim_basis', (
            'SimRigState', 'SEED_SIM_RIGS',
        )),
        ('grpcbridge.mapping_basis', (
            'HardwareInterfaceBinding', 'EnumMapping', 'WireContract',
            'SEED_ENUM_MAPPINGS', 'SEED_HARDWARE_BINDINGS',
        )),
        ('grpcbridge.hosted_basis', (
            'HostedBridge',   # sim-2: a generated bridge hosted beside a twin session (observed, never seeded)
        )),
        ('grpcbridge.bridges_basis', (
            'BridgePath', 'PolariBridgeInstance',   # hsp-3a: where a bridge is (hop chain) + the bridge as a row (hardware id + Polari node)
            'SEED_BRIDGE_PATHS', 'SEED_POLARI_BRIDGES',
        )),
    )),
    ('hwfpga', (
        ('hwfpga.fpga_basis', (
            'FpgaRegisterState', 'RegisterDefinition',
            'RegisterMapDefinition', 'SEED_FPGA_STATES',
            'SEED_REGISTER_MAPS', 'SEED_REGISTERS',
        )),
        ('hwfpga.led_basis', (
            'LedMatrix4x4State', 'SEED_LED_MATRICES',
        )),
    )),
    ('electrodevice', (
        ('electrodevice.device_basis', (
            'CircuitRunResult', 'ElectronicDeviceDefinition',
            'SpiceModelCard', 'SEED_DEVICES',
        )),
        ('electrodevice.semiconductor_basis', (
            'SemiconductorProfile', 'SEED_SEMICONDUCTOR_PROFILES',
        )),
        ('electrodevice.device_validator_basis', (
            'DeviceValidationReport',
        )),
        ('electrodevice.photo_basis', (
            'PhotoAbsorberDefinition', 'SolarLayerDefinition',
            'SolarStackDefinition', 'SEED_PHOTO_ABSORBERS',
            'SEED_SOLAR_LAYERS', 'SEED_SOLAR_STACKS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_basis', (
            'AlignedCNTFETDevice', 'AlignedCNTFETGeometry',
            'CNTCalibrationAnchor', 'CNTContact', 'CNTFETParameterRow',
            'CNTFETSimResult', 'CNTMaterialState', 'CNTParasitics',
            'CNTTransportModel', 'GateStack', 'SEED_CNT_CONTACTS',
            'SEED_CNT_DEVICES', 'SEED_CNT_GEOMETRIES',
            'SEED_CNT_MATERIALS', 'SEED_CNT_PARASITICS',
            'SEED_CNT_TRANSPORT', 'SEED_GATE_STACKS',
        )),
        ('cntfet.cnt_calibration_seed', (
            'SEED_CALIBRATION_ANCHORS',
        )),
        ('cntfet.cnt_reference_papers_seed', (
            'SEED_REFERENCE_ANCHORS',
        )),
        ('cntfet.cnt_page', (
            'SEED_CNTFET_PAGE_DISPLAYS',
        )),
        ('cntfet.cnt_process_basis', (
            'CNTAlignmentProcess', 'CNTFETMonteCarloRun',
            'CNTPlacementProcess', 'CNTPurificationProcess',
            'ContactFormationProcess', 'GateStackProcess',
            'LithographyProcess', 'SEED_ALIGNMENT_PROCESSES',
            'SEED_CONTACT_PROCESSES', 'SEED_GATESTACK_PROCESSES',
            'SEED_LITHOGRAPHY_PROCESSES', 'SEED_PLACEMENT_PROCESSES',
            'SEED_PURIFICATION_PROCESSES',
        )),
        ('cntfet.cnt_characterization_basis', (
            'CellCharacterizationRun',
        )),
        ('cntfet.cnt_cell_library_basis', (
            'CNTCellDefinition', 'SEED_CNT_CELLS',
        )),
        ('cntfet.cnt_figures_seed', (
            'SEED_CNTFET_FIGURE_GRAPHS',
        )),
        ('cntfet.cnt_device_viz_seed', (
            'SEED_CNT_DEVICE_GRAPHS',
        )),
        ('cntfet.cnt_states_basis', (
            'FETOperatingState', 'SEED_FET_STATES',
        )),
        ('cntfet.cnt_scoring_seed', (
            'SEED_FET_SCORE_CONCEPTS', 'SEED_FET_SCORE_TERMS',
            'seed_subjects_and_values as _fet_score_subjects',
        )),
        ('cntfet.cnt_cell_scoring_seed', (
            'SEED_CELL_SCORE_CONCEPTS', 'SEED_CELL_SCORE_TERMS',
            'seed_cell_subjects as _cell_score_subjects',
        )),
        ('cntfet.custom.cnt_compare', (
            'score_pages as _cnt_score_pages',
        )),
        ('cntfet.cnt_cell_page', (
            'CellFETConfiguration', 'SEED_CELL_PAGES', 'seed_cell_configs',
        )),
        ('cntfet.cnt_block_page', (
            'BlockFETConfiguration', 'SEED_BLOCK_PAGES',
            'seed_block_configs',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_regimes_basis', (
            'FETRegime', 'SEED_FET_REGIMES',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_characteristics_basis', (
            'FETCharacteristic', 'SEED_FET_CHARACTERISTICS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_transport_basis', (
            'ScatteringMechanism', 'TransportRegime',
            'SEED_SCATTERING_MECHANISMS', 'SEED_TRANSPORT_REGIMES',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_fields_basis', (
            'FETFieldBand', 'FETFieldSample', 'SEED_FET_FIELD_BANDS',
            'SEED_FET_FIELD_MATERIALS_3D',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_scene_seed', (
            'SEED_CNT_DEVICE_SCENES', 'SEED_FET_FIELD_BINDINGS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_device_viz_seed', (
            'extra_graph_seeds as _cnt_fv_graphs',
            'SEED_CNT_DEVICE_GRAPHS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_taxonomy_basis', (
            'ComplementaryPair', 'FETOptimizationClass', 'FETShapeType',
            'SEED_COMPLEMENTARY_PAIRS', 'SEED_FET_OPTIMIZATION_CLASSES',
            'SEED_FET_SHAPE_TYPES', 'SEED_SIGNAL_SCORE_CONCEPTS',
            'SEED_SIGNAL_SCORE_TERMS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_power_basis', (
            'PowerBudget', 'SEED_POWER_BUDGETS', 'SEED_POWER_SCORE_TERMS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_targets_basis', (
            'DesignTarget', 'FETTargetMapping', 'SEED_DESIGN_TARGETS',
            'SEED_FET_TARGET_MAPPINGS', 'SEED_TARGET_POWER_BUDGETS',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_ip_basis', (
            'SEED_TECHNOLOGY_IP', 'TechnologyIPRecord',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_evidence_basis', (
            'EvidenceItem', 'SEED_EVIDENCE',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_open_library_page', (
            'OpenCellLibrary', 'SEED_OPEN_LIBRARIES',
            'SEED_OPEN_LIBRARY_PAGES',
        )),
    )),
    ('cntfet', (
        ('cntfet.cnt_blocks_page', (
            'FunctionalBlock', 'SEED_FUNCTIONAL_BLOCKS',
            'SEED_BLOCK_PAGES',
        )),
    )),
    ('microchip', (
        ('microchip.chip_basis', (
            'DesignLevelDefinition', 'MicrochipDesignNode',
            'SEED_DESIGN_LEVELS', 'SEED_DESIGN_NODES',
        )),
        ('microchip.chip_page', (
            'SEED_MICROCHIP_PAGE_DISPLAYS',
        )),
        ('microchip.chip_families_basis', (
            'DeviceFamilyDefinition', 'SEED_DEVICE_FAMILIES',
        )),
    )),
    ('computerparts', (
        ('computerparts.parts_basis', (
            'ComputerBuildDefinition', 'ComputerPartDefinition',
        )),
        ('computerparts.parts_seed', (
            'SEED_COMPUTER_BUILDS', 'SEED_COMPUTER_PARTS',
        )),
    )),
    ('computers', (
        ('computers.computers_basis', (
            'ComputerAssemblyDefinition', 'ComputerPartClassDefinition',
            'ComputerProfileDefinition',
        )),
        ('computers.computers_page', (
            'SEED_COMPUTERS_PAGE_DISPLAYS',
        )),
        ('computers.computers_ports_basis', (
            'InterconnectDefinition',
        )),
    )),
    ('aquaponics', (
        ('aquaponics.aquaponics_page', (
            'SEED_AQUAPONICS_PAGE_DISPLAYS',
        )),
    )),
    ('mqttbridge', (
        ('mqttbridge.mqtt_basis', (
            'MqttBrokerDefinition', 'MqttMessageRecord',
            'MqttTopicBinding', 'SEED_MQTT_BINDINGS', 'SEED_MQTT_BROKERS',
        )),
    )),
    ('collab', (
        ('collab.collab_basis', (
            'CollaborationSession', 'MeetingRecord',
        )),
        ('collab.avatar_basis', (
            'AvatarDefinition', 'SEED_AVATARS',
        )),
    )),
    ('reticulum', (
        ('reticulum.reticulum_basis', (
            'ReticulumIdentity', 'ReticulumDestination',
            'ReticulumInterface', 'TransportBinding', 'LinkMeasurement',
            'AirtimeBudget', 'SEED_RNS_INTERFACES',
        )),
        ('reticulum.arch_basis', (
            'ArchipelagoNode', 'ArchipelagoTrust',
        )),
        ('reticulum.reticulum_page', (
            'SEED_RETICULUM_PAGE_DISPLAYS',
        )),
        ('reticulum.replication_basis', (
            'WatchedObject', 'ObjectStateVersion', 'StateConflict',
        )),
        ('reticulum.operator_basis', (
            'OperatorLicense', 'DeviceLink',
        )),
        ('reticulum.device_catalog_basis', (
            'DeviceModel', 'SEED_DEVICE_MODELS',
        )),
        ('reticulum.meshapp_basis', (
            'AppArchExposure', 'MeshAppRelay', 'MeshConsumer',
            'KitProfile', 'SEED_KIT_PROFILES',
        )),
        ('reticulum.datarule_basis', (
            'AppDataRule', 'QuarantinedSubmission',
        )),
        ('reticulum.discovery_basis', (
            'PeerSighting',
        )),
        ('reticulum.meshsim_basis', (
            'MeshSimScenario', 'MeshSimNode', 'MeshSimResult',
        )),
    )),
    ('vpn', (
        ('vpn', (
            'VPN_CLASSES', 'VPN_SEED_PAIRS', 'SEED_VPN_CATALOG',
            'SEED_VPN_PAGE_DISPLAYS', 'SEED_VPN_HARDWARE_APPS',
        )),
    )),
    ('hardwareapps', (
        ('hardwareapps.hardwareapps_basis', (
            'HardwareAppDefinition', 'HardwareAppState', 'BridgingCapability', 'SEED_BRIDGING_CAPABILITIES', 'HARDWAREAPPS_SEED_PAIRS',
        )),
        ('hardwareapps.hardwareapps_page', (
            'SEED_HARDWAREAPPS_PAGE_DISPLAYS',
        )),
    )),
    ('isle_relay', (
        ('isle_relay.isle_relay_basis', (
            'RelayNodeDefinition', 'RelayNodeState', 'ISLE_RELAY_SEED_PAIRS',
            'SEED_RELAY_HARDWARE_APPS', 'SEED_RELAY_CATALOG',
        )),
        ('isle_relay.isle_relay_page', (
            'SEED_ISLE_RELAY_PAGE_DISPLAYS',
        )),
    )),
    ('isle_guestnet', (
        ('isle_guestnet.isle_guestnet_basis', (
            'GuestNetworkDefinition', 'GuestNetworkExposure', 'GuestNetworkState', 'ISLE_GUESTNET_SEED_PAIRS',
            'SEED_GUESTNET_HARDWARE_APPS', 'SEED_GUESTNET_CATALOG',
        )),
        ('isle_guestnet.isle_guestnet_page', (
            'SEED_ISLE_GUESTNET_PAGE_DISPLAYS',
        )),
    )),
    ('hwmap', (
        ('hwmap.hwmap_basis', (
            'HardwareMapSnapshot', 'HardwarePort', 'HardwareSlot', 'PassthroughCandidate', 'HWMAP_SEED_PAIRS',
        )),
        ('hwmap.hwmap_page', (
            'SEED_HWMAP_PAGE_DISPLAYS',
        )),
    )),
    ('voron', (
        ('voron.voron_basis', (
            'PrinterDefinition', 'PrinterBoard', 'PrinterState', 'VORON_SEED_PAIRS',
            'SEED_VORON_HARDWARE_APPS', 'SEED_VORON_CATALOG',
        )),
        ('voron.voron_page', (
            'SEED_VORON_PAGE_DISPLAYS',
        )),
    )),
    ('suiteapps', (
        ('suiteapps.suiteapps_basis', (
            'SuiteAppDefinition', 'SuitePart', 'SuiteContract', 'SuitePlacement', 'SUITEAPPS_SEED_PAIRS', 'SEED_SUITE_CATALOG',
        )),
        ('suiteapps.suiteapps_page', (
            'SEED_SUITEAPPS_PAGE_DISPLAYS',
        )),
    )),
    ('printing_suite', (
        ('printing_suite.printing_suite_basis', (
            'MaterialLot', 'PrintProfile', 'SliceJob', 'GcodeArtifact', 'PrintJob', 'PrintOutcome',
            'ProductionRun', 'RunStepRecord', 'FabMachine', 'PrintPartOutcome', 'PrintPartTime', 'PrinterPower', 'PrintPlanKnobs',
            'PRINTING_SUITE_SEED_PAIRS', 'SEED_PRINTING_SUITES', 'SEED_PRINTING_PARTS', 'SEED_PRINTING_CONTRACTS',
        )),
        ('printing_suite.printing_suite_page', (
            'SEED_PRINTING_SUITE_PAGE_DISPLAYS',
        )),
    )),
    ('kirimoto', (
        ('kirimoto.kirimoto_basis', (
            'SlicerInstance', 'SlicerProfile', 'KIRIMOTO_SEED_PAIRS', 'SEED_KIRIMOTO_CATALOG',
        )),
        ('kirimoto.kirimoto_page', (
            'SEED_KIRIMOTO_PAGE_DISPLAYS',
        )),
    )),
    ('terms', (
        ('terms.terms_basis', (
            'TermsDocument', 'TermsAcceptance', 'TERMS_CLASSES',
        )),
        ('terms.terms_seed', (
            'TERMS_SEED_PAIRS',
        )),
        ('terms.terms_page', (
            'SEED_TERMS_PAGE_DISPLAYS',
        )),
    )),
    ('security', (
        # sec-i-0/1: the taxonomy, the systems per scenario with provenance, the three security topology views
        ('security.security_basis', (
            'SecurityDomain', 'SecurityArea', 'SecurityScenario', 'SecurityControl',
            'SecurityTopologyNode', 'SecurityTopologyEdge', 'SecurityThreat', 'SecurityProposal',
            'MacProfile', 'DacPolicy', 'PermissionGroup', 'HardwareTrial', 'ProxyConfig', 'ProxySnippet', 'ServiceIdentity', 'FirewallRuleSet',
            'TrustChannel', 'AuthzRule', 'ContentPolicy', 'ContentPolicyViolation', 'SecurityEvent', 'PermissionObservation', 'ObservationSession', 'UsageObservation', 'RolePrototype', 'OwnedClassPolicy', 'OwnerGrant', 'TraceTarget', 'CausalEdge', 'OutboundPolicy', 'InboundPolicy', 'BrowserPolicy', 'AppSecurityRecord', 'SecurityAuditRun', 'SshCapability', 'DeviceInventory', 'SshPermissionLevel', 'SECURITY_CLASSES',
        )),
        ('security.security_seed', (
            'SECURITY_SEED_PAIRS',
        )),
        ('security.security_page', (
            'SEED_SECURITY_PAGE_DISPLAYS',
        )),
    )),
    ('cicd', (
        # ci-8: the pipeline's settings as rows (Polari is the source of truth, device.env the fallback)
        # and its runs / isle-test results / releases mirrored in through one posting-only credential.
        # ci-11a's PipelineSetupStep and ci-12's TestVerdict were missing from this tuple: the classes
        # existed, their pages existed, and the server never imported them — so no row of either could
        # ever be typed, persisted or restored. Fixed here with ci-12 rather than left as a silent hole.
        ('cicd.cicd_basis', ('PipelineDevice', 'PipelineStage', 'PipelineRoute', 'PipelineSecretPresence',
                             'PipelineRun', 'IsleTestResult', 'ReleaseRecord', 'PipelineSetupStep',
                             'TestVerdict', 'DeployTarget', 'DeployRecord', 'CICD_CLASSES')),
        ('cicd.cicd_seed', ('CICD_SEED_PAIRS',)),
        ('cicd.cicd_page', ('SEED_CICD_PAGE_DISPLAYS',)),
    )),
    # tt-0 (COMPUTE_LOD_TENSOR_PLAN): tensors by reference, tensor trees, the compute ladder
    ('tensormath', (
        ('tensormath.tensormath_basis', ('Tensor', 'TensorDimension', 'TensorMathExpression', 'TensorOperator',
                                         'ComputeImplementation', 'TensorDecomposition', 'FEMFieldState', 'TENSORMATH_CLASSES')),
        ('tensormath.tensormath_seed', ('TENSORMATH_SEED_PAIRS',)),
        ('tensormath.tensormath_page', ('SEED_TENSORMATH_PAGE_DISPLAYS',)),
    )),
    # pf-0 (plan §I): proofs as rows — claims, runs, inference rules, obligations
    ('mathproofs', (
        ('mathproofs.mathproofs_basis', ('MathClaim', 'ProofRun', 'InferenceRule', 'ProofObligation', 'ProofMethodReference', 'MATHPROOFS_CLASSES')),
        ('mathproofs.mathproofs_seed', ('MATHPROOFS_SEED_PAIRS',)),
        ('mathproofs.mathproofs_page', ('SEED_MATHPROOFS_PAGE_DISPLAYS',)),
    )),
    ('tensortree', (
        ('tensortree.tensortree_basis', ('TensorTreeDefinition', 'TensorNode', 'UnresolvedTensorSpace', 'LocalizedDimension',
                                         'TensorMapping', 'TensorSelection', 'TensorDiscoveryPolicy', 'TENSORTREE_CLASSES')),
        ('tensortree.tensortree_seed', ('TENSORTREE_SEED_PAIRS',)),
        ('tensortree.tensortree_page', ('SEED_TENSORTREE_PAGE_DISPLAYS',)),
    )),
    ('computelod', (
        ('computelod.computelod_basis', ('ComputeLOD', 'ComputeKind', 'ComputeMapping', 'CharacterizationMapping',
                                         'CompilerArtifact', 'COMPUTELOD_CLASSES')),
        ('computelod.computelod_seed', ('COMPUTELOD_SEED_PAIRS',)),
        ('computelod.computelod_page', ('SEED_COMPUTELOD_PAGE_DISPLAYS',)),
    )),
    # brd-0 (BOARD_PROGRAMMING_PLAN): boards programmed over USB — every register device as a row, its road, adapters, programmer kinds
    ('board', (
        ('board.board_basis', ('BoardDefinition', 'BoardInstance', 'FirmwareBuild', 'ProgrammerKind', 'AdapterDefinition',
                               'DatasheetFact', 'BoardSimCost', 'Road', 'FirmwareVariant', 'InstallPlan', 'InstallRecord',
                               'UnoAnalogState', 'SocDefinition', 'SocPin', 'BoardHardware', 'BoardNet', 'Connector', 'ConnectorPin',
                               'BoardPin', 'RuntimeProfile', 'BoardConflict', 'BoardView', 'TargetCompatibilityRule', 'KitPart',
                               'ChipLadderEntry', 'Bench',   # chp-0 + bench-0 (BreadboardModel merged into electrodevice BoardModel, D-bob-3) (were never named here: their seeds silently skipped - fixed 2026-10-29)
                               'Peripheral', 'PeripheralSignal', 'PinFunction', 'SignalRoute', 'Register', 'RegisterField', 'RegisterSetting',
                               'RegisterFieldSetting', 'RegisterAccessKind', 'BlockBehaviour', 'SimulatedChip', 'SimOverlay', 'BoardPinNet', 'AddressSpace', 'RegisterAddressMapping', 'RegisterBlock', 'MemoryRegion',
                               'ButtonClockState', 'ButtonClockEvent', 'LightState', 'LightStateV2', 'LightCommand', 'Datasheet',
                               'PackageDefinition', 'PackageContact', 'UsbInterfaceDefinition', 'BoardComponent', 'ElectricalCharacteristic', 'PinGroupBudget',
                               'PinLifecycleConstraint',   # fgm-2: the UNO hardware truth (seven)
                               'EnclosureKind', 'HardwareEnclosure', 'EnclosureContact',   # hsp-0: enclosures + exposure maps (three)
                               'HardwareSolution', 'SystemLink', 'SignalPath',   # hsp-1: hardware system, links, signal paths (three)
                               'ConfigurationEvent',   # pv-4: real-world configuration changes (observed, never seeded)
                               'BenchInteraction',   # sim-3: a person's actions on the sim bench (observed, never seeded)
                               'TwinSession',   # sim-1: twin sessions - a running simulated board with a live control port (observed, never seeded)
                               'SimInstallConfirmation',   # ins-1: a person's tick that the simulated board does what the firmware says (never seeded)
                               'FirmwareStateObject', 'FirmwareStateField', 'BoardFoothold', 'BenchConnection', 'PartBoard', 'EsdProtectionArea', 'ProtectionPart', 'BenchSolution', 'BenchConditions', 'ClockSource', 'ClockPeer', 'HardwareSystem', 'ThermalSystem', 'ThermalMitigation', 'ThermalSolution', 'BenchSystem',   # fst-0: a firmware's state objects + fields, derived on read (never seeded)
                               'BOARD_CLASSES')),   # brd-bo: + THE BOARD OBJECT's ten; fs-2a: + TargetCompatibilityRule; fs-2d: + KitPart; ucd-0a: + the
                               # hardware chain's nine; ucd-0b2a: + address space as rows (four); ucd-0e1: + the button-clock wire classes (two);
                               # ucd-doc: + Datasheet
        ('board.board_seed', ('BOARD_SEED_PAIRS',)),
        ('board.board_page', ('SEED_BOARD_PAGE_DISPLAYS',)),
    )),
    # pcb-0 (PCB_FROM_SCRATCH_PLAN): KiCad as the relay engine — rows for parts/symbols/footprints/schematics/boards,
    # DKRed's fab rules cited, ingest + the schematic writer, kicad-cli ERC/DRC/exports through the engines ladder
    ('pcb', (
        # aliased (Pcb-prefixed): Part/Symbol/Schematic/Placement/Route/… are common names across this one giant
        # namespace (defClassList in polariServer.py) — the alias is what gets registered there, never the bare name
        ('pcb.pcb_basis', ('Part as PcbPart', 'Symbol as PcbSymbol', 'Footprint as PcbFootprint', 'LandPattern as PcbLandPattern',
                           'Schematic as PcbSchematic', 'SchematicSheet as PcbSchematicSheet', 'PcbBoard', 'Placement as PcbPlacement',
                           'Route as PcbRoute', 'DrcResult as PcbDrcResult', 'FabricationExport as PcbFabricationExport',
                           'FabRuleSet as PcbFabRuleSet', 'FabRule as PcbFabRule', 'KiCadArtifact as PcbKiCadArtifact',
                           'KiCadCoverage as PcbKiCadCoverage', 'SchematicSymbol as PcbSchematicSymbol',
                           'SchematicNet as PcbSchematicNet', 'NetEndpoint as PcbNetEndpoint',
                           'PcbPad', 'NetGeometry as PcbNetGeometry', 'PcbZone', 'PcbNetClass', 'PcbDesignRule', 'PcbLayerGraphics', 'SpiceRun', 'SpiceVector', 'PartPowerInput', 'PartThermalModel', 'PartTemperatureBehaviour', 'PartTemperatureCurve', 'PCB_CLASSES')),
        ('pcb.pcb_seed', ('PCB_SEED_PAIRS',)),
        ('pcb.pcb_page', ('SEED_PCB_PAGE_DISPLAYS',)),
    )),
    # sc-0 (FIRMWARE_SCENARIO_PLAN): firmware fault kinds as objects, techniques + their costs, scenarios forced on the UNO twin
    ('firmwarefaults', (
        ('firmwarefaults.firmwarefaults_basis', ('FirmwareFault', 'TornReadFault', 'DoubleGiveFault', 'LostWakeupFault', 'PriorityInversionFault', 'DeadlockFault', 'LivelockFault', 'StarvationFault', 'UartBitErrorFault', 'DoubleEdgeFault', 'MetastableInputFault', 'BrownoutMidWriteFault', 'BitFlipFault', 'ClockSkewFault', 'StackOverflowFault', 'BufferOverrunFault', 'MissedDeadlineFault', 'ConcurrencyPrimitive', 'Assumption', 'Technique', 'Scenario', 'ScenarioStep', 'ScenarioRun', 'ScenarioTraceCycle', 'ScenarioStatistic', 'ScenarioCampaign', 'FaultLikelihood', 'FormalCheck', 'StaticCheck', 'StaticFinding',
                                                 'FIRMWAREFAULTS_CLASSES')),
        ('firmwarefaults.firmwarefaults_seed', ('FIRMWAREFAULTS_SEED_PAIRS',)),
        ('firmwarefaults.firmwarefaults_page', ('SEED_FIRMWAREFAULTS_PAGE_DISPLAYS',)),
    )),
    # cmod-0 (C_MODULARIZATION_PLAN): a normal C project's functions as atoms — ports, resources, cost — parsed, never typed in
    ('cmod', (
        ('cmod.cmod_basis', ('CProject', 'CModule', 'CFunctionAtom', 'CPort', 'CGraph', 'CGraphNode', 'CGraphEdge', 'CGlueBuild',
                            'TargetDefinition', 'CapabilityDefinition', 'CapabilityInstance',
                            'FirmwareSolution', 'ScheduleSlot', 'RegisterAssignment', 'FirmwareExport',
                            'PinClaim', 'PeripheralClaim', 'HardwareBinding', 'DerivedOverride', 'CIsotope', 'PurposeObservation', 'PurposeGoalState', 'PurposeDependsState', 'PurposeParticipantState', 'PurposeTriggerState', 'PurposeOutcomeState', 'PurposeCriterionState', 'PurposeObservesState', 'PurposeTasksState', 'PurposeProofState', 'PurposeResolutionState', 'PurposeObservedState', 'HardwareMission', 'MissionGoalState', 'MissionSettingsState', 'MissionPurposeState', 'MissionParticipantState', 'MissionConstraintState', 'MissionResolutionState', 'AtomJob', 'IsotopeVariant', 'SolveRun', 'TaskPlan', 'TaskDefinition', 'TaskTrigger', 'TaskStructBinding', 'CatomAssertion', 'StructObjectMap', 'CatomVariable', 'ConfigOption', 'CatomConfiguration', 'ConfigChoice', 'ConfigOptionGrade', 'ConfigOptionResult', 'IsotopeStepRule', 'HardwareEvent', 'StructNode', 'StructNodeRequirement', 'StructNodeExecution', 'StructNodeCollateral', 'StructEdge', 'StructNodePath', 'StructFieldSamples', 'StructNodeRun', 'StructNodeRunEdge', 'StructNodeRunSignal', 'StructNodeConfirmation', 'StructEdgeCheck', 'TestProfile', 'TestProfileItem', 'StructNodeState', 'HardwareEventState', 'BuiltUnit', 'MeasurementPoint', 'MeasurementReading', 'TestProcedure', 'TestProcedureStep', 'TestSession', 'TestStepMark', 'TestStepPrime', 'VarianceRuling', 'VarianceRulingRework', 'HalVariableState', 'PURPOSE_NODE_KIND_CLASSES', 'MISSION_NODE_KIND_CLASSES', 'HAL_NODE_KIND_CLASSES', 'CMOD_CLASSES')),   # ucd-0f: + FirmwareExport; ucd-0b: + PinClaim/PeripheralClaim; ucd-0b2b: + HardwareBinding; ucd-attest: + DerivedOverride; ucd-iso-0: + CIsotope; msv-0: + BuiltUnit/MeasurementPoint/MeasurementReading; msv-0b: + TestProcedure/TestProcedureStep/TestSession/TestStepMark
        ('cmod.cmod_seed', ('CMOD_SEED_PAIRS',)),
        ('cmod.cmod_page', ('SEED_CMOD_PAGE_DISPLAYS',)),
    )),
    # hal-0 (HAL_CATOM_CATALOGUE_PLAN.md §4a): the generalized HAL - HalOperation / HalAccessMechanism seeded; the rest derived per SoC pin
    ('hal', (
        ('hal.hal_basis', ('HalOperation', 'HalAccessMechanism', 'HalBinding', 'HalCodeUnit', 'HalGenerationStep', 'HalCrossCheck', 'HalIsotopeNeed', 'HAL_CLASSES')),
        ('hal.hal_seed', ('HAL_SEED_PAIRS',)),
        ('hal.hal_page', ('SEED_HAL_PAGE_DISPLAYS',)),
    )),
    # hn-0 (HARDWARE_NOCODE_PLAN): a HardwareNoCodeSolution across board / bridge / backend / browser; the placement rule; hn-split
    ('hwnocode', (
        ('hwnocode.hwnocode_basis', ('HardwareNoCodeSolution', 'HardwareNodePlacement', 'HardwareSubgraph', 'HardwareInterface', 'CAtom', 'SimRigTempSample', 'SimRigTempDerived', 'Runtime', 'FirmwareRunState', 'ButtonClockDerived', 'SchematicComponent', 'SchematicComponentPort', 'SchematicComponentPart', 'HardwareFeature', 'SchematicComponentCheck', 'HWNOCODE_CLASSES')),
        ('hwnocode.hwnocode_seed', ('HWNOCODE_SEED_PAIRS',)),
        ('hwnocode.hwnocode_page', ('SEED_HWNOCODE_PAGE_DISPLAYS',)),
    )),
    ('iso', (
        # iso-1: probe → choose → install (the ISO arc)
        ('iso.iso_basis', ('IsoBase', 'DeviceProbe', 'IsoBuild', 'ISO_CLASSES')),
        ('iso.iso_seed', ('ISO_SEED_PAIRS',)),
        ('iso.iso_page', ('SEED_ISO_PAGE_DISPLAYS',)),
    )),
    # ucd-2 (UNO_CORE_DEMO_PLAN.md §2/§3): the demo's own hardware-app module — names the three composed parts
    # (firmware/bridge/polari_app + cross_domain/circuit/purpose) by manifest `parts`, derives their readiness
    ('uno_core_demo', (
        ('uno_core_demo.uno_core_demo_basis', ('DemoReadiness', 'UNO_CORE_DEMO_SEED_PAIRS')),
        ('uno_core_demo.uno_core_demo_page', ('SEED_UNO_CORE_DEMO_PAGE_DISPLAYS',)),
    )),
    ('printcam', (
        ('printcam.printcam_basis', (
            'CameraDefinition', 'TimelapseRecord', 'PRINTCAM_SEED_PAIRS', 'SEED_PRINTCAM_HARDWARE_APPS', 'SEED_PRINTCAM_CATALOG',
        )),
        ('printcam.printcam_page', (
            'SEED_PRINTCAM_PAGE_DISPLAYS',
        )),
    )),
)
