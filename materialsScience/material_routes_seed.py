"""
@module materialsScience.material_routes_seed

Seed rows of LocalizableMaterialCandidate and MaterialRoute: the 8 candidate families and 24 route outlines of
Codex's localizable-materials catalogue (2026-12-09), converted to rows 2026-12-10. The text is copied as written;
family_ref is added (mfr-1 family rows). Element abundance is deliberately not copied: the catalogue's jlab
crust percentages match the CRC values already held as ElementAvailabilityMetric rows, which are the single source.
"""
import json  # noqa: F401

SEED_LOCALIZABLE_CANDIDATES = [{'name': 'low-carbon-iron-steel',
  'display_name': 'low carbon iron steel',
  'family_ref': 'iron-metal',
  'elements_json': '["Fe", "C"]',
  'part_roles_json': '["pole", "plunger", "housing", "mount"]',
  'tech_node_refs_json': '["manufacturing-tools/steelmaking-furnace", "electronics/electromagnetic-systems", '
                         '"electric-motors/solenoid-actuator"]',
  'process_gates_json': '["Reduction is distinct from remelting", "Carbon, Si, P, S and residual alloy control", '
                        '"Atmosphere, refractory chemistry, machining stress/anneal"]',
  'qualification_tests_json': '["B-H and release force", "Hardness/strength", "Wear and dimensional stability"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Induction_Furnace", '
                             '"https://wiki.opensourceecology.org/wiki/Press_Forge", '
                             '"https://wiki.opensourceecology.org/wiki/Metal_Refining"]',
  'existing_reference': 'materialsScience/material_notes_seed.py; current core is bound per run',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'electrical-steel-laminations',
  'display_name': 'electrical steel laminations',
  'family_ref': 'iron-metal',
  'elements_json': '["Fe", "Si"]',
  'part_roles_json': '["return-path", "pole candidate"]',
  'tech_node_refs_json': '["electronics/electromagnetic-systems", "manufacturing-tools/steelmaking-furnace"]',
  'process_gates_json': '["Roll bending is not precision thickness reduction", "Texture and interlaminar '
                        'insulation", "Geometry redesign for flux direction"]',
  'qualification_tests_json': '["Core loss at actual pulse spectrum", "B-H and stack factor", "Insulation between '
                              'laminations"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Metal_Roller", '
                             '"https://wiki.opensourceecology.org/wiki/Induction_Furnace"]',
  'existing_reference': 'materialsScience/electrical_steel_laminations.py; material_notes_seed.py electrical-steel',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'iron-mineral-composites',
  'display_name': 'iron mineral composites',
  'family_ref': 'iron-oxide-ceramic',
  'elements_json': '["Fe", "O", "Si", "Al", "Na", "K"]',
  'part_roles_json': '["cast magnetic core research"]',
  'tech_node_refs_json': '["electronics/electromagnetic-systems", "materials-science/geopolymer", '
                         '"raw-supply-chain/geopolymer-composite-supply"]',
  'process_gates_json': '["Magnetite ferrimagnetic; metallic iron ferromagnetic: separate formulations", "Binder air '
                        'gaps reduce effective permeability", "Moisture, shrinkage and binder chemistry"]',
  'qualification_tests_json': '["Own-cast B-H, coercivity and force", "Humidity insulation and strength", "Thermal '
                              'cycles"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Metal_Refining"]',
  'existing_reference': 'material_feedstocks_seed.py magnetite@powder; material_process_seed.py geopolymer-ferrite; '
                        'supplychain/magnetic_sourcing_seed.py',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'soft-ferrite-ceramic',
  'display_name': 'soft ferrite ceramic',
  'family_ref': 'ferrite-family',
  'elements_json': '["Fe", "O", "Mn", "Zn", "Ni"]',
  'part_roles_json': '["core alternative research"]',
  'tech_node_refs_json': '["electronics/electromagnetic-systems", "materials-science/ceramics", '
                         '"manufacturing-tools/refractory-furnace"]',
  'process_gates_json': '["MnZn and NiZn are alternatives, not one all-element formula", "Phase/atmosphere/porosity '
                        'control", "Ni/Zn supply is a dependency despite abundant Fe", "Hard Sr hexaferrite belongs '
                        'to permanent magnets, not automatic soft-core replacement"]',
  'qualification_tests_json': '["B-H(T), losses, release force", "Brittle fracture/impact", "Compare with steel at '
                              'same stroke and power"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Metal_Refining"]',
  'existing_reference': 'material_feedstocks_seed.py mnzn-ferrite and nizn-ferrite; do not alias these together',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'aluminosilicate-ceramic',
  'display_name': 'aluminosilicate ceramic',
  'family_ref': '',
  'elements_json': '["Si", "Al", "O", "Na", "K", "Ca", "Mg"]',
  'part_roles_json': '["spool", "insulation", "guide candidate"]',
  'tech_node_refs_json': '["materials-science/ceramics", "manufacturing-tools/earthenware-kiln", '
                         '"manufacturing-tools/firebrick-furnace"]',
  'process_gates_json': '["Shrinkage and warpage", "Porosity/moisture and ionic conductivity", "Brittleness and '
                        'abrasive wire-contact edges", "Local clay is not guaranteed technical ceramic"]',
  'qualification_tests_json': '["Hot/humid dielectric strength", "Thermal shock and flexural strength", "Enamel '
                              'abrasion and dimensional fit"]',
  'ose_reference_urls_json': '[]',
  'existing_reference': 'modules/pspp/ceramics_ladder_basis.py; standard_materials_seed.py alumina-ceramic as '
                        'benchmark, not equivalent clay',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': 'no aluminosilicate (clay) family row yet; not alumina (D-mfr-2)'},
 {'name': 'geopolymer-silica-insulation',
  'display_name': 'geopolymer silica insulation',
  'family_ref': 'silicon-oxide',
  'elements_json': '["Si", "Al", "O", "Na", "K"]',
  'part_roles_json': '["spool support research", "inorganic binder research"]',
  'tech_node_refs_json': '["materials-science/geopolymer", "raw-supply-chain/geopolymer-composite-supply", '
                         '"manufacturing-tools/geopolymer-oven"]',
  'process_gates_json': '["Activator supply and curing are real dependencies", "Mobile ions and moisture can defeat '
                        'insulation", "Do not inherit dense silica dielectric or thermal properties"]',
  'qualification_tests_json': '["Water uptake/leaching", "Dielectric strength at humidity", "Creep, shrinkage and '
                              'thermal cycles"]',
  'ose_reference_urls_json': '[]',
  'existing_reference': 'standard_materials_seed.py geopolymer and sol-gel-silica; material_process_seed.py',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'aluminium-stock-and-conductor',
  'display_name': 'aluminium stock and conductor',
  'family_ref': 'aluminium-metal',
  'elements_json': '["Al"]',
  'part_roles_json': '["mount", "carrier", "winding redesign"]',
  'tech_node_refs_json': '["materials-science/aluminum", "electric-motors/solenoid-actuator"]',
  'process_gates_json': '["Crust abundance does not remove extraction/power/electrolyte gates", "Clay extraction is '
                        'research, not proven OSE machine", "Conductor area/coil pack and terminals must be '
                        'redesigned", "Casting alloy cannot inherit conductor-grade properties"]',
  'qualification_tests_json': '["Mount strength/thermal flux effects", "Winding resistance and hotspot", '
                              '"Termination resistance/creep and insulation"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Aluminum_Extractor", '
                             '"https://wiki.opensourceecology.org/wiki/Induction_Furnace", '
                             '"https://wiki.opensourceecology.org/wiki/Rod_and_Wire_Mill"]',
  'existing_reference': 'material_feedstocks_seed.py aluminium@foil; modules/techtree/custom/wire_ladder.py',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''},
 {'name': 'copper-reference-and-recycling',
  'display_name': 'copper reference and recycling',
  'family_ref': 'copper-metal',
  'elements_json': '["Cu"]',
  'part_roles_json': '["winding benchmark", "liner alloy input"]',
  'tech_node_refs_json': '["electric-motors/solenoid-actuator", "electronics/electromagnetic-systems"]',
  'process_gates_json': '["Lower crust abundance retained explicitly, not excluded from reference set", "Dies, '
                        'anneal, coating/cure and QC are separate gates", "Recycled origin is not electrical purity '
                        'certification"]',
  'qualification_tests_json': '["Resistivity/diameter", "Enamel pinholes and bend test", "Thermal endurance"]',
  'ose_reference_urls_json': '["https://wiki.opensourceecology.org/wiki/Rod_and_Wire_Mill", '
                             '"https://wiki.opensourceecology.org/wiki/Induction_Furnace"]',
  'existing_reference': 'material_feedstocks_seed.py copper@magnet-wire; modules/techtree/custom/wire_ladder.py '
                        'W1/W2',
  'performance_status': 'unqualified',
  'affordability_status': 'not costed',
  'open_route_status': 'unverified; audit exact design, licence, BOM and consumables',
  'end_of_life_status': 'route-specific assessment required',
  'basis': 'engineering shortlist using existing project references, not a production recipe',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1',
  'notes': ''}]

SEED_MATERIAL_ROUTES = [{'name': 'low-carbon-iron-steel:raw',
  'candidate_ref': 'low-carbon-iron-steel',
  'origin': 'raw',
  'outline': 'Assayed iron oxide feed -> reduction -> refining/carbon control -> stock -> machining/heat treatment',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'low-carbon-iron-steel:recycled',
  'candidate_ref': 'low-carbon-iron-steel',
  'origin': 'recycled',
  'outline': 'Known-grade ferrous scrap -> sort/assay -> direct reuse preferred, or remelt/refine -> qualify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'low-carbon-iron-steel:commercial-feedstock',
  'candidate_ref': 'low-carbon-iron-steel',
  'origin': 'commercial-feedstock',
  'outline': 'Known low-carbon bar/sheet -> machine -> qualify magnetic and mechanical state',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'electrical-steel-laminations:raw',
  'candidate_ref': 'electrical-steel-laminations',
  'origin': 'raw',
  'outline': 'Iron and silicon refining -> alloy -> controlled rolling/annealing -> electrical lamination insulation',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'electrical-steel-laminations:recycled',
  'candidate_ref': 'electrical-steel-laminations',
  'origin': 'recycled',
  'outline': 'Reclaimed transformer/motor laminations -> identify grade/orientation -> preserve insulation -> '
             'cut/stack/qualify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'electrical-steel-laminations:commercial-feedstock',
  'candidate_ref': 'electrical-steel-laminations',
  'origin': 'commercial-feedstock',
  'outline': 'Certified electrical steel laminations -> orient and assemble to flux path',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'iron-mineral-composites:raw',
  'candidate_ref': 'iron-mineral-composites',
  'origin': 'raw',
  'outline': 'Assayed iron oxide mineral -> beneficiation/classification -> binder formulation -> cast/cure',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'iron-mineral-composites:recycled',
  'candidate_ref': 'iron-mineral-composites',
  'origin': 'recycled',
  'outline': 'Recover identified ferrite or iron powder -> contamination/phase qualification -> formulate',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'iron-mineral-composites:commercial-feedstock',
  'candidate_ref': 'iron-mineral-composites',
  'origin': 'commercial-feedstock',
  'outline': 'Bought magnetite or iron powder + qualified binder -> cast test coupons',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'soft-ferrite-ceramic:raw',
  'candidate_ref': 'soft-ferrite-ceramic',
  'origin': 'raw',
  'outline': 'Separate MnZn or NiZn oxide route -> purification -> controlled ceramic processing',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'soft-ferrite-ceramic:recycled',
  'candidate_ref': 'soft-ferrite-ceramic',
  'origin': 'recycled',
  'outline': 'Identified recovered soft ferrite -> reuse intact or reprocess and requalify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'soft-ferrite-ceramic:commercial-feedstock',
  'candidate_ref': 'soft-ferrite-ceramic',
  'origin': 'commercial-feedstock',
  'outline': 'Commercial characterized core benchmark, then oxide-powder development',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminosilicate-ceramic:raw',
  'candidate_ref': 'aluminosilicate-ceramic',
  'origin': 'raw',
  'outline': 'Characterized clay/minerals -> prepare/form -> controlled drying/firing -> finish',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminosilicate-ceramic:recycled',
  'candidate_ref': 'aluminosilicate-ceramic',
  'origin': 'recycled',
  'outline': 'Sorted clean ceramic scrap as grog/filler -> new body formulation -> qualify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminosilicate-ceramic:commercial-feedstock',
  'candidate_ref': 'aluminosilicate-ceramic',
  'origin': 'commercial-feedstock',
  'outline': 'Known ceramic body/powders -> coupons -> spool prototype',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'geopolymer-silica-insulation:raw',
  'candidate_ref': 'geopolymer-silica-insulation',
  'origin': 'raw',
  'outline': 'Characterized aluminosilicate + locally producible activator route -> formulation/cure/dry',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'geopolymer-silica-insulation:recycled',
  'candidate_ref': 'geopolymer-silica-insulation',
  'origin': 'recycled',
  'outline': 'Qualified mineral waste -> assay/reactivity assessment -> formulation',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'geopolymer-silica-insulation:commercial-feedstock',
  'candidate_ref': 'geopolymer-silica-insulation',
  'origin': 'commercial-feedstock',
  'outline': 'Metakaolin/known silicate feedstock -> formulation coupons',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminium-stock-and-conductor:raw',
  'candidate_ref': 'aluminium-stock-and-conductor',
  'origin': 'raw',
  'outline': 'Al-bearing mineral -> alumina purification -> electrochemical metal production -> alloy/conductor '
             'processing',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminium-stock-and-conductor:recycled',
  'candidate_ref': 'aluminium-stock-and-conductor',
  'origin': 'recycled',
  'outline': 'Sort known alloy scrap -> direct reuse or remelt/cast -> qualify; conductor purity is separate',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'aluminium-stock-and-conductor:commercial-feedstock',
  'candidate_ref': 'aluminium-stock-and-conductor',
  'origin': 'commercial-feedstock',
  'outline': 'Certified plate/bar for mount; qualified insulated conductor for winding trials',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'copper-reference-and-recycling:raw',
  'candidate_ref': 'copper-reference-and-recycling',
  'origin': 'raw',
  'outline': 'Assayed ore -> ore-specific extraction/refining -> conductor rod -> draw/anneal -> insulate/qualify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'copper-reference-and-recycling:recycled',
  'candidate_ref': 'copper-reference-and-recycling',
  'origin': 'recycled',
  'outline': 'Sorted conductor scrap -> reuse if qualified, otherwise refine -> redraw -> enamel/qualify',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'},
 {'name': 'copper-reference-and-recycling:commercial-feedstock',
  'candidate_ref': 'copper-reference-and-recycling',
  'origin': 'commercial-feedstock',
  'outline': 'Purchased specified magnet wire establishes current performance baseline',
  'status': 'candidate, not demonstrated',
  'feasibility': 'unknown', 'openness': 'unverified', 'cost_status': 'not costed',
  'source': 'Codex localizable-materials research catalogue 2026-12-09 '
            '(collab/localizable-materials/candidate-catalog.json; materialsScience/data/localizable_materials.json)',
  'is_prior': True,
  'provenance_id': 'material-routes-1'}]


# mfr-5 (2026-12-11): each outline as an ordered step chain; refine steps name RefinementProcess rows (mfr-4)
from materialsScience.route_chains_seed import ROUTE_STEPS  # noqa: E402
for _r in SEED_MATERIAL_ROUTES:
    _r['steps_json'] = json.dumps(ROUTE_STEPS.get(_r['name'], []))


def material_routes_seed_pairs():
    from materialsScience.material_routes import LocalizableMaterialCandidate, MaterialRoute
    # steps_json is code-owned: an instance seeded before mfr-5 holds '[]' and converges to the chain
    routes = [dict(r, _converge=('steps_json',)) for r in SEED_MATERIAL_ROUTES]
    return [('LocalizableMaterialCandidate', LocalizableMaterialCandidate, SEED_LOCALIZABLE_CANDIDATES),
            ('MaterialRoute', MaterialRoute, routes)]
