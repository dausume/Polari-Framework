"""
@module tolerancing.tolerancing_tables_seed

The standards' tables as rows (arc gdt-19): TolStandardTable + TolStandardTableEntry. Every number was read from the
cited open text; the checks in custom/ read these rows through custom/tol_tables.py and hold no table of their own.
Entered so far: fastener product grades and their dimension classes, cap screw thread lengths, the limits two screw
standards print, washer bands, nut bearing faces, the T-nut estimate table, precision washers, bearing abutments.
"""
import json

PROV = 'gdt-19'
SEED_STANDARD_TABLES, SEED_STANDARD_TABLE_ENTRIES = [], []


def _table(name, display, kind, subject, standard, cite, source, columns, entries, status='read', notes=''):
    """entries: (key, values) or (key, lower, upper, values)"""
    SEED_STANDARD_TABLES.append(dict(
        name=name, display_name=display, kind=kind, subject=subject, standard=standard, cite=cite, source_ref=source,
        columns_json=json.dumps(columns), status=status, is_prior=True, provenance_id=PROV, notes=notes))
    seen = {}
    for i, e in enumerate(entries):
        key, lo, hi, vals = (e[0], '', '', e[1]) if len(e) == 2 else e
        n = seen[key] = seen.get(key, 0) + 1
        SEED_STANDARD_TABLE_ENTRIES.append(dict(
            name='%s:%s' % (name, key) + ('' if kind != 'banded' else ':%d' % n), table_ref=name, key=str(key),
            lower='' if lo in ('', None) else '%g' % lo, upper='' if hi in ('', None) else '%g' % hi,
            values_json=json.dumps(vals), order=i, provenance_id=PROV, notes=''))


# ---- which product grade a part family takes, and where its own standard says so ----
_table('toltab:product-grade', 'Product grade of a fastener family', 'family-rule', '', '',
       'each family: its own product standard, at the place named in the entry', '',
       {'part': 'screw / washer', 'grade': 'product grade', 'source': 'TolSource of the product standard',
        'basis': 'where the grade is stated', 'keys': 'the drawn dimensions the grade is applied to here',
        'same_as': 'a drawn dimension that is another one under a second name'},
       [('iso4762', dict(part='screw', grade='A', source='tolsrc:is-2269-2006', keys=['dk', 'k', 'L'],
                         basis='IS 2269:2006 (= ISO 4762:2004) clause 1 (scope: product grade A) and Table 2 '
                               '(tolerances: product grade A, ISO 4759-1)')),
        ('iso4017', dict(part='screw', grade='A', source='tolsrc:is-1364-2-2002', keys=['L'],
                         basis='IS 1364 (Part 2):2002 (= ISO 4017:1999) clause 1 (scope: product grade A for threads '
                               'to M24 and lengths to 10 d or 150 mm) and Table 1 (l min / max)')),
        ('iso7046-1', dict(part='screw', grade='A', source='tolsrc:is-7485-1-2005', keys=['L'],
                           basis='IS 7485 (Part 1):2005 (= ISO 7046-1:1994) clause 1 (scope: product grade A) and '
                                 'Table 1 (l min / max)')),
        ('iso4026', dict(part='screw', grade='A', source='tolsrc:is-6094-1-2006', keys=['L'],
                         same_as={'thread_length': 'L'},
                         basis='IS 6094 (Part 1):2006 (= ISO 4026:2003) clause 1 (scope: product grade A)')),
        ('iso7089', dict(part='washer', grade='A',
                         basis='ISO 7089:2000 is titled "Plain washers - Normal series - Product grade A" (ISO '
                               'catalogue record; the standard itself is not held)')),
        ('iso7093', dict(part='washer', grade='A',
                         basis='ISO 7093-1:2000 is titled "Plain washers - Large series - Part 1: Product grade A" '
                               '(ISO catalogue record; the standard itself is not held)'))])

