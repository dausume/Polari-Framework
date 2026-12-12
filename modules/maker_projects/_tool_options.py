"""
@module maker_projects._tool_options

Cited ToolAcquisitionOption data (arc prj-1): ways to acquire a tool like an open reference tool, by route. Encoded from
the market research notes in suite AI-Notes/plans/research_notes/tool_routes_*.md, all read 2026-12-12. A price not
shown is price_stated False (never 0). Where a vendor site refused automated reading the figure came from a search
snippet of the vendor's page, and the source says so. Specs are vendor claims. vs_reference compares with the open
reference tool named.

Ruling D-prj-6 (Dustin 2026-12-12): we record no details or simulations of non-open-source products. A commercial
product is one checklist row: which open reference tools it meets the standard of (yes / unclear / no), with its
page, price as read and whether open firmware can be flashed. Commercial routes only fill gaps.
"""
import json

READ = '2026-12-12'


def _o(ref, proc, route, key, product, maker, url, price=None, currency='USD', design='', firmware='', flash='unknown',
       specs=None, vs='', note='', source='', asm=None):
    return dict(name='%s|%s|%s' % (ref, route, key), reference_capability=ref, process=proc, route=route,
                product=product, maker=maker, url=url, price=float(price) if price is not None else 0.0,
                price_stated=price is not None, currency=currency, price_read_on=READ, design_licence=design,
                firmware=firmware, open_flashable=flash, specs_json=json.dumps(specs or {}, sort_keys=True),
                vs_reference=vs, comparison_note=note, assembly_hours=float(asm or 0.0),
                assembly_hours_stated=asm is not None, source=source)


_V24 = 'research_notes/tool_routes_voron24.md'
VORON24 = [
    _o('voron-2.4-350-fdm', 'fdm-print', 'kit-open', 'ldo-v24-r2', 'LDO Voron 2.4 R2 kit (300/350)', 'LDO Motors',
       'https://www.fabreeko.com/products/ldo-voron-v2-4-kit', 1399.99, design='GPL-3.0 (VoronDesign/Voron-2)',
       firmware='Klipper (GPL-3.0)', flash='yes', specs={'build_x': 350, 'build_y': 350},
       vs='equal', note='This is the reference. Printed parts not included. West3D lists USD 1,893.',
       source=_V24 + ': Fabreeko pre-order price (search snippet of the vendor page)'),
    _o('voron-2.4-350-fdm', 'fdm-print', 'kit-open', 'ldo-trident', 'LDO Voron Trident R2 kit (250/300/350)',
       'LDO Motors', 'https://store.ldomotion.com/products/voron-trident-s1-diy-3d-printer-kit', 1224.99,
       design='GPL-3.0 (VoronDesign/Voron-Trident LICENSE file)', firmware='Klipper (GPL-3.0)', flash='yes',
       specs={'build_x': 350, 'build_y': 350}, vs='near',
       note='Same CoreXY motion, enclosure and Klipper; fixed gantry with a 3-Z moving bed.',
       source=_V24 + ': shop3duniverse incl. shipping (search snippet; reseller)'),
    _o('voron-2.4-350-fdm', 'fdm-print', 'kit-open', 'formbot-v24-pro', 'Formbot Voron 2.4 R2 Pro 350 kit', 'Formbot',
       'https://www.formbot3d.com', None, design='GPL-3.0 (Voron)', firmware='Klipper (GPL-3.0)', flash='yes',
       specs={'build_x': 350, 'build_y': 350}, vs='equal', note='Official price not read; forum reports QC variance.',
       source=_V24),
    _o('voron-2.4-350-fdm', 'fdm-print', 'assembled-open', 'voronkits-v24-350',
       'Fully assembled and configured Voron 2.4 R2 350', 'voronkits.com',
       'https://voronkits.com/products/fully-assembled-configured-voron-2-4-r2-3d-printer-continental-usa-delivery-only',
       2800.00, design='GPL-3.0 (Voron)', firmware='Klipper (GPL-3.0)', flash='yes',
       specs={'build_x': 350, 'build_y': 350, 'build_z': 350}, vs='equal',
       note='4-12 week build lead time; continental USA delivery only.',
       source=_V24 + ': search snippet (direct fetch returned an empty page)'),
    _o('voron-2.4-350-fdm', 'fdm-print', 'assembled-open', 'fitzprints-v24', 'Voron 2.4r2, fully assembled',
       'Fitzprints', 'https://fitzprints.co/products/voron-2-4r2', 2290.00, design='GPL-3.0 (Voron)',
       firmware='Klipper (GPL-3.0)', flash='yes', vs='equal', note='SOLD OUT on 2026-12-12; local delivery only.',
       source=_V24 + ': search snippet'),
]

