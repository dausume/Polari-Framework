"""
@module mech_fasteners.mech_fasteners_seed

Drives, shanks, bits, screw builds and the generator's settings (arc mfn, Dustin 2026-12-30). Every dimension names where it
was read; what no open source gives is listed as not stated. The hard materials come from custom/hard_materials.
"""
import json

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


SEED_DRIVES = [_hex(s) for s in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0)] + [
    _lobe(6, 1.75, 1.27, 0.775, 0.132, ''), _lobe(8, 2.40, 1.75, 1.0, 0.190, ''),
    _lobe(10, 2.80, 2.05, 1.142, 0.229, ''), _lobe(15, 3.35, 2.40, 1.2, 0.267, ' (marked there as interpolated)'),
    _lobe(20, 3.95, 2.85, 1.4, 0.305, ' (marked there as interpolated)'), _lobe(25, 4.50, 3.25, 1.61, 0.375, ''),
    _lobe(30, 5.60, 4.05, 2.22, 0.451, ''),
    _phillips(1, 0.050, 0.0380, 0.018, 138.0, 104.0, 7.0, 0.0394, 0.0202),
    _phillips(2, 0.090, 0.0578, 0.033, 140.0, 92.0, 5.75, 0.0606, 0.0434),
    _phillips(3, 0.150, 0.0950, 0.080, 146.0, 92.0, 5.75, 0.0983, 0.0826)]

SEED_SHANKS = [
    dict(name='mbs-hex-6.35-ring-groove', display_name='1/4 inch hexagon with a ring groove (form E 6.3)', across_flats_mm=6.35,
         groove_d_mm=4.7, groove_width_mm=1.0, groove_from_end_mm=9.5, chamfer_mm=0.5,
         dim_sources_json=json.dumps({'across_flats_mm': WIKI + ': 6.29 to 6.35; US 6,352,011 (expired): 0.248 to 0.250 in.',
                                      'groove_d_mm': WIKI, 'groove_width_mm': WIKI + ' (about 1); US 6,352,011: about 1/16 in.',
                                      'groove_from_end_mm': WIKI + '; US 6,352,011: 3/8 in.',
                                      'chamfer_mm': 'KNOB: the source shows 1.5 mm at about 30 degrees'}),
         not_stated_json='[]', source=WIKI, is_prior=False, provenance_id=PROV,
         notes='The groove\'s sides are drawn at 45 degrees; the source shows a radius of 2.4 mm.'),
    dict(name='mbs-hex-6.35-notch', display_name='1/4 inch hexagon with corner notches (form C 6.3)', across_flats_mm=6.35,
         groove_d_mm=6.7, groove_width_mm=0.0, groove_from_end_mm=8.2, chamfer_mm=0.5,
         dim_sources_json=json.dumps({'across_flats_mm': WIKI, 'groove_d_mm': WIKI, 'groove_from_end_mm': WIKI,
                                      'groove_width_mm': WIKI + ': a V of 80 to 120 degrees, drawn at 90',
                                      'chamfer_mm': 'KNOB: the source shows 1.5 mm at about 30 degrees'}),
         not_stated_json='[]', source=WIKI, is_prior=False, provenance_id=PROV, notes='')]


def _bit(drive, tip_len, shank='mbs-hex-6.35-ring-groove', shank_len=25.0, neck=None, neck_len=None,
         material='tool-steel-s4', condition='quenched-tempered-175C'):
    return dict(name='mbit-%s' % drive[4:], display_name='Driver bit, %s' % drive[4:], drive_ref=drive,
                tip_gap_mm=0.0 if '-hex-' in drive else None,
                tip_length_mm=tip_len, neck_d_mm=neck, neck_length_mm=neck_len, shank_ref=shank, shank_length_mm=shank_len,
                material_ref=material, material_condition=condition,
                dim_sources_json=json.dumps({'tip_gap_mm': 'hexagon: none, the key size is already under the socket\'s width; '
                                                          'others: the generator\'s setting',
                                             'tip_length_mm': 'DESIGN CHOICE: deeper than the deepest recess of its size',
                                             'neck_d_mm': 'DESIGN CHOICE: just wider than the tip\'s points',
                                             'shank_length_mm': 'the least of form E 6.3: ' + WIKI}),
                basis='material: silicon-manganese steel, no chromium or molybdenum. Its hard end is the only state with a '
                      'strength figure; bits are usually tempered softer and tougher, and no figure is held for that',
                is_prior=True, provenance_id=PROV, notes='')


SEED_BITS = [_bit('mdg-hex-2', 6.0), _bit('mdg-hex-2.5', 6.0), _bit('mdg-hex-3', 8.0), _bit('mdg-hex-4', 8.0),
             _bit('mdg-hex-5', 8.0), _bit('mdg-six-lobe-10', 3.0, neck=3.4, neck_len=5.0),
             _bit('mdg-six-lobe-20', 3.0, neck=4.6, neck_len=5.0), _bit('mdg-six-lobe-25', 3.0, neck=5.2, neck_len=5.0),
             _bit('mdg-phillips-1', 4.0), _bit('mdg-phillips-2', 4.0)]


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
        'drive_mouth_d_mm': 'phillips: across the wings at the head\'s surface'}, **_OUT),
     'Draw a screw from its row on request: thread, head and recess as one closed solid, with its volume, mass and turning '
     'inertia in its material and a glTF file. Nothing drawn is kept.'),
    ('mech-bit-render', 'bit_render', dict({'bit': 'MechDriverBit'}, **_OUT),
     'Draw a driver bit from its row on request: tip, neck and hexagon shank with its groove as one closed solid, with its '
     'volume, mass and a glTF file. Nothing drawn is kept.'),
    ('mech-bit-torque', 'bit_torque',
     {'bit': 'MechDriverBit', 'materials': 'JSON [[material, condition], ...]; blank = the bit\'s own',
      'generator': _OUT['generator']},
     'The twist a bit\'s tip carries in one or more materials: at first yield and with its whole section yielding. A material '
     'with no stated strength is unknown. MODEL, NOT MEASURED.'),
    ('mech-drive-match', 'drive_match',
     {'bit': 'MechDriverBit', 'screw': 'MechScrewBuild or MechPartVariant', 'torque_nm': 'torque wanted at the screw',
      'least_margin': 'margin wanted on the bit', 'generator': _OUT['generator']},
     'Does this bit turn this screw: same drive, goes in, is held from turning, reaches deep enough, carries the torque, and '
     'is the harder of the two. A check nothing gives a figure for is unknown, not passed.')]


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


SEED_ANALYSES = [dict(name=n, domain='mech_fasteners', callable_ref='mech_fasteners.custom.fasteners:' + fn, description=d,
                      params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc mfn',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
SEEDS = {'MechDriveGeometry': SEED_DRIVES, 'MechBitShank': SEED_SHANKS, 'MechDriverBit': SEED_BITS,
         'MechScrewBuild': SEED_BUILDS, 'MechFastenerGenerator': SEED_GENERATORS}


def _all(rows):
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id', 'is_prior'))) for r in rows]


def _pairs():
    import mech_fasteners.mech_fasteners_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return hard_materials.seed_pairs() + [(k, getattr(b, k), _all(v)) for k, v in SEEDS.items()] + [
        ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES), ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


MECH_FASTENERS_SEED_PAIRS = _pairs()
