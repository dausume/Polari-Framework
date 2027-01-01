"""
@module product_safety.material_health_seed

Ratings of the materials talked about for the loop (Dustin 2027-01-01). Standings: S sourced, E expected from prior data,
J judged by us, C confirmed by a person. Nothing here is a safety data sheet.
"""
import json

PROV = 'safe-2'
LOOP = 'economic-loop-round-3'
IARC = 'IARC list, volumes 1-123'
OSHA = '29 CFR 1910.1000 Table Z-1 (law.cornell.edu, read 2027-01-01)'
ROUTE = dict(b='breathing', c='cancer', s='skin', e='eyes', w='swallowing', f='fire', n='environment')
STAND = dict(S='sourced', E='expected', J='judged', C='confirmed')
LEVEL = {'0': 'none', '1': 'low', '2': 'moderate', '3': 'high', '?': 'unknown'}
SEED_MATERIAL_FORMS, SEED_MATERIAL_RISKS = [], []


def _f(ref, title, form, worn, *ratings, fine=None, coarse=None, size='', notes=''):
    """ratings: 'b3S' = breathing, high, sourced; then the reason, the source, and a legal air limit if one was read"""
    name = ref.replace('waste:', 'waste-') + ':' + form
    SEED_MATERIAL_FORMS.append(dict(
        name=name, material_ref=ref if ref.startswith('waste:') else '%s:%s' % (LOOP, ref), title=title, form=form, finest_um=fine,
        coarsest_um=coarse, size_basis=size, dust_when_worn=worn, provenance_id=PROV, notes=notes))
    for r in ratings:
        code, why, source, limit = (tuple(r) + ('', None))[:4] if len(r) < 4 else r
        if source.startswith((OSHA, 'IPCC')) and code[2] == 'S':
            code = code[:2] + 'E'           # the limit or factor is read, how bad that is remains our reading of it
        SEED_MATERIAL_RISKS.append(dict(
            name='%s:%s' % (name, ROUTE[code[0]]), form_ref=name, route=ROUTE[code[0]], level=LEVEL[code[1]], standing=STAND[code[2]],
            why=why, source=source, confirmed_by='Dustin' if code[2] == 'C' else '', air_limit=limit[0] if limit else None,
            air_limit_unit=limit[1] if limit else '', air_limit_note=limit[2] if limit else '',
            air_limit_standing=('expected' if 'not read' in limit[2] else 'sourced') if limit else '', provenance_id=PROV, notes=''))


DUST = ('b2S', 'any fine dust burdens the lungs', OSHA, (5.0, 'mg/m3', 'breathable part; 15 total; general dust limit'))
G3 = lambda what: ('c1S', what + ' is group 3: not classifiable, which is not the same as safe', IARC)
SMALL = 'target or estimate, not measured'

# ---- silica and sol-gel
_f('solgel', 'Sol-gel silica, as coating or glassy solid', 'solid', 'low', ('b1E', 'no dust while whole'), G3('glassy silica'), ('s1C',
   'used on cookware surfaces'), ('w1C', 'used on cookware surfaces'), ('f0E', 'does not burn'), ('n0E', 'sand-like'), notes='Firing too hot turns it '
   'into cristobalite, group 1 as dust; the temperature is not sourced yet.')
_f('solgel', 'Sol-gel silica, as fine powder', 'powder', 'high', ('b2E', 'fine dust; much less harmful than quartz'), G3('glassy silica'), ('s1E', 'dries '
   'the skin'), ('e2E', 'scratches'), ('w1E', 'used on cookware surfaces'), ('f0E', 'does not burn'), fine=.01, coarse=10, size=SMALL)
_f('sgbead', 'Coarse sol-gel silica beads', 'beads', 'low', ('b1J', 'too coarse to breathe in; crushing would make fine dust'), G3('glassy silica'), ('s1E',
   'same material as cookware surfaces'), ('e2J', 'hard grains'), ('w1E', 'same material as cookware surfaces'), ('f0E', 'does not burn'),
   ('n0E', 'sand-like'), fine=100, coarse=500, size=SMALL)
