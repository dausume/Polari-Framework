"""
@module mech_fasteners.mech_fasteners_printed_seed

Printed plastics by product, the screws somebody broke, and the rule printed screws are judged by (arc mfn, mfn-3; Dustin
2026-12-30: a small shelving unit printed in PLA only, every screw printed). Read from the papers named, all CC BY.
"""
import json

PROV = 'mfn-3'
BRANDS = 'Polymers 2023, 15, 3065 (doi 10.3390/polym15143065), table 2, CC BY'
LI = 'Li et al. 2024, Thin-Walled Structures (doi 10.1016/j.tws.2024.111800), table 6, CC BY'
MOLINA = 'Molina et al. 2018, Materia 23(2) (doi 10.1590/S1517-707620180002.0412), tables 1 and 2, CC BY'
ERALIEV = 'Eraliev et al. 2022, Applied Sciences 12, 3001 (doi 10.3390/app12063001), figure 2, CC BY'
PASTOR = 'Pastor-Artigues et al. 2020, Materials 13, 15, table 5, CC BY (the lowest of its shapes; see core material pla)'

CAMINERO = 'Caminero et al. 2019, Polymers 11, 799 (doi 10.3390/polym11050799), tables 3 and 5, CC BY'


def _knob(default, meaning, basis):
    return {'default': default, 'meaning': meaning, 'basis': basis}


def _plastic(name, product, strengths, source, samples=None, creep=(), prints=None, missing=(), notes='', prior=False,
             angles=None):
    return dict(name=name, display_name=product + ', printed', material_ref='pla', product=product, strengths_json=json.dumps(strengths),
                creep_json=json.dumps(list(creep)), angles_json=json.dumps(angles or {}), print_json=json.dumps(prints or {}), samples=samples,
                not_stated_json=json.dumps(list(missing)), source=source, is_prior=prior, provenance_id=PROV, notes=notes)


