"""
@module materialsScience.route_chains_seed

mfr-5: the 24 MaterialRoute outlines of Codex's localizable-materials catalogue as ordered step chains
(MaterialRoute.steps_json), plus the concept-level RefinementPhysics / RefinementProcess rows the chains need for iron,
electrical steel, iron-mineral composites, ferrites, fired ceramics, geopolymer, alumina and copper.

Honesty rules (as for mfr-4):
  - every new process is maturity 'concept' (plan §2.1), source 'to cite';
  - no temperature, pressure or energy is entered without a source: 0 means unknown, and the chain check says so;
  - by-products are listed where the chemistry produces them, with NO fate or treatment unless one is cited, so their
    closure (D-mfr-9) reads 'undeclared' - never 'closed';
  - outline text stays as Codex wrote it; the steps are an added structure, not a rewrite.

A step is {stage, text, process?, alternatives?, optional?, feedstock?}:
  stage  sort | reuse | refine | buy | fabricate | qualify   (ROUTE_STAGES)
  refine steps name a RefinementProcess; alternatives name other processes that can take the step's place
  buy steps may name the MaterialFeedstock bought; fabricate / qualify steps are shaping and testing, which belong to
  the part, not to refinement, and are carried as text.
"""
from materialsScience.refinement_processes_seed import CARBO_AL, CO_CNT, HALL, REMELT_AL, _out, _ph, _proc  # noqa: F401

PROV = 'mfr-5'
ROUTE_STAGES = ('sort', 'reuse', 'refine', 'buy', 'fabricate', 'qualify')


def _p5(*a, **kw):
    # plan §2.1: rows made from the catalogue outlines are 'concept' / uncited, even where the technique is an old
    # industrial one - 'production' is a claim that needs its citation first
    kw.setdefault('source', 'to cite (mfr-5 concept row from the route outline)')
    row = _proc(*a, **kw)
    row['provenance_id'] = PROV
    return row


def _ph5(*a, **kw):
    row = _ph(*a, **kw)
    row['provenance_id'] = PROV
    return row


#: physics the chains need that mfr-4 did not seed (all generic: no material named)
SEED_ROUTE_PHYSICS = [
    _ph5('oxidative-refining', 'Oxidative refining', 'dissolved impurities (C, Si, P, Mn) oxidised out of a metal melt '
         'into gas or slag'),
    _ph5('melt-alloying', 'Melt alloying', 'alloying additions dissolved into a metal melt to a target composition'),
    _ph5('beneficiation', 'Mineral beneficiation', 'physical separation of a mineral from gangue (size, density, '
         'magnetic susceptibility, surface chemistry); no chemical change'),
    _ph5('solid-state-reaction', 'Solid-state reaction (calcination)', 'mixed oxide powders react by diffusion below '
         'melting to a new phase (e.g. spinel ferrite)'),
    _ph5('sintering', 'Sintering / firing', 'a powder compact densifies by diffusion and (for clays) partial '
         'vitrification below melting'),
    _ph5('calcination', 'Calcination (thermal decomposition)', 'a solid decomposes on heating, releasing a volatile '
         '(dehydroxylation of kaolin, CO2 from carbonates)'),
    _ph5('alkali-activation', 'Alkali activation', 'an aluminosilicate dissolves in an alkaline activator and '
         'polycondenses to an amorphous aluminosilicate network (geopolymer)'),
    _ph5('alkaline-digestion', 'Alkaline digestion (Bayer type)', 'a hydroxide dissolves the oxide of interest out of '
         'an ore; the oxide is precipitated back as a hydroxide and calcined'),
    _ph5('metal-leaching', 'Metal leaching', 'the target metal dissolves out of an ore into an acid or ammoniacal '
         'solution; the gangue does not'),
    _ph5('aqueous-electrolysis', 'Aqueous electrolysis (electrowinning / electrorefining)', 'metal ions reduced at a '
         'cathode from an aqueous electrolyte; from a leach solution (winning) or a soluble impure anode (refining)'),
]

