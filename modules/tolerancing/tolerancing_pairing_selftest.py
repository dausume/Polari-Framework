"""
@module tolerancing.tolerancing_pairing_selftest

arc gdt, gdt-9: a part definition paired with its GD&T. Drawn dimensions under a declared general tolerance, the
printed Gridfinity declarations, the inner-bracket datum pattern, and the pairing status per variant.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_pairing_selftest
"""
import json
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import tol_pairing_checks as P
from tolerancing.custom.tol_checks import capability_tolerance, tol_frame_check
from tolerancing.tolerancing_gdt9_seed import SEED_GDT9_DATUMS, SEED_GDT9_FRAMES, SEED_GDT9_GENERAL
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, SEED_GDT_SOLUTIONS, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== dimensions under a declared general tolerance (synthetic rows) ==')


def mgr(general):
    return NS(objectTables={
        'MechPartFamily': {'f': NS(name='fam', category='frame', standard='')},
        'MechPartVariant': {'v': NS(name='var', family_ref='fam', dims_json='{}')},
        'MechFeature': {
            's': NS(name='var:slot', variant_ref='var', kind='slot', role='rider', key='slot-6',
                    dims_json='{"slot_w": 6, "length": 40, "normal_z": 1, "mystery": 3, "note": "x"}'),
            't': NS(name='var:hole', variant_ref='var', kind='thread', role='female', key='M4x0.7',
                    dims_json='{"d": 4.0, "pitch": 0.7, "depth": 5}')},
        'TolGeneralTolerance': {r.name: r for r in general}, 'TolDatum': {}, 'TolFeatureControl': {},
        'TolSizeTolerance': {}, 'TolThreadTolerance': {}, 'TolProcessCapability': {}})


m0 = mgr([])
d0 = {(x['feature'], x['key']): x for x in P.tol_dimension_limits(m0, variant='var')['results']}
check('no declaration: every drawn length is unknown, never a guessed tolerance',
      d0[('var:slot', 'slot_w')]['verdict'] == 'unknown' and 'no general tolerance is declared' in
      d0[('var:slot', 'slot_w')]['why'])
check('a face normal and a text entry are not dimensions; an unclassified numeric key is unknown, not a length',
      ('var:slot', 'normal_z') not in d0 and ('var:slot', 'note') not in d0
      and d0[('var:slot', 'mystery')]['verdict'] == 'unknown' and 'not classified' in d0[('var:slot', 'mystery')]['why'])
check("a thread's d and pitch are owned by the thread rules; its depth is a general dimension",
      d0[('var:hole', 'd')]['verdict'] == 'owned' and d0[('var:hole', 'pitch')]['verdict'] == 'owned'
      and d0[('var:hole', 'depth')]['verdict'] == 'unknown')
m1 = mgr([NS(name='g', scope='family', scope_ref='fam', iso2768='m', capability_ref='')])
d1 = {(x['feature'], x['key']): x for x in P.tol_dimension_limits(m1, variant='var')['results']}
check('ISO 2768-m declared: slot 6 mm +/- 0.1 (5.9 .. 6.1), length 40 mm +/- 0.3 (39.7 .. 40.3)',
      d1[('var:slot', 'slot_w')]['min_mm'] == 5.9 and d1[('var:slot', 'slot_w')]['max_mm'] == 6.1
      and d1[('var:slot', 'length')]['min_mm'] == 39.7 and d1[('var:slot', 'length')]['max_mm'] == 40.3,
      str(d1[('var:slot', 'length')]))
p1 = P.tol_definition_pairing(m1, variant='var')['parts'][0]
check('declared general tolerance, thread by its standard, no frame: partial, and the missing frame is the named gap',
      p1['status'] == 'partial' and p1['sized'] == {'total': 1, 'limits': 1} and p1['dimensions']['limits'] == 3
      and any('no feature control frame' in g for g in p1['gaps'])
      and any('not classified' in g for g in p1['gaps']), str(p1))
m2 = mgr([NS(name='g', scope='family', scope_ref='fam', iso2768='m', capability_ref='')])
m2.objectTables['MechFeature']['s'].dims_json = '{"slot_w": 6, "length": 40}'
m2.objectTables['TolDatum'] = {'A': NS(name='A', letter='A', part_ref='var', feature_ref='var:slot',
                                       datum_kind='median-plane')}
m2.objectTables['TolFeatureControl'] = {'fr': NS(name='fr', feature_ref='var:hole', characteristic='position',
                                                 zone_mm='0.2', zone_shape='diameter', material_modifier='',
                                                 datum_refs_json='["A"]', size_ref='')}
p2 = P.tol_definition_pairing(m2, variant='var')['parts'][0]
check('with a datum and a position frame that states its zone: paired, no gaps',
      p2['status'] == 'paired' and p2['gaps'] == [] and p2['datums'] == ['A'] and p2['frames'] == {
          'total': 1, 'passing': 1}, str(p2))
m2.objectTables['TolFeatureControl']['fr'].zone_mm = ''
p3 = P.tol_definition_pairing(m2, variant='var')['parts'][0]
check('the same frame without a zone is unknown and the part falls back to partial (a zone is never derived)',
      p3['status'] == 'partial' and any('no tolerance zone' in g for g in p3['gaps']), str(p3['gaps']))
check('a part that is not there is refused', P.tol_definition_pairing(m1, variant='nope')['verdict'] == 'refused')

