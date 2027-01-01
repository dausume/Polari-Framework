"""
@module mech_fasteners.mech_fasteners_seed

Drives, shanks, bits, screw builds and the generator's settings (arc mfn, Dustin 2026-12-30). Every dimension names where it
was read; what no open source gives is listed as not stated. The hard materials come from custom/hard_materials.
"""
import json

from mech_fasteners import mech_fasteners_grain_seed as grains, mech_fasteners_joint_seed as joints, mech_fasteners_printed_seed as printed
from mech_fasteners.custom import hard_materials
from polariNoCode import graph_builder as gb

PROV = 'mfn-1'
IN = 25.4
H28 = 'NBS Handbook H28, 1950 supplement (US government work), '
BOSL2 = 'BOSL2 screw_drive.scad torx_info() @e3d3317 (BSD-2-Clause)'
FWB = 'FreeCAD Fasteners workbench @7e48c4e (LGPL-2.1-or-later), FsData/'
WIKI = 'Wikipedia, Screwdriver bit, shank diagrams (CC BY-SA 4.0)'


def _knob(default, meaning, basis):
    return {'default': default, 'meaning': meaning, 'basis': basis}


def _drive(name, display, kind, size, dims, src, driver=None, missing=(), notes=''):
    return dict(name=name, display_name=display, kind=kind, size_label=size, dims_json=json.dumps(dims),
                driver_dims_json=json.dumps(driver or {}), dim_sources_json=json.dumps(src if isinstance(src, dict) else {
                    k: src for k in dims}), not_stated_json=json.dumps(list(missing)),
                source=src if isinstance(src, str) else '; '.join(dict.fromkeys(src.values())), is_prior=False,
                provenance_id=PROV, notes=notes)


def _hex(s, label=''):
    return _drive('mdg-hex-%g' % s, 'Hexagon key, %g mm' % s, 'hex', label or '%g' % s, {'across_flats_mm': s},
                  'nominal key size: the size IS its width across flats', missing=['limits of the key\'s width'],
                  notes='The socket of a screw is a little wider (its row states it, e.g. 3.06 mm for a 3 mm key).')


def _lobe(n, A, B, H, Re, deep):
    return _drive('mdg-six-lobe-%d' % n, 'Six-lobe, size %d' % n, 'six-lobe', 'T%d' % n,
                  {'across_points_mm': A, 'across_valleys_mm': B, 'lobe_radius_mm': Re, 'depth_mm': H},
                  {'across_points_mm': BOSL2, 'across_valleys_mm': BOSL2, 'lobe_radius_mm': BOSL2,
                   'depth_mm': BOSL2 + deep, 'valley radius': 'not chosen: follows from the arcs meeting tangentially'},
                  missing=['the bit\'s own size and its clearance'],
                  notes='Lobes 26 to 29 % of the radius deep, as US 3,584,667 (1971, expired) describes. The Fasteners '
                        'workbench gives valleys about 0.1 mm smaller for the same size.')


def _phillips(n, G, B, D, base, side, mill, Bd, Dd):
    c = dict(base_flute_deg=base, side_flute_deg=side, milling_deg=mill, wing_deg=26.5)
    r = dict(c, g_mm=G * IN, b_mm=B * IN, flute_width_mm=D * IN, point_deg=28.0)
    d = dict(c, g_mm=G * IN, b_mm=Bd * IN, flute_width_mm=Dd * IN, point_deg=18.0)
    return _drive('mdg-phillips-%d' % n, 'Cross recess type I (Phillips), number %d' % n, 'phillips', 'PH%d' % n, r,
                  H28 + 'table XVII.9 (recess, p. 108) and table XVII.14 (driver, p. 113), inches', driver=d,
                  notes='Nominal figures; the tables give limits of 0.001 to 0.002 in. Recess: G +0.002, D -0.002 in.')


SEED_DRIVES = [_hex(s) for s in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0)] + [
    _lobe(6, 1.75, 1.27, 0.775, 0.132, ''), _lobe(8, 2.40, 1.75, 1.0, 0.190, ''),
    _lobe(10, 2.80, 2.05, 1.142, 0.229, ''), _lobe(15, 3.35, 2.40, 1.2, 0.267, ' (marked there as interpolated)'),
    _lobe(20, 3.95, 2.85, 1.4, 0.305, ' (marked there as interpolated)'), _lobe(25, 4.50, 3.25, 1.61, 0.375, ''),
    _lobe(30, 5.60, 4.05, 2.22, 0.451, ''),
    _phillips(1, 0.050, 0.0380, 0.018, 138.0, 104.0, 7.0, 0.0394, 0.0202),
    _phillips(2, 0.090, 0.0578, 0.033, 140.0, 92.0, 5.75, 0.0606, 0.0434),
    _phillips(3, 0.150, 0.0950, 0.080, 146.0, 92.0, 5.75, 0.0983, 0.0826)]

