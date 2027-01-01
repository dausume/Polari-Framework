"""
@module moduleService.module_loading

mp-3 (MODULE_PROJECTS_PLAN): the CORE boots without downstream.

Feature modules are becoming their own downloadable sub-projects
(``pol modules get|drop``). When a module's code is NOT locally
present, the core must still boot — its imports in
polariApiServer.polariServer are guarded per module: present code
imports exactly as before; absent code stubs its symbols (SEED_*
lists -> [], everything else -> None) and records the absence in
``MISSING_FEATURE_MODULES`` so every surface can say honestly
"not downloaded — pol modules get <m>".

The truth for "downloaded" is the FILESYSTEM (either import root:
the framework root for not-yet-moved modules, modules/ for moved
ones) — same rule as module_registry.sync, never a stale flag.

A module that IS downloaded but fails to import stays a LOUD
failure — lazy loading must never silently swallow broken code.

@consumers
  - polariApiServer.polariServer (guarded import blocks + endpoint
    construction gates)
  - polariApiServer.modulesAPI (missing-module rows)
  - moduleService.selftest_lazy_imports (drift guard: every symbol
    polariServer imports from a feature module must be stubbable)
"""

import os

from polariApiServer.module_gating import module_enabled

# Every module that mp-2/mp-4 split into its own sub-project. These
# (and ONLY these) may be absent from a checkout; core packages are
# always required and their imports stay static.
FEATURE_MODULES = frozenset({
    'iso', 'cicd', 'appstore', 'aquaponics', 'biomining', 'bizops', 'climate',
    'cntfet', 'collab', 'computerparts', 'computers', 'dmvdata',
    'electrodevice', 'gears', 'grpcbridge', 'household', 'hwdigital',
    'mech', 'mechanical',
    # dma-6 (DATA_MODEL_ALIGNMENT_PLAN §1a): optional sample tool-access profiles + the Nova Labs fleet, rows of mech's classes
    'shopprofiles',
    # ose-1 (OSE_MACHINES_SURVEY): optional open machine designs (OSE, Precious Plastic, Farm Hack), rows of mech's classes
    'openmachines',
    # shelving (Dustin 2026-11-29): stores the cubby / shelf-unit results of mech's generators and checks
    'shelving',
    # engineered_items (arc eit, 2026-12-08): one item, discipline facets as a tree over other modules' rows
    'engineered_items',
    # material_standards (arc msd, 2026-12-10): material-use standards, dated editions, checks against parts
    'material_standards',
    # material_origami (arc mor, 2026-12-10): cut-and-fold sheets, fold-line patterns, joint types, each with its basis
    'material_origami',
    # source_library (Dustin 2026-12-31): patents, papers and reports behind the rows; files stay in the file store
    'source_library',
    # mech_screw (arc msr, 2026-12-10): threads, lead / ball screws, nuts, screw-axis checks
    'mech_screw',
    # mech_gearbox / mech_encoders (arc mdg, 2026-12-28): gearboxes checked and sized, the gear generator; position
    # sensing checked and sized
    'mech_gearbox', 'mech_encoders',
    # mech_fasteners (arc mfn, 2026-12-30): screws and driver bits linked to material and geometry, drawn on request
    'mech_fasteners',
    # ornament (arc orn, 2026-12-30): open ornaments with proven origins, and engravings of our own parts, drawn on request
    'ornament',
    # mech_pulleys (arc mpl, 2026-12-28): arm skeletons, pose samples, cord and pulley systems solved against them
    'mech_pulleys',
    # mech_protection (arc mpr, 2026-12-11): shear pins, crush fuses and the other machine fault guards
    'mech_protection',
    # mech_faults (arc mfd, 2026-12-11): faults derived from mechanical schematics through the existing checks
    'mech_faults',
    # mech_press (arc mfd, mfd-4): the heated hydraulic panel press family, hand and electric
    'mech_press',
    # thermal_schematics (arc tsc, 2026-12-12): thermal schematics - lumped heat networks, temperature windows, the
    # Thermal Bench
    'thermal_schematics',
    # worksites (arc wks, 2026-12-12): worksites with conditions, machines, certifications and policies
    'worksites',
    # maker_projects (arc prj, 2026-12-12): project management - viability and routes per need
    'maker_projects',
    # maker_kits (arc kit, 2026-12-12): the parts to make an assembly, organised in a printed Gridfinity box
    'maker_kits',
    # tolerancing (arc gdt, 2026-12-15): Polari GD&T - metric sizes, fits, datums, feature control frames, stacks
    'tolerancing',
    # buildings + buildings_homes (arc bld, 2026-12-18): building architecture; one sub-module per kind of building
    'buildings',
    'buildings_homes',
    'buildings_greenhouses',
    'buildings_structure',
    'buildings_ground',
    # controlspace (cs-2, 2026-12-25): no-code control designs and the ControlLoopState firmware state object
    'controlspace',
    # robot_mounts (rm-1, 2026-12-28): how a mechanical drive unit reaches an arm axis (at the joint, or by cable)
    'robot_mounts',
    # mech_belts / mech_rails (arcs mbl / mrl, 2026-12-12): cited open standards for belts, pulleys, chains and rails
    'mech_belts',
    'mech_rails',
    # mech_axis_specs (arc mas, 2026-12-12): motion specs as ranges -> element load envelopes -> open candidates
    'mech_axis_specs',
    # model_regimes (arc mrg, 2026-12-13): which physics model a design needs - regime numbers, bands, activation,
    # successors (PhysicsModelApplicability rows)
    'model_regimes',
    # jig_generation (arc jgn, 2026-12-10): jigs as math-defined generated designs, hand + machine routes
    'jig_generation',
    # plant_composites (arc bpc, 2026-12-11): binderless plant-fibre boards - feedstocks, published results, process
    # limits (D-bpc-4/8), layups, press runs, read-only press / layup / coupon checks
    'plant_composites',
    # laminate_mechanics (arc lmc, 2026-12-11): composipy's laminate objects as reference rows; A / B / D, plate
    # buckling, maximum-stress margins (read-only)
    'laminate_mechanics',
    # experiment_optimization (arc exo, 2026-12-11): BayBE campaigns as reference rows; campaign check + recommend
    # (BayBE is an optional local engine: torch has no Alpine wheel)
    'experiment_optimization',
    'hardwareapps', 'hwmap', 'isle_guestnet', 'isle_relay', 'kirimoto', 'printcam', 'printing_suite', 'suiteapps', 'voron',
    'hwfpga', 'islemesh', 'magnetics', 'mathshapes', 'mealoptions', 'meshassets',
    'microalgae', 'microchip', 'motors', 'mqttbridge', 'nutrition', 'odooconnect',
    'plant_morphology', 'polariapps', 'reticulum', 'scoring', 'supplychain',
    'tanks', 'techtree', 'terms', 'testing', 'vpn', 'waxprint', 'waxsupply',
    'zones',
    # tt-0 (COMPUTE_LOD_TENSOR_PLAN): tensors by reference, tensor trees, the compute ladder
    'tensormath', 'tensortree', 'computelod', 'mathproofs',
    # brd-0 (BOARD_PROGRAMMING_PLAN): boards programmed over USB
    'board',
    # sc-0 (FIRMWARE_SCENARIO_PLAN): firmware fault scenarios on the board twins
    'firmwarefaults',
    # cmod-0 (C_MODULARIZATION_PLAN): C functions of a normal C project as atoms with ports, resources and cost
    'cmod',
    # hal-0 (HAL_CATOM_CATALOGUE_PLAN.md §4a): the generalized HAL - operations, access mechanisms, per-SoC bindings + generation trace
    'hal',
    # hn-0 (HARDWARE_NOCODE_PLAN): hardware as no-code — a solution spanning board, bridge, backend and browser
    'hwnocode',
    # pcb-0 (PCB_FROM_SCRATCH_PLAN): KiCad as the relay engine for schematics/boards — rows, ingest, ERC/DRC/exports
    'pcb',
    # ucd-2 (UNO_CORE_DEMO_PLAN.md §2): the UNO core demo's own hardware-app (realization=bridge) module
    'uno_core_demo',
    # ea-1 (ELECTRONICS_APP_PLAN.md §1): the Electronics bench as one app, as data - a manifest and nothing to import
    'electronics',
})

