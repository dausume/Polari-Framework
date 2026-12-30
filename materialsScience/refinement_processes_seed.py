"""
@module materialsScience.refinement_processes_seed

Refinement physics, processes and implementations (mfr-4).

1. SILICON PORT. Each sifet RefinementStep becomes a RefinementProcess under a physics row, with its numbers, impurity
   model and citations carried over unchanged (parity: selftest_refinement_processes runs sifet's apply_step on both).
   The rows are built FROM sifet's seed list, so there is one source of the numbers until sifet's rows retire. When the
   sifet module is not on disk the silicon processes are simply not seeded (the module owns that data today).
   Each step's equipment_class becomes a first implementation (machine kind `equipment-class`).
   By-product closure (D-mfr-9) is NOT declared for the ported steps: sifet never held it. They read `undeclared`
   (unqualified), never closed.
2. THIS WEEK'S ROUTES (D-orl-27): carbothermic alumina -> aluminium (target, concept), Hall-Heroult (commercial
   fallback; the OSE Aluminum Extractor runs it locally and FAILS closure: kept with a warning, D-ose-3), scrap remelt
   (near term), CO -> CNT (paired with the carbothermic off-gas).
3. ISLE'S OPEN MACHINES (ose-3 request): the OSE induction furnace, welder arc furnace and aluminum extractor are linked
   by name as implementations (ManufacturingCapability rows of the openmachines module).
4. BIOMINING (D-mfr-8): one abstract physics row; no processes or machines worked out yet.
Figures not cited say "to cite".
"""
import json

PROV = 'mfr-4'
#: sifet step -> generic physics (no material named)
SIFET_PHYSICS = {
    'carbothermic-reduction': 'carbothermic-reduction', 'slag-treatment': 'slag-partition',
    'acid-leaching': 'aqueous-leaching', 'directional-solidification': 'directional-solidification',
    'vacuum-refining': 'vacuum-evaporation', 'plasma-refining': 'plasma-oxidation',
    'siemens-tcs': 'chlorosilane-cvd', 'fbr-silane': 'silane-cvd', 'zone-refining': 'zone-refining',
    'czochralski-growth': 'melt-crystal-growth', 'float-zone-growth': 'melt-crystal-growth'}
_MATURITY = {'open-research': 'production', 'industrial-proprietary': 'commercial-only'}

#: the OSE Aluminum Extractor warning (D-ose-3, Dustin 2026-12-11); same words as openmachines' ALX_WARNING
ALX_WARNING = ('WARNING: NOT AN IDEAL SOLUTION, AND IT CARRIES RISKS (D-ose-3, Dustin 2026-12-11). It FAILS byproduct '
               'closure (D-mfr-9) and does not meet closure; no emission tolerance is set.')


def _ph(name, display, law, model_kind='', t=(), p=(), abstract=False, pspp='', source='to cite', decision='',
        notes=''):
    return dict(name=name, display_name=display, description=display, law=law, model_kind=model_kind,
                equation_refs_json='[]', temperature_window_c_json=json.dumps(list(t)),
                pressure_window_pa_json=json.dumps(list(p)), engine_refs_json='[]', pspp_process_ref=pspp,
                abstract=abstract, basis='estimate', source=source, decision_ref=decision, is_prior=True,
                provenance_id=PROV, notes=notes)


SEED_REFINEMENT_PHYSICS = [
    _ph('carbothermic-reduction', 'Carbothermic reduction', 'MOx + x C -> M + x CO', 'none', t=(1500, 2100)),
    _ph('slag-partition', 'Slag partition refining', 'impurity partitions between melt and slag: L = (X)/[X]',
        'partition'),
    _ph('aqueous-leaching', 'Aqueous acid leaching', 'impurity phases dissolve into acid; the matrix does not',
        'leach'),
    _ph('directional-solidification', 'Directional solidification', 'Scheil segregation: Cs = k C0 (1-fs)^(k-1)',
        'scheil'),
    _ph('vacuum-evaporation', 'Vacuum evaporation refining', 'volatile impurities leave the melt surface under vacuum',
        'evaporation'),
    _ph('plasma-oxidation', 'Plasma oxidation refining', 'impurities oxidised to volatile species by a reactive plasma',
        'evaporation'),
    _ph('chlorosilane-cvd', 'Chlorosilane distillation + CVD', 'Si + 3 HCl -> SiHCl3 + H2; distil; CVD back to Si'),
    _ph('silane-cvd', 'Silane deposition', 'SiH4 -> Si + 2 H2 on seed particles'),
    _ph('zone-refining', 'Zone refining', 'multi-pass segregation (Pfann)', 'zone'),
    _ph('melt-crystal-growth', 'Crystal growth from the melt', 'single crystal pulled / zoned from a melt; segregation '
        'at the interface'),
    _ph('remelting', 'Remelting', 'melt and recast; composition carried over plus pickup', t=(650, 1700),
        notes='The processing limit of remelts is held as downgrades-to relations (mfr-2).'),
    _ph('molten-salt-electrolysis', 'Molten-salt electrolysis', 'oxide dissolved in a molten salt, reduced at the '
        'cathode (Hall-Heroult for alumina in cryolite)', t=(940, 980), source='to cite'),
    _ph('co-disproportionation', 'CO disproportionation', '2 CO -> C + CO2 on a metal catalyst (Boudouard)',
        decision='D-orl-27'),
    # pms-3 (2026-12-22): the Fe16N2 magnet powder route (oxide -> iron -> alpha''-Fe16N2)
    _ph('hydrogen-reduction', 'Hydrogen reduction of a metal oxide', 'MOx + x H2 -> M + x H2O', 'none',
        source='class statement; windows per process'),
    _ph('gas-nitriding', 'Low-temperature gas nitriding', 'Fe + NH3 -> Fe-N interstitial phase + H2 (surface '
        'decomposition of NH3, N diffuses in)', 'none', source='class statement; windows per process'),
    _ph('biomining', 'Biomining (abstract)', 'microbes or plants mobilise or concentrate a metal', abstract=True,
        decision='D-mfr-8', notes='Abstract for now (D-mfr-8): no sub-mechanisms, processes or machines worked out. '
        'Existing BiomineSystemDefinition rows are referenced as implementations when a process is added.'),
]