print('== seed rows over mech\'s catalogue ==')
try:
    import mech.mech_catalog_seed  # noqa: F401
    t, where = capability_tolerance(None, 'process:fdm-print')
    check('the FDM capability the printed parts lean on is a cited number (%s)' % where, t is not None and t > 0)
    for fam in ('gridfinity-bin', 'gridfinity-baseplate', 'gridfinity-lid'):
        d = P.tol_dimension_limits(None, family=fam, limit=100000)
        check('%s: all %d drawn dimensions have limits from the print declaration' % (fam, d['dimensions']),
              d['ok'] and d['dimensions'] > 0 and d['counts'] == {'passes': d['dimensions']}
              and all(abs((x['max_mm'] - x['min_mm']) / 2 - t) < 1e-9 for x in d['results']), str(d.get('counts')))
    cell = P.tol_dimension_limits(None, feature='gridfinity-bin-1x1x3:cell:0,0')['results']
    check('a 42 mm grid cell holds 42 +/- the print capability',
          any(x['key'] == 'grid' and x['nominal_mm'] == 42 and x['min_mm'] == round(42 - t, 6) for x in cell))
    gp = P.tol_definition_pairing(None, family='gridfinity-bin')
    check('Gridfinity bins are partial, not paired: dimensions done, no frame locates their sockets',
          gp['counts'] == {'partial': gp['variants']} and all(p['gaps'] == [
              'no feature control frame: location and orientation of its features are not controlled']
              for p in gp['parts']))
    bi = P.tol_definition_pairing(None, variant='bracket-inner-20')['parts'][0]
    check('inner bracket: threads limited by their standard, datums A and B, two position frames unknown for want '
          'of a zone, drawn dimensions unknown (bought part, nothing declared)',
          bi['sized'] == {'total': 2, 'limits': 2} and bi['datums'] == ['A', 'B'] and bi['frames'] == {
              'total': 2, 'passing': 0} and bi['dimensions']['limits'] == 0 and bi['status'] == 'partial', str(bi))
    check('each seeded frame is well formed apart from its missing zone',
          all(tol_frame_check(None, f['name'])['problems'] == ['no tolerance zone given'] for f in SEED_GDT9_FRAMES),
          str([tol_frame_check(None, f['name'])['problems'] for f in SEED_GDT9_FRAMES]))
    for fam in ('extrusion', 'bracket-corner', 'tnut-sliding'):
        d = P.tol_dimension_limits(None, family=fam, limit=100000)
        check('%s is bought: no general tolerance is invented (%s)' % (fam, d['counts']),
              'passes' not in d['counts'] and d['counts'].get('unknown', 0) > 0)
    from mech.mech_catalog_seed import SEED_FEATURES
    names = {f['name'] for f in SEED_FEATURES}
    import json as _json
    seen = set()
    for f in SEED_FEATURES:
        d = _json.loads(f.get('dims_json') or '{}')
        for k, v in (d.items() if isinstance(d, dict) else ()):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in P.LENGTH_KEYS \
                    and k not in P.NOT_A_LENGTH:
                seen.add(k)
    check('dims vocabulary drift: the unclassified numeric keys in mech\'s seed are exactly the recorded set '
          '(a new key must be classified or added to UNCLASSIFIED_SEEN)', seen == set(P.UNCLASSIFIED_SEEN),
          'new: %s; gone: %s' % (sorted(seen - P.UNCLASSIFIED_SEEN), sorted(P.UNCLASSIFIED_SEEN - seen)))
    check('no key is in two classes', not (P.LENGTH_KEYS & P.NOT_A_LENGTH) and not (
        P.UNCLASSIFIED_SEEN & (P.LENGTH_KEYS | P.NOT_A_LENGTH)))
    check('every seeded datum and frame names a real mech feature',
          all(r['feature_ref'] in names for r in SEED_GDT9_DATUMS + SEED_GDT9_FRAMES))
except ImportError:
    print('SKIP: mech not present')
check('the gdt-9 rows are in the seed tables and both analyses have a run solution',
      all(r in TABLES['TolGeneralTolerance'] for r in SEED_GDT9_GENERAL)
      and {'gdt-dimension-limits', 'gdt-definition-pairing'} <= {a['name'] for a in SEED_GDT_ANALYSES}
      and {'gdt-run-dimension-limits', 'gdt-run-definition-pairing'} <= {s['name'] for s in SEED_GDT_SOLUTIONS})
print('== gdt-12: plate side and counterbore depth are lengths ==')
_pl = P.tol_dimension_limits(None, variant='motor-plate-nema-11')
_dm = {(d['feature'].split(':', 1)[1], d['key']): d for d in _pl['results']}
check('NEMA 11 plate: its 38 mm side and its 1.5 mm counterbore depth get limits from the declared print tolerance',
      _dm[('motor-face', 'side')]['verdict'] == 'passes' and _dm[('motor-face', 'side')]['plus_minus_mm'] == 0.2
      and _dm[('motor-hole:0', 'counterbore')]['verdict'] == 'passes'
      and _dm[('motor-hole:0', 'counterbore')]['min_mm'] == 1.3, str(_dm.get(('motor-hole:0', 'counterbore'))))
check('a hole with no counterbore (depth 0) reports no counterbore dimension at all, not an unknown',
      not [d for d in P.tol_dimension_limits(None, variant='motor-plate-nema-23')['results']
           if d['key'] == 'counterbore'])
check('a bought motor frame\'s side stays unknown: classified as a length, but no general tolerance is declared',
      [d['verdict'] for d in P.tol_dimension_limits(None, variant='motor-frame-nema-11')['results']
       if d['key'] == 'side'] == ['unknown'])
print('== gdt-13: product grade A for socket head cap screws ==')
from tolerancing.custom import iso4759  # noqa: E402
# IS 2269:2006 (= ISO 4762:2004) Table 1, read from the page: thread -> (d_k max plain, d_k min, k max, k min)
_T1 = {'M1.6': (3.00, 2.86, 1.60, 1.46), 'M2': (3.80, 3.62, 2.00, 1.86), 'M2.5': (4.50, 4.32, 2.50, 2.36),
       'M3': (5.50, 5.32, 3.00, 2.86), 'M4': (7.00, 6.78, 4.00, 3.82), 'M5': (8.50, 8.28, 5.00, 4.82),
       'M6': (10.00, 9.78, 6.0, 5.7), 'M8': (13.00, 12.73, 8.00, 7.64), 'M10': (16.00, 15.73, 10.00, 9.64),
       'M12': (18.00, 17.73, 12.00, 11.57)}