# Cross-feature top-level imports (survey 2026-07-18): dropping a
# module someone downloaded still needs is refused honestly by the
# pol CLI (the registry mirrors this as `requires`).
FEATURE_REQUIRES = {
    # appstore reads PolariAppDefinition ROWS (no top-level import),
    # so its polariapps dependency lives only in the registry JSON —
    # this mirror is for genuine Python imports (drift selftest pins
    # it as a subset of the registry).
    'aquaponics': ('plant_morphology', 'scoring'),
    # tt-0: a TensorTree views a Tensor (tensortree imports nothing from tensormath at top level today, but the
    # registry's `requires` says so; the drift selftest pins this as a subset of the registry)
    'tensormath': ('mathshapes',),   # tt-11: element shapes through the math-shape library (shape2d_bridge)
    'tensortree': ('tensormath',),
    'bizops': ('supplychain',),
    # hn-0: the split imports cmod's glue + graph rows, board's seeds/gen and grpcbridge's binding class (seed)
    'hwnocode': ('board', 'cmod', 'grpcbridge'),
    'hal': ('board',),   # hal-0: reads board's cited SoC / pin / register tables
    # pcb-0: uno_shield.py imports board.custom.board_object (brd-bo's rows_for/board_sha) at top level
    'pcb': ('board',),
    # co2-A: climate reuses the aquaponics steady-state gas
    # balance (one equation, two callers - a room of people is the
    # crop's CO2 draw with the sign flipped) and the dmvdata
    # GovSource/SourceRetrieval provenance registry. It owns no
    # copy of either.
    'climate': ('aquaponics', 'dmvdata'),
    'dmvdata': ('scoring',),
    'magnetics': ('supplychain',),
    'motors': ('magnetics', 'mech_gearbox', 'mech_encoders'),
    # arc mfn: a screw build names a catalogue screw of mech
    'mech_fasteners': ('mech',),
    # arc mdg: gearbox rows rate their teeth through gears and draw them through mathshapes
    'mech_gearbox': ('gears', 'mathshapes'),
    # gr-1: gears imports nothing from mathshapes YET (the geometry
    # generator is gr-3), but the registry entry names the coupling
    # so a drop refuses honestly once gr-3 lands.
    'gears': ('mathshapes',),
    # mxc-1 (MECH_FREECAD_INTERCHANGE_PLAN): joints over composition's interfaces, shapes via mathshapes
    'mech': ('composition', 'mathshapes', 'scoring', 'motors'),
    # the Mechanical assembly app: one page over mech
    'mechanical': ('mech', 'composition', 'mathshapes'),
    # dma-6: sample profiles are rows of mech's AccessProfile / ToolAccess / ManufacturingCapability classes
    'shopprofiles': ('mech',),
    # ose-1: open machine capabilities + limits are rows of mech's ManufacturingCapability / ManufacturingLimit
    'openmachines': ('mech',),
    # shelving runs mech's analyses by name and reads mech rows by class name (it imports nothing from mech)
    # appstore: the agent curriculum and transit read its open-weight robot model catalogue (ai-10)
    'shelving': ('mech', 'appstore'),
    # arc msr / jgn / bpc (2026-12-10/11): the manifests' requires.modules
    'mech_screw': ('mech',),
    'mech_protection': ('mech',),
    'mech_faults': ('mech', 'mech_protection', 'composition'),
    'mech_press': ('mech', 'jig_generation'),
    'thermal_schematics': ('mech_press',),
    'worksites': ('mech',),
    'maker_projects': ('worksites',),
    'maker_kits': ('mech', 'shelving'),
    # mbl-1b / mrl-1b parse mech's vendored NopSCADlib through mech.custom.catalog_import
    'mech_belts': ('mech',),
    'buildings_homes': ('buildings',),
    'buildings_greenhouses': ('buildings',),
    'buildings_structure': ('buildings',),
    'buildings_ground': ('buildings',),
    'mech_rails': ('mech',),
    'jig_generation': ('mech', 'material_origami', 'mech_screw', 'mech_fasteners', 'motors', 'casting'),
    'plant_composites': ('material_standards',),
    # mas-1..12: lift / lock / transfer rows read mech, belts, rails, the composition materials and motors' catalogue
    'mech_axis_specs': ('mech', 'mech_belts', 'mech_rails', 'composition', 'motors'),
    # mesh-1: the fit engine reads OrganModel rows.
    'meshassets': ('plant_morphology',),
    'mathshapes': ('aquaponics', 'plant_morphology'),
    'electrodevice': ('hwdigital',),
    # cnt-s1: the aligned-CNT FET reuses the electrodevice
    # standards-judge machinery (device_validator findings/reports).
    'cntfet': ('electrodevice',),
    # cmp-c: the gate engine genuinely imports the ai-8 checks
    # (parts_assembly/parts_basis); composition stays a guarded
    # seed-path import only (registry requires, not here).
    'computers': ('computerparts',),
    # hh-1: nutrition's logistics/workflow modules import the moved
    # household layer (schedules, members, skills, dishes) directly;
    # mo-1: and re-export the moved meal data from mealoptions.
    'nutrition': ('household', 'mealoptions'),
    'zones': ('scoring',),
    # vpn-1: the isle-vpn mirror rides the islemesh acceptor family
    # (IsleEngine / IsleIngestReceipt / IsleDevice rows, the
    # netledger's free_port, the catalog + engine idioms).
    'vpn': ('islemesh',),
    'hardwareapps': ('islemesh',),
    'isle_relay': ('hardwareapps', 'islemesh'),
    'isle_guestnet': ('hardwareapps', 'islemesh'),
    'hwmap': ('hardwareapps', 'islemesh'),
    'voron': ('hardwareapps', 'islemesh'),
    'suiteapps': ('islemesh',),
    'printing_suite': ('suiteapps', 'hardwareapps', 'islemesh', 'kirimoto'),
    'kirimoto': ('islemesh',),
    'printcam': ('hardwareapps', 'voron', 'islemesh'),
}

