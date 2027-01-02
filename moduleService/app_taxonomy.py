"""
@module moduleService.app_taxonomy

How apps are CATEGORISED for people (his rulings 2026-09-14): one PRIMARY category per app, any number of
sub-categories (a sub-category belongs to one category; naming one from another category cross-lists the app there
as a secondary listing), free tags, and search across everything or inside one category. The category says what an
app is FOR; the kind (polari-app / isle-app / hardware-app / …) and the tier say how it RUNS — two axes, never mixed.

The vocabulary lives here; each module's polari-app.json declares `app.category`, `app.subcategories`, `app.tags`
(manifests conform checks them against this vocabulary). DEFAULTS carries the first mapping of today's modules —
`manifests generate` writes it into a manifest that has none, after which the manifest is the truth.

@consumers
  - moduleService.manifests (validation), appstore.custom.app_forms (manifest_app), appstore.app_debs_page (the catalogue),
    appstore.apps_api (fields + filters), moduleService.selftest_app_taxonomy
"""

CATEGORIES = {
    'polari': {'title': 'Polari Apps', 'blurb': 'Ordinary web apps: pages, data and simulations that run on your isle\'s Polari.'},
    'network': {'title': 'Network Apps', 'blurb': 'Links, mesh transports, the isle\'s own network guests and the bridges to other systems.'},
    'hardware': {'title': 'Hardware Apps', 'blurb': 'Apps that own real devices: KVM guests with passthrough and the expansions that ride on them. Need the hardware tier.'},
}

#: sub-category id → (category, title, one line). Empty sub-categories are never shown.
SUBCATEGORIES = {
    'materials-devices': ('polari', 'Materials & Devices', 'Materials, transistors, chips, motors and the physics behind them.'),
    'making-mechanics': ('polari', 'Making & Mechanics', 'Shapes, parts, gears, molds, printers and computers you can build.'),
    'food-living': ('polari', 'Food & Living', 'Meals, nutrition, households and the supply chain behind them.'),
    'environment-bio': ('polari', 'Environment & Bio', 'Growing, tanks, algae, forests and the climate record.'),
    'business-work': ('polari', 'Business & Work', 'Operations, the ERP connection and collaboration sessions.'),
    'knowledge-media': ('polari', 'Knowledge & Media', 'Evidence, scoring, tech trees, terms, video and XR spaces.'),
    'platform-operations': ('polari', 'Platform & Operations', 'The store, module plans, resources, security and testing.'),
    'vpn-links': ('network', 'VPN & Links', 'WireGuard-based isle links and their placements.'),
    'mesh-radio': ('network', 'Mesh & Radio', 'Reticulum and other transports that need no internet.'),
    'isle-guests': ('network', 'Isle Network Guests', 'OpenWrt guests the isle runs: relay and guest networks.'),
    'bridges': ('network', 'Bridges & Integrations', 'MQTT, gRPC and other doors into and out of Polari.'),
    'fabrication': ('hardware', 'Fabrication & Printing', '3D printers and the cameras and tools that expand them.'),
    'network-devices': ('hardware', 'Network Devices', 'Radios, routers and access points as hardware apps.'),
    'chip-simulation': ('hardware', 'Chip Design & Simulation', 'FPGAs, SDRs and chip test rigs as hardware apps.'),
    'robotics-simulation': ('hardware', 'Robotics Simulation', 'Robots and motion rigs as hardware apps.'),
}

