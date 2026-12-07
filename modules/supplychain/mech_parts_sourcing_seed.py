"""
@module supplychain.mech_parts_sourcing_seed

Price citations for the mech module's cubby BOM (mech-bom-cost, Dustin 2026-11-29: "we should be able to calculate
the BOM cost as well (in terms of raw materials cost ...)"). Every row below was read from the cited page on
2026-11-29 in a live fetch; nothing is carried from memory. Where the page's price could not be tied to one pack
size by the page text itself, is_estimate=True and the citation_note says what was inferred.

item_ref convention (documented in mech.custom.bom_cost): plain kebab item names, as the rest of this vocabulary:
  feedstock     '<form>-<core material>'   'filament-pla'
  bought part   the MechPartVariant name    'iso7380-1-M8x12', 'iso7380-1-M5x12', 'iso4035-M5'
amount_unit 'kg' for feedstock, 'pcs' for parts.

NOT FOUND (no row seeded; mech-bom-cost reports the line as a named gap): ISO 4035 M5 thin nut. Pages tried
2026-11-29: fabory.com (ISO 4035 page: "Login to view your prices"), zoro.com and rs-online.com (HTTP 403 to the
fetch), aspenfasteners.com (no ISO 4035 M5 listing found). Pages that refused the fetch for the screws: zoro.com,
bolts.co.uk, accu.co.uk / accu-components.com, uk.rs-online.com, boltdepot.com, cromwell.co.uk, ebay (all HTTP
403); westfieldfasteners.co.uk showed the ISO 7380 M5 x 12 row with a price that loads dynamically ("0.00").

Wired like magnetic_sourcing_seed: sourcing_seed EXTENDS its lists with these, so polariServer's existing
('PriceCitation', PriceCitation, SEED_PRICE_CITATIONS) seed pair carries them (mech cannot seed a supplychain class:
the seed triples need the class object, and mech must not import supplychain).

@consumers supplychain.sourcing_seed (list extension), mech.mech_bom_cost_selftest (reads it by module name)
"""
import json

PROV = 'mech-bom-cost'
OBS = '2026-11-29T00:00:00'

SEED_MECH_PART_SOURCES = [
    {
        'name': 'prusa-research',
        'display_name': 'Prusa Research (prusa3d.com)',
        'supplier_name': 'Prusa Research a.s.',
        'url': 'https://www.prusa3d.com/',
        'is_open_source': False, 'is_commercial': True,
        'is_local': False, 'is_polari': False,
        'is_eco_friendly': False,
        'availability': 'available',
        'supplies_json': json.dumps(['filament-pla']),
        'demands_json': '[]',
        'business_model_ref': '',
        'locality_note': 'Prague, CZ; the page was served in USD',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Manufacturer of Prusament filament and of the CORE One (the machine of access profile dustin).',
    },
    {
        'name': 'aspen-fasteners',
        'display_name': 'Aspen Fasteners (aspenfasteners.com)',
        'supplier_name': 'Aspen Fasteners',
        'url': 'https://www.aspenfasteners.com/',
        'is_open_source': False, 'is_commercial': True,
        'is_local': False, 'is_polari': False,
        'is_eco_friendly': False,
        'availability': 'available',
        'supplies_json': json.dumps(['iso7380-1-M8x12', 'iso7380-1-M5x12']),
        'demands_json': '[]',
        'business_model_ref': '',
        'locality_note': 'US distributor; bulk boxes',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'ISO 7380-1 button head hex socket screws, A4 stainless, sold by the box.',
    },
]

SEED_MECH_PART_CITATIONS = [
    {
        'name': 'prusament-pla-galaxy-black-1kg-2026-11-29',
        'source_ref': 'prusa-research',
        'item_ref': 'filament-pla',
        'price': 29.99, 'currency': 'USD',
        'amount': 1.0, 'amount_unit': 'kg',
        'observed_at': OBS,
        'citation_url': 'https://www.prusa3d.com/product/prusament-pla-prusa-galaxy-black-1kg/',
        'citation_note': 'Prusament PLA Prusa Galaxy Black 1kg. The page shows "$23.99$29.99" with a "- 21 %" '
                         'badge (currency USD): $29.99 is taken as the list price and seeded; $23.99 was the '
                         'sale price on 2026-11-29 (not seeded). Which figure is struck through is read from the '
                         'discount badge. The same two figures were shown for Prusament PLA Jet Black 1kg '
                         '(https://www.prusa3d.com/product/prusament-pla-jet-black-1kg/, out of stock). Net '
                         'filament weight 1 kg per the title and parameters.',
        'is_estimate': False,
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'aspen-iso7380-1-m8x12-a4-box500-2026-11-29',
        'source_ref': 'aspen-fasteners',
        'item_ref': 'iso7380-1-M8x12',
        'price': 263.65, 'currency': 'USD',
        'amount': 500.0, 'amount_unit': 'pcs',
        'observed_at': OBS,
        'citation_url': 'https://www.aspenfasteners.com/m8-1-25-x-12mm-iso-7380-1-metric-button-head-hex-socket-'
                        'cap-screws-a4-stainless-steel/',
        'citation_note': '"M8-1.25 X 12mm ISO 7380-1, Metric, Button Head Hex Socket Cap Screws, Full Thread, A4 '
                         'Stainless Steel": "Now: $263.65"; the only pack option shown is "Box of 500" and the '
                         'pack-quantity / price-per-pack table was empty in the fetched text, so $263.65 is mapped '
                         'to the box of 500 BY INFERENCE (is_estimate). A4 stainless: the catalogue variant names no '
                         'material.',
        'is_estimate': True,
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'aspen-iso7380-1-m5x12-a4-box1000-2026-11-29',
        'source_ref': 'aspen-fasteners',
        'item_ref': 'iso7380-1-M5x12',
        'price': 254.45, 'currency': 'USD',
        'amount': 1000.0, 'amount_unit': 'pcs',
        'observed_at': OBS,
        'citation_url': 'https://www.aspenfasteners.com/m5-0-8-x-12mm-iso-7380-1-metric-button-head-hex-socket-'
                        'cap-screws-a4-stainless-steel',
        'citation_note': '"M5-0.8 X 12mm ISO 7380-1, Metric, Button Head Hex Socket Cap Screws, Full Thread, A4 '
                         'Stainless Steel": "Now: $254.45"; the option selector reads "Box of 1000" and the '
                         'pack table was empty in the fetched text, so $254.45 is mapped to the box of 1000 BY '
                         'INFERENCE (is_estimate). A4 stainless.',
        'is_estimate': True,
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
]