# ---- nanotubes and their bound forms
NT = ('c2E', 'one kind (MWCNT-7) is group 2B, all others group 3; ours is unknown', IARC)
REL = (.001, 'mg/m3', 'NIOSH recommendation 2013-145, as elemental carbon')
_f('rawcarb', 'Raw reactor carbon', 'powder', 'high', ('b3S', 'nanotube dust', 'NIOSH 2013-145 (antistatic report)', REL), NT, ('s2J', 'not known; gloves'), ('f2S',
   'weak dust explosion, hard to light; fine iron may heat by itself', 'PMC4599873'), ('n2J', 'lasts very long'), fine=.01, coarse=100, size=SMALL)
_f('cnt', 'Cleaned carbon nanotubes', 'powder', 'high', ('b3S', 'nanotube dust', 'NIOSH 2013-145 (antistatic report)', REL), NT, ('s2J', 'not known; gloves'), ('f2S',
   'weak dust explosion, hard to light', 'PMC4599873'), ('n2J', 'lasts very long'), fine=.01, coarse=100, size=SMALL)
_f('soapcnt', 'Soap-bound nanotubes in water', 'liquid', 'high', ('b2J', 'none while wet; mist and dried spills are as bad as the powder'), NT, ('s2J',
   'soapy, tubes on skin'), ('e2E', 'soap irritates'), ('f0E', 'water'), ('n2J', 'never into the drain'))
_f('waxcnt', 'Wax-bound nanotubes', 'solid', 'moderate', ('b2J', 'little dust while cold; laser and burning free the tubes'), NT, ('f2E', 'wax burns'),
   ('n2J', 'lasts very long'))
_f('nanowax', 'Nanocomposite wax for BLCNC', 'solid', 'moderate', ('b2J', 'laser smoke carries the filler'), ('c?J', 'depends on the filler'), ('f2E', 'wax burns'))
_f('sicnt', 'Silica-bonded nanotubes, fine', 'powder', 'high', ('b3J', 'fine enough to breathe; whether the silica helps is not known'), NT, ('f1J', 'glass shell'),
   ('n2J', 'lasts very long'), fine=.1, coarse=100, size=SMALL)
_f('sicntbead', 'Coarse silica-bonded nanotube beads', 'beads', 'unknown', ('b1J', 'too coarse to breathe in while whole; release in wear not tested'), NT, ('s1J',
   'glass surface'), ('e2J', 'hard grains'), ('w?J', 'no data'), ('f1J', 'fire may free the tubes'), ('n2J', 'lasts very long'), fine=100, coarse=500, size=SMALL)
_f('solfilm', 'Clear sol-gel film with nanotubes', 'solid', 'unknown', ('b1J', 'thin and bonded; wear not tested'), NT, ('f0E', 'does not burn'))
_f('nanop', 'Nanoparticles from the laser, in liquid', 'liquid', 'high', ('b2J', 'none while wet; mist and dried spills can be breathed in'), ('c?J', 'depends on the '
   'metal'), ('n2J', 'metal particles harm water life'))
# ---- charcoal and what it is mixed into
TAR = ('c2E', 'tar left in poorly burnt charcoal holds benzo[a]pyrene, group 1; below 1 mg/kg is the strict biochar limit', IARC + '; European Biochar '
       'Certificate 10.3')
_f('char', 'Charcoal, lumps and grains', 'solid', 'high', ('b1E', 'little dust as lumps'), TAR, ('s1E', 'dirty, mild'), ('w1E', 'used as medicine when clean'), ('f2E',
   'burns; fresh charcoal can light itself'), ('n0E', 'stays in soil'))
_f('char', 'Charcoal, ground', 'powder', 'high', ('b2E', 'fine dust; no class found for charcoal itself, soot-like carbon black is 2B', IARC), TAR, ('e2E', 'dust'), ('f3E',
   'dust can explode'), fine=1, coarse=1000, size=SMALL)
_f('carbslur', 'Charcoal suspension', 'liquid', 'high', ('b1J', 'none while wet'), TAR, ('s1E', 'stains'), ('f0E', 'water'))
_f('esdfloor', 'Antistatic mineral floor', 'solid', 'low', ('b1J', 'sealed, no quartz; wear test missing'), ('c1J', 'clean charcoal, no quartz'), ('f0E', 'does not '
   'burn'))
