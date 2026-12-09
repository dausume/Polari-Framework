"""
@cross-cutting
@module techtree.techtree_seed

The Open Source Economic Baseline as THREE DOMAIN TREES (tt-8,
Dustin 2026-07-18 — 'we need a larger containment'):

  electronics       — 'Electronics / Microelectronics': the original
                      tt-5 tree (wax → printing → BLCNC/PVD →
                      microfab), theory wired to the modules that
                      already exist.
  raw-supply-chain  — 'Raw Supply Chain': SHELLS ONLY for
                      aquaponics/household nutrition, agroforestry,
                      biomining, and carbon management — the
                      containers for that work, not the work.
  os-economy-politics — 'Open Source Economy & Politics': SHELLS
                      for judicial systems, policy tracking,
                      business-logic models, and micro-business
                      tailoring (businesses as small as technology
                      allows).

Reaching the end of ALL THREE trees, combined, is the OSEB —
baseline_report rolls them up (every tree is is_baseline=True; the
electronics tree stays is_active as the default view).

Seeded PolariModule rows mark genuinely-present module directories
as installed (the theory done-test reads that) and self-declare
their primary tech-node placement. Refs like 'blcnc' / 'ospvd' /
'agroforestry' / 'microbusiness' point at modules that DO NOT exist
yet — honest gaps naming exactly what to build.

The tt-5 single-tree seed ('oseb') is RETIRED: retire_legacy_trees
removes its rows from the DB + object tree at boot (idempotent,
no-op once gone) and remaps stale PolariModule.tech_node_ref hints.

@consumers
  - polariServer seed loop (idempotent-by-name) + boot retirement
  - techtree.techtree_selftest (seed-coherence suite)
"""

import json as _json

TREE_ELECTRONICS = 'electronics'
TREE_SUPPLY = 'raw-supply-chain'
TREE_ECONOMY = 'os-economy-politics'
TREE_MATERIALS = 'materials-science'  # mtt-1
TREE_SIMULATION = 'simulation-methods'  # smt-1
TREE_MANUFACTURING = 'manufacturing-tools'  # mtt-2 furnace ladder
TREE_RESEARCH = 'research-tools'  # mtt-2 measurement instruments
TREE_MOTORS = 'electric-motors'  # tree-1 (Dustin 2026-08-01)
TREE_DEVICES = 'manufacturing-devices'  # tree-1
TREE_ASSEMBLIES = 'mechanical-assemblies'  # tta-1c (Dustin 2026-12-08)


def _node(tree, short, title, deps=(), description='', cross=(),
          data_deps=()):
    """cross: ((other_tree, other_short, relation), ...) — tt-9
    cross-tree references, shown as zoom-to chips, never edges.
    data_deps: DigitizedDataset names the technology needs to be
    quantitatively complete (mtt-2) — missing/provisional ones surface
    as derived data gaps."""
    return {'name': f'{tree}/{short}', 'tree_name': tree,
            'title': title, 'description': description,
            'depends_on_json': _json.dumps(
                [f'{tree}/{d}' for d in deps]),
            'layout_hints_json': '{}',
            'cross_refs_json': _json.dumps([
                {'tree': ct, 'node': f'{ct}/{cn}', 'relation': rel}
                for ct, cn, rel in cross]),
            'data_dependencies_json': _json.dumps(list(data_deps)),
            'notes': ''}


def _theory(tree, short, ref):
    return {'name': f'{tree}/{short}:theory:{ref}',
            'tech_node': f'{tree}/{short}', 'tree_name': tree,
            'segment_kind': 'theory', 'ref_name': ref, 'notes': ''}


def _module(name, tree, tech_short, summary):
    """One genuinely-present framework module directory, installed
    in this image, self-declaring its primary tech-node placement."""
    return {'name': name, 'version': '', 'source_kind': 'file',
            'source_ref': name, 'status': 'installed',
            'manifest_json': _json.dumps({'summary': summary}),
            'bundle_json': '', 'data_only': False,
            'tech_node_ref': f'{tree}/{tech_short}'}


SEED_TECH_TREE_DEFINITIONS = [
    {'name': TREE_ELECTRONICS,
     'title': 'Electronics / Microelectronics',
     'owner': 'polari',
     'description': 'Wax materials → printing/extrusion → laser CNC '
                    '+ PVD → theoretical chip → combined microfab '
                    'device: the open path to microelectronics.',
     'is_active': True, 'is_baseline': True, 'notes': ''},
    {'name': TREE_SUPPLY,
     'title': 'Raw Supply Chain',
     'owner': 'polari',
     'description': 'Where the raw inputs come from: aquaponics / '
                    'household nutrition, agroforestry, biomining, '
                    'carbon management. Shells for that work — the '
                    'containers, filled as the work happens.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_ECONOMY,
     'title': 'Open Source Economy & Politics',
     'owner': 'polari',
     'description': 'Judicial issues, policies passed, business '
                    'logic for the particular kinds of businesses '
                    'needed, and technology tailored so businesses '
                    'can be as small as possible.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_MATERIALS,
     'title': 'Materials Science',
     'owner': 'polari',
     'description': 'The material bodies we manufacture and simulate. '
                    'Two representation sub-domains — STATISTICAL '
                    '(distribution/amorphous/reactive: the pspp+gsp '
                    'engine) and DISCRETE (precise lattice/particle: '
                    'the msci/ssp engine) — plus the ENCAPSULATION '
                    'bridge (discrete particle -> safe statistical '
                    'carrier). See MATERIALS_TECH_TREE_PLAN.md.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_SIMULATION,
     'title': 'Simulation Methods',
     'owner': 'polari',
     'description': 'The cross-cutting engine layer that serves every '
                    'other tree: SimSpace + runner, multi-scale '
                    'composition/coupling, resource-aware stepping, '
                    'distributed + cross-instance compute, the gRPC '
                    'bridge, hardware-sim digital twins, the no-code '
                    'execution engine, and schema stabilization. '
                    'Cross-refs INTO materials/electronics/hardware — '
                    'the methods, not the domain science.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_RESEARCH,
     'title': 'Research Tools',
     'owner': 'polari',
     'description': 'The MEASUREMENT half of the open-source economy — '
                    'the instruments a community builds to SEE what '
                    'its materials, food, water and soil are doing '
                    '(manufacturing tools MAKE; research tools '
                    'MEASURE). Ordered easiest-first: a red-cabbage pH '
                    'detector and a DVD-grating spectrometer up to an '
                    'open-source FTIR. Backs goal accountability — you '
                    'cannot claim a result you cannot measure. See '
                    'pspp.research_tools_basis + pspp.characterization_seed.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_MANUFACTURING,
     'title': 'Manufacturing Tools',
     'owner': 'polari',
     'description': 'The TOOLS that refine materials, distinct from '
                    'the materials themselves — cross-cutting apparatus '
                    '(a furnace serves ceramics, metals AND glass). Its '
                    'first populated branch is the THERMAL strain: the '
                    'furnace escalation ladder (a geopolymer oven '
                    'bootstrapped up to a steelmaking-capable furnace, '
                    'each rung built from the last one\'s output). '
                    'Backed by pspp.ceramics_ladder_basis + the sintering '
                    'engine. See MTT2_SOLGEL_SINTERING_PLAN.md.',
     'is_active': False, 'is_baseline': True, 'notes': ''},
    {'name': TREE_MOTORS,
     'title': 'Electric Motors',
     'owner': 'polari',
     'description': 'The motor KINDS as a ladder: what each '
                    'topology demands (materials mu, magnets, '
                    'commutation, electronics) and what it '
                    'unlocks. Devices point INTO this tree for '
                    'their power; this tree points into materials '
                    'and manufacturing for its own needs.',
     'is_active': True, 'is_baseline': True, 'notes': ''},
    {'name': TREE_DEVICES,
     'title': 'Manufacturing Devices',
     'owner': 'polari',
     'description': 'The devices we intend to BUILD, ordered as a '
                    'bootstrap chain: each device manufactures or '
                    'enables the next (the printer prints the '
                    'molds that cast the next motors\' parts; the '
                    'hoist opens the foundry the drill\'s metals '
                    'need).',
     'is_active': True, 'is_baseline': True, 'notes': ''},
    {'name': TREE_ASSEMBLIES,
     'title': 'Mechanical Assemblies',
     'owner': 'polari',
     'description': 'Unpowered mechanical products built from printed and bought parts: the assembly '
                    'technologies (sub-assemblies, generated jigs, step-proved sequences, fastening). Kept '
                    'apart from the device bootstrap chain, where every device names its motor.',
     'is_active': True, 'is_baseline': True, 'notes': 'tta-1c'},
]

_E = TREE_ELECTRONICS
_S = TREE_SUPPLY
_P = TREE_ECONOMY
_M = TREE_MATERIALS
_SM = TREE_SIMULATION
_MT = TREE_MANUFACTURING
_RT = TREE_RESEARCH
_MO = TREE_MOTORS
_DV = TREE_DEVICES
_AS = TREE_ASSEMBLIES