_SAME = dict(layer_mm=0.2, infill_pct=100, infill='lines at 45 degrees', nozzle_c=210)
_NO = ['shear', 'crushing', 'time to break under steady load']
SEED_PLASTICS = [
    _plastic('mpp-pla-%s' % n, p, dict(pull_flat=x, pull_edge=y, pull_standing=z), BRANDS, 5, prints=_SAME, missing=_NO)
    for n, p, x, y, z in (('prusament', 'Prusament PLA', 40.7, 52.8, 34.8), ('devil-design', 'Devil Design PLA', 48.2, 57.5, 29.5),
                          ('sunlu', 'Sunlu PLA', 43.0, 46.2, 29.2), ('c-tech', 'C-Tech PLA', 48.2, 53.1, 31.3),
                          ('verbatim', 'Verbatim PLA', 39.0, 48.5, 31.0), ('tronxy', 'Tronxy PLA', 44.7, 49.6, 29.5),
                          ('plasty-mladec', 'Plasty Mladec PLA', 42.0, 53.4, 34.2), ('gembird', 'Gembird PLA', 41.1, 51.5, 27.1))] + [
    _plastic('mpp-pla-formfutura%s' % n, 'FormFutura Premium PLA' + w, dict(pull_along_strands=a, pull_across_strands=b, pull_standing=c,
                                                                           shear_in_layer=s, shear_between_layers=t), LI, 6, prints=dict(
        layer_mm=0.2, line_mm=0.8, line_distance_mm=q, infill_pct=100, infill='one direction', nozzle_c=210, speed_mm_s=45),
        missing=['crushing', 'time to break under steady load'], prior=True, angles=dict(
            angles_deg=[0, 15, 30, 45, 60, 75, 90], turned_in_layer_mpa=e, turned_across_layers_mpa=f, pieces=6, read='off figure 14, '
            'within about 0.3 MPa'), notes='Strengths by a yield rule fitted to the bars pulled at angles; the shear figures were not '
                                           'tested by shearing.')
    for n, w, a, b, c, s, t, q, e, f in (
        ('', '', 47.7, 35.8, 30.7, 25.5, 22.1, 0.8, [44.5, 46.6, 41.8, 39.1, 37.9, 37.5, 35.1], [49.5, 45.2, 42.4, 36.3, 34.6, 29.4, 30.9]),
        ('-overlapped', ', lines overlapped by 0.05 mm', 48.8, 38.9, 34.1, 29.4, 23.6, 0.75, [46.6, 47.4, 48.1, 44.5, 41.4, 40.4, 38.7],
         [49.8, 48.9, 45.0, 38.6, 36.4, 35.6, 34.5]))] + [
    _plastic('mpp-pla-%s' % n, p, dict(pull_flat=a, pull_edge=b, pull_standing=c, shear_between_layers=t), CAMINERO, 5, prints=dict(
        layer_mm=0.12, nozzle_mm=0.4, nozzle_c=210, infill_pct=100, printer='BQ WitBox'), missing=['crushing', 'time to break under steady '
                                                                                                     'load'],
        notes='Shear between layers tested on short bars (ASTM D2344), %s.' % w)
    for n, p, a, b, c, t, w in (('smartfil', 'Smartfil PLA', 49.5, 66.5, 26.1, 14.5, '14.5 +- 0.61 MPa'),
                                ('smartfil-3d850', 'Smartfil PLA 3D850', 52.9, 67.3, 27.8, 14.8, '14.8 +- 0.74 MPa'))] + [
    _plastic('mpp-pla-bcn3d', 'BCN3D PLA', dict(crush_flat=26.87), PASTOR, 6, prints=dict(layer_mm=0.1, infill_pct=90, nozzle_c=205),
             missing=['pull', 'shear', 'time to break under steady load']),
    _plastic('mpp-pla-molina', 'PLA, product not named', {}, MOLINA, 1, creep=[
        dict(stress_mpa=10.0, hours=723.16, temperature_c=30, direction='along'), dict(stress_mpa=20.0, hours=52.84, temperature_c=30, direction='along'),
        dict(stress_mpa=30.0, hours=1.11, temperature_c=30, direction='along'), dict(stress_mpa=20.0, hours=5.57, temperature_c=30, direction='45 degrees')],
        prints=dict(layer_mm=0.25, nozzle_mm=0.4, nozzle_c=195, infill_pct=100), missing=['short-time strength', 'its product'],
        notes='One piece at each stress. Another laboratory (Polymers 2020, 12, 2962, CC BY) broke all 39 pieces at 15 MPa and 25 C '
              'within 1.2 to 2.3 h, far sooner than this law says; its table is odd (time is 12 times rate in most rows), so it is '
              'not used, but it is a warning.'),
    _plastic('mpp-insignia-pla-red', 'Insignia NS-3FSPLA2RD (PLA, red)', {}, 'the box: nozzle 190 to 230 C, bed 25 to 60 C', prints={},
             missing=['every strength: no figure of its maker was found'], prior=True, notes='A filament on hand; read off a photo of the box.'),
    _plastic('mpp-insignia-plaplus-white', 'Insignia NS-3FSPLAP2WH (PLA+, white)', {}, 'the box: nozzle 190 to 230 C, bed 25 to 60 C',
             prints={}, missing=['every strength: no figure of its maker was found'], prior=True,
             notes='A filament on hand. Tough grades of one maker creep less but are weaker at first (doi 10.5545/sv-jme.2022.191); '
                   'whether this one does is not known.')]

SEED_TESTS = [
    dict(name='mpt-m12-%s-tightening' % w, plastic_ref='', d_mm=12.0, pitch_mm=1.75, way=w, loaded_by='tightening',
         results_json=json.dumps(r), print_json=json.dumps({'printer': 'Zortrax M200, default settings', 'infill and walls': 'not stated'}),
         source=ERALIEV, is_prior=False, provenance_id=PROV, notes='Clamp force at which the bolt failed, read off the figure; hexagon '
                                                                   'head, printed bolt and nut.' + n)
    for w, r, n in (('lying', [3100.0, 3300.0, 3700.0], ''), ('standing', [710.0, 780.0], ' Two points can be told apart of three.'))]