_bad = []
for _t, (_dk, _dkmin, _k, _kmin) in _T1.items():
    _a, _b = iso4759.limits('iso4762', 'dk', _dk, _t), iso4759.limits('iso4762', 'k', _k, _t)
    if not (_a['ok'] and _b['ok'] and abs(_a['min_mm'] - _dkmin) < 1e-9 and _a['max_mm'] == _dk
            and abs(_b['min_mm'] - _kmin) < 1e-9 and _b['max_mm'] == _k):
        _bad.append((_t, _a.get('min_mm'), _b.get('min_mm')))
check('the grade A classes (d_k h13; k h13 to M5, h14 above) reproduce the product standard\'s own d_k min and k min '
      'for all ten sizes M1.6 to M12 of IS 2269 Table 1', not _bad, str(_bad))
check('length is js15: 30 mm -> 29.58 .. 30.42; 6 mm -> 5.76 .. 6.24',
      (iso4759.limits('iso4762', 'L', 30, 'M8')['min_mm'], iso4759.limits('iso4762', 'L', 30, 'M8')['max_mm'])
      == (29.58, 30.42) and iso4759.limits('iso4762', 'L', 6, 'M3')['min_mm'] == 5.76)
_sc = {d['key']: d for d in P.tol_dimension_limits(None, variant='iso4762-M3x10')['results']}
check('an ISO 4762 screw row: d_k, k and L pass by product grade with both standards cited; the thread stays owned '
      'by the thread rules; thread length comes from the product standard (threaded to the head within 3 P)',
      all(_sc[k]['verdict'] == 'passes' and _sc[k]['source'] == 'product grade' and 'IS 2269' in _sc[k]['why']
          and 'IS 1367' in _sc[k]['why'] for k in ('dk', 'k', 'L'))
      and _sc['d']['verdict'] == 'owned' and _sc['thread_length']['source'] == 'product standard'
      and (_sc['thread_length']['min_mm'], _sc['thread_length']['max_mm']) == (8.21, 10.29), str(_sc.get('dk')))
check('nothing is graded without its product standard read: a button head screw (ISO 7380-1) stays unknown, and an '
      'unread dimension of a graded screw is unknown, not guessed',
      iso4759.limits('iso7380-1', 'dk', 5.7, 'M3')['verdict'] == 'unknown'
      and iso4759.limits('iso4762', 'dw', 5.07, 'M3')['verdict'] == 'unknown'
      and iso4759.limits('iso4762', 'k', 3.0, '')['verdict'] == 'unknown')
# IS 6094 (Part 1):2006 (= ISO 4026:2003) Table 1, read from the page: l nominal -> (min, max)
_L1 = {2.5: (2.3, 2.7), 3: (2.8, 3.2), 4: (3.76, 4.24), 5: (4.76, 5.24), 6: (5.76, 6.24), 8: (7.71, 8.29),
       10: (9.71, 10.29), 12: (11.65, 12.35), 16: (15.65, 16.35), 20: (19.58, 20.42), 25: (24.58, 25.42),
       30: (29.58, 30.42)}
_badl = [(l, iso4759.limits('iso4026', 'L', l, 'M6')) for l, (lo, hi) in _L1.items()
         if (iso4759.limits('iso4026', 'L', l, 'M6').get('min_mm'), iso4759.limits('iso4026', 'L', l, 'M6').get(
             'max_mm')) != (lo, hi)]
check('set screws (ISO 4026, grade A): js15 reproduces the set screw standard\'s own l min and max for twelve '
      'lengths 2.5 to 30 mm', not _badl, str(_badl[:2]))
check('a set screw has no head: only its length is graded',
      iso4759.limits('iso4026', 'dk', 5.0, 'M6')['verdict'] == 'unknown'
      and [d['verdict'] for d in P.tol_dimension_limits(None, variant='iso4026-M3x6')['results'] if d['key'] == 'L']
      == ['passes'])
_tl = [d for d in P.tol_dimension_limits(None, variant='iso4026-M3x6')['results'] if d['key'] == 'thread_length']
check('a set screw is threaded end to end: its thread length is its length, js15 (6 mm: 5.76 .. 6.24); a cap '
      'screw\'s may stop up to 3 P short of the head (4.26 .. 6.24)',
      [(d['verdict'], d['min_mm'], d['max_mm']) for d in _tl] == [('passes', 5.76, 6.24)]
      and [(d['min_mm'], d['max_mm']) for d in P.tol_dimension_limits(None, variant='iso4762-M3x6')['results']
           if d['key'] == 'thread_length'] == [(4.26, 6.24)], str(_tl))
print('== gdt-13: plain washers, product grade A ==')
import json as _json  # noqa: E402
from mech.mech_catalog_seed import SEED_PART_FAMILIES as _FAM  # noqa: E402
_wbad, _wn = [], 0
for _f in _FAM:
    if iso4759.graded(_f['name'], 'washer'):
        for _size, _row in _json.loads(_f['dimension_table_json']).items():
            _wn += 1
            _w = iso4759.washer_limits(_f['name'], 'h', _row['h'], _row['h'])
            if not (_w['ok'] and abs(_w['max_mm'] - _row['h_max']) < 1e-9):
                _wbad.append((_f['name'], _size, _row['h'], _row['h_max'], _w.get('max_mm')))
check('grade A thickness (IS 15274 Table 1 clause 3.3) reproduces the h max mech already holds for all %d washer '
      'sizes of ISO 7089 and ISO 7093-1: the held rows are grade A' % _wn, _wn == 37 and not _wbad, str(_wbad[:3]))
