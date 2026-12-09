"""
@module mech.mech_motor_frame_selftest
Motor CASING frames (Dustin 2026-12-08: NEMA is a standardised bracketing format, not a motor; categorise motors by
their casing). Checks the three layers: mount standard (MechMotorMountStandard) -> frame size (motor-frame-nema
variants: face geometry only) -> motor (MotorCatalogEntry.mount_standard / mount_frame, kind kept separate). Each
frame row agrees with the datasheets of the catalogued motors of that frame (survey custom/stepper_mount_dims.json)
on flange, pilot and bolt pitch; the NopSCADlib NEMA 23 hole is corrected to the datasheets' through hole; the
mating keys line up with what the motor meets (pulley bore on the shaft, catalogued screws in the holes).
"""
import json
import os

from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_FAMILIES, SEED_PART_VARIANTS

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def main():
    import motors.motor_catalog_data as mc
    from mech.objects.mech_motor_mount._shared import SEED_MECH_MOTOR_MOUNT_STANDARDS, motor_mount_seed_pairs
    from motors.objects.motor_card.MotorCatalogEntry import MotorCatalogEntry  # noqa: F401  (fields exist)
    motors = mc.CATALOG
    fam = next(f for f in SEED_PART_FAMILIES if f['name'] == 'motor-frame-nema')
    table = json.loads(fam['dimension_table_json'])
    check('the frame family is a CASING (at-motor-frame), not a stepper', fam['archetype_ref'] == 'at-motor-frame'
          and fam['standard'] == 'NEMA ICS 16' and 'stepper' not in fam['name'])
    check('one variant per frame size, no body length in the key', all(k.startswith('NEMA') and '-L' not in k
                                                                         for k in table))
    # layer 1: the standards
    std = {r['name']: r for _, _, rows in motor_mount_seed_pairs() for r in rows}
    nema = std['mech-motor-mount:nema-ics16']
    check('mount standards listed: NEMA ICS 16, NEMA MG 1, IEC 60072 + 5 de facto formats',
          len(std) == 8 and {'NEMA', 'IEC', 'de facto'} == {r['standard_body'] for r in std.values()})
    check('NEMA ICS 16 names the frame family and lists exactly its frames',
          nema['family_ref'] == fam['name'] and set(json.loads(nema['frames_json'])) == set(table))
    check('the standards with no source say so (no family, no dims invented)',
          all(r['coverage'] == 'listed, no dims' and not r['family_ref'] for r in SEED_MECH_MOTOR_MOUNT_STANDARDS
              if r['name'] != 'mech-motor-mount:nema-ics16'))
    # layer 3: every motor points at a standard + frame that exist, kind kept separate
    check('every catalogued motor carries mount_standard + mount_frame',
          all(m.get('mount_standard') and m.get('mount_frame') for m in motors))
    nema_motors = [m for m in motors if m['mount_standard'] == 'NEMA ICS 16']
    check('every NEMA ICS 16 motor\'s frame resolves to a frame row (%d motors)' % len(nema_motors),
          all(m['mount_frame'] in table for m in nema_motors),
          sorted({m['mount_frame'] for m in nema_motors} - set(table)))
    other = [m for m in motors if m['mount_standard'] != 'NEMA ICS 16']
    check('a motor on another casing names a listed standard and frame (round MOONS Size 16 -> ROUND39)',
          [m['mount_frame'] for m in other] == ['ROUND39'] and
          'ROUND39' in json.loads(std['mech-motor-mount:round-flange-stepper']['frames_json']))
    check('every NEMA frame 6 ... 42 has geometry and at least one catalogued motor except NEMA 16 (round only)',
          [f for f in ('NEMA6', 'NEMA8', 'NEMA11', 'NEMA14', 'NEMA16', 'NEMA17', 'NEMA23', 'NEMA24', 'NEMA34',
                       'NEMA42') if f not in table or not any(m['mount_frame'] == f for m in nema_motors)]
          == ['NEMA16'])
    check('NEMA 52 is stated as not held, not silently missing', 'NEMA 52' in nema['notes'])
    check('the motor kind is its own axis (not the frame)', all(m['motor_kind'] for m in motors))
    # layer 2: frame rows agree with the datasheets
    survey = json.load(open(os.path.join(os.path.dirname(__file__), 'custom', 'stepper_mount_dims.json')))['motors']
    check('the survey holds all catalogued motors', {m['name'] for m in motors} <= {s['name'] for s in survey})
    tol = {'flange_square_mm': ('side', 1.0), 'pilot_dia_mm': ('pilot_dia', 0.1), 'bolt_pitch_mm': ('bolt_pitch', 0.15)}
    allowed = {('NEMA14', 'cat:oriental-motor:pkp235d23a', 'bolt_pitch_mm')}   # 29 vs 26: noted on the row
    frame_of = {m['name']: m['mount_frame'] for m in motors}
    for fr in sorted({m['mount_frame'] for m in nema_motors}, key=lambda s: int(s[4:])):
        row, bad = table[fr], []
        for s in survey:
            if frame_of.get(s['name']) != fr:
                continue
            for k, (dk, t) in tol.items():
                v = s.get(k)
                if v in (None, -1) or (fr, s['name'], k) in allowed:
                    continue
                if abs(float(v) - float(row[dk])) > t:
                    bad.append('%s %s %s vs %s' % (s['name'].split(':')[-1], k, v, row[dk]))
        check('%s flange / pilot / bolt pitch agree with its datasheets' % fr, not bad, bad)
    check('NEMA 14 pitch disagreement is stated on the row, not hidden', '29' in table['NEMA14']['frame_note'])
    n23 = table['NEMA23']
    check('NEMA 23: NopSCADlib\'s tapped 3 corrected to the datasheets\' through hole 5.0 for M5',
          n23['hole_kind'] == 'through' and n23['hole_dia'] == 5.0 and n23['hole_screw'] == 'M5' and
          'NopSCADlib thread_d 3' in n23['correction'])
    check('... and all six NEMA 23 datasheets show through holes',
          sum(1 for s in survey if s['frame'] == 23 and s['holes'].get('type') == 'through') == 6)
    check('NEMA 11 and 34 come from a datasheet, cited', all('datasheet' in table[f]['source'] for f in
                                                              ('NEMA11', 'NEMA34')))
    check('NEMA 17\'s four NopSCADlib bodies merged into one face, kept as examples',
          [e['body_length'] for e in table['NEMA17']['example_bodies']] == [26.5, 34, 40, 47])
    var = {v['name']: v for v in SEED_PART_VARIANTS if v['family_ref'] == 'motor-frame-nema'}
    feats = [f for f in SEED_FEATURES if f['variant_ref'] in var]
    check('%d frame variants, 7 features each (face, pilot, shaft, 4 holes)' % len(table),
          len(var) == len(table) and all(sum(1 for f in feats if f['variant_ref'] == v) == 7 for v in var))
    pulley_bores = {f['key'] for f in SEED_FEATURES if f['variant_ref'].startswith('pulley-gt2-') and f['kind'] == 'bore'}
    shaft17 = next(f for f in feats if f['variant_ref'] == 'motor-frame-nema-17' and f['name'].endswith(':shaft'))
    check('NEMA 17 shaft (bore-5H7) mates the GT2 pulley bore-5H7', shaft17['key'] in pulley_bores, pulley_bores)
    screw_keys = {f['key'] for f in SEED_FEATURES if f['variant_ref'].startswith('iso4762-') and f['role'] == 'male'}
    hole_keys = {f['key'] for f in feats if ':hole:' in f['name']}
    stated = {'M1.6x0.35'}       # NEMA 6: no M1.6 screw in the catalogue; stated on the frame row, not hidden
    check('every frame hole takes a catalogued ISO 4762 screw thread, except the stated M1.6 gap (%s)'
          % sorted(hole_keys), hole_keys - screw_keys == stated and 'M1.6' in table['NEMA6']['frame_note'],
          hole_keys - screw_keys)
    # --- step 2: per-motor bodies (their own shaft and holes, linked to the frame) ---
    bfam = [f for f in SEED_PART_FAMILIES if f['name'] == 'motor-body-stepper'][0]
    bodies = json.loads(bfam['dimension_table_json'])
    surveyed = {m['name'] for m in survey}
    check('one body row per surveyed motor with a drawing (37 of 38; HT34-505 skipped, said in the family notes)',
          len(bodies) == 37 and {b['motor_ref'] for b in bodies.values()} == surveyed - {
              'cat:applied-motion-products:ht34-505'} and 'ht34-505' in bfam['notes'], len(bodies))
    vnames = {v['name'] for v in SEED_PART_VARIANTS}
    check('every body with a NEMA face links to its frame row (all but the round MOONS Size 16)',
          [b['motor_ref'] for b in bodies.values() if not b['frame_ref']] == ['cat:moons:ms16hr4p4100'] and
          all(b['frame_ref'] in vnames for b in bodies.values() if b['frame_ref']))
    def body(model):
        return [b for b in bodies.values() if model in b['motor_ref']][0]
    check('shafts read from the datasheets: LDO 42STH48 D-flat 0.5 x 20, Nanotec ST4118 round, Anaheim 42N keyway',
          (body('42sth48')['shaft_form'], body('42sth48')['flat_depth'], body('42sth48')['flat_length'],
           body('st4118')['shaft_form'], body('42n214s')['shaft_form']) == ('d-flat', 0.5, 20.0, 'round', 'keyway'))
    check('a D-flat given only as "4.5 across flat" on a 5 mm shaft gets depth 0.5 (Trinamic QSH4218)',
          body('qsh4218')['flat_depth'] == 0.5)
    check('inch figures convert: Anaheim 23Y206 flat 0.02 in -> 0.51 mm, 0.59 in -> 14.99 mm',
          (body('23y206')['flat_depth'], body('23y206')['flat_length']) == (0.51, 14.99))
    dev = {b['motor_ref'].split(':')[2]: b['frame_deviations'] for b in bodies.values() if b['frame_deviations']}
    check('departures from the frame face are listed, not smoothed: AMP HT17 #4-40 UNC holes, Oriental PKP235 29 mm '
          'pitch (drawing p21: 29 +/-0.2), PKP268 / ST6018 8 mm shafts, ST8918 14 mm shaft',
          any('#4-40UNC' in d for d in dev['ht17-275']) and any('bolt_pitch 29' in d for d in dev['pkp235d23a'])
          and any('shaft_dia 8' in d for d in dev['pkp268d28a2']) and any('shaft_dia 8' in d for d in
                                                                           dev['st6018m3008-a'])
          and any('shaft_dia 14' in d for d in dev['st8918l4508-a']), sorted(dev))
    check('a source the survey flagged stays flagged (Trinamic QSH5718 flat length 20 vs 15; PKP268 5.8 flat on 8 mm)',
          any('source flags' in d for d in dev['qsh5718-76-28-189']) and
          any('source flags' in d for d in dev['pkp268d28a2']))
    check('through-hole bodies name the largest screw the hole clears (ST11018 8.5 -> M8, PV267 4.5 -> M4)',
          (body('st11018')['hole_screw'], body('pv267')['hole_screw']) == ('M8', 'M4'))
    # --- step 3: a motor plate per frame (at-motor-plate equation rows) ---
    plates = json.loads([f for f in SEED_PART_FAMILIES if f['name'] == 'motor-plate-nema'][0]['dimension_table_json'])
    check('one plate per frame (%d), each pointing at its frame row' % len(plates),
          sorted(plates) == sorted(table) and all(p['frame_ref'] in vnames for p in plates.values()))
    check('plate pilot bore = pilot + 0.2 (eq-mech-motor-plate-pilot-bore), side = face + 2 x 2d (NEMA 17: 22.2, '
          '42.3 + 12 = 54.3)', (plates['NEMA17']['pilot_bore'], plates['NEMA17']['side']) == (22.2, 54.3))
    check('plate holes are ISO 273 medium for the frame screw (M3 3.4, M5 5.5, M8 9.0)',
          (plates['NEMA17']['motor_hole'], plates['NEMA23']['motor_hole'], plates['NEMA42']['motor_hole'])
          == (3.4, 5.5, 9.0))
    tapped = [p for p in plates.values() if p['screw_length'] > 0]
    check('no chosen screw bottoms: L <= station + tapped depth - 0.5 (eq-mech-screw-length-max-blind)',
          all(p['screw_length'] <= p['station_thickness'] + p['tapped_depth'] - 0.5 + 1e-9 for p in tapped)
          and plates['NEMA17']['screw_length'] == 8)
    from mech.custom.fit_checks import THREAD_ENGAGEMENT_FACTOR
    check('engagement is judged by the ONE fit_checks rule (aluminium %g d), not a local knob: every tapped frame '
          'is SHORT (M3: 3 of 6 mm) and says so, not relaxed' % THREAD_ENGAGEMENT_FACTOR['aluminium'],
          all(p['engagement_ok'] is False and 'ENGAGEMENT SHORT' in p['screw_note'] for p in tapped)
          and plates['NEMA17']['engaged'] == 3.0 and len(tapped) == 4)
    check('the screw gets the most engagement the hole allows, counterboring where that helps (NEMA 8: M2x6 in a '
          '4 mm station = 2.0 of 2.0; NEMA 11: M2.5x6 in 3.5 mm = 2.5 of 2.5)',
          (plates['NEMA8']['screw_length'], plates['NEMA8']['counterbore'], plates['NEMA8']['engaged'],
           plates['NEMA11']['screw_length'], plates['NEMA11']['counterbore'], plates['NEMA11']['engaged'])
          == (6.0, 1.0, 2.0, 6.0, 1.5, 2.5))
    check('every plate states its gap: engagement short (8-17), through-flange screw length (23-42), no M1.6 screw '
          '(6), no surveyed NEMA 16 depth', all(p['gaps'] for p in plates.values()))
    # --- step 4: shaft couplings ---
    cfam = [f for f in SEED_PART_FAMILIES if f['name'] == 'shaft-coupling'][0]
    cpl = json.loads(cfam['dimension_table_json'])
    check('couplings read from NopSCADlib: SC_5x8_rigid (25 long, 12.5 OD), SC_6x8_flex (25, 19)',
          (cpl['5x8-rigid']['length'], cpl['5x8-rigid']['od'], cpl['6x8-flex']['od'], cpl['6x8-flex']['flexible'])
          == (25, 12.5, 19, True))
    feats_by = {}
    for ft in SEED_FEATURES:
        feats_by.setdefault(ft['variant_ref'], {})[ft['name'].split(':')[-1]] = ft
    check('a 5 mm motor shaft mates the 5x8 coupling hub (same bore key, male / female)',
          feats_by['motor-body-stepper-nanotec-st4118l1804-a']['shaft']['key'] ==
          feats_by['shaft-coupling-5x8-rigid']['hub-1']['key'] == 'bore-5H7')
    check('motor shafts no catalogued coupling takes are listed on the family (4, 6.35, 12.7, 14, 19.05 mm)',
          json.loads(cfam['notes'].split('): ', 1)[1]) == {'4': 5, '6.35': 7, '12.7': 3, '14': 1, '19.05': 2})
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
