"""
@module waste_conversion.waste_conversion_seed

First catalogue (Dustin 2027-01-01): "for any types of gasses or byproducts that could cause harm in the atmosphere long
term we must have ways to directly convert them into something we use". Concentration limits are our own class limits. An
amount that is not known stays out; a conversion without a document is an idea, not a route.
"""
import json

PROV = 'waste-1'
LOOP = 'economic-loop-round-3'
GWP = 'IPCC AR6 WG1 Table 7.15, as repeated by the GHG Protocol list of August 2024 (seen in a search extract)'
CO_RULE = 'outdoor or hooded line, carbon monoxide alarm that stops the source, no flame near leaks'
J, T = json.dumps, (lambda x: '%s:%s' % (LOOP, x))


def _m(name, title, species, formula, form, lo, hi, rest, harm, gwp=None, rule='', notes='', must=True):
    return dict(name=name, title=title, species=species, formula=formula, form=form, fraction_min=lo, fraction_max=hi,
                rest=rest, harm_if_leaked=J(harm), harmful=bool(harm), gwp100=gwp, gwp_source=GWP if gwp else '',
                is_open_material=True, must_convert=must and bool(harm), leak_rule=rule, provenance_id=PROV, notes=notes)


SEED_WASTE_MATERIALS = [
    _m('co-rich', 'Carbon monoxide, rich and almost free of hydrogen', 'carbon-monoxide', 'CO', 'gas', .8, 1, 'carbon dioxide, '
       'a little argon', ['toxic', 'explosive', 'climate'], rule=CO_RULE, notes='From oxides heated with carbon in vacuum or argon. '
       'Its climate effect is indirect, so no gwp100 is given.'),
    _m('co-mixed', 'Wood gas: carbon monoxide with hydrogen', 'carbon-monoxide', 'CO', 'gas', .1, .8, 'hydrogen, nitrogen, carbon '
       'dioxide, tar', ['toxic', 'explosive', 'climate'], rule=CO_RULE, notes='Hydrogen above about 0.1 % gives open carbon '
       'threads instead of closed nanotubes (US 5,780,101), so this gas goes another way first.'),
    _m('co-dilute', 'Carbon monoxide, thin', 'carbon-monoxide', 'CO', 'gas', 0, .1, 'air or flue gas', ['toxic', 'climate'],
       rule=CO_RULE),
    _m('co2-rich', 'Carbon dioxide, rich', 'carbon-dioxide', 'CO2', 'gas', .8, 1, 'carbon monoxide, water',
       ['climate', 'suffocation'], 1.0, 'alarm in low rooms: heavier than air'),
    _m('co2-dilute', 'Carbon dioxide, thin', 'carbon-dioxide', 'CO2', 'gas', 0, .8, 'nitrogen, water', ['climate'], 1.0),
    _m('ch4-rich', 'Methane', 'methane', 'CH4', 'gas', .8, 1, 'carbon dioxide', ['climate', 'explosive'], 27.0,
       'gas alarm, flare as the last way out', 'gwp100 is the value for methane from plants'),
    _m('biogas', 'Digester gas: methane with carbon dioxide', 'methane', 'CH4', 'gas', .3, .8, 'carbon dioxide, hydrogen '
       'sulfide', ['climate', 'explosive', 'toxic'], 27.0, 'gas alarm, flare as the last way out'),
    _m('n2o-trace', 'Laughing gas from compost and soil', 'nitrous-oxide', 'N2O', 'gas', 0, .01, 'air', ['climate', 'ozone'],
       273.0, notes='Too thin to collect. Nothing we know converts it: it has to be avoided in the heap.'),
    _m('h2-waste', 'Hydrogen from side reactions', 'hydrogen', 'H2', 'gas', .5, 1, 'methane, water', ['explosive', 'climate'],
       rule='vent high, no pockets under roofs', notes='Its climate effect is indirect, so no gwp100 is given.'),
    _m('cl2', 'Chlorine from molten salt', 'chlorine', 'Cl2', 'gas', .5, 1, 'air', ['toxic', 'air-quality'],
       rule='sealed cell under slight suction, lye scrubber always ready'),
    _m('so2', 'Sulfur dioxide', 'sulfur-dioxide', 'SO2', 'gas', 0, 1, 'air', ['toxic', 'air-quality']),
    _m('h2s', 'Hydrogen sulfide', 'hydrogen-sulfide', 'H2S', 'gas', 0, .05, 'digester gas or air', ['toxic', 'air-quality']),
    _m('nox', 'Nitrogen oxides from very hot air', 'nitrogen-oxides', 'NO2', 'gas', 0, .01, 'air', ['toxic', 'air-quality']),
    _m('organic-fumes', 'Smoke and fumes of oil, wax, resin and rubber', 'organic-vapor', '', 'vapor', 0, 1, 'air',
       ['toxic', 'air-quality', 'explosive']),
    _m('oil-mist', 'Oil mist from vacuum pumps', 'oil', '', 'particles', 0, 1, 'the pumped gas', ['air-quality']),
    _m('metal-dust', 'Metal dust and chips', 'metal', '', 'particles', 0, 1, 'air, coolant', ['particles', 'explosive'],
       rule='titanium, magnesium, aluminum: dry, apart, never with water'),
    _m('mineral-dust', 'Stone, ceramic and carbide dust', 'mineral', '', 'particles', 0, 1, 'air', ['particles', 'toxic'],
       rule='wet or under suction; quartz dust destroys lungs'),
    _m('nanotube-dust', 'Loose nanotubes and nanoparticles', 'carbon-nanotube', 'C', 'particles', 0, 1, 'air',
       ['particles', 'toxic'], rule='closed reactor, collected wet, never swept dry'),
    _m('iron-chloride-liquor', 'Spent acid with iron', 'iron-chloride', 'FeCl2', 'liquid', .05, .6, 'water, acid', ['water']),
    _m('oxygen-rich', 'Oxygen-rich gas from the nitrogen and argon machines', 'oxygen', 'O2', 'gas', .25, 1, 'nitrogen, argon',
       [], rule='no oil or grease: fire is fierce in it', notes='Harmless to the air; useful for hotter, cleaner burning.'),
]