_ws = {(d['feature'].split(':')[-1], d['key']): d for d in P.tol_dimension_limits(None, variant='iso7089-M6')['results']}
check('an M6 normal washer (12 x 1.6): outside diameter h14 = 11.57 .. 12, thickness 1.4 .. 1.8; the hole stays with '
      'the size rules', _ws[('bore', 'd2')]['min_mm'] == 11.57 and _ws[('bore', 'd2')]['max_mm'] == 12.0
      and (_ws[('bore', 'h')]['min_mm'], _ws[('bore', 'h')]['max_mm']) == (1.4, 1.8)
      and _ws[('bore', 'd1')]['verdict'] == 'owned', str(_ws.get(('bore', 'd2'))))
check('a washer thicker than 4 mm takes h15 on its outside diameter (M36: 66 x 5); an ungraded washer family and a '
      'missing thickness stay unknown',
      iso4759.washer_limits('iso7089', 'd2', 66, 5)['tolerance_class'] == 'h15'
      and iso4759.washer_limits('din125', 'd2', 12, 1.6)['verdict'] == 'unknown'
      and iso4759.washer_limits('iso7089', 'd2', 12, None)['verdict'] == 'unknown')
_lm = iso4759.washer_least_material('iso7089', 6.4, 12, 1.6)
check('least-material M6 washer: hole H13 6.62, outside h14 11.57; an ungraded family or a missing thickness is '
      'unknown', _lm['ok'] and (_lm['d1_max_mm'], _lm['d2_min_mm']) == (6.62, 11.57)
      and not iso4759.washer_least_material('din125', 6.4, 12, 1.6)['ok']
      and not iso4759.washer_least_material('iso7089', 6.4, 12, None)['ok'], str(_lm))
print('== gdt-13: nut bearing face ==')
_nb = iso4759.nut_bearing_face('iso4032', 'M2', 3.7)
check('an M2 nut: bearing face d_w min 3.1 mm from the nut standard, one-sided; the held 3.7 mm drawing value is '
      'reported as 0.6 mm above it', _nb['ok'] and _nb['min_mm'] == 3.1 and _nb['max_mm'] is None
      and _nb['held_over_min_mm'] == 0.6, str(_nb))
check('the two nut standards are entered as printed (M24: 33.3 regular, 33.2 thin); non-preferred threads from Table 2 (M3.5: 5 regular, '
      '5.1 thin); a thread outside both tables and an unread family stay unknown',
      iso4759.nut_bearing_face('iso4032', 'M24')['min_mm'] == 33.3
      and iso4759.nut_bearing_face('iso4035', 'M24')['min_mm'] == 33.2
      and iso4759.nut_bearing_face('iso4032', 'M14')['min_mm'] == 19.6
      and (iso4759.nut_bearing_face('iso4032', 'M3.5')['min_mm'], iso4759.nut_bearing_face('iso4035', 'M3.5')['min_mm'])
      == (5, 5.1) and iso4759.nut_bearing_face('iso4032', 'M7')['verdict'] == 'unknown'
      and iso4759.nut_bearing_face('din934', 'M6')['verdict'] == 'unknown')
_nd = [d for d in P.tol_dimension_limits(None, variant='iso4032-M6')['results'] if d['key'] == 'dw']
check('the dimension report carries it: M6 nut d_w min 8.9 on both faces', len(_nd) == 2
      and all(d['verdict'] == 'passes' and d['min_mm'] == 8.9 for d in _nd), str(_nd[:1]))
print('== gdt-16: bearing ring widths and cap-screw thread lengths ==')
from tolerancing.custom import iso492  # noqa: E402
_rw = iso492.ring_width(7, 8)
check('a 608 ring (bore 8, width 7): 6.88 .. 7.00 mm by IS 5692 (single width deviation 0 / -120 um), the class '
      'Normal said to be assumed; a bore to 2.5 mm takes 0 / -40; a bore outside the table is refused',
      (_rw['min_mm'], _rw['max_mm']) == (6.88, 7) and 'assumed' in _rw['basis']
      and iso492.ring_width(1, 2)['min_mm'] == 0.96 and not iso492.ring_width(7, 3000)['ok'], str(_rw))
_bw = [d for d in P.tol_dimension_limits(None, family='bearing-ball', limit=100000)['results']
       if d['key'] in ('depth', 'length')]
check('the dimension report carries it for both rings of all 18 bearings, the outer ring from the bore of the same '
      'bearing', len(_bw) == 36 and all(d['verdict'] == 'passes' and round(d['max_mm'] - d['min_mm'], 6) in
                                        (0.12, 0.04) for d in _bw), str(len(_bw)))
_t1, _t2 = iso4759.cap_thread_length('iso4762', 'M4', 30, 20), iso4759.cap_thread_length('iso4762', 'M4', 25, 25)
check('an M4x30 cap screw has a shank: l_g max 10, l_s min 6.5 as Table 1 prints them, thread 19.58 .. 23.92 mm; '
      'M4x25 lies in the shaded area, threaded to the head within 3 P: 22.48 .. 25.42 mm',
      _t1['shank'] == dict(l_s_min_mm=6.5, l_g_max_mm=10.0) and (_t1['min_mm'], _t1['max_mm']) == (19.58, 23.92)
      and _t1['inside'] and _t2['shank'] is None and (_t2['min_mm'], _t2['max_mm']) == (22.48, 25.42), str(_t1))
check('the formulae of footnote g reproduce the printed cells (M2x20 2 / 4, M8x80 45.75 / 52, M12x55 10.25 / 19); '
      'a drawn thread length the standard contradicts is said to be outside; an unread family stays unknown',
      [iso4759.cap_thread_length('iso4762', s, L)['shank'] for s, L in (('M2', 20), ('M8', 80), ('M12', 55))]
      == [dict(l_s_min_mm=2.0, l_g_max_mm=4.0), dict(l_s_min_mm=45.75, l_g_max_mm=52.0),
          dict(l_s_min_mm=10.25, l_g_max_mm=19.0)]
      and iso4759.cap_thread_length('iso4762', 'M4', 25, 20)['inside'] is False
      and iso4759.cap_thread_length('iso7380', 'M4', 25)['verdict'] == 'unknown')
