"""
@module mech.mech_motor_price_seed

Cited motor prices (Dustin 2026-12-08: "go ahead with both, I want to account for all sizes"): hobby / maker and
low-cost-industrial price points for every NEMA frame (6 ... 42), plus list / distributor prices for catalogued
motors that had none. Read from custom/motor_prices_2026-12-08.json (every price quoted from a page fetched
2026-12-08, with its URL; refused sites recorded there) into the supplychain rows the BOM costing already reads:
SupplySourceProfile (one per vendor) + PriceCitation (one per price point).

item_ref convention (mech.custom.bom_cost reads PriceCitation by item_ref):
  catalogued motor  its MotorCatalogEntry name, 'cat:<maker>:<model>'
  other motor       'motor:<mount_frame>:<vendor>:<model>', mount_frame as MotorCatalogEntry uses it ('NEMA17'); a
                    round-bodied motor a vendor calls 'NEMA 14' is 'ROUND36' (not the NEMA ICS 16 square face)
is_estimate = True where the page leaves the number uncertain: currency inferred, a page that contradicts itself,
or a multi-motor kit (not a per-motor price). Category-listing and catalogue-PDF prices are listed prices, kept with
that said in the citation note.
"""
import json
import os
import re

PROV = 'mmp-0'
_FILE = os.path.join(os.path.dirname(__file__), 'custom', 'motor_prices_2026-12-08.json')

_VENDORS = {
    # slug: (display, supplier, url, locality note)
    'pololu': ('Pololu', 'Pololu Corporation', 'https://www.pololu.com/', 'Las Vegas, NV, US'),
    'adafruit': ('Adafruit', 'Adafruit Industries', 'https://www.adafruit.com/', 'New York, NY, US'),
    'sparkfun': ('SparkFun', 'SparkFun Electronics', 'https://www.sparkfun.com/', 'Niwot, CO, US'),
    'onetwo3d': ('onetwo3D', 'onetwo3D', 'https://www.onetwo3d.co.uk/', 'UK reseller; prices shown in US$, VAT '
                                                                       'inclusion not stated'),
    'oyostepper': ('Oyostepper', 'Oyostepper', 'https://www.oyostepper.com/', 'online stepper vendor'),
    'automationdirect': ('AutomationDirect (SureStep)', 'AutomationDirect', 'https://www.automationdirect.com/',
                         'Cumming, GA, US'),
    'vxb': ('VXB Bearings', 'VXB Bearings', 'https://www.vxb.com/', 'US'),
    'anaheim-automation': ('Anaheim Automation', 'Anaheim Automation', 'https://www.anaheimautomation.com/',
                           'Anaheim, CA, US'),
    'digikey-mx': ('DigiKey (digikey.com.mx, USD)', 'DigiKey', 'https://www.digikey.com.mx/', 'Mexico site in '
                                                                                            'USD (US site refused)'),
    'nanotec': ('Nanotec', 'Nanotec Electronic', 'https://www.nanotec.com/', 'Feldkirchen, DE'),
    '3dea': ('3DEA', '3DEA', 'https://www.3dea.co.nz/', 'NZ reseller'),
}


def _vendor_slug(v):
    v = v.lower()
    for slug, (disp, _s, url, _l) in _VENDORS.items():
        host = url.split('//')[1].split('/')[0].replace('www.', '')
        if slug.replace('-', '') in v.replace(' ', '').replace('-', '') or disp.lower() in v or host in v:
            return slug
    if 'digikey' in v:
        return 'digikey-mx'
    raise KeyError('no vendor row for %r' % v)


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s).lower()).strip('-')   # never truncated: titles differ late


def _frame(text):
    t = str(text)
    if 'round' in t.lower() and '36' in t:
        return 'ROUND36'
    m = re.match(r'\s*(\d+)', t)
    return 'NEMA%s' % m.group(1) if m else ''


def _row(item_ref, rec, vendor, frame_note=''):
    note = rec.get('notes') or ''
    kit = 'kit' in (rec.get('quantity_break') or '').lower() or 'KIT' in note
    cur = str(rec.get('currency') or '')
    inferred = 'inferred' in cur or 'not stated' in cur
    contradicts = 'INCONSISTENT' in note or 'contradict' in note.lower()
    currency = cur.split(' ')[0] if cur else ''
    est_why = [w for w, c in (('currency inferred from the domain', inferred), ('the page contradicts itself',
                                                                                 contradicts),
                              ('a multi-motor kit price, not per motor', kit)) if c]
    return dict(
        name='price:%s:%s:%s' % (_slug(item_ref), vendor, rec.get('fetched', '')),
        source_ref='supply:%s' % vendor, item_ref=item_ref, price=float(rec['price']), currency=currency,
        amount=1.0, amount_unit='kit' if kit else 'pcs',
        observed_at='%sT00:00:00' % rec.get('fetched', ''), citation_url=rec.get('url', ''),
        citation_note='%s | "%s" | %s%s' % (rec.get('product_title', ''), rec.get('price_text', ''),
                                            rec.get('quantity_break', ''), (' | ' + frame_note) if frame_note else ''),
        is_estimate=bool(est_why), is_prior=True, provenance_id=PROV,
        notes='; '.join(filter(None, [('ESTIMATE: ' + ', '.join(est_why)) if est_why else '', rec.get('tier', ''),
                                      note])))


def motor_price_rows():
    d = json.load(open(_FILE))
    cites = []
    for cat, rec in d['catalogued'].items():
        if rec.get('price'):
            cites.append(_row(cat, rec, _vendor_slug(rec['vendor'])))
    for rec in d['hobby']:
        frame = _frame(rec['frame'])
        if not frame or not rec.get('price'):
            continue
        model = rec.get('model') or rec.get('product_title')
        vendor = _vendor_slug(rec['vendor'])
        note = 'vendor frame text: %s' % rec['frame'] if frame == 'ROUND36' or '(' in str(rec['frame']) else ''
        cites.append(_row('motor:%s:%s:%s' % (frame, vendor, _slug(model)), rec, vendor, note))
    out = cites
    dup = [n for n in {c['name'] for c in out} if sum(1 for c in out if c['name'] == n) > 1]
    if dup:
        raise ValueError('two price points share a row name: %s' % dup)
    used = sorted({c['source_ref'][len('supply:'):] for c in out})
    sources = [dict(name='supply:%s' % s, display_name=_VENDORS[s][0], supplier_name=_VENDORS[s][1],
                    url=_VENDORS[s][2], is_open_source=False, is_commercial=True, is_local=False, is_polari=False,
                    is_eco_friendly=False, availability='available',
                    supplies_json=json.dumps(sorted({c['item_ref'] for c in out if c['source_ref'] == 'supply:' + s})),
                    demands_json='[]', business_model_ref='', locality_note=_VENDORS[s][3], is_prior=True,
                    provenance_id=PROV, notes='motor price source (2026-12-08 survey)') for s in used]
    return sources, out


def motor_price_seed_pairs():
    from supplychain.objects.sourcing.PriceCitation import PriceCitation
    from supplychain.objects.sourcing.SupplySourceProfile import SupplySourceProfile
    sources, cites = motor_price_rows()
    return [('SupplySourceProfile', SupplySourceProfile, sources), ('PriceCitation', PriceCitation, cites)]