_f('lino', 'Conductive linoleum', 'solid', 'low', ('b1J', 'bound in oil; smell while curing'), ('c1J', 'clean charcoal, no lead'), ('f1E', 'burns slowly'))
_f('carbpaint', 'Water glass carbon paint, dry', 'solid', 'moderate', ('b1J', 'chalks if unsealed'), ('c1J', 'clean charcoal'), ('f0E', 'does not burn'))
_f('carbpaint', 'Water glass carbon paint, wet', 'liquid', 'none', ('s2E', 'alkaline'), ('e3E', 'alkaline, can burn the eye'), ('f0E', 'water'))
_f('crubber', 'Charcoal-filled natural rubber', 'solid', 'moderate', ('b1J', 'rubbed-off crumbs; wear test missing'), ('c1E', 'sulfur cure alone forms no '
   'nitrosamines; clean charcoal'), ('s2E', 'natural rubber can cause allergy'), ('f2E', 'burns with thick smoke'))
_f('rubber', 'Natural rubber', 'solid', 'moderate', ('b1E', 'little dust'), ('s2E', 'latex allergy; guayule is said to cause less'), ('f2E', 'burns'))
_f('cpla', 'Antistatic plant plastic', 'solid', 'low', ('b1J', 'sanding makes dust'), ('c1J', 'clean charcoal'), ('f2E', 'burns'))
_f('cpaper', 'Conductive paper', 'solid', 'low', ('b1J', 'dust when cut'), ('c1J', 'clean charcoal'), ('f3E', 'burns'))
_f('crope', 'Plant rope with rubber skin', 'solid', 'low', ('b1J', 'fiber dust when cut'), ('s1E', 'latex allergy possible'), ('f2E', 'burns'))
_f('graphown', 'Graphite from plants', 'powder', 'high', ('b2S', 'dust', OSHA, (5.0, 'mg/m3', 'made graphite, breathable part')), ('c1E', 'no entry of its own found'),
   ('f1E', 'hard to light'), fine=1, coarse=500, size=SMALL)
# ---- mineral binders
_f('concrete', 'Geopolymer, hard', 'solid', 'moderate', ('b1E', 'harmless while whole; quartz sand makes cutting dust group 1'), ('c1E', 'quartz stays bound until cut',
   IARC), ('s1E', 'mild once hard'), ('f0E', 'does not burn'))
_f('concrete', 'Geopolymer, fresh', 'liquid', 'none', ('s3E', 'strong alkali burns'), ('e3E', 'strong alkali blinds'), ('w3E', 'strong alkali'), ('f0E', 'water'))
_f('castone', 'Stone hardened by carbon dioxide', 'solid', 'moderate', ('b1E', 'quartz-free filler'), G3('wollastonite'), ('f0E', 'does not burn'))
_f('casil', 'Calcium and magnesium silicate, ground', 'powder', 'high', ('b2S', 'dust', OSHA, (5.0, 'mg/m3', 'calcium silicate, breathable part')), ('c1S', 'wollastonite is '
   'group 3; olivine rock must be checked for asbestos', IARC), ('f0E', 'does not burn'), fine=1, coarse=200, size=SMALL)
_f('sand', 'Quartz sand and its dust', 'powder', 'high', ('b3E', 'scars the lungs'), ('c3S', 'quartz dust is group 1', IARC), ('f0E', 'does not burn'), fine=1,
   coarse=2000, size=SMALL)
_f('clay', 'Clay powder', 'powder', 'high', ('b2S', 'dust', OSHA, (5.0, 'mg/m3', 'kaolin, breathable part')), ('c2E', 'natural clay often holds quartz', IARC), ('f0E',
   'does not burn'), fine=.5, coarse=100, size=SMALL)
_f('lime', 'Burnt lime', 'powder', 'high', ('b3S', 'burns the airways', OSHA, (5.0, 'mg/m3', 'calcium oxide')), ('s3E', 'burns wet skin'), ('e3E', 'can blind'), ('f1E',
   'heats up with water'), fine=1, coarse=1000, size=SMALL)