#: Electronics / Microelectronics — the original tt-5 nodes (the
#: household-nutrition node moved to the Raw Supply Chain tree).
SEED_TECH_NODES = [
    _node(_E, 'wax-materials', 'Wax materials',
          description='Bio/synthetic wax basis + supply routes.',
          cross=((_S, 'wax-supply', 'supplied-by'),)),
    _node(_E, '3d-printing', '3D printing + extrusion',
          deps=('wax-materials',),
          description='Pellet-fed auger-screw wax printing '
                      '(waxprint wp-1..8).',
          cross=((_S, 'wax-supply', 'supplied-by'),)),
    _node(_E, 'filament-formulation', 'Filament formulation',
          deps=('wax-materials',),
          description='Formulation searches over the materials '
                      'basis.'),
    _node(_E, 'carbon-nanotubes', 'Carbon nanotubes',
          deps=('cnt-co-reduction',),
          description='CNT family in the materials basis. Usable '
                      'CNTs need the CO-reduction production route; '
                      'the supply streams (raw, p-doped, n-doped) '
                      'are tracked in the Raw Supply Chain tree.'),
    _node(_E, 'cnt-co-reduction',
          'CNT production via CO reduction',
          description='Carbon-nanotube PRODUCTION as its own '
                      'technology: carbon monoxide reduction route '
                      '(disproportionation → CNT growth). Shell — '
                      'production sim not built yet.',
          cross=((_S, 'cnt-supply', 'produces'),)),
    _node(_E, 'battery-semiconductors',
          'Solid-state battery + semiconductors',
          deps=('carbon-nanotubes', 'ceramics-composites',
                'silicon-refinement'),
          description='Electrodevice stack over the materials '
                      'basis.',
          cross=((_S, 'cnt-supply-p-doped', 'consumes'),
                 (_S, 'cnt-supply-n-doped', 'consumes'),
                 (_S, 'silicon-supply-semiconductor-grade',
                  'consumes'),
                 (_S, 'silicon-supply-solid-source-doped', 'consumes'))),
    _node(_E, 'silicon-refinement', 'Silicon refinement grade-scale',
          description='Making the different grades of silicon — '
                      'down the grade-scale from raw/metallurgical '
                      'to PV-grade to semiconductor-grade. The '
                      'grade supply streams live in the Raw Supply '
                      'Chain tree. Shell — refinement sim not '
                      'built yet.',
          cross=((_S, 'silicon-supply-pv-grade', 'produces'),
                 (_S, 'silicon-supply-semiconductor-grade',
                  'produces'))),
    # Dustin 2026-12-08: "solid-source semiconductor doping as a process is something we need to record as something
    # we need achievable as a process to produce the solid-source-semiconductor materials" (OPEN_ROUTES plan §3.5)
    _node(_E, 'silicon-solid-source-doping', 'Solid-source diffusion doping of silicon',
          description='REQUIRED PROCESS, not yet achieved: dope bought undoped silicon wafers into p-type, n-type '
                      'and p/n material by solid-source thermal diffusion - the wafer sandwiched between solid '
                      'dopant sheets (p: aluminium foil, borosilicate glass; n: phosphate glass) under compression '
                      'plates in a controlled high-temperature environment. Chosen over ion implantation and dopant '
                      'gases: low technology, locally reproducible, abundant feedstocks. Successor (later): PVD '
                      'doping with laser-ablation nanoparticles (LASiS). Temperatures / times / atmosphere to cite. '
                      'Shell - no route, rig or validation yet.',
          cross=((_S, 'silicon-supply-commercial-wafer', 'consumes'),
                 (_S, 'silicon-supply-solid-source-doped', 'produces'),
                 (_M, 'silicon', 'dopes'),
                 (_E, 'lasis', 'successor-uses'))),
    # arc ssb (Dustin 2026-12-08: "determine the materials and processes we need accounted for in the tech tree to
    # be able to develop solid state batteries"; SOLID_STATE_BATTERY_PLAN.md). All Shell; every value / mechanism to be cited.
    _node(_E, 'na-beta-alumina-electrolyte', 'Sodium beta-alumina solid electrolyte (BASE) - PRIORITY 1',
          deps=('ceramics-composites',),
          description='The studied, real-world Na-ion ceramic: the beta\'\'-alumina separator (BASE) of sodium-sulfur '
                      'and ZEBRA cells. Standard route: solid-state reaction, Li2O- or MgO-stabilised (MgO = the '
                      'abundant stabiliser), sintered ~1600 C (MgO-stabilised ~1700 C: the refractory furnace); sodium '
                      'loss above ~1550 C, reduced by rapid heating, MgO crucibles, a sodium-rich atmosphere. Research '
                      'alternative: cold sintering <400 C with a NaOH transient solvent. Sources in '
                      'SOLID_STATE_BATTERY_PLAN.md section 6. Shell.',
          cross=((_MT, 'refractory-furnace', 'requires'), (_M, 'solid-electrolytes', 'theory'),
                 (_S, 'na-beta-alumina-supply', 'produces'), (_RT, 'eis-impedance-analyzer', 'validated-by'),
                 (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'sodium-sulfur-cell', 'Sodium-sulfur cell (BASE, 300-350 C) - PRIORITY 1',
          deps=('na-beta-alumina-electrolyte',),
          description='The established cell around BASE: molten sodium anode, molten sulfur cathode, 300-350 C, '
                      'grid / stationary storage; once cycling its own heat usually holds temperature. Abundant '
                      'feedstocks (Na, S, alumina). Hazard: hot reactive sodium and sulfur - containment and seals '
                      'are the engineering. Shell.',
          cross=((_S, 'sodium-metal-supply', 'consumes'), (_S, 'sulfur-supply', 'consumes'),
                 (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'sodium-metal-halide-cell', 'Sodium-metal-halide (ZEBRA, Na-NiCl2) cell - PRIORITY 2',
          deps=('na-beta-alumina-electrolyte',),
          description='The other established BASE cell: ~250-350 C (NaAlCl4 melt solidifies below ~157 C); '
                      'intermediate-temperature (~190 C) variants reduce cathode degradation. Needs nickel (check '
                      'abundance). Commercial status disputed (2023: none; a patent names FIAMM). Shell.',
          cross=((_S, 'sodium-metal-supply', 'consumes'), (_E, 'battery-semiconductors', 'part-of'))),
    # Dustin 2026-12-08: "We also want grid scale batteries, but thin film solid state batteries are a seperate and
    # likely necessary goal. If we can do recycling only lithium that may be acceptable for now."
    _node(_E, 'grid-scale-sodium-battery', 'GOAL: grid-scale sodium battery',
          deps=('sodium-sulfur-cell',),
          description='Stationary bulk storage on sodium: BASE + sodium-sulfur first, ZEBRA second; abundant '
                      'feedstocks. One of TWO separate battery goals. Shell.',
          cross=((_E, 'sodium-metal-halide-cell', 'alternative'), (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'thin-film-solid-state-battery', 'GOAL: thin-film solid-state lithium battery',
          deps=('lipon-thin-film-electrolyte',),
          description='Separate, likely necessary goal: room-temperature microbattery layers (LiPON electrolyte, '
                      'thin-film cathode + lithium anode, sequentially deposited). ~1 mWh/cm2 on planar substrates '
                      '(plan section 8): on-chip / sensor / managed-layer power, not bulk storage. Cathode to choose '
                      '(LiCoO2 is the classic but cobalt is scarce; LiMn2O4 / LiNi0.5Mn1.5O4 appear with LiPON - cite). '
                      'Lithium: commercial feedstock or recycled (Dustin 2026-12-08); end goal NaPON (sodium). Shell.',
          cross=((_S, 'lithium-recycling-supply', 'consumes'), (_E, 'battery-layer-management', 'managed-by'),
                 (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'ald-reactor', 'Atomic layer deposition (ALD) reactor',
          deps=('vacuum-pump',),
          description='Deposits films one atomic layer at a time from alternating precursor pulses. Needed for '
                      'NaPON (the reported route is ALD; sputtered NaPON not found yet). Open design: to survey. Shell.',
          cross=((_E, 'napon-thin-film-electrolyte', 'enables'),)),
    _node(_E, 'napon-thin-film-electrolyte', 'NaPON thin-film electrolyte - END GOAL (sodium successor of LiPON)',
          deps=('ald-reactor', 'lipon-thin-film-electrolyte'),
          description='Sodium phosphorus oxynitride (Univ. of Maryland, ALD): reported ~1e-7 S/cm at 25 C, 0-6 V vs '
                      'Na, first nanoscale all-solid-state Na cell >100 cycles (2023). Research-stage. Dustin '
                      '2026-12-08: "a good end goal if they are able to make it and prove it works at thin film '
                      'scales" - adopt only once proven at thin-film cell scale; replaces lithium in GOAL B. Plan §10. '
                      'Shell.',
          cross=((_E, 'thin-film-solid-state-battery', 'successor-of'), (_E, 'battery-semiconductors', 'part-of'))),
    # arc ssb / thermal storage (Dustin 2026-12-08: "For hot running batteries, we also want to develop thermal energy
    # storage solutions ... hot thermal energy storage and cold thermal energy storage as their own technologies ...
    # using things like vacuum pumps ... split hot and cold streams to store energy as hot or cold or both").
    # Plan: SOLID_STATE_BATTERY_PLAN.md section 13. All Shell; values to cite.
    _node(_E, 'thermal-storage-hot', 'Hot thermal energy storage',
          description='Store heat. FIRST (Dustin 2026-12-08: "rock and sand first and foremost"): packed rock / '
                      'sand beds (abundant, cheap). Later: molten nitrate salt (concentrated-solar practice, reported '
                      'upwards of ~600 C), phase-change materials, thermochemical (research). Plan section 13-14. Shell.',
          cross=((_S, 'nitrate-salt-supply', 'consumes'), (_M, 'wax', 'pcm-candidate'))),
    _node(_E, 'thermal-storage-cold', 'Cold thermal energy storage',
          description='Store cold: ice / chilled water, sub-zero phase-change materials, cryogenic liquid air. Its '
                      'own technology, not a by-product of the hot store. Shell.'),
    _node(_E, 'vacuum-insulation', 'Vacuum insulation (dewars, vacuum panels)',
          deps=('vacuum-pump',),
          description='Evacuated walls around hot and cold stores and hot battery enclosures, to keep losses low '
                      'over days. Needs the vacuum pump and vacuum-tight seals. Shell.'),
    _node(_E, 'hot-cold-stream-splitting', 'Hot / cold stream splitting (heat pumps)',
          description='Machines that move heat to make a hot and a cold stream at once: vapour-compression and '
                      'Brayton heat pumps / refrigerators (compressors and expanders share pump know-how with the '
                      'vacuum pump), vortex tube (compressed air -> hot + cold, simple, low efficiency). Each machine '
                      'stores hot, cold, or both depending on its use. Working fluid: CO2 or AIR only (Dustin '
                      '2026-12-08) - no synthetic refrigerants. Heat-exchanger materials to choose (cite). Shell.',
          cross=((_E, 'vacuum-pump', 'shares-tech'),)),
    _node(_E, 'carnot-battery', 'Carnot battery (pumped thermal energy storage)',
          deps=('thermal-storage-hot', 'thermal-storage-cold', 'hot-cold-stream-splitting'),
          description='Electricity -> heat pump fills a hot AND a cold store -> heat engine runs back between them. '
                      'Reviewed as pilot / demonstration to a few commercial installations; molten-salt variants '
                      'reported ~30 % power-to-power round trip (Danish Energy Agency; plan section 13). Shell.'),
    _node(_E, 'hot-battery-thermal-pairing', 'Hot battery + thermal storage pairing',
          deps=('sodium-sulfur-cell', 'thermal-storage-hot', 'vacuum-insulation'),
          description='Run the 270-350 C sodium battery inside a hot thermal store: the store holds the cell at '
                      'temperature while idle (no heater drain), and cycling heat or surplus power tops the store up. '
                      'Sizing and losses to model (multiphysics thermal). Shell.',
          cross=((_E, 'grid-scale-sodium-battery', 'part-of'), (_E, 'sodium-metal-halide-cell', 'pairs-with'))),
    _node(_E, 'nzsp-electrolyte', 'NZSP (NASICON) ceramic electrolyte - later (research)',
          deps=('ceramics-composites',),
          description='Sodium zirconium silicon phosphate (notebook p7): make the ceramic, or a sol-gel / geopolymer '
                      'equivalent. Zirconium is NOT rare (~165 ppm crust, above copper ~60; Dustin 2026-12-08); '
                      'research-stage, so after the standard options. Shell.',
          cross=((_M, 'solid-electrolytes', 'theory'), (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'lipon-thin-film-electrolyte', 'LiPON thin-film electrolyte - PRIORITY 2 (thin film)',
          deps=('os-pvd',),
          description='Lithium phosphorus oxynitride: the studied thin-film microbattery electrolyte; RF magnetron '
                      'sputtering is the most common method (reactive N2, ~0.1-10 Pa), reported ~6e-7 S/cm at room '
                      'temperature (notebook p8; plan section 6). Gated by os-pvd + the vacuum pump. Needs lithium '
                      '(scarcity flagged). Shell.',
          cross=((_S, 'lithium-supply', 'consumes'), (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'peo-ceramic-electrolyte', 'PEO polymer-ceramic electrolyte - later',
          deps=('ceramics-composites',),
          description='PEO + lithium salt + ceramic particles (notebook p7), mid-weight; warning: room temperature '
                      'only. Shell.',
          cross=((_S, 'lithium-supply', 'consumes'), (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'sodium-ion-electrodes', 'Na-ion electrodes (room-temperature cells)',
          description='Standard in commercial Na-ion (liquid-electrolyte) cells, per 2025-26 reviews: hard-carbon '
                      'anode; cathode families layered oxides, polyanionic compounds, Prussian blue analogues (which '
                      'family CATL / others ship: not confirmed). Pick one with cited data before building. Current '
                      'collector: aluminium foil (aluminium@foil). Shell.',
          cross=((_E, 'battery-semiconductors', 'part-of'),)),
    _node(_E, 'solid-state-cell-assembly', 'Solid-state cell assembly (microfabricated layers)',
          deps=('na-beta-alumina-electrolyte', 'sodium-ion-electrodes'),
          description='Stack electrolyte / electrode / collector layers into independently managed cells; seal '
                      'against moisture and air in a dry atmosphere (dry box: a gap). Shell.',
          cross=((_M, 'encapsulation', 'requires'), (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'battery-layer-management', 'Per-layer monitoring and recovery',
          deps=('solid-state-cell-assembly',),
          description='Watch each layer for rising ionic resistance (EIS splits bulk / grain-boundary / interface), '
                      'isolate it, run a recovery cycle (thermal anneal, field reversal, pulses, rest - inside cited '
                      'stability limits), retest, return. Reversible trapping can be corrected; chemical or '
                      'structural damage cannot. Capacitor microdriver chips (notebook p8). Shell.',
          cross=((_RT, 'eis-impedance-analyzer', 'requires'), (_MO, 'drive-electronics', 'builds-on'),
                 (_E, 'battery-semiconductors', 'part-of'))),
    _node(_E, 'bombastic-laser-cnc', 'Bombastic Laser CNC',
          deps=('wax-materials', 'lasis',
                'precision-laser-apparatus', 'open-source-hardware'),
          description='Laser melt/ablate wax voxels (BLCNC_PLAN). '
                      'The REAL device requires the Precision Laser '
                      'Apparatus.',
          cross=((_S, 'wax-nanocomposite-supply', 'supplied-by'),)),
    _node(_E, 'lasis', 'LASiS nanoparticle synthesis',
          deps=('precision-laser-apparatus',),
          description='Laser Ablation Synthesis in Solution — the '
                      'key nanoparticle-making technology (msci-20 '
                      'family). Its output stream is the '
                      'nanoparticle SUPPLY tracked in the Raw '
                      'Supply Chain tree.',
          cross=((_S, 'nanoparticle-supply', 'produces'),)),
    _node(_E, 'precision-laser-apparatus',
          'Precision Laser Apparatus',
          deps=('expandable-dielectrics',),
          description='Modulatable precision laser optics (ETL '
                      'focal control) — required by BOTH the real '
                      'BLCNC and LASiS. Built on dielectrics that '
                      'can be modified to expand/contract.'),
    _node(_E, 'expandable-dielectrics',
          'Tunable expansion dielectrics',
          description='Dielectric materials modifiable to '
                      'expand/contract — the actuation basis for '
                      'the Precision Laser Apparatus.'),
    _node(_E, 'vacuum-pump', 'Open-source vacuum pump',
          description='Prerequisite for the PVD chamber (and the '
                      'BLCNC near-vacuum melt extraction). See '
                      'OSPVD_ROADMAP.md.'),
    _node(_E, 'piezoelectrics', 'Piezoelectric sputter materials',
          description='Materials that can act as piezoelectronics '
                      '— enable the sputter the PVD deposition '
                      'needs. See OSPVD_ROADMAP.md.'),
    _node(_E, 'ceramics-composites', 'Ceramics + composites',
          description='Ceramics/geopolymer families in the '
                      'materials basis.'),
    _node(_E, 'electromagnetic-systems', 'Electromagnetic systems',
          deps=('ceramics-composites',),
          description='Ferrite/magnetics + electromagnetic '
                      'hardware, filled by the mag arc: cast '
                      'magnetic composites (msci ferrite ladder, '
                      'mu ~1.7-2.5) -> reluctance circuits + '
                      'slot-matrix selective mortar -> the M0-M3 '
                      'motor ladder (Lavet clock control case; '
                      'dual-stator axial flux = the §2d end goal). '
                      'ESCALATION = cast (T0) -> lapped (T1) -> '
                      'fired-to-ceramic (Table 8.8, the mu rung) '
                      '-> sintered hexaferrite (cone 8-10). Hard '
                      'magnets from POTTERY CHEMICALS (§1b): the '
                      'pigment-channel Fe2O3 hunt closed '
                      '2026-07-30 at 2.34/kg — feed ~2.9/kg. '
                      'Named data gaps ride data_deps: measured '
                      'B-H curves for OUR casts (the inductance/'
                      'hall QA rows are how they get measured).',
          data_deps=('bh-curve-geopolymer-ferrite-cast',
                     'bh-curve-sintered-hexaferrite-own')),
    _node(_E, 'open-source-hardware', 'Open-source hardware',
          description='MCU+FPGA stack, safety MCU, hwsim digital '
                      'twins.'),
    _node(_E, 'computational-methods', 'Computational methods',
          description='The Polari framework itself: FEM/DFT/MD/meso '
                      'engines, no-code, simulation composition.'),
    _node(_E, 'os-pvd', 'Open-Source PVD',
          deps=('vacuum-pump', 'piezoelectrics'),
          description='PVD physics: make the wax, deposit '
                      'sol-gel/CNT into laser-cut wax masks. Its '
                      'OWN roadmap (OSPVD_ROADMAP.md): vacuum pump '
                      'and piezo sputter materials are '
                      'prerequisites.',
          cross=((_S, 'sol-gel-supply', 'supplied-by'),)),
    _node(_E, 'blcnc-p1-ideal-melt-voxel',
          'P1 Ideal melt-voxel proof',
          deps=('bombastic-laser-cnc', '3d-printing'),
          description='Prove melt-voxel physics under MOST IDEAL '
                      'conditions; gates = Single Melt Action '
                      'Metrics (leakage≈0).'),
    _node(_E, 'blcnc-p2-theoretical-chip', 'P2 Theoretical chip',
          deps=('blcnc-p1-ideal-melt-voxel', 'os-pvd'),
          description='PVD + verified melt-voxel cycle → smallest '
                      'possible device; prove microchips possible '
                      'by calculation.'),
    _node(_E, 'blcnc-p31-stochastic-materials',
          'P3.1 Stochastic materials priors',
          deps=('os-pvd',),
          description='Guess stochastic nanocomposite definitions '
                      'from existing PVD/CVD knowledge.'),
    _node(_E, 'blcnc-p3-feasible-production',
          'P3 Feasible production',
          deps=('os-pvd', 'blcnc-p2-theoretical-chip',
                'blcnc-p31-stochastic-materials'),
          description='What nanocomposites are actually producible '
                      '+ their stochastic materials (locked by '
                      'OS-PVD).'),
    _node(_E, 'blcnc-p4-hardware', 'P4 BLCNC hardware',
          deps=('bombastic-laser-cnc', 'open-source-hardware'),
          description='Laser fleet + ETL + gantry + FPGA + safety '
                      'in the hwsim twin; aluminum heat-calibration '
                      'voxels.'),
    _node(_E, 'blcnc-p5-microfab-device',
          'P5 Combined microfab device',
          deps=('blcnc-p3-feasible-production', 'blcnc-p4-hardware'),
          description='The all-in-one BLCNC+PVD microfab device.'),
    # ---- Raw Supply Chain (SHELLS: containers, not the work) -----
    _node(_S, 'aquaponics', 'Aquaponics / Household nutrition',
          description='Self-watering pots, FEM hydraulics, '
                      'vermicompost, plant growth, harvest→meal '
                      'nutrients, tanks.'),
    _node(_S, 'agroforestry', 'Agroforestry',
          description='Tree/crop system layer over the plant '
                      'morphology model. Shell — module not built '
                      'yet.'),
    _node(_S, 'biomining', 'Biomining / Bioextraction',
          description='Bacteria/algae extraction → product '
                      'variants.'),
    _node(_S, 'carbon-management', 'Carbon management',
          description='Photobioreactor decarbonization + the '
                      'unifying carbon/materials/food ledger.'),
    _node(_S, 'nanoparticle-supply', 'Nanoparticle supply',
          description='The supply stream of nanoparticles as a RAW '
                      'MATERIAL (volumes, sources, feedstocks) — '
                      'produced by LASiS in the Electronics tree. '
                      'Shell — supply module not built yet.',
          cross=((_E, 'lasis', 'produced-by'),)),
    _node(_S, 'cnt-supply', 'Carbon nanotube supply',
          description='Raw CNT supply stream — produced by the '
                      'CO-reduction route in the Electronics tree. '
                      'Shell.',
          cross=((_E, 'cnt-co-reduction', 'produced-by'),)),
    _node(_S, 'cnt-supply-p-doped', 'p-doped CNT supply',
          deps=('cnt-supply',),
          description='p-doped CNTs as their own raw-material '
                      'stream (semiconductor substrate). Shell.',
          cross=((_E, 'battery-semiconductors', 'consumed-by'),)),
    _node(_S, 'cnt-supply-n-doped', 'n-doped CNT supply',
          deps=('cnt-supply',),
          description='n-doped CNTs as their own raw-material '
                      'stream (semiconductor substrate). Shell.',
          cross=((_E, 'battery-semiconductors', 'consumed-by'),)),
    _node(_S, 'silicon-supply', 'Raw silicon supply',
          description='Raw / metallurgical-grade silicon as the '
                      'base of the grade-scale. Shell.'),
    _node(_S, 'silicon-supply-pv-grade', 'PV-grade silicon supply',
          deps=('silicon-supply',),
          description='PV-grade silicon — first stop down the '
                      'grade-scale (refined by the Electronics '
                      'tree\'s silicon-refinement tech). Shell.',
          cross=((_E, 'silicon-refinement', 'produced-by'),)),
    _node(_S, 'silicon-supply-semiconductor-grade',
          'Semiconductor-grade silicon supply',
          deps=('silicon-supply-pv-grade',),
          description='Semiconductor-grade silicon — the far end '
                      'of the grade-scale. Shell.',
          cross=((_E, 'silicon-refinement', 'produced-by'),
                 (_E, 'battery-semiconductors', 'consumed-by'))),
    _node(_S, 'silicon-supply-commercial-wafer', 'Commercial silicon wafer supply (undoped)',
          description='Bought undoped silicon wafers - the short-term feedstock of solid-source doping (Dustin '
                      '2026-12-08: "will in the short term only be feasible from commercial feedstock"). Our own '
                      'wafers come much later, down the silicon grade-scale. Shell.',
          cross=((_E, 'silicon-solid-source-doping', 'consumed-by'),)),
    _node(_S, 'silicon-supply-solid-source-doped', 'Solid-source-doped silicon supply (p / n / pn wafers)',
          deps=('silicon-supply-commercial-wafer',),
          description='p-type, n-type and p/n silicon wafers made by solid-source diffusion doping - the '
                      'solid-source semiconductor materials (feedstocks silicon@wafer-p / -n / -pn). Shell.',
          cross=((_E, 'silicon-solid-source-doping', 'produced-by'),
                 (_E, 'battery-semiconductors', 'consumed-by'))),
    # arc ssb: battery feedstock streams
    _node(_S, 'na-beta-alumina-supply', 'Sodium beta-alumina supply',
          deps=('soda-ash-supply',),
          description='The made electrolyte as a stream (alumina + a sodium source + a stabiliser, to cite). Shell.',
          cross=((_E, 'na-beta-alumina-electrolyte', 'produced-by'),)),
    _node(_S, 'soda-ash-supply', 'Soda ash (sodium carbonate) supply',
          description='Abundant sodium source (a supplychain price row soda-ash exists). Shell.',
          cross=((_E, 'na-beta-alumina-electrolyte', 'consumed-by'),)),
    _node(_S, 'sodium-metal-supply', 'Sodium metal supply',
          description='The molten-sodium anode of Na-S / ZEBRA cells. How sodium metal is made (route, machines) is '
                      'to be cited - a feedstock-making process of its own. Shell.',
          cross=((_E, 'sodium-sulfur-cell', 'consumed-by'), (_E, 'sodium-metal-halide-cell', 'consumed-by'))),
    _node(_S, 'sulfur-supply', 'Sulfur supply',
          description='The cathode of the sodium-sulfur cell (abundant). Shell.',
          cross=((_E, 'sodium-sulfur-cell', 'consumed-by'),)),
    _node(_S, 'lithium-recycling-supply', 'Recycled lithium supply',
          deps=('lithium-supply',),
          description='Lithium recovered from spent cells / scrap: an accepted origin alongside commercial feedstock '
                      '(Dustin 2026-12-08). Recovery route and machines to cite (orl recycled origin, D-orl-17/20). '
                      'Shell.',
          cross=((_E, 'thin-film-solid-state-battery', 'consumed-by'),)),
    _node(_S, 'rock-sand-supply', 'Rock / sand supply (thermal storage beds)',
          description='The FIRST hot-storage medium (Dustin 2026-12-08). Abundant; rock type / grain size and '
                      'cycling limits (cracking) to cite. Shell.',
          cross=((_E, 'thermal-storage-hot', 'consumed-by'),)),
    _node(_S, 'nitrate-salt-supply', 'Nitrate salt supply (NaNO3 / KNO3) - later',
          description='The molten-salt heat-storage medium used in concentrated solar plants (composition, limits: '
                      'to cite). Shell.',
          cross=((_E, 'thermal-storage-hot', 'consumed-by'),)),
    _node(_S, 'lithium-supply', 'Lithium supply',
          description='For LiPON / PEO / Li-ion (the lightweight batteries). Lithium IS rare (~20 ppm crust). Dustin '
                      '2026-12-08: commercial feedstock AND recycled are both fine (lithium-recycling-supply); end '
                      'goal is sodium (NaPON) once proven. Sodium for grid-scale. Shell.',
          cross=((_E, 'lipon-thin-film-electrolyte', 'consumed-by'),
                 (_E, 'peo-ceramic-electrolyte', 'consumed-by'))),
    _node(_S, 'sol-gel-supply', 'Sol-gel supply',
          description='Sol-gel precursors/coatings as a critical '
                      'raw material (the OS-PVD deposition feed). '
                      'Shell.',
          cross=((_E, 'os-pvd', 'supplies'),)),
    _node(_S, 'geopolymer-composite-supply',
          'Geopolymer composite supply',
          description='Geopolymer composites as a critical raw '
                      'material (msci ceramics/geopolymer family '
                      'carries the theory). Shell.'),
    _node(_S, 'wax-supply', 'Wax supply',
          description='Wax as a critical raw material — bio + '
                      'synthetic source routes (waxsupply module).',
          cross=((_E, 'wax-materials', 'supplies'),
                 (_E, '3d-printing', 'supplies'))),
    _node(_S, 'wax-nanocomposite-supply',
          'Wax nanocomposite layer supply',
          deps=('wax-supply', 'nanoparticle-supply'),
          description='Wax + nanoparticle composite LAYERS as their '
                      'own raw-material stream (the 7 msci recipes; '
                      'recipe 7 = the BLCNC sim target). Shell for '
                      'the supply side.',
          cross=((_E, 'bombastic-laser-cnc', 'supplies'),)),
    # ---- Open Source Economy & Politics (SHELLS) -----------------
    _node(_P, 'judicial-systems', 'Judicial systems',
          description='Addressing judicial issues: court cases as '
                      'no-code rows, democratic proofs, term '
                      'competition.'),
    _node(_P, 'policy-tracking', 'Policy tracking',
          description='Policies passed: legislation tracking, cost '
                      'of living evidence, accountability '
                      'scorecards.'),
    _node(_P, 'business-logic-models', 'Business-logic models',
          description='Business logic for the particular kinds of '
                      'businesses the baseline needs (scale ladder: '
                      'one-person → unit-economy).',
          cross=((_E, '3d-printing', 'applies-to'),)),
    _node(_P, 'micro-business-tailoring', 'Micro-business tailoring',
          deps=('business-logic-models',),
          description='Efficiency + technology tailored so each '
                      'business can be AS SMALL AS POSSIBLE. Shell '
                      '— module not built yet.'),
    # ── tree-1: Electric Motors — the topology ladder ──────────────
    _node(_MO, 'm0-lavet-stepper', 'M0 — Lavet clock stepper',
          description='The control case, now a COMPLETE PRODUCT '
                      '(clock-lavet-m0b): one coil, PM rotor, '
                      'asymmetric gap, 1 Hz pulses. Bench '
                      'campaign pending — the W2 build+measure is '
                      'the rung\'s remaining act.',
          cross=((_E, 'electromagnetic-systems', 'theory'),)),
    _node(_MO, 'drive-electronics',
          'Sequenced drive electronics',
          description='PWM + phase sequencing (the simplefoc '
                      'profile is seeded). M1 upward needs it; '
                      'the brushed variant exists to NOT need it.',
          cross=((_E, 'battery-semiconductors', 'builds-on'),)),
    _node(_MO, 'm1-switched-reluctance',
          'M1 — switched reluctance (6s/4p)',
          deps=('m0-lavet-stepper', 'drive-electronics'),
          description='NO permanent magnet: sequenced soft poles, '
                      'position by step counting — a stepper\'s '
                      'cousin, the printer-axis motor. The most '
                      'mu-hungry topology: wants the galvanized '
                      'bio-steel stator (mu~2000), not our mu~2 '
                      'castings.',
          cross=((_M, 'galvanized-bio-steel', 'requires'),)),
    _node(_MO, 'm2-pm-rotor', 'M2 — PM-rotor motor (BLDC-style)',
          deps=('m0-lavet-stepper', 'drive-electronics'),
          description='Continuous rotation from the pressed-'
                      'ferrite capability the M0 bench '
                      'demonstrates. Electronic commutation.',
          cross=((_E, 'ceramics-composites', 'builds-on'),)),
    _node(_MO, 'm2b-brushed-pm-dc', 'M2b — brushed PM-DC',
          deps=('m2-pm-rotor',),
          description='PM stator + wound rotor + COMMUTATOR: the '
                      'no-electronics power motor (battery, '
                      'switch, done) — the drill\'s natural '
                      'heart. Its blocker is honest and '
                      'mechanical: making brushes and a '
                      'commutator that last.',
          cross=((_MT, 'firebrick-furnace', 'enabled-by'),)),
    _node(_MO, 'm3-axial-flux', 'M3 — dual-stator axial flux',
          deps=('m2-pm-rotor',),
          description='The seeded end goal: two working gaps, '
                      'real torque density — the traction '
                      'topology. Needs laminated/bio-steel '
                      'magnetics at scale and kW electronics.',
          cross=((_M, 'galvanized-bio-steel', 'requires'),)),
    _node(_MO, 'traction-inverter', 'kW traction inverter',
          deps=('drive-electronics',),
          description='The kW-class power electronics rung M3 '
                      'traction waits on. Named early so the '
                      'train does not pretend it away.',
          cross=((_E, 'battery-semiconductors', 'requires'),)),
    # tta-1c (Dustin 2026-12-08: "for solenoid yes, for a solenoid specific clock no, that is just a sample not a core
    # technology"). The impulse clock is a SAMPLE use, not a node.
    _node(_MO, 'solenoid-actuator', 'Solenoid (linear electromagnetic actuator)',
          description='A wound coil pulling a ferromagnetic plunger: the simplest electromagnetic actuator (latches, '
                      'valves, impulse drives). Generated designs: latch-12v-6mm (r2 + FDM variants) and '
                      'demo-24v-40mm in materialsScience.solenoid_geometry (code, not yet rows); multiphysics runs '
                      'show the latch r2 works and the demo fails hot. Sample use: the impulse clock (not a node). '
                      'Shell.',
          cross=((_E, 'electromagnetic-systems', 'theory'),)),
    # ── tree-1: Manufacturing Devices — the bootstrap chain ────────
    _node(_DV, 'm0-wall-clock', 'M0 wall clock (the product)',
          description='COMPLETE as a product with two sourcing '
                      'routes, workflows and the sell loop; the '
                      'bench campaign turns it measured. The '
                      'practice run for everything below.',
          cross=((_MO, 'm0-lavet-stepper', 'powered-by'),)),
    _node(_DV, 'wax-3d-printer', 'Wax 3D printer',
          deps=('m0-wall-clock',),
          description='THE bootstrap device: 3-4 identical M1 '
                      'axis motors + an auger drive, and it '
                      'PRINTS THE WAX MOLDS that cast the next '
                      'motors\' parts (bizops mold strategy '
                      '\'wax-printed\'). First real batch build.',
          cross=((_MO, 'm1-switched-reluctance', 'powered-by'),
                 (_E, '3d-printing', 'realizes'))),
    _node(_AS, 'shelving-unit', 'Shelving unit (printed + bought hardware)',
          description='The shelf unit from sub-assemblies: printed three-way corners, bought fasteners, '
                      'step-proved assembly with generated jigs and the assembly video (goal A). Design id '
                      'shelf-unit-three-way (shelving module, mech-parametric-assembly). Shell (tta-1c).',
          cross=((_E, '3d-printing', 'made-by'),)),
    _node(_DV, 'crucible-hoist', 'Crucible hoist + pour array',
          deps=('wax-3d-printer',),
          description='Safety-first foundry lift: modest M2 winch '
                      'through a SELF-LOCKING worm stage + pulley '
                      'advantage — power-off holding by GEOMETRY, '
                      'not by a brake. Opens the melt-and-pour '
                      'loop the metal parts need.',
          cross=((_MO, 'm2-pm-rotor', 'powered-by'),
                 (_MT, 'steelmaking-furnace', 'enables'))),
    _node(_DV, 'handheld-drill-driver',
          'Handheld drill / screwdriver',
          deps=('crucible-hoist',),
          description='The average-person power tool: M2b brushed '
                      'motor + two-stage PLANETARY reduction '
                      '(gr-6 algebra: ~20-60:1 to the chuck) + a '
                      'torque clutch. Sits after the hoist '
                      'because commutator and gear metals want '
                      'the foundry open.',
          cross=((_MO, 'm2b-brushed-pm-dc', 'powered-by'),)),
    _node(_DV, 'miniature-traction-unit',
          'Per-axle traction unit (~100 W)',
          deps=('handheld-drill-driver',),
          description='THE BUILDING BLOCK, not just a bridge '
                      '(dt-1): the train is N of these — one per '
                      'axle — coordinated. Continuous traction at '
                      'survivable scale; failures cost a coil not '
                      'a crash; batch manufacture of identical '
                      'units is exactly what the sell-iterate '
                      'loop matures.',
          cross=((_MO, 'm2-pm-rotor', 'powered-by'),)),
    _node(_DV, 'electric-train-engine', 'Electric train engine',
          deps=('miniature-traction-unit',),
          description='DISTRIBUTED TRACTION (dt-1): one motor per '
                      'axle, scaled by adding axles — the '
                      'per-motor threshold falls toward the '
                      '~100 W unit AND all-driven axles raise the '
                      'ADHESION ceiling (weight on driven wheels '
                      'is the cap; the real reason locomotives '
                      'are built this way). Push per-unit '
                      'capability regardless. What stays hard, '
                      'named: coordinating N drives, distributing '
                      'power, manufacturing N identical units. '
                      'The sweep: /api/motors/'
                      'distributed-traction.',
          cross=((_MO, 'm3-axial-flux', 'powered-by'),
                 (_MO, 'traction-inverter', 'requires'))),

]

SEED_TECH_SEGMENT_ASSIGNMENTS = [
    # ---- Electronics / Microelectronics --------------------------
    _theory(_E, 'wax-materials', 'materialsScience'),
    _theory(_E, 'wax-materials', 'waxsupply'),
    _theory(_E, '3d-printing', 'Wax-3D-Printing'),
    _theory(_E, 'filament-formulation', 'materialsScience'),
    _theory(_E, 'carbon-nanotubes', 'materialsScience'),
    _theory(_E, 'cnt-co-reduction', 'cntproduction'),
    _theory(_E, 'battery-semiconductors', 'electrodevice'),
    _theory(_E, 'battery-semiconductors', 'materialsScience'),
    _theory(_E, 'silicon-refinement', 'siliconrefinement'),
    _theory(_E, 'bombastic-laser-cnc', 'blcnc'),
    _theory(_E, 'lasis', 'materialsScience'),
    _theory(_E, 'lasis', 'blcnc'),
    _theory(_E, 'precision-laser-apparatus', 'precisionlaser'),
    _theory(_E, 'expandable-dielectrics', 'materialsScience'),
    _theory(_E, 'vacuum-pump', 'vacuumpump'),
    _theory(_E, 'piezoelectrics', 'materialsScience'),
    _theory(_E, 'ceramics-composites', 'materialsScience'),
    _theory(_E, 'electromagnetic-systems', 'materialsScience'),
    _theory(_E, 'electromagnetic-systems', 'electrodevice'),
    # mag-8: the mag-arc modules ARE this node's theory substrate
    _theory(_E, 'electromagnetic-systems', 'magnetics'),
    _theory(_E, 'electromagnetic-systems', 'motors'),
    _theory(_E, 'open-source-hardware', 'hwdigital'),
    _theory(_E, 'open-source-hardware', 'hwfpga'),
    _theory(_E, 'open-source-hardware', 'grpcbridge'),
    _theory(_E, 'computational-methods', 'simulations'),
    _theory(_E, 'computational-methods', 'matrices'),
    _theory(_E, 'computational-methods', 'polariNoCode'),
    _theory(_E, 'os-pvd', 'ospvd'),
    _theory(_E, 'blcnc-p1-ideal-melt-voxel', 'blcnc'),
    _theory(_E, 'blcnc-p1-ideal-melt-voxel', 'Wax-3D-Printing'),
    _theory(_E, 'blcnc-p2-theoretical-chip', 'ospvd'),
    _theory(_E, 'blcnc-p2-theoretical-chip', 'blcnc'),
    _theory(_E, 'blcnc-p31-stochastic-materials', 'materialsScience'),
    _theory(_E, 'blcnc-p31-stochastic-materials', 'blcnc'),
    _theory(_E, 'blcnc-p3-feasible-production', 'blcnc'),
    _theory(_E, 'blcnc-p4-hardware', 'grpcbridge'),
    _theory(_E, 'blcnc-p4-hardware', 'hwfpga'),
    _theory(_E, 'blcnc-p4-hardware', 'blcnc'),
    _theory(_E, 'blcnc-p5-microfab-device', 'blcnc'),
    # ---- Raw Supply Chain (what exists counts; shells stay gaps) -
    _theory(_S, 'aquaponics', 'aquaponics'),
    _theory(_S, 'aquaponics', 'nutrition'),
    _theory(_S, 'aquaponics', 'tanks'),
    _theory(_S, 'aquaponics', 'plant_morphology'),
    _theory(_S, 'agroforestry', 'plant_morphology'),
    _theory(_S, 'agroforestry', 'agroforestry'),
    _theory(_S, 'biomining', 'biomining'),
    _theory(_S, 'carbon-management', 'microalgae'),
    _theory(_S, 'carbon-management', 'supplychain'),
    _theory(_S, 'nanoparticle-supply', 'nanoparticlesupply'),
    _theory(_S, 'cnt-supply', 'cntsupply'),
    _theory(_S, 'cnt-supply-p-doped', 'cntsupply'),
    _theory(_S, 'cnt-supply-n-doped', 'cntsupply'),
    _theory(_S, 'silicon-supply', 'siliconsupply'),
    _theory(_S, 'silicon-supply-pv-grade', 'siliconsupply'),
    _theory(_S, 'silicon-supply-semiconductor-grade',
            'siliconsupply'),
    _theory(_S, 'sol-gel-supply', 'solgelsupply'),
    _theory(_S, 'geopolymer-composite-supply', 'materialsScience'),
    _theory(_S, 'geopolymer-composite-supply', 'geopolymersupply'),
    _theory(_S, 'wax-supply', 'waxsupply'),
    _theory(_S, 'wax-nanocomposite-supply', 'materialsScience'),
    _theory(_S, 'wax-nanocomposite-supply', 'waxnanosupply'),
    # ---- Open Source Economy & Politics --------------------------
    _theory(_P, 'judicial-systems', 'polariNoCode'),
    _theory(_P, 'judicial-systems', 'scorecard'),
    _theory(_P, 'policy-tracking', 'scorecard'),
    _theory(_P, 'policy-tracking', 'dmvdata'),
    _theory(_P, 'business-logic-models', 'techtree'),
    _theory(_P, 'micro-business-tailoring', 'microbusiness'),
]

#: tt-6 worked examples on the electronics 3d-printing node — REAL
#: rows, HONEST state: sim-proven printer, unevidenced business
#: model + policy. Their gaps name exactly what makes them real.
SEED_REAL_ARTIFACTS = [{
    'name': 'waxprinter-v1',
    'cad_ref': 'waxprint device parts (wp-1..8)',
    'hardware_design_ref': 'two-zone melt + safety interlock design',
    'proven': False,
    'evidence_json': '[]',
    'commercial_route_json': '{}',
    'self_manufacture_route_json': _json.dumps({
        'guide': 'waxprint module: pellet-fed auger-screw design, '
                 'movement patterns, print-recipe optimizer',
        'status': 'sim-proven only — no physical build yet'}),
    'notes': 'Real segment completes when a physical printer is '
             'proven and the commercial route is documented.',
}]

SEED_BUSINESS_MODELS = [{
    'name': 'one-person-printfarm',
    'scale': 'one-person',
    'policies_json': _json.dumps([
        'print-to-order from the open recipe catalog',
        'source pellets via the waxsupply routes']),
    'unit_economics_json': '{}',
    'self_sustaining': False,
    'evidence_json': '[]',
    'notes': 'First rung of the scale ladder for 3D printing.',
}]

SEED_POLICY_DEFINITIONS = [{
    'name': 'open-hardware-procurement',
    'policy': 'public procurement preference for open-hardware '
              'devices with documented self-manufacture routes',
    'effect': 'increase',
    'target_business_model': 'one-person-printfarm',
    'evidence_json': '[]',
    'notes': 'Needs outcome evidence before the politics segment '
             'counts it done.',
}]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    {'name': f'{_E}/3d-printing:real:waxprinter-v1',
     'tech_node': f'{_E}/3d-printing', 'tree_name': _E,
     'segment_kind': 'real', 'ref_name': 'waxprinter-v1',
     'notes': ''},
    {'name': f'{_E}/3d-printing:business:one-person-printfarm',
     'tech_node': f'{_E}/3d-printing', 'tree_name': _E,
     'segment_kind': 'business', 'ref_name': 'one-person-printfarm',
     'notes': ''},
    {'name': f'{_E}/3d-printing:politics:'
             'open-hardware-procurement',
     'tech_node': f'{_E}/3d-printing', 'tree_name': _E,
     'segment_kind': 'politics',
     'ref_name': 'open-hardware-procurement', 'notes': ''},
]

# ── tta-1 (Dustin 2026-12-08 "go ahead" on binding mechanical / assembly / electronics to the trees) ──────────────
# A RealArtifact per engineered design: hardware_design_ref is the class-qualified design row, which the
# engineered_items rules match (the item shows its tech nodes). proven stays False until physical evidence.
# The evidence list carries the ACCOUNTABILITY entry (MULTIPHYSICS_ENGINE_PLAN §2.12 AP1-AP9): no per-design AP
# grading exists yet, so every entry reads 'unassessed' with what would grade it - never a guessed level.
def _ap_unassessed(design):
    return _json.dumps([{'kind': 'accountability', 'ap_reached': 'unassessed',
                         'basis': 'no study-level AP grading recorded for this design yet (MPE plan §2.12)',
                         'next_point': 'AP1 physics stated on its studies', 'verification_runs': 0,
                         'design': design}])


def _tta_artifact(name, qualified, design, commercial=None, local=None, notes=''):
    return {'name': name, 'cad_ref': '', 'hardware_design_ref': qualified, 'proven': False,
            'evidence_json': _ap_unassessed(design),
            'commercial_route_json': _json.dumps(commercial or {}),
            'self_manufacture_route_json': _json.dumps(local or {}), 'notes': notes}


def _tta_real(tree, node, artifact):
    return {'name': f'{tree}/{node}:real:{artifact}', 'tech_node': f'{tree}/{node}', 'tree_name': tree,
            'segment_kind': 'real', 'ref_name': artifact, 'notes': 'tta-1'}


_MD = 'motors.MotorDesignDefinition:'
SEED_REAL_ARTIFACTS += [
    _tta_artifact('clock-lavet-m0', _MD + 'clock-lavet-m0', 'clock-lavet-m0',
                  notes='The as-built M0: the physics control case for the Lavet stepper rung.'),
    _tta_artifact('clock-lavet-m0b', _MD + 'clock-lavet-m0b', 'clock-lavet-m0b',
                  commercial={'ref': 'motors.product_routes_seed (route commercial)', 'rows':
                              'SEED_M0B_PARTS + SEED_CLOCK_WORKFLOWS + m0-wall-clock-formula',
                              'status': 'documented; bought magnet wire + sintered magnet'},
                  local={'ref': 'motors.product_routes_seed (route pure-local)', 'rows':
                         'clock fire-parts / magnet-press / wire-draw / wind-assemble workflows',
                         'status': 'documented; gaps: W2 wire drawing, SrFe12O19 demonstration'},
                  notes='The wall-clock PRODUCT; QA gate qa-timekeeping-24h has no measured run yet.'),
    _tta_artifact('clock-assembly-m0', _MD + 'clock-assembly-m0', 'clock-assembly-m0',
                  notes='The whole M0 clock assembly (movement + hands).'),
    _tta_artifact('reluctance-6s4p-m1', _MD + 'reluctance-6s4p-m1', 'reluctance-6s4p-m1',
                  commercial={'ref': 'motors.m1_product_seed (m1-axis-drive, commercial route)',
                              'status': 'documented in the mp0 shapes'},
                  local={'ref': 'motors.m1_product_seed (m1-axis-drive, pure-local route)',
                         'status': 'documented; stator three-way fork (geopolymer / bio-steel / ferrite)'},
                  notes='M1 axis drive: the wax printer motor (4 per printer).'),
    _tta_artifact('ferrite-pm-m2', _MD + 'ferrite-pm-m2', 'ferrite-pm-m2',
                  commercial={'ref': 'motors.m2_product_seed (commercial route)',
                              'status': 'bought ferrite ring needs a PriceCitation - none yet'},
                  local={'ref': 'motors.m2_product_seed (pure-local route)',
                         'status': 'documented; press-sinter-magnetize SrFe12O19 (the M0 workflow)'},
                  notes='M2 hoist drive for the crucible hoist.'),
    _tta_artifact('dual-stator-axial-m3', _MD + 'dual-stator-axial-m3', 'dual-stator-axial-m3',
                  notes='M3: the end-goal traction topology; no product routes yet.'),
    _tta_artifact('voron-2.4-350', 'voron.PrinterDefinition:voron-2.4-350', 'voron-2.4-350',
                  notes='Voron 2.4 350 (sim twin). Open design; routes to document.'),
    _tta_artifact('voron-0.2-120', 'voron.PrinterDefinition:voron-0.2-120', 'voron-0.2-120',
                  notes='Voron 0.2 120 (sim twin). Open design; routes to document.'),
]

SEED_REAL_ARTIFACTS += [
    _tta_artifact('shelf-unit-three-way', 'shelving.ShelvingDesign:shelf-unit-three-way', 'shelf-unit-three-way',
                  notes='The shelf unit (goal A). ShelvingDesign rows are written when the design is run, so the '
                        'qualified ref resolves only after a run. Assembly proof + video: ASSEMBLY_STEP_PROOF_R1.md.'),
    _tta_artifact('solenoid-latch-12v-6mm-r2', 'materialsScience.solenoid_geometry:latch-12v-6mm-r2',
                  'latch-12v-6mm-r2',
                  notes='Works in simulation (2026-12-06 runs). The design lives in code (solenoid_geometry.DESIGNS), '
                        'not a row yet - mpe-18 everything-as-rows gap.'),
    _tta_artifact('solenoid-demo-24v-40mm', 'materialsScience.solenoid_geometry:demo-24v-40mm', 'demo-24v-40mm',
                  notes='Fails hot in simulation (2026-12-06): a recorded negative result, kept bound so it is seen.'),
]

# tta-1b (Dustin 2026-12-08: "Software should be able to be marked as done"): records for the compute-lod tool
# refs (computelod_seed real segments, untouched). proven = a recorded Polari run used it (evidence names the
# committed report + the version it printed); licence read from the upstream licence file on 2026-12-08 (URL kept).
# Tools with no run yet stay unproven; standards wait for a cited spec reference.
_LOD = 'computelod/initialData/'


def _sw(name, kind, runs=(), source='', licence='', licence_ref='', notes=''):
    route = {k: v for k, v in (('source', source), ('licence', licence), ('licence_ref', licence_ref)) if v}
    return {'name': name, 'artifact_kind': kind, 'cad_ref': '', 'hardware_design_ref': '', 'proven': bool(runs),
            'evidence_json': _json.dumps([{'kind': 'run', 'report': _LOD + r, 'version': v} for r, v in runs]),
            'commercial_route_json': '{}', 'self_manufacture_route_json': _json.dumps(route),
            'notes': notes or 'tta-1b'}


_GH = 'https://raw.githubusercontent.com/'
SEED_REAL_ARTIFACTS += [
    _sw('riscv-gnu-toolchain', 'software', [('lod1/report.json', 'riscv64-unknown-elf-gcc 13.2.0')],
        'https://github.com/riscv-collab/riscv-gnu-toolchain', 'mixed: BSD (newlib), GPL (binutils/gcc), LGPL-2.1 (glibc)',
        _GH + 'riscv-collab/riscv-gnu-toolchain/master/LICENSE'),
    _sw('gcc', 'software', [('lod1/report.json', 'riscv64-unknown-elf-gcc 13.2.0')], 'https://gcc.gnu.org',
        'GPL-3.0-or-later WITH GCC-exception-3.1', 'https://gcc.gnu.org/git/?p=gcc.git;a=blob_plain;f=COPYING3;hb=HEAD'),
    _sw('binutils', 'software', [('lod1/add.objdump', 'objdump (riscv64-unknown-elf)')],
        'https://sourceware.org/binutils/', 'GPL-3.0',
        'https://sourceware.org/git/?p=binutils-gdb.git;a=blob_plain;f=COPYING3;hb=HEAD'),
    _sw('Yosys', 'software', [('lod1/report.json', 'Yosys 0.33 (git sha1 2584903a060)'),
                              ('lod2/report.json', 'Yosys 0.33 (polari-eda-tools:noble)')],
        'https://github.com/YosysHQ/yosys', 'ISC', _GH + 'YosysHQ/yosys/main/COPYING'),
    _sw('Icarus Verilog', 'software', [('lod1/report.json', 'Icarus Verilog 12.0 (stable)')],
        'https://github.com/steveicarus/iverilog', 'GPL-2.0', _GH + 'steveicarus/iverilog/master/COPYING'),
    _sw('PicoRV32', 'software', [('lod1/report.json', 'picorv32.v (cited lines)')],
        'https://github.com/YosysHQ/picorv32', 'ISC', _GH + 'YosysHQ/picorv32/main/COPYING'),
    _sw('OpenSTA', 'software', [('lod2/report.json', 'sta 3.1.0'), ('lod3/pnr/pnr_report.json', 'sta 3.1.0')],
        'https://github.com/parallaxsw/OpenSTA', 'GPL-3.0-or-later', _GH + 'The-OpenROAD-Project/OpenSTA/master/LICENSE',
        notes='tta-1b; contributors sign a CLA; Parallax also sells a separate commercial licence'),
    _sw('SKY130 / open PDK', 'software', [('lod2/report.json', 'sky130_fd_sc_hd__tt_025C_1v80.lib')],
        'https://github.com/google/skywater-pdk', 'Apache-2.0', _GH + 'google/skywater-pdk/main/LICENSE'),
    _sw('SKY130 libraries', 'software', [('lod2/report.json', 'sky130_fd_sc_hd')],
        'https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd', 'Apache-2.0',
        _GH + 'google/skywater-pdk-libs-sky130_fd_sc_hd/main/LICENSE'),
    _sw('ngspice', 'software', [('lod2/compare_report.json', 'ngspice-46'), ('lod3/devices_report.json', 'ngspice-46'),
                                ('lod4/devices_report.json', 'ngspice-46')],
        'https://ngspice.sourceforge.io', 'BSD-3-Clause (some files LGPL-2.0 / MPL-2.0 / GPL-2.0+)',
        'https://sourceforge.net/p/ngspice/ngspice/ci/master/tree/COPYING'),
    _sw('Magic', 'software', [('lod3/layout_report.json', 'magic 8.3.684 (polari-eda-tools:noble)'),
                              ('lod3/pnr/drc_lvs_report.json', 'magic 8.3.684')],
        'https://github.com/RTimothyEdwards/magic', 'permissive UC Regents notice (HPND-like)',
        _GH + 'RTimothyEdwards/magic/master/LICENSE'),
    _sw('OpenROAD', 'software', [('lod3/pnr/pnr_report.json', 'OpenROAD-flow-scripts openroad/orfs:26Q3-651-gbc334a4aa')],
        'https://github.com/The-OpenROAD-Project/OpenROAD', 'BSD-3-Clause',
        _GH + 'The-OpenROAD-Project/OpenROAD/master/LICENSE'),
    _sw('OpenVAF/OSDI', 'software', [('lod2/cnt/report.json', 'OpenVAF-compiled VS model (cntfet.custom.cnt_osdi)')],
        'https://github.com/OpenVAF/OpenVAF-Reloaded', 'GPL-3.0', _GH + 'OpenVAF/OpenVAF-Reloaded/master/LICENSE',
        notes='tta-1b; original pascalkuthe/OpenVAF unsupported after 2023, OpenVAF-Reloaded is maintained'),
    # standards: used in recorded runs; done once a spec reference is cited
    _sw('ELF', 'standard', [('lod1/add.objdump', 'file format elf32-littleriscv')]),
    _sw('Liberty', 'standard', [('lod2/sta.tcl', 'read_liberty sky130_fd_sc_hd__tt_025C_1v80.lib')]),
    _sw('LEF', 'standard', [('lod3/report.json', 'LEF referenced by the layout flow')]),
    _sw('Verilog-A', 'standard', [('lod2/cnt/report.json', 'VS CNFET model compiled by OpenVAF')]),
] + [_sw(n, 'software') for n in ('ABC', 'BOOM', 'CVA6', 'Ibex', 'KLayout', 'OpenLane', 'Renode', 'Rocket',
                                  'VexRiscv', 'Verilator', 'clang', 'llvm/clang', 'nextpnr', 'spike')]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    _tta_real(_MO, 'm0-lavet-stepper', 'clock-lavet-m0'),
    _tta_real(_MO, 'm0-lavet-stepper', 'clock-lavet-m0b'),
    _tta_real(_DV, 'm0-wall-clock', 'clock-lavet-m0b'),
    _tta_real(_DV, 'm0-wall-clock', 'clock-assembly-m0'),
    _tta_real(_MO, 'm1-switched-reluctance', 'reluctance-6s4p-m1'),
    _tta_real(_DV, 'wax-3d-printer', 'waxprinter-v1'),
    _tta_real(_MO, 'm2-pm-rotor', 'ferrite-pm-m2'),
    _tta_real(_MO, 'm3-axial-flux', 'dual-stator-axial-m3'),
    _tta_real(_E, '3d-printing', 'voron-2.4-350'),
    _tta_real(_E, '3d-printing', 'voron-0.2-120'),
    _tta_real(_AS, 'shelving-unit', 'shelf-unit-three-way'),
    _tta_real(_MO, 'solenoid-actuator', 'solenoid-latch-12v-6mm-r2'),
    _tta_real(_MO, 'solenoid-actuator', 'solenoid-demo-24v-40mm'),
]

#: Framework module directories genuinely present in this image —
#: the theory substrate the done-test reads. tech_node_ref is the
#: module's PRIMARY placement hint (modules like materialsScience
#: serve several nodes via assignments). Name kept from tt-5 —
#: polariServer imports it.
SEED_OSEB_POLARI_MODULES = [
    _module('materialsScience', _E, 'wax-materials',
            'Materials basis: identities, scale levels, formulation '
            'searches, FEM/DFT/MD/meso engines, nanoparticle + CNT '
            '+ ceramics families.'),
    _module('waxsupply', _E, 'wax-materials',
            'Bio wax sources + supply routes.'),
    _module('magnetics', _E, 'electromagnetic-systems',
            'Magnetic materials + circuits: mag-2r roles/catalog/'
            'powders, MNA reluctance solve, slot-matrix selective '
            'mortar, field views.'),
    _module('motors', _E, 'electromagnetic-systems',
            'The M0-M3 motor ladder: designs w/ builder specs, '
            'Lavet clock control case, torque curves + parity, '
            'SimpleFOC drive rows, verification runs.'),
    _module('electrodevice', _E, 'battery-semiconductors',
            'Electronic devices: circuits, breadboards, '
            'semiconductor stack.'),
    _module('hwdigital', _E, 'open-source-hardware',
            'Digital hardware: iCE40 bitstream generation.'),
    _module('hwfpga', _E, 'open-source-hardware',
            'FPGA register maps as data + generated artifacts.'),
    _module('grpcbridge', _E, 'open-source-hardware',
            'Hardware bridges + hwsim digital twins.'),
    _module('simulations', _E, 'computational-methods',
            'Simulation definitions, runners, multi-scale '
            'compositions.'),
    _module('matrices', _E, 'computational-methods',
            'Matrix/equation definitions + executors.'),
    _module('mathshapes', _E, 'computational-methods',
            'Math-defined shapes: quadric/primitive/CSG, algorithmic '
            'modification, CAD import (the auger-shape variant '
            'substrate).'),
    _module('polariNoCode', _E, 'computational-methods',
            'No-code solution graphs + execution engine (incl. '
            'judicial CourtCase compilation).'),
    _module('aquaponics', _S, 'aquaponics',
            'Self-watering pots, FEM hydraulics, vermicompost, '
            'plant growth.'),
    _module('nutrition', _S, 'aquaponics',
            'Harvest→meal nutrients, household demand.'),
    _module('tanks', _S, 'aquaponics',
            'Freshwater/saltwater tank systems.'),
    _module('plant_morphology', _S, 'aquaponics',
            'Organ/root confinement plant model.'),
    _module('biomining', _S, 'biomining',
            'Bacteria/algae extraction → product variants.'),
    _module('microalgae', _S, 'carbon-management',
            'Photobioreactor decarbonization route.'),
    _module('supplychain', _S, 'carbon-management',
            'Unifying carbon/materials/food supply ledger.'),
    _module('dmvdata', _P, 'policy-tracking',
            'DMV cost-of-living source catalog + trust stack.'),
    _module('techtree', _P, 'business-logic-models',
            'Tech trees, business-model/policy definitions, '
            'completion rollups.'),
]

# ---------------------------------------------------------------------
# mtt-1 (MATERIALS_TECH_TREE_PLAN): the Materials Science tree. Three
# sub-domain hub nodes + the 9 core manufacturing materials + the
# encapsulation bridge. Materials OWN identity/simulation here and
# cross-ref (never edge) to the electronics tree (what consumes them),
# the supply tree (feedstock), keeping the engine boundary as the
# statistical/discrete cut. Data-only — no engine code.
# ---------------------------------------------------------------------

SEED_TECH_NODES += [
    # -- sub-domain hubs (the engine boundary, as membership deps) ----
    _node(_M, 'statistical', 'Statistical materials (pspp)',
          description='Identity is a DISTRIBUTION over motifs/phases '
                      '— amorphous, reactive, formulated. Engine: '
                      'pspp datasets/rules/windows/state-DAG/progress/'
                      'grader + gsp Q-groups/sampler/Debye halo.'),
    _node(_M, 'discrete', 'Discrete materials (crystal / particle)',
          description='Identity is a PRECISE structure or particle — '
                      'lattice, stoichiometric crystal, sized '
                      'nanoparticle. Engine: msci/ssp '
                      'CrystalStructureDefinition, lattice scenes, '
                      'phonons/elastic, pymatgen symmetry/XRD, '
                      'MD/meso.'),
    _node(_M, 'encapsulation',
          'Encapsulation (discrete -> safe statistical carrier)',
          deps=('discrete', 'statistical'),
          description='Refine a nanoparticle and lock it into a '
                      'wax/lipid composite carrier so it is safe to '
                      'transport/handle (no free-particle spill or '
                      'inhalation hazard). The transform EDGE '
                      'discrete->statistical; safety gating (release '
                      'windows, spill scenarios) is first-class here '
                      '(reuses pspp windows + ExposureScenario).',
          cross=((_E, 'lasis', 'consumes-output-of'),
                 (_S, 'nanoparticle-supply', 'consumes'))),
    # -- the 9 core manufacturing materials ---------------------------
    _node(_M, 'wax', 'Wax', deps=('statistical',),
          description='Bio/synthetic wax as a formulated material — '
                      'wax states + feedstock routes (Wax-3D-Printing '
                      'carries the print process in the electronics '
                      'tree).',
          cross=((_E, 'wax-materials', 'consumed-by'),
                 (_S, 'wax-supply', 'supplied-by'))),
    _node(_M, 'sol-gel', 'Sol-gel', deps=('statistical',),
          description='Alkoxide hydrolysis/condensation to a silica '
                      'gel — BUILT (mtt-2 sg-1..5 + sg-community): '
                      'alkoxide species library + pH catalysis-fork '
                      'and R-ratio gates as ThresholdReactionWindow '
                      'data, sol->gel->xerogel/aerogel state route, '
                      'acid/base fork through the gsp sampler/halo. '
                      'PLUS a community layer: alkoxide-FREE water-'
                      'glass + citrus-juice route, rice-husk / waste-'
                      'glass silica sources, PrecursorSource '
                      'accessibility tiers + the lab->common '
                      'substitution map. Numeric curves + water-glass '
                      'morphology fork refuse pending digitized '
                      'figures. WATERGLASS AS A MAKEABLE '
                      'INTERMEDIARY (src-5): production routes are '
                      'sourcing DATA (supplychain '
                      'sodium-silicate-solution-requirements — '
                      'hydrothermal sand+NaOH cited ~1.54/kg energy-'
                      'excluded, rice-husk-ash + waste-glass routes '
                      'as uncited gaps) and cascaded make-vs-buy '
                      'costing feeds the economy side; a first-class '
                      'waterglass-production node with edges is a '
                      'deliberate follow-up.',
          cross=((_E, 'os-pvd', 'consumed-by'),
                 (_S, 'sol-gel-supply', 'supplied-by')),
          data_deps=('silica-solgel-gel-time-vs-ph',
                     'silica-solgel-q-speciation-vs-time',
                     'silica-xerogel-shrinkage-vs-temperature',
                     'sodium-silicate-gel-morphology-vs-ph',
                     'ricehusk-silica-extraction-yield',
                     'citrus-juice-acid-content')),
    _node(_M, 'geopolymer', 'Geopolymer', deps=('statistical',),
          description='Alkali-activated aluminosilicate — FULL pspp '
                      'stack + gsp groups/sampler/Debye halo built '
                      '(GEOPOLYMER_STRUCTURE_SAMPLING_PLAN). The '
                      'carbon-negative layer starts here.',
          cross=((_E, 'ceramics-composites', 'consumed-by'),
                 (_S, 'geopolymer-composite-supply', 'supplied-by'))),
    _node(_M, 'glass', 'Glass', deps=('statistical',),
          description='Silicate glass — Maekawa alkali-silicate '
                      'Q-distribution curves LIVE (pspp glass mode). '
                      'REFINEMENT WINDOWS BUILT (mtt-2): viscosity '
                      'fixed points as data + exact VFT fit '
                      '(residual-honest), fining/forming/annealing '
                      'gates + devit-risk zone as banded windows. '
                      'VISCOUS SINTERING BUILT: Λ = ∫γ/(ηr)dt work '
                      'integral + Frenkel early stage + MS final '
                      'stage from a measured checkpoint; mid-stage ρ '
                      'refuses until the frit master curve is '
                      'digitized. Devit KINETICS refuse until the '
                      'TTT dataset arrives; crystallization hands '
                      'off to discrete.',
          cross=((_M, 'silicon', 'shares-network-with'),),
          data_deps=('soda-lime-viscosity-reference-points',
                     'soda-lime-devitrification-ttt',
                     'glass-frit-viscous-sintering-master-curve')),
    _node(_M, 'ceramics', 'Ceramics', deps=('statistical',),
          description='Green body -> debind -> sinter. Sintering '
                      'engine BUILT (mtt-2 Part B): analytic Master '
                      'Sintering Curve — work-of-sintering integral Θ '
                      'over a firing schedule + mean-field grain '
                      'growth, writing grain/pore/relative-density '
                      'onto L2 structure rows. HONEST SPLIT: Θ is '
                      'pure math; ρ(Θ) and the grain kinetics are '
                      'CALIBRATION DATA and refuse until a real '
                      'densification master curve is digitized (see '
                      'data gaps). The fired crystalline phase is a '
                      'discrete crystal seed.',
          cross=((_E, 'ceramics-composites', 'consumed-by'),
                 (_S, 'geopolymer-composite-supply', 'related-to')),
          data_deps=('alumina-densification-master-curve',
                     'silica-xerogel-shrinkage-vs-temperature',
                     'olivine-carbonation-sequestration')),
    _node(_M, 'solid-electrolytes', 'Solid electrolytes (ion hopping)', deps=('ceramics',),
          description='Ions hop between lattice sites over an activation barrier (Arrhenius in temperature). Traps: '
                      'electrostatic, defects, grain boundaries, interface accumulation (often reversible); new '
                      'compounds, cracking, phase change (hard to reverse). Model rows + cited activation energies '
                      'per electrolyte: to build (arc ssb). Shell.',
          cross=((_E, 'na-beta-alumina-electrolyte', 'theory-of'), (_E, 'nzsp-electrolyte', 'theory-of'))),
    _node(_M, 'aluminum', 'Aluminum', deps=('discrete',),
          description='fcc metal — crystal seed + phonons/elastic '
                      'LIVE (ssp). BLCNC heat-calibration voxels use '
                      'it.',
          cross=((_E, 'blcnc-p4-hardware', 'consumed-by'),)),
    _node(_M, 'silicon', 'Silicon', deps=('discrete',),
          description='Diamond-cubic — crystal seed + XRD + phonons '
                      'LIVE (ssp). Refinement grades (metallurgical '
                      '-> PV -> semiconductor) + doping = TODO.',
          cross=((_E, 'silicon-refinement', 'refined-by'),
                 (_S, 'silicon-supply', 'supplied-by'))),
    _node(_M, 'carbon-nanotubes', 'Carbon nanotubes',
          deps=('discrete',),
          description='Rolled-graphene tubes — DISCRETE identity; '
                      'needs a chirality/tube structure builder (no '
                      'CrystalStructureDefinition analog yet). '
                      'Production route + supply live in the other '
                      'trees.',
          cross=((_E, 'carbon-nanotubes', 'consumed-by'),
                 (_S, 'cnt-supply', 'supplied-by'))),
    _node(_M, 'galvanized-bio-steel',
          'Galvanized bio-steel (stainless equivalent)',
          deps=('discrete',),
          description='The locally-manufacturable stainless STAND-IN '
                      '(bio_alloys_seed): plain-bio-steel + '
                      'bio-phosphate coat + bio-zinc hot-dip. Valid '
                      'for structural/atmospheric, NOT food-contact/'
                      'immersion/high-temp. TRUE stainless is an '
                      'honest gap — needs Cr, no bio-route.',
          cross=((_S, 'biomining', 'supplied-by'),)),
]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    # sub-domain hubs -> their engines
    _theory(_M, 'statistical', 'pspp'),
    _theory(_M, 'discrete', 'materialsScience'),
    _theory(_M, 'encapsulation', 'materialsScience'),
    _theory(_M, 'encapsulation', 'pspp'),
    # the 9 cores -> the modules carrying their theory today
    _theory(_M, 'wax', 'Wax-3D-Printing'),
    _theory(_M, 'wax', 'pspp'),
    _theory(_M, 'sol-gel', 'pspp'),
    _theory(_M, 'geopolymer', 'pspp'),
    _theory(_M, 'glass', 'pspp'),
    _theory(_M, 'glass', 'materialsScience'),
    _theory(_M, 'ceramics', 'pspp'),
    _theory(_M, 'ceramics', 'materialsScience'),
    _theory(_M, 'aluminum', 'materialsScience'),
    _theory(_M, 'silicon', 'materialsScience'),
    _theory(_M, 'carbon-nanotubes', 'materialsScience'),
    _theory(_M, 'galvanized-bio-steel', 'materialsScience'),
    _theory(_M, 'galvanized-bio-steel', 'biomining'),
]

SEED_OSEB_POLARI_MODULES += [
    _module('pspp', _M, 'statistical',
            'Processing-Structure-Properties-Performance: the generic '
            'reactive-material engine (datasets/rules/windows/'
            'state-DAG/progress/grader) + gsp geopolymer structure '
            'groups, ensemble sampler, and Debye halo validation.'),
]


# ---------------------------------------------------------------------
# smt-1 (MATERIALS_TECH_TREE_PLAN, sim-methods branch): the Simulation
# Methods tree — the cross-cutting engine layer. Nodes are METHODS
# (SimSpace/runner, multi-scale, resource-aware, distributed,
# cross-instance, gRPC, hardware-sim, no-code execution, schema
# stability); they cross-ref INTO the domain trees they serve. All
# theory carried by modules genuinely present today. Data-only.
# ---------------------------------------------------------------------

SEED_TECH_NODES += [
    _node(_SM, 'nocode-execution', 'No-code execution engine',
          description='SolutionDefinition graphs + the execution '
                      'engine every sim step ultimately runs on '
                      '(P1-P5 no-code foundations; parity across the '
                      'Python + TS engines).'),
    _node(_SM, 'sim-core', 'Simulation core (SimSpace + runner)',
          deps=('nocode-execution',),
          description='SimulationDefinition/Runner + SimSpace 2D/3D — '
                      'the reality-first vector/matrix sim substrate '
                      'materials and hardware both step on.',
          cross=((_E, 'computational-methods', 'detailed-by'),
                 (_M, 'statistical', 'runs'),
                 (_M, 'discrete', 'runs'))),
    _node(_SM, 'multi-scale', 'Multi-scale composition + coupling',
          deps=('sim-core',),
          description='MultiScaleSimulationDefinition, scale '
                      'transfers, SimulationCoupling (wind<->pendulum '
                      'verified) — L1-L5 resolutions composed into '
                      'one run.',
          cross=((_M, 'discrete', 'spans-scales-of'),)),
    _node(_SM, 'resource-aware', 'Resource-aware simulation',
          deps=('sim-core',),
          description='Per-step cost tracking, memory-drain warnings, '
                      'auto-suggested saving strategies, node '
                      'inventory + module-admission advisor '
                      '(resources module, res-1..4).'),
    _node(_SM, 'distributed-compute', 'Distributed compute',
          deps=('sim-core',),
          description='Dask parallel + twin instances + cross-instance '
                      'Dask — the same run spread across cores and '
                      'machines.'),
    _node(_SM, 'cross-instance-sim', 'Cross-instance simulation',
          deps=('distributed-compute',),
          description='xsim: reference ladder, fencing, module-scoped '
                      'backends — sims that span Polari instances '
                      '(xsim-1..6 + modsplit).'),
    _node(_SM, 'grpc-bridge', 'gRPC bridge + peer watch',
          deps=('cross-instance-sim',),
          description='gRPC parity + peer<->peer Watch — the wire '
                      'protocol under cross-instance runs '
                      '(grpc-1/2/j1/j2).'),
    _node(_SM, 'hardware-sim', 'Hardware simulation (digital twins)',
          deps=('sim-core',),
          description='hwsim: Renode/Verilator/ngspice stack, real '
                      'STM32F4 firmware driving the Polari loop — the '
                      'twin that stands in for physical hardware.',
          cross=((_E, 'open-source-hardware', 'twins'),
                 (_E, 'blcnc-p4-hardware', 'twins'))),
    _node(_SM, 'schema-stability', 'Schema stabilization',
          deps=('sim-core',),
          description='Per-class schema freeze + smooth OOPS recovery '
                      '(destabilize/widen/coerce/retry, never silent '
                      'loss) + simulation locks/leases — keeps '
                      'long/distributed runs persistable.'),
]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    _theory(_SM, 'nocode-execution', 'polariNoCode'),
    _theory(_SM, 'sim-core', 'simulations'),
    _theory(_SM, 'sim-core', 'matrices'),
    _theory(_SM, 'multi-scale', 'simulations'),
    _theory(_SM, 'resource-aware', 'resources'),
    _theory(_SM, 'resource-aware', 'simulations'),
    _theory(_SM, 'distributed-compute', 'simulations'),
    _theory(_SM, 'distributed-compute', 'grpcbridge'),
    _theory(_SM, 'cross-instance-sim', 'grpcbridge'),
    _theory(_SM, 'grpc-bridge', 'grpcbridge'),
    _theory(_SM, 'hardware-sim', 'grpcbridge'),
    _theory(_SM, 'schema-stability', 'simulations'),
]

SEED_OSEB_POLARI_MODULES += [
    _module('resources', _SM, 'resource-aware',
            'Node inventory, resource profiles, per-step measurement, '
            'module-admission advisor (res-1..4).'),
]

# ---------------------------------------------------------------------
# mtt-2 Manufacturing Tools — the THERMAL strain: the furnace
# escalation ladder (pspp.ceramics_ladder_basis). Dependency edges ARE the
# bootstrapping (each furnace built from the last one's output);
# cross-refs point at the ceramic linings + the materials each rung
# unlocks. Data deps carry the sintering + carbonation data gaps.
# ---------------------------------------------------------------------
SEED_TECH_NODES += [
    _node(_MT, 'geopolymer-oven', 'Geopolymer oven',
          description='The ladder START: an ambient-cured geopolymer '
                      'body fired by a wood/biomass fire — no prior '
                      'kiln needed. Reaches ~700 C: dry + bisque.',
          cross=((_M, 'geopolymer', 'built-from'),)),
    _node(_MT, 'earthenware-kiln', 'Earthenware / wood kiln',
          deps=('geopolymer-oven',),
          description='~1050 C wood/charcoal kiln, walls built GREEN '
                      'from fireclay and hardened in use. Fires '
                      'earthenware; starts the refractory brick.',
          cross=((_M, 'ceramics', 'produces'),)),
    _node(_MT, 'firebrick-furnace', 'Firebrick furnace (forced air)',
          deps=('earthenware-kiln',),
          description='~1350 C forced-air furnace lined with fireclay '
                      'firebrick. Fires stoneware + cordierite; begins '
                      'mullite. Also the temperature (not the gate) '
                      'for CNT CVD.',
          cross=((_M, 'ceramics', 'produces'),)),
    _node(_MT, 'refractory-furnace', 'High-refractory furnace',
          deps=('firebrick-furnace',),
          description='~1700 C, lined with mullite/alumina (local) or '
                      'forsterite (olivine). Makes high refractories + '
                      'sustains consistent high temperature.',
          cross=((_M, 'ceramics', 'produces'),
                 (_SM, 'multi-scale', 'modeled-by')),
          data_deps=('alumina-densification-master-curve',)),
    _node(_MT, 'steelmaking-furnace', 'Steelmaking furnace (basic '
                                      'lining)',
          deps=('refractory-furnace',),
          description='LINING-CHEMISTRY-gated (not hotter): a BASIC '
                      'refractory — LOCAL dolomitic (carbon-positive) '
                      'or NON-LOCAL olivine forsterite (carbon-'
                      'negative) — survives basic steel slags. Unlocks '
                      'bio-galvanized steel.',
          cross=((_M, 'galvanized-bio-steel', 'enables'),
                 (_M, 'ceramics', 'built-from')),
          data_deps=('olivine-carbonation-sequestration',)),
    _node(_MT, 'cnt-cvd-reactor', 'CNT CVD reactor (controlled '
                                  'atmosphere)',
          deps=('firebrick-furnace',),
          description='BRANCH, not a hotter rung: catalytic CVD '
                      'nanotube growth is only ~700-1100 C (reachable '
                      'here) but the real gate is a CONTROLLED '
                      'ATMOSPHERE + catalyst reactor — a specialized '
                      'refinement axis, not just heat.',
          cross=((_M, 'carbon-nanotubes', 'enables'),)),
]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    _theory(_MT, 'geopolymer-oven', 'pspp'),
    _theory(_MT, 'earthenware-kiln', 'pspp'),
    _theory(_MT, 'firebrick-furnace', 'pspp'),
    _theory(_MT, 'refractory-furnace', 'pspp'),
    _theory(_MT, 'steelmaking-furnace', 'pspp'),
    _theory(_MT, 'cnt-cvd-reactor', 'pspp'),
]

# ---------------------------------------------------------------------
# mtt-2 Research Tools — the MEASUREMENT half (goal accountability:
# you cannot claim a result you cannot measure). Easiest-first;
# open-source FTIR depends on first building the visible spectrometer.
# Cross-refs: FTIR characterizes materials; the thermocouple measures
# the manufacturing furnaces (research <-> manufacturing bridge).
# ---------------------------------------------------------------------
SEED_TECH_NODES += [
    _node(_RT, 'red-cabbage-ph', 'Red-cabbage pH detector',
          description='Trivial + safe: boil red cabbage, the '
                      'anthocyanin dye changes colour with pH. Pair '
                      'with the spectrometer to read a number.'),
    _node(_RT, 'visible-spectrometer', 'Visible spectrometer',
          description='The WORKHORSE: a DVD grating + a webcam make '
                      'any colour assay quantitative (pH, nitrate, '
                      'phosphate, chlorophyll). The accessible cousin '
                      'of FTIR.'),
    _node(_RT, 'colorimeter', 'LED colorimeter',
          description='Single-wavelength assays (nitrate/phosphate/'
                      'chlorine): LED + photodiode + cuvette.'),
    _node(_RT, 'brix-refractometer', 'Brix refractometer',
          description='Dissolved solids (sugar) in sap as Brix — a '
                      'field PROXY for plant health/mineral density '
                      '(a correlation, confirmed with EC/a lab).'),
    _node(_RT, 'ec-tds-meter', 'EC / TDS meter',
          description='Dissolved MINERALS in water + soil via '
                      'conductivity — the direct partner to the Brix '
                      'proxy.'),
    _node(_RT, 'eis-impedance-analyzer', 'Impedance analyser / potentiostat (EIS)',
          description='Electrochemical impedance spectroscopy: separates bulk, grain-boundary and interface '
                      'resistance of an electrolyte layer. Open designs to survey (none checked). Shell.',
          cross=((_E, 'na-beta-alumina-electrolyte', 'validates'), (_E, 'battery-layer-management', 'used-by'))),
    _node(_RT, 'thermocouple-logger', 'Thermocouple furnace logger',
          description='Measures kiln/furnace temperature — the tool '
                      'that lets you CLIMB the manufacturing furnace '
                      'ladder (you cannot hit 1200 C if you cannot '
                      'measure it).',
          cross=((_MT, 'refractory-furnace', 'measures'),)),
    _node(_RT, 'turbidity-meter', 'Turbidity meter',
          description='Water clarity via 90-degree light scatter.'),
    _node(_RT, 'diy-microscope', 'DIY microscope',
          description='A salvaged lens + a phone camera: crystals, '
                      'fibres, cells, soil life.'),
    _node(_RT, 'open-source-ftir', 'Open-source FTIR',
          deps=('visible-spectrometer',),
          description='The reach goal: infrared bond spectroscopy — '
                      'reads AMORPHOUS geopolymers/gels (XRD cannot) '
                      'and DETECTS CARBONATE to verify carbon-negative '
                      'sequestration. High difficulty (interferometer); '
                      'build the visible spectrometer first.',
          cross=((_M, 'geopolymer', 'characterizes'),
                 (_M, 'ceramics', 'characterizes')),
          data_deps=('ftir-siot-band-vs-si-al',)),
    # mag-2: the magnetics measurement pair — easiest-first, honest
    # difficulty, same goal-accountability rule (no B_r claim
    # without a probe; no mu claim without an inductance test).
    _node(_RT, 'hall-gaussmeter', 'Hall-probe gaussmeter',
          description='EASY: a linear Hall sensor (~$3 class, the '
                      'AS5600\'s cousins) + an ADC reads magnet '
                      'surface field — the tool that turns '
                      '"we made a magnet" into a B_r number. '
                      'Calibration against a known magnet stays '
                      'honest-approximate; buy suggestion is a '
                      'KNOB, never auto-purchased.'),
    _node(_RT, 'inductance-test-rig', 'Wound-core inductance test',
          deps=('hall-gaussmeter',),
          description='MODERATE: wind N turns on a core, measure L '
                      '(LCR meter or LC oscillator + frequency '
                      'count) — mu_eff = L/L0 follows directly. '
                      'THE per-batch mu verification for cast '
                      'magnetic composites; lands in the biz-4 QA '
                      'machinery as the wound-core-inductance '
                      'check.'),
]

SEED_TECH_SEGMENT_ASSIGNMENTS += [
    _theory(_RT, 'red-cabbage-ph', 'pspp'),
    _theory(_RT, 'visible-spectrometer', 'pspp'),
    _theory(_RT, 'colorimeter', 'pspp'),
    _theory(_RT, 'brix-refractometer', 'pspp'),
    _theory(_RT, 'ec-tds-meter', 'pspp'),
    _theory(_RT, 'thermocouple-logger', 'pspp'),
    _theory(_RT, 'turbidity-meter', 'pspp'),
    _theory(_RT, 'diy-microscope', 'pspp'),
    _theory(_RT, 'open-source-ftir', 'pspp'),
    _theory(_RT, 'hall-gaussmeter', 'magnetics'),
    _theory(_RT, 'inductance-test-rig', 'magnetics'),
]


# ---------------------------------------------------------------------
# tt-5 single-tree retirement (the 'oseb' tree became three domain
# trees). Idempotent: no-op once the legacy rows are gone.
# ---------------------------------------------------------------------

LEGACY_TREE_NAMES = ('oseb',)

#: Old node names -> new homes, for remapping stale
#: PolariModule.tech_node_ref hints left by the tt-5 seed.
_LEGACY_NODE_REMAP = {
    'oseb/household-nutrition': f'{_S}/aquaponics',
    'oseb/nanoparticles': f'{_E}/lasis',
}


def _remap_legacy_node(old):
    if old in _LEGACY_NODE_REMAP:
        return _LEGACY_NODE_REMAP[old]
    for legacy in LEGACY_TREE_NAMES:
        prefix = f'{legacy}/'
        if old.startswith(prefix):
            return f'{TREE_ELECTRONICS}/{old[len(prefix):]}'
    return old


def backfill_cross_refs(manager):
    """tt-9 upgrade for rows seeded BEFORE cross_refs_json existed:
    stamp the seed's cross-refs onto existing TechNode rows whose
    field is still empty. Fills gaps only — a row somebody edited
    (non-empty field) is never overwritten. Idempotent."""
    seeded = {n['name']: n.get('cross_refs_json', '[]')
              for n in SEED_TECH_NODES
              if n.get('cross_refs_json', '[]') not in ('', '[]')}
    filled = 0
    table = (getattr(manager, 'objectTables', None) or {}).get(
        'TechNode', {}) or {}
    for row in table.values():
        name = getattr(row, 'name', '')
        if name in seeded and getattr(
                row, 'cross_refs_json', '[]') in ('', '[]', None):
            row.cross_refs_json = seeded[name]
            filled += 1
            try:
                manager.db.saveInstanceInDB(row)
            except Exception:
                pass
    return {'filled': filled}


def retire_legacy_trees(manager):
    """Remove the retired single-tree rows from the object tree AND
    the DB, and remap stale tech_node_ref hints. Returns an honest
    count report; never raises."""
    removed = {}
    tables = getattr(manager, 'objectTables', None) or {}
    for legacy in LEGACY_TREE_NAMES:
        for class_name, column in (
                ('TechTreeDefinition', 'name'),
                ('TechNode', 'tree_name'),
                ('TechSegment', 'tree_name'),
                ('TechSegmentAssignment', 'tree_name'),
                ('TechDependencyEdge', 'tree_name')):
            table = tables.get(class_name, {}) or {}
            stale = [key for key, row in list(table.items())
                     if getattr(row, column, '') == legacy]
            for key in stale:
                table.pop(key, None)
            count = len(stale)
            try:
                deleted = manager.db.deleteRowsWhere(
                    class_name, column, legacy)
                if isinstance(deleted, int) and deleted > count:
                    count = deleted
            except Exception:
                pass
            if count:
                removed[f'{class_name}[{legacy}]'] = count
    remapped = 0
    for row in (tables.get('PolariModule', {}) or {}).values():
        old = getattr(row, 'tech_node_ref', '')
        new = _remap_legacy_node(old)
        if new != old:
            row.tech_node_ref = new
            remapped += 1
            try:
                manager.db.saveInstanceInDB(row)
            except Exception:
                pass
    if remapped:
        removed['PolariModule.tech_node_ref remapped'] = remapped
    return removed