def _shank(name, display, shape, size, uses, src, groove=None, flat=None, keyway=None, chamfer=0.5, default=False, missing=(),
           notes='', source='', usual=None, prior=False):
    return dict(name=name, display_name=display, shape=shape, size_mm=size, usual_length_mm=usual, chamfer_mm=chamfer, groove_json=json.dumps(groove or {}),
                flat_json=json.dumps(flat or {}), keyway_json=json.dumps(keyway or {}), uses_json=json.dumps(list(uses)),
                is_default=default, dim_sources_json=json.dumps(dict(src, chamfer_mm='KNOB: drawing')),
                not_stated_json=json.dumps(list(missing)), source=source or '; '.join(dict.fromkeys(src.values())), is_prior=prior,
                provenance_id='mfn-2', notes=notes)


SEED_SHANKS = [
    _shank('mbs-hex-6.35-ring-groove', '1/4 inch hexagon with a ring groove (form E 6.3)', 'hex', 6.35,
           ['screwdriver bits, by hand and in drivers'],
           {'size_mm': WIKI + ': 6.29 to 6.35; US 6,352,011 (expired): 0.248 to 0.250 in.',
            'groove': WIKI + ': floor 4.7 across, about 1 wide, middle 9.5 from the end; US 6,352,011: 3/8 in. from the end, '
                             'about 1/16 in. wide'},
           groove=dict(d_mm=4.7, length_mm=1.0, from_end_mm=9.5), default=True, source=WIKI,
           notes='The groove\'s sides are drawn at 45 degrees; the source shows a radius of 2.4 mm.'),
    _shank('mbs-hex-6.35-notch', '1/4 inch hexagon with corner notches (form C 6.3)', 'hex', 6.35,
           ['short screwdriver bits for a magnetic or ring socket'],
           {'size_mm': WIKI, 'groove': WIKI + ': a V of 80 to 120 degrees 6.7 across its floor, 8.2 from the end; drawn at 90'},
           groove=dict(d_mm=6.7, length_mm=0.0, from_end_mm=8.2), source=WIKI)]

A3153 = 'A-A-3153A, Bit, Screwdriver, Male Shank, Hexagonal Tip (US General Services Administration 2002, US government work)'
G660 = 'GGG-W-660A, impact sockets (US federal specification 1973, US government work), table III'
G641 = 'GGG-W-641E, socket wrenches (US federal specification 1975, US government work), table XXVI'
MS157 = 'MS15709C and MS15710C, end mills (US military standards 1981, US government work)'
TC9 = 'TC 9-524, Fundamentals of Machine Tools (US Army 1996, US government work)'
WROUTER = 'Wikipedia, Router (woodworking) (CC BY-SA)'
OWN = 'OUR OWN DESIGN CHOICE'


def _own_flat(d):
    return dict(depth_mm=round(0.1 * d, 3), length_mm=round(0.7 * d, 3), from_end_mm=round(1.0 * d, 3))


def _keyway(d_in, w_in):
    """parallel square key: half the key's height in the shaft, measured at the key's side"""
    d, w = d_in * IN, w_in * IN
    return dict(width_mm=w, depth_mm=w / 2.0 + (d - (d * d - w * w) ** 0.5) / 2.0, length_mm=1.5 * d, from_end_mm=0.9 * d,
                key_height_mm=w)