def _out(ref, role, kind='text', grade='', treatment='', fate='', fails=False):
    o = {'ref': ref, 'kind': kind, 'role': role, 'grade': grade, 'treatment': treatment, 'fate': fate}
    if fails:
        o['fails_closure'] = True
    return o


def _proc(name, display, physics, inputs, outputs, maturity, openness='unverified', chem='', grade_in='', grade_out='',
          t=0.0, warning='', source='to cite', decision='', notes='', **kw):
    row = dict(name=name, display_name=display, physics_ref=physics, chemistry=chem, inputs_json=json.dumps(inputs),
               outputs_json=json.dumps(outputs), grade_in=grade_in, grade_out=grade_out, temperature_c=t,
               pressure_pa=101325.0, energy_kwh_per_kg=0.0, energy_range_json='[0, 0]', model_kind='none',
               model_params_json='{}', maturity=maturity, openness=openness, openness_reasoning='', hazards_json='[]',
               warning=warning, ported_from='', citations='[]', confidence='prior', basis='estimate', source=source,
               decision_ref=decision, is_prior=True, provenance_id=PROV, notes=notes)
    row.update(kw)
    return row


def sifet_processes():
    """The silicon port: (processes, implementations) built from sifet's seed rows; ([], []) without sifet."""
    try:
        from sifet.objects.si_refinement._shared import SEED_REFINEMENT_STEPS
    except Exception:                                   # noqa: BLE001 - sifet not on disk: it owns the silicon data
        return [], []
    procs, impls = [], []
    for s in SEED_REFINEMENT_STEPS:
        physics = SIFET_PHYSICS[s['name']]
        ins = json.loads(s['inputs_json'])
        outs = json.loads(s['outputs_json'])
        name = '%s:%s->%s' % (physics, s['purity_in_grade'], s['purity_out_grade'])
        procs.append(_proc(
            name, s['display_name'], physics,
            [{'ref': x, 'kind': 'text', 'role': 'feed' if i == 0 else 'reagent'} for i, x in enumerate(ins)],
            [_out(x, 'product' if i == 0 else 'by-product', grade=s['purity_out_grade'] if i == 0 else '')
             for i, x in enumerate(outs)],
            _MATURITY.get(s['openness'], 'concept'), openness=s['openness'], chem=s['chemistry'],
            grade_in=s['purity_in_grade'], grade_out=s['purity_out_grade'], t=s['temperature_c'],
            pressure_pa=s['pressure_pa'], energy_kwh_per_kg=s['energy_kwh_per_kg'],
            energy_range_json=s['energy_range_json'], model_kind=s['model_kind'],
            model_params_json=s['model_params_json'], openness_reasoning=s['openness_reasoning'],
            citations=s['citations'], confidence=s['confidence'], basis='cited',
            source='sifet RefinementStep %s (its citations)' % s['name'],
            ported_from='sifet:RefinementStep:' + s['name'],
            notes='Ported from sifet (mfr-4); by-product closure not declared yet (D-mfr-9).'))
        impls.append(_impl(name, 'equipment-class', s['equipment_class'], source='sifet equipment_class',
                           notes='First implementation from sifet\'s equipment class (plan §2.1).'))
    return procs, impls


