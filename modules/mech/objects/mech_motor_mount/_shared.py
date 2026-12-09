"""
@module mech.objects.mech_motor_mount._shared
Seed rows for MechMotorMountStandard: the electric-motor casing / mount standards. Only NEMA ICS 16 has geometry so
far (family motor-frame-nema); the others are LISTED so the gap is visible, with no dimension invented.
"""
import json

PROV = 'mmm-0'

SEED_MECH_MOTOR_MOUNT_STANDARDS = [
    dict(name='mech-motor-mount:nema-ics16', display_name='NEMA ICS 16 motion-control motor frames',
         standard_body='NEMA', standard_ref='NEMA ICS 16 (motion / position control motors)',
         mount_form='square face flange with a round pilot (centring boss), four bolts on a square pitch (tapped in '
                    'the small frames, through holes in the large ones), shaft out of the face centre',
         size_naming='NEMA<n>: the face width in tenths of an inch (NEMA17 = 1.7 in = 42.3 mm face)',
         typical_motor_kinds_json=json.dumps(['hybrid-stepper', 'servo', 'bldc', 'gearmotor']),
         family_ref='motor-frame-nema', coverage='partial', provenance_id=PROV,
         sources_json=json.dumps(['NopSCADlib stepper_motors.scad (pinned, GPL-3.0-or-later)',
                                  'datasheet survey of the catalogued motors: mech/custom/stepper_mount_dims.json']),
         notes='frames_json is filled from the family at seed time. NEMA 52 (130 mm) not held: only reseller '
               'listings were found (3-phase 1.2 deg), no catalogue product with a public datasheet from an '
               'acceptable source (2026-12-08 survey)'),
    dict(name='mech-motor-mount:nema-mg1', display_name='NEMA MG 1 industrial motor frames',
         standard_body='NEMA', standard_ref='NEMA MG 1 (motors and generators)',
         mount_form='foot mount and/or C-face / D-flange on general-purpose industrial AC and DC motors',
         size_naming='frame numbers per the standard (two-digit and T-frames)',
         typical_motor_kinds_json=json.dumps(['ac-induction', 'brushed-dc']), family_ref='',
         coverage='listed, no dims', provenance_id=PROV, notes='no source held yet; no dimension entered'),
    dict(name='mech-motor-mount:iec-60072', display_name='IEC 60072 motor frames and flanges',
         standard_body='IEC', standard_ref='IEC 60072-1',
         mount_form='foot mount (IM B3), flange with through holes (FF, IM B5) or tapped face (FT, IM B14)',
         size_naming='frame number = shaft height in mm (56, 63, 71 ...); flange by its bolt-circle code',
         typical_motor_kinds_json=json.dumps(['ac-induction', 'servo', 'bldc']), family_ref='',
         coverage='listed, no dims', provenance_id=PROV, notes='no source held yet; no dimension entered'),
    dict(name='mech-motor-mount:dc-can', display_name='Brushed DC can sizes (de facto)',
         standard_body='de facto', standard_ref='trade convention (130 / 280 / 380 / 540 / 775 ... can sizes)',
         mount_form='round can, two or more tapped holes in the end bell on a bolt circle, shaft from the bell',
         size_naming='a three-digit series number that varies by maker; dimensions must come from each datasheet',
         typical_motor_kinds_json=json.dumps(['brushed-dc']), family_ref='', coverage='listed, no dims',
         provenance_id=PROV, notes='no standards body: a size number does not fix the dimensions'),
    dict(name='mech-motor-mount:rc-outrunner', display_name='Hobby BLDC outrunner mounts (de facto)',
         standard_body='de facto', standard_ref='trade convention (stator size names, cross-mount screw patterns)',
         mount_form='cross or round plate on the stator end with screws on one or two pitch circles; the can '
                    'rotates',
         size_naming='stator diameter x height in mm (e.g. 2212); mount pitch varies by maker',
         typical_motor_kinds_json=json.dumps(['bldc']), family_ref='', coverage='listed, no dims',
         provenance_id=PROV, notes='no source held yet'),
    dict(name='mech-motor-mount:micro-gearmotor', display_name='Micro metal gearmotor cases (de facto, N20 class)',
         standard_body='de facto', standard_ref='trade convention (12 mm wide micro metal gearmotors)',
         mount_form='rectangular gearbox case held by a clamp bracket or two tapped holes on the gearbox face',
         size_naming='case width class (N20 ...); ratio and motor vary inside one case',
         typical_motor_kinds_json=json.dumps(['brushed-dc', 'gearmotor']), family_ref='',
         coverage='listed, no dims', provenance_id=PROV, notes='no source held yet'),
    dict(name='mech-motor-mount:round-flange-stepper', display_name='Round-body stepper flanges (de facto)',
         standard_body='de facto', standard_ref='trade convention (round can steppers sold by NEMA-like size, e.g. '
                                                 '36 mm "NEMA 14" pancakes, MOONS Size 16 round)',
         mount_form='round body; a two-ear flange or tapped face holes, not the NEMA square face',
         size_naming='ROUND<body dia mm> here; makers often reuse a NEMA number that does not fit the square face',
         typical_motor_kinds_json=json.dumps(['hybrid-stepper', 'can-stack-pm-stepper']), family_ref='',
         frames_json=json.dumps(['ROUND36', 'ROUND39']), coverage='listed, no dims', provenance_id=PROV,
         notes='motors held: MOONS MS16HR4P4100 (ROUND39); prices held for ROUND36 pancakes. Dims per motor only.'),
    dict(name='mech-motor-mount:rc-servo', display_name='Hobby RC servo cases (de facto)',
         standard_body='de facto', standard_ref='trade convention (standard / mini / micro servo cases)',
         mount_form='rectangular case with two ears, two screws per ear; splined output on top',
         size_naming='class names (standard, mini, micro) with maker-specific dimensions',
         typical_motor_kinds_json=json.dumps(['servo']), family_ref='', coverage='listed, no dims',
         provenance_id=PROV, notes='no source held yet'),
]


def motor_mount_seed_pairs():
    """the standards, with frames_json filled from the family each one names (so the list cannot drift)."""
    from mech.mech_catalog_seed import SEED_PART_FAMILIES
    from mech.objects.mech_motor_mount.MechMotorMountStandard import MechMotorMountStandard
    fams = {f['name']: f for f in SEED_PART_FAMILIES}
    rows = []
    for r in SEED_MECH_MOTOR_MOUNT_STANDARDS:
        r = dict(r)
        fam = fams.get(r['family_ref'])
        if fam is not None:
            frames = sorted(json.loads(fam['dimension_table_json']), key=lambda k: int(''.join(c for c in k if
                                                                                            c.isdigit()) or 0))
            r['frames_json'] = json.dumps(frames)
            r['_converge'] = ['frames_json', 'coverage']
        rows.append(r)
    return [('MechMotorMountStandard', MechMotorMountStandard, rows)]