SEED_SHANKS += [
    _shank('mbs-hex-4', '4 mm hexagon, precision', 'hex', 3.96, ['small precision bits, electronics'],
           {'size_mm': WIKI + ': 3.91 to 3.96'}, usual=20.0, chamfer=0.3),
    _shank('mbs-hex-7.94', '5/16 inch hexagon', 'hex', 7.9375, ['heavier screwdriver bits, nut setters'],
           {'size_mm': A3153 + ', table 1: a shank size of the specification'}, missing=['its groove']),
    _shank('mbs-hex-11.11', '7/16 inch hexagon', 'hex', 11.1125, ['large bits and power impact tools'],
           {'size_mm': A3153 + ', table 1; ' + G660.replace('table III', 'table XXI')}, usual=31.5, missing=['its groove']),
    _shank('mbs-hex-12.7', '1/2 inch hexagon', 'hex', 12.7, ['large keys and bits'],
           {'size_mm': A3153 + ', table 2: a hexagon size of the specification'}, missing=['its groove'])] + [
    _shank('mbs-round-%g' % round(d, 2), '%s round, plain' % n, 'round', d, u, {'size_mm': WROUTER}, chamfer=0.3)
    for d, n, u in ((6.0, '6 mm', ['small router and milling cutters']), (6.35, '1/4 inch', ['small router and milling cutters']),
                    (8.0, '8 mm', ['router and milling cutters']), (9.525, '3/8 inch', ['router and milling cutters']),
                    (10.0, '10 mm', ['milling cutters']), (12.0, '12 mm', ['larger cutters: stiffer, breaks less often']),
                    (12.7, '1/2 inch', ['larger cutters: stiffer, breaks less often']))] + [
    _shank('mbs-round-%g-flat' % round(d, 2), '%s inch round with a flat for a set screw' % n, 'round', d,
           ['end mills of %s inch' % u], {'size_mm': MS157 + ': the shank those cutters have',
                                         'flat': OWN + ': a tenth of the size deep, 0.7 of it long, its middle one size from the end. No open '
                                                       'source gives the flat of a Weldon shank'},
           flat=_own_flat(d), missing=['the flat of a commercial shank'], prior=True)
    for d, n, u in ((9.525, '3/8', '1/8 to 7/16'), (12.7, '1/2', '1/2 to 3/4'), (15.875, '5/8', '5/8 to 13/16'),
                    (19.05, '3/4', '3/4'), (25.4, '1', '1 to 1-1/4'))] + [
    _shank('mbs-round-%g-key' % round(d * IN, 2), '%s inch round with a parallel key' % n, 'round', d * IN,
           ['arbors for bored cutters, driven shafts'], {'size_mm': TC9 + ', table 8-5', 'keyway': TC9 + ', table 8-5: a %g in. '
           'square key; depth worked out (half the key plus the rise of the arc) and equal to the table\'s to 0.001 in.' % w,
           'length of the key': OWN + ': 1.5 times the size'}, keyway=_keyway(d, w))
    for d, n, w in ((0.5, '1/2', 0.125), (0.625, '5/8', 0.1875), (0.75, '3/4', 0.1875), (1.0, '1', 0.25))] + [
    _shank('mbs-square-%g' % round(d * IN, 2), '%s inch square drive' % n, 'square', (lo + hi) / 2 * IN, u,
           {'size_mm': G660 + ': %.3f to %.3f in. across flats, the middle taken' % (lo, hi), 'usual_length_mm': G660,
            'proof': (G641 + ': extension bars proof tested at %g N m' % t) if t else 'none stated'}, usual=L * IN, chamfer=0.3)
    for d, n, lo, hi, L, t, u in ((0.25, '1/4', 0.247, 0.252, 0.29, 56.5, ['small socket wrenches']),
                                  (0.375, '3/8', 0.372, 0.377, 0.42, 136, ['socket wrenches']),
                                  (0.5, '1/2', 0.497, 0.502, 0.58, 395, ['socket wrenches, impact wrenches']),
                                  (0.75, '3/4', 0.747, 0.752, 0.84, 1017, ['heavy socket wrenches']),
                                  (1.0, '1', 0.997, 1.001, 1.06, 1695, ['heavy impact wrenches']))]


def _cutter(name, display, d, flutes, core, helix, length, point, uses):
    k = OWN + ' for the outline: '
    return dict(name=name, display_name=display, d_mm=d, core_mm=round(core * d, 4), flutes=flutes, helix_deg=helix,
                cut_length_mm=length, point_deg=point, land_share=0.25, face_share=0.08, uses_json=json.dumps(uses),
                dim_sources_json=json.dumps({'core_mm': k + '%g of the diameter' % core, 'helix_deg': k + '%g degrees' % helix,
                                             'cut_length_mm': k + 'short, as reach costs stiffness', 'land_share': 'KNOB',
                                             'face_share': 'KNOB', 'point_deg': k if point else 'a flat end'}),
                source=OWN, is_prior=True, provenance_id='mfn-2', notes='Not a cutting geometry: no rake, relief or chip load.')


SEED_CUTTERS = [
    _cutter('mcg-end-mill-3-2f', 'End mill 3 mm, two edges', 3.0, 2, 0.6, 30.0, 9.0, None, ['slots in wood, plastic, aluminium']),
    _cutter('mcg-end-mill-6-2f', 'End mill 6 mm, two edges', 6.0, 2, 0.6, 30.0, 18.0, None, ['slots in wood, plastic, aluminium']),
    _cutter('mcg-end-mill-6-4f', 'End mill 6 mm, four edges', 6.0, 4, 0.7, 30.0, 14.0, None, ['side cutting in harder material']),
    _cutter('mcg-end-mill-12-4f', 'End mill 12 mm, four edges', 12.0, 4, 0.7, 30.0, 26.0, None, ['side cutting in harder material']),
    _cutter('mcg-drill-3.3', 'Drill 3.3 mm', 3.3, 2, 0.3, 28.0, 30.0, 118.0, ['pilot hole for an M4 thread']),
    _cutter('mcg-drill-6', 'Drill 6 mm', 6.0, 2, 0.3, 28.0, 45.0, 118.0, ['holes'])]


def _holder(name, display, grips, by, takes, depth, clamp, uses, src, friction=None, machine='unknown', missing=(), notes='',
            material='tool-steel-s4', condition='quenched-tempered-427C', prior=True):
    return dict(name=name, display_name=display, grips=grips, tightened_by=by, takes_json=json.dumps(takes), depth_mm=depth,
                clamp_json=json.dumps(clamp), friction=friction, measured_json='[]', material_ref=material,
                material_condition=condition, runout_mm=None, uses_json=json.dumps(uses), changed_by_machine=machine,
                dim_sources_json=json.dumps(src), not_stated_json=json.dumps(list(missing) + ['run-out']),
                source='; '.join(dict.fromkeys(src.values())), is_prior=prior, provenance_id='mfn-2', notes=notes)