def _impl(process, kind, machine, licence='', level='', warning='', source='', decision='', notes='', capacity=''):
    return dict(name='%s@%s' % (process, machine), process_ref=process, machine_kind=kind, machine_ref=machine,
                capacity=capacity, microfactory_level=level, design_licence=licence, openness='', measured_json='{}',
                warning=warning, basis='estimate', source=source, decision_ref=decision, is_prior=True,
                provenance_id=PROV, notes=notes)


HALL = 'molten-salt-electrolysis:alumina->aluminium'
CARBO_AL = 'carbothermic-reduction:alumina->aluminium'
REMELT_AL = 'remelting:aluminium-scrap->aluminium-cast-alloy'
CO_CNT = 'co-disproportionation:co->carbon-nanotube'

SEED_ROUTE_PROCESSES = [
    _proc(CARBO_AL, 'Carbothermic reduction of alumina (two-stage / vacuum)', 'carbothermic-reduction',
          [{'ref': 'alumina-ceramic', 'kind': 'material', 'role': 'feed'},
           {'ref': 'carbon (charcoal / coke)', 'kind': 'text', 'role': 'reagent'}],
          [_out('aluminium', 'product', 'material'),
           _out('CO off-gas', 'by-product', treatment='fed to ' + CO_CNT + ' (D-orl-27); remainder oxidised')],
          'concept', chem='Al2O3 + 3 C -> 2 Al + 3 CO (via Al4C3 / Al2O at > 2000 C, or lower under vacuum)',
          grade_out='aluminium', decision='D-orl-27', source='open-routes plan §2.9; energy and yield to cite',
          notes='The target primary aluminium route. Not demonstrated here.'),
    _proc(HALL, 'Hall-Heroult electrolysis of alumina', 'molten-salt-electrolysis',
          [{'ref': 'alumina-ceramic', 'kind': 'material', 'role': 'feed'},
           {'ref': 'cryolite / fluoride salt bath', 'kind': 'text', 'role': 'reagent'},
           {'ref': 'carbon anode', 'kind': 'text', 'role': 'reagent'}],
          [_out('aluminium', 'product', 'material'),
           _out('hydrogen fluoride / fluoride', 'emission', fate='persistent', fails=True),
           _out('perfluorocarbons (CF4, C2F6; inferred, anode effects)', 'emission', fate='persistent', fails=True),
           _out('CO2 (anode consumption)', 'emission')],
          'commercial-only', chem='2 Al2O3 + 3 C -> 4 Al + 3 CO2', grade_out='aluminium', warning=ALX_WARNING,
          decision='D-orl-27; D-ose-3', energy_kwh_per_kg=15.0, energy_range_json='[15, 15]',
          source='energy: OSE wiki Aluminum_Extraction_From_Clays (read 2026-12-11): "needs huge amount electricity '
                 '(15kwh/kg)"; closure: OSE survey §2.1a',
          notes='Commercial fallback: buy the metal. Local fluoride-salt making is excluded (D-orl-27). Run locally only '
                'through the OSE Aluminum Extractor, kept with the D-ose-3 warning.'),
    _proc(REMELT_AL, 'Remelting mixed aluminium scrap to casting alloy', 'remelting',
          [{'ref': 'aluminium@scrap', 'kind': 'feedstock', 'role': 'feed'}],
          [_out('aluminium-cast-alloy', 'product', 'material'), _out('dross (oxide skim)', 'by-product')],
          'production', chem='melt and recast; Si / Fe picked up from mixed scrap stay', grade_out='aluminium-cast-alloy',
          t=750.0, decision='D-orl-27', source='open-routes plan (near-term aluminium); dross handling to cite'),
    _proc(CO_CNT, 'CO disproportionation to carbon nanotubes (Fe catalyst, HiPco type)', 'co-disproportionation',
          [{'ref': 'CO (carbothermic off-gas)', 'kind': 'text', 'role': 'feed'},
           {'ref': 'iron (Fe(CO)5-derived clusters)', 'kind': 'text', 'role': 'catalyst'}],
          [_out('carbon-nanotube', 'product', 'material'), _out('CO2', 'emission')],
          'concept', chem='2 CO -> C(CNT) + CO2', grade_out='carbon-nanotube', decision='D-orl-27; D-orl-30',
          notes='The localizable-anywhere CNT route; CoMoCAT stays a partly commercial route (D-orl-30).'),
]

FE_RED = 'hydrogen-reduction:iron-oxide-powder->iron-powder'
FE16N2 = 'gas-nitriding:iron-powder->fe16n2'
_AIP_ABS = ('AIP Advances 6, 125104 (2016) "Synthesis of fine alpha\'\'-Fe16N2 powders by low-temperature nitridation '
            'of alpha-Fe from magnetite nanoparticles" (journal CC BY; ABSTRACT only, full text not fetched: unverified)')
