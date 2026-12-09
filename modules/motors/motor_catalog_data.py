"""
@module motors.motor_catalog_data

arc mcd (Dustin 2026-12-07): "get data on standard NEMA stepper motors and maybe some other US sourced stepper motors
... as well as additional commercial sourced stepper motor options."

The commercial stepper catalogue as MotorCatalogEntry seed rows: 31 motors, NEMA 8-34 (+ 7 more for NEMA 6 / 16 /
24 / 42 in CATALOG_FRAMES_2026_12_08, 38 in all), from two datasheet surveys
(2026-12-07): US-headquartered makers (Lin Engineering, Applied Motion Products, Anaheim Automation, Haydon Kerk) and
others (LDO, Trinamic/ADI, Oriental Motor, Nanotec, MOONS'). Every value is the datasheet's own (SI, original text
kept); a value not stated is -1. Torque-speed points marked graph-read were read off the published charts.
country_of_manufacture is set only where the maker states it (only one sheet did).

Not reached (sites refused access; archive workarounds were not used): Kollmorgen / Pacific Scientific, Superior
Electric SLO-SYN, Portescap, StepperOnline. NMB/Minebea not attempted. Datasheet copies: ~/collab/motor-datasheets/
(us/, intl/; not in the repo).

Quirks recorded in each row's notes, e.g.:
- Anaheim 23Y206 / 34Y112 curves were run ABOVE the rated current (curve_current_a carries the stated value).
- Applied Motion curve drive settings are peak-sine.
- Oriental PKP299 holding "6.4 (56)" printed under an oz-in header (56 fits lb-in).
- LDO's own Voron kit BOMs name 2004MAH / 2004AC / 1684CL300E variants, not the two LDO rows here: those are the
  Switchwire (1684AC, per LDO's drawing) and a reseller-listed "Voron 2.4" motor (2504AC).
"""