# Modules that MOVE into modules/ (mp-4) but stay required for boot
# (they are CORE_PACKAGES in module_gating / polariServer imports
# them statically): drop refuses these until they are lazified too.
CORE_REQUIRED_MODULES = frozenset({'topology', 'resources', 'xr'})

# Populated by polariServer's guarded import blocks at import time:
# {module_name: honest message}. ModulesAPI + boot logging read it.
MISSING_FEATURE_MODULES = {}


def _framework_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def module_code_dir(name, root=None):
    """The directory holding <name>'s code, from either import root
    (framework root for not-yet-moved modules, modules/ for moved
    ones) — or None when the code is not locally present."""
    root = root or _framework_root()
    fetched = os.environ.get('POLARI_FETCHED_MODULES_DIR', '')   # modules fetched at runtime (data volume; core image)
    candidates = ([os.path.join(fetched, name)] if fetched else []) + [os.path.join(root, 'modules', name), os.path.join(root, name)]
    for candidate in candidates:
        if os.path.isdir(candidate) and os.path.isfile(os.path.join(candidate, '__init__.py')):
            return candidate
    for candidate in candidates:   # a package without __init__ still counts as present
        if os.path.isdir(candidate):
            return candidate
    return None


def feature_downloaded(name, root=None):
    return module_code_dir(name, root) is not None