SEED_ROUTE_PROCESSES += [
    _proc(FE_RED, 'Hydrogen reduction of fine iron oxide to iron powder', 'hydrogen-reduction',
          [{'ref': 'magnetite / hematite nanopowder', 'kind': 'text', 'role': 'feed'},
           {'ref': 'hydrogen', 'kind': 'text', 'role': 'reagent'}],
          [_out('iron powder (fine, reactive)', 'product'), _out('water vapour', 'by-product', fate='non-harmful')],
          'lab', chem='Fe3O4 + 4 H2 -> 3 Fe + 4 H2O', decision='pms-3', source=_AIP_ABS,
          notes='The first step of the published Fe16N2 powder route. Temperature, time and yield not held from an '
                'open full text (unknown); particles coalesce if reduced hot (the review line in the same literature). '
                'Unreacted hydrogen closure: not declared.'),
    _proc(FE16N2, "Low-temperature ammonia nitriding of iron powder to alpha''-Fe16N2", 'gas-nitriding',
          [{'ref': 'iron powder (fine, reactive)', 'kind': 'text', 'role': 'feed'},
           {'ref': 'ammonia', 'kind': 'text', 'role': 'reagent'}],
          [_out('fe16n2', 'product', 'material'), _out('hydrogen (from NH3)', 'by-product'),
           _out('unreacted ammonia', 'by-product')],
          'lab', chem="16 Fe + 2 NH3 -> Fe16N2 + 3 H2", grade_out="alpha''-Fe16N2 (partial phase fraction)",
          decision='pms-3', source=_AIP_ABS + '; Crystals 15 (2025) 969 (CC BY 4.0): gas-atomised powder, nitrided, '
                                              '57 % alpha\'\' phase',
          notes='Reported nitriding about 110-180 C (abstracts; unverified, so temperature_c stays 0 = unknown). The '
                'phase forms only in fine particles (a 10-15 nm surface layer per one abstract). By-product closure of '
                'the hydrogen and unreacted ammonia: NOT declared (undeclared = unqualified, never a pass). Then '
                'consolidate: pspp consolidation-p4 (as published) or -p2 (untested).'),
]

#: isle's openmachines rows (ose-3): referenced by name, never imported
SEED_ROUTE_IMPLEMENTATIONS = [
    # pms-3: no open machine named yet; equipment classes until isle-core's rows exist
    _impl(FE_RED, 'equipment-class', 'tube furnace with hydrogen flow', source='pms-3',
          notes='Hydrogen handling: see the gas-handling plan (openmachines gas roles).'),
    _impl(FE16N2, 'equipment-class', 'low-temperature tube furnace with ammonia flow', source='pms-3',
          notes='Ammonia handling and closure owed.'),
    _impl(HALL, 'commercial-service', 'buy primary aluminium', source='D-orl-27',
          notes='The commercial fallback: the metal is bought, no local process.'),
    _impl(HALL, 'manufacturing-capability', 'ose-aluminum-extractor', licence='CC BY-SA 4.0 (OSE wiki)',
          warning=ALX_WARNING, decision='D-ose-3',
          source='openmachines ManufacturingCapability ose-aluminum-extractor (isle-core, ose-1)',
          notes='isle-core asked for this link: "fails closure: accepted with warning".'),
    _impl(REMELT_AL, 'manufacturing-capability', 'ose-induction-furnace', licence='CC BY-SA 4.0 (OSE wiki)',
          source='openmachines ManufacturingCapability ose-induction-furnace (isle-core, ose-1)'),
    _impl(CARBO_AL, 'manufacturing-capability', 'ose-welder-arc-furnace', licence='CC BY-SA 4.0 (OSE wiki)',
          source='openmachines ManufacturingCapability ose-welder-arc-furnace (isle-core, ose-1)',
          notes='Research link only: an arc furnace is the right class of machine; carbothermic alumina reduction has '
                'not been run on it.'),
]


def refinement_seed_rows():
    sp, si = sifet_processes()
    from materialsScience.route_chains_seed import route_chain_rows      # mfr-5: the processes the route chains name
    cph, cpr = route_chain_rows()
    return SEED_REFINEMENT_PHYSICS + cph, sp + SEED_ROUTE_PROCESSES + cpr, si + SEED_ROUTE_IMPLEMENTATIONS


def refinement_seed_pairs():
    from materialsScience.refinement_processes import RefinementImplementation, RefinementPhysics, RefinementProcess
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from materialsScience.material_families_analyses import SEED_REFINEMENT_ANALYSES, SEED_REFINEMENT_SOLUTIONS
    ph, pr, im = refinement_seed_rows()
    return [('RefinementPhysics', RefinementPhysics, ph), ('RefinementProcess', RefinementProcess, pr),
            ('RefinementImplementation', RefinementImplementation, im),
            ('AnalysisDefinition', AnalysisDefinition, SEED_REFINEMENT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_REFINEMENT_SOLUTIONS)]