def _s(maker, waste, process, reaction='', product='', formula='', temp='', rhythm='batch', basis='', notes=''):
    return dict(name='%s:%s' % (maker, waste), maker_ref=T(maker), process=process, waste_ref=waste, reaction=reaction,
                product_formula=product, waste_formula=formula, temperature_c=temp, rhythm=rhythm,
                basis=basis or ('balanced equation, full conversion' if reaction else 'known to occur; amount not known'),
                provenance_id=PROV, notes=notes)


SEED_WASTE_SOURCES = [
    _s('coatmet', 'co-rich', 'chromium oxide with charcoal in vacuum', 'Cr2O3 + 3 C -> 2 Cr + 3 CO', 'Cr', 'CO', '1200 to 1400'),
    _s('tic', 'co-rich', 'titanium oxide with charcoal', 'TiO2 + 3 C -> TiC + 2 CO', 'TiC', 'CO', '1400 to 1800'),
    _s('alnew', 'co-rich', 'aluminum oxide with charcoal', 'Al2O3 + 3 C -> 2 Al + 3 CO', 'Al', 'CO', 'above 2000'),
    _s('sicgrain', 'co-rich', 'sand with charcoal', 'SiO2 + 3 C -> SiC + 2 CO', 'SiC', 'CO', 'above 2000'),
    _s('siown', 'co-rich', 'sand with charcoal', 'SiO2 + 2 C -> Si + 2 CO', 'Si', 'CO', 'above 1900'),
    _s('iron', 'co-mixed', 'iron oxide with charcoal', 'Fe2O3 + 3 C -> 2 Fe + 3 CO', 'Fe', 'CO', notes='upper limit for carbon '
       'monoxide: part of it reduces more ore and leaves as carbon dioxide'),
    _s('char', 'co-mixed', 'wood heated without air'), _s('char', 'organic-fumes', 'tar and wood vinegar'),
    _s('digester', 'biogas', 'plant waste digested without air', 'C6H12O6 -> 3 CH4 + 3 CO2', 'CH4', 'CH4', rhythm='steady',
       notes='per kg of methane; written for sugar'),
    _s('digester', 'co-mixed', 'plant waste gasified', rhythm='steady'), _s('digester', 'h2s', 'sulfur in the plants', rhythm='steady'),
    _s('lime', 'co2-rich', 'limestone burnt to quicklime', 'CaCO3 -> CaO + CO2', 'CaO', 'CO2', 'about 900', notes='the wheel '
       'shows lime as natural; burning it gives this off'),
    _s('magown', 'co2-dilute', 'strontium carbonate with iron oxide', 'SrCO3 + 6 Fe2O3 -> SrFe12O19 + CO2', 'SrFe12O19', 'CO2',
       'about 1250'),
    _s('glass', 'co2-dilute', 'sand with potash', 'K2CO3 + 2 SiO2 -> K2Si2O5 + CO2', 'K2Si2O5', 'CO2', 'about 1500',
       notes='water glass part only; lime adds more'),
    _s('bio', 'co2-rich', 'sugar fermented to alcohol', 'C6H12O6 -> 2 C2H6O + 2 CO2', 'C2H6O', 'CO2', 'about 30', 'steady',
       notes='lactic acid for plastic gives none'),
    _s('compost', 'n2o-trace', 'wet, airless spots in the heap', rhythm='steady'),
    _s('compost', 'co2-dilute', 'rotting', rhythm='steady'),
    _s('sodium', 'cl2', 'molten salt split by current', '2 NaCl -> 2 Na + Cl2', 'Na', 'Cl2', 'about 600', 'steady'),
    _s('battery', 'so2', 'only when a cell fails and sulfur burns'), _s('seals', 'h2s', 'rubber cured with sulfur'),
    _s('seals', 'organic-fumes', 'rubber cured hot'), _s('hotkiln', 'nox', 'air above about 1500 °C'),
    _s('varnish', 'organic-fumes', 'oil and resin boiled'), _s('molds', 'organic-fumes', 'wax melted and burnt out'),
    _s('furnace', 'organic-fumes', 'hot steel into quench oil'), _s('vacown', 'oil-mist', 'pump outlet', rhythm='steady'),
    _s('billmod', 'metal-dust', 'milling'), _s('grinder', 'metal-dust', 'grinding'), _s('powder', 'mineral-dust', 'milling and sieving'),
    _s('rawcarb', 'nanotube-dust', 'harvest of the reactor'), _s('nanop', 'nanotube-dust', 'nanoparticles made and mixed'),
    _s('tiox', 'iron-chloride-liquor', 'titanium ore leached with hydrochloric acid', 'FeTiO3 + 2 HCl -> TiO2 + FeCl2 + H2O',
       'TiO2', 'FeCl2', notes='the strong-acid way of the patents; not the plant acid on the wheel'),
    _s('airsep', 'oxygen-rich', 'what the nitrogen sieve holds back', rhythm='steady'),
    _s('argline', 'oxygen-rich', 'what the argon sieve holds back', rhythm='steady'),
]