def _takes(shape, lo, hi=None, needs=''):
    return dict(shape=shape, min_mm=lo, max_mm=hi or lo, needs=needs)


_MU = ('KNOB, the low side: 0.10 for ground steel with a film of oil, for which no open figure was found; degreased steel press '
       'fits measured 0.20 (Lubricants 2024, 12, 371, CC BY)')
_SLIP = ('US 8,851,812 (expired) reports, without its shaft\'s size, slip at up to 25.4 N m for collets tightened with 13.6 N m and '
         '48.6 for 28.2, and 22.0 for a set-screw holder; this model gives 8 to 16 and 16 to 33 on 1/4 to 1/2 in. shafts')

SEED_HOLDERS = [
    _holder('mbh-ring-socket-hex-6.35', '1/4 inch hexagon socket with a ring or magnet', 'form', 'push in, pull out',
            [_takes('hex', 6.29, 6.35)], 10.0, {}, ['hand screwdrivers', 'screwdriving heads'],
            {'takes_json': WIKI, 'depth_mm': OWN + ': under the 11 mm least shank of form C'}, machine='yes',
            missing=['what pulls the bit out'], notes='Torque by the flats alone; only the ring or magnet keeps the bit in.'),
    _holder('mbh-ball-lock-hex-6.35', '1/4 inch hexagon quick-change chuck, ball in the groove', 'form', 'pull back the sleeve',
            [_takes('hex', 6.29, 6.35, 'groove')], 20.0, {}, ['drills and impact drivers', 'screwdriving heads'],
            {'takes_json': WIKI + ' (form E)', 'depth_mm': OWN + ': past the groove, under the 25 mm least shank of form E'},
            missing=['axial force of the ball\'s sleeve'], notes='US 4,692,073 (expired) speaks of up to 0.1 in. of end play.'),
    _holder('mbh-ring-socket-hex-4', '4 mm hexagon socket with a magnet', 'form', 'push in, pull out', [_takes('hex', 3.91, 3.96)], 8.0, {},
            ['precision drivers, electronics'], {'takes_json': WIKI, 'depth_mm': OWN + ': under the 9 mm least shank'}, machine='yes',
            missing=['what pulls the bit out']),
    _holder('mbh-socket-hex-7.94', '5/16 inch hexagon socket', 'form', 'push in', [_takes('hex', 7.87, 7.94)], 16.0, {},
            ['heavier hand and power drivers'], {'takes_json': WIKI + ': 7.87 to 7.93; ' + A3153, 'depth_mm': OWN},
            missing=['what pulls the bit out']),
    _holder('mbh-socket-hex-11.11', '7/16 inch hexagon socket', 'form', 'push in', [_takes('hex', 11.04, 11.12)], 25.0, {},
            ['power impact tools'], {'takes_json': G660.replace('table III', 'table XXI'), 'depth_mm': OWN},
            missing=['what pulls the bit out'])] + [
    _holder('mbh-square-%s' % n, '%s inch square drive socket' % t, 'form', 'push on', [_takes('square', lo * IN, hi * IN)],
            L * IN, {'detent_n': round(lb * 4.448, 1)}, ['socket wrenches'], {'takes_json': G660, 'depth_mm': G660,
                                                                            'detent_n': G660 + ': at least %g lb to pull off' % lb},
            prior=False)
    for n, t, lo, hi, L, lb in (('6.35', '1/4', 0.247, 0.252, 0.265, 1.5), ('9.53', '3/8', 0.372, 0.377, 0.406, 4),
                                ('12.7', '1/2', 0.497, 0.502, 0.531, 6), ('19.05', '3/4', 0.747, 0.752, 0.75, 10),
                                ('25.4', '1', 0.997, 1.001, 1.0, 12))] + [
    _holder('mbh-keyed-chuck-13', 'Three-jaw chuck tightened with a key, to 13 mm', 'friction', 'chuck key',
            [_takes('round', 1.0, 13.0), _takes('hex', 3.0, 13.0)], 22.0,
            {'key_torque_nm': 5.0, 'key_ratio': 4.0, 'key_efficiency': 0.7, 'nut_d_mm': 30.0, 'nut_pitch_mm': 1.5,
             'nut_face_mean_d_mm': 30.0, 'taper_half_deg': 15.0}, ['drills', 'round-shank driver bits', 'pillar drills and lathes'],
            {'takes_json': TC9 + ', p. 4-11: 1/2 in. is a common capacity', 'clamp_json': OWN + ': a 4 to 1 bevel key turning a '
             'M30 x 1.5 ring that drives the jaws along a 15 degree cone, 5 N m by hand', 'friction': _MU}, friction=0.10,
            missing=['the inside of a commercial chuck'], notes='Turns loose under side force and shock: not for milling.'),
    _holder('mbh-collet-10', 'Spring collet chuck closed by a nut, 3 to 10 mm', 'friction', 'nut and two wrenches',
            [_takes('round', 3.0, 10.0)], 25.0, {'nut_torque_nm': 40.0, 'nut_d_mm': 22.0, 'nut_pitch_mm': 1.5,
                                                'nut_face_mean_d_mm': 16.0, 'taper_half_deg': 8.0},
            ['routing and milling spindles', 'CNC drilling'], {'takes_json': OWN + ': one collet per size, as "shank and collet '
            'must match" (' + WROUTER + ')', 'clamp_json': OWN + ': M22 x 1.5 nut at 40 N m, 8 degree half taper', 'friction': _MU,
            'compared with': _SLIP}, friction=0.10, missing=['capacity and nut torque of commercial collets: catalogues disagree']),
    _holder('mbh-collet-20', 'Spring collet chuck closed by a nut, 6 to 20 mm', 'friction', 'nut and two wrenches',
            [_takes('round', 6.0, 20.0)], 35.0, {'nut_torque_nm': 120.0, 'nut_d_mm': 40.0, 'nut_pitch_mm': 1.5,
                                                'nut_face_mean_d_mm': 30.0, 'taper_half_deg': 8.0},
            ['larger milling spindles'], {'takes_json': OWN, 'clamp_json': OWN + ': M40 x 1.5 nut at 120 N m, 8 degree half taper',
                                          'friction': _MU, 'compared with': _SLIP}, friction=0.10,
            missing=['capacity and nut torque of commercial collets: catalogues disagree'])] + [
    _holder('mbh-set-screw-%g' % round(d, 2), 'Bored holder with a set screw on the flat, %s inch' % n, 'set-screw', 'set screw and key',
            [_takes('round', d - 0.02, d, 'flat')], round(1.6 * d, 2), {'screw_torque_nm': q, 'screw_d_mm': m, 'screw_pitch_mm': pt,
                                                                      'screw_point_mean_d_mm': 0.6 * m}, ['end mills: cannot '
            'creep out of the holder'], {'takes_json': MS157, 'depth_mm': OWN, 'clamp_json': OWN + ': an M%g set screw at %g N m' % (
                m, q), 'friction': _MU, 'compared with': _SLIP}, friction=0.10)
    for d, n, m, pt, q in ((9.525, '3/8', 8, 1.25, 10.0), (12.7, '1/2', 10, 1.5, 20.0), (15.875, '5/8', 12, 1.75, 35.0),
                           (19.05, '3/4', 12, 1.75, 35.0), (25.4, '1', 16, 2.0, 80.0))] + [
    _holder('mbh-keyed-bore-%g' % round(d * IN, 2), 'Bore with a parallel key, %s inch' % n, 'key', 'slide on, nut or screw on the end',
            [_takes('round', d * IN - 0.02, d * IN, 'keyway')], round(1.7 * d * IN, 2), {}, ['cutters with a bore', 'gears, pulleys'],
            {'takes_json': TC9 + ', table 8-5', 'depth_mm': OWN}, missing=['what keeps it from sliding off'])
    for d, n in ((0.5, '1/2'), (0.625, '5/8'), (0.75, '3/4'), (1.0, '1'))]


