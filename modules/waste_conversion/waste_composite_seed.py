"""
@module waste_conversion.waste_composite_seed

Composites that use up waste carbon (Dustin 2027-01-01): antistatic and conductive materials, stronger belts and pulleys,
ropes; parts that wear or are touched take charcoal, never nanotubes
(product_safety). Measured samples: custom/composite_data/samples.json.
"""
import json
import os

PROV = 'waste-2'
LOOP = 'economic-loop-round-3'
J, T = json.dumps, (lambda x: '%s:%s' % (LOOP, x))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'composite_data', 'samples.json'),
          encoding='utf-8') as _f:
    SEED_WASTE_COMPOSITE_SAMPLES = [dict(r, provenance_id=PROV) for r in json.load(_f)]


def _k(rank, name, title, matrix, grade, charge, lo, hi, kg, unit, basis, machines, uses, samples, docs, why, steps, gap,
       stronger='', notes='', tubes=False, wears=False, stage='product'):
    return dict(name=name, title=title, matrix=matrix, worst_carbon=grade, nanotubes_ok=tubes, wear_candidate=wears, stage=stage, product_ref=T(name), charge=charge, stronger=stronger,
                load_wt_min=lo, load_wt_max=hi, kg_carbon_per_unit=kg, unit=unit, load_basis=basis, steps=steps,
                machines_json=J([T(m) for m in machines]), used_for_json=J(uses), sample_matrix=samples, rank=rank,
                rank_reason=why, state='documented' if docs else 'idea', documents_json=J(docs), gap=gap, provenance_id=PROV,
                notes=notes)