CATALOG = [{'name': 'cat:lin-engineering:4118m-01',
  'display_name': 'Lin Engineering 4118M-01 (NEMA 17)',
  'company': 'Lin Engineering',
  'company_hq': 'Morgan Hill, CA, USA (address on catalogue page footer: 16245 Vineyard Blvd, Morgan Hill, CA 95037; '
                '2011 catalogue)',
  'country_of_manufacture': '',
  'model': '4118M-01',
  'series': '4118 Super Torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 40.1,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 1.7,
  'phase_resistance_ohm': 1.5,
  'phase_inductance_mh': 3.0,
  'holding_torque_nm': 0.44,
  'holding_torque_text': '63.0 oz-in / 0.44 N-m',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 51.2,
  'mass_kg': 0.295,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B (130 C) - from current Lin web page for the 4118 series (4118C-01 page), not from the '
                      'catalogue page',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Web page (4118 series): max case temperature 176 F (80 C); radial play 0.001 in @ 1 lb; end play '
               '0.003 in @ 3 lb; max radial load 6 lb at 0.620 in; max axial load 6 lb. No bearing life stated.',
  'torque_speed_json': '[{"speed_rps": 2.5, "torque_nm": 0.2895, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.2754, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.2436, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.1977, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 0.1236, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 0.0812, "basis": "graph-read"}, {"speed_rps": 30.0, "torque_nm": 0.0459, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Catalogue graph '4118M-01 24VDC, 1.7 Amps/Phase, Bipolar, 1/2 Stepping'; x-axis pps "
                             'with 1 pulse = 0.9 deg (rps = pps/400, matches secondary rps axis); driver model not '
                             'stated. Torque read in oz-in and converted.',
  'curve_current_a': 1.7,
  'price_note': '',
  'datasheet_url': 'https://static.mercateo.com/88/ea39b8e9d7ca42e09eb5aa04295c38e1/pdf/1352480.pdf',
  'document_rev': 'Lin Engineering catalogue page 51 (4118 Super Torque Motor); PDF created 2011-03-03; no revision '
                  'letter',
  'local_file': '~/collab/motor-datasheets/us/Lin_4118M-01.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Distributor-hosted (Mercateo) copy of the Lin catalogue page. Inertia 0.28 oz-in^2, weight 0.65 lb, '
           "dimension A max 1.58 in (40.1 mm). Catalogue notes 'All specifications are approximations'. Current "
           'linengineering.com product pages list R, current, holding torque and inertia but no inductance; a '
           "'Configured Datasheet' link exists but its URL is generated client-side and was not retrievable. Ambient "
           '-20..50 C and class B are from the web page (4118C-01), stated as series operating specs (see '
           'Lin_4118-series_webpage_4118C-01.txt).'},
 {'name': 'cat:lin-engineering:5718m-05p',
  'display_name': 'Lin Engineering 5718M-05P (NEMA 23)',
  'company': 'Lin Engineering',
  'company_hq': 'Morgan Hill, CA, USA (address on catalogue page footer: 16245 Vineyard Blvd, Morgan Hill, CA 95037; '
                '2011 catalogue)',
  'country_of_manufacture': '',
  'model': '5718M-05P',
  'series': '5718 High Torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 55.9,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (catalogue lists 4 leads for this part number)',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 0.9,
  'phase_inductance_mh': 2.5,
  'holding_torque_nm': 1.29,
  'holding_torque_text': '173.0 oz-in / 1.29 N-m',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 274.3,
  'mass_kg': 0.68,
  'rated_voltage_v': -1.0,
  'insulation_class': '',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 2.5, "torque_nm": 1.0098, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.798, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.4449, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.2048, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 0.1342, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 0.1059, "basis": "graph-read"}]',
  'torque_speed_conditions': "Catalogue graph '5718M-05P 24vDC, 2.8 Amps/Phase, Bipolar Parallel, 1/2 Stepping'; "
                             'x-axis pps, 1 pulse = 0.9 deg (rps = pps/400); driver model not stated.',
  'curve_current_a': 2.8,
  'price_note': '',
  'datasheet_url': 'https://hallaweb.jlab.org/tech/Detectors/public_html/manuals/data_sheets-manuals/J-L/L/lin_engineering/5718.pdf',
  'document_rev': 'Lin Engineering 5718 series catalogue sheet, PDF created 2005-10-25, modified 2005-12-14',
  'local_file': '~/collab/motor-datasheets/us/Lin_5718M-05P.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Copy of Lin catalogue sheet hosted by JLab (third party). Series twin 5718M-05S: 1.4 A, 3.6 ohm, 10.0 '
           'mH, same torque. Inertia 1.50 oz-in^2, weight 1.50 lb, length 2.2 in (55.9 mm). Old (2005) document; '
           'current Lin web page values may differ.'},
 {'name': 'cat:applied-motion-products:ht08-221',
  'display_name': 'Applied Motion Products HT08-221 (NEMA 8)',
  'company': 'Applied Motion Products',
  'company_hq': 'Morgan Hill, CA, USA (corporate HQ per applied-motion.com contact page, archived 2021: 18645 '
                'Madrone Parkway, Morgan Hill, CA 95037)',
  'country_of_manufacture': "China - the drawing's LABEL DETAIL shows 'MADE IN CHINA' (note 13: label to include "
                            "'MADE IN (COUNTRY OF ORIGIN)')",
  'model': 'HT08-221',
  'series': 'HT08 high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '8',
  'body_length_mm': 47.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 0.35,
  'phase_resistance_ohm': 20.3,
  'phase_inductance_mh': 7.9,
  'holding_torque_nm': 0.032,
  'holding_torque_text': '0.032 N-m MIN / 4.53 oz-in Min',
  'holding_condition': 'minimum, measured at rated current in each phase (drawing note 1), bipolar',
  'detent_torque_nm': 0.004,
  'rotor_inertia_g_cm2': 4.2,
  'mass_kg': 0.09,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Bearings L-940ZZ (drawing). Product page footnote: L10; 20,000 hours; 1,000 rpm; standard shaft '
               'length; radial load at end of shaft.',
  'torque_speed_json': '[]',
  'torque_speed_conditions': '',
  'curve_current_a': -1.0,
  'price_note': '',
  'datasheet_url': 'https://appliedmotion.s3.amazonaws.com/HT08-221-RevE.pdf (retrieved via web.archive.org snapshot '
                   '20211201)',
  'document_rev': 'Drawing HT08-221 rev E, 4/17/15',
  'local_file': '~/collab/motor-datasheets/us/AppliedMotion_HT08-221.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Product page (archived 2021-12-01) says HT08-221 no longer available for new applications, replacement '
           'HT08-231. Detent 4 mNm (0.57 oz-in) MIN. Temp rise measured by change-in-resistance with rated current '
           'in 2 phases at rest. Weight 0.09 kg (0.20 lb). No speed-torque curve published for this model (STR2 '
           'manual has HT08-020/-021 only). Length 1.85 in from product page.'},
 {'name': 'cat:applied-motion-products:ht11-013',
  'display_name': 'Applied Motion Products HT11-013 (NEMA 11)',
  'company': 'Applied Motion Products',
  'company_hq': 'Morgan Hill, CA, USA (corporate HQ per applied-motion.com contact page, archived 2021: 18645 '
                'Madrone Parkway, Morgan Hill, CA 95037)',
  'country_of_manufacture': '',
  'model': 'HT11-013',
  'series': 'HT11 high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '11',
  'body_length_mm': 47.5,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 1.0,
  'phase_resistance_ohm': 2.0,
  'phase_inductance_mh': 2.6,
  'holding_torque_nm': 0.1079,
  'holding_torque_text': '1100 G-CM (15.3 OZ-IN) MIN',
  'holding_condition': 'minimum, measured at rated current in each phase (drawing note 1)',
  'detent_torque_nm': 0.00245,
  'rotor_inertia_g_cm2': 18.0,
  'mass_kg': -1.0,
  'rated_voltage_v': 2.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 40]',
  'life_note': 'Bearings ABEC 3, double shielded (drawing). No life figure on product page for this model.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.089, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.077, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.0706, '
                       '"basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.0692, "basis": "graph-read"}, '
                       '{"speed_rps": 25.0, "torque_nm": 0.072, "basis": "graph-read"}, {"speed_rps": 30.0, '
                       '"torque_nm": 0.0692, "basis": "graph-read"}, {"speed_rps": 35.0, "torque_nm": 0.0459, '
                       '"basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.0508, "basis": "graph-read"}]',
  'torque_speed_conditions': "STR2 Hardware Manual 920-0059A (4/20/2012) graph 'HT11-013, STR2': connection 4 leads, "
                             'drive setting 1.2 A/phase, 20000 steps/rev, 24 VDC trace (12 VDC trace also shown). '
                             'Driver: Applied Motion STR2.',
  'curve_current_a': -1.0,
  'price_note': '',
  'datasheet_url': 'https://www.applied-motion.com/sites/default/files/HT11-013%20rev%20F_0.pdf (via web.archive.org '
                   'snapshot 20220121)',
  'document_rev': 'Drawing HT11-013 rev F, 8/25/05',
  'local_file': '~/collab/motor-datasheets/us/AppliedMotion_HT11-013.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': "Discontinued: product page says 'no longer available', replacement HT11-021. Drawing: phase voltage 2.0 "
           'VDC, phase current 1.0 A (rated), R 2.0 ohm +/-10% at 25 C, L 2.6 mH +/-20% (1 kHz bridge), detent 25.0 '
           'g-cm (0.35 oz-in) min, storage -40..70 C. Drive setting on curve (1.2 A) is peak-of-sine, above the 1.0 '
           'A rated RMS. Weight not stated.'},
 {'name': 'cat:applied-motion-products:ht17-275',
  'display_name': 'Applied Motion Products HT17-275 (NEMA 17)',
  'company': 'Applied Motion Products',
  'company_hq': 'Morgan Hill, CA, USA (corporate HQ per applied-motion.com contact page, archived 2021: 18645 '
                'Madrone Parkway, Morgan Hill, CA 95037)',
  'country_of_manufacture': '',
  'model': 'HT17-275',
  'series': 'HT17 high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 48.3,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (8 leads)',
  'rated_current_a': 1.7,
  'phase_resistance_ohm': 1.7,
  'phase_inductance_mh': 3.2,
  'holding_torque_nm': 0.55,
  'holding_torque_text': '0.55 Nm MIN / 77.89 oz-in (bipolar series and parallel)',
  'holding_condition': 'minimum, measured at rated current in each phase (drawing note 1), bipolar',
  'detent_torque_nm': 0.024,
  'rotor_inertia_g_cm2': 82.0,
  'mass_kg': 0.36,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Bearings ABEC 3, double shielded (drawing). Product page footnote: L10; 20,000 hours; 1,000 rpm; '
               'standard shaft length; radial load at end of shaft.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.3954, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.339, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.2825, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.2401, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 0.1765, "basis": "graph-read"}, {"speed_rps": 30.0, '
                       '"torque_nm": 0.1059, "basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.0847, '
                       '"basis": "graph-read"}, {"speed_rps": 50.0, "torque_nm": 0.0706, "basis": "graph-read"}]',
  'torque_speed_conditions': "STR2 Hardware Manual 920-0059A graph 'HT17-275, STR2': connection parallel, drive "
                             'setting 2.04 A/phase, 20000 steps/rev, 24 VDC trace (12 and 48 VDC also shown). '
                             'Driver: Applied Motion STR2.',
  'curve_current_a': -1.0,
  'price_note': '$59.00 list (single and double shaft), applied-motion.com product page archived 2022-01-20 '
                '(web.archive.org/web/20220120180642)',
  'datasheet_url': 'https://appliedmotion.s3.amazonaws.com/HT17-275_RevH.PDF (via web.archive.org snapshot 20220120)',
  'document_rev': 'Drawing HT17-275 rev H (revision block dates to 6/15/21)',
  'local_file': '~/collab/motor-datasheets/us/AppliedMotion_HT17-275.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Series: 0.85 A, 6.6 ohm, 12.8 mH, same holding torque. Unipolar: 1.20 A, 3.3 ohm, 3.2 mH, 0.39 Nm. '
           'Detent 244.7 g-cm (3.39 oz-in) MIN. Weight 360 g (12.6 oz) approximate. UL Recognized (file E472271). '
           "Drawing label note says label carries 'MADE IN (COUNTRY)' but no country is given. Drive setting on "
           'curve (2.04 A) is peak-of-sine.'},
 {'name': 'cat:applied-motion-products:ht23-601',
  'display_name': 'Applied Motion Products HT23-601 (NEMA 23)',
  'company': 'Applied Motion Products',
  'company_hq': 'Morgan Hill, CA, USA (corporate HQ per applied-motion.com contact page, archived 2021: 18645 '
                'Madrone Parkway, Morgan Hill, CA 95037)',
  'country_of_manufacture': '',
  'model': 'HT23-601',
  'series': 'HT23 high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 75.9,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series (8 leads)',
  'rated_current_a': 2.12,
  'phase_resistance_ohm': 2.0,
  'phase_inductance_mh': 6.8,
  'holding_torque_nm': 1.9,
  'holding_torque_text': '1.90 N-m Min / 269 oz-in Min (bipolar series and parallel)',
  'holding_condition': 'minimum, measured at rated current in both phases (drawing note 1), bipolar',
  'detent_torque_nm': 0.07,
  'rotor_inertia_g_cm2': 460.0,
  'mass_kg': 1.0,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Product page footnote: L10; 20,000 hours; 1,000 rpm; standard shaft length; radial load at end of '
               'shaft.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 1.3417, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 1.144, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.7768, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.4802, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 0.3319, "basis": "graph-read"}, {"speed_rps": 30.0, '
                       '"torque_nm": 0.2613, "basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.1907, '
                       '"basis": "graph-read"}, {"speed_rps": 50.0, "torque_nm": 0.1271, "basis": "graph-read"}]',
  'torque_speed_conditions': "STR2 Hardware Manual 920-0059A graph 'HT23-601, STR2': connection series, drive "
                             'setting 2.2 A/phase, 20000 steps/rev, 48 VDC trace. 24 VDC trace on same graph '
                             '(graph-read): 1 rps 188, 5 rps 105, 10 rps 57, 15 rps 28, 20 rps 25, 30 rps 15 oz-in. '
                             'Driver: Applied Motion STR2.',
  'curve_current_a': -1.0,
  'price_note': '$89.00 list (HT23-601 and HT23-601D), applied-motion.com product page archived 2021-11-18 '
                '(web.archive.org/web/20211118045734)',
  'datasheet_url': 'https://www.applied-motion.com/sites/default/files/HT23-601_RevL.pdf (via web.archive.org)',
  'document_rev': 'Drawing HT23-601 rev L, 8/14/19',
  'local_file': '~/collab/motor-datasheets/us/AppliedMotion_HT23-601.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Parallel: 4.24 A, 0.5 ohm, 1.75 mH (drawing; product page says 1.7 mH). Unipolar 3.00 A, 1.0 ohm, 1.75 '
           'mH, 1.35 N-m. Detent 0.070 N-m (9.91 oz-in) min. Rotor inertia 460 g-cm^2 (6.51E-03 oz-in-s^2) nominal. '
           "Weight 1.0 kg. UL Recognized E472271. Label detail shows 'MADE IN X' placeholder only - country not "
           'stated.'},
 {'name': 'cat:applied-motion-products:ht34-505',
  'display_name': 'Applied Motion Products HT34-505 (NEMA 34)',
  'company': 'Applied Motion Products',
  'company_hq': 'Morgan Hill, CA, USA (corporate HQ per applied-motion.com contact page, archived 2021: 18645 '
                'Madrone Parkway, Morgan Hill, CA 95037)',
  'country_of_manufacture': '',
  'model': 'HT34-505',
  'series': 'HT34 high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '34',
  'body_length_mm': 96.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (8 leads)',
  'rated_current_a': 6.3,
  'phase_resistance_ohm': 0.33,
  'phase_inductance_mh': 2.7,
  'holding_torque_nm': 6.002,
  'holding_torque_text': 'Bipolar Holding Torque: 850 oz-in',
  'holding_condition': "not stated (product page lists 'Bipolar Holding Torque'; drawing with test note not "
                       'obtained)',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 1850.0,
  'mass_kg': 2.95,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B (130 C)',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Product page footnote: L10; 20,000 hours; 1,000 rpm; standard shaft length; radial load at end of '
               'shaft.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 4.8019, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 3.9545, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 2.4362, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 1.6242, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 1.2005, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 0.8827, "basis": "graph-read"}, {"speed_rps": 30.0, "torque_nm": 0.7768, '
                       '"basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.5296, "basis": "graph-read"}]',
  'torque_speed_conditions': "STR Hardware Manual 920-0030E (2/3/2010) graph 'HT34 with STR8': connection parallel, "
                             'power supply 48 V, 20,000 steps/rev. Drive current not printed on the graph. Driver: '
                             'Applied Motion STR8.',
  'curve_current_a': -1.0,
  'price_note': '$178.00 list (HT34-505 and HT34-505D), applied-motion.com product page archived 2021-10-25 '
                '(web.archive.org/web/20211025112921)',
  'datasheet_url': 'https://www.applied-motion.com/products/stepper-motors/ht34-505 (archived product page; drawing '
                   'HT34-505_RevG.pdf not available in archive)',
  'document_rev': 'Product page snapshot 2021-10-25; drawing rev G referenced but not retrieved',
  'local_file': '~/collab/motor-datasheets/us/AppliedMotion_HT34-505_productpage.txt',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Values from product page text. Series: 3.18 A, 1.32 ohm, 10.8 mH. Unipolar: 4.50 A, 0.66 ohm, 2.7 mH, '
           '609 oz-in. Rotor inertia stated as 2.62E-02 oz-in-s^2 (converted). Weight 6.5 lb. Max radial 39.7 lb; '
           'thrust push 14.6 lb / pull 34.8 lb. Temp rise and detent not available (drawing missing). Curve also in '
           'AppliedMotion_STR_speed-torque.pdf p.5.'},
 {'name': 'cat:anaheim-automation:08y302s-lw4',
  'display_name': 'Anaheim Automation 08Y302S-LW4 (NEMA 8)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '08Y302S-LW4',
  'series': '08Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '8',
  'body_length_mm': 41.9,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series, 4 leads',
  'rated_current_a': 0.8,
  'phase_resistance_ohm': 5.4,
  'phase_inductance_mh': 1.5,
  'holding_torque_nm': 0.0297,
  'holding_torque_text': 'Bipolar Torque 4.2 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 2.97,
  'mass_kg': 0.1,
  'rated_voltage_v': 4.32,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Radial play 0.02 mm max (450 g); end play 0.08 mm max (450 g); max radial force 20 N at base of '
               'shaft. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.0254, "basis": "graph-read"}, {"speed_rps": 10.0, '
                       '"torque_nm": 0.0247, "basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.0237, '
                       '"basis": "graph-read"}, {"speed_rps": 25.0, "torque_nm": 0.023, "basis": "graph-read"}, '
                       '{"speed_rps": 30.0, "torque_nm": 0.0208, "basis": "graph-read"}, {"speed_rps": 40.0, '
                       '"torque_nm": 0.0184, "basis": "graph-read"}, {"speed_rps": 50.0, "torque_nm": 0.0173, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '08Y302, 24VDC, Bipolar, 0.8A, Half-Step' (spec sheet graph titled "
                             "'08Y302S w/ MBC25081, 24VDC, Series'). Driver MBC25081 per spec sheet.",
  'curve_current_a': 0.8,
  'price_note': '$66 (qty 1, page meta price); tier: qty10 $65.86, qty25 $64.97, qty50 $60.82, qty100 $47.97 - '
                'anaheimautomation.com/08y302s-lw4.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010211_-_08Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010211 (PDF created 2021-04-22)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_08Y302S-LW4.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Series peak current 1.13 A (RMS 0.80 A). Inertia 0.000042 oz-in-s^2. Weight 0.22 lb. Curve image saved '
           'as AnaheimAutomation_08Y302S-LW4_curve.jpg.'},
 {'name': 'cat:anaheim-automation:11y202s-lw4',
  'display_name': 'Anaheim Automation 11Y202S-LW4 (NEMA 11)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '11Y202S-LW4',
  'series': '11Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '11',
  'body_length_mm': 44.4,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series, 4 leads',
  'rated_current_a': 0.67,
  'phase_resistance_ohm': 6.8,
  'phase_inductance_mh': 4.9,
  'holding_torque_nm': 0.0932,
  'holding_torque_text': 'Bipolar Torque 13.2 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 12.0,
  'mass_kg': 0.141,
  'rated_voltage_v': 4.76,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'End play 0.08 mm max (450 g); max radial force 20 N at base of shaft. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.0756, "basis": "graph-read"}, {"speed_rps": 2.5, '
                       '"torque_nm": 0.0741, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 0.0777, '
                       '"basis": "graph-read"}, {"speed_rps": 7.5, "torque_nm": 0.077, "basis": "graph-read"}, '
                       '{"speed_rps": 10.0, "torque_nm": 0.0756, "basis": "graph-read"}, {"speed_rps": 12.5, '
                       '"torque_nm": 0.0741, "basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.0699, '
                       '"basis": "graph-read"}, {"speed_rps": 17.5, "torque_nm": 0.0777, "basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '11Y202S-LW4, MBC25081TB, 24V, DIV 2' (half step); current not printed "
                             'on graph. Curve ends at 17.5 rps.',
  'curve_current_a': -1.0,
  'price_note': '$66 (qty 1, page meta price); tier: qty10 $62.54, qty25 $30.21, qty50 $29.78, qty100 $21.20 - '
                'anaheimautomation.com/11y202s-lw4.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010169_-_11Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010169 (PDF created 2019-06-05)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_11Y202S-LW4.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Column order checked on rendered table: Bipolar Torque, Series Current, Series Voltage, Series '
           'Inductance, Bipolar Series Resistance. Inertia 0.00017 oz-in-s^2. Weight 0.31 lb. Price tiers look '
           'inconsistent (qty10 > qty1 meta) - as published.'},
 {'name': 'cat:anaheim-automation:14y203s-lw4',
  'display_name': 'Anaheim Automation 14Y203S-LW4 (NEMA 14)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '14Y203S-LW4',
  'series': '14Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '14',
  'body_length_mm': 35.6,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 1.0,
  'phase_resistance_ohm': 4.0,
  'phase_inductance_mh': 5.2,
  'holding_torque_nm': 0.1342,
  'holding_torque_text': 'Bipolar Torque 19 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 14.1,
  'mass_kg': 0.181,
  'rated_voltage_v': 4.0,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Max radial force 4.5 lb (0.79 in from flange); max axial force 2.2 lb. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.1144, "basis": "graph-read"}, {"speed_rps": 2.0, '
                       '"torque_nm": 0.12, "basis": "graph-read"}, {"speed_rps": 4.0, "torque_nm": 0.12, "basis": '
                       '"graph-read"}, {"speed_rps": 6.0, "torque_nm": 0.1165, "basis": "graph-read"}, {"speed_rps": '
                       '8.0, "torque_nm": 0.1165, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.1095, '
                       '"basis": "graph-read"}, {"speed_rps": 12.0, "torque_nm": 0.1059, "basis": "graph-read"}, '
                       '{"speed_rps": 15.0, "torque_nm": 0.0918, "basis": "graph-read"}, {"speed_rps": 18.0, '
                       '"torque_nm": 0.0826, "basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.0777, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '14Y203S with MBC25081, 24V, Series'; current and step mode not printed "
                             'on graph.',
  'curve_current_a': -1.0,
  'price_note': '$46 (qty 1, page meta price); tier: qty10 $43.95, qty25 $43.22, qty50 $27.79, qty100 $19.01 - '
                'anaheimautomation.com/14y203s-lw4.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010175_-_14Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010175 (PDF created 2021-12-08)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_14Y203S-LW4.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Table columns: Bipolar Torque, Bipolar Voltage, Bipolar Current, Bipolar Resistance, Bipolar Inductance. '
           'Inertia 0.00020 oz-in-s^2. Weight 0.40 lb.'},
 {'name': 'cat:anaheim-automation:17y302s-lw4',
  'display_name': 'Anaheim Automation 17Y302S-LW4 (NEMA 17)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '17Y302S-LW4',
  'series': '17Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 48.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series, 4 leads',
  'rated_current_a': 0.85,
  'phase_resistance_ohm': 6.6,
  'phase_inductance_mh': 11.0,
  'holding_torque_nm': 0.4308,
  'holding_torque_text': 'Bipolar Torque 61 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 67.8,
  'mass_kg': 0.349,
  'rated_voltage_v': 5.6,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Radial play 0.02 in max (1.0 lb); end play 0.08 in max (1.0 lb); max radial force 6.29 lb (0.79 in '
               'from flange); max axial 2.24 lbf. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.2825, "basis": "graph-read"}, {"speed_rps": 4.0, '
                       '"torque_nm": 0.2825, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 0.2825, '
                       '"basis": "graph-read"}, {"speed_rps": 7.5, "torque_nm": 0.1977, "basis": "graph-read"}, '
                       '{"speed_rps": 10.0, "torque_nm": 0.1483, "basis": "graph-read"}, {"speed_rps": 15.0, '
                       '"torque_nm": 0.0883, "basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.053, '
                       '"basis": "graph-read"}, {"speed_rps": 30.0, "torque_nm": 0.0297, "basis": "graph-read"}, '
                       '{"speed_rps": 40.0, "torque_nm": 0.0247, "basis": "graph-read"}, {"speed_rps": 45.0, '
                       '"torque_nm": 0.0155, "basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '17Y302S w/ MBC25081, 24VDC, Series'; current and step mode not printed "
                             'on graph.',
  'curve_current_a': -1.0,
  'price_note': '$45 (qty 1, page meta price); tier: qty10 $39.56, qty25 $38.98, qty50 $37.51, qty100 $23.99 - '
                'anaheimautomation.com/17y302s-lw4.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010174_-_17Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010174 (PDF created 2024-02-06)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_17Y302S-LW4.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Inertia 0.00096 oz-in-s^2. Weight 0.77 lb. Higher-current twin 17Y305S-LW4: 1.68 A, 1.7 ohm, 2.8 mH, '
           'same 61 oz-in. Measured curve peaks ~40 oz-in, well below the 61 oz-in holding figure.'},
 {'name': 'cat:anaheim-automation:23y206s-lw8',
  'display_name': 'Anaheim Automation 23Y206S-LW8 (NEMA 23)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '23Y206S-LW8',
  'series': '23Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 75.9,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series (8 leads)',
  'rated_current_a': 2.1,
  'phase_resistance_ohm': 2.0,
  'phase_inductance_mh': 6.4,
  'holding_torque_nm': 1.85,
  'holding_torque_text': 'Bipolar Torque 262 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 480.0,
  'mass_kg': 1.002,
  'rated_voltage_v': 4.2,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Radial play 0.02 in max (1.0 lb); end play 0.08 in max (1.0 lb); max radial 16.9 lb (0.79 in from '
               'flange); max axial 3.4 lbf. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 1.6242, "basis": "graph-read"}, {"speed_rps": 3.0, '
                       '"torque_nm": 1.6242, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 1.5182, '
                       '"basis": "graph-read"}, {"speed_rps": 7.5, "torque_nm": 1.377, "basis": "graph-read"}, '
                       '{"speed_rps": 10.0, "torque_nm": 1.1652, "basis": "graph-read"}, {"speed_rps": 15.0, '
                       '"torque_nm": 0.8474, "basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.6708, '
                       '"basis": "graph-read"}, {"speed_rps": 25.0, "torque_nm": 0.579, "basis": "graph-read"}, '
                       '{"speed_rps": 30.0, "torque_nm": 0.4802, "basis": "graph-read"}, {"speed_rps": 40.0, '
                       '"torque_nm": 0.3178, "basis": "graph-read"}, {"speed_rps": 50.0, "torque_nm": 0.2472, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '23Y206 with MBC10101, Series, 3.0A, 80V' (drive current 3.0 A exceeds "
                             'the 2.10 A series rating); step mode not printed.',
  'curve_current_a': 3.0,
  'price_note': '$81 (qty 1, page meta price); tier: qty10 $67.91, qty25 $66.91, qty50 $51.71, qty100 $44.68 - '
                'anaheimautomation.com/23y206s-lw8.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010164_-_23Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010164 (PDF created 2025-02-27)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_23Y206S-LW8.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Sheet conversion table: parallel = 2A, R/4, L/4; unipolar = 1.414A, R/2, L/4. Inertia 0.0068 oz-in-s^2. '
           'Weight 2.21 lb.'},
 {'name': 'cat:anaheim-automation:34y112s-lw8',
  'display_name': 'Anaheim Automation 34Y112S-LW8 (NEMA 34)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '34Y112S-LW8',
  'series': '34Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '34',
  'body_length_mm': 80.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series (8 leads)',
  'rated_current_a': 4.3,
  'phase_resistance_ohm': 0.78,
  'phase_inductance_mh': 6.8,
  'holding_torque_nm': 4.498,
  'holding_torque_text': 'Bipolar Torque 637 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque'; sheet separately lists 'Temperature Rise: 80 C "
                       "Max (2 Phases On)')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 1412.0,
  'mass_kg': 2.313,
  'rated_voltage_v': 3.35,
  'insulation_class': 'B (130 C internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Shaft radial play 0.02 in max (1.0 lb); axial play 0.08 in max (1.0 lb); max radial 49.5 lb (0.79 in '
               'from flange); max axial 13.5 lbf. No life stated.',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 3.8132, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 3.7426, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 3.2483, '
                       '"basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 2.6128, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 2.0125, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 1.5888, "basis": "graph-read"}, {"speed_rps": 30.0, "torque_nm": 1.3417, '
                       '"basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.9533, "basis": "graph-read"}, '
                       '{"speed_rps": 50.0, "torque_nm": 0.7415, "basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph 'MLA10641 with 34Y112, 120VAC, 6.0A, Series' (6.0 A exceeds the 4.3 A "
                             'series rating in the spec table); step mode not printed.',
  'curve_current_a': 6.0,
  'price_note': '$116 (qty 1, page meta price); tier: qty10 $102.95, qty25 $102.25, qty50 $88.88, qty100 $75.00 - '
                'anaheimautomation.com/34y112s-lw8.html, accessed 2026-12-07',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010165_-_34Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010165 (PDF created 2026-09-04)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_34Y112S-LW8.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Inertia 0.020 oz-in-s^2. Weight 5.1 lb. Dielectric strength on this sheet 820 VAC/s for 3 mA.'},
 {'name': 'cat:haydon-kerk-pittman-ametek:m43h40-2-8-900',
  'display_name': 'Haydon Kerk Pittman (AMETEK) M43H40-2.8-900 (NEMA 17)',
  'company': 'Haydon Kerk Pittman (AMETEK)',
  'company_hq': "Waterbury, CT, USA facility named on product page ('Fast prototyping through our Waterbury, CT USA "
                "facility'); business unit of AMETEK, Inc. Corporate HQ address not stated in the sources used",
  'country_of_manufacture': '',
  'model': 'M43H40-2.8-900',
  'series': '43000 MAX Size 17 single stack rotary',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': -1.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar',
  'rated_current_a': 1.5,
  'phase_resistance_ohm': 1.77,
  'phase_inductance_mh': 2.45,
  'holding_torque_nm': 0.282,
  'holding_torque_text': "40 in-oz / 0.282 N-m (product page table, row '43000 SS Max', series-level, not per "
                         'winding)',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 37.0,
  'mass_kg': 0.255,
  'rated_voltage_v': 2.8,
  'insulation_class': 'B (Class F available)',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 1.0, "torque_nm": 0.1836, "basis": "graph-read"}, {"speed_rps": 2.0, '
                       '"torque_nm": 0.1843, "basis": "graph-read"}, {"speed_rps": 3.0, "torque_nm": 0.1829, '
                       '"basis": "graph-read"}, {"speed_rps": 4.0, "torque_nm": 0.178, "basis": "graph-read"}, '
                       '{"speed_rps": 5.0, "torque_nm": 0.1659, "basis": "graph-read"}, {"speed_rps": 6.0, '
                       '"torque_nm": 0.1659, "basis": "graph-read"}, {"speed_rps": 7.0, "torque_nm": 0.113, "basis": '
                       '"graph-read"}, {"speed_rps": 8.0, "torque_nm": 0.0586, "basis": "graph-read"}]',
  'torque_speed_conditions': "Datasheet graph '43MAX Series (Size 17) Single Stack Rotary', x-axis full steps/sec "
                             "(rps = /200). Note: 'All chopper drive curves were created with a 7.5 volt motor and a "
                             "40 volt power supply' - a 7.5 V winding is not in the table, so the curve is "
                             'series-level; current and driver not stated.',
  'curve_current_a': -1.0,
  'price_note': '',
  'datasheet_url': 'https://www.haydonkerkpittman.com/-/media/ametekhaydonkerk/downloads/data-sheets/haydon-rotary-motors/size-17-rotary-hybrid.pdf',
  'document_rev': 'PDF created 2026-07-08; no revision mark',
  'local_file': '~/collab/motor-datasheets/us/HaydonKerk_M43H40-2.8-900.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-us-survey-2026-12-07',
  'notes': 'Partial row: body length is in the dimension drawing image only (not read); no detent, temp rise, '
           'ambient. Other windings: 5.8 V/0.70 A/8.3 ohm/13.5 mH and 13.8 V/0.29 A/47.6 ohm/88 mH. Datasheet text: '
           "'At rated voltage ... produces torque up to 184.2 mNm (26.1 oz-in)' - matches the curve peak, not the 40 "
           'in-oz holding figure on the web page. Power input 8 W. Datasheets for sizes 8, 11, 14, 23 have the same '
           'layout (R, L, current, inertia; no per-winding holding torque).'},
 {'name': 'cat:ldo-motors:ldo-42sth48-2504ac',
  'display_name': 'LDO Motors LDO-42STH48-2504AC (NEMA 17)',
  'company': 'LDO Motors',
  'company_hq': "China (LDO about page: 'LDO Motors Co., Ltd. is a professional manufacturer and exporter of "
                "electric motors in China'; no city given)",
  'country_of_manufacture': '',
  'model': 'LDO-42STH48-2504AC',
  'series': 'LDO-42STH (42 mm hybrid)',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 48.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 2.5,
  'phase_resistance_ohm': 1.2,
  'phase_inductance_mh': 1.5,
  'holding_torque_nm': 0.55,
  'holding_torque_text': '5.5Kgf-cm (55N-cm)',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.02,
  'rotor_inertia_g_cm2': 84.5,
  'mass_kg': 0.35,
  'rated_voltage_v': 2.5,
  'insulation_class': 'B (130 °C)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to 50 (series-level, from ldomotors.com 42mm series page, not on this drawing)',
  'life_note': '',
  'torque_speed_json': '[]',
  'torque_speed_conditions': '',
  'curve_current_a': -1.0,
  'price_note': '',
  'datasheet_url': 'https://cdn.shopify.com/s/files/1/0239/9287/files/LDO-42STH48-2504AC_RevA.pdf',
  'document_rev': 'Rev A, 9/17/21 (drawing dated 7/12/21)',
  'local_file': '~/collab/motor-datasheets/intl/LDO_LDO-42STH48-2504AC.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Original: Rated Voltage DC 2.5V/Phase; Rated Current DC 2.5A/Phase; Phase Resistance 1.2x(1±20%) Ω; '
           'Phase Inductance 1.5x(1±20%) mH; Detent 20 mN-m REF; Rotor inertia 84.5 g-cm² REF; Weight 0.35 Kg REF; '
           "HI-POT AC600V/1mA/1S; Insulation resistance 100Mohm(DC500V). Drawing title says 'was "
           "LDO-42STH47-2504AC'. Laser label reads 'SPEEDY POWER'. No torque curve on the drawing. Voron: neither "
           "LDO's own kit BOMs (docs.ldomotors.com Voron 2.4 Rev D, Trident Rev D) nor the official Voron docs I "
           'could reach name this part; LDO V2.4 Rev D kit BOM lists LDO-42STH48-2004MAH(VRN) for AB and '
           "LDO-42STH48-2004AC(VRN) for Z. Only reseller listings (e.g. BIQU 'LDO-42STH48-2504AC RevA ... Nema 17 "
           "Motor for Voron 2.4') tie it to Voron. PDF hosted on a reseller's Shopify CDN; the drawing itself is "
           "LDO's (LDO title block). Temp rise/ambient taken from the LDO 42 mm series page (≤80K, -20 to 50 °C), "
           'not from this drawing.'},
 {'name': 'cat:ldo-motors:ldo-42sth40-1684ac-vrn',
  'display_name': 'LDO Motors LDO-42STH40-1684AC(VRN) (NEMA 17)',
  'company': 'LDO Motors',
  'company_hq': "China (LDO about page: 'LDO Motors Co., Ltd. is a professional manufacturer and exporter of "
                "electric motors in China'; no city given)",
  'country_of_manufacture': '',
  'model': 'LDO-42STH40-1684AC(VRN)',
  'series': 'LDO-42STH (42 mm hybrid)',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 40.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 1.68,
  'phase_resistance_ohm': 1.65,
  'phase_inductance_mh': 3.6,
  'holding_torque_nm': 0.45,
  'holding_torque_text': '4.5 Kgf-cm(0.45Nm) MIN',
  'holding_condition': 'stated as minimum value; electrical condition not stated',
  'detent_torque_nm': 0.02,
  'rotor_inertia_g_cm2': 53.0,
  'mass_kg': 0.28,
  'rated_voltage_v': 2.8,
  'insulation_class': 'B (130 °C)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to 50 (series-level, from ldomotors.com 42mm series page, not on this drawing)',
  'life_note': '',
  'torque_speed_json': '[]',
  'torque_speed_conditions': '',
  'curve_current_a': -1.0,
  'price_note': 'US$19.73, reseller onetwo3D (UK) product page, fetched 2026-12-07',
  'datasheet_url': 'https://www.onetwo3d.co.uk/wp-content/uploads/2021/04/LDO-42STH40-1684ACVRN-RevA-technical-datasheet.pdf',
  'document_rev': 'Rev A, 8/10/20',
  'local_file': '~/collab/motor-datasheets/intl/LDO_LDO-42STH40-1684AC.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Original: Rated Voltage DC 2.8V/Phase; Rated Current DC 1.68A/Phase; Phase Resistance 1.65x(1±20%) Ω; '
           'Phase Inductance 3.6x(1±20%) mH; Detent 20 mN-m REF; Rotor inertia 53 g-cm² REF; Weight 0.28 Kg REF. '
           "VORON SOURCE: the LDO drawing itself states '* For Voron Switchwire X/Y/Z Motor, 3pcs per printer.' "
           "(reseller onetwo3D also: 'for A,B and Z axis of the Voron Switchwire printer'). LDO's own Switchwire kit "
           "BOM (RevC Oct 2023) lists only 'LDO Switchwire Motor Kit' without part numbers. Note the generic "
           'LDO-42STH38-1684 web/info-sheet row (3.2 mH, 3.6 kg.cm, 54 g.cm²) differs from this VRN drawing; the VRN '
           "drawing values are used. No torque curve. PDF obtained from reseller host; drawing is LDO's (LDO title "
           'block). See also '
           '<scratch>/steppers_intl/LDO_company_and_Voron_evidence.txt'},
 {'name': 'cat:trinamic-now-analog-devices:qsh2818-51-07-012',
  'display_name': 'Trinamic (now Analog Devices) QSH2818-51-07-012 (NEMA 11)',
  'company': 'Trinamic (now Analog Devices)',
  'company_hq': "Hamburg, Germany (stated in manual: 'TRINAMIC Motion Control GmbH & Co. KG, Hamburg, Germany'; "
                'product now listed on analog.com)',
  'country_of_manufacture': '',
  'model': 'QSH2818-51-07-012',
  'series': 'QMot QSH2818',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '11',
  'body_length_mm': 51.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 0.67,
  'phase_resistance_ohm': 9.2,
  'phase_inductance_mh': 7.2,
  'holding_torque_nm': 0.12,
  'holding_torque_text': 'Holding Torque (typ.) 12 Ncm / 17.0 oz in',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 18.0,
  'mass_kg': 0.2,
  'rated_voltage_v': 6.2,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to +50',
  'life_note': 'Shaft radial play 0.02 mm, axial play 0.08 mm (450 g load); max radial force 28 N (20 mm from '
               'flange), max axial 10 N',
  'torque_speed_json': '[{"speed_rps": 0.5, "torque_nm": 0.0946, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.0925, "basis": "graph-read"}, {"speed_rps": 8.5, "torque_nm": 0.0946, '
                       '"basis": "graph-read"}, {"speed_rps": 12.5, "torque_nm": 0.065, "basis": "graph-read"}, '
                       '{"speed_rps": 17.5, "torque_nm": 0.048, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 0.0275, "basis": "graph-read"}, {"speed_rps": 40.0, "torque_nm": 0.021, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Manual fig 5.2: 'Testing conditions: VM: 24V 0.67A /Phase Driver, SMD 103'; graph "
                             'labelled FULL STEP; x-axis in pps (converted at 200 full steps/rev).',
  'curve_current_a': 0.67,
  'price_note': '',
  'datasheet_url': 'https://www.trinamic.com/fileadmin/assets/Products/Motors_Documents/QSH2818_manual_Rev1.05.pdf '
                   '(retrieved via web.archive.org snapshot 2021-11-02; analog.com copy timed out)',
  'document_rev': 'QSH2818 Manual V1.05 / 2019-DEC-11',
  'local_file': '~/collab/motor-datasheets/intl/Trinamic_QSH2818.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Rated Phase Current is I_RMS_RATED 0.67 A; Phase Resistance at 20°C 9.2 Ω; Phase Inductance (typ.) 7.2 '
           "mH; Rotor Inertia 18 g cm2; Detent Torque row blank; Max applicable voltage 'tbd'. Temp rise 'max. 80 "
           "(rated current, 2phase on)'. Observation only: values coincide with LDO-28STH51-0674 web row (9.2 Ω, 7.2 "
           'mH, 18 g·cm²); no origin inferred.'},
 {'name': 'cat:trinamic-now-analog-devices:qsh4218-47-28-040',
  'display_name': 'Trinamic (now Analog Devices) QSH4218-47-28-040 (NEMA 17)',
  'company': 'Trinamic (now Analog Devices)',
  'company_hq': "Hamburg, Germany (stated in manual: 'TRINAMIC Motion Control GmbH & Co. KG, Hamburg, Germany'; "
                'product now listed on analog.com)',
  'country_of_manufacture': '',
  'model': 'QSH4218-47-28-040',
  'series': 'QMot QSH4218',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 47.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 0.5,
  'phase_inductance_mh': 0.6,
  'holding_torque_nm': 0.4,
  'holding_torque_text': "Holding Torque (typ.) 40 Ncm / 56.3 oz in; features list: 'holding torque 0.40Nm'",
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 68.0,
  'mass_kg': 0.35,
  'rated_voltage_v': 1.4,
  'insulation_class': 'B',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '-20 to +50',
  'life_note': 'Max radial force 28 N (20 mm from flange), max axial 10 N',
  'torque_speed_json': '[{"speed_rps": 20.0, "torque_nm": 0.25, "basis": "stated"}, {"speed_rps": 2.5, "torque_nm": '
                       '0.402, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 0.402, "basis": '
                       '"graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.374, "basis": "graph-read"}, {"speed_rps": '
                       '12.5, "torque_nm": 0.343, "basis": "graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.307, '
                       '"basis": "graph-read"}, {"speed_rps": 17.5, "torque_nm": 0.28, "basis": "graph-read"}, '
                       '{"speed_rps": 20.0, "torque_nm": 0.254, "basis": "graph-read"}, {"speed_rps": 25.0, '
                       '"torque_nm": 0.234, "basis": "graph-read"}]',
  'torque_speed_conditions': "Fig 5.4: 'Testing conditions: driver supply voltage: +24V DC, coil current: 2.8A RMS, "
                             "half step operation'; x-axis pps converted at 400 half-steps/rev. Stated point from "
                             "features list: '0.25Nm torque at 1200 RPM with a 24V supply'.",
  'curve_current_a': 2.8,
  'price_note': '',
  'datasheet_url': 'https://www.trinamic.com/fileadmin/assets/Products/Motors_Documents/QSH4218_datasheet_rev1.09_01.pdf '
                   '(via web.archive.org snapshot 2023-04-19; current analog.com rev1.10 could not be downloaded)',
  'document_rev': 'QSH4218 Manual V1.09 / 2020-AUG-14',
  'local_file': '~/collab/motor-datasheets/intl/Trinamic_QSH4218-47-28-040.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Phase Resistance at 20°C '0.5 ± 10%' Ω; Phase Inductance (typ.) '0.6 ± 20%' mH; Rated Phase Current 2.8 "
           'A (RMS per features text). Detent torque given only for the 1 A variants (22/25/28 mNm). No temp-rise '
           'row in this manual. Low-inductance high-speed winding. Older v1.05 (2009) from '
           'farnell.com/datasheets/494593.pdf gives the same table.'},
 {'name': 'cat:trinamic-now-analog-devices:qsh5718-76-28-189',
  'display_name': 'Trinamic (now Analog Devices) QSH5718-76-28-189 (NEMA 23)',
  'company': 'Trinamic (now Analog Devices)',
  'company_hq': "Hamburg, Germany (stated in manual: 'TRINAMIC Motion Control GmbH & Co. KG, Hamburg, Germany'; "
                'product now listed on analog.com)',
  'country_of_manufacture': '',
  'model': 'QSH5718-76-28-189',
  'series': 'QMot QSH5718',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 76.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 1.13,
  'phase_inductance_mh': 3.6,
  'holding_torque_nm': 1.89,
  'holding_torque_text': 'Holding Torque 1.89 Nm',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.066,
  'rotor_inertia_g_cm2': 480.0,
  'mass_kg': 1.0,
  'rated_voltage_v': 3.2,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to +50',
  'life_note': 'Max radial force 75 N (20 mm from front flange), max axial 15 N; max applicable voltage 75 V',
  'torque_speed_json': '[{"speed_rps": 0.25, "torque_nm": 1.8, "basis": "graph-read"}, {"speed_rps": 0.75, '
                       '"torque_nm": 1.74, "basis": "graph-read"}, {"speed_rps": 2.5, "torque_nm": 1.67, "basis": '
                       '"graph-read"}, {"speed_rps": 5.0, "torque_nm": 1.19, "basis": "graph-read"}, {"speed_rps": '
                       '7.5, "torque_nm": 0.82, "basis": "graph-read"}, {"speed_rps": 12.5, "torque_nm": 0.42, '
                       '"basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.28, "basis": "graph-read"}]',
  'torque_speed_conditions': "Fig 5.4: 'VM: 30V, 2,8A/Phase', graph labelled 'Half step'; log x-axis in pps "
                             'converted at 400 half-steps/rev.',
  'curve_current_a': 2.8,
  'price_note': '',
  'datasheet_url': 'https://www.trinamic.com/fileadmin/assets/Products/Motors_Documents/QSH5718_Manual_Rev2.4.pdf '
                   '(via web.archive.org snapshot 2023-06-30; analog.com rev2.60 exists but could not be downloaded)',
  'document_rev': 'QSH5718 Manual V2.4 / 2019-DEC-11',
  'local_file': '~/collab/motor-datasheets/intl/Trinamic_QSH5718.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Rated Phase Current IRMS RATED 2.8 A; Phase Resistance at 20°C 1.13 Ω; Phase Inductance (typ.) 3.6 mH; '
           "Temp rise '+80 max (rated current, 2 phase on)'. Observation only: table values coincide with "
           'LDO-57STH76-2804 row (1.13 Ω, 3.6 mH, 480 g·cm², 1.00 kg); no origin inferred.'},
 {'name': 'cat:trinamic-now-analog-devices:qsh8618-80-55-460',
  'display_name': 'Trinamic (now Analog Devices) QSH8618-80-55-460 (NEMA 34)',
  'company': 'Trinamic (now Analog Devices)',
  'company_hq': "Hamburg, Germany (stated in manual: 'TRINAMIC Motion Control GmbH & Co. KG, Hamburg, Germany'; "
                'product now listed on analog.com)',
  'country_of_manufacture': '',
  'model': 'QSH8618-80-55-460',
  'series': 'QMot QSH8618',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '34',
  'body_length_mm': 80.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 5.5,
  'phase_resistance_ohm': 0.42,
  'phase_inductance_mh': 3.5,
  'holding_torque_nm': 4.6,
  'holding_torque_text': 'Holding Torque (typ.) 4.6 Nm',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.117,
  'rotor_inertia_g_cm2': 1400.0,
  'mass_kg': 2.3,
  'rated_voltage_v': 2.3,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to +50',
  'life_note': 'Shaft radial play 0.02 mm, axial 0.08 mm (450 g load); max radial force 220 N (20 mm from flange), '
               'max axial 60 N; max applicable voltage 140 V',
  'torque_speed_json': '[{"speed_rps": 0.5, "torque_nm": 3.29, "basis": "graph-read"}, {"speed_rps": 1.0, '
                       '"torque_nm": 3.08, "basis": "graph-read"}, {"speed_rps": 2.5, "torque_nm": 2.95, "basis": '
                       '"graph-read"}, {"speed_rps": 5.0, "torque_nm": 2.67, "basis": "graph-read"}, {"speed_rps": '
                       '7.5, "torque_nm": 1.95, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.94, '
                       '"basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.46, "basis": "graph-read"}, '
                       '{"speed_rps": 30.0, "torque_nm": 0.24, "basis": "graph-read"}]',
  'torque_speed_conditions': "Fig 6.2: 'Testing conditions: 48V; 5.5A RMS coil current, full step operation'; log "
                             'x-axis pps converted at 200 full steps/rev.',
  'curve_current_a': 5.5,
  'price_note': '',
  'datasheet_url': 'https://www.trinamic.com/fileadmin/assets/Products/Motors_Documents/QSH8618_manual_Rev1.07.pdf '
                   '(via web.archive.org snapshot 2023-06-20)',
  'document_rev': 'QSH8618 Manual V1.07 / 2019-DEC-11',
  'local_file': '~/collab/motor-datasheets/intl/Trinamic_QSH8618.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Rated Phase Current (nominal) 5.5 A; Phase Resistance at 20°C 0.42 Ω; Phase Inductance (typ.) 3.5 mH; '
           "Temp rise 'max. 80 (rated current, 2 phase on)'. The manual's feature text calls these 'four phase "
           "hybrid stepper motors' although the table is a 2-phase 4-wire bipolar motor; phases recorded as 2 from "
           'the 4-lead bipolar wiring. Curve 1500 pps point is on the steep part of the curve (less certain, ±0.1 '
           'N·m).'},
 {'name': 'cat:oriental-motor:pkp213d05a',
  'display_name': 'Oriental Motor PKP213D05A (NEMA 8)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices)',
  'country_of_manufacture': '',
  'model': 'PKP213D05A',
  'series': 'PKP series 2-phase standard type',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '8',
  'body_length_mm': 30.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead wires',
  'rated_current_a': 0.5,
  'phase_resistance_ohm': 8.5,
  'phase_inductance_mh': 4.1,
  'holding_torque_nm': 0.02,
  'holding_torque_text': 'Maximum Holding Torque 0.02 (2.8) N·m (oz-in)',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 1.6,
  'mass_kg': 0.05,
  'rated_voltage_v': 4.25,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 8.3333, "torque_nm": 0.023, "basis": "graph-read"}, {"speed_rps": 16.6667, '
                       '"torque_nm": 0.0227, "basis": "graph-read"}, {"speed_rps": 25.0, "torque_nm": 0.022, '
                       '"basis": "graph-read"}, {"speed_rps": 33.3333, "torque_nm": 0.0181, "basis": "graph-read"}, '
                       '{"speed_rps": 50.0, "torque_nm": 0.0135, "basis": "graph-read"}, {"speed_rps": 66.6667, '
                       '"torque_nm": 0.01, "basis": "graph-read"}, {"speed_rps": 83.3333, "torque_nm": 0.0073, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "'Driver: CVD205BR-K Power Supply Voltage: 24 VDC Current: 0.5 A/Phase'",
  'curve_current_a': 0.5,
  'price_note': 'US$65.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020",
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Catalogue page 16. Rotor inertia original '1.6×10-7 (0.0088 oz-in2)' kg·m² (1e-7 kg·m² = 1 g·cm²). "
           'Catalogue p.64: thermal class 130 (B); winding temperature rise 80 °C max (Oriental Motor internal '
           "measurement conditions); ambient -10 to +50 °C non-freezing. Catalogue 'How to read specifications': "
           "'Maximum holding torque ... the motor has when power is supplied (at rated current) but the motor is not "
           "rotating.' Number of phases energized not stated. Curves are labelled 'Reference Values' and 'Pullout "
           "Torque'; microstep setting not stated. Detent torque not given. Read pull-out torque (~0.023 N·m) "
           'exceeds the stated max holding torque (0.02 N·m) at low speed, as printed.'},
 {'name': 'cat:oriental-motor:pkp235d23a',
  'display_name': 'Oriental Motor PKP235D23A (NEMA 14)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices)',
  'country_of_manufacture': '',
  'model': 'PKP235D23A',
  'series': 'PKP series 2-phase standard type',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '14',
  'body_length_mm': 52.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead wires',
  'rated_current_a': 2.3,
  'phase_resistance_ohm': 0.97,
  'phase_inductance_mh': 1.2,
  'holding_torque_nm': 0.37,
  'holding_torque_text': 'Maximum Holding Torque 0.37 (52) N·m (oz-in)',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 50.0,
  'mass_kg': 0.285,
  'rated_voltage_v': 2.23,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 3.3333, "torque_nm": 0.389, "basis": "graph-read"}, {"speed_rps": 8.3333, '
                       '"torque_nm": 0.373, "basis": "graph-read"}, {"speed_rps": 11.6667, "torque_nm": 0.337, '
                       '"basis": "graph-read"}, {"speed_rps": 16.6667, "torque_nm": 0.258, "basis": "graph-read"}, '
                       '{"speed_rps": 25.0, "torque_nm": 0.198, "basis": "graph-read"}, {"speed_rps": 33.3333, '
                       '"torque_nm": 0.152, "basis": "graph-read"}, {"speed_rps": 50.0, "torque_nm": 0.087, "basis": '
                       '"graph-read"}]',
  'torque_speed_conditions': "'Driver: CVD223BR-K Power Supply Voltage: 24 VDC Current: 2.3 A/Phase'",
  'curve_current_a': 2.3,
  'price_note': 'US$55.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020",
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Catalogue page 21. Rotor inertia original '50×10-7 (0.27 oz-in2)' kg·m² (1e-7 kg·m² = 1 g·cm²). "
           'Catalogue p.64: thermal class 130 (B); winding temperature rise 80 °C max (Oriental Motor internal '
           "measurement conditions); ambient -10 to +50 °C non-freezing. Catalogue 'How to read specifications': "
           "'Maximum holding torque ... the motor has when power is supplied (at rated current) but the motor is not "
           "rotating.' Number of phases energized not stated. Curves are labelled 'Reference Values' and 'Pullout "
           "Torque'; microstep setting not stated. Detent torque not given. "},
 {'name': 'cat:oriental-motor:pkp246d23a2',
  'display_name': 'Oriental Motor PKP246D23A2 (NEMA 17)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices)',
  'country_of_manufacture': '',
  'model': 'PKP246D23A2',
  'series': 'PKP series 2-phase standard type',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 59.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead wires',
  'rated_current_a': 2.3,
  'phase_resistance_ohm': 1.4,
  'phase_inductance_mh': 3.3,
  'holding_torque_nm': 0.99,
  'holding_torque_text': 'Maximum Holding Torque 0.99 (140) N·m (oz-in)',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 110.0,
  'mass_kg': 0.5,
  'rated_voltage_v': 3.2,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 1.6667, "torque_nm": 0.85, "basis": "graph-read"}, {"speed_rps": 3.3333, '
                       '"torque_nm": 0.88, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 0.78, "basis": '
                       '"graph-read"}, {"speed_rps": 6.6667, "torque_nm": 0.56, "basis": "graph-read"}, '
                       '{"speed_rps": 10.0, "torque_nm": 0.41, "basis": "graph-read"}, {"speed_rps": 15.0, '
                       '"torque_nm": 0.29, "basis": "graph-read"}, {"speed_rps": 20.0, "torque_nm": 0.22, "basis": '
                       '"graph-read"}, {"speed_rps": 25.0, "torque_nm": 0.16, "basis": "graph-read"}]',
  'torque_speed_conditions': "'Driver: CVD223FBR-K Power Supply Voltage: 24 VDC Current: 2.3 A/Phase'",
  'curve_current_a': 2.3,
  'price_note': 'US$56.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020",
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Catalogue page 26. Rotor inertia original '110×10-7 (0.6 oz-in2)' kg·m² (1e-7 kg·m² = 1 g·cm²). "
           'Catalogue p.64: thermal class 130 (B); winding temperature rise 80 °C max (Oriental Motor internal '
           "measurement conditions); ambient -10 to +50 °C non-freezing. Catalogue 'How to read specifications': "
           "'Maximum holding torque ... the motor has when power is supplied (at rated current) but the motor is not "
           "rotating.' Number of phases energized not stated. Curves are labelled 'Reference Values' and 'Pullout "
           "Torque'; microstep setting not stated. Detent torque not given. "},
 {'name': 'cat:oriental-motor:pkp268d28a2',
  'display_name': 'Oriental Motor PKP268D28A2 (NEMA 23)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices)',
  'country_of_manufacture': '',
  'model': 'PKP268D28A2',
  'series': 'PKP series 2-phase standard type',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 76.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead wires',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 1.2,
  'phase_inductance_mh': 4.6,
  'holding_torque_nm': 2.5,
  'holding_torque_text': 'Maximum Holding Torque 2.5 (350) N·m (oz-in)',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 500.0,
  'mass_kg': 1.1,
  'rated_voltage_v': 3.4,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.8333, "torque_nm": 2.39, "basis": "graph-read"}, {"speed_rps": 1.6667, '
                       '"torque_nm": 2.25, "basis": "graph-read"}, {"speed_rps": 2.5, "torque_nm": 2.19, "basis": '
                       '"graph-read"}, {"speed_rps": 3.3333, "torque_nm": 1.81, "basis": "graph-read"}, '
                       '{"speed_rps": 5.0, "torque_nm": 1.28, "basis": "graph-read"}, {"speed_rps": 6.6667, '
                       '"torque_nm": 0.99, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.67, "basis": '
                       '"graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.43, "basis": "graph-read"}]',
  'torque_speed_conditions': "'Driver: CVD228BR-K Power Supply Voltage: 24 VDC Current: 2.8 A/Ph'",
  'curve_current_a': 2.8,
  'price_note': 'US$76.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020",
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Catalogue page 33. Rotor inertia original '500×10-7 (2.7 oz-in2)' kg·m² (1e-7 kg·m² = 1 g·cm²). "
           'Catalogue p.64: thermal class 130 (B); winding temperature rise 80 °C max (Oriental Motor internal '
           "measurement conditions); ambient -10 to +50 °C non-freezing. Catalogue 'How to read specifications': "
           "'Maximum holding torque ... the motor has when power is supplied (at rated current) but the motor is not "
           "rotating.' Number of phases energized not stated. Curves are labelled 'Reference Values' and 'Pullout "
           "Torque'; microstep setting not stated. Detent torque not given. Frame 56.4 mm."},
 {'name': 'cat:oriental-motor:pkp299d45aa',
  'display_name': 'Oriental Motor PKP299D45AA (NEMA 34)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices)',
  'country_of_manufacture': '',
  'model': 'PKP299D45AA',
  'series': 'PKP series 2-phase standard type',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '34',
  'body_length_mm': 96.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead wires',
  'rated_current_a': 4.5,
  'phase_resistance_ohm': 0.6,
  'phase_inductance_mh': 5.4,
  'holding_torque_nm': 6.4,
  'holding_torque_text': 'Maximum Holding Torque 6.4 (56) — header says N·m (oz-in) but 56 matches lb-in',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 2200.0,
  'mass_kg': 2.9,
  'rated_voltage_v': 2.7,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.3333, "torque_nm": 5.74, "basis": "graph-read"}, {"speed_rps": 0.8333, '
                       '"torque_nm": 5.31, "basis": "graph-read"}, {"speed_rps": 1.6667, "torque_nm": 4.21, "basis": '
                       '"graph-read"}, {"speed_rps": 2.5, "torque_nm": 2.98, "basis": "graph-read"}, {"speed_rps": '
                       '3.3333, "torque_nm": 2.21, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 1.44, '
                       '"basis": "graph-read"}, {"speed_rps": 6.6667, "torque_nm": 1.07, "basis": "graph-read"}, '
                       '{"speed_rps": 8.3333, "torque_nm": 0.75, "basis": "graph-read"}]',
  'torque_speed_conditions': "'Driver: CVD245BR-K Power Supply Voltage: 24 VDC Current: 4.5 A/Phase'",
  'curve_current_a': 4.5,
  'price_note': 'US$165.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020",
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Catalogue page 39. Rotor inertia original '2200×10-7 (12 oz-in2)' kg·m² (1e-7 kg·m² = 1 g·cm²). "
           'Catalogue p.64: thermal class 130 (B); winding temperature rise 80 °C max (Oriental Motor internal '
           "measurement conditions); ambient -10 to +50 °C non-freezing. Catalogue 'How to read specifications': "
           "'Maximum holding torque ... the motor has when power is supplied (at rated current) but the motor is not "
           "rotating.' Number of phases energized not stated. Curves are labelled 'Reference Values' and 'Pullout "
           "Torque'; microstep setting not stated. Detent torque not given. Frame 85 mm."},
 {'name': 'cat:nanotec:st2018l0804-a',
  'display_name': 'Nanotec ST2018L0804-A (NEMA 8)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST2018L0804-A',
  'series': 'ST2018',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '8',
  'body_length_mm': 48.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 0.8,
  'phase_resistance_ohm': 6.0,
  'phase_inductance_mh': 2.2,
  'holding_torque_nm': 0.036,
  'holding_torque_text': 'Holding Torque 0.036 Nm',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 4.3,
  'mass_kg': 0.09,
  'rated_voltage_v': 4.8,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.1667, "torque_nm": 0.03, "basis": "stated"}, {"speed_rps": 0.8333, '
                       '"torque_nm": 0.03, "basis": "stated"}, {"speed_rps": 1.6667, "torque_nm": 0.03, "basis": '
                       '"stated"}, {"speed_rps": 3.3333, "torque_nm": 0.03, "basis": "stated"}, {"speed_rps": '
                       '6.6667, "torque_nm": 0.03, "basis": "stated"}, {"speed_rps": 10.0, "torque_nm": 0.03, '
                       '"basis": "stated"}, {"speed_rps": 13.3333, "torque_nm": 0.03, "basis": "stated"}, '
                       '{"speed_rps": 16.6667, "torque_nm": 0.029, "basis": "stated"}, {"speed_rps": 20.8333, '
                       '"torque_nm": 0.028, "basis": "stated"}, {"speed_rps": 25.0, "torque_nm": 0.026, "basis": '
                       '"stated"}, {"speed_rps": 29.1667, "torque_nm": 0.022, "basis": "stated"}, {"speed_rps": '
                       '33.3333, "torque_nm": 0.018, "basis": "stated"}, {"speed_rps": 41.6667, "torque_nm": 0.015, '
                       '"basis": "stated"}, {"speed_rps": 50.0, "torque_nm": 0.013, "basis": "stated"}, '
                       '{"speed_rps": 58.3333, "torque_nm": 0.006, "basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '0.8A 24V' (numeric data published in page "
                             'as window.curveData; x in rpm, converted to rev/s; power column confirms rpm). '
                             'Driver/microstep not stated.',
  'curve_current_a': 0.8,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST2018/ST2018L0804-A.pdf',
  'document_rev': 'Rev 08, 15.12.2023',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST2018L0804-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Rotor inertia original '0.43 x10^-6 kg m²'. Temp rise 'MAX.80°C (motor standstill; for 2 phase "
           "energized)'. Curve data saved in "
           '<scratch>/steppers_intl/Nanotec_ST2018L0804-A_productpage.txt. '
           "Resistance 6.0 Ω ±15% @25°C; inductance 2.2 mH ±20% @1 kHz; length '48 max.'; weight 0.09 kg ±10%. "
           'Detent not given.'},
 {'name': 'cat:nanotec:st2818l1404-a',
  'display_name': 'Nanotec ST2818L1404-A (NEMA 11)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST2818L1404-A',
  'series': 'ST2818',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '11',
  'body_length_mm': 50.5,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 1.4,
  'phase_resistance_ohm': 2.3,
  'phase_inductance_mh': 1.8,
  'holding_torque_nm': 0.117,
  'holding_torque_text': 'Holding Torque 0.117 Nm',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 18.0,
  'mass_kg': 0.25,
  'rated_voltage_v': 3.22,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.0167, "torque_nm": 0.124, "basis": "stated"}, {"speed_rps": 0.1667, '
                       '"torque_nm": 0.124, "basis": "stated"}, {"speed_rps": 0.8333, "torque_nm": 0.124, "basis": '
                       '"stated"}, {"speed_rps": 1.6667, "torque_nm": 0.124, "basis": "stated"}, {"speed_rps": '
                       '3.3333, "torque_nm": 0.123, "basis": "stated"}, {"speed_rps": 7.5, "torque_nm": 0.122, '
                       '"basis": "stated"}, {"speed_rps": 10.0, "torque_nm": 0.121, "basis": "stated"}, '
                       '{"speed_rps": 13.3333, "torque_nm": 0.119, "basis": "stated"}, {"speed_rps": 16.6667, '
                       '"torque_nm": 0.114, "basis": "stated"}, {"speed_rps": 20.8333, "torque_nm": 0.097, "basis": '
                       '"stated"}, {"speed_rps": 25.0, "torque_nm": 0.085, "basis": "stated"}, {"speed_rps": '
                       '29.1667, "torque_nm": 0.075, "basis": "stated"}, {"speed_rps": 33.3333, "torque_nm": 0.067, '
                       '"basis": "stated"}, {"speed_rps": 41.6667, "torque_nm": 0.056, "basis": "stated"}, '
                       '{"speed_rps": 50.0, "torque_nm": 0.047, "basis": "stated"}, {"speed_rps": 58.3333, '
                       '"torque_nm": 0.041, "basis": "stated"}, {"speed_rps": 66.6667, "torque_nm": 0.035, "basis": '
                       '"stated"}, {"speed_rps": 83.3333, "torque_nm": 0.027, "basis": "stated"}, {"speed_rps": '
                       '100.0, "torque_nm": 0.022, "basis": "stated"}, {"speed_rps": 116.6667, "torque_nm": 0.018, '
                       '"basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '1.4A 24V' (numeric data published in page "
                             'as window.curveData; x in rpm, converted to rev/s; power column confirms rpm). '
                             'Driver/microstep not stated.',
  'curve_current_a': 1.4,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST2818/L/ST2818L1404-A.pdf',
  'document_rev': 'Rev 05, 06.12.2023',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST2818L1404-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Rotor inertia original '1.8 x10^-6 kg m²'. Temp rise 'MAX.80°C (motor standstill; for 2 phase "
           "energized)'. Curve data saved in "
           '<scratch>/steppers_intl/Nanotec_ST2818L1404-A_productpage.txt. '
           'Resistance 2.3 Ω ±15% @25°C; inductance 1.8 mH ±20% @1 kHz; length 50.5±1; weight 0.25 kg ±10%. Detent '
           'not given.'},
 {'name': 'cat:nanotec:st4118l1804-a',
  'display_name': 'Nanotec ST4118L1804-A (NEMA 17)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST4118L1804-A',
  'series': 'ST4118',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 48.5,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 wire',
  'rated_current_a': 1.8,
  'phase_resistance_ohm': 1.75,
  'phase_inductance_mh': 3.3,
  'holding_torque_nm': 0.5,
  'holding_torque_text': 'HOLDING TORQUE (Nm) [lb-in] 0.5 [4.425]',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.022,
  'rotor_inertia_g_cm2': 82.7,
  'mass_kg': 0.34,
  'rated_voltage_v': 3.15,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.625, "torque_nm": 0.504, "basis": "stated"}, {"speed_rps": 1.25, '
                       '"torque_nm": 0.4999, "basis": "stated"}, {"speed_rps": 3.75, "torque_nm": 0.5002, "basis": '
                       '"stated"}, {"speed_rps": 6.25, "torque_nm": 0.458, "basis": "stated"}, {"speed_rps": 9.375, '
                       '"torque_nm": 0.327, "basis": "stated"}, {"speed_rps": 12.5, "torque_nm": 0.2674, "basis": '
                       '"stated"}, {"speed_rps": 15.625, "torque_nm": 0.222, "basis": "stated"}, {"speed_rps": '
                       '18.75, "torque_nm": 0.1957, "basis": "stated"}, {"speed_rps": 21.875, "torque_nm": 0.1727, '
                       '"basis": "stated"}, {"speed_rps": 25.0, "torque_nm": 0.156, "basis": "stated"}, '
                       '{"speed_rps": 31.25, "torque_nm": 0.1341, "basis": "stated"}, {"speed_rps": 37.5, '
                       '"torque_nm": 0.1255, "basis": "stated"}, {"speed_rps": 43.75, "torque_nm": 0.1101, "basis": '
                       '"stated"}, {"speed_rps": 50.0, "torque_nm": 0.107, "basis": "stated"}, {"speed_rps": 56.25, '
                       '"torque_nm": 0.1024, "basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '1.8A 24V' (numeric data published in page "
                             'as window.curveData; x in rpm, converted to rev/s; power column confirms rpm). '
                             'Driver/microstep not stated.',
  'curve_current_a': 1.8,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST4118/L/ST4118L1804-A.pdf',
  'document_rev': 'Rev 5, 01.06.16',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST4118L1804-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Rotor inertia original '8.27x10^-6 kg-m² [2.8x10^-2 lb-in²] (product page says 82 gcm²)'. Temp rise "
           "'MAX.80°C (motor standstill; for 2 phase energized)'. Curve data saved in "
           '<scratch>/steppers_intl/Nanotec_ST4118L1804-A_productpage.txt. '
           'RESISTANCE/PHASE 1.75±15% Ω @25°C; INDUCTANCE 3.3±20% mH @1kHz; DETENT 2.2x10^-2 Nm [0.1946 lb-in]; '
           'length 48.5±1; ambient -10~50°C; temp rise max 80°C at standstill, 2 phases energized.'},
 {'name': 'cat:nanotec:st5918l3008-a',
  'display_name': 'Nanotec ST5918L3008-A (NEMA 23)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST5918L3008-A',
  'series': 'ST5918',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '23',
  'body_length_mm': 76.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (8-lead motor)',
  'rated_current_a': 4.2,
  'phase_resistance_ohm': 0.58,
  'phase_inductance_mh': 1.9,
  'holding_torque_nm': 1.87,
  'holding_torque_text': 'Holding Torque 1.87 Nm (parallel; series also 1.87 Nm, unipolar 1.32 Nm)',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 480.0,
  'mass_kg': 1.0,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.625, "torque_nm": 1.6735, "basis": "stated"}, {"speed_rps": 1.25, '
                       '"torque_nm": 1.6428, "basis": "stated"}, {"speed_rps": 3.75, "torque_nm": 1.5943, "basis": '
                       '"stated"}, {"speed_rps": 6.25, "torque_nm": 1.157, "basis": "stated"}, {"speed_rps": 9.375, '
                       '"torque_nm": 0.847, "basis": "stated"}, {"speed_rps": 12.5, "torque_nm": 0.631, "basis": '
                       '"stated"}, {"speed_rps": 15.625, "torque_nm": 0.5284, "basis": "stated"}, {"speed_rps": '
                       '18.75, "torque_nm": 0.4385, "basis": "stated"}, {"speed_rps": 21.875, "torque_nm": 0.381, '
                       '"basis": "stated"}, {"speed_rps": 25.0, "torque_nm": 0.3342, "basis": "stated"}, '
                       '{"speed_rps": 31.25, "torque_nm": 0.2591, "basis": "stated"}, {"speed_rps": 37.5, '
                       '"torque_nm": 0.2264, "basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '4.2A 24V parallel' (numeric data published "
                             'in page as window.curveData; x in rpm, converted to rev/s; power column confirms rpm). '
                             'Driver/microstep not stated.',
  'curve_current_a': 4.2,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST5918/L/ST5918L3008-A.pdf',
  'document_rev': 'Rev 06, 02.06.2022',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST5918L3008-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Rotor inertia original '48 x10^-6 kg m²'. Temp rise 'MAX.80°C (motor standstill; for 2 phase "
           "energized)'. Curve data saved in "
           '<scratch>/steppers_intl/Nanotec_ST5918L3008-A_productpage.txt. '
           'Datasheet columns: unipolar 3.0 A/1.15 Ω/1.9 mH/1.32 Nm/3.45 V; series 2.1 A/2.3 Ω/7.6 mH/1.87 Nm; '
           'parallel 4.2 A/0.58 Ω/1.9 mH/1.87 Nm. Voltage given only for unipolar (3.45 V DC), so rated_voltage null '
           "for parallel. Product page summary shows 3 A / 1 Ω / 1.9 mH (unipolar-ish summary). Weight '~1.0 kg'. "
           'Detent not given.'},
 {'name': 'cat:nanotec:st8918l4508-a',
  'display_name': 'Nanotec ST8918L4508-A (NEMA 34)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST8918L4508-A',
  'series': 'ST8918',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '34',
  'body_length_mm': 126.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (8-lead motor)',
  'rated_current_a': 6.36,
  'phase_resistance_ohm': 0.55,
  'phase_inductance_mh': 6.3,
  'holding_torque_nm': 9.33,
  'holding_torque_text': 'HOLDING TORQUE (Nm) [lb-in] 9.33 [82.57] (bipolar parallel; series 9.33; unipolar 6.6)',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.2,
  'rotor_inertia_g_cm2': 3000.0,
  'mass_kg': 3.95,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.625, "torque_nm": 8.8421, "basis": "stated"}, {"speed_rps": 1.25, '
                       '"torque_nm": 6.3, "basis": "stated"}, {"speed_rps": 3.75, "torque_nm": 2.7, "basis": '
                       '"stated"}, {"speed_rps": 6.25, "torque_nm": 1.7, "basis": "stated"}, {"speed_rps": 9.375, '
                       '"torque_nm": 1.15, "basis": "stated"}, {"speed_rps": 12.5, "torque_nm": 0.76, "basis": '
                       '"stated"}, {"speed_rps": 15.625, "torque_nm": 0.55, "basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '6.37A 24V parallel' (numeric data "
                             'published in page as window.curveData; x in rpm, converted to rev/s; power column '
                             'confirms rpm). Driver/microstep not stated.',
  'curve_current_a': 6.37,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST8918/ST8918L4508-A.pdf',
  'document_rev': 'Rev 2, 03.03.15',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST8918L4508-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': "Rotor inertia original '3.0x10^-4 kg-m² [1.025 lb-in²]'. Temp rise 'MAX.80°C (motor standstill; for 2 "
           "phase energized)'. Curve data saved in "
           '<scratch>/steppers_intl/Nanotec_ST8918L4508-A_productpage.txt. '
           'Datasheet columns: unipolar/bipolar-1-winding 4.5 A/1.1 Ω/6.3 mH/6.6 Nm/4.95 V; bipolar serial 3.18 '
           'A/2.2 Ω/25.2 mH/9.33 Nm; parallel 6.36 A/0.55 Ω/6.3 mH/9.33 Nm. Voltage only stated for unipolar column. '
           'Curve row on web page says 6.37 A. Ambient -20~50°C on this drawing (overrides series default).'},
 {'name': 'cat:moons:ms17hd6p4200',
  'display_name': "MOONS' MS17HD6P4200 (NEMA 17)",
  'company': "MOONS'",
  'company_hq': "Shanghai, China (catalogue back page: 'MOONS' Headquarters, 168 Mingjia Road, Minhang District, "
                "Shanghai 201107, P.R.China')",
  'country_of_manufacture': '',
  'model': 'MS17HD6P4200',
  'series': 'MS17HD (M/P series, size 17)',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '17',
  'body_length_mm': 48.3,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 lead',
  'rated_current_a': 2.0,
  'phase_resistance_ohm': 1.3,
  'phase_inductance_mh': 2.9,
  'holding_torque_nm': 0.63,
  'holding_torque_text': 'Holding Torque Nm Typ. 0.63 / oz-in 89',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.025,
  'rotor_inertia_g_cm2': 82.0,
  'mass_kg': 0.36,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B, 130°C',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '-20 to +40 (operating temp.)',
  'life_note': 'Shaft load (20,000 hours at 1000 RPM): axial 25 N push / 65 N pull, radial 29 N at flat center; IP40',
  'torque_speed_json': '[{"speed_rps": 2.5, "torque_nm": 0.473, "basis": "graph-read"}, {"speed_rps": 5.0, '
                       '"torque_nm": 0.454, "basis": "graph-read"}, {"speed_rps": 10.0, "torque_nm": 0.317, "basis": '
                       '"graph-read"}, {"speed_rps": 15.0, "torque_nm": 0.227, "basis": "graph-read"}, {"speed_rps": '
                       '20.0, "torque_nm": 0.176, "basis": "graph-read"}, {"speed_rps": 25.0, "torque_nm": 0.139, '
                       '"basis": "graph-read"}, {"speed_rps": 30.0, "torque_nm": 0.116, "basis": "graph-read"}]',
  'torque_speed_conditions': "Catalogue 'Dynamic Torque Curves' MS17HD6P4200, 'Bipolar Drive', trace '24 Vdc, 2 A "
                             "rms' (other traces: 48 Vdc 1.7 A rms, 36 Vdc 2 A rms, 12 Vdc 2 A rms); driver model "
                             'and microstep not stated.',
  'curve_current_a': 2.0,
  'price_note': '',
  'datasheet_url': "https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf (MOONS' catalogue "
                   're-hosted by LulzBot)',
  'document_rev': 'No revision printed; PDF creation date 2013-07-13 (metadata)',
  'local_file': '~/collab/motor-datasheets/intl/MOONS_MS17HD6P4200.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-intl-survey-2026-12-07',
  'notes': 'Catalogue table: Rated Current Amps 2; Holding Torque Nm Typ 0.63 (89 oz-in); Winding Ohms ±10% @20°C '
           '1.3; mH Typ 2.9; Detent 25 mNm (3.5 oz-in); Rotor inertia 82 g cm2 (0.45 oz-in2); weight 0.36 kg (0.79 '
           'lb); length 48.3 mm (1.9 in) 2-stack. Marked preferred model. Rated voltage not given. Catalogue says '
           "MOONS' was founded 1994."}]


#: arc mcd, second survey (Dustin 2026-12-08: "go ahead with both, I want to account for all sizes"): motors for the
#: frames the first survey lacked: NEMA 6 (Lin 206), NEMA 24 (Nanotec, Oriental, Anaheim), NEMA 42 (Nanotec, Anaheim)
#: and a Size-16 MOONS motor whose casing is ROUND (not the NEMA 16 square face). NEMA 52: no catalogue product with a
#: public datasheet from an acceptable source (only reseller listings). Same rules: the datasheet's values, -1 = not
#: stated; Lin 206's curve is product-page data with no speed unit (taken as rpm: the page's curve tool says rpm).
CATALOG_FRAMES_2026_12_08 = [{'name': 'cat:nanotec:st6018m3008-a',
  'display_name': 'Nanotec ST6018M3008-A (NEMA 24)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST6018M3008-A',
  'series': 'ST6018',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '24',
  'body_length_mm': 56.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar parallel (8-lead motor)',
  'rated_current_a': 4.24,
  'phase_resistance_ohm': 0.4,
  'phase_inductance_mh': 1.38,
  'holding_torque_nm': 1.66,
  'holding_torque_text': 'HOLDING TORQUE (Nm) [lb-in]: unipolar 1.17 [10.35]; bipolar serial 1.66 [14.65]; bipolar '
                         'parallel 1.66 [14.65]',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.035,
  'rotor_inertia_g_cm2': 400.0,
  'mass_kg': 0.77,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.375, "torque_nm": 1.371, "basis": "stated"}, {"speed_rps": 1.25, '
                       '"torque_nm": 1.4274, "basis": "stated"}, {"speed_rps": 3.75, "torque_nm": 1.3933, "basis": '
                       '"stated"}, {"speed_rps": 6.25, "torque_nm": 1.27, "basis": "stated"}, {"speed_rps": 9.375, '
                       '"torque_nm": 0.996, "basis": "stated"}, {"speed_rps": 12.5, "torque_nm": 0.738, "basis": '
                       '"stated"}, {"speed_rps": 15.625, "torque_nm": 0.579, "basis": "stated"}, {"speed_rps": '
                       '18.75, "torque_nm": 0.4513, "basis": "stated"}, {"speed_rps": 21.875, "torque_nm": 0.4043, '
                       '"basis": "stated"}, {"speed_rps": 25.0, "torque_nm": 0.3681, "basis": "stated"}, '
                       '{"speed_rps": 31.25, "torque_nm": 0.3082, "basis": "stated"}, {"speed_rps": 37.5, '
                       '"torque_nm": 0.2236, "basis": "stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '4.2A 24V parallel' (numeric data published "
                             'in page as window.curveData; x in rpm, converted to rev/s). Driver/microstep not '
                             'stated. Other rows on page: 4.2A 48V parallel, 2.1A 24V series, 2.1A 48V series.',
  'curve_current_a': 4.2,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST6018/M/ST6018M3008-A.pdf',
  'document_rev': "Drawing ST6018M3008-A rev 2 'change tol. cable/rework draw' 09.03.16 (rev 1 LENGTH+UL NO. "
                  '06.08.09)',
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST6018M3008-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': 'Nanotec labels the 60 mm ST6018 family NEMA 24 (60 mm flange, NEMA 23 bolt pattern 47.14 mm / pilot 38.1 '
           'mm). Datasheet columns: unipolar 2.4 V/3.0 A/0.8 Ω/1.38 mH/1.17 Nm; bipolar serial 2.12 A/1.6 Ω/5.52 '
           'mH/1.66 Nm; parallel 4.24 A/0.4 Ω/1.38 mH/1.66 Nm. Voltage given only for unipolar (2.4 V), so '
           "rated_voltage -1 for parallel. Rotor inertia original '4.0x10^-5 kg-m² [0.154 lb-in²]'. Detent 0.035 Nm "
           "[0.311 lb-in]. Weight 0.77 kg [1.7 lb]. Temp rise 'MAX.80°C (motor standstill; for 2 phase energized)'; "
           'ambient -10~50 °C; insulation class B 130 °C. Resistance ±15% @25 °C, inductance ±20% @1 kHz. Product '
           'page summary shows 3 A / 0.8 Ω / 1.38 mH / 400 g cm² (unipolar column). Curve dump in '
           '~/collab/motor-datasheets/intl/Nanotec_ST6018M3008-A_productpage.txt. Permissible loads: axial 14 N; '
           'radial 163/112/85/63 N at 5/10/15/20 mm.'},
 {'name': 'cat:nanotec:st11018l8004-a',
  'display_name': 'Nanotec ST11018L8004-A (NEMA 42)',
  'company': 'Nanotec',
  'company_hq': "Feldkirchen (near Munich), Germany (product-page footer: 'Nanotec Electronic GmbH, Kapellenstr. 6, "
                "85622 Feldkirchen, Germany')",
  'country_of_manufacture': '',
  'model': 'ST11018L8004-A',
  'series': 'ST11018',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '42',
  'body_length_mm': 201.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 8.0,
  'phase_resistance_ohm': 1.0,
  'phase_inductance_mh': 17.1,
  'holding_torque_nm': 25.0,
  'holding_torque_text': 'HOLDING TORQUE (Nm) [lb-in]: 25 [221.3] (bipolar)',
  'holding_condition': 'not stated',
  'detent_torque_nm': 0.75,
  'rotor_inertia_g_cm2': 16200.0,
  'mass_kg': 11.7,
  'rated_voltage_v': 8.0,
  'insulation_class': 'B',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to 50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.625, "torque_nm": 13.2, "basis": "stated"}, {"speed_rps": 0.9375, '
                       '"torque_nm": 9.4, "basis": "stated"}, {"speed_rps": 1.25, "torque_nm": 6.15, "basis": '
                       '"stated"}, {"speed_rps": 1.875, "torque_nm": 4.8, "basis": "stated"}, {"speed_rps": 2.5, '
                       '"torque_nm": 3.35, "basis": "stated"}, {"speed_rps": 3.75, "torque_nm": 1.95, "basis": '
                       '"stated"}, {"speed_rps": 5.0, "torque_nm": 1.6, "basis": "stated"}, {"speed_rps": 6.25, '
                       '"torque_nm": 1.35, "basis": "stated"}, {"speed_rps": 7.5, "torque_nm": 1.0, "basis": '
                       '"stated"}, {"speed_rps": 8.75, "torque_nm": 0.88, "basis": "stated"}, {"speed_rps": 10.0, '
                       '"torque_nm": 0.65, "basis": "stated"}, {"speed_rps": 12.5, "torque_nm": 0.38, "basis": '
                       '"stated"}]',
  'torque_speed_conditions': "Nanotec product page torque curve data row '8A 24V' (window.curveData; x in rpm, "
                             "converted to rev/s). Driver/microstep not stated. The page also has an '8A 48V' row: "
                             '13.5 Nm at 37.5 and 56.25 rpm, 12 @75, 9.7 @112.5, 7.45 @150, 5.1 @225, 3.85 @300, 2.6 '
                             '@375, 1.6 @600, 1.35 @750, 0.82 Nm @937.5 rpm.',
  'curve_current_a': 8.0,
  'price_note': '',
  'datasheet_url': 'https://www.nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/ST11018/ST11018L8004.pdf',
  'document_rev': "Drawing ST11018L8004 rev 2 'VALUE OF BACK-EMF' 24.06.09 (rev 1 NEW VALUES 19.11.07)",
  'local_file': '~/collab/motor-datasheets/intl/Nanotec_ST11018L8004-A.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': 'Datasheet (shared -A/-B drawing): bipolar 8.0 V DC, 8.0 A/phase, 1.0 Ω ±15% @25 °C, 17.1 mH ±20% @1 kHz, '
           'holding 25 Nm [221.3 lb-in], detent 0.75 Nm [6.64 lb-in], step 1.8° ±5% non-accum, back-EMF 90.0 V at '
           "300 U/min, rotor inertia '1.62x10^-3 kg-m² [5.533 lb-in²]', weight 11.7 kg [25.8 lb]. Temp rise MAX.80°C "
           '(standstill, 2 phases energized); ambient -10~50 °C; insulation class B 130 °C. Permissible loads: axial '
           '80 N; radial 640/425/320/240 N at 5/10/15/20 mm. Keyed 19.05 mm shaft (fitting key GP9-DIN6885). -B '
           'variant adds rear shaft for encoder HEDS6540-C06. Curve dump in '
           '~/collab/motor-datasheets/intl/Nanotec_ST11018L8004-A_productpage.txt.'},
 {'name': 'cat:oriental-motor:pv267-d2.8aa',
  'display_name': 'Oriental Motor PV267-D2.8AA (60 mm, NEMA 24 class)',
  'company': 'Oriental Motor',
  'company_hq': 'Tokyo, Japan (Oriental Motor Co., Ltd., 4-8-1 Higashi Ueno, Taito-ku, Tokyo 110-8536, per '
                'orientalmotor.eu company overview; catalogue itself only lists ORIENTAL MOTOR U.S.A. CORP. sales '
                'offices) - as in existing PKP rows',
  'country_of_manufacture': '',
  'model': 'PV267-D2.8AA',
  'series': 'PKP Series standard type, frame size 60 mm (PV26x)',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '24',
  'body_length_mm': 65.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 1.2,
  'phase_inductance_mh': 3.54,
  'holding_torque_nm': 2.2,
  'holding_torque_text': 'Maximum Holding Torque 2.2 N·m (310 oz-in)',
  'holding_condition': "at rated current, motor not rotating (catalogue definition of 'Maximum holding torque'); "
                       'phases energized not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 570.0,
  'mass_kg': 1.02,
  'rated_voltage_v': 3.4,
  'insulation_class': 'Thermal class 130 (B)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-10 to +50 (non-freezing)',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.5, "torque_nm": 2.182, "basis": "graph-read"}, {"speed_rps": 1.5, '
                       '"torque_nm": 2.061, "basis": "graph-read"}, {"speed_rps": 2.5, "torque_nm": 1.812, "basis": '
                       '"graph-read"}, {"speed_rps": 3.5, "torque_nm": 1.577, "basis": "graph-read"}, {"speed_rps": '
                       '4.5, "torque_nm": 1.221, "basis": "graph-read"}, {"speed_rps": 5.0, "torque_nm": 1.056, '
                       '"basis": "graph-read"}, {"speed_rps": 5.8333, "torque_nm": 0.833, "basis": "graph-read"}, '
                       '{"speed_rps": 7.5, "torque_nm": 0.458, "basis": "graph-read"}, {"speed_rps": 8.8333, '
                       '"torque_nm": 0.286, "basis": "graph-read"}, {"speed_rps": 10.5, "torque_nm": 0.198, "basis": '
                       '"graph-read"}, {"speed_rps": 13.1667, "torque_nm": 0.242, "basis": "graph-read"}, '
                       '{"speed_rps": 16.5, "torque_nm": 0.235, "basis": "graph-read"}]',
  'torque_speed_conditions': "Catalogue p.38 'Speed - Torque Characteristics (Reference Values)' "
                             "PV267-D2.8AA/PV267-D2.8BA: 'Constant Current Driver Power Supply Voltage: 24 VDC "
                             "Current: 2.8 A/Phase', 'With Clean Damper D6CL-8.0F: JL=140x10^-7 kg·m²'. Per the page "
                             'note, clean-damper curves are for a double-shaft motor with the damper fitted. x-axis '
                             'r/min (secondary axis pulse speed kHz at 1.8°/step), converted to rev/s. Pull-out '
                             'curve traced by pixel from a 400 dpi render; dip near 600 r/min is on the printed '
                             'curve.',
  'curve_current_a': 2.8,
  'price_note': 'US$117.00 list price, Oriental Motor USA PKP Series catalogue (published July 2020)',
  'datasheet_url': 'https://www.orientalmotor.com/products/pdfs/2018-2019/549%20PKP%20Series%20Catalog.pdf (same '
                   'catalogue file as the existing PKP rows)',
  'document_rev': "Oriental Motor USA 'Stepper Motors PKP Series' catalogue, published July 2020; page 38 (PV26x "
                  'specs, curves, dimensions), page 64 (general specifications)',
  'local_file': '~/collab/motor-datasheets/intl/OrientalMotor_PKP-series-catalog-2020.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': "Oriental does not print a NEMA number; the frame is 'Frame Size 60 mm (2.36 in.)' with 47.14 mm bolt "
           'pitch and 38.1 mm pilot (the 60 mm / NEMA 23-bolt pattern that Nanotec and Anaheim call NEMA 24). Rotor '
           "inertia original '570x10^-7 (3.1)' kg·m² (oz-in²). Voltage 3.4 VDC, resistance 1.2 Ω/phase, inductance "
           '3.54 mH/phase. L1 65 mm (2.56 in), mass 1.02 kg (2.2 lb). Catalogue also lists PV264 (1.06 N·m), PV266 '
           '(1.75 N·m), PV269 (3.1 N·m) at 2.8 A. Detent not stated. Catalogue note: keep motor case at 100 °C max. '
           'Catalogue p.64 General Specifications (apply to the whole PKP catalogue incl. PV26□): thermal class 130 '
           '(B); winding temperature rise 80 °C max (Oriental internal measurement conditions); ambient -10..+50 °C '
           'non-freezing, humidity 85% max; stop position accuracy ±2 min (±0.034°) for PV26□; radial play 0.025 mm '
           'max at 5 N; axial play 0.075 mm max at 10 N; dielectric 1.0 kVAC (frame 50 mm min.). | FRAME: Oriental '
           'prints "Frame Size 60 mm" only; NEMA 24 is our assignment (60 mm square on the NEMA 23 bolt pattern).'},
 {'name': 'cat:anaheim-automation:24y508s-lw8',
  'display_name': 'Anaheim Automation 24Y508S-LW8 (NEMA 24)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '24Y508S-LW8',
  'series': '24Y high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '24',
  'body_length_mm': 87.88,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series (8 leads)',
  'rated_current_a': 2.8,
  'phase_resistance_ohm': 1.4,
  'phase_inductance_mh': 7.2,
  'holding_torque_nm': 3.0435,
  'holding_torque_text': 'Bipolar Torque 431 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 840.3,
  'mass_kg': 1.402,
  'rated_voltage_v': 3.92,
  'insulation_class': 'Class B (130°C Internal)',
  'max_temp_rise_c': 80.0,
  'ambient_range_c': '-20 to +50',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.4, "torque_nm": 3.8697, "basis": "graph-read"}, {"speed_rps": 2.25, '
                       '"torque_nm": 2.98, "basis": "graph-read"}, {"speed_rps": 3.75, "torque_nm": 1.8996, "basis": '
                       '"graph-read"}, {"speed_rps": 5.25, "torque_nm": 1.4476, "basis": "graph-read"}, '
                       '{"speed_rps": 6.75, "torque_nm": 1.144, "basis": "graph-read"}, {"speed_rps": 8.25, '
                       '"torque_nm": 0.9533, "basis": "graph-read"}, {"speed_rps": 9.75, "torque_nm": 0.8756, '
                       '"basis": "graph-read"}, {"speed_rps": 12.75, "torque_nm": 0.6708, "basis": "graph-read"}, '
                       '{"speed_rps": 15.75, "torque_nm": 0.4943, "basis": "graph-read"}, {"speed_rps": 18.75, '
                       '"torque_nm": 0.4096, "basis": "graph-read"}, {"speed_rps": 23.25, "torque_nm": 0.3178, '
                       '"basis": "graph-read"}, {"speed_rps": 28.25, "torque_nm": 0.226, "basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '24Y508S with MBC10101, 24V, Div 10'; x-axis speed RPS, torque oz-in "
                             '(converted). Driver current setting and connection not printed on the graph. Points '
                             'traced by pixel from the 400x266 web image; peak ~560 oz-in near 0.5 rps with '
                             'resonance dip ~1 rps.',
  'curve_current_a': -1.0,
  'price_note': '$122.00 (qty 1); tier: qty10 $105.41, qty25 $74.75, qty50 $73.68, qty100 $51.23 - '
                'anaheimautomation.com/24y508s-lw8.html, accessed 2026-12-08',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010280_-_24Y_Series_Spec_Sheet.pdf',
  'document_rev': 'L010280 (PDF created 2026-08-31)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_24Y508S-LW8.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': "Spec sheet: 'NEMA 24 Frame Size (Same Mounting and Shaft Dimensions as NEMA 23 Size, but 30%-50% More "
           "Torque than NEMA 23 Motors)'. Table row 24Y508S-LW8: 431 oz-in, series RMS 2.8 A, 3.92 V, 1.4 Ω, 7.2 mH, "
           'rotor inertia 0.0119 oz-in-sec², shaft 0.25 in, 8 leads, Weight 3.09 lb, L 3.46 in (product page agrees: '
           'Weight 3.09 lb, Length 3.46 in). Conversion table: parallel 2A, R/4, L/4; unipolar 1.414A, R/2, L/4. '
           'Step accuracy ±5%; resistance ±10%; inductance ±20%; temp rise 80 °C max (2 phases on); ambient -20..+50 '
           '°C; class B (130 °C internal); max radial 16.9 lb at 0.79 in from flange; max axial 3.4 lbf. Curve image '
           '~/collab/motor-datasheets/us/AnaheimAutomation_24Y508S-LW8_curve.png. Sheet quirk: the 24Y404S-LW8 row '
           'prints inertia 0.0012 (likely 0.0102) - not used here.'},
 {'name': 'cat:anaheim-automation:42n214s-cb8',
  'display_name': 'Anaheim Automation 42N214S-CB8 (NEMA 42)',
  'company': 'Anaheim Automation',
  'company_hq': 'Anaheim, CA, USA (spec sheet footer: 4985 E. Landon Drive, Anaheim, CA 92807)',
  'country_of_manufacture': '',
  'model': '42N214S-CB8',
  'series': '42N high torque',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '42',
  'body_length_mm': 149.86,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar series (8 leads; ratings also given unipolar and parallel)',
  'rated_current_a': 4.9,
  'phase_resistance_ohm': 1.02,
  'phase_inductance_mh': 22.0,
  'holding_torque_nm': 22.209,
  'holding_torque_text': 'Bipolar Torque 3145 oz-in',
  'holding_condition': "not stated (column header 'Bipolar Torque')",
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 10917.0,
  'mass_kg': 8.53,
  'rated_voltage_v': 5.0,
  'insulation_class': 'Class B',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '-20 to +40',
  'life_note': '',
  'torque_speed_json': '[{"speed_rps": 0.5, "torque_nm": 15.1823, "basis": "graph-read"}, {"speed_rps": 1.5, '
                       '"torque_nm": 14.5821, "basis": "graph-read"}, {"speed_rps": 4.5, "torque_nm": 15.6766, '
                       '"basis": "graph-read"}, {"speed_rps": 7.5, "torque_nm": 13.9819, "basis": "graph-read"}, '
                       '{"speed_rps": 9.5, "torque_nm": 11.3409, "basis": "graph-read"}, {"speed_rps": 11.5, '
                       '"torque_nm": 9.173, "basis": "graph-read"}, {"speed_rps": 13.5, "torque_nm": 8.2055, '
                       '"basis": "graph-read"}, {"speed_rps": 16.5, "torque_nm": 7.2734, "basis": "graph-read"}, '
                       '{"speed_rps": 19.5, "torque_nm": 6.2424, "basis": "graph-read"}, {"speed_rps": 25.5, '
                       '"torque_nm": 4.8725, "basis": "graph-read"}, {"speed_rps": 30.5, "torque_nm": 3.9686, '
                       '"basis": "graph-read"}, {"speed_rps": 34.5, "torque_nm": 3.5378, "basis": "graph-read"}]',
  'torque_speed_conditions': "Web page graph '42N214 w/ MLA10641, 120VAC, Parallel'; x-axis SPEED (RPS), torque "
                             'oz-in (converted). Drive current not printed (parallel rating on the spec sheet is 9.9 '
                             'A). Points traced by pixel from the 400x327 web image.',
  'curve_current_a': -1.0,
  'price_note': 'Product page shows "1pc Price: $0.00" (call for quote); lead time typ 120 days - '
                'anaheimautomation.com/42n214s-cb8.html, accessed 2026-12-08',
  'datasheet_url': 'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010434_-_42N_Series_Spec_Sheet.pdf',
  'document_rev': 'L010434 (no revision letter printed)',
  'local_file': '~/collab/motor-datasheets/us/AnaheimAutomation_42N214S-CB8.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': 'Spec sheet row 42N214S-CB8: 3145 oz-in, series 4.9 A, unipolar 7.0 A, parallel 9.9 A, unipolar '
           'inductance 5.5 mH, rotor inertia 0.1546 oz-in-sec², shaft 0.750 in, 8 leads, 18.8 lb, L 5.9 in. '
           'Resistance and series inductance are NOT on the spec sheet; 1.02 Ω and 22 mH (series) and 5 V series RMS '
           "voltage are from the product page 'More Information' table. '42N Series is the closest match to Pacific "
           "Scientific 42N Series'. Step accuracy ±3.0%; resistance ±10%; insulation 100 MΩ @500 VDC; max radial 20 "
           'lb; max axial 13 lb (as printed). Temp rise not stated. Curve image '
           '~/collab/motor-datasheets/us/AnaheimAutomation_42N214S-CB8_curve.png; drawing on spec sheet p.2 (also '
           '~/collab/motor-datasheets/us/AnaheimAutomation_42N-42K_dimensions.png).'},
 {'name': 'cat:moons:ms16hr4p4100',
  'display_name': "MOONS' MS16HR4P4100 (NEMA 16 / Size 16, round body)",
  'company': "MOONS'",
  'company_hq': "Shanghai, China (MOONS' headquarters per existing MS17HD6P4200 row; this catalogue footer gives "
                'only www.moonsindustries.com)',
  'country_of_manufacture': '',
  'model': 'MS16HR4P4100',
  'series': 'MS16HR (Size 16, 1.8°)',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '16',
  'body_length_mm': 32.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads (P = side plug connector)',
  'rated_current_a': 1.0,
  'phase_resistance_ohm': 3.0,
  'phase_inductance_mh': 3.9,
  'holding_torque_nm': 0.25,
  'holding_torque_text': 'Holding Torque 0.25 Nm Typ. / 35 oz-in TYP.',
  'holding_condition': 'typical; rated current column labelled Amps (mounted)',
  'detent_torque_nm': 0.02,
  'rotor_inertia_g_cm2': 30.0,
  'mass_kg': 0.18,
  'rated_voltage_v': -1.0,
  'insulation_class': 'B, 130°C',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '-20 to +50',
  'life_note': 'Shaft load (20,000 hours at 1000 RPM): axial 25 N push / 65 N pull; radial 30 N at flat center.',
  'torque_speed_json': '[{"speed_rps": 3.0, "torque_nm": 0.204, "basis": "graph-read"}, {"speed_rps": 6.0, '
                       '"torque_nm": 0.1955, "basis": "graph-read"}, {"speed_rps": 8.5, "torque_nm": 0.1845, '
                       '"basis": "graph-read"}, {"speed_rps": 11.0, "torque_nm": 0.1661, "basis": "graph-read"}, '
                       '{"speed_rps": 13.5, "torque_nm": 0.1432, "basis": "graph-read"}, {"speed_rps": 16.0, '
                       '"torque_nm": 0.123, "basis": "graph-read"}, {"speed_rps": 18.5, "torque_nm": 0.1068, '
                       '"basis": "graph-read"}, {"speed_rps": 21.5, "torque_nm": 0.0924, "basis": "graph-read"}, '
                       '{"speed_rps": 23.5, "torque_nm": 0.0858, "basis": "graph-read"}, {"speed_rps": 26.5, '
                       '"torque_nm": 0.0762, "basis": "graph-read"}, {"speed_rps": 29.5, "torque_nm": 0.0696, '
                       '"basis": "graph-read"}]',
  'torque_speed_conditions': "Catalogue p.28 'MS16HR4P4100 Bipolar Drive', trace '24 Vdc, 1 A rms' (other traces: 36 "
                             'Vdc 1 A rms, 12 Vdc 1 A rms); x-axis Steps/Sec (full step, 1000 steps/s = 300 RPM; rps '
                             '= steps/s / 200). Driver model and microstep not stated. Pixel-traced from a 300 dpi '
                             'render.',
  'curve_current_a': 1.0,
  'price_note': '',
  'datasheet_url': "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf (MOONS' "
                   'hybrid stepper catalogue re-hosted by distributor MEV Elektronik)',
  'document_rev': 'No revision printed; PDF created 2019-04-28, modified 2019-05-05 (metadata); pages 27-28',
  'local_file': '~/collab/motor-datasheets/intl/MOONS_MS16HR4P4100.pdf',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': 'IMPORTANT: MS16HR is a ROUND-body Size 16 motor (Ø39.1 max) with a 2-ear diamond flange (43.8 mm across, '
           '2-R3.45 ear slots, 2-M3 face holes) - NOT the square 39 mm NEMA 16 face with 4-hole 31 mm pattern. The '
           'square MS16HS series in the same catalogue (p.29-30) has NO speed-torque curve, so it is listed as a '
           'candidate only. Catalogue table: 1 A (mounted), 0.25 Nm / 35 oz-in typ, 3 Ω @20 °C, 3.9 mH typ, detent '
           '20 mNm (2.8 oz-in), rotor inertia 30 g cm² (0.16 oz-in²), 0.18 kg (0.4 lb), length 32 mm (1.26 in). '
           'Marked preferred model. Step accuracy ±5%; IP40; RoHS; insulation resistance 100 MΩ. Rated voltage not '
           'given. | MOUNT: round 39.1 mm body with a 2-ear flange (2 x M3), not the NEMA 16 square face; the maker '
           'calls it Size 16.',
  'mount_standard': 'round-flange stepper (de facto)',
  'mount_frame': 'ROUND39'},
 {'name': 'cat:lin-engineering:206-12-01',
  'display_name': 'Lin Engineering 206-12-01 (NEMA 6)',
  'company': 'Lin Engineering',
  'company_hq': 'Morgan Hill, CA, USA (address on catalogue page footer: 16245 Vineyard Blvd, Morgan Hill, CA 95037; '
                '2011 catalogue - per existing Lin rows)',
  'country_of_manufacture': '',
  'model': '206-12-01',
  'series': '206',
  'topology': 'two-phase-hybrid-stepper',
  'motor_kind': 'hybrid-stepper',
  'nema_frame': '6',
  'body_length_mm': 30.0,
  'step_angle_deg': 1.8,
  'phases': 2,
  'connection': 'bipolar, 4 leads',
  'rated_current_a': 0.3,
  'phase_resistance_ohm': 22.0,
  'phase_inductance_mh': -1.0,
  'holding_torque_nm': 0.0064,
  'holding_torque_text': '0.91 oz-in Holding Torque (page table); page JSON holding_torque 0.0064 (N m)',
  'holding_condition': 'not stated',
  'detent_torque_nm': -1.0,
  'rotor_inertia_g_cm2': 5.8,
  'mass_kg': 0.03,
  'rated_voltage_v': -1.0,
  'insulation_class': 'Class B 130',
  'max_temp_rise_c': -1.0,
  'ambient_range_c': '[-20, 50]',
  'life_note': 'Web page: max case temperature 80 C (176 F); max radial load 0.79 kg-f (1.742 lb) at K = 10 mm (0.39 '
               'in) from mounting face; max axial load 0.1 kg-f (0.22 lb). No bearing life stated.',
  'torque_speed_json': '[{"speed_rps": 0.0, "torque_nm": 0.0068, "basis": "stated"}, {"speed_rps": 2.5, "torque_nm": '
                       '0.0068, "basis": "stated"}, {"speed_rps": 5.0, "torque_nm": 0.0065, "basis": "stated"}, '
                       '{"speed_rps": 10.0, "torque_nm": 0.0061, "basis": "stated"}, {"speed_rps": 15.0, '
                       '"torque_nm": 0.0058, "basis": "stated"}, {"speed_rps": 20.0, "torque_nm": 0.0057, "basis": '
                       '"stated"}, {"speed_rps": 25.0, "torque_nm": 0.0055, "basis": "stated"}, {"speed_rps": 30.0, '
                       '"torque_nm": 0.0053, "basis": "stated"}, {"speed_rps": 37.5, "torque_nm": 0.0051, "basis": '
                       '"stated"}, {"speed_rps": 45.0, "torque_nm": 0.0047, "basis": "stated"}, {"speed_rps": 50.0, '
                       '"torque_nm": 0.0042, "basis": "stated"}]',
  'torque_speed_conditions': 'Lin product page torqueCurve data published in the page JSON (speed 0-3000, torque N '
                             "m). Speed taken as RPM (the page's curve tool is labelled 'Target Speed (RPM)'; the "
                             "JSON itself carries no unit) and converted to rev/s. Variant metafield voltage '24' "
                             '(assumed supply voltage of the curve; not labelled). Driver, current and step mode not '
                             'stated.',
  'curve_current_a': -1.0,
  'price_note': '$61.66 (page JSON motorConfiguration price, qty 1) - linengineering.com 206-12-01 page, accessed '
                '2026-12-08',
  'datasheet_url': 'https://www.linengineering.com/products/stepper-motors/hybrid-stepper-motors/206-series/206-12-01/206-12-01 '
                   '(product page; drawings from lin-web.s3.us-west-2.amazonaws.com/temp/dynamic-dimensions/206 '
                   'Series/206 Series-front-standard.svg and -left-standard.svg)',
  'document_rev': 'Web page, fetched 2026-12-08; no revision',
  'local_file': '~/collab/motor-datasheets/us/Lin_206-12-01_productpage.txt',
  'is_prior': True,
  'provenance_id': 'mcd-frames-survey-2026-12-08',
  'notes': "No PDF datasheet: the page's '206-12-01 Configured Datasheet (PDF)' is generated client-side "
           '(datasheetLinks null). Page lists NEMA 06, frame 0.550 in (14 mm), 1.8°, bipolar, length 1.180 in (30 '
           'mm), 0.3 A, 0.91 oz-in, 22 Ω, inertia 0.032 oz-in² (= 5.8 g cm² metafield), 0.066 lb (0.03 kg), 4 leads. '
           'INDUCTANCE IS NOT PUBLISHED on the page (-1). Ambient -20..50 C, storage -20..100 C, humidity 85% or '
           'less, insulation resistance 100M at 500 VDC, dielectric 500 VAC 1 min. Gearbox option 16:1. Drawings '
           'saved as ~/collab/motor-datasheets/us/Lin_206-12-01_drawing-front.svg / -left.svg.'}]
CATALOG.extend(CATALOG_FRAMES_2026_12_08)


# Mount classification (Dustin 2026-12-08: "NEMA series is a standardized electric motor bracketing format and not a
# motor itself ... categorize electric motors by their bracketing/casing"). Derived from the frame each datasheet
# states: every motor here has a NEMA ICS 16 face (the motion-control frame sizes). The motor KIND (hybrid stepper,
# servo, BLDC ...) stays in motor_kind; the casing is these two fields.
for _e in CATALOG:
    if _e.get('nema_frame'):
        _e.setdefault('mount_standard', 'NEMA ICS 16')
        _e.setdefault('mount_frame', 'NEMA%s' % _e['nema_frame'])