def feature_available(name, root=None):
    """Downloaded AND enabled on this instance (POLARI_MODULES /
    opt-in gating) — the gate endpoint constructions use."""
    return feature_downloaded(name, root) and module_enabled(name)


def missing_message(name):
    return (f"module '{name}' is not downloaded — "
            f"pol modules get {name}")


def stub_feature_symbols(globalns, module_name, symbol_names):
    """Fill a missing feature module's symbols so the core still
    boots: SEED_* -> empty list (seed loops no-op), everything else
    -> None (defClassList filters Nones; endpoint constructions are
    gated on feature_available). Records the absence."""
    for symbol in symbol_names:
        globalns[symbol] = [] if symbol.startswith('SEED_') else None
    MISSING_FEATURE_MODULES[module_name] = missing_message(module_name)


def import_feature_blocks(globalns, blocks):
    """dyn-1: replay the declarative feature-import table
    (polariApiServer.feature_imports.FEATURE_IMPORT_BLOCKS) into a
    namespace — the exact semantics of the old guarded try/except
    blocks: present code imports as before; absent code stubs every
    symbol of the failing BLOCK (SEED_* -> [], else None) and records
    the module in MISSING_FEATURE_MODULES; downloaded-but-broken code
    re-raises LOUDLY (feature_import_error decides which)."""
    import importlib
    for module_name, imports in blocks:
        _import_one_block(globalns, module_name, imports, importlib)