SEED_RULES = [dict(
    name='mpr-solid-lying', display_name='Printed screws, solid, lying where they pull', is_default=True,
    parameters_json=json.dumps({
        'plastic': _knob('', 'MechPrintedPlastic (blank = the lowest of every figure held)', 'the safe side'),
        'way': _knob('lying', 'lying | standing', 'a lying M12 stood 3100 N where a standing one broke at 710: ' + ERALIEV),
        'pin_gap_mm': _knob(0.2, 'a printed pin is made this much thinner than its hole, on the diameter', 'KNOB: slides in by hand; the first print will say'),
        'pin_gap_cut_mm': _knob(0.05, 'the same for a turned pin', 'KNOB'),
        'pin_tip_of_size': _knob(0.3, 'how much a pin tapers at its point / its size', 'KNOB: as the pegs of jgn-pin-inserter'),
        'gap_mm': _knob(0.3, 'gap between screw and nut on the diameter', 'KNOB: pins of eight brands went freely into holes 0.1 to '
                        '0.3 mm wider (' + BRANDS.replace('table 2', 'fit test') + '); no test of printed M6 or M8 threads was found'),
        'walls': _knob(99, 'lines round the infill (99 = solid)', 'KNOB: a screw this small should be solid'),
        'line_mm': _knob(0.4, 'width of a printed line', 'a 0.4 mm nozzle'),
        'infill': _knob(1.0, '0 to 1', 'KNOB: solid, as part infill was not tested in screws'),
        'infill_share': _knob(0.5, 'what part of its own share an infill carries', 'KNOB: no test of small round bodies was found'),
        'notch_lying': _knob(1.2, 'what the thread\'s root takes off the core\'s strength', 'KNOB: with the lowest brand the model then '
                             'gives 2.1 kN where the M12 test\'s weakest piece stood 3.1'),
        'notch_standing': _knob(3.0, 'the same across the layers', 'FITTED to the M12 test: 0.65 kN against 0.71 for its weakest'),
        'friction': _knob(0.12, 'PLA on PLA', 'static, printed on printed: core material pla (Santana et al.). The low side raises most '
                          'clamp per torque, so it gives the least torque to break'),
        'head_of_size': _knob(2.0, 'head diameter as a multiple of the thread', 'KNOB'),
        'head_height_of_size': _knob(1.1, 'head height as a multiple of the thread', 'KNOB: leaves a floor under the recess'),
        'recess_of_size': _knob(1.0, 'hexagon recess across flats as a multiple of the thread', 'KNOB: as wide as the thread, since the '
                                'soft recess is what a steel bit ruins; 6 and 8 mm bits exist'),
        'recess_depth_of_size': _knob(0.5, 'its depth', 'KNOB'),
        'engaged_of_size': _knob(1.5, 'engaged thread length as a multiple of the thread', 'KNOB: about three times what equals the core, '
                                 'as printed flanks are rough and the first turns are poor'),
        'margin_short': _knob(2.0, 'margin on breaking loads and torques', 'KNOB, PROVISIONAL'),
        'margin_long': _knob(2.0, 'margin on the stress carried for years', 'KNOB, PROVISIONAL: the law is stretched far past its tests'),
        'use_at_most': _knob(0.75, 'share of the allowance a part may use where life matters: the rest is room, on top of the margin',
                             'Dustin 2026-12-30: "Give extra room to ensure longevity and to account for other situations". KNOB: a third more '
                             'load than planned before the margin is touched'),
        'nut_least_of_size': _knob(0.5, 'least height of a nut / size', 'KNOB: thinner has too few turns to start on and hold straight'),
        'nut_most_of_size': _knob(1.5, 'most height of a nut / size', 'KNOB: turns further in carry little'),
        'angle_gain_worth': _knob(1.2, 'an angle off the strong direction is suggested only if it uses this many times less than along it',
                                   'KNOB: smaller gains are inside what the untested model can be wrong by'),
        'years': _knob(10.0, 'how long is long', 'KNOB: the life wanted of the furniture'),
        'warmest_c': _knob(30.0, 'the warmest the steady load is judged for', 'the temperature of the only tests to breaking: ' + MOLINA),
        'grain_steady': _knob(dict(along_h=52.84, at_45_h=5.57, stress_mpa=20.0), 'time to break under the same steady stress with '
                              'strands along the pull and at 45 degrees to it', MOLINA + ', one piece each: under steady load the grain '
                              'counts for more than in a short pull'),
        'nut_flats_of_size': _knob(2.0, 'a printed nut\'s width across flats as a multiple of the thread', 'KNOB: leaves a wall of about '
                                   'half the thread size'),
        'nut_height_of_size': _knob(1.25, 'its height', 'KNOB: more than twice what equals the screw\'s core'),
        'bed_flat': _knob(True, 'screws printed lying get one flat along head and thread, so that they need no supports',
                          'Dustin 2026-12-30: "yes use the flat sided screw make sure that option is configurable in the generator"'),
        'bed_flat_of_depth': _knob(0.6, 'how much of the thread\'s depth a bed flat takes off', 'KNOB: wide enough to stick to the bed (2.6 mm on '
                                   'an M6), and the core stays whole'),
        'recess_wall_lines': _knob(1.5, 'lines of plastic between the recess and a bed flat', 'KNOB'),
        'peg_of_size': _knob(0.375, 'a locking peg\'s diameter as a multiple of the thread', 'KNOB: 3 mm for M8, about seven lines'),
        'peg_depth_of_head': _knob(0.8, 'how deep a peg sits along the head, as a share of its height', 'KNOB'),
        'rim_slots': _knob(2, 'slots in the head\'s rim, evenly round it', 'Dustin 2026-12-30: "just have 2 slots so you ensure the axis you '
                           'want is where you want it before it is secured". They lie in the plane of the screw\'s layers, so they mark its '
                           'strong direction; half a turn round is the same grain'),
        'peg_play_mm': _knob(0.15, 'play of a peg in its hole and slot together', 'KNOB: pins of eight brands went freely into holes 0.1 to '
                             '0.3 mm wider; measure it on a print'),
        'height_error_mm': _knob(0.1, 'how far a printed seat, head and thread start may be off together along the axis', 'KNOB: half a '
                                      'layer of 0.2 mm; measure it on a print'),
        'tests_wanted': _knob([
            dict(piece='M8 pair with two rim slots and two 3 mm pegs', test='set the screw, put both pegs in, tighten the nut until something '
                 'gives', count=3, gives='what the pegs hold', replaces='the pegs\' figure'),
            dict(piece='the same screw without a nut that can be turned: ten marked screws in ten threaded seats', test='tighten to the '
                 'allowed torque, read the angle each stops at', count=10, gives='how far from its axis a turned screw stops', replaces='the '
                 '0.1 mm height error'),
            dict(piece='flat bars as below, printed with the pull at 0, 45 and 90 degrees to the strands, and standing at 0, 45 and 90 '
                 'degrees to the bed', test='pull until they break', count=3, gives='the grain of this filament', replaces='the grain of '
                 'another product, lowered'),
            dict(piece='flat bar 110 x 10 x 4 mm, one printed flat and one on edge', test='lay it on two rests 82 mm apart, hang 0.5 kg '
                 'from the middle, note the sag after 1 min, 1 h, 1 day, 1 week, 1 month', count=2, gives='stiffness left after long '
                 'load', replaces='nothing held: the drawer floor needs 381 MPa'),
            dict(piece='block 10 x 10 x 10 mm, flat and on its side', test='stand 7 kg (0.7 MPa) on it for a month, measure its height',
                 count=2, gives='steady pressing', replaces='taking pressing as pulling'),
            dict(piece='flat bar 110 mm long, neck 5 x 2 mm over 50 mm, printed flat, solid', test='pull until it breaks', count=5,
                 gives='strength along the layers', replaces='the borrowed 39 MPa'),
            dict(piece='the same bar printed standing', test='pull until it breaks', count=5, gives='strength across the layers',
                 replaces='the borrowed 27.1 MPa'),
            dict(piece='the flat bar', test='hang 15 kg (15 MPa) and 10 kg (10 MPa) from it at a steady room temperature, note the time it '
                 'breaks', count=3, gives='time to break: about 6 days and 30 days if it is like the published PLA', replaces='the law of '
                 'time to break'),
            dict(piece='the standing bar', test='hang 5 kg (5 MPa), then 3 kg on a second set', count=3, gives='steady load across the '
                 'layers, for which no test was found', replaces='the halving across layers'),
            dict(piece='an M8 pair as this rule draws it, screw lying', test='tighten with a torque wrench or a known weight on an arm '
                 'until it breaks', count=5, gives='breaking torque', replaces='the whole model of this screw'),
            dict(piece='the M8 pair', test='tighten to the allowed torque, turn it loose after 1 day and after 30 days, note the torque',
                 count=3, gives='what is left of the clamp', replaces='counting no clamp at all')],
            'test pieces that would replace borrowed figures', 'each fits a 116 x 116 x 115 mm printer')}),
    basis='printed_screw; ' + ERALIEV, is_prior=True, provenance_id=PROV, notes='')]