_f('plaster', 'Plaster', 'powder', 'high', ('b2S', 'dust', OSHA, (5.0, 'mg/m3', 'breathable part')), ('s1E', 'mild'), ('e2E', 'dust'), ('f0E', 'does not burn'), fine=1,
   coarse=200, size=SMALL)
_f('zeol', 'Zeolite beads', 'beads', 'moderate', ('b1E', 'dust when beads rub'), ('c1S', 'zeolites other than erionite are group 3; fibrous erionite is group 1', IARC), ('f0E',
   'does not burn'), fine=500, coarse=3000, size=SMALL)
_f('glass', 'Glass and thick glass fiber', 'solid', 'low', ('b1E', 'thin broken fibers irritate'), ('c1S', 'insulation glass wool is group 3', IARC), ('s2E', 'itching'),
   ('f0E', 'does not burn'))
# ---- abrasives, ceramics, ferrite
_f('alumina', 'Aluminum oxide grain', 'powder', 'high', ('b2S', 'dust', OSHA, (5.0, 'mg/m3', 'breathable part')), ('f0E', 'does not burn'), fine=1, coarse=500, size=SMALL)
_f('sicgrain', 'Silicon carbide grain', 'powder', 'high', ('b2E', 'dust', OSHA + ', summary only', (5.0, 'mg/m3', 'breathable part, not read word for word')), ('c3S',
   'whiskers group 2A, fibers 2B, work at the Acheson furnace group 1; round grain itself not listed', IARC), ('f0E', 'does not burn'), fine=1, coarse=500, size=SMALL)
_f('tic', 'Titanium carbide', 'powder', 'high', ('b2J', 'dust; no cobalt in ours'), ('c1J', 'no entry found'), ('f2E', 'fine metal-like powder can burn'), fine=.5, coarse=50,
   size=SMALL)
_f('tiox', 'Titanium dioxide', 'powder', 'high', ('b2E', 'dust', OSHA + ', summary only', (15.0, 'mg/m3', 'total dust, not read word for word')), ('c2S', 'group 2B as dust', IARC),
   ('f0E', 'does not burn'), fine=.1, coarse=50, size=SMALL)
_f('magown', 'Ferrite magnets', 'solid', 'moderate', ('b1E', 'grinding dust'), G3('iron oxide'), ('f0E', 'does not burn'))
# ---- metals
_f('tiown', 'Titanium metal', 'solid', 'moderate', ('b1E', 'none as a block'), ('c1S', 'titanium implants are group 3', IARC), ('s0E', 'used as implants'), ('f1E', 'chips burn '
   'fiercely, water makes it worse'))
_f('timet', 'Titanium turnings', 'powder', 'high', ('b1E', 'coarse'), ('f3E', 'burn fiercely in air, nitrogen and carbon dioxide'), fine=50, coarse=5000, size=SMALL)
_f('coatmet', 'Chromium metal', 'solid', 'moderate', ('b1S', 'dust only', OSHA, (1.0, 'mg/m3', 'metal and insoluble salts')), ('c1S', 'metal and chromium(III) are group 3; '
   'chromium(VI) is group 1', IARC), ('s1E', 'mild'), ('f1E', 'powder burns'))
_f('crmn', 'Chromium and manganese ore', 'powder', 'high', ('b3S', 'manganese harms the nerves', OSHA, (5.0, 'mg/m3', 'manganese, ceiling')), ('c2E', 'roasting with alkali makes '
   'chromium(VI), group 1', IARC), fine=1, coarse=1000, size=SMALL)