def _import_one_block(globalns, module_name, imports, importlib):
    staged = {}
    try:
        for path, symbols in imports:
            mod = importlib.import_module(path)
            for symbol in symbols:
                # 'orig as alias' = ``from path import orig as alias``
                # (the 2026-09-04 merge: cntfet's seed helpers are
                # imported under private aliases).
                orig, alias = _split_alias(symbol)
                staged[alias] = _resolve_from_import(
                    mod, path, orig, importlib)
    except ImportError as exc:
        feature_import_error(module_name, exc)  # re-raises if downloaded
        all_symbols = tuple(_split_alias(s)[1]
                            for _, syms in imports for s in syms)
        stub_feature_symbols(globalns, module_name, all_symbols)
        return
    globalns.update(staged)


def _split_alias(symbol):
    """'name' -> ('name', 'name'); 'name as alias' -> ('name', 'alias')."""
    if ' as ' in symbol:
        orig, alias = symbol.split(' as ', 1)
        return orig.strip(), alias.strip()
    return symbol, symbol


def unstub_feature_module(globalns, module_name, blocks):
    """dyn-2/4: after a module's code arrives at runtime, re-run its
    entries from the SAME declaration the boot path used, rebinding
    the real symbols over the stubs. Raises ImportError (loudly) if
    the code still cannot import; on success removes the module from
    MISSING_FEATURE_MODULES. Callers must invalidate import caches
    first when the code was fetched after process start
    (importlib.invalidate_caches())."""
    import importlib
    importlib.invalidate_caches()
    entries = [(m, imports) for m, imports in blocks if m == module_name]
    if not entries:
        raise KeyError(f'no feature-import entries for {module_name!r}')
    for _, imports in entries:
        for path, symbols in imports:
            mod = importlib.import_module(path)
            for symbol in symbols:
                orig, alias = _split_alias(symbol)
                globalns[alias] = _resolve_from_import(
                    mod, path, orig, importlib)
    MISSING_FEATURE_MODULES.pop(module_name, None)
    # the derived seed values that hang off this module's imports
    try:
        from polariApiServer.feature_derived import derive_feature_seeds
        derive_feature_seeds(globalns)
    except Exception as e:  # noqa: BLE001
        print(f'[module_loading] derived seeds after un-stubbing '
              f'{module_name}: {e}', flush=True)


def _resolve_from_import(mod, path, symbol, importlib):
    """``from <path> import <symbol>`` semantics: attribute first,
    then submodule fallback (a from-import of a submodule works in
    Python even when the parent has not imported it as an attribute),
    and ImportError — never AttributeError — when neither exists."""
    try:
        return getattr(mod, symbol)
    except AttributeError:
        try:
            return importlib.import_module(f'{path}.{symbol}')
        except ImportError as exc:
            raise ImportError(
                f"cannot import name '{symbol}' from '{path}'"
            ) from exc


def feature_import_error(module_name, exc):
    """Decide what an ImportError in a guarded feature-import block
    means. Absent code -> return True (caller stubs). Present code
    -> re-raise: a downloaded module that cannot import is a real
    breakage and must stay loud, never a silent skip."""
    if feature_downloaded(module_name):
        raise exc
    return True


def boot_report():
    """One honest boot line per missing module (polariServer prints
    this after the import block)."""
    return [f'[ModuleLoading] {msg}'
            for msg in MISSING_FEATURE_MODULES.values()]