_CNC = 'research_notes/tool_routes_cnc.md'
_IN = 25.4
CNC = [
    _o('milo-v1.5-cnc', 'cnc-mill', 'kit-open', 'ldo-milo-v15', 'LDO Milo V1.5 CNC kit', 'LDO Motors',
       'https://www.fabreeko.com/products/millennim-machines-milo-v1-5-kit-by-ldo', 999.99,
       design='GPL-3.0 (MillenniumMachines/Milo-v1.5)', firmware='RepRapFirmware (GPL-3.0) on FLY CDY V3', flash='yes',
       vs='equal', note='The reference itself. Printed parts not included; out of stock / discontinued at several '
                        'resellers as V2 supersedes it (West3D USD 949-1,299.99 by batch).',
       source=_CNC + ': Fabreeko (search snippet; structured data OutOfStock)'),
    _o('milo-v1.5-cnc', 'cnc-mill', 'kit-open', 'ldo-milo-v2', 'LDO Milo V2.0 CNC kit (with electronics box)',
       'LDO Motors / Millennium Machines',
       'https://www.fabreeko.com/products/millennium-machines-milo-v2-cnc-kit-open-source-desktop-cnc-mill-ueb-by-ldo',
       1879.99, design='GPL-3.0 (Milo-V2.0)', firmware='RepRapFirmware + MillenniumOS (GPL-3.0)', flash='yes',
       specs={'build_x': 348, 'build_y': 210, 'build_z': 120}, vs='better',
       note='The official successor: more Y and Z travel; "targets aluminium and softer materials routinely". Base '
            'kit without the electronics box EUR 1,294.95 (West3D).', source=_CNC + ': Fabreeko 110 V (search snippet)'),
    _o('milo-v1.5-cnc', 'cnc-mill', 'assembled-open', 'piccola-pro', 'Piccola CNC Pro (pre-order)', 'InMachines',
       'https://www.piccolacnc.com/', 1999.00, currency='EUR',
       design='planned CERN-OHL-S-2.0 / GPL-3.0 / CC BY-SA 4.0 (files not public until first shipment)',
       firmware='grblHAL (GPL-3.0)', flash='yes', specs={'build_x': 150, 'build_y': 150, 'build_z': 70}, vs='lesser',
       note='Smaller envelope, 200 W spindle; enclosed; delivery expected July 2027. No built Milo is sold.',
       source=_CNC + ': MSRP after launch, maker page'),
]

_V0 = 'research_notes/tool_routes_voron0.md'
_V0SPEC = {'build_x': 120, 'build_y': 120, 'build_z': 120}
VORON0 = [
    _o('voron-0.2-fdm', 'fdm-print', 'kit-open', 'ldo-v02-s1', 'LDO Voron 0.2-S1 kit (without printed parts)',
       'LDO Motors', 'https://store.ldomotion.com/products/voron-0-2-s1', 674.00, design='GPL-3.0 (VoronDesign/Voron-0)',
       firmware='Klipper (GPL-3.0); SKR Pico; host not included', flash='yes',
       specs=dict(_V0SPEC, hotend_C=300, bed_C=110, max_velocity_mm_s=300, max_accel_mm_s2=2500), vs='equal',
       note='The reference itself; USD 773 with printed parts; pre-order.', source=_V0 + ': maker store'),
    _o('voron-0.2-fdm', 'fdm-print', 'kit-open', 'formbot-v02', 'Formbot Voron 0.2 R1 kit', 'Formbot',
       'https://www.formbot3d.com/products/voron-v02-corexy-3d-printer-kit-with-high-quality-parts', 349.00,
       design='GPL-3.0 (Voron)', firmware='Klipper (GPL-3.0)', flash='yes',
       specs=dict(_V0SPEC, hotend_C=300, bed_C=110), vs='equal',
       note='Base price; add-on prices (hotend, printed parts) not shown; builders use the Voron manual.',
       source=_V0 + ': maker page'),
    _o('voron-0.2-fdm', 'fdm-print', 'kit-open', 'fysetc-v02-pro', 'FYSETC Voron 0.2 R1 V1.1 Pro kit', 'FYSETC',
       'https://www.fysetc.com/products/voron-0-2-v0-2-r1-pro-corexy-3d-printer-kit', 400.00,
       design='GPL-3.0 (Voron); variant BOM on GitHub', firmware='Klipper (GPL-3.0); Catalyst V2.0 board', flash='yes',
       specs=dict(_V0SPEC, hotend_C=260, bed_C=120), vs='near',
       note='Stock hotend 260 C (below the reference 300 C: matters for PC / PA); USD 450 with printed parts.',
       source=_V0 + ': maker page'),
    _o('voron-0.2-fdm', 'fdm-print', 'assembled-open', 'voronldo-v02', 'Voron V0.2 fully assembled (CN builder)',
       'Landou Technology (voronldo.com; not affiliated with Voron Design, LDO link unverified)',
       'https://voronldo.com/shop/v02-assembled/', 4420.00, currency='CNY', design='GPL-3.0 (Voron)',
       firmware='Klipper (GPL-3.0)', flash='yes', specs=_V0SPEC, vs='equal',
       note='10-15 working days; free shipping in mainland China only. No US / EU seller of a new built 0.2 found.',
       source=_V0 + ': builder page'),
    _o('voron-0.2-fdm', 'fdm-print', 'assembled-open', 'dc3d-v02', 'Voron V0.2 fully assembled (DC-562)',
       'DConqueror3D (India)', 'https://dc3d.in/shop/fully-assembled-voron-3d-printers/voron-v0-1-fully-assembled/',
       82000.00, currency='INR', design='GPL-3.0 (Voron)', firmware='Klipper (GPL-3.0)', flash='yes', specs=_V0SPEC,
       vs='equal', note='Listing text mixes V0.1 / V0.2: confirm the revision; 6-8 weeks.', source=_V0 + ': builder page'),
]