#: the first mapping (module → primary category, sub-categories, tags); a manifest that declares its own wins
DEFAULTS = {
    'magnetics': ('polari', ['materials-devices'], ['magnets', 'motors']),
    'sifet': ('polari', ['materials-devices'], ['mosfet', 'silicon']),
    'cntfet': ('polari', ['materials-devices'], ['fet', 'nanotube']),
    'electrodevice': ('polari', ['materials-devices'], ['spice', 'circuits']),
    'microchip': ('polari', ['materials-devices', 'chip-simulation'], ['chip', 'ladder']),
    # tt-0: tensors, tensor trees, the compute ladder (plan COMPUTE_LOD_TENSOR_PLAN.md)
    'tensormath': ('polari', ['knowledge-media', 'materials-devices'], ['tensor', 'math']),
    'tensortree': ('polari', ['knowledge-media', 'materials-devices'], ['tensor', 'tree', 'visualization']),
    'mathproofs': ('polari', ['knowledge-media'], ['proofs', 'logic', 'tensor']),
    'computelod': ('polari', ['materials-devices', 'chip-simulation', 'knowledge-media'], ['compute', 'ladder', 'learning']),
    # brd-0: boards programmed over USB (BOARD_PROGRAMMING_PLAN)
    'board': ('polari', ['materials-devices', 'chip-simulation'], ['boards', 'usb', 'firmware', 'arduino']),
    # sc-0: firmware fault scenarios (FIRMWARE_SCENARIO_PLAN)
    'firmwarefaults': ('polari', ['materials-devices', 'chip-simulation'], ['firmware', 'concurrency', 'faults', 'simulation']),
    # cmod-0: C modularization — atoms of a normal C project (C_MODULARIZATION_PLAN)
    'cmod': ('polari', ['materials-devices', 'chip-simulation'], ['firmware', 'c', 'atoms', 'no-code']),
    'hal': ('polari', ['materials-devices', 'chip-simulation'], ['hal', 'firmware', 'registers', 'c', 'codegen']),
    # osc-0..8 / msv-0: the bench instruments (scope, meter, their endpoints and captures) - OSCILLOSCOPE_PLAN
    'instruments': ('polari', ['materials-devices', 'chip-simulation'], ['instruments', 'oscilloscope', 'multimeter', 'measurement']),
    # hn-0: hardware as no-code (HARDWARE_NOCODE_PLAN)
    'hwnocode': ('polari', ['materials-devices', 'chip-simulation'], ['firmware', 'no-code', 'hardware', 'placement']),
    # pcb-0: PCB from scratch — KiCad as the relay engine, rows as the design (PCB_FROM_SCRATCH_PLAN)
    'pcb': ('polari', ['materials-devices', 'chip-simulation'], ['pcb', 'kicad', 'schematic', 'gerber', 'fabrication', 'electronics']),
    'hwdigital': ('polari', ['materials-devices', 'chip-simulation'], ['logic', 'ice40', 'bitstream']),
    'hwfpga': ('polari', ['materials-devices', 'chip-simulation'], ['fpga', 'verilog']),
    'motors': ('polari', ['materials-devices', 'making-mechanics'], ['motors']),
    'materials_science': ('polari', ['materials-devices'], ['materials']),
    'gears': ('polari', ['making-mechanics'], ['gears', 'ratios']),
    'mathshapes': ('polari', ['making-mechanics'], ['shapes', 'cad', 'csg']),
    'composition': ('polari', ['making-mechanics'], ['parts', 'interfaces']),
    # mech (mxc-1/2/4) + the Mechanical assembly app: the same mapping their manifests already declare
    'mech': ('polari', ['making-mechanics'], ['mechanical', 'parts', 'assembly', 'gridfinity', 'freecad']),
    'mechanical': ('polari', ['making-mechanics'], ['mechanical', 'assembly', 'bench', 'parts', 'motion']),
    'casting': ('polari', ['making-mechanics'], ['molds', 'casting']),
    'waxprint': ('polari', ['making-mechanics', 'fabrication'], ['wax', 'printer', 'simulation']),
    'waxsupply': ('polari', ['making-mechanics', 'environment-bio'], ['wax', 'bio']),
    'computers': ('polari', ['making-mechanics'], ['computers', 'builds']),
    'computerparts': ('polari', ['making-mechanics'], ['parts', 'prices']),
    'printing_suite': ('polari', ['making-mechanics', 'fabrication'], ['suite', 'printing']),
    # dma-6: optional sample tool-access profiles + the Nova Labs fleet (rows of mech's classes)
    'shopprofiles': ('polari', ['making-mechanics'], ['manufacturing', 'access', 'makerspace', 'sample']),
    # ose-1: open machine designs (OSE GVCS, Precious Plastic, Farm Hack) as mech capability rows
    'openmachines': ('polari', ['making-mechanics'], ['manufacturing', 'open-hardware', 'ose', 'machines', 'sample']),
    # shelving: kept results of mech's cubby / shelf-unit generators and checks
    'shelving': ('polari', ['making-mechanics'], ['shelving', 'furniture', 'cubby', 'load', 'cost']),
    # engineered_items: one real thing, its discipline facets as a tree (arc eit)
    'engineered_items': ('polari', ['making-mechanics'], ['item', 'facets', 'cross-discipline', 'coverage']),
    # material_standards: standards limiting which materials may be used where, with dated, sourced editions (arc msd)
    'material_standards': ('polari', ['making-mechanics'], ['materials', 'standards', 'food-contact', 'compliance']),
    # product_safety: no cancer or breathing risk in a finished product; hazards of making behind automation
    'product_safety': ('polari', ['making-mechanics'], ['safety', 'cancer', 'dust', 'products', 'automation']),
    # waste_conversion: waste gases, dusts, liquors as materials, and what each becomes on the spot
    'waste_conversion': ('polari', ['making-mechanics'], ['waste', 'gases', 'carbon', 'valorization', 'materials']),
    # source_library: patents, papers and reports behind the rows, and where their files are kept
    'source_library': ('polari', ['making-mechanics'], ['sources', 'patents', 'papers', 'citations', 'documents']),
    # material_origami: cut-and-fold sheets, fold-line patterns, joint types with their basis; fold / joint checks (arc mor)
    'material_origami': ('polari', ['making-mechanics'], ['materials', 'sheet-metal', 'plywood', 'folding', 'joining', 'origami']),
    # mech_gearbox: gearboxes as rows, checked and sized; the gear generator page (arc mdg)
    'mech_gearbox': ('polari', ['making-mechanics'], ['mechanical', 'gears', 'gearbox', 'planetary', 'actuator']),
    # mech_encoders: position sensing as rows - range, turn count, resolution, magnet field (arc mdg)
    'mech_encoders': ('polari', ['making-mechanics'], ['mechanical', 'encoder', 'position sensing', 'actuator']),
    # mech_pulleys: arm skeletons, pose samples, cord and pulley systems solved against them (arc mpl)
    'mech_pulleys': ('polari', ['making-mechanics'], ['mechanical', 'pulley', 'cord', 'arm', 'pose samples']),
    # mech_screw: threads, lead / ball screws, nuts and their expired-patent mechanisms; screw-axis checks (arc msr)
    'mech_screw': ('polari', ['making-mechanics'], ['mechanical', 'threads', 'lead-screw', 'ball-screw', 'gantry']),
    # mech_protection: machine fault protection - guard kinds, fitted guards, trip order, shear-pin sizing (arc mpr)
    'mech_protection': ('polari', ['making-mechanics'], ['mechanical', 'safety', 'shear-pin', 'torque-limiter',
                                                         'overload', 'fault-protection']),
    # mech_faults: faults derived from mechanical schematics, their conditions, margins and consequences (arc mfd)
    'mech_faults': ('polari', ['making-mechanics'], ['mechanical', 'safety', 'fault-derivation', 'fmea', 'schematics']),
    # mech_press: heated hydraulic panel presses, hand and electric, generated and checked from datasheet rows (mfd-4)
    'mech_press': ('polari', ['making-mechanics'], ['mechanical', 'hydraulics', 'hot-press', 'plant-composites']),
    # thermal_schematics: lumped thermal networks (conduction, convection, radiation, fans, heaters), required
    # temperature windows, the Thermal Bench (arc tsc)
    'thermal_schematics': ('polari', ['making-mechanics'], ['thermal', 'heat-transfer', 'schematics', 'temperature-windows']),
    # worksites: places work is done, their conditions, machines, certifications and policies (arc wks)
    'worksites': ('polari', ['making-mechanics'], ['worksites', 'makerspace', 'certifications', 'policies', 'access']),
    # maker_projects: project management - viability, routes per need, tool acquisition options (arc prj)
    'maker_projects': ('polari', ['making-mechanics'], ['projects', 'project-management', 'viability', 'tools']),
    # maker_kits: kits of parts for an assembly in printed Gridfinity boxes (arc kit)
    'maker_kits': ('polari', ['making-mechanics'], ['kits', 'maker-kits', 'microfactory', 'gridfinity']),
    # tolerancing: Polari GD&T - metric sizes, fits, threads, datums, feature control frames, stacks (arc gdt)
    'tolerancing': ('polari', ['making-mechanics'], ['mechanical', 'tolerancing', 'gdt', 'fits', 'metric', 'threads', 'bearings']),
    # buildings + buildings_homes: building architecture, one sub-module per kind of building (arc bld)
    'buildings': ('polari', ['making-mechanics', 'food-living'], ['buildings', 'architecture', 'construction', 'houses']),
    'buildings_homes': ('polari', ['making-mechanics', 'food-living'], ['buildings', 'homes', 'houses', 'seed-eco-home']),
    'buildings_greenhouses': ('polari', ['making-mechanics', 'food-living'], ['buildings', 'greenhouses', 'aquaponics', 'glazing']),
    'buildings_structure': ('polari', ['making-mechanics', 'food-living'], ['buildings', 'structure', 'beams', 'framing', 'simulation']),
    'buildings_ground': ('polari', ['making-mechanics', 'food-living'], ['buildings', 'ground', 'soil', 'foundations', 'bearing-capacity']),
    # assembly_orchestrator: feasibility of assemblies by regions, forces and tools; twin, cameras, simReal (arc ao)
    'assembly_orchestrator': ('polari', ['making-mechanics'], ['assembly', 'robot-arms', 'gantries', 'digital-twin', 'simulation']),
    # controlspace: control loops as no-code block diagrams + the loop state object that goes to firmware (cs-2)
    'controlspace': ('polari', ['materials-devices', 'making-mechanics'], ['control', 'pid', 'firmware', 'no-code', 'simulation']),
    # robot_grippers: hands with fingers that swap, arms dedicated to one gripper, what holds which part (grip-1)
    'robot_grippers': ('polari', ['making-mechanics'], ['robot', 'gripper', 'fingers', 'suction', 'assembly']),
    # robot_mounts: a drive unit at the joint or in a cable box, and what that does to motion and torque (rm-1)
    'robot_mounts': ('polari', ['making-mechanics'], ['robot-arms', 'drive-units', 'mounts', 'cable-drive', 'kinematics']),
    # mech_belts / mech_rails: cited standard sizes and checks for belts, pulleys, chains and linear guides (arcs mbl, mrl)
    'mech_belts': ('polari', ['making-mechanics'], ['belts', 'pulleys', 'sprockets', 'roller-chain', 'timing-belt']),
    'mech_rails': ('polari', ['making-mechanics'], ['rails', 'linear-guides', 'bushings', 'v-slot', 'extrusion']),
    # mech_axis_specs: what an axis must move -> derived element loads -> open candidates and proof tests (arc mas)
    'mech_axis_specs': ('polari', ['making-mechanics'], ['axis-specs', 'load-envelope', 'belts', 'pulleys', 'rails', 'proof-tests']),
    # model_regimes: which physics model a design needs - applicability, activation, successors (arc mrg)
    'model_regimes': ('polari', ['materials-devices', 'making-mechanics'], ['physics', 'model-selection', 'regimes', 'validity', 'simulation']),
    # jig_generation: jigs as math-defined generated designs, each with a hand and a machine route (arc jgn)
    'jig_generation': ('polari', ['making-mechanics'], ['jigs', 'fixtures', 'tooling', 'assembly', 'folding', 'threads']),
    # plant_composites: binderless plant-fibre boards, process limits, layups, press runs; press / layup checks (arc bpc)
    'plant_composites': ('polari', ['making-mechanics'], ['materials', 'composites', 'binderless', 'plywood', 'plant-fibre']),
    # laminate_mechanics: composipy's laminate objects as rows; A / B / D, plate buckling, ply margins (arc lmc)
    'laminate_mechanics': ('polari', ['making-mechanics'], ['materials', 'composites', 'laminate', 'buckling', 'composipy']),
    # experiment_optimization: experiment campaigns as rows; BayBE recommendations (optional engine) (arc exo)
    'experiment_optimization': ('polari', ['making-mechanics'], ['experiments', 'bayesian-optimization', 'design-of-experiments', 'baybe']),
    'nutrition': ('polari', ['food-living'], ['nutrients', 'household']),
    'mealoptions': ('polari', ['food-living'], ['meals', 'recipes']),
    'foodstate': ('polari', ['food-living'], ['food', 'pspp']),
    'household': ('polari', ['food-living'], ['household', 'schedules']),
    'supplychain': ('polari', ['food-living', 'environment-bio'], ['supply chain', 'carbon']),
    'aquaponics': ('polari', ['environment-bio'], ['aquaponics', 'plants']),
    'tanks': ('polari', ['environment-bio'], ['tanks', 'fish']),
    'plant_morphology': ('polari', ['environment-bio'], ['plants', '3d']),
    'microalgae': ('polari', ['environment-bio'], ['algae', 'reactor']),
    'biomining': ('polari', ['environment-bio'], ['bacteria', 'extraction']),
    'agro_forestry': ('polari', ['environment-bio'], ['forestry']),
    'climate': ('polari', ['environment-bio', 'knowledge-media'], ['co2', 'climate']),
    'bizops': ('polari', ['business-work'], ['operations', 'orders']),
    'odooconnect': ('polari', ['business-work', 'bridges'], ['odoo', 'erp']),
    'dmvdata': ('polari', ['knowledge-media'], ['cost of living', 'sources']),
    'collab': ('polari', ['business-work', 'knowledge-media'], ['meetings', 'livekit']),
    'scoring': ('polari', ['knowledge-media'], ['scoring', 'epistemics']),
    'pspp': ('polari', ['materials-devices', 'knowledge-media'], ['pspp', 'materials', 'evidence', 'claims']),
    'hwmap': ('polari', ['platform-operations'], ['hardware map', 'usb', 'pci', 'iommu']),
    'techtree': ('polari', ['knowledge-media'], ['tech tree']),
    'terms': ('polari', ['knowledge-media', 'platform-operations'], ['terms', 'acceptance']),
    'video': ('polari', ['knowledge-media'], ['video', 'hls']),
    'xr': ('polari', ['knowledge-media'], ['xr', 'vr']),
    'zones': ('polari', ['knowledge-media'], ['ar', 'zones']),
    'meshassets': ('polari', ['knowledge-media', 'making-mechanics'], ['3d assets', 'licences']),
    'appstore': ('polari', ['platform-operations'], ['store', 'downloads']),
    'polariapps': ('polari', ['platform-operations'], ['module plans']),
    'resources': ('polari', ['platform-operations'], ['resources', 'admission']),
    'security': ('polari', ['platform-operations'], ['security', 'audit']),
    'testing': ('polari', ['platform-operations'], ['testing', 'accountability']),
    'cicd': ('polari', ['platform-operations'], ['cicd', 'pipeline', 'release']),
    'iso': ('polari', ['platform-operations'], ['iso', 'ubuntu', 'installer']),
    'suiteapps': ('polari', ['platform-operations'], ['suites']),
    'hardwareapps': ('polari', ['platform-operations', 'network-devices'], ['hardware apps', 'kvm']),
    # ucd-2: the UNO core demo — a Hardware Bridge App (the manifest's own category/tags win; this is the fallback)
    'uno_core_demo': ('hardware', [], ['uno', 'firmware', 'bridge', 'demo']),
    # ea-1: the Electronics bench as one app, as data (the manifest's own category/tags win; this is the fallback)
    'electronics': ('hardware', ['chip-simulation'], ['electronics', 'bench', 'boards', 'firmware', 'instruments', 'pcb']),
    'islemesh': ('polari', ['platform-operations', 'isle-guests'], ['isle', 'mesh']),
    'vpn': ('network', ['vpn-links'], ['wireguard', 'vpn']),
    'reticulum': ('network', ['mesh-radio', 'network-devices'], ['reticulum', 'lora', 'mesh']),
    'isle_relay': ('network', ['isle-guests', 'network-devices'], ['openwrt', 'relay', 'wifi']),
    'isle_guestnet': ('network', ['isle-guests', 'network-devices'], ['openwrt', 'guest wifi']),
    'mqttbridge': ('network', ['bridges'], ['mqtt']),
    'grpcbridge': ('network', ['bridges'], ['grpc', 'java']),
    'kirimoto': ('polari', ['making-mechanics', 'fabrication'], ['slicer', '3d printing']),
    'voron': ('hardware', ['fabrication'], ['voron', '3d printer', 'klipper']),
    'printcam': ('hardware', ['fabrication'], ['camera', 'printer']),
}