_f('calmet', 'Calcium metal', 'solid', 'high', ('s3E', 'burns wet skin'), ('e3E', 'burns'), ('f3E', 'makes hydrogen with water'))
_f('magmet', 'Magnesium metal', 'solid', 'high', ('b1S', 'smoke of burning metal', OSHA, (15.0, 'mg/m3', 'magnesium oxide fume')), ('f3E', 'chips burn, water makes it worse'))
_f('sodium', 'Sodium metal', 'solid', 'none', ('s3E', 'burns skin'), ('e3E', 'blinds'), ('f3E', 'explodes with water'))
_f('copper', 'Copper', 'solid', 'moderate', ('b1S', 'smoke when melted', OSHA, (.1, 'mg/m3', 'fume')), ('n2E', 'harms water life'), ('f0E', 'solid does not burn'))
_f('nickel', 'Nickel wire and sheet', 'solid', 'low', ('b2S', 'dust and fume', OSHA, (1.0, 'mg/m3', 'metal and insoluble')), ('c2S', 'metal is group 2B', IARC), ('s3E',
   'common allergy'))
_f('alown', 'Aluminum', 'solid', 'moderate', ('b1S', 'dust only', OSHA, (5.0, 'mg/m3', 'breathable part')), ('f1E', 'fine powder explodes'))
_f('bar', 'Steel', 'solid', 'moderate', ('b2S', 'grinding and welding smoke', OSHA, (10.0, 'mg/m3', 'iron oxide fume')), ('c1E', 'solid steel none; welding chromium steel makes '
   'chromium(VI)', IARC), ('f0E', 'solid does not burn'))
# ---- organics and chemicals
_f('wax', 'Plant wax', 'solid', 'none', ('b1E', 'smoke when too hot'), ('s0E', 'used in cosmetics'), ('w1E', 'some are food grade'), ('f2E', 'burns'))
_f('soap', 'Plant soap', 'solid', 'low', ('s1E', 'mild when no lye is left'), ('e2E', 'stings'), ('f1E', 'hard to light'))
_f('oil', 'Plant oil', 'liquid', 'none', ('b1E', 'mist; smoke when burnt'), ('w0E', 'food'), ('f2E', 'burns; soaked rags can light themselves'))
_f('varnish', 'Tung oil varnish, wet', 'liquid', 'none', ('b2E', 'fumes while baking'), ('s2E', 'can cause allergy'), ('f2E', 'burns; soaked rags can light themselves'))
_f('pla', 'Plant plastic', 'solid', 'low', ('b1E', 'printing fumes'), ('w1E', 'used for food packs'), ('f2E', 'burns'))
_f('sulfur', 'Sulfur', 'powder', 'moderate', ('b2E', 'dust irritates'), ('e2E', 'irritates'), ('f3E', 'burns to sulfur dioxide; dust explodes'), fine=10, coarse=1000, size=SMALL)
_f('hclown', 'Hydrochloric acid', 'liquid', 'none', ('b3S', 'mist burns the airways', OSHA, (5.0, 'ppm', 'ceiling')), ('c2S', 'hydrochloric acid itself is group 3; mists of strong '
   'acids as a job are group 1', IARC), ('s3E', 'burns'), ('e3E', 'blinds'), ('n2E', 'kills water life until neutral'))
# ---- gases of the waste catalogue
CO = ('b3S', 'poison without smell', OSHA, (50.0, 'ppm', ''))
for _w, _t in (('co-rich', 'Carbon monoxide, rich'), ('co-mixed', 'Wood gas'), ('co-dilute', 'Carbon monoxide, thin')):
    _f('waste:' + _w, _t, 'gas', 'none', CO, ('f%sE' % ('1' if _w == 'co-dilute' else '3'), 'burns and explodes when rich enough'), ('n1E', 'lengthens the life of methane'))
CO2 = ('b2S', 'suffocates in low rooms', OSHA, (5000.0, 'ppm', ''))
_f('waste:co2-rich', 'Carbon dioxide, rich', 'gas', 'none', CO2, ('f0E', 'does not burn'), ('n3S', 'warms the climate', 'IPCC AR6, gwp100 1'))
_f('waste:co2-dilute', 'Carbon dioxide, thin', 'gas', 'none', ('b1E', 'stale air'), ('f0E', 'does not burn'), ('n3S', 'warms the climate', 'IPCC AR6, gwp100 1'))
for _w, _t in (('ch4-rich', 'Methane'), ('biogas', 'Digester gas')):
    _f('waste:' + _w, _t, 'gas', 'none', ('b%sE' % ('3' if _w == 'biogas' else '1'), 'hydrogen sulfide in it is poison' if _w == 'biogas' else 'displaces air'), ('f3E', 'explodes'),
       ('n3S', 'warms the climate', 'IPCC AR6, gwp100 27.0'))