_tl = [d for d in P.tol_dimension_limits(None, family='iso4762', limit=100000)['results'] if d['key'] == 'thread_length']
check('all 84 cap-screw thread lengths have limits and none is outside them: the eight rows the standard has '
      'threaded to the head are drawn that way',
      len(_tl) == 84 and all(d['verdict'] == 'passes' for d in _tl) and 'outside' not in P.tol_dimension_limits(None)['counts'],
      str([d['feature'] for d in _tl if d['verdict'] != 'passes']))
check('the M16 nut bearing face is held at the standard minimum 22.5 mm on both nut families, and the family and '
      'source rows say it was corrected',
      all(_json.loads(f['dimension_table_json'])['M16']['dw'] == 22.5 and 'corrected from the upstream 22.4' in
          f['notes'] for f in _FAM if f['name'] in ('iso4032', 'iso4035')))
print('== gdt-15: extruded hollow sections, an estimate ==')
from tolerancing.custom import is6477  # noqa: E402
_o = is6477.overall(20, 2, 20, 20)
check('IS 6477 Table 1, read from the page: 20 mm overall is +/- 0.46 at the centres (0.30 at the corners), 40 mm '
      '0.65, 80 mm 1.20, 250 mm 3.30; a band is "over .. up to and including"',
      _o['ok'] and (_o['plus_minus_mm'], _o['at_corners_mm'], _o['min_mm'], _o['max_mm']) == (0.46, 0.30, 19.54, 20.46)
      and is6477.overall(40, 5.5, 40, 40)['plus_minus_mm'] == 0.65
      and is6477.overall(80, 5.5, 40, 80)['plus_minus_mm'] == 1.20
      and is6477.overall(250, 12, 250, 250)['plus_minus_mm'] == 3.30
      and is6477.overall(20.01, 2, 20.01, 20)['plus_minus_mm'] == 0.55, str(_o))
check('Table 2, mean wall by circumscribing circle: 2 mm on 20 x 20 (28.3 mm) 0.33, on 20 x 40 (44.7) 0.36, 5.5 mm '
      'on 40 x 40 (56.6) 1.02, on 40 x 80 (89.4) 1.07; a blank cell of the table gives no number',
      is6477.wall_thickness(2, 20, 20)['plus_minus_mm'] == 0.33
      and is6477.wall_thickness(2, 20, 40)['plus_minus_mm'] == 0.36
      and is6477.wall_thickness(5.5, 40, 40)['plus_minus_mm'] == 1.02
      and is6477.wall_thickness(5.5, 40, 80)['plus_minus_mm'] == 1.07
      and not is6477.wall_thickness(5.5, 10, 10)['ok'])
check('clause 3.1.6 is applied before any table: a 1 mm wall (1515) and a 2 mm wall on a 60 or 80 mm width (needs '
      '2.5 / 3.33 mm) get no number; 2 mm on 40 mm (needs 1.67) does',
      not is6477.overall(15, 1, 15, 15)['ok'] and '3.1.6' in is6477.overall(15, 1, 15, 15)['why']
      and not is6477.overall(60, 2, 20, 60)['ok'] and not is6477.wall_thickness(2, 20, 80)['ok']
      and is6477.overall(40, 2, 20, 40)['ok'] and not is6477.overall(20, None, 20, 20)['ok'])
_ex = P.tol_dimension_limits(None, variant='extrusion-2040-L300', limit=1000)['results']
_ev = {(d['key'], d['nominal_mm']): d for d in _ex if d['key'] in ('W', 'H', 'wall')}
check('a 2040 extrusion: W 20 +/- 0.46, H 40 +/- 0.65, wall 2 +/- 0.36, each verdict "estimate" and worded ESTIMATE; '
      'its slot opening and depth stay unknown (the standard does not cover them)',
      [(k, _ev[k]['verdict'], _ev[k]['tolerance_class']) for k in sorted(_ev)]
      == [(('H', 40.0), 'estimate', '+/- 0.65'), (('W', 20.0), 'estimate', '+/- 0.46'),
          (('wall', 2.0), 'estimate', '+/- 0.36')] and all('ESTIMATE' in d['why'] for d in _ev.values())
      and all(d['verdict'] == 'unknown' for d in _ex if d['key'] in ('opening', 'depth')), str(sorted(_ev)))
_all = P.tol_dimension_limits(None)['counts']
check('127 dimensions (104 extrusion, 23 T-nut) are estimated and counted apart from the 1924 with limits; an '
      'estimate never pairs a part', _all.get('estimate') == 127 and _all['passes'] == 1924
      and P.tol_definition_pairing(None, variant='extrusion-2040-L300')['parts'][0]['status'] != 'paired'
      and any('ESTIMATE' in g for g in P.tol_definition_pairing(None, variant='extrusion-2040-L300')['parts'][0]['gaps']),
      str(_all))
from tolerancing.tolerancing_seed import SEED_SOURCES as _SRC0  # noqa: E402
print('== gdt-17: machine-tool T-nuts, an estimate; end faces ==')
from tolerancing.custom import is2015  # noqa: E402
_tn = {d['key']: d for d in P.tol_dimension_limits(None, variant='din508-M6-8')['results'] if d['kind'] == 'slot'}
check('a T-nut for an 8 mm slot: width a 7.5 .. 7.7, width across 12.5 .. 13.0, head height 5.5 .. 6.0 mm, each an '
      'estimate from IS 2015:1977 Table 1 that says the family names DIN 508; the chamfer stays unknown',
      [(k, _tn[k]['verdict'], _tn[k]['min_mm'], _tn[k]['max_mm']) for k in ('slot_a', 'e', 'k')]
      == [('slot_a', 'estimate', 7.5, 7.7), ('e', 'estimate', 12.5, 13.0), ('k', 'estimate', 5.5, 6.0)]
      and 'DIN 508' in ' '.join(_tn['e']['based_on']['why_estimate']) and _tn['f']['verdict'] == 'unknown', str(_tn))