_LP = 'research_notes/tool_routes_laser_press.md'
_LREF = 'fabulaser-mini-laser'
LASER = [
    _o(_LREF, 'laser-cut', 'kit-open', 'fabulaser-mini-v3', 'Fabulaser Mini V3 kit', 'InMachines Ingrassia GmbH',
       'https://github.com/fab-machines/Fabulaser-Mini', None, design='CERN-OHL-W-2.0 + CC BY-SA 4.0',
       firmware='grblHAL on Teensy 4.1 (GPL-3.0)', flash='yes', specs={'build_x': 600, 'build_y': 400, 'laser_W': 40},
       vs='equal', note='The reference. Kit described but no order page or price found (contact the maker); 2022 BOM '
                        'about EUR 2,000 (Fab17 proceedings).', source=_LP),
    _o(_LREF, 'laser-cut', 'kit-open', 'olsk-small-laser', 'OLSK Small Laser kit', 'InMachines / Fab City Hamburg',
       'https://github.com/Open-Lab-Starter-Kit/OLSK-Small-Laser', None, design='CERN-OHL-W-2.0; manual CC BY-SA 4.0',
       firmware='grblHAL, Teensy 4.1 (GPL-3.0)', flash='yes', specs={'build_x': 600, 'build_y': 400, 'laser_W': 40},
       vs='equal', note='Derived from the Fabulaser Mini; contact only, no public price.', source=_LP),
]
# press references are our own binderless hot presses (mech_press press_family: 200 / 500 / 1000 mm panels at 5 MPa);
# pressure_MPa below is force / platen area as computed in the notes [I], never a vendor's MPa unless stated.
PRESS = [
    _o('binderless-hot-press-200', 'hot-press', 'kit-open', 'fast-sheet-press', 'Open-source cold and hot sheet press (Woods, Brooks, '
       'Pearce 2024; self-built, no kit sold)', 'Western University FAST lab',
       'https://github.com/uwo-fast/desktop-sheet-press', 1702.91, currency='CAD',
       design='CERN-OHL-S-2.0 (OSHWA CA000055); firmware / docs GPL-3.0',
       firmware='Arduino 2-channel PID (GPL-3.0); the controller can replace a commercial press\'s PID', flash='yes',
       specs={'platen_x': 305, 'platen_y': 305, 'max_temp_C': 350, 'pressure_MPa': 0.43}, vs='lesser',
       note='Parts sum (HardwareX 2024, doi 10.1016/j.ohx.2024.e00566); 4 t jack (8 t in a shop press): far under 5 MPa.',
       source=_LP + ': line items summed'),
    _o('binderless-hot-press-1000', 'hot-press', 'kit-open', 'precious-plastic-sheetpress', 'Precious Plastic Sheetpress (self-built from '
       'the download kit)', 'One Army / Precious Plastic', 'https://onearmy.github.io/academy/build/sheetpress', 2550.00,
       currency='EUR', design='CC BY-SA 4.0', firmware='PID (brand not specified)', flash='yes',
       specs={'platen_x': 1000, 'platen_y': 1000, 'max_temp_C': 300}, vs='lesser',
       note='1 m sheets, 300 C; force not stated; plastic-sheet presses run well under 1 MPa. Cooling press EUR 860 '
            'extra.', source=_LP + ': academy page (materials)'),
    _o('binderless-hot-press-1000', 'hot-press', 'assembled-open', 'recreus-1x1', '1x1 m hot sheet press, fully built (CE)', 'The Recreus Lab',
       'https://bazar.preciousplastic.com/machines/sheetpress/sheet-press-fully-built/sheet-press-1x1-meter-factory-made-'
       'and-robust-free-moulds-available/', 3500.00, currency='EUR', design='seller: blueprints open (PP-derived, '
       'CC BY-SA 4.0)', firmware='PID controller (brand not named): replaceable', flash='yes',
       specs={'platen_x': 1100, 'platen_y': 1100, 'pressure_MPa': 0.12}, vs='lesser',
       note='15 t manual jack: about 0.12 MPa (50 t option about 0.41 MPa), far under 5 MPa.', source=_LP),
]