SEED_WASTE_COMPOSITES = [
    _k(1, 'esdfloor', 'Antistatic mineral floor and bench top', 'geopolymer', 'char', 'dissipative', 1.0, 2.0, .28, 'm2',
       'estimate: 1.75 % fine carbon in a 10 mm top layer, 28 kg per m3; charcoal grains not counted', ['powder', 'megohm'],
       ['electronics benches', 'powder rooms', 'battery and solvent rooms'], 'geopolymer|mortar|cement', ['us-3962142', 'us-3301799'],
       'charcoal works, trowelled on, large areas', 'coarse charcoal as grains, fine charcoal between, quartz-free sand, over an earthed wire grid; seal the top',
       'dry resistance and strength with our carbon', 'weaker: 1.5 % carbon black cost a slag geopolymer 76 % of its strength, mostly '
       'through extra water (10.3390/en12214121); so only a thin top layer', 'Plain geopolymer already drains charge, even oven dry, in '
       'one test; one metakaolin mix passed no direct current. Test dry.'),
    _k(2, 'lagging', 'Rubber pulley linings and mats', 'natural rubber', 'char', 'conductive', 23.0, 30.0, 2.75, 'm2',
       'estimate: 50 parts carbon per 100 rubber, 2.3 to 3.2 kg per m2', ['polyst', 'calender', 'press', 'megohm'], ['pulley grip',
       'floor mats', 'machine feet'], 'nr |nr,|natural rubber', ['us-4284409', 'us-3021226', 'us-3403121'], 'uses most carbon per area',
       'wet carbon into latex, set, wash, mill with sulfur, press, screw on', 'iron left in the carbon may age the rubber; no limit found',
       'stronger and less wear in one blend: 7 of 30 parts black replaced by 92 % pure tubes gave 8.2 to 16.5 MPa and 191 to 131 mm3 '
       'wear (10.3390/polym15234503)'),
    _k(3, 'lino', 'Conductive linoleum', 'linseed oil, resin, wood flour', 'char', 'dissipative', 25.0, 25.0, .75, 'm2',
       'estimate: 25 % carbon, 2.5 mm thick', ['furnace', 'calender', 'megohm'], ['floors', 'bench tops', 'drawer liners'], 'linoleum',
       ['us-3035955'], 'wants 25 to 70 % of its carbon amorphous: it keeps the resistance steady', 'boil the oil, mix, roll, cure warm '
       'for weeks', 'our carbon not measured; lead drier of the patent to be replaced by manganese or iron'),
    _k(4, 'carbpaint', 'Water glass carbon paint', 'potash water glass', 'char', 'conductive', 14.0, 45.0, .02, 'm2',
       'estimate: 10 to 30 g per m2', ['powder', 'megohm'], ['walls', 'benches', 'bins', 'surface heaters'], 'silicate',
       ['us-4035265', 'us-4052641'], 'brush and ball mill only', 'ball mill carbon in water glass, brush, dry; or fire at 400 to 450 °C',
       'known with graphite only'),
    _k(5, 'abelt', 'Antistatic belts', 'natural rubber on cord', 'char', 'conductive', None, None, None, 'm',
       '', ['polyst', 'calender', 'press', 'megohm'], ['drives', 'conveyors'], 'chloroprene', ['us-5417619', 'us-3029166'],
       'thin cover on a belt we make anyway', 'cover rubber with carbon pressed on a cord belt', 'belt life and friction; ISO 1813 limit '
       'works out at 600 ohm m for a 1 mm cover', 'less wear expected from the rubber results, not measured on a belt; the patent belt '
       'wore more than the plain one'),
    _k(6, 'crope', 'Plant rope with a carbon-rubber skin', 'flax, hemp or manila with natural rubber', 'char', 'conductive', 3.0, 3.0, .0015,
       'm', 'estimate: 10 mm rope, 1.5 g per m', ['ropewalk', 'polyst', 'megohm'], ['tackle', 'guy lines', 'earthing lines'],
       'rope|yarn|cotton', ['us-3141285', 'us-2788700'], 'the wire drains the charge, hands touch only rubber', 'thin metal wire in the core, plain or charcoal-filled rubber on the yarns, lay, dip again',
       'creep and life over pulleys not known: no loads above people', 'no useful strength from carbon: the long fibers carry. The skin '
       'protects and drains charge', 'Skin worn through or broken can be seen by resistance; load cannot.'),
    _k(7, 'cpaper', 'Conductive paper and board', 'cellulose', 'char', 'conductive', .5, 3.0, .006, 'm2', 'estimate: 1 to 12 g per m2',
       ['powder', 'chem', 'press', 'megohm'], ['electronics packaging', 'heater sheets', 'battery electrodes'], 'paper', ['us-4966280'],
       'little carbon per sheet, many sheets', 'carbon suspension fixed on pulp with charged starch, sheet, press', 'load with raw carbon',
       'strength unchanged up to 4.8 % tubes (10.1016/j.compscitech.2010.05.023)'),
    _k(8, 'cpla', 'Antistatic plant plastic', 'PLA', 'char', 'dissipative', 1.0, 6.0, .035, 'kg', 'estimate: 20 to 50 g per kg',
       ['powder', 'shred', 'megohm'], ['trays', 'bins', 'guides', 'printed housings'], 'pla|polypropylene', ['us-5643502', 'us-7863366'],
       'mixing is the hard part', 'carbon into resin powder first, dilute, extrude', 'needs a kneader we do not have',
       'strength kept in one printed mix with lignin (10.3390/polym15040999)'),
    _k(9, 'solfilm', 'Clear conductive sol-gel film', 'silica', 'cleaned', 'conductive', 7.4, 7.4, .0001, 'm2', 'under 0.1 g per m2',
       ['chem', 'airkiln', 'megohm'], ['windows of machines', 'sensors', 'electrodes'], 'silica film|silica-covered|titania|hybrid glass',
       ['doi-10-3390-nano11123404', 'doi-10-3390-nano11051348'], 'needs clean tubes and uses almost none', 'thin sol with tubes, '
       'dip or spin, dry, harden with ultraviolet light or heat', 'wear and grip not stated in any source', tubes=True,
       notes='Only inside devices, under a hard silica coat.'),
    _k(10, 'nanowax', 'Laser wax with carbon', 'plant wax', 'raw', 'none', None, None, None, 'kg', '', ['powder'], ['BLCNC'], '', [],
       'small amounts', 'stir suspension into molten wax', 'heat uptake at the laser color with raw carbon', tubes=True, stage='intermediate',
       notes='A process material: burnt or caught in the closed machine, none stays in the product.'),
    _k(11, 'battery', 'Sulfur electrode of the sodium-sulfur battery', 'sulfur', 'raw', 'conductive', None, None, None, 'kg', '', ['furnace'],
       ['batteries'], '', [], 'sealed for life', 'sulfur soaked into carbon felt or powder, sealed in the cell', 'no source read; load unknown',
       tubes=True, notes='Sealed steel case; opened only in a closed machine.'),
    _k(12, 'sicntbead', 'Coarse silica-bonded nanotube beads', 'sol-gel silica', 'raw', 'none', None, None, None, 'kg', '', ['beadcol', 'airkiln'],
       ['belts', 'pulley linings', 'floors', 'seals', 'other parts that wear'], '', [], 'the candidate for parts that wear, once a wear test is '
       'passed', 'silica-bonded nanotubes in silica sol, dropped through oil, plain silica skin, slow drying, low firing', 'load, tube length, grain size, release in '
       'wear: nothing measured; US 2,385,217 and 2,384,946 cover plain silica beads only', stronger='bonded tubes strengthened silica glass more than loose ones in one paper (10.1039/b612317a, search '
       'extract)', tubes=True, wears=True, notes='A material of its own from sol-gel and nanotubes (Dustin 2027-01-01), then mixed into rubber or '
       'mineral. The glass round the tubes may keep them from conducting: strength first, static second.'),
    _k(15, 'sicnt', 'Silica-bonded nanotubes, fine', 'sol-gel silica', 'raw', 'none', None, None, None, 'kg', '', ['chem', 'airkiln'], ['coarse beads'],
       '', [], 'step before the beads', 'silica grown on soap-bound tubes, rinsed', 'bond and shell thickness', tubes=True, stage='intermediate'),
    _k(13, 'soapcnt', 'Soap-bound nanotubes, in water', 'plant soap and water', 'raw', 'none', None, None, None, 'kg', '', ['powder'],
       ['LASiS liquid', 'growing silica on nanotubes', 'other reactions in water'], '', [], 'first step to silica-bonded nanotubes', 'mill tubes '
       'in soap water, keep wet', 'soap amount, water hardness, shelf life, what the laser does to the soap', tubes=True, stage='intermediate',
       notes='Acid and hard water break the soap: the silica step has to be alkaline.'),
    _k(14, 'waxcnt', 'Wax-bound nanotubes', 'plant wax', 'raw', 'none', None, None, None, 'kg', '', ['powder'], ['BLCNC wax'], '', [],
       'dust-free way to store and dose', 'stir into molten wax, cast blocks, dilute later', 'load for the laser, settling in molten wax',
       tubes=True, stage='intermediate'),
]
SEED_WASTE_COMPOSITE_ANALYSES = [dict(
    name=n, domain='waste_conversion', callable_ref='waste_conversion.custom.composite_checks:' + fn, description=d,
    params_json=J(p), enabled=True, is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('composite-map', 'composite_map', {'carbon': 'char, raw, washed or cleaned', 'charge': ''},
     'Which composites take this carbon, from which waste, with measured spans.'),
    ('composite-use', 'composite_use', {'maker': T('tic'), 'kg': 1.0}, 'How much of each composite the carbon from one job would fill.'))]