check('a tolerance is not moved onto a different size: the 5 mm slot nut is drawn with k 3 where Table 1 prints 2.5, '
      'and Table 1 has no 16 mm slot; both stay unknown, and so does an unread family',
      is2015.limit('din508', 'k', 3, 5)['verdict'] == 'unknown' and is2015.limit('din508', 'k', 2.5, 5)['ok']
      and is2015.limit('din508', 'e', 25, 16)['verdict'] == 'unknown'
      and is2015.limit('tnut-sliding', 'e', 13, 8)['verdict'] == 'unknown')
_ef = [d for d in P.tol_dimension_limits(None, limit=100000)['results'] if d.get('same_as')]
check('22 end faces of rods and lead screws repeat the diameter their shaft or thread already owns and are not asked '
      'for twice', len(_ef) == 22 and all(d['verdict'] == 'owned' and d['same_as'].endswith((':shaft', ':thread'))
                                          for d in _ef), str(len(_ef)))
print('== gdt-18: screws read from their own standard; coverage of a parts list ==')
from tolerancing.custom import tol_coverage as CV  # noqa: E402
_hx = {(d['feature'].rsplit(':', 1)[-1], d['key']): d for d in
       P.tol_dimension_limits(None, variant='iso4017-M6x20')['results']}
check('an ISO 4017 M6x20 hex head screw: s 9.78 .. 10, k 3.85 .. 4.15, d_w min 8.88 (one-sided) as Table 1 prints '
      'them; L js15; thread 16.58 .. 19.42 mm from a = 1 .. 3 mm under the head; nothing unknown',
      [(k, _hx[('head-seat', k)]['min_mm'], _hx[('head-seat', k)]['max_mm']) for k in ('s', 'k', 'dw')]
      == [('s', 9.78, 10), ('k', 3.85, 4.15), ('dw', 8.88, None)]
      and (_hx[('thread', 'L')]['min_mm'], _hx[('thread', 'L')]['max_mm']) == (19.58, 20.42)
      and (_hx[('thread', 'thread_length')]['min_mm'], _hx[('thread', 'thread_length')]['max_mm']) == (16.58, 19.42)
      and all(d['verdict'] in ('passes', 'owned') for d in _hx.values()), str(_hx.get(('head-seat', 's'))))
_cs = {(d['feature'].rsplit(':', 1)[-1], d['key']): d for d in
       P.tol_dimension_limits(None, variant='iso7046-1-M4x20')['results']}
check('an ISO 7046-1 M4x20 cross-recess countersunk screw: d_k 8.04 .. 8.4, k at most 2.7 (the standard gives no '
      'minimum), thread at least 15.48 mm (b = L - (k + a), one-sided); nothing unknown',
      (_cs[('head-seat', 'dk')]['min_mm'], _cs[('head-seat', 'dk')]['max_mm']) == (8.04, 8.4)
      and (_cs[('head-seat', 'k')]['min_mm'], _cs[('head-seat', 'k')]['max_mm']) == (None, 2.7)
      and (_cs[('thread', 'thread_length')]['min_mm'], _cs[('thread', 'thread_length')]['max_mm']) == (15.48, None)
      and all(d['verdict'] in ('passes', 'owned') for d in _cs.values()), str(_cs.get(('thread', 'thread_length'))))
check('a drawn value the printed limits contradict is outside, and an unread key or family stays unknown',
      iso4759.printed_limits('iso4017', 's', 10.2, dict(s=10, s_min=9.78))['inside'] is False
      and iso4759.printed_limits('iso4017', 'e', 11.05, {})['verdict'] == 'unknown'
      and iso4759.printed_limits('iso7380-1', 'dk', 9.5, {})['verdict'] == 'unknown'
      and iso4759.printed_thread_length('iso4017', 'M6', 20, dict(a_max=3, a_min=1), 20)['inside'] is False)
_pc = CV.tol_parts_coverage(None, 'iso7380-1-M5x12 x 80, iso4035-M5 x 80, made-up-part')
_bh = [p for p in _pc['parts'] if p['variant'] == 'iso7380-1-M5x12'][0]
check('a parts list: 80 button head screws and 80 thin nuts are 60 % covered (480 of 800 dimensions); the screw '
      'names its four missing dimensions; a name not in the catalogue is listed as not scored, not guessed',
      _pc['share'] == 0.6 and _pc['weighted']['total'] == 800 and _pc['weighted']['unknown'] == 320
      and len(_bh['missing']) == 4 and _pc['not_scored'] == ['made-up-part'], str(_pc.get('weighted')))
_alt = {a['variant']: a for a in _bh['fully_covered_alternatives']}
check('the button head screw names the fully covered screws of the same thread and length (cap, hex head, '
      'cross-recess countersunk) with what differs; a headless set screw is not offered for a headed one',
      set(_alt) == {'iso4762-M5x12', 'iso4017-M5x12', 'iso7046-1-M5x12'}
      and _alt['iso4017-M5x12']['differs']['head_form'] == dict(this='button', other='hex')
      and 'head_height_mm' in _alt['iso4762-M5x12']['differs'], str(sorted(_alt)))
_rk = CV.tol_rank_approaches(None, {'button head': {'iso7380-1-M5x12': 8, 'iso4035-M5': 8},
                                    'cap screw': {'iso4762-M5x12': 8, 'iso4035-M5': 8},
                                    'hex head': {'iso4017-M5x12': 8, 'iso4035-M5': 8}, 'nothing held': {'x': 1}})