# ---- ISO 4759-1 product grade A: the ISO 286 class of a screw's drawn dimension, by thread size ----
_table('toltab:iso4759-1:grade-a-screw', 'Grade A screw: tolerance class of a drawn dimension', 'banded', '',
       'IS 1367 (Part 2):2002 (= ISO 4759-1:2000)', 'IS 1367 (Part 2):2002 (= ISO 4759-1:2000)',
       'tolsrc:is-1367-2-2002', {'class': 'ISO 286 tolerance class', 'where': 'the clause', 'band': 'thread diameter, mm'},
       [('dk', None, None, {'class': 'h13', 'where': 'clause 3.1.4.1 (head diameter, plain head)'}),
        ('k', None, 5, {'class': 'h13', 'where': 'clause 3.1.4.2 (head height: h13 up to M5, h14 above M5)'}),
        ('k', 5, None, {'class': 'h14', 'where': 'clause 3.1.4.2 (head height: h13 up to M5, h14 above M5)'}),
        ('L', None, None, {'class': 'js15', 'where': 'clause 3.1.4.4 (length)'})],
       notes='the head height class needs the thread size: without it the answer is unknown')

# ---- ISO 4762 Table 1: thread length of a socket head cap screw ----
_table('toltab:iso4762:thread-length', 'ISO 4762 thread length b and the first length with a shank', 'per-key',
       'iso4762', 'IS 2269:2006 (= ISO 4762:2004)', 'IS 2269:2006 (= ISO 4762:2004) Table 1, footnote g',
       'tolsrc:is-2269-2006',
       {'P': 'pitch, mm', 'b': 'thread length b ref, mm',
        'first_shank_length': 'the first nominal length the table gives l_s / l_g for, mm (null: none in its range). '
                              'Shorter lengths are threaded to the head within 3 P; from it l_g max = l - b and '
                              'l_s min = l_g max - 5 P (footnote g)'},
       [(s, dict(P=p, b=b, first_shank_length=f)) for s, p, b, f in (
           ('M1.6', 0.35, 15, None), ('M2', 0.4, 16, 20), ('M2.5', 0.45, 17, 25), ('M3', 0.5, 18, 25),
           ('M4', 0.7, 20, 30), ('M5', 0.8, 22, 30), ('M6', 1.0, 24, 35), ('M8', 1.25, 28, 40),
           ('M10', 1.5, 32, 45), ('M12', 1.75, 36, 55))])

# ---- limits a product standard prints itself per thread size: which columns of mech's variant row hold them ----
_PRINTED_COLS = {'min_column': "the variant dims key holding the minimum (null: none given, one-sided)",
                 'max_column': 'the one holding the maximum (null: none given)',
                 'a_min / a_max': "key 'thread': the dims keys of the distance a from the head to the first full thread",
                 'head_in_length': "key 'thread': true where L includes the head, so b = L - (k + a)"}
_table('toltab:iso4017:printed-limits', 'ISO 4017: limits printed per thread size', 'per-key', 'iso4017',
       'IS 1364 (Part 2):2002 (= ISO 4017:1999)', 'IS 1364 (Part 2):2002 (= ISO 4017:1999) Table 1, product grade A',
       'tolsrc:is-1364-2-2002', _PRINTED_COLS,
       [('k', dict(min_column='k_min', max_column='k_max')), ('s', dict(min_column='s_min', max_column='s')),
        ('dw', dict(min_column='dw', max_column=None)),
        ('thread', dict(a_min='a_min', a_max='a_max', head_in_length=False))])
_table('toltab:iso7046-1:printed-limits', 'ISO 7046-1: limits printed per thread size', 'per-key', 'iso7046-1',
       'IS 7485 (Part 1):2005 (= ISO 7046-1:1994)', 'IS 7485 (Part 1):2005 (= ISO 7046-1:1994) Table 1',
       'tolsrc:is-7485-1-2005', _PRINTED_COLS,
       [('dk', dict(min_column='dk_min', max_column='dk')), ('k', dict(min_column=None, max_column='k')),
        ('thread', dict(a_min=None, a_max='a_max', head_in_length=True))])

