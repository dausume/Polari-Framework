"""
@module tolerancing.tolerancing_gdt7_seed

gdt-7 seed rows (tolerancing_seed adds them to its tables): the free standards that close what was left open
(general tolerances IS 2102-1 / -2, bearing boundary dimensions IS 5669, trapezoidal threads IS 7008-1 / -4, plain
washers IS 5369), the makers' own drawings read for motor shafts and pilots, the size rows those drawings give
(stated deviations, never a class guessed from them), and the one general-tolerance declaration Polari makes for its
own design: mech's printed NEMA motor plates hold what the print process holds.

Maker drawings in inches are converted at 25.4 mm / in exactly; the row keeps mech's nominal and states the printed
limits as deviations from it, so the limits are the drawing's to the micrometre.
"""
from tolerancing.objects.tol._shared import PROV

_BIS = 'https://law.resource.org/pub/in/bis/S01/'
_ACCESS = ('Indian Standard posted for public access by Public.Resource.Org (law.resource.org); read and cited, '
           'never copied into the repository')
_MAKER = 'maker\'s published drawing; read and cited (limits restated as numbers), never copied into the repository'
IN = 25.4


def _std(key, designation, title, identical, file, sha, size):
    return dict(name='tolsrc:' + key, display_name=designation, designation=designation, title=title,
                identical_with=identical, superseded_by='', url=_BIS + file, sha256=sha, bytes=size,
                fetched='2026-12-16', access_note=_ACCESS, is_prior=True, provenance_id=PROV, notes='')


def _doc(key, designation, title, url, sha, size, notes=''):
    return dict(name='tolsrc:' + key, display_name=designation, designation=designation, title=title,
                identical_with='', superseded_by='', url=url, sha256=sha, bytes=size, fetched='2026-12-16',
                access_note=_MAKER, is_prior=True, provenance_id=PROV, notes=notes)