def _bit(drive, tip_len, shank='mbs-hex-6.35-ring-groove', shank_len=25.0, neck=None, neck_len=None,
         material='tool-steel-s4', condition='quenched-tempered-427C', name='', cutter=''):
    return dict(name=name or 'mbit-%s' % drive[4:], display_name='Bit, %s' % (name[5:] or drive[4:]), drive_ref=drive, cutter_ref=cutter, tip_gap_mm=None,
                tip_length_mm=tip_len, neck_d_mm=neck, neck_length_mm=neck_len, shank_ref=shank, shank_size_mm=None,
                shank_length_mm=shank_len, material_ref=material, material_condition=condition,
                dim_sources_json=json.dumps({'tip_length_mm': 'DESIGN CHOICE: deeper than the deepest recess of its size',
                                             'neck_d_mm': 'DESIGN CHOICE: just wider than the tip\'s points',
                                             'shank_length_mm': 'the least of form E 6.3: ' + WIKI}),
                basis='material: silicon-manganese steel, no chromium or molybdenum, tempered to Rockwell C 50, the soft end '
                      'of what a bit\'s specification allows (tougher than the hard end)',
                is_prior=True, provenance_id=PROV, notes='')


SEED_BITS = [_bit('mdg-hex-2', 6.0), _bit('mdg-hex-2.5', 6.0), _bit('mdg-hex-3', 8.0), _bit('mdg-hex-4', 8.0),
             _bit('mdg-hex-5', 8.0), _bit('mdg-six-lobe-10', 3.0, neck=3.4, neck_len=5.0),
             _bit('mdg-six-lobe-20', 3.0, neck=4.6, neck_len=5.0), _bit('mdg-six-lobe-25', 3.0, neck=5.2, neck_len=5.0),
             _bit('mdg-phillips-1', 4.0), _bit('mdg-phillips-2', 4.0),
             # the same tips for a chuck, a collet or a set screw (CNC heads)
             _bit('mdg-hex-3', 8.0, 'mbs-round-6', 30.0, name='mbit-hex-3-round-6'),
             _bit('mdg-hex-5', 10.0, 'mbs-round-10', 35.0, name='mbit-hex-5-round-10'),
             _bit('mdg-six-lobe-20', 3.0, 'mbs-round-6', 30.0, name='mbit-six-lobe-20-round-6'),
             _bit('mdg-phillips-2', 4.0, 'mbs-round-6', 30.0, name='mbit-phillips-2-round-6'),
             _bit('mdg-hex-6', 12.0, 'mbs-round-12.7-flat', 32.0, name='mbit-hex-6-round-12.7-flat')] + [
    _bit('', None, sh, L, name=n, cutter=c, material='tool-steel-w1', condition='quenched-tempered-175C')
    for n, c, sh, L in (('mbit-end-mill-3-round-6', 'mcg-end-mill-3-2f', 'mbs-round-6', 32.0),
                        ('mbit-end-mill-6-2f-round-6', 'mcg-end-mill-6-2f', 'mbs-round-6', 32.0),
                        ('mbit-end-mill-6-4f-round-6', 'mcg-end-mill-6-4f', 'mbs-round-6', 32.0),
                        ('mbit-end-mill-12-round-12.7-flat', 'mcg-end-mill-12-4f', 'mbs-round-12.7-flat', 35.0),
                        ('mbit-drill-3.3-hex', 'mcg-drill-3.3', 'mbs-hex-6.35-ring-groove', 25.0),
                        ('mbit-drill-6-round-6', 'mcg-drill-6', 'mbs-round-6', 35.0))]