# ---- ISO 4759-3 Table 1, product grade A plain washers ----
_WASHER = 'IS 15274:2003 (= ISO 4759-3:2000)'
_table('toltab:iso4759-3:washer-thickness-a', 'Grade A washer: thickness tolerance', 'banded', '', _WASHER,
       _WASHER + ' Table 1', 'tolsrc:is-15274-2003', {'plus_minus': '+/- mm', 'band': 'thickness h, mm'},
       [('h', lo, hi, dict(plus_minus=pm)) for lo, hi, pm in (
           (None, 0.5, 0.05), (0.5, 1.0, 0.1), (1.0, 2.5, 0.2), (2.5, 4.0, 0.3), (4.0, 6.0, 0.6), (6.0, 10.0, 1.0),
           (10.0, 20.0, 1.2))])
_table('toltab:iso4759-3:washer-class-a', 'Grade A washer: tolerance class of hole and outside diameter', 'banded',
       '', _WASHER, _WASHER + ' Table 1', 'tolsrc:is-15274-2003',
       {'class': 'ISO 286 tolerance class', 'where': 'the clause', 'band': 'thickness h, mm'},
       [('d2', None, 4, {'class': 'h14', 'where': 'clause 3.2'}), ('d2', 4, None, {'class': 'h15', 'where': 'clause 3.2'}),
        ('d1', None, 4, {'class': 'H13', 'where': 'clause 3.1'}), ('d1', 4, None, {'class': 'H14', 'where': 'clause 3.1'})])

# ---- hexagon nuts: minimum bearing-face diameter d_w, each product standard's Tables 1 (preferred) and 2 ----
_S1 = ('M1.6', 'M2', 'M2.5', 'M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12', 'M16', 'M20', 'M24', 'M30', 'M36', 'M42',
       'M48', 'M56', 'M64')
_S2 = ('M3.5', 'M14', 'M18', 'M22', 'M27', 'M33', 'M39', 'M45', 'M52', 'M60')
for _fam, _std, _src, _t1, _t2, _note in (
        ('iso4032', 'IS 1364 (Part 3):2002 (= ISO 4032:1999)', 'tolsrc:is-1364-3-2002',
         (2.4, 3.1, 4.1, 4.6, 5.9, 6.9, 8.9, 11.6, 14.6, 16.6, 22.5, 27.7, 33.3, 42.8, 51.1, 60, 69.5, 78.7, 88.2),
         (5, 19.6, 24.9, 31.4, 38, 46.6, 55.9, 64.7, 74.2, 83.4), ''),
        ('iso4035', 'IS 1364 (Part 4):2003 (= ISO 4035:1999)', 'tolsrc:is-1364-4-2003',
         (2.4, 3.1, 4.1, 4.6, 5.9, 6.9, 8.9, 11.6, 14.6, 16.6, 22.5, 27.7, 33.2, 42.8, 51.1, 60, 69.5, 78.7, 88.2),
         (5.1, 19.6, 24.9, 31.4, 38, 46.6, 55.9, 64.7, 74.2, 83.4),
         'as printed: 33.2 at M24 where ISO 4032 gives 33.3, and 5.1 at M3.5 where ISO 4032 gives 5')):
    _table('toltab:%s:dw-min' % _fam, '%s: minimum bearing-face diameter' % _std.split('= ')[1].split(':')[0],
           'per-key', _fam, _std, _std + ' Tables 1 and 2', _src,
           {'dw_min': 'minimum bearing-face diameter d_w, mm (no maximum is given)',
            'table': '1 = preferred threads, 2 = non-preferred'},
           [(s, dict(dw_min=v, table=1)) for s, v in zip(_S1, _t1)]
           + [(s, dict(dw_min=v, table=2)) for s, v in zip(_S2, _t2)], notes=_note)

