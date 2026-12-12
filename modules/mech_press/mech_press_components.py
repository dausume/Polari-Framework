"""
@module mech_press.mech_press_components

Seeded MechPressComponent rows (arc mfd, mfd-4): datasheet figures for bought press parts, each with its source, label
and year as gathered in suite AI-Notes/plans/research_notes/hydraulic_hot_press_data.md. Datasheet numbers are facts;
no design is copied. Unit conversions (in3 -> cm3, lbf -> N, psi -> bar) are ours.
"""
from mech_press.objects.press._shared import PROV

_E = 'https://www.enerpac.com/en-us/lightweight-hand-pumps/hand-pump-two-speed/'
_ZE = 'https://www.transcat.ca/media/pdf/enerpac-ZE-series-datasheet.pdf'
_IN3_MIN = 16.387 / 1000.0   # in3/min -> L/min


def _c(slug, display, kind, maker, url, label='[Datasheet]', year='acc. 2026', notes='', **v):
    return dict(name='press-part:' + slug, display_name=display, kind=kind, maker_model=maker, source_url=url,
                source_label=label, source_year=year, is_prior=True, provenance_id=PROV, notes=notes, **v)


SEED_PRESS_COMPONENTS = [
    # -- hand pumps (two-speed); handle effort is AT rated pressure. Enerpac pumps: internal safety relief opens above
    #    10,150 psi (700 bar), Enerpac L4215 Rev B (2018); Holmatro states none on its page
    _c('enerpac-p142', 'Enerpac P142 two-speed hand pump', 'hand-pump', 'Enerpac P142', _E + 'P142', max_bar=700.0, relief_bar=700.0,
       lp_disp_cm3=3.62, lp_max_bar=13.8, hp_disp_cm3=0.90, handle_force_N=347.0, usable_oil_cm3=327.0),
    _c('enerpac-p392', 'Enerpac P392 two-speed hand pump', 'hand-pump', 'Enerpac P392', _E + 'P392', max_bar=700.0, relief_bar=700.0,
       lp_disp_cm3=11.26, lp_max_bar=13.8, hp_disp_cm3=2.47, handle_force_N=414.0, usable_oil_cm3=901.0),
    _c('enerpac-p802', 'Enerpac P802 two-speed hand pump', 'hand-pump', 'Enerpac P802', _E + 'P802', max_bar=700.0, relief_bar=700.0,
       lp_disp_cm3=39.3, lp_max_bar=27.6, hp_disp_cm3=2.47, handle_force_N=423.0, usable_oil_cm3=2540.0),
    _c('holmatro-pa18h2', 'Holmatro PA 18 H 2 two-stage hand pump', 'hand-pump', 'Holmatro PA 18 H 2',
       'https://www.holmatro.com/hydraulic-solutions/hand-pump-pa-18-h-2/', max_bar=720.0, lp_disp_cm3=42.8,
       lp_max_bar=45.0, hp_disp_cm3=3.1, handle_force_N=343.0, usable_oil_cm3=1800.0),
    # -- cylinders (700 bar)
    _c('enerpac-rc256', 'Enerpac RC-256 single-acting cylinder (25 t)', 'cylinder', 'Enerpac RC-256',
       'https://uk.rs-online.com/web/p/high-pressure-hydraulic-cylinders/7502714', max_bar=700.0, area_cm2=33.2,
       stroke_mm=158.0, notes='spring return; no side-load capacity published (RC series)'),
    _c('enerpac-rc506', 'Enerpac RC-506 single-acting cylinder (50 t)', 'cylinder', 'Enerpac RC-506',
       'https://uk.rs-online.com/web/p/high-pressure-hydraulic-cylinders/1222306', max_bar=700.0, area_cm2=71.2,
       stroke_mm=159.0, notes='spring return; no side-load capacity published (RC series)'),
    _c('enerpac-rr1006', 'Enerpac RR-1006 double-acting cylinder (100 t)', 'cylinder', 'Enerpac RR-1006',
       'https://www.mrosupply.com/products/96765892/as-markdown/', max_bar=700.0, area_cm2=133.2, pull_area_cm2=61.9,
       stroke_mm=168.0),
    # -- electric pumps: flows at 60 Hz from the ZE sheet (c.2012); at 50 Hz about 5/6 (the sheet's own note)
    _c('enerpac-ze3', 'Enerpac ZE3 electric pump, two-stage (0.75 kW)', 'electric-pump', 'Enerpac ZE3', _ZE,
       year='c.2012', max_bar=700.0, relief_bar=700.0, motor_kW=0.75, flow_lp_l_min=450 * _IN3_MIN,
       flow_hp_l_min=40 * _IN3_MIN, flow_hz=60.0, notes='relief adjustable 69-700 bar; duty cycle not published'),
    _c('enerpac-ze4', 'Enerpac ZE4 electric pump, two-stage (1.12 kW)', 'electric-pump', 'Enerpac ZE4', _ZE,
       year='c.2012', max_bar=700.0, relief_bar=700.0, motor_kW=1.12, flow_lp_l_min=650 * _IN3_MIN,
       flow_hp_l_min=60 * _IN3_MIN, flow_hz=60.0, notes='relief adjustable 69-700 bar; duty cycle not published'),
    _c('enerpac-ze5', 'Enerpac ZE5 electric pump, two-stage (2.24 kW)', 'electric-pump', 'Enerpac ZE5', _ZE,
       year='c.2012', max_bar=700.0, relief_bar=700.0, motor_kW=2.24, flow_lp_l_min=850 * _IN3_MIN,
       flow_hp_l_min=120 * _IN3_MIN, flow_hz=60.0, notes='relief adjustable 69-700 bar; duty cycle not published'),
    _c('enerpac-ze6', 'Enerpac ZE6 electric pump, two-stage (5.6 kW)', 'electric-pump', 'Enerpac ZE6', _ZE,
       year='c.2012', max_bar=700.0, relief_bar=700.0, motor_kW=5.6, flow_lp_l_min=900 * _IN3_MIN,
       flow_hp_l_min=200 * _IN3_MIN, flow_hz=60.0, notes='relief adjustable 69-700 bar; duty cycle not published'),
    # -- insulation boards between the hot platen and the crosshead / cylinders
    _c('glastherm-ht250m', 'Roechling Glastherm HT 250 M', 'insulation-board', 'Roechling Glastherm HT 250 M',
       'https://www.roechling.com/fileadmin/assets/Technical Data Sheet Glastherm® HT 250 M 716640 EN.pdf',
       year='2026', max_temp_C=250.0, compressive_hot_MPa=445.0, compressive_at_C=200.0, conductivity_W_mK=0.23),
    _c('glastherm-ht300', 'Roechling Glastherm HT 300', 'insulation-board', 'Roechling Glastherm HT 300',
       'https://www.roechling.com/fileadmin/assets/Technical Data Sheet Glastherm® HT 300 716651 EN.pdf',
       label='[Datasheet] (search snippet)', max_temp_C=300.0, compressive_hot_MPa=280.0, compressive_at_C=200.0,
       notes='conductivity not read'),
    _c('promatect-mst', 'Promat PROMATECT-MST calcium silicate', 'insulation-board', 'Promat PROMATECT-MST',
       'https://www.promat.com/siteassets/industry/downloads/technical-data-sheets-tds/calcium-silicates/eng/'
       'promat-promatect-mst-product-data-sheet.pdf', max_temp_C=1000.0,
       notes='cold compressive 18 MPa only; no hot strength or creep held'),
]