V0, V24, MILO, FAB = 'voron-0.2-fdm', 'voron-2.4-350-fdm', 'milo-v1.5-cnc', 'fabulaser-mini-laser'
P200, P500, P1000 = 'binderless-hot-press-200', 'binderless-hot-press-500', 'binderless-hot-press-1000'


def _c(route, key, proc, product, maker, url, price, flash, meets, currency='USD', source=''):
    """a commercial checklist row: which open references it meets the standard of - nothing more (D-prj-6)"""
    return dict(name='commercial|%s' % key, reference_capability='', process=proc, route=route, product=product,
                maker=maker, url=url, price=float(price) if price is not None else 0.0, price_stated=price is not None,
                currency=currency, price_read_on=READ, open_flashable=flash,
                meets_json=json.dumps(meets, sort_keys=True), source=source)


_F, _X = 'commercial-open-flashable', 'commercial-closed-superset'
_N = 'research_notes/tool_routes_'
COMMERCIAL = [
    _c(_F, 'qidi-q2', 'fdm-print', 'QIDI Q2', 'QIDI Tech', 'https://qidi3d.com/products/qidi-q2', 449, 'partial',
       {V0: 'yes'}, source=_N + 'voron0.md'),
    _c(_F, 'prusa-core-one-plus-kit', 'fdm-print', 'Prusa CORE One+ kit', 'Prusa Research',
       'https://www.prusa3d.com/product/prusa-core-one/', 925, 'yes', {V0: 'yes'}, source=_N + 'voron0.md'),
    _c(_F, 'prusa-mini-plus', 'fdm-print', 'Original Prusa MINI+ (semi-assembled)', 'Prusa Research',
       'https://www.prusa3d.com/product/original-prusa-mini-semi-assembled/', 508.33, 'yes', {V0: 'unclear'},
       source=_N + 'voron0.md'),
    _c(_F, 'sovol-sv08', 'fdm-print', 'Sovol SV08', 'Sovol', 'https://www.sovol3d.com/products/sovol-sv08-3d-printer',
       529, 'yes', {V24: 'unclear'}, source=_N + 'voron0.md, voron24.md'),
    _c(_F, 'qidi-max4', 'fdm-print', 'QIDI Max4', 'QIDI Tech', 'https://qidi3d.com/products/max4', 1049, 'partial',
       {V24: 'yes'}, source=_N + 'voron24.md'),
    _c(_X, 'bambu-p1s', 'fdm-print', 'Bambu Lab P1S', 'Bambu Lab', 'https://us.store.bambulab.com/products/p1s', 349,
       'no', {V0: 'yes', V24: 'no'}, source=_N + 'voron0.md'),
    _c(_X, 'bambu-p2s', 'fdm-print', 'Bambu Lab P2S', 'Bambu Lab', 'https://us.store.bambulab.com/products/p2s', 449,
       'no', {V0: 'yes'}, source=_N + 'voron0.md'),
    _c(_X, 'bambu-x1c', 'fdm-print', 'Bambu Lab X1 Carbon', 'Bambu Lab', 'https://bambulab.com/en/x1', 1199, 'partial',
       {V0: 'yes', V24: 'no'}, source=_N + 'voron24.md'),
    _c(_X, 'bambu-h2d', 'fdm-print', 'Bambu Lab H2D', 'Bambu Lab', 'https://us.store.bambulab.com/products/h2d', 1449,
       'no', {V0: 'yes', V24: 'no'}, source=_N + 'voron0.md'),
    _c(_F, 'carvera', 'cnc-mill', 'Makera Carvera (ATC)', 'Makera', 'https://www.makera.com/products/carvera', 5199,
       'yes', {MILO: 'yes'}, source=_N + 'cnc.md'),
    _c(_F, 'sienci-altmill-2x4', 'cnc-mill', 'Sienci AltMill MK2 2x4 (no spindle)', 'Sienci Labs',
       'https://sienci.com/product/altmill-2x4/', 2790, 'yes', {MILO: 'yes'}, source=_N + 'cnc.md'),
    _c(_F, 'genmitsu-4030v2', 'cnc-mill', 'Genmitsu PROVerXL 4030 V2', 'SainSmart',
       'https://www.sainsmart.com/products/proverxl-4030-v2', 1399, 'partial', {MILO: 'unclear'}, source=_N + 'cnc.md'),
    _c(_F, 'onefinity-machinist', 'cnc-mill', 'Onefinity Machinist 16x16', 'Onefinity CNC',
       'https://www.onefinitycnc.com/product-page/machinistoriginal', 1504.50, 'partial', {MILO: 'unclear'},
       source=_N + 'cnc.md'),
    _c(_X, 'shapeoko5-pro', 'cnc-mill', 'Carbide 3D Shapeoko 5 Pro', 'Carbide 3D',
       'https://shop.carbide3d.com/products/shapeoko5', 3550, 'partial', {MILO: 'yes'}, source=_N + 'cnc.md'),
    _c(_F, 'sculpfun-s30-ultra-33w', 'laser-cut', 'Sculpfun S30 Ultra 33W', 'Sculpfun',
       'https://sculpfun.com/products/sculpfun-s30-ultra-33w-laser-engraving-machine', 769.99, 'yes', {FAB: 'unclear'},
       source=_N + 'laser_press.md'),
    _c(_F, 'omtech-af2028-60-swap', 'laser-cut', 'OMTech AF2028-60 + open-controller swap', 'OMTech',
       'https://omtechlaser.com', 2499.99, 'partial', {FAB: 'yes'}, source=_N + 'laser_press.md'),
    _c(_X, 'xtool-p2s-55w', 'laser-cut', 'xTool P2S 55W', 'xTool',
       'https://www.xtool.com/products/xtool-p2-55w-co2-laser-cutter', 2999, 'no', {FAB: 'yes'},
       source=_N + 'laser_press.md'),
    _c(_X, 'glowforge-pro', 'laser-cut', 'Glowforge Pro', 'Glowforge', 'https://glowforge.com/our-products/pro', 6995,
       'no', {FAB: 'yes'}, source=_N + 'laser_press.md'),
    _c(_X, 'epilog-fusion-pro-32', 'laser-cut', 'Epilog Fusion Pro 32', 'Epilog Laser',
       'https://www.epiloglaser.com/laser-machines/fusion-pro-laser-series/', None, 'no', {FAB: 'yes'},
       source=_N + 'laser_press.md'),
    _c(_F, 'mse-pro-30t-200', 'hot-press', 'MSE PRO 30-ton heated lab press 200 x 200 mm', 'MSE Supplies',
       'https://www.msesupplies.com/products/mse-pro-30-ton-benchtop-heated-lab-press-300-c-with-dual-flat-heating-'
       'plates-200x200-mm', 8026.95, 'partial', {P200: 'yes', P500: 'no', P1000: 'no'}, source=_N + 'laser_press.md'),
    _c(_F, 'kindle-pcsm-30t', 'hot-press', 'Kindle Tech split manual lab heat press 30T', 'Kindle Tech',
       'https://kindle-tech.com/products/split-manual-lab-heat-press-30t-40t', None, 'unknown',
       {P200: 'unclear', P500: 'no', P1000: 'no'}, source=_N + 'laser_press.md'),
    _c(_X, 'fontijne-labpro-500', 'hot-press', 'Fontijne LabPro 500', 'Fontijne Presses', 'https://www.fontijnepresses.com',
       None, 'no', {P200: 'yes', P500: 'unclear', P1000: 'no'}, source=_N + 'laser_press.md'),
    _c(_X, 'carver-auto-plus', 'hot-press', 'Carver Auto Series Plus', 'Carver Inc.', 'https://www.carverpress.com',
       None, 'no', {P200: 'yes', P500: 'no', P1000: 'no'}, source=_N + 'laser_press.md'),
]

OPTIONS = VORON0 + VORON24 + CNC + LASER + PRESS + COMMERCIAL