def _build(variant, material, condition='', name='', drive='', depth=None, mouth=None, basis='', strength=''):
    return dict(name=name or '%s--%s' % (variant, material), display_name='', variant_ref=variant, drive_ref=drive,
                drive_depth_mm=depth, drive_mouth_d_mm=mouth, material_ref=material, material_condition=condition,
                strength_class=strength, finish_ref='', basis=basis, is_prior=True, provenance_id=PROV, notes='')


SEED_BUILDS = [
    _build('iso4762-M3x10', 'steel_carbon', basis='material as the catalogue family\'s first choice; no class marked'),
    _build('iso4762-M4x10', 'steel_carbon', basis='material as the catalogue family\'s first choice; no class marked'),
    _build('iso4762-M5x10', 'steel_carbon', basis='material as the catalogue family\'s first choice; no class marked'),
    _build('iso4762-M4x10', 'steel_carbon', name='iso4762-M4x10--steel_carbon--six-lobe-20', drive='mdg-six-lobe-20', depth=1.7,
           basis='six-lobe size and depth for an M4 cap head: ' + FWB + 'iso14579def.csv'),
    _build('iso7046-1-M4x12', 'steel_carbon', name='iso7046-1-M4x12--steel_carbon--phillips-2', drive='mdg-phillips-2',
           mouth=4.6, basis='recess number and width for an M4 countersunk head: ' + FWB + 'iso7046def.csv, column mH'),
    _build('iso7046-1-M3x10', 'steel_carbon', name='iso7046-1-M3x10--steel_carbon--phillips-1', drive='mdg-phillips-1',
           mouth=3.2, basis='recess number and width for an M3 countersunk head: ' + FWB + 'iso7046def.csv, column mH')]