def _way(name, display, how, acts, gain, costs, printer, advice, source, patent='', notes=''):
    return dict(name='mps-' + name, display_name=display, how=how, acts_on=acts, gain_json=json.dumps(gain), costs=costs,
                plain_printer=printer, patent=patent, advice=advice, source=source, is_prior=False, provenance_id=PROV, notes=notes)


def _g(a, b, test, unit='mpa'):
    return {'from_' + unit: a, 'to_' + unit: b, 'change': round(b / a - 1.0, 3), 'test': test}


_FLEX = 'Kuznetsov et al. 2018, Polymers 10, 313 (doi 10.3390/polym10030313), CC BY'
_DESK = 'Kuznetsov et al. 2019, Materials 12, 2071 (doi 10.3390/ma12132071), CC BY'
SEED_STRATEGIES = [
    _way('strands-along-pull', 'Lay the part so the pull runs along the strands', 'Turn the part on the bed, and the line direction in the '
         'slicer, until the pull at its critical point runs along the lines (mech-print-lay finds the way).', 'any',
         _g(26.1, 49.5, 'pulled standing against flat'), 'sometimes supports, or the part in two pieces', 'yes', 'use: the largest gain there '
         'is, for nothing', CAMINERO),
    _way('screws-lying', 'Print screws and pegs lying down', 'Axis in the bed\'s plane, solid, lines along the axis.', 'any',
         _g(710.0, 3100.0, 'M12 bolts tightened until they broke, weakest pieces', 'n'), 'a rougher thread on the underside', 'yes', 'use',
         ERALIEV),
    _way('wide-lines', 'Wider lines at the same layer height', 'A 0.8 mm nozzle, or lines much wider than high (nozzle over layer height 2 to '
         '4).', 'across layers', _g(50.8, 66.8, 'bending of standing tubes, 0.4 against 0.8 mm nozzle, 0.2 mm layers'), 'coarser detail; '
         'threads need the fine nozzle', 'yes', 'use on plates and drawers', _FLEX),
    _way('thin-layers', 'Thinner layers', '0.1 mm in place of 0.2 mm with a 0.4 mm nozzle.', 'across layers', _g(50.8, 59.9, 'bending of '
         'standing tubes'), 'twice the time', 'yes', 'use on small parts that must stand, such as threads', _FLEX),
    _way('line-overlap', 'Lines overlapped by 0.05 mm', 'Line distance a sixteenth less than line width (0.75 for 0.80 mm), or a few percent '
         'more flow.', 'across layers', _g(30.9, 34.5, 'bars pulled standing'), 'about 5 % more plastic', 'yes', 'use', LI),
    _way('hot-no-fan', 'Hotter nozzle, fan off', '250 C with no fan in place of 210 C with full fan.', 'across layers',
         dict(from_n=1026.0, to_n=1596.0, change=0.556, test='a printed part; four other shapes gave -13, +53, +64 and +32 %'),
         'overhangs droop; one shape got weaker', 'yes', 'try on plain shapes; the boxes of the filaments on hand say 230 C at most', _DESK),
    _way('extra-flow-where-needed', 'Hotter, no fan and up to 130 % flow only where it is critical', 'Settings changed by height in the '
         'slicer.', 'across layers', _g(1026.0, 2139.0, 'the same printed part', 'n'), 'some percent more plastic, swollen faces there', 'yes',
         'try', _DESK),
    _way('stitching', 'Plugs of plastic across the layers', 'Short channels left through several layers and filled by the nozzle.', 'across '
         'layers', _g(6.77, 24.65, 'bars pulled standing, against 60 % infill'), '14 % more time; 6 % weaker along the strands; not in thin '
         'walls', 'with scripts', 'not used: a patent on it may be in force', 'J. Manuf. Mater. Process. 2025, 9, 97, CC BY',
         patent='a 2018 application (US 2018/0311891) is given as abandoned; US 10,471,702 on filling gaps under a sealed nozzle as in force to '
                '2037: check first'),
    _way('brick-layers', 'Walls offset by half a layer, like bricks', 'Every other wall printed half a layer higher.', 'across layers',
         dict(from_mpa=18.25, to_mpa=22.28, change=0.221, test='0.28 mm layers; at 0.16 mm layers no gain (-1 %)'), 'post-processing scripts',
         'with scripts', 'not used: patented', 'J. Manuf. Mater. Process. 2024, 8, 295, '
         'CC BY', patent='US 11,813,789 and US 11,331,848, given as in force to 2040'),
    _way('tilt-45', 'Tilting the part 45 degrees on the bed', 'The part stands on supports at 45 degrees.', 'across layers',
         _g(49.5, 36.3, 'pull at 45 degrees to the layers against along them'), 'supports, time', 'yes', 'avoid as a cure: it only trades; under '
         '30 degrees keeps most of the strength', LI, notes='At part infill a 45 degree bar was the weakest of all (doi 10.3390/engproc2026157045).'),
    _way('annealing', 'Baking the printed part', 'About 100 C in packed salt for hours.', 'across layers', _g(30.05, 30.01, 'bars pulled '
         'standing'), 'an oven; parts shrink 1 to 2 % and swell in height', 'yes', 'avoid for this: no gain across the layers (it does '
         'raise impact strength), and threads lose their fit', 'Materials 2026, 19, 4977 (doi 10.3390/ma19234977), CC BY')]