SEED_GDT7_SOURCES = [
    _std('is-2102-1-1993', 'IS 2102-1:1993', 'General tolerances, part 1: linear and angular dimensions without '
         'individual tolerance indications', 'ISO 2768-1:1989', 'is.2102.1.1993.pdf',
         'cfe11b549303b76837693574bc361ebee37ebe99b2f493ab48400363291ac9c5', 1161544),
    _std('is-2102-2-1993', 'IS 2102-2:1993', 'General tolerances, part 2: geometrical tolerances for features without '
         'individual tolerance indications', 'ISO 2768-2:1989', 'is.2102.2.1993.pdf',
         '5b2fb2f0495dd67ea04edc8bb2f55c7780aa6a97773178a10995314d07727669', 1385831),
    _std('is-5669-1987', 'IS 5669:1987', 'General plan of boundary dimensions for radial rolling bearings',
         'ISO 15-1981', 'is.5669.1987.pdf', '7d65fcf7492e43d94dad2b7f079895b3f32692b9c18a4c0dca8469027de27390', 1825802),
    _std('is-7008-1-1999', 'IS 7008-1:1999', 'ISO metric trapezoidal screw threads, part 1: basic profile and maximum '
         'material profile', 'ISO 2901:1993', 'is.7008.1.1999.pdf',
         '5462f421d654f34c36c35fad8ba5b3e2efde2a1f5aa8d104a684cb886f1476c7', 1204688),
    _std('is-7008-4-1999', 'IS 7008-4:1999', 'ISO metric trapezoidal screw threads, part 4: tolerances',
         'ISO 2903:1993', 'is.7008.4.1999.pdf', '195a09870777383d9053491bdb6cafb95d11c7e59f19f0bbd0caf07a0120d02d',
         1518200),
    _std('is-5369-1975', 'IS 5369:1975', 'General requirements for plain washers and lock washers', '',
         'is.5369.1975.pdf', 'f202a31040c16a5de632094d3468ac9e3ab090f12c18d071cf4b7855ce97651d', 1047463),
    _doc('om-pkp-catalog', 'Oriental Motor PKP series catalog 2018-2019', 'PKP series 2-phase / 5-phase stepping '
         'motors and drivers', 'https://www.orientalmotor.com/products/pdfs/2018-2019/A/'
         'PKP-Series-2-Phase-5-Phase-Stepper-Motors-Drivers.pdf',
         '897fc141b876ca36e7235caabd2733dc53f9533de1af8d80f5d8a00616b041bf', 2856850,
         'dimension drawings p.15 (PKP213D05A), p.21 (PKP243..246 incl. PKP246D23A2), p.29 (PKP299D45AA)'),
    _doc('nanotec-st2818', 'Nanotec ST2818 series', 'ST2818 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST2818.pdf',
         '47d6fb2d188b0ae975ddd9301a191a8a3a8f46e622cefc3eb2b901cf407c9836', 517957, 'names ST2818L1404'),
    _doc('nanotec-st4118', 'Nanotec ST4118 series', 'ST4118 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST4118.pdf',
         '01c47dab4959f810e3ab7587cf07a3c9e2f28222e74599d7b59ba0151a4b4869', 874617, 'names ST4118L1804'),
    _doc('nanotec-st5918', 'Nanotec ST5918 series', 'ST5918 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST5918.pdf',
         'e1d291ddfef5f8fef0446cabf80633f732ab351f82c33a57b340dda5b327f5d2', 599645, 'names ST5918L3008'),
    _doc('nanotec-st6018', 'Nanotec ST6018 series', 'ST6018 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST6018.pdf',
         '90dfcb0627d90b432246c26c9a3f6dc7cf90281f8689949c377e58c10a51b871', 803763,
         'names ST6018M3008; front shaft 8, the 6.35 is the rear shaft of the -B (encoder) type'),
    _doc('nanotec-st8918', 'Nanotec ST8918 series', 'ST8918 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST8918.pdf',
         'ed13084bc5b17c40fb287218aef8622316979736107509bca18f995b1f67a882', 571007,
         'names ST8918L4508; the pilot tolerance is not in the text of the drawing'),
    _doc('nanotec-st11018', 'Nanotec ST11018 series', 'ST11018 stepper motor series overview',
         'https://www.nanotec.com/fileadmin/files/Baureihenuebersichten/Schrittmotoren/ST11018.pdf',
         'e768e653223d5b67bb54a69b28fce1e9e69eb014a6ea51cfbfc3928e96912138', 474081, 'names ST11018L8004'),
    _doc('anaheim-08y', 'Anaheim Automation L010211 08Y series', '08Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/files/manuals/stepper/L010211_-_08Y_Series_Spec_Sheet.pdf',
         '34ac3d423dd0b5cd94364ce63660b8d70e41cbfd0cb4cbffbd5d3678d8ba4143', 524909, 'names 08Y302S-LW4'),
    _doc('anaheim-14y', 'Anaheim Automation L010175 14Y series', '14Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/literature/manuals/stepper/L010175%20-%2014Y%20Series%20Spec'
         '%20Sheet.pdf', 'f5bad30a5a315c60b21827f41ca91509c33f4f9820b94e0aa5360661bcc5c2a7', 493608,
         'names 14Y203S-LW4'),
    _doc('anaheim-17y', 'Anaheim Automation L010174 17Y series', '17Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/literature/manuals/stepper/L010174%20-%2017Y%20Series%20Spec'
         '%20Sheet.pdf', 'ce6c9a17d2257e2a6d109ab4456e1301dc74eded11cc416f6e7a37a1124fa16f', 577874,
         'names 17Y302S-LW4'),
    _doc('anaheim-23y', 'Anaheim Automation L010164 23Y series', '23Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/literature/manuals/stepper/L010164%20-%2023Y%20Series%20Spec'
         '%20Sheet.pdf', '74fc057b65107aa580b0ff8ef44a89a5d1b19b652553e7f1da0dc267c4c2db95', 596589,
         'names 23Y206S-LW8'),
    _doc('anaheim-24y', 'Anaheim Automation L010280 24Y series', '24Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/literature/manuals/stepper/L010280%20-%2024Y%20Series%20Spec'
         '%20Sheet.pdf', 'd4512871483fd1f507ca70f5b78692ae24c2890432ca55e7bcc3fcb108594262', 765156,
         'names 24Y508S-LW8'),
    _doc('anaheim-34y', 'Anaheim Automation L010165 34Y series', '34Y series spec sheet (inches)',
         'https://anaheimautomation.com/media/anaheim/literature/manuals/stepper/L010165%20-%2034Y%20Series%20Spec'
         '%20Sheet.pdf', '429a7fb01d2cf81e472c8f9bbd4b48cb01438bfa7a527c4cd8938769103e2bf9', 789675,
         'names 34Y112S-LW8 (34Y1XXX: D = .5000)'),
    _doc('schaeffler-6001-c-2hrs', 'Schaeffler 6001-C-2HRS technical data', 'Deep groove ball bearing 6001-C-2HRS',
         'https://docs.rs-online.com/d0f0/A700000009420403.pdf',
         'afb6d7f0a31e671404cb628c568513789da24f506fd9779e732404882c3bea0c', 430010,
         'abutment: d a min 14, D a max 26, r a max 0.3'),
    _doc('ntn-6001jrxllbcm-5k', 'NTN 6001JRXLLBCM/5K technical data', 'Single row deep groove ball bearing, sealed',
         'https://docs.rs-online.com/19ea/A700000014913541.pdf',
         '008763628c1b31bb2a5790132b5a8514b8f419222f23a56423e5f3ceeebda470', 206749,
         'abutment: da min 14, da max 16 (sealed), Da max 26, ra max 0.3'),
    _doc('nsk-6001ddu', 'NSK 6001DDU product page', 'Deep groove ball bearing 6001DDU (contact seals)',
         'https://www.oss.nsk.com/6001ddu-dgbb-sr.html',
         'ec74db765e3878f502357e69e0a21e380aea7958b005e2abf946fa858a3855a4', 519892,
         'abutment: da min 14, da max 15.5, Da max 26, ra max 0.3 (an HTML page: its bytes may change)'),
    _doc('schaeffler-608', 'Schaeffler 608 technical data', 'Deep groove ball bearing 608',
         'https://docs.rs-online.com/4e0c/A700000009419801.pdf',
         '9c45ab39ca48fbf7811a5751e639ff9d2ff657718b471dcfe55807b24a8191cf', 255751,
         'abutment: d a min 10, D a max 20, r a max 0.3'),
    _doc('ntn-608', 'NTN 608 technical data', 'Single row deep groove ball bearing 608',
         'https://docs.rs-online.com/f459/A700000014893933.pdf',
         '0d672d72d43f8edbfffde63562d731068c9062cc8c29e71fddb21583050b7a9b', 204622,
         'abutment: da min 10, Da max 20, ra max 0.3'),
]


