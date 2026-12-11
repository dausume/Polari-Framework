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

#: isle's openmachines rows (ose-3): referenced by name, never imported
SEED_ROUTE_IMPLEMENTATIONS = [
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