SEED_GENERATORS = [dict(
    name='mfg-ring-solid', display_name='Closed stack of rings', is_default=True,
    parameters_json=json.dumps({
        'detail': _knob('preview', 'which of the details below', 'KNOB'),
        'details': _knob({'preview': {'points_round': 48, 'rings_per_pitch': 12},
                          'fine': {'points_round': 96, 'rings_per_pitch': 24},
                          'print': {'points_round': 192, 'rings_per_pitch': 32}},
                         'points round a turn and rings per thread pitch; points a multiple of 48', 'KNOB'),
        'crease_deg': _knob(35.0, 'faces that meet at less than this are shaded as one surface', 'KNOB: display only'),
        'file_limit_bytes': _knob(12000000, 'largest file one answer carries', 'KNOB: the CAD route allows 16 MiB'),
        'bit_gap_mm': _knob(0.03, 'a bit\'s tip is this much smaller than its recess, all round, where its row says nothing',
                            'KNOB: no open source gives a six-lobe bit\'s clearance; US 2,474,994 (expired) speaks of about '
                            '0.001 in. (0.025 mm) for a cross driver'),
        'shank_length_mm': _knob(25.0, 'length of a shank where nothing states one', 'the least of form E 6.3: ' + WIKI),
        'shank_length_of_size': _knob(2.5, 'and at least this many times its size', 'KNOB: room to grip and to stick out'),
        'tip_length_of_size': _knob(2.0, 'length of a driving tip as a multiple of its size where nothing states one, and at '
                                         'least 1.5 times its recess', 'KNOB: deeper than the recess'),
        'bit_materials': _knob([['tool-steel-s4', 'quenched-tempered-427C'], ['tool-steel-w1', 'quenched-tempered-343C'],
                                ['steel_carbon', '']], 'materials tried when a size is asked for, best first',
                               'steels of abundant elements first; ordinary steel to show the difference'),
        'thread_fade_pitches': _knob(1.0, 'pitches over which the thread fades out at the head', 'KNOB: drawing only'),
        'cap_chamfer_of_d': _knob(0.1, 'chamfer of a cap head\'s top edge as a share of the thread size',
                                  'KNOB: the catalogue\'s column v (0.4 mm for M4) is a tenth of the size'),
        'countersunk_deg': _knob(90.0, 'included angle of a countersunk head', 'as the CAD worker\'s builder of iso7046'),
        'socket_end_cone_deg': _knob(120.0, 'included angle of the cone below a hexagon socket', 'KNOB: a drill point'),
        'most_play_deg': _knob(5.0, 'most a tip may turn in its recess before it touches',
                                'KNOB: right pairs of the seeded sizes give 0 to 2.1 degrees, a size too small 6 or more'),
        'least_margin': _knob(1.3, 'first-yield torque of the bit over the torque wanted', 'KNOB, PROVISIONAL: as the arm '
                                                                                         'drive plan\'s'),
        'head_columns': _knob({
            'iso4762': {'dims': {'dk': 'dk_max', 'k': 'k', 'socket_s': 's_mean', 'socket_t': 't'}},
            'iso7380-1': {'dims': {'dk': 'dk', 'k': 'k', 'socket_s': 's_mean', 'socket_t': 't_min'}},
            'iso10642': {'dims': {'dk': 'csh_diam', 'dk_theo': 'dk_theo', 'k': 'csh_height', 'socket_s': 's_mean',
                                  'socket_t': 't'}},
            'iso4026': {'dims': {'socket_s': 's', 'socket_t': 't'}},
            'iso4017': {'dims': {'s': 's', 'k': 'k'}},
            'iso7046-1': {'dims': {'dk': 'dk', 'dk_theo': 'dk_theo', 'k': 'k'}}},
            'which column of a catalogue family\'s dimension row is which dimension of the drawing',
            'the families\' generator_params_json (CAD worker) and their column names')}),
    basis='solid of rings: closed by construction, checked for open edges on every answer', is_prior=True, provenance_id=PROV,
    notes='')]

_OUT = {'material': 'material to take in place of the row\'s', 'condition': 'its condition',
        'detail': 'preview | fine | print', 'file': 'yes (default) | no: leave the glTF file out of the answer',
        'generator': 'MechFastenerGenerator (default: the default one)'}
_A = [
    ('mech-screw-render', 'screw_render', dict({
        'screw': 'MechScrewBuild or MechPartVariant (a catalogue screw)',
        'drive': 'MechDriveGeometry to cut in place of the row\'s recess', 'drive_depth_mm': 'its depth',
        'drive_mouth_d_mm': 'phillips: across the wings at the head\'s surface',
        'bed_flat_mm': 'one flat along head and thread, this far from the axis (blank = the row\'s, else none)'}, **_OUT),
     'Draw a screw from its row on request: thread, head and recess as one closed solid, with its volume, mass and turning '
     'inertia in its material and a glTF file. Nothing drawn is kept.'),
    ('mech-bit-render', 'bit_render', dict({
        'bit': 'MechToolBit (blank = one made on the spot from the figures below)',
        'drive_ref': 'MechDriveGeometry its tip has', 'cutter_ref': 'or MechCutterGeometry, for a bit that cuts',
        'tip_length_mm': '', 'neck_d_mm': 'round neck (blank = none)', 'neck_length_mm': '',
        'shank_ref': 'MechBitShank (blank = the default, the screwdriver hexagon)',
        'shank_size_mm': 'the held size, at will (blank = the shank row\'s own)', 'shank_length_mm': '',
        'save_as': 'keep it as a MechToolBit row of this name'}, **_OUT),
     'Draw a bit on request, from its row or at any size asked, as one closed solid with a glTF file; and say what it can do: '
     'the torque each part takes, and for every holder whether it fits, how firmly it is held and what it is good for.'),
    ('mech-bit-torque', 'bit_torque',
     {'bit': 'MechToolBit', 'materials': 'JSON [[material, condition], ...]; blank = the bit\'s own',
      'generator': _OUT['generator']},
     'The twist a bit\'s tip carries in one or more materials: at first yield and with its whole section yielding. A material '
     'with no stated strength is unknown. MODEL, NOT MEASURED.'),
    ('mech-drive-match', 'drive_match',
     {'bit': 'MechToolBit', 'screw': 'MechScrewBuild or MechPartVariant', 'torque_nm': 'torque wanted at the screw',
      'least_margin': 'margin wanted on the bit', 'generator': _OUT['generator']},
     'Does this bit turn this screw: same drive, goes in, is held from turning, reaches deep enough, carries the torque, and '
     'is the harder of the two. A check nothing gives a figure for is unknown, not passed.'),
    ('mech-bit-holder-check', 'holder_check', dict({
        'bit': 'MechToolBit (blank = one made from the figures below)', 'holder': 'MechBitHolder (blank = all)',
        'torque_nm': 'torque it must hold', 'side_force_n': 'side force at its end', 'least_margin': 'margin wanted'},
        **{k: 'as mech-bit-render' for k in ('drive_ref', 'cutter_ref', 'tip_length_mm', 'neck_d_mm', 'neck_length_mm',
                                             'shank_ref', 'shank_size_mm', 'shank_length_mm')},
        material_ref='material', material_condition='its condition', generator=_OUT['generator']),
     'A bit against the devices that hold bits: does its shank go in and reach deep enough, what torque and pull the grip '
     'keeps, how far the bit sticks out and bends, and whether it is secure for the load asked.'),
    ('mech-bit-size-for', 'bit_size_for', {
        'torque_nm': 'torque the bit must turn with', 'side_force_n': 'side force at its end (0)',
        'reach_mm': 'how far it sticks out, needed with a side force', 'drive_kind': 'hex | six-lobe | phillips: size the tip too',
        'shank_shape': 'hex | round | square (blank = any)', 'materials': 'JSON [[material, condition], ...] (blank = the usual)',
        'least_margin': 'margin wanted', 'generator': _OUT['generator']},
     'From the load to the bit: for each material the smallest standard shank that takes it, whether the usual size is enough, '
     'the exact least size at will, the smallest drive tip, and the holders that keep it.')]