def _mm(motor, part, kind, nominal, upper_um, lower_um, src, printed):
    feature = 'motor-body-stepper-%s:%s' % (motor, part)
    return dict(name='maker:%s:%s' % (motor, part), display_name='%s %s, %s' % (motor, part, printed),
                feature_ref=feature, kind=kind, nominal_mm=nominal, tolerance_class='',
                upper_dev_um=repr(round(upper_um, 2)), lower_dev_um=repr(round(lower_um, 2)),
                source_ref='tolsrc:' + src, is_prior=True, provenance_id=PROV, notes='as printed: ' + printed)


def _inch(motor, part, kind, nominal_mm, hi_in, lo_in, src, printed):
    return _mm(motor, part, kind, nominal_mm, (hi_in * IN - nominal_mm) * 1000, (lo_in * IN - nominal_mm) * 1000,
               src, printed)


SEED_MAKER_SIZES = [
    _mm('oriental-motor-pkp213d05a', 'shaft', 'shaft', 4.0, 0, -12, 'om-pkp-catalog', 'p.15 phi4 0/-0.012'),
    _mm('oriental-motor-pkp213d05a', 'pilot', 'shaft', 15.0, 0, -18, 'om-pkp-catalog', 'p.15 phi15 0/-0.018'),
    _mm('oriental-motor-pkp246d23a2', 'shaft', 'shaft', 5.0, 0, -12, 'om-pkp-catalog', 'p.21 phi5 0/-0.012'),
    _mm('oriental-motor-pkp246d23a2', 'pilot', 'shaft', 22.0, 0, -33, 'om-pkp-catalog', 'p.21 phi22 0/-0.033'),
    _mm('oriental-motor-pkp299d45aa', 'shaft', 'shaft', 12.7, 0, -13, 'om-pkp-catalog', 'p.29 phi12.7 0/-0.013'),
    _mm('oriental-motor-pkp299d45aa', 'pilot', 'shaft', 73.025, 0, -30, 'om-pkp-catalog', 'p.29 phi73.025 0/-0.03'),
    _mm('nanotec-st2818l1404-a', 'shaft', 'shaft', 5.0, 0, -13, 'nanotec-st2818', 'Ø5 0/-0.013'),
    _mm('nanotec-st2818l1404-a', 'pilot', 'shaft', 22.0, 0, -30, 'nanotec-st2818', 'Ø22 0/-0.03'),
    _mm('nanotec-st4118l1804-a', 'shaft', 'shaft', 5.0, 0, -12, 'nanotec-st4118', 'Ø5 0/-0.012'),
    _mm('nanotec-st4118l1804-a', 'pilot', 'shaft', 22.0, 0, -50, 'nanotec-st4118', 'Ø22 0/-0.05'),
    _mm('nanotec-st5918l3008-a', 'shaft', 'shaft', 6.35, 0, -13, 'nanotec-st5918', 'Ø6.35 0/-0.013'),
    _mm('nanotec-st5918l3008-a', 'pilot', 'shaft', 38.1, 25, -25, 'nanotec-st5918', 'Ø38.1 ±0.025'),
    _mm('nanotec-st6018m3008-a', 'shaft', 'shaft', 8.0, 0, -15, 'nanotec-st6018', 'Ø8 0/-0.015'),
    _mm('nanotec-st6018m3008-a', 'pilot', 'shaft', 38.1, 50, -50, 'nanotec-st6018', 'Ø38.1 ±0.05'),
    _mm('nanotec-st8918l4508-a', 'shaft', 'shaft', 14.0, 0, -13, 'nanotec-st8918', 'Ø14 0/-0.013'),
    _mm('nanotec-st11018l8004-a', 'shaft', 'shaft', 19.05, 0, -12, 'nanotec-st11018', 'Ø19.05 0/-0.012'),
    _mm('nanotec-st11018l8004-a', 'pilot', 'shaft', 55.52, 50, -50, 'nanotec-st11018', 'Ø55.52 ±0.05'),
    _inch('anaheim-automation-08y302s-lw4', 'shaft', 'shaft', 4.0, 0.1575, 0.1570, 'anaheim-08y',
          'Ø.1575 +.0000/-.0005 in'),
    _inch('anaheim-automation-08y302s-lw4', 'pilot', 'shaft', 15.01, 0.591, 0.589, 'anaheim-08y',
          'Ø.591 +.000/-.002 in'),
    _inch('anaheim-automation-14y203s-lw4', 'shaft', 'shaft', 5.0, 0.1968, 0.1963, 'anaheim-14y',
          'Ø.1968 +.0000/-.0005 in'),
    _inch('anaheim-automation-14y203s-lw4', 'pilot', 'shaft', 22.0, 0.866, 0.864, 'anaheim-14y',
          'Ø.866 +.000/-.002 in'),
    _inch('anaheim-automation-17y302s-lw4', 'shaft', 'shaft', 5.0, 0.1968, 0.1963, 'anaheim-17y',
          'Ø.1968 +.0000/-.0005 in'),
    _inch('anaheim-automation-17y302s-lw4', 'pilot', 'shaft', 22.0, 0.866, 0.864, 'anaheim-17y',
          'Ø.866 +.000/-.002 in'),
    _inch('anaheim-automation-23y206s-lw8', 'shaft', 'shaft', 6.35, 0.2500, 0.2495, 'anaheim-23y',
          'Ø.2500 +.0000/-.0005 in'),
    _inch('anaheim-automation-23y206s-lw8', 'pilot', 'shaft', 38.1, 1.501, 1.499, 'anaheim-23y', 'Ø1.500 ±.001 in'),
    _inch('anaheim-automation-24y508s-lw8', 'shaft', 'shaft', 6.35, 0.2500, 0.2495, 'anaheim-24y',
          'Ø.2500 +.0000/-.0005 in'),
    _inch('anaheim-automation-24y508s-lw8', 'pilot', 'shaft', 38.1, 1.501, 1.499, 'anaheim-24y', 'Ø1.500 ±.001 in'),
    _inch('anaheim-automation-34y112s-lw8', 'shaft', 'shaft', 12.7, 0.5000, 0.4995, 'anaheim-34y',
          'D .5000 +.0000/-.0005 in'),
    _inch('anaheim-automation-34y112s-lw8', 'pilot', 'shaft', 73.03, 2.877, 2.873, 'anaheim-34y', 'Ø2.875 ±.002 in'),
]

SEED_GENERAL = [
    dict(name='polari:motor-plate-nema:print', display_name='NEMA motor plates hold what the FDM print holds',
         scope='family', scope_ref='motor-plate-nema', iso2768='', capability_ref='process:fdm-print',
         source_ref='mech catalog_import PLATE_KNOB_NOTES ("t = max(5, d) mm printed plate")', basis='declared',
         is_prior=True, provenance_id=PROV,
         notes='Polari design (mech family standard "Polari design"), printed: its own dimensions are held to the '
               'cited FDM capability (mech ManufacturingLimit dimensional_tol_mm, range 0.15..0.20, high end used). '
               'A resin or machined plate would declare its own row.'),
]