_f('waste:n2o-trace', 'Laughing gas, trace', 'gas', 'none', ('b1E', 'far too thin to act'), ('n3S', 'warms the climate, harms ozone', 'IPCC AR6, gwp100 273'))
_f('waste:h2-waste', 'Hydrogen', 'gas', 'none', ('b1E', 'displaces air'), ('f3E', 'explodes very easily'))
_f('waste:cl2', 'Chlorine', 'gas', 'none', ('b3S', 'burns the lungs', OSHA, (1.0, 'ppm', 'ceiling')), ('e3E', 'burns'), ('n2E', 'kills plants and water life'))
_f('waste:so2', 'Sulfur dioxide', 'gas', 'none', ('b3E', 'burns the airways', OSHA + ', summary only', (5.0, 'ppm', 'not read word for word')), G3('sulfur dioxide'), ('n2E', 'acid rain'))
_f('waste:h2s', 'Hydrogen sulfide', 'gas', 'none', ('b3E', 'deadly; the nose goes numb'), ('f3E', 'burns'))
_f('waste:nox', 'Nitrogen oxides', 'gas', 'none', ('b3S', 'harm the lungs hours later', OSHA, (5.0, 'ppm', 'nitrogen dioxide, ceiling')), ('n2E', 'smog and acid rain'))
_f('waste:organic-fumes', 'Smoke and fumes', 'gas', 'none', ('b3E', 'irritate and poison'), ('c3E', 'smoke and soot of incomplete burning hold group 1 substances', IARC), ('f2E', 'burn'))
_f('waste:oil-mist', 'Oil mist', 'liquid', 'none', ('b2S', 'mist', OSHA, (5.0, 'mg/m3', 'mineral oil mist')), ('f1E', 'burns'))
_f('waste:metal-dust', 'Metal dust', 'powder', 'high', DUST, ('c?J', 'depends on the metal'), ('f3E', 'titanium, magnesium and aluminum dust explode'), fine=1, coarse=5000, size=SMALL)
_f('waste:mineral-dust', 'Mineral dust', 'powder', 'high', ('b3E', 'may hold quartz'), ('c3E', 'group 1 when it holds quartz', IARC), ('f0E', 'does not burn'), fine=.5, coarse=1000, size=SMALL)
_f('waste:nanotube-dust', 'Nanotube dust', 'powder', 'high', ('b3S', 'nanotube dust', 'NIOSH 2013-145 (antistatic report)', REL), NT, ('n2J', 'lasts very long'), fine=.01, coarse=100, size=SMALL)
_f('waste:iron-chloride-liquor', 'Spent iron acid', 'liquid', 'none', ('s3E', 'acid burns'), ('e3E', 'acid'), ('n2E', 'harms water life'))
_f('waste:oxygen-rich', 'Oxygen-rich gas', 'gas', 'none', ('b1E', 'fine to breathe for a while'), ('f3E', 'makes oil, clothes and hair burn fiercely'), ('n0E', 'part of air'))
_f('nitro', 'Nitrogen', 'gas', 'none', ('b3S', 'suffocates without warning: 80 deaths 1992 to 2002', 'CSB bulletin 2003-10-B (air report)'), ('f0E', 'does not burn'), ('n0E', 'part of air'))
_f('argonown', 'Argon', 'gas', 'none', ('b3E', 'suffocates, gathers in pits'), ('f0E', 'does not burn'), ('n0E', 'part of air'))

SEED_HEALTH_ANALYSES = [dict(
    name=n, domain='product_safety', callable_ref='product_safety.custom.health_checks:' + fn, description=d, params_json=json.dumps(p), enabled=True,
    is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('material-health', 'material_health', {'material': "material_ref or ''", 'route': '', 'level': ''}, 'Health sheet of a material, each rating with its standing.'),
    ('material-health-gaps', 'health_gaps', {}, 'What is not rated, and which serious ratings still need a source or a person.'))]