_A = [(n, 'fasteners:' + fn, p, d) for n, fn, p, d in _A] + [('mech-mill-start', 'mill_start:mill_start', {
    'material_kind': 'aluminium | low carbon steel', 'cutter_mm': 'its diameter', 'flutes': 'its edges', 'rpm_most': 'the spindle\'s top speed', 'wide_share': 'how wide the cut is, as a share of the cutter; 1 = a full slot',
    'deep_mm': 'how deep in all, for the number of passes'},
    'Starting values for milling from a published open table, carried over to another cutter, spindle or width of cut by keeping the thickness of the chip. To be tried on scrap.')] + printed.ANALYSES + grains.ANALYSES + joints.ANALYSES


def _solution(name, params, desc):
    sol = name.replace('mech-', 'mech-run-', 1)
    graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': name, 'params': {p: gb.var_src(p) for p in params},
                                                         'resultVariable': 'result'}, outs=[['Return']]),
                        gb.ret('Return', 'result'))
    return dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend',
                definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                contract_json=json.dumps({'description': desc,
                                          'inputs': [{'name': p, 'required': False, 'description': d}
                                                     for p, d in params.items()],
                                          'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                          'executionRights': 'invoker'}))


SEED_ANALYSES = [dict(name=n, domain='mech_fasteners', callable_ref='mech_fasteners.custom.' + fn, description=d,
                      params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc mfn',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
def _mill(name, kind, flutes, lo, hi, w0, w1, deep, cooling, notes=''):
    return dict(name=name, material_kind=kind, cutter_mm=3.175, flutes=flutes, rpm=30000, feed_low_mm_min=lo, feed_high_mm_min=hi, wide_low_share=w0, wide_high_share=w1, deep_mm=deep, slot_deep_share=0.08, slot_basis='NO source: chosen, cautious', cooling=cooling,
                machine='MPCNC, a printed gantry router; coated solid carbide 1/8 inch cutter, 1/4 inch of edge', source='V1 Engineering documentation, "Milling Metal", baseline settings (docs.v1e.com, github.com/V1EngineeringInc/V1EngineeringInc-Docs), read 2026-12-30',
                licence='CC BY-SA 4.0', is_prior=True, provenance_id='mms-1', notes=notes)


SEED_MILL_STARTS = [_mill('mill-al-1fl', 'aluminium', 1, 300, 800, .089, .14, 3.0, 'mist'), _mill('mill-al-2fl', 'aluminium', 2, 850, None, .089, .14, 3.0, 'mist', 'upper feed: "Max"'),
                    _mill('mill-steel-2fl', 'low carbon steel', 2, 900, None, .047, .057, 1.5, '', 'upper feed: "Max"; the width must not be exceeded'), _mill('mill-steel-3fl', 'low carbon steel', 3, 1300, None, .047, .057, 1.5, '', 'upper feed: "Max"')]

SEEDS = {'MechMillStart': SEED_MILL_STARTS, 'MechDriveGeometry': SEED_DRIVES, 'MechCutterGeometry': SEED_CUTTERS, 'MechBitShank': SEED_SHANKS,
         'MechBitHolder': SEED_HOLDERS, 'MechToolBit': SEED_BITS,
         'MechScrewBuild': SEED_BUILDS, 'MechFastenerGenerator': SEED_GENERATORS, **printed.SEEDS, **grains.SEEDS, **joints.SEEDS}


def _all(rows):
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id', 'is_prior'))) for r in rows]


def _pairs():
    import mech_fasteners.mech_fasteners_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return hard_materials.seed_pairs() + [(k, getattr(b, k), _all(v)) for k, v in SEEDS.items()] + [
        ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES), ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


MECH_FASTENERS_SEED_PAIRS = _pairs()