check('approaches in order of coverage: cap screw and hex head share rank 1 (all dimensions covered), button head '
      'is rank 2 at 60 %; all four are kept, the one with nothing in the catalogue last and unranked',
      [(a['approach'], a['rank'], a['share']) for a in _rk['approaches']]
      == [('cap screw', 1, 1.0), ('hex head', 1, 1.0), ('button head', 2, 0.6), ('nothing held', None, None)]
      and _rk['kept'] == 4 and 'does not pass or fail' in _rk['rule'], str([(a['approach'], a['rank']) for a in _rk['approaches']]))
import json as _j2  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES as _SF, SEED_PART_FAMILIES as _SPF, SEED_PART_VARIANTS as _SPV  # noqa: E402
_I = lambda n, v, q=1: NS(name=n, assembly_ref='asm-t', variant_ref=v, quantity=q)  # noqa: E731
_U = lambda u, parent, kids, names: NS(name='r-' + u, variant_ref='asm-t', per_unit='assembly', notes=_j2.dumps(  # noqa: E731
    dict(unit=u, kind='unit', parent=parent, children=kids, instances=names)))
_am = NS(objectTables=dict(
    MechFeature={f['name']: NS(**f) for f in _SF}, MechPartFamily={f['name']: NS(**f) for f in _SPF},
    MechPartVariant={v['name']: NS(**v) for v in _SPV},
    MechPartInstance={i.name: i for i in (_I('s1', 'iso7380-1-M5x12', 4), _I('n1', 'iso4035-M5', 4),
                                          _I('s2', 'iso4762-M5x12', 4), _I('n2', 'iso4035-M5', 4),
                                          _I('x', 'printed-thing'))},
    RoutingDefinition={r.name: r for r in (_U('main', None, ['u1', 'u2'], ['s1', 'n1', 's2', 'n2', 'x']),
                                           _U('u1', 'main', [], ['s1', 'n1']), _U('u2', 'main', [], ['s2', 'n2']),
                                           _U('u3', 'main', [], ['gone']))}))
_ac = CV.tol_assembly_coverage(_am, 'asm-t')
_un = {u['unit']: u for u in _ac['sub_assemblies']}
check('a stored assembly is scored at three levels: whole (80 %), each sub-assembly unit of its plan (button head '
      'unit 60 %, cap screw unit 100 %, lowest first) and each part; a unit naming a missing instance is reported, a '
      'part not in the catalogue is listed as not scored',
      _ac['share'] == 0.8 and (_un['u1']['share'], _un['u2']['share']) == (0.6, 1.0)
      and [u['unit'] for u in _ac['sub_assemblies']][:2] == ['u1', 'main'] and _un['u1']['worst_parts'] == ['iso7380-1-M5x12']
      and _ac['parts'][0]['variant'] == 'iso7380-1-M5x12' and _ac['not_scored'] == ['printed-thing']
      and len(_ac['problems']) == 1 and _un['u3']['share'] is None, str([(u['unit'], u['share']) for u in _ac['sub_assemblies']]))
check('an assembly with no plan rows still gets its whole and per-part score and says how to get the units; with no '
      'tables or an unknown name the answer is unknown, never a score',
      CV.tol_assembly_coverage(NS(objectTables=dict(_am.objectTables, RoutingDefinition={})), 'asm-t')[
          'sub_assemblies_note'].startswith('no assembly plan rows')
      and CV.tol_assembly_coverage(None, 'asm-t')['verdict'] == 'unknown'
      and CV.tol_assembly_coverage(_am, 'nope')['verdict'] == 'unknown'
      and CV.tol_assembly_coverage(_am, '')['verdict'] == 'refused')
check('a parts list that cannot be read is refused with the reason, not scored as empty',
      CV.tol_parts_coverage(None, '')['verdict'] == 'refused'
      and CV.tol_parts_coverage(None, 'iso4762-M5x12 x many')['verdict'] == 'refused'
      and CV.tol_rank_approaches(None, '{broken')['verdict'] == 'refused')
print('== every estimate states what it was based on ==')
from tolerancing.custom import estimate_basis as EB  # noqa: E402
_er = [d for d in P.tol_dimension_limits(None, limit=100000)['results'] if d['verdict'] == 'estimate']
check('all 127 estimated dimensions carry a complete based_on statement: document, where in it, source row, '
      'assumptions, why it is only an estimate, what replaces it',
      len(_er) == 127 and not [d['feature'] for d in _er if EB.complete(d.get('based_on'))],
      str([EB.complete(d.get('based_on')) for d in _er[:1]]))
_b0 = _ev[('W', 20.0)]['based_on']
check('2040 width: based on IS 6477:1983 Table 1, over 10 up to and including 20 mm, centre value; source row '
      'tolsrc:is-6477-1983 exists; the alloy assumption and the replacement are stated',
      'IS 6477:1983' in _b0['document'] and 'Table 1' in _b0['where'] and 'over 10 up to and including 20' in
      _b0['where'] and _b0['source'] == 'tolsrc:is-6477-1983' and any(r['name'] == _b0['source'] for r in _SRC0)
      and any('heat-treatable' in a for a in _b0['assumptions']) and 'maker' in _b0['replace_with']
      and _b0['statement'].startswith('Based on IS 6477:1983'), _b0['statement'])
_sm = P.tol_dimension_limits(None)['estimates_based_on']
check('the report lists each distinct basis once with how many dimensions rest on it, adding up to 127',
      sum(e['dimensions'] for e in _sm) == 127 and len(_sm) >= 5
      and all(not EB.complete(e['based_on']) for e in _sm), str(len(_sm)))
check('an incomplete statement is caught: missing keys, an empty reason, or none at all',
      EB.complete(None) == ['no based_on statement'] and 'why_estimate is empty' in EB.complete(
          dict(EB.based_on('d', 'w', '', [], ['x'], 'r'), why_estimate=[]))
      and not EB.complete(EB.based_on('d', 'w', '', [], ['x'], 'r')))