SEEDS = {'MechPrintStrategy': SEED_STRATEGIES, 'MechPrintedPlastic': SEED_PLASTICS, 'MechPrintedScrewTest': SEED_TESTS, 'MechPrintedScrewRule': SEED_RULES}

_COMMON = {'plastic': 'MechPrintedPlastic (blank = the lowest of every figure held)', 'way': 'lying | standing',
           'walls': 'lines round the infill (99 = solid)', 'infill': '0 to 1', 'gap_mm': 'gap on the diameter',
           'years': 'how long the steady load stays', 'warmest_c': 'the warmest it gets', 'rule': 'MechPrintedScrewRule'}
ANALYSES = [
    ('mech-printed-screw', 'printed_screws:printed_screw', dict({
        'd_mm': 'thread size, e.g. 8', 'pitch_mm': 'pitch (blank = coarse)', 'length_mm': 'length under the head', 'engaged_mm': 'thread '
        'engaged in the nut', 'recess_mm': 'hexagon recess across flats', 'pull_n': 'steady pull it must carry (optional)',
        'lean_deg': 'printed with its axis this far up from the bed, 0 to 90 (blank = by way)', 'bed_flat': 'yes | no: one flat along head '
        'and thread so that it prints lying with no supports (blank = the rule: yes for lying)', 'flat_depth': 'share of the thread\'s depth the '
        'flat takes off, 0 to 1 (blank = the rule)',
        'file': 'yes | no (default): with a file of the screw', 'form': 'glb (default) | stl, in mm', 'detail': 'preview | fine | print'}, **_COMMON),
     'A screw printed in plastic: the torque it may be tightened to, the pull it takes for minutes and for years, how it gives way, '
     'the thread it must engage, the bit that turns it, and which figures were borrowed from another product. Clamp force is never '
     'counted on. MODEL, held against published breaking tests.'),
    ('mech-printed-screw-table', 'printed_screws:printed_screw_table', dict({
        'sizes': 'JSON [[size, pitch], ...] (blank = M6 and M8 coarse, M10)', 'ways': 'JSON list (blank = both)', 'bed_flat': 'yes | no '
        '(blank = the rule)', 'flat_depth': 'as mech-printed-screw'},
        **{k: v for k, v in _COMMON.items() if k != 'way'}),
     'Printed screws side by side over sizes and ways of printing: allowed torque, allowed pull for minutes and years, least engaged '
     'thread, recess.'),
    ('mech-print-lay', 'print_layout:print_lay', {
        'points': 'JSON [{point, xx, yy, zz, xy, yz, zx, signed: true if the shears\' signs are known}] MPa, pull positive, in the '
                  'part\'s own frame', 'faces': 'faces it can lie on: +x -x +y -y +z -z, comma between (blank = all)',
        'hours_a_day': 'how long a day the load is on (blank = all day and night)',
        'pattern': 'along | crossed | outline (blank = all three)', 'steady': 'yes (default): the load stays for years | no',
        'tilt': 'yes (default): also try every tilt', 'plastic': 'MechPrintedPlastic', 'years': '', 'warmest_c': '',
        'rule': 'MechPrintedScrewRule'},
     'Which way to lay a printed part and its strands, from the stresses at its critical points: every face and strand pattern with '
     'the share of strength used and the point that decides, and what tilting it on the bed would add.'),
    ('mech-print-angle-curve', 'print_layout:print_angle_curve', {
        'plastic': 'MechPrintedPlastic', 'steady': 'yes | no (default)', 'years': '', 'warmest_c': '', 'rule': 'MechPrintedScrewRule'},
     'Strength against the angle between pull and grain, across the layers and within them, beside the bars somebody pulled at angles.'),
    ('mech-printed-nut', 'print_layout:printed_nut', {
        'd_mm': 'thread size', 'pitch_mm': 'blank = coarse', 'shape': 'hex (default) | square: goes straight into a slot and cannot be put in turned', 'outer_mm': 'across flats, or the wall\'s thickness a hole is in',
        'height_mm': 'height, or the thread\'s length in a wall', 'gap_mm': 'gap on the diameter', 'plastic': 'MechPrintedPlastic',
        'file': 'yes | no (default): draw the nut', 'form': 'glb (default) | stl, in mm', 'detail': 'preview | fine | print',
        'rule': 'MechPrintedScrewRule'},
     'A printed nut or threaded hole, running through the layers or along them: does its thread shear or its wall split, at what pull, '
     'and is it stronger than the screw that goes in.'),
    ('mech-screw-clocking', 'screw_clock:screw_clocking', {
        'd_mm': 'thread size', 'pitch_mm': 'blank = coarse', 'side_n': 'side push on the screw (optional)', 'slots': 'slots in the rim (blank = 2)', 'pattern': 'along (default) | '
        'crossed: the strands of the screw', 'steady': 'yes (default) | no', 'plastic': 'MechPrintedPlastic', 'file': 'yes | no (default): '
        'draw the slotted screw', 'detail': 'preview | fine | print', 'length_mm': '', 'rule': 'MechPrintedScrewRule'},
     'Setting a printed screw\'s axis with two pegs in its rim before it is secured, then tightening its nut: what the axis is worth '
     'against a pull and a side push, how exactly the pegs set it, what they hold, and what goes wrong when the screw itself must be '
     'turned.'),
    ('mech-grain-stitch', 'screw_clock:grain_stitch', {
        'd_mm': 'thread size', 'pitch_mm': 'blank = coarse', 'area_mm2': 'area of the weak section between layers', 'count': 'screws or pegs '
        'through it', 'steady': 'yes (default) | no', 'plastic': 'MechPrintedPlastic', 'rule': 'MechPrintedScrewRule'},
     'Screws printed lying, driven across a part\'s layers to hold them together: what the section takes with and without them, the '
     'plastic their holes remove counted.'),
    ('mech-print-strategies', 'print_layout:print_strategies', {
        'acts_on': 'across layers | along strands | round holes (blank = all)', 'plain_printer': 'yes: only what an ordinary printer does',
        },
     'Ways of using or getting round the grain of a print, by the gain somebody measured, with cost, equipment and advice. Anything a '
     'patent may stand on is kept out and only named, with its patent: open or expired only.')]
