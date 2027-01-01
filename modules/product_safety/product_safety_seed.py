"""
@module product_safety.product_safety_seed

First screen of the loop's products. IARC groups are copied from the list 'Agents Classified by the IARC Monographs, Volumes
1-123' (read 2027-01-01), which is not the newest: cobalt metal and antimony were moved to 2A by volume 131.
"""
import json

PROV = 'safe-1'
LOOP = 'economic-loop-round-3'
J, T = json.dumps, (lambda x: '%s:%s' % (LOOP, x))
IARC = 'IARC list, volumes 1-123'
EBC = 'European Biochar Certificate guidelines 10.3'


def _a(name, title, form, group, lung, why, source=IARC, avoid=True, notes=''):
    return dict(name=name, title=title, form=form, iarc_group=group, lung_hazard=lung, avoid=avoid, why=why, source=source,
                provenance_id=PROV, notes=notes)


SEED_HAZARD_AGENTS = [
    _a('nanotubes', 'Carbon nanotubes', 'loose tubes or tubes sticking out of dust', '2B', True, 'one kind (MWCNT-7) is 2B; all others '
       'are 3 for lack of data. The EU risk committee (2022) goes further: tubes 30 nm and thicker, 5 um and longer, presumed to cause '
       'cancer by breathing. Ours are not measured, so they are treated as the worst kind.', IARC + ', volume 111'),
    _a('carbon-black', 'Carbon black and soot-like carbon', 'fine dust', '2B', True, 'lung tumors in rats at high dust loads'),
    _a('charcoal-dust', 'Charcoal dust', 'fine dust', '', True, 'no IARC entry found for charcoal as dust; any fine dust burdens the lungs',
       IARC + ' searched, no entry'),
    _a('pah', 'Tar compounds (PAH) such as benzo[a]pyrene', 'in tar, soot and badly burnt charcoal', '1', False, 'benzo[a]pyrene is group '
       '1; the biochar certificate allows 1 mg/kg of eight of them in its strict classes', IARC + '; ' + EBC),
    _a('quartz-dust', 'Quartz and cristobalite', 'dust fine enough to breathe', '1', True, 'group 1 as dust; harmless while bound'),
    _a('glassy-silica', 'Glassy (amorphous) silica, as sol-gel makes it', 'dust', '3', True, 'group 3, far from quartz in group 1; any fine dust still '
       'burdens the lungs', avoid=False, notes='Sol-gel coatings on cookware speak for touch and swallowing, not for breathing dust. Strong '
       'heat turns it into cristobalite, which is group 1 as dust.'),
    _a('chromium-6', 'Chromium(VI)', 'salts, mist, fume, yellow stains', '1', True, 'forms when chromium ore is roasted with alkali and when '
       'chromium steel is welded; chromium metal and chromium(III) are group 3'),
    _a('nickel', 'Nickel metal', 'dust, skin contact', '2B', True, 'also a common skin allergy'),
    _a('titania-dust', 'Titanium dioxide', 'dust', '2B', True, 'group 2B as dust'),
    _a('sic-whiskers', 'Silicon carbide whiskers and fibers', 'needles', '2A', True, 'whiskers 2A, fibers 2B; making it by the Acheson '
       'process is group 1'),
    _a('wood-dust', 'Wood dust', 'dust', '1', True, 'group 1 as dust from cutting and sanding', IARC + ' (site table, search extract)'),
    _a('nitrosamines', 'Nitrosamines from rubber accelerators', 'vapor and surface film', '', False, 'several are classed as carcinogens; '
       'they form from amine accelerators', 'US 5,554,699 and others (search extract)', notes='IARC class differs by compound: not entered'),
    _a('lead', 'Lead compounds', 'dust, touch', '2A', False, 'inorganic lead compounds are 2A'),
    _a('cobalt', 'Cobalt metal, also with tungsten carbide', 'dust', '2A', True, '2A', IARC + '; volume 131'),
    _a('antimony', 'Antimony, trivalent', 'dust', '2A', True, '2A since volume 131', 'IARC volume 131 (search extract)'),
    _a('acid-mist', 'Mist of strong mineral acids', 'mist', '1', True, 'group 1'),
    _a('sulfur-dioxide', 'Sulfur dioxide', 'gas', '3', True, 'burns the airways'),
    _a('carbon-monoxide', 'Carbon monoxide', 'gas', '', True, 'poison', 'general knowledge'),
    _a('mineral-fiber', 'Fine mineral fibers', 'broken fibers', '', True, 'insulation glass wool is 3, other kinds are higher; ours is untested',
       IARC),
    _a('abrasive-dust', 'Dust of grinding wheels and ground metal', 'dust', '', True, 'any fine dust burdens the lungs', 'general knowledge'),
]