from tolerancing.tolerancing_seed import SEED_SOURCES as _SRC  # noqa: E402
check('both standards are cited source rows with their file hashes',
      {iso4759._cite(iso4759.CLASS_TABLE)[1], iso4759.graded('iso4762')['source']} <= {r['name'] for r in _SRC}
      and all(len(r['sha256']) == 64 for r in _SRC if r['name'] in (iso4759._cite(iso4759.CLASS_TABLE)[1], 'tolsrc:is-2269-2006')))

print('== gdt-19: the standards\' tables are rows ==')
import copy as _copy  # noqa: E402
from tolerancing.custom import tol_tables as _TT  # noqa: E402
_ST, _SE = TABLES['TolStandardTable'], TABLES['TolStandardTableEntry']
_srcn = {r['name'] for r in _SRC}
check('every table row cites a place and, where it names a source, a held TolSource; every entry belongs to a table, '
      'entry names are unique and each values_json parses',
      all(t['cite'] and (not t['source_ref'] or t['source_ref'] in _srcn) for t in _ST)
      and {e['table_ref'] for e in _SE} == {t['name'] for t in _ST} and len({e['name'] for e in _SE}) == len(_SE)
      and all(isinstance(json.loads(e['values_json']), dict) for e in _SE)
      and len(_ST) == 93 and len(_SE) == 881)
_live = NS(objectTables=dict(TolStandardTable={t['name']: NS(**t) for t in _ST},
                             TolStandardTableEntry={e['name']: NS(**_copy.deepcopy(e)) for e in _SE}))
_TT.use(_live)
_b0 = iso4759.nut_bearing_face('iso4035', 'M24')['min_mm']
_live.objectTables['TolStandardTableEntry']['toltab:iso4035:dw-min:M24'].values_json = json.dumps(dict(dw_min=33.25, table=1))
_TT.use(_live)
_b1 = iso4759.nut_bearing_face('iso4035', 'M24')['min_mm']
del _live.objectTables['TolStandardTable']['toltab:iso4762:thread-length']
_live.objectTables['TolStandardTableEntry'] = {k: v for k, v in _live.objectTables['TolStandardTableEntry'].items()
                                               if v.table_ref != 'toltab:product-grade'}
_TT.use(_live)
_gone = (iso4759.cap_thread_length('iso4762', 'M5', 40), iso4759.limits('iso4762', 'dk', 8.5, 'M5'))
_TT.use(None)
check('the checks answer from the rows of the manager in use: an edited entry changes the answer (d_w min 33.2 -> '
      '33.25), a table or its entries removed there gives unknown and never the seeded number; with no manager the '
      'seed rows answer again',
      (_b0, _b1) == (33.2, 33.25) and all(g['verdict'] == 'unknown' for g in _gone)
      and iso4759.nut_bearing_face('iso4035', 'M24')['min_mm'] == 33.2
      and iso4759.cap_thread_length('iso4762', 'M5', 40)['ok'], str((_b0, _b1, _gone))[:300])
from tolerancing.custom import iso286 as _i286, iso286_data as _d286  # noqa: E402
_TT.use(_live)
_h7 = _i286.limits(10, 'H7')
_live.objectTables['TolStandardTable'].pop('toltab:iso286:IT_TABLE')
_TT.use(_live)
from tolerancing.custom.tol_checks import tol_limits as _tl  # noqa: E402
_no = _tl(_live, nominal_mm=10, tolerance_class='H7')
_TT.use(None)
check('the base tables are rows too: ISO 286 H7 at 10 mm is 10 .. 10.015 from the rows, the data module holds no '
      'number of its own, and with the IT table removed from a manager the analysis answers unknown, naming it',
      (_h7['min_mm'], _h7['max_mm']) == (10.0, 10.015) and not any(n.isupper() and n[0] != '_' for n in vars(_d286))
      and _no['verdict'] == 'unknown' and 'toltab:iso286:IT_TABLE' in _no['why']
      and _i286.limits(10, 'H7')['max_mm'] == 10.015, str(_no)[:200])
_live2 = NS(objectTables=dict(TolStandardTable={t['name']: NS(**t) for t in _ST},
                              TolStandardTableEntry={e['name']: NS(**_copy.deepcopy(e)) for e in _SE}))
_live2.objectTables['TolStandardTableEntry']['toltab:dimension-report:keys:lead'].values_json = json.dumps(
    {'class': 'length', 'note': 'test'})
_TT.use(_live2)
_voc = P.vocabulary()
_TT.use(None)
check('the report\'s own vocabulary is rows: which dims keys are lengths, not lengths or unclassified, what the size '
      'rules own and which bearing families get a ring width come from the tables, the module holds no list, and '
      'classifying a key in its row moves it (lead: unclassified -> length)',
      'lead' in _voc['LENGTH_KEYS'] and 'lead' not in _voc['UNCLASSIFIED_SEEN'] and 'lead' in P.UNCLASSIFIED_SEEN
      and P.GRADE_KEYS == frozenset(('dk', 'k', 'L')) and P.OWNED['thread'] == frozenset(('d', 'pitch', 'pilot_d'))
      and P.ZERO_MEANS_ABSENT == frozenset(('counterbore',)) and len(P.LENGTH_KEYS) == 39
      and P.BEARING_FAMILIES == {'bearing-ball': frozenset(('depth', 'length'))}
      and not any(isinstance(v, (frozenset, set)) for v in vars(P).values()))
check('no fastener, washer, T-nut or abutment number is left in the check modules: they hold table names only',
      not any(hasattr(iso4759, n) for n in ('GRADED', 'CAP_THREAD', 'PRINTED', 'NUT_DW_MIN', 'WASHER_THICKNESS_A',
                                            'GRADED_WASHERS'))
      and isinstance(is2015.TABLE, str))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