# ---- IS 2015:1977 Table 1 (T-nuts): the stand-in for DIN 508, used only as an estimate ----
_table('toltab:is2015:tnut', 'IS 2015 T-nuts: sizes and deviations per slot', 'per-key', 'din508',
       'IS 2015:1977, Specification for T-nuts (first revision)', 'IS 2015:1977 Table 1', 'tolsrc:is-2015-1977',
       {'a_upper / a_lower': 'deviations of the width a (= the slot size), mm; footnote: corresponds to a13 rounded',
        's, s_upper, s_lower': 'width across s and its deviations, mm', 'k, k_upper, k_lower': 'head height, mm'},
       [('%g' % slot, dict(zip(('a_upper', 'a_lower', 's', 's_upper', 's_lower', 'k', 'k_upper', 'k_lower'), row)))
        for slot, row in ((5, (-0.3, -0.5, 9, 0, -0.5, 2.5, 0, -0.3)), (6, (-0.3, -0.5, 10, 0, -0.5, 4, 0, -0.5)),
                          (8, (-0.3, -0.5, 13, 0, -0.5, 6, 0, -0.5)), (10, (-0.3, -0.5, 15, 0, -0.5, 6, 0, -0.5)),
                          (12, (-0.3, -0.6, 18, 0, -0.5, 7, 0, -0.5)), (14, (-0.3, -0.6, 22, 0, -0.5, 8, 0, -0.5)),
                          (18, (-0.3, -0.6, 28, 0, -0.5, 10, 0, -0.5)), (22, (-0.3, -0.6, 35, 0, -0.5, 14, 0, -0.5)))],
       status='estimate',
       notes='not identical with an ISO standard and not a copy of DIN 508. Not entered: slots 28 mm and above, the '
             'chamfer n and the height h (no tolerance given), the symmetry z')
_table('toltab:is2015:family-columns', 'Which IS 2015 column a T-nut family dimension is', 'family-rule', '',
       'IS 2015:1977, Specification for T-nuts (first revision)', 'IS 2015:1977 Table 1', 'tolsrc:is-2015-1977',
       {'<dims key>': '{column: the Table 1 dimension, nominal: its column in toltab:is2015:tnut (null = the slot size)}',
        'why_estimate / replace_with': 'why the answer is an estimate and what replaces it'},
       [('din508', dict(
           dims={'slot_a': dict(column='a', nominal=None), 'e': dict(column='s', nominal='s'),
                 'k': dict(column='k', nominal='k')},
           why_estimate=['the part family names DIN 508, which is not held',
                         'IS 2015 is an Indian national standard for the same kind of part, not a copy of DIN 508 and '
                         'not identical with an ISO standard'],
           replace_with="the tolerance of the standard the part is bought to, the maker's stated tolerance, or a "
                        'measurement'))], status='estimate')

# ---- IS 5369:1975 precision washers ----
_P = 'IS 5369:1975'
_table('toltab:is5369:zones', 'Precision washer: tolerance zone of hole and outside diameter', 'banded', '', _P,
       _P + ' Table 1 (precision washers)', 'tolsrc:is-5369-1975', {'zone': 'ISO 286 class', 'band': 'the diameter, mm'},
       [('d1', 0, 10, dict(zone='H13')), ('d1', 10, 180, dict(zone='H14')),
        ('d2', 0, 50, dict(zone='h14')), ('d2', 50, 250, dict(zone='h15'))])
_table('toltab:is5369:thickness', 'Precision washer: thickness, parallelism and flatness', 'banded', '', _P,
       _P + ' Table 2 (precision washers)', 'tolsrc:is-5369-1975',
       {'plus_minus': '+/- s, mm', 'parallelism': 't, mm', 'flatness': 'e, mm', 'band': 'thickness, mm'},
       [('h', lo, hi, dict(plus_minus=s, parallelism=t, flatness=e)) for lo, hi, s, t, e in (
           (0, 1, 0.1, 0.05, 0.1), (1, 2.5, 0.2, 0.1, 0.2), (2.5, 4, 0.3, 0.15, 0.3), (4, 6, 0.6, 0.2, 0.4),
           (6, 10, 1, 0.3, 0.6), (10, 18, 1.2, 0.4, 1))])