def _p(product, agent, held, paths, change, notes=''):
    return dict(name='%s:%s' % (product, agent), product_ref=T(product), agent_ref=agent, held=held, paths_json=J(paths), change=change,
                proven='', provenance_id=PROV, notes=notes)


NO_TUBES = 'no nanotubes in a surface that wears: '
SEED_PRODUCT_HAZARDS = [
    _p('esdfloor', 'nanotubes', 'none', [], NO_TUBES + 'charcoal grains only'),
    _p('esdfloor', 'charcoal-dust', 'sealed', ['wear'], 'coarse grains, bound, top sealed with water glass or linseed oil'),
    _p('esdfloor', 'quartz-dust', 'none', [], 'sand without quartz: crushed basalt, olivine or limestone'),
    _p('lino', 'nanotubes', 'none', [], 'charcoal only'), _p('lino', 'charcoal-dust', 'sealed', ['wear', 'cut'], 'bound in oil and wax; cut wet'),
    _p('lino', 'pah', 'sealed', ['touch'], 'charcoal tested below 1 mg/kg'), _p('lino', 'lead', 'none', [], 'manganese or iron drier, never lead'),
    _p('carbpaint', 'nanotubes', 'none', [], NO_TUBES + 'use charcoal'),
    _p('carbpaint', 'charcoal-dust', 'sealed', ['wear', 'touch'], 'clear silica coat on top so that it does not rub off'),
    _p('lagging', 'nanotubes', 'none', [], NO_TUBES + 'washed charcoal as filler'),
    _p('lagging', 'pah', 'sealed', ['touch'], 'charcoal tested below 1 mg/kg'), _p('lagging', 'nitrosamines', 'none', [], 'cure with sulfur, no amine accelerator'),
    _p('abelt', 'nanotubes', 'none', [], NO_TUBES + 'charcoal-filled cover, or let the steel cord carry the charge away'),
    _p('abelt', 'carbon-black', 'none', [], 'no carbon black'), _p('abelt', 'nitrosamines', 'none', [], 'cure with sulfur, no amine accelerator'),
    _p('lagging', 'charcoal-dust', 'sealed', ['wear'], 'bound in rubber; release test'),
    _p('abelt', 'charcoal-dust', 'sealed', ['wear'], 'bound in rubber; release test'),
    _p('cpaper', 'charcoal-dust', 'sealed', ['cut'], 'middle layer only'), _p('cpla', 'charcoal-dust', 'sealed', ['wear'], 'bound in plastic; release test'),
    _p('crope', 'nanotubes', 'none', [], 'hands run along ropes: a thin metal wire in the core carries the charge, plain rubber skin'),
    _p('cpaper', 'nanotubes', 'none', [], NO_TUBES + 'charcoal in the middle layer, plain paper outside'),
    _p('cpla', 'nanotubes', 'none', [], NO_TUBES + 'charcoal, or a charcoal core under a plain skin'),
    _p('solfilm', 'nanotubes', 'sealed', ['wear', 'breakage'], 'only inside devices, under a hard silica coat'),
    _p('seals', 'nitrosamines', 'none', [], 'cure with sulfur, no amine accelerator'), _p('belts', 'nitrosamines', 'none', [], 'cure with sulfur, no amine accelerator'),
    _p('concrete', 'quartz-dust', 'open', ['cut', 'wear'], 'quartz-free sand where people drill, sand or walk; else label: cut wet'),
    _p('castone', 'quartz-dust', 'none', [], 'quartz-free filler'), _p('p_pots', 'quartz-dust', 'sealed', ['breakage'], 'glazed or quartz-free'),
    _p('molds', 'quartz-dust', 'factory', ['cut'], 'workshop use only, broken out in a closed box'),
    _p('bits', 'cobalt', 'none', [], 'iron-chromium-manganese binder, no cobalt'), _p('bits', 'abrasive-dust', 'none', [], 'cuts chips, not dust; grind it only in a closed machine'),
    _p('wheels', 'abrasive-dust', 'factory', ['wear'], 'a grinding wheel always makes dust: closed machine only, never for hand tools'),
    _p('hardcoat', 'chromium-6', 'none', [], 'nitride holds none when sound; do not burn or weld coated parts'),
    _p('sicgrain', 'sic-whiskers', 'factory', ['wear', 'breakage'], 'grains only, sieved and looked at for needles; closed machines'),
    _p('glass', 'mineral-fiber', 'sealed', ['cut', 'breakage'], 'thick fibers, bound in the part; no loose wool'),
    _p('c_shelf', 'wood-dust', 'none', [], 'delivered cut and sealed'), _p('p_furn', 'wood-dust', 'none', [], 'delivered cut and sealed'),
    _p('plantboard', 'wood-dust', 'sealed', ['cut'], 'sealed edges; cut at the factory'),
    _p('varnish', 'lead', 'none', [], 'no lead and no cobalt drier'), _p('pirani', 'nickel', 'sealed', ['breakage'], 'wire inside the gauge'),
    _p('penning', 'nickel', 'sealed', ['breakage'], 'plates inside the gauge'), _p('battery', 'sulfur-dioxide', 'sealed', ['breakage'],
       'outdoors or vented steel case; a cracked cell must not burn'),
    _p('soapcnt', 'nanotubes', 'factory', ['wear', 'vapor'], 'liquid for LASiS, silica bonding and other reactions; spills wiped wet, never left to dry'),
    _p('waxcnt', 'nanotubes', 'factory', ['wear', 'burn'], 'feed for the BLCNC; cut, melted and reclaimed only in the closed machine'),
    _p('nanowax', 'nanotubes', 'factory', ['wear', 'burn'], 'BLCNC feed; no wax residue on finished parts'),
    _p('cnt', 'nanotubes', 'factory', ['wear', 'vapor'], 'never sold as powder: wet, and only into closed processes'),
    _p('sgbead', 'glassy-silica', 'sealed', ['wear', 'breakage'], 'sieved free of fines; do not crush'),
    _p('sicnt', 'nanotubes', 'factory', ['wear', 'vapor'], 'fine enough to breathe: set into coarse beads before it leaves'),
    _p('sicntbead', 'glassy-silica', 'sealed', ['wear'], 'fired low enough to stay glassy; coarse grains'),
    _p('sicntbead', 'nanotubes', 'locked', ['wear', 'cut', 'burn', 'breakage'], 'short tubes, silica bonded round them, coarse grains; wear test with '
       'air sampling and electron microscope, new and weathered', 'No source found tested silica-bonded tubes for release. In one study of an '
       'epoxy floor coating airborne tubes stayed below what could be measured (PMC10780583, search extract).'),
    _p('rawcarb', 'nanotubes', 'factory', ['wear', 'vapor'], 'never a product: back into the carbide and chromium furnaces as their carbon, or into sealed parts'),
]