# process names
FE_RED = 'carbothermic-reduction:iron-oxide->reduced-iron'
FE_REFINE = 'oxidative-refining:reduced-iron->carbon-steel'
FE_REMELT = 'remelting:carbon-steel-scrap->carbon-steel'
ES_ALLOY = 'melt-alloying:iron+silicon->electrical-steel'
FE_BEN = 'beneficiation:iron-ore->magnetite-concentrate'
FER_SSR_MNZN = 'solid-state-reaction:mixed-oxides->mnzn-ferrite-powder'
FER_SSR_NIZN = 'solid-state-reaction:mixed-oxides->nizn-ferrite-powder'
FER_SINTER_MNZN = 'sintering:mnzn-ferrite-powder->mnzn-ferrite'
FER_SINTER_NIZN = 'sintering:nizn-ferrite-powder->nizn-ferrite'
CER_FIRE = 'sintering:clay-body->fired-ceramic'
KAOLIN_CALC = 'calcination:kaolin->metakaolin'
GEO_ACT = 'alkali-activation:aluminosilicate->geopolymer'
BAYER = 'alkaline-digestion:bauxite->alumina'
CU_LEACH = 'metal-leaching:copper-oxide-ore->copper-solution'
CU_EW = 'aqueous-electrolysis:copper-solution->copper'
CU_REMELT = 'remelting:copper-scrap->copper-anode'
CU_ER = 'aqueous-electrolysis:copper-anode->copper'
SI_MG = 'carbothermic-reduction:quartz->mg-si'           # mfr-4 (ported from sifet)

M, F, T = 'material', 'feedstock', 'text'


def _i(ref, role='feed', kind=T):
    return {'ref': ref, 'kind': kind, 'role': role}