def _c(waste, product, title, machines, reaction='', used='', out='', role='preferred', also=(), leaves=(), cond='',
       docs=(), holds='', gap='', notes=''):
    return dict(name='%s:to:%s' % (waste, product), waste_ref=waste, product_ref=T(product), product_title=title, role=role,
                reaction=reaction, waste_formula=used, product_formula=out, machines_json=J([T(x) for x in machines]),
                also_needs_json=J(list(also)), leaves_json=J(list(leaves)), conditions=cond, state='documented' if docs else 'idea',
                holds_for=holds, documents_json=J(list(docs)), gap=gap, provenance_id=PROV, notes=notes)


SEED_WASTE_CONVERSIONS = [
    _c('co-rich', 'rawcarb', 'Raw carbon: nanotubes, soot and iron', ['gashold', 'dustcol', 'cntreact'], '2 CO -> C + CO2', 'CO', 'C', also=['iron catalyst on '
       'silica or alumina'], leaves=['co2-rich', 'nanotube-dust'], cond='300 to 800 °C preferred, dried and reduced catalyst, at most '
       '0.1 % hydrogen at 400 °C, 15 h or more for tubes, carbon dioxide may be present (US 5,780,101)', docs=['us-5780101',
       'us-5965267'], holds='as long as the tubes are not burnt', gap='the tubes must be thinner than 30 nm, shorter than 5 micrometers and tangled: thicker and longer ones are presumed to '
       'cause cancer by breathing (EU risk committee 2022); the patent shows about 15 nm. Yield per gram of catalyst, share of tubes among shells and '
       'threads, and cleaning are not known for our gas'),
    _c('co-rich', 'iron', 'Iron', ['gashold', 'kiln'], 'Fe2O3 + 3 CO -> 2 Fe + 3 CO2', 'CO', 'Fe', 'fallback', leaves=['co2-rich'],
       notes='takes the gas whenever the nanotube reactor is full or stopped'),
    _c('co-rich', 'power', 'Heat', ['fumeburn'], '2 CO + O2 -> 2 CO2', 'CO', 'CO2', 'last resort', leaves=['co2-dilute'],
       notes='safety flare that heats something'),
    _c('co-mixed', 'iron', 'Iron', ['gashold', 'kiln'], 'Fe2O3 + 3 CO -> 2 Fe + 3 CO2', 'CO', 'Fe', leaves=['co2-dilute'],
       notes='the hydrogen in it reduces ore too'),
    _c('co-mixed', 'h2', 'Hydrogen', ['gashold', 'scrub'], 'CO + H2O -> H2 + CO2', 'CO', 'H2', 'fallback', also=['iron oxide catalyst'],
       leaves=['co2-rich', 'h2-waste']),
    _c('co-dilute', 'power', 'Heat', ['fumeburn'], '2 CO + O2 -> 2 CO2', 'CO', 'CO2', leaves=['co2-dilute']),
    _c('co2-rich', 'castone', 'Stone parts hardened by carbon dioxide', ['gashold', 'carbcure', 'vacown'], 'CaSiO3 + CO2 -> CaCO3 + SiO2',
       'CO2', 'CaCO3', also=['calcium or magnesium silicate: rock, ash or slag'], cond='part dewatered under vacuum, then gas at 0.01 to '
       '0.5 bar over the air; 30 to 90 % of the strength after 15 minutes claimed for cement (US 4,362,679)', docs=['us-4362679'],
       holds='as stone', gap='uptake and strength of our own geopolymer unknown; a fly ash mix took up 4.8 % of its weight and lost '
       'strength (Harirchi and Yang 2022, abstract)', notes='The patent names cement, slag, lime, magnesium oxide and water glass as '
       'binders and allows waste gas of different strength. Plain alkali geopolymer forms soda salts that wash out: it needs calcium or '
       'magnesium. Quicklime only takes back what burning it gave off.'),
    _c('co2-rich', 'rawcarb', 'Carbon monoxide again, then nanotubes', ['cobed', 'cntreact'], 'CO2 + C -> 2 CO', 'CO2', 'CO', 'fallback',
       also=['charcoal', 'heat'], leaves=['co-rich'], notes='Multiplies nanotubes from charcoal; the last share still has to become stone.'),
    _c('co2-rich', 'algae', 'Algae', ['algae'], role='last resort', holds='until the algae rot or are burnt'),
    _c('co2-dilute', 'castone', 'Stone parts hardened by carbon dioxide', ['dustcol', 'carbcure', 'vacown'], 'CaSiO3 + CO2 -> CaCO3 + SiO2',
       'CO2', 'CaCO3', also=['calcium or magnesium silicate: rock, ash or slag'], cond='as rich gas, slower', docs=['us-4362679'],
       holds='as stone', gap='speed in thin gas not stated in the pages read'),
    _c('co2-dilute', 'algae', 'Algae', ['algae'], role='fallback', holds='until the algae rot or are burnt'),
    _c('ch4-rich', 'rawcarb', 'Carbon threads and nanotubes, with hydrogen', ['gashold', 'cntreact'], 'CH4 -> C + 2 H2', 'CH4', 'C',
       leaves=['h2-waste', 'nanotube-dust'], cond='metal particles, 850 to 1200 °C (US 4,663,230, for carbon gases in general)',
       docs=['us-4663230'], gap='methane as the gas and iron as the metal not checked in the text', holds='as long as it is not burnt'),
    _c('biogas', 'power', 'Winter fuel and heat', ['gashold', 'engine'], 'CH4 + 2 O2 -> CO2 + 2 H2O', 'CH4', 'CO2', leaves=['co2-dilute'],
       notes='plant carbon goes back to the air unless the flue gas is cured into stone'),
    _c('h2-waste', 'h2', 'Stored hydrogen', ['gashold', 'h2']),
    _c('cl2', 'hclown', 'Hydrochloric acid', ['scrub'], 'H2 + Cl2 -> 2 HCl', 'Cl2', 'HCl', also=['hydrogen', 'water'],
       gap='the burner can explode; no source read', notes='the acid leaches titanium ore'),
    _c('so2', 'plaster', 'Plaster', ['scrub'], '2 CaCO3 + 2 SO2 + O2 + 4 H2O -> 2 CaSO4H4O2 + 2 CO2', 'SO2', 'CaSO4H4O2',
       leaves=['co2-dilute'], notes='plaster written CaSO4H4O2 = calcium sulfate with two waters'),
    _c('h2s', 'seals', 'Sulfur for rubber', ['scrub'], '2 H2S + O2 -> 2 S + 2 H2O', 'H2S', 'S', also=['iron oxide']),
    _c('nox', 'compost', 'Nitrate fertilizer', ['scrub'], '2 NO2 + 2 KOH -> KNO3 + KNO2 + H2O', 'NO2', 'KNO3', also=['potash lye'],
       gap='nitrogen monoxide hardly dissolves and must be oxidized first'),
    _c('organic-fumes', 'power', 'Heat', ['fumeburn'], leaves=['co2-dilute'], notes='tar is better condensed first and used as binder'),
    _c('oil-mist', 'oil', 'Oil', ['dustcol'], notes='runs back into the pump'),
    _c('metal-dust', 'bar', 'Metal', ['dustcol', 'sortb', 'coil'], notes='each metal apart; titanium goes into titanium blocks instead'),
    _c('mineral-dust', 'concrete', 'Filler in geopolymer', ['dustcol', 'powder']),
    _c('nanotube-dust', 'tic', 'Carbon for the carbide furnace', ['dustcol', 'sinter'], 'TiO2 + 3 C -> TiC + 2 CO', 'C', 'TiC', leaves=[],
       gap='not tried: raw carbon in place of charcoal', notes='the heat turns the tubes into carbide, none is left; the gas goes round again'),
    _c('iron-chloride-liquor', 'hclown', 'Acid again, and iron oxide', ['scrub', 'furnace'], '4 FeCl2 + 4 H2O + O2 -> 2 Fe2O3 + 8 HCl',
       'FeCl2', 'HCl', docs=['us-3825419'], gap='acid-proof hot parts'),
    _c('oxygen-rich', 'power', 'Hotter, cleaner burning', ['fumeburn']),
]
SEED_WASTE_ANALYSES = [dict(
    name=n, domain='waste_conversion', callable_ref='waste_conversion.custom.waste_checks:' + fn, description=d,
    params_json=J(p), enabled=True, is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('waste-uses', 'waste_uses', {'waste': 'WasteMaterial name'}, 'One waste: where it comes from and every way to use it.'),
    ('waste-closure', 'waste_closure', {'state': 'idea, documented, calculated or shown'},
     'Whether every harmful waste ends in a product, and which do not.'),
    ('waste-plan', 'waste_plan', {'maker': T('tic'), 'kg': 1.0, 'recycle': 0.0},
     'Kilograms of waste from making something and the most that can be made of it.'))]


def _pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from waste_conversion.waste_composite_seed import (SEED_WASTE_COMPOSITE_ANALYSES, SEED_WASTE_COMPOSITE_SAMPLES,
                                                       SEED_WASTE_COMPOSITES)
    from waste_conversion.waste_conversion_basis import (WasteComposite, WasteCompositeSample, WasteConversion, WasteMaterial,
                                                         WasteSource)
    return [('WasteMaterial', WasteMaterial, SEED_WASTE_MATERIALS), ('WasteSource', WasteSource, SEED_WASTE_SOURCES),
            ('WasteConversion', WasteConversion, SEED_WASTE_CONVERSIONS),
            ('WasteComposite', WasteComposite, SEED_WASTE_COMPOSITES),
            ('WasteCompositeSample', WasteCompositeSample, SEED_WASTE_COMPOSITE_SAMPLES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_WASTE_ANALYSES + SEED_WASTE_COMPOSITE_ANALYSES)]


WASTE_CONVERSION_SEED_PAIRS = _pairs()