# ---- bearing abutment dimensions, as each maker's product page gives them ----
_table('toltab:bearing-abutment', 'Deep groove ball bearing abutment dimensions', 'per-key', 'bearing-ball',
       '', "each maker's product page (the entry's sources)", '',
       {'da_min_mm': 'smallest shaft shoulder that still bears on the inner ring',
        'da_max_mm': '{maker designation: largest shoulder clear of the seal}; empty for an open bearing',
        'Da_max_mm': 'largest housing shoulder bore that still bears on the outer ring',
        'ra_max_mm': 'largest shaft or housing fillet radius', 'sources': 'TolSource names'},
       [('6001', dict(da_min_mm=14.0,
                      da_max_mm={'NSK 6001DDU (contact seals)': 15.5, 'NTN 6001JRXLLBCM (sealed)': 16.0},
                      Da_max_mm=26.0, ra_max_mm=0.3,
                      sources=['tolsrc:schaeffler-6001-c-2hrs', 'tolsrc:ntn-6001jrxllbcm-5k', 'tolsrc:nsk-6001ddu'])),
        ('608', dict(da_min_mm=10.0, da_max_mm={}, Da_max_mm=20.0, ra_max_mm=0.3,
                     sources=['tolsrc:schaeffler-608', 'tolsrc:ntn-608']))],
       notes='a value the makers disagree on is kept as each maker\'s number; a check takes the most restrictive')

# ---- gdt-19b: the dimension report's own vocabulary (which dims_json key of a mech feature is what) ----
_LENGTHS = (
    ('d d1 d2 h depth length thickness slot_w width_bottom opening inner_width wall slot_top W H grid base_top '
     'profile_h size_x size_y size_z slot_travel_mm pilot_d pitch', ''),
    ('L thread_length k dk dw height width od D flat_depth flat_length travel',
     'screws, rods and plates: overall length, thread length, head height and diameter, washer-face diameter, flats'),
    ('s', 'width across flats of a hexagon head (its product standard prints the limits)'),
    ('side', 'gdt-12, checked in mech: the side of a square face (motor frames and plates)'),
    ('counterbore', 'gdt-12, checked in mech: the depth of a counterbore under a screw head (motor plates)'))
_table('toltab:dimension-report:keys', 'Dimension report: what each dims key of a mech feature is', 'per-key', '',
       '', "mech's catalogue vocabulary as seeded 2026-12-18 (mech_catalog_seed dims_json keys)", '',
       {'class': "'length' = a length in mm drawn on the part | 'not-a-length' = a direction, a reference to the mate "
                 "or a derived number | 'unclassified' = seen in mech's seed, meaning not checked: stays unknown",
        'zero_means_absent': 'true where 0 means the feature has none of it, so no dimension is reported',
        'note': 'what the key is'},
       [(k, dict({'class': 'length', 'note': note}, **({'zero_means_absent': True} if k == 'counterbore' else {})))
        for keys, note in _LENGTHS for k in keys.split()]
       + [(k, {'class': 'not-a-length', 'note': ''}) for k in (
           'normal_x', 'normal_y', 'normal_z', 'nominal_screw_d', 'engagement_available_mm', 'tap', 'starts', 'teeth',
           'count', 'keyed_to')]
       + [(k, {'class': 'unclassified', 'note': ''}) for k in ('slot_a', 'e', 'f', 'C', 'B', 'lead')],
       notes='the self-test compares the unclassified keys with the seed, so a key mech adds shows up as drift')
_table('toltab:dimension-report:owned', 'Dimension report: dimensions owned by the size rules', 'per-key', '', '',
       'gdt-feature-limits (tolerancing.custom.tol_feature_checks): the size rules per feature kind', '',
       {'keys': 'the dims keys of a feature of this kind whose limits gdt-feature-limits gives'},
       [('thread', dict(keys=['d', 'pitch', 'pilot_d'])), ('bore', dict(keys=['d', 'd1'])), ('shaft', dict(keys=['d']))])
_table('toltab:iso492:ring-width-families', 'Bearing families whose ring width ISO 492 tolerances', 'family-rule',
       '', 'IS 5692:1988 (= ISO 492-1986)', 'IS 5692:1988 (= ISO 492-1986) clause 4.1.1, Tables 1-2 (radial bearings)',
       'tolsrc:is-5692-1988', {'keys': 'the dims keys of a bore or shaft feature that are the ring width'},
       [('bearing-ball', dict(keys=['depth', 'length']))])