SEED_ROUTE_CHAIN_PROCESSES = [
    _p5(FE_RED, 'Carbothermic reduction of iron oxide (bloomery / blast furnace / direct reduction)',
        'carbothermic-reduction', [_i('assayed iron oxide (haematite / magnetite)'), _i('carbon (charcoal / coke)', 'reagent')],
        [_out('reduced iron (sponge / pig iron)', 'product'), _out('CO / CO2 off-gas', 'by-product'),
         _out('slag (gangue)', 'by-product')],
        'concept', chem='Fe2O3 + 3 CO -> 2 Fe + 3 CO2 (CO from carbon)', grade_in='iron-oxide', grade_out='reduced-iron',
        notes='Old, open metallurgy. Bloomery (sponge, low carbon) and blast furnace (pig iron, high carbon) give '
              'different products; which one a local route uses is open.'),
    _p5(FE_REFINE, 'Oxidative refining of reduced iron to low-carbon steel', 'oxidative-refining',
        [_i('reduced iron (sponge / pig iron)'), _i('oxygen / air', 'reagent'), _i('flux (lime)', 'reagent')],
        [_out('carbon-steel', 'product', M), _out('slag (oxidised Si, P, Mn)', 'by-product'), _out('CO / CO2', 'by-product')],
        'concept', grade_in='reduced-iron', grade_out='carbon-steel',
        notes='Carbon, Si, P, S and residual control is the candidate\'s process gate; not demonstrated here.'),
    _p5(FE_REMELT, 'Remelting sorted carbon-steel scrap', 'remelting',
        [_i('carbon-steel@scrap', kind=F)],
        [_out('carbon-steel', 'product', M), _out('slag / dross', 'by-product')],
        'concept', grade_in='carbon-steel-scrap', grade_out='carbon-steel',
        notes='Residuals (Cu, Sn) carried over from scrap are not removed by remelting.'),
    _p5(ES_ALLOY, 'Melt alloying iron with silicon to electrical steel', 'melt-alloying',
        [_i('carbon-steel', kind=M), _i('MG-Si (98–99 %)', 'reagent')],
        [_out('electrical-steel', 'product', M), _out('slag', 'by-product')],
        'concept', grade_in='low-carbon-iron', grade_out='electrical-steel',
        notes='Silicon from the mfr-4 carbothermic quartz process; Si content, carbon and texture targets to cite. '
              'Rolling, annealing and insulation are fabrication steps on the route, not refinement.'),
    _p5(FE_BEN, 'Beneficiation of iron ore to a magnetite concentrate', 'beneficiation',
        [_i('assayed iron oxide mineral')],
        [_out('magnetite@powder', 'product', F), _out('tailings (gangue)', 'by-product')],
        'concept', grade_in='iron-ore', grade_out='magnetite-concentrate',
        notes='Magnetic separation and size classification; phase and contamination assay are qualification steps.'),
    _p5(FER_SSR_MNZN, 'Calcining purified Mn/Zn/Fe oxides to MnZn ferrite powder', 'solid-state-reaction',
        [_i('purified Fe2O3, MnO / Mn3O4, ZnO')],
        [_out('mnzn-ferrite@powder', 'product', F)],
        'concept', grade_out='mnzn-ferrite-powder',
        notes='Oxide purification is part of the separate MnZn oxide route the outline names; not chained yet.'),
    _p5(FER_SSR_NIZN, 'Calcining purified Ni/Zn/Fe oxides to NiZn ferrite powder', 'solid-state-reaction',
        [_i('purified Fe2O3, NiO, ZnO')],
        [_out('nizn-ferrite@powder', 'product', F)],
        'concept', grade_out='nizn-ferrite-powder',
        notes='Ni sourcing tier applies (element_sourcing); this row makes no claim on it.'),
    _p5(FER_SINTER_MNZN, 'Sintering MnZn ferrite cores', 'sintering',
        [_i('mnzn-ferrite@powder', kind=F)], [_out('mnzn-ferrite', 'product', M)],
        'concept', grade_in='mnzn-ferrite-powder', grade_out='mnzn-ferrite',
        notes='Atmosphere / oxygen partial pressure control is the process gate.'),
    _p5(FER_SINTER_NIZN, 'Sintering NiZn ferrite cores', 'sintering',
        [_i('nizn-ferrite@powder', kind=F)], [_out('nizn-ferrite', 'product', M)],
        'concept', grade_in='nizn-ferrite-powder', grade_out='nizn-ferrite'),
    _p5(CER_FIRE, 'Firing a formed clay / mineral body', 'sintering',
        [_i('formed, dried clay / mineral body (optionally with grog)')],
        [_out('fired-ceramic', 'product', M), _out('kiln off-gas (water, CO2 from carbonates)', 'by-product')],
        'concept', grade_out='fired-ceramic',
        notes='Firing schedule and body composition to cite per body.'),
    _p5(KAOLIN_CALC, 'Calcining kaolin to metakaolin', 'calcination',
        [_i('characterised kaolin clay')],
        [_out('metakaolin', 'product'), _out('water vapour (dehydroxylation)', 'by-product', fate='breaks-down')],
        'concept', grade_in='kaolin', grade_out='metakaolin',
        notes='Water vapour is the only by-product of dehydroxylation itself; fuel combustion products depend on the '
              'kiln and are not listed.'),
    _p5(GEO_ACT, 'Alkali activation of an aluminosilicate to geopolymer', 'alkali-activation',
        [_i('metakaolin'), _i('qualified aluminosilicate (mineral waste / characterised clay)'),
         _i('alkali activator (NaOH / sodium silicate; local route open)', 'reagent')],
        [_out('geopolymer', 'product', M)],
        'concept', grade_out='geopolymer',
        notes='The outline asks for a locally producible activator route; none is chained yet.'),
    _p5(BAYER, 'Alkaline digestion of bauxite to alumina (Bayer type)', 'alkaline-digestion',
        [_i('Al-bearing mineral (bauxite / clay)'), _i('sodium hydroxide', 'reagent')],
        [_out('alumina-ceramic', 'product', M), _out('bauxite residue (red mud)', 'by-product')],
        'concept', grade_in='bauxite', grade_out='alumina',
        notes='Bauxite residue is strongly alkaline; its closure is undeclared here and must be shown before a local '
              'route counts (D-mfr-9). Clay-based alumina routes are a separate open question.'),
    _p5(CU_LEACH, 'Leaching copper from an oxide ore', 'metal-leaching',
        [_i('assayed copper oxide ore'), _i('sulfuric acid', 'reagent')],
        [_out('copper sulfate solution', 'product'), _out('leached tailings', 'by-product')],
        'concept', grade_in='copper-oxide-ore', grade_out='copper-solution',
        notes='Ore-specific: sulfide ores need a smelting chain, not seeded (the route says so).'),
    _p5(CU_EW, 'Electrowinning copper from solution', 'aqueous-electrolysis',
        [_i('copper sulfate solution')],
        [_out('copper', 'product', M), _out('spent electrolyte (returned to leach)', 'by-product'),
         _out('oxygen (anode)', 'by-product', fate='non-harmful')],
        'concept', grade_in='copper-solution', grade_out='copper'),
    _p5(CU_REMELT, 'Fire-refining sorted copper scrap to anodes', 'remelting',
        [_i('sorted copper conductor scrap')],
        [_out('fire-refined copper anode', 'product'), _out('slag / dross', 'by-product')],
        'concept', grade_in='copper-scrap', grade_out='copper-anode'),
    _p5(CU_ER, 'Electrorefining copper anodes to conductor-grade copper', 'aqueous-electrolysis',
        [_i('fire-refined copper anode')],
        [_out('copper', 'product', M), _out('anode slimes', 'by-product')],
        'concept', grade_in='copper-anode', grade_out='copper',
        notes='Anode slimes carry the precious-metal co-products (D-orl-31 product / by-product roles).'),
]