def classify(module, app=None):
    """{category, subcategories, tags, secondary} for one app: the manifest's own declaration, else DEFAULTS, else
    the kind decides (hardware kinds → hardware; everything else → polari)."""
    app = app or {}
    cat = app.get('category') or ''
    subs = list(app.get('subcategories') or [])
    tags = list(app.get('tags') or [])
    if not cat:
        d = DEFAULTS.get(module)
        if d:
            cat, subs, tags = d[0], (subs or list(d[1])), (tags or list(d[2]))
        else:
            cat = 'hardware' if app.get('kind') in ('hardware-app', 'hardware-extension-app') else 'polari'
    subs = [s for s in subs if s in SUBCATEGORIES]
    secondary = sorted({SUBCATEGORIES[s][0] for s in subs} - {cat})
    return {'category': cat if cat in CATEGORIES else 'polari', 'subcategories': subs, 'tags': tags, 'secondary': secondary}


def problems(app):
    """Vocabulary problems in a manifest's app block (for conform); [] when fine or undeclared."""
    out = []
    cat = app.get('category')
    if cat and cat not in CATEGORIES:
        out.append('app.category must be one of %s' % (tuple(CATEGORIES),))
    for s in app.get('subcategories') or []:
        if s not in SUBCATEGORIES:
            out.append('app.subcategories: unknown "%s" (see moduleService/app_taxonomy.py)' % s)
    if not isinstance(app.get('tags', []), list):
        out.append('app.tags must be a list')
    return out


def matches(query, module, app, cls):
    """Search by name or properties: the id, the title, the description, the tags, the kind, the sub-category titles."""
    q = (query or '').strip().lower()
    if not q:
        return True
    hay = ' '.join([module, app.get('title', ''), app.get('description', ''), app.get('kind', ''), app.get('extends', ''),
                    ' '.join(cls['tags']), ' '.join(SUBCATEGORIES[s][1] for s in cls['subcategories']), CATEGORIES[cls['category']]['title']]).lower()
    return all(term in hay for term in q.split())