def _w(maker, agent, step, by_hand, control='automated and enclosed'):
    return dict(name='%s:%s' % (maker, agent), maker_ref=T(maker), agent_ref=agent, step=step, control=control, by_hand=by_hand,
                provenance_id=PROV, notes='')


CLEAN = 'filter change and repair: machine washed down first, mask and suit'
SEED_MAKING_HAZARDS = [
    _w('rawcarb', 'nanotubes', 'harvest', CLEAN), _w('carbslur', 'nanotubes', 'milling, wet', CLEAN), _w('solfilm', 'nanotubes', 'coating', CLEAN),
    _w('waxcnt', 'nanotubes', 'stirring into molten wax', CLEAN), _w('soapcnt', 'nanotubes', 'mixing and splashing', CLEAN),
    _w('blcnc', 'nanotubes', 'laser smoke from filled wax', CLEAN), _w('nanop', 'nanotubes', 'laser mist over the liquid', CLEAN),
    _w('waxback', 'nanotubes', 'melting and filtering used wax', CLEAN),
    _w('char', 'pah', 'tar and smoke', 'tar removal'), _w('char', 'carbon-monoxide', 'kiln gas', 'opening only when cold and aired'),
    _w('powder', 'charcoal-dust', 'grinding charcoal', CLEAN), _w('powder', 'quartz-dust', 'grinding sand and clay', CLEAN),
    _w('coatmet', 'chromium-6', 'cleaning the ore', CLEAN + '; rinse water turned to chromium(III) first'), _w('coatmet', 'carbon-monoxide', 'reduction', 'gas test before opening'),
    _w('tiox', 'acid-mist', 'leaching', 'filling and draining'), _w('tiox', 'titania-dust', 'drying', CLEAN),
    _w('sicgrain', 'sic-whiskers', 'furnace emptying', CLEAN), _w('crubber', 'nitrosamines', 'curing', 'none with sulfur alone'),
    _w('weld', 'chromium-6', 'welding chromium steel', 'by robot; low-chromium steel where a person welds'), _w('grinder', 'abrasive-dust', 'grinding', CLEAN),
    _w('plantboard', 'wood-dust', 'sawing and sanding', CLEAN), _w('laser', 'wood-dust', 'smoke from cutting wood', 'suction and filter'),
    _w('hclown', 'acid-mist', 'burner and washer', 'filling'),
]
SEED_SAFETY_ANALYSES = [dict(
    name=n, domain='product_safety', callable_ref='product_safety.custom.safety_checks:' + fn, description=d, params_json=J(p),
    enabled=True, is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('product-safety-screen', 'product_screen', {'product': "product_ref or ''"}, 'May it be used without cancer or breathing risk?'),
    ('product-safety-missing', 'not_screened', {'chain': LOOP}, 'Which things nobody has looked at yet.'),
    ('making-hazards', 'making_hazards', {'maker': "maker_ref or ''"}, 'What people must be kept away from while making it.'))]


def _pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from product_safety.material_health_seed import SEED_HEALTH_ANALYSES, SEED_MATERIAL_FORMS, SEED_MATERIAL_RISKS
    from product_safety.product_safety_basis import (HazardAgent, MakingHazard, MaterialForm, MaterialRisk, ProductHazard,
                                                     Protection)
    from product_safety.protection_seed import SEED_PROTECTION_ANALYSES, SEED_PROTECTIONS
    return [('HazardAgent', HazardAgent, SEED_HAZARD_AGENTS), ('ProductHazard', ProductHazard, SEED_PRODUCT_HAZARDS),
            ('MakingHazard', MakingHazard, SEED_MAKING_HAZARDS), ('AnalysisDefinition', AnalysisDefinition, SEED_SAFETY_ANALYSES + SEED_HEALTH_ANALYSES + SEED_PROTECTION_ANALYSES),
            ('Protection', Protection, SEED_PROTECTIONS),
            ('MaterialForm', MaterialForm, SEED_MATERIAL_FORMS), ('MaterialRisk', MaterialRisk, SEED_MATERIAL_RISKS)]


PRODUCT_SAFETY_SEED_PAIRS = _pairs()