def _s(stage, text, process='', alternatives=(), optional=False, feedstock=''):
    s = {'stage': stage, 'text': text}
    if process:
        s['process'] = process
    if alternatives:
        s['alternatives'] = list(alternatives)
    if optional:
        s['optional'] = True
    if feedstock:
        s['feedstock'] = feedstock
    return s


#: route name -> ordered steps (the outline split into stages; text kept close to Codex's words)
ROUTE_STEPS = {
    'low-carbon-iron-steel:raw': [
        _s('qualify', 'assay the iron oxide feed'),
        _s('refine', 'reduction', FE_RED),
        _s('refine', 'refining / carbon control', FE_REFINE),
        _s('fabricate', 'stock -> machining / heat treatment')],
    'low-carbon-iron-steel:recycled': [
        _s('sort', 'known-grade ferrous scrap: sort / assay'),
        _s('reuse', 'direct reuse preferred'),
        _s('refine', 'or remelt / refine', FE_REMELT, alternatives=[FE_REFINE], optional=True),
        _s('qualify', 'qualify')],
    'low-carbon-iron-steel:commercial-feedstock': [
        _s('buy', 'known low-carbon bar / sheet'),
        _s('fabricate', 'machine'),
        _s('qualify', 'qualify magnetic and mechanical state')],
    'electrical-steel-laminations:raw': [
        _s('refine', 'iron refining', FE_RED),
        _s('refine', 'iron refining (carbon control)', FE_REFINE),
        _s('refine', 'silicon refining', SI_MG, optional=True),
        _s('refine', 'alloy', ES_ALLOY),
        _s('fabricate', 'controlled rolling / annealing'),
        _s('fabricate', 'electrical lamination insulation')],
    'electrical-steel-laminations:recycled': [
        _s('sort', 'reclaimed transformer / motor laminations: identify grade / orientation'),
        _s('reuse', 'preserve insulation'),
        _s('fabricate', 'cut / stack'),
        _s('qualify', 'qualify')],
    'electrical-steel-laminations:commercial-feedstock': [
        _s('buy', 'certified electrical steel laminations'),
        _s('fabricate', 'orient and assemble to flux path')],
    'iron-mineral-composites:raw': [
        _s('qualify', 'assay the iron oxide mineral'),
        _s('refine', 'beneficiation / classification', FE_BEN),
        _s('fabricate', 'binder formulation -> cast / cure')],
    'iron-mineral-composites:recycled': [
        _s('sort', 'recover identified ferrite or iron powder'),
        _s('qualify', 'contamination / phase qualification'),
        _s('fabricate', 'formulate')],
    'iron-mineral-composites:commercial-feedstock': [
        _s('buy', 'bought magnetite or iron powder + qualified binder', feedstock='magnetite@powder'),
        _s('fabricate', 'cast test coupons')],
    'soft-ferrite-ceramic:raw': [
        _s('refine', 'separate MnZn or NiZn oxide route -> purification (oxide purification not chained yet)',
           FER_SSR_MNZN, alternatives=[FER_SSR_NIZN]),
        _s('refine', 'controlled ceramic processing', FER_SINTER_MNZN, alternatives=[FER_SINTER_NIZN])],
    'soft-ferrite-ceramic:recycled': [
        _s('sort', 'identified recovered soft ferrite'),
        _s('reuse', 'reuse intact'),
        _s('refine', 'or reprocess (regrind + resinter)', FER_SINTER_MNZN, alternatives=[FER_SINTER_NIZN],
           optional=True),
        _s('qualify', 'requalify')],
    'soft-ferrite-ceramic:commercial-feedstock': [
        _s('buy', 'commercial characterised core benchmark'),
        _s('buy', 'then oxide-powder development', feedstock='mnzn-ferrite@powder'),
        _s('refine', 'sinter the bought powder', FER_SINTER_MNZN, alternatives=[FER_SINTER_NIZN])],
    'aluminosilicate-ceramic:raw': [
        _s('qualify', 'characterised clay / minerals'),
        _s('fabricate', 'prepare / form'),
        _s('refine', 'controlled drying / firing', CER_FIRE),
        _s('fabricate', 'finish')],
    'aluminosilicate-ceramic:recycled': [
        _s('sort', 'sorted clean ceramic scrap as grog / filler'),
        _s('fabricate', 'new body formulation'),
        _s('refine', 'firing', CER_FIRE),
        _s('qualify', 'qualify')],
    'aluminosilicate-ceramic:commercial-feedstock': [
        _s('buy', 'known ceramic body / powders'),
        _s('refine', 'coupons (fired)', CER_FIRE),
        _s('fabricate', 'spool prototype')],
    'geopolymer-silica-insulation:raw': [
        _s('qualify', 'characterised aluminosilicate'),
        _s('refine', 'metakaolin from kaolin', KAOLIN_CALC, optional=True),
        _s('refine', '+ locally producible activator route -> formulation / cure / dry', GEO_ACT)],
    'geopolymer-silica-insulation:recycled': [
        _s('sort', 'qualified mineral waste'),
        _s('qualify', 'assay / reactivity assessment'),
        _s('refine', 'formulation', GEO_ACT)],
    'geopolymer-silica-insulation:commercial-feedstock': [
        _s('buy', 'metakaolin / known silicate feedstock'),
        _s('refine', 'formulation coupons', GEO_ACT)],
    'aluminium-stock-and-conductor:raw': [
        _s('refine', 'Al-bearing mineral -> alumina purification', BAYER),
        _s('refine', 'metal production (D-orl-27: carbothermic is the target; Hall-Heroult electrochemical is the '
           'commercial fallback, kept with the D-ose-3 warning)', CARBO_AL, alternatives=[HALL]),
        _s('fabricate', 'alloy / conductor processing')],
    'aluminium-stock-and-conductor:recycled': [
        _s('sort', 'sort known alloy scrap'),
        _s('reuse', 'direct reuse'),
        _s('refine', 'or remelt / cast', REMELT_AL, optional=True),
        _s('qualify', 'qualify; conductor purity is separate')],
    'aluminium-stock-and-conductor:commercial-feedstock': [
        _s('buy', 'certified plate / bar for mount'),
        _s('buy', 'qualified insulated conductor for winding trials')],
    'copper-reference-and-recycling:raw': [
        _s('qualify', 'assayed ore'),
        _s('refine', 'ore-specific extraction (oxide ore; sulfide ores need a smelting chain, not seeded)', CU_LEACH),
        _s('refine', 'refining', CU_EW),
        _s('fabricate', 'conductor rod -> draw / anneal'),
        _s('fabricate', 'insulate'),
        _s('qualify', 'qualify')],
    'copper-reference-and-recycling:recycled': [
        _s('sort', 'sorted conductor scrap'),
        _s('reuse', 'reuse if qualified'),
        _s('refine', 'otherwise refine (fire-refine)', CU_REMELT, optional=True),
        _s('refine', 'otherwise refine (electrorefine)', CU_ER, optional=True),
        _s('fabricate', 'redraw -> enamel'),
        _s('qualify', 'qualify')],
    'copper-reference-and-recycling:commercial-feedstock': [
        _s('buy', 'purchased specified magnet wire establishes the current performance baseline',
           feedstock='copper@magnet-wire')],
}


def route_chain_rows():
    """(physics, processes) added by mfr-5."""
    return SEED_ROUTE_PHYSICS, SEED_ROUTE_CHAIN_PROCESSES


def route_chain_seed_pairs():
    """The route-chain analysis + solution (the processes ride on refinement_seed_pairs, the steps on the routes)."""
    from materialsScience.material_families_analyses import SEED_ROUTE_CHAIN_ANALYSES, SEED_ROUTE_CHAIN_SOLUTIONS
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_ROUTE_CHAIN_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ROUTE_CHAIN_SOLUTIONS)]
