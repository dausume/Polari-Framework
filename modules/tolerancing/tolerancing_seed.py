"""
@module tolerancing.tolerancing_seed

Seed rows of the tolerancing module (arc gdt): the free standards every rule is cited to, one small WORKED EXAMPLE
(a plate with a datum face, a datum bore and a dowel pin hole, the pin, their fit, a position frame at MMC and a
stack - named 'example:' and not a real part; gdt-2 adds an M6 6H/6g screw in a tapped hole), the v1909 axial-flux
gap stack motors-axf-gap-stack reads (gdt-4), and the read-only analyses with their run-solutions.
No process capability is seeded: with no measured or cited basis it would be a number from nowhere. gdt-7 rows
(standards, maker drawings, maker size rows, the printed-plate general tolerance) live in tolerancing_gdt7_seed.
"""
import json

from polariNoCode import graph_builder as gb

from tolerancing.objects.tol._shared import PROV
from tolerancing.tolerancing_relations_seed import SEED_STANDARD_RELATIONS
from tolerancing.tolerancing_gdt7_seed import SEED_GDT7_SOURCES, SEED_GENERAL, SEED_MAKER_SIZES
from tolerancing.tolerancing_gdt11_seed import SEED_GDT11_CAPABILITIES
from tolerancing.tolerancing_gdt9_seed import SEED_GDT9_DATUMS, SEED_GDT9_FRAMES, SEED_GDT9_GENERAL


def _j(x):
    return json.dumps(x, sort_keys=True)


_BIS = 'https://law.resource.org/pub/in/bis/S01/'
_ACCESS = ('Indian Standard posted for public access by Public.Resource.Org (law.resource.org); read and cited, '
           'never copied into the repository')


def _src(key, designation, title, identical, superseded, file, sha, size, fetched='2026-12-15'):
    return dict(name='tolsrc:' + key, display_name=designation, designation=designation, title=title,
                identical_with=identical, superseded_by=superseded, url=_BIS + file, sha256=sha, bytes=size,
                fetched=fetched, access_note=_ACCESS, is_prior=True, provenance_id=PROV, notes='')


SEED_SOURCES = [
    _src('is-919-1-1993', 'IS 919-1:1993', 'ISO systems of limits and fits, part 1: bases of tolerances, deviations '
         'and fits', 'ISO 286-1:1988', 'IS 919-1:2014 (= ISO 286-1:2010)', 'is.919.1.1993.pdf',
         '2a12d742462340ebe0aed71964a01824168121aa8c71cd12c84268061fa1f3f1', 2972560),
    _src('is-919-2-1993', 'IS 919-2:1993', 'ISO systems of limits and fits, part 2: tables of standard tolerance '
         'grades and limit deviations for holes and shafts', 'ISO 286-2:1988', '', 'is.919.2.1993.pdf',
         '32d9eb3dc62fcfcee75b6bd83cb84f16e356e0ed8463a47f5452495cae68de56', 4170689),
    _src('is-8000-1-1985', 'IS 8000-1:1985', 'Geometrical tolerancing: tolerancing of form, orientation, location and '
         'run-out', 'ISO 1101:1983', 'IS 8000-1:2019 (= ISO 1101:2017)', 'is.8000.1.1985.pdf',
         '81c6c619a72146f64f236658e556c6d5739473bcfd72054af6361cd80b0872cf', 2341755),
    _src('is-8000-2-1992', 'IS 8000-2:1992', 'Geometrical tolerancing: maximum material principles', 'ISO 2692:1988',
         '', 'is.8000.2.1992.pdf', '9cb7ba6374dce3e618f9e83e523d854e8bb149f81286a015c1d569915c5ab566', 2218324),
    _src('is-8000-3-1992', 'IS 8000-3:1992', 'Geometrical tolerancing: dimensioning and tolerancing of profiles',
         'ISO 1660:1987', 'IS 8000-3:2023 (= ISO 1660:2017)', 'is.8000.3.1992.pdf',
         'ce44305e55b08b27760d248498586f5929f5fe9c52638cffc92fae37a5da771a', 1159524),
    _src('is-8000-4-1976', 'IS 8000-4:1976', 'Geometrical tolerancing: practical examples of indications on drawings',
         '', '', 'is.8000.4.1976.pdf', '77fc2837fad821093c87ec17239c7b04addcfa5fbc38ebd6574863f5685d3efb', 1250647),
    # gdt-2: ISO metric screw threads
    _src('is-14962-1-2001', 'IS 14962-1:2001', 'ISO general purpose metric screw threads - tolerances, part 1: '
         'principles and basic data', 'ISO 965-1:1998', '', 'is.14962.1.2001.pdf',
         'c01fe5ce6ce5a86fe5a48298cb8c0da4e58f0fe38f17ad2eb2c976d0fa12ace0', 2686771, '2026-12-16'),
    _src('is-14962-2-2001', 'IS 14962-2:2001', 'ISO general purpose metric screw threads - tolerances, part 2: limits '
         'of sizes for general purpose external and internal screw threads, medium quality', 'ISO 965-2:1998', '',
         'is.14962.2.2001.pdf', '903505017ce557c03066e872b8f550f2ad6b01d5fc8c9fdaf574c5f955d02bdb', 1233875,
         '2026-12-16'),
    _src('is-4218-1-2001', 'IS 4218-1:2001', 'ISO general purpose metric screw threads, part 1: basic profile',
         'ISO 68-1:1998', '', 'is.4218.1.2001.pdf',
         'e9be8ba9cfb4e127df8998ab7af1d4c253d09e46324a4863e2a3b22bd2605841', 1098633, '2026-12-16'),
    _src('is-4218-3-1999', 'IS 4218-3:1999', 'ISO general purpose metric screw threads, part 3: basic dimensions',
         'ISO 724:1993', '', 'is.4218.3.1999.pdf',
         '712275baf9d2e73401e92941ee8ab9f32954fa1c647398ec7a437c45d7d63aa0', 1563973, '2026-12-16'),
    # gdt-5 / gdt-6: clearance holes and radial bearing rings
    _src('is-1821-1987', 'IS 1821:1987', 'Dimensions for clearance holes for bolts and screws', 'ISO 273:1979', '',
         'is.1821.1987.pdf', 'eebaab70b3c59273b886c6449fc331736b5cf63370907c514d459db548c33369', 919565, '2026-12-16'),
    _src('is-5692-1988', 'IS 5692:1988', 'Tolerances for radial rolling bearings', 'ISO 492-1986 (full conformity)',
         'IS 5692:2024 (= ISO 492:2023)', 'is.5692.1988.pdf',
         '0900dcd492cc2207c289ddd4a34f39888389593f1cd7c8e7ce099da4df7482bc', 1339990, '2026-12-16'),
]

_EX = dict(is_prior=True, provenance_id=PROV, notes='worked example, not a real part')
SEED_DATUMS = [
    dict(name='example:datum-A', display_name='A - the plate face', letter='A', part_ref='example:plate',
         feature_ref='example:plate-face', datum_kind='plane', **_EX),
    dict(name='example:datum-B', display_name='B - the 22 mm bore axis', letter='B', part_ref='example:plate',
         feature_ref='example:plate-bore', datum_kind='axis', **_EX),
]
SEED_SIZES = [
    dict(name='example:pin-hole', display_name='dowel hole 8 H7', feature_ref='example:plate-pin-hole', kind='hole',
         nominal_mm=8.0, tolerance_class='H7', source_ref='tolsrc:is-919-1-1993', **_EX),
    dict(name='example:pin', display_name='dowel pin 8 g6', feature_ref='example:pin', kind='shaft', nominal_mm=8.0,
         tolerance_class='g6', source_ref='tolsrc:is-919-1-1993', **_EX),
    dict(name='example:plate-thickness', display_name='plate thickness 6 +/-0.1', feature_ref='example:plate',
         kind='other', nominal_mm=6.0, upper_dev_um='100', lower_dev_um='-100', **_EX),
]
SEED_FRAMES = [
    dict(name='example:pin-hole-position', display_name='pin hole: position 0.05 dia at MMC to A, B',
         feature_ref='example:plate-pin-hole', characteristic='position', zone_mm='0.05', zone_shape='diameter',
         material_modifier='MMC', datum_refs_json=_j(['example:datum-A', 'example:datum-B']),
         size_ref='example:pin-hole', source_ref='tolsrc:is-8000-2-1992', **_EX),
    dict(name='example:plate-face-flatness', display_name='plate face: flatness 0.02', feature_ref='example:plate-face',
         characteristic='flatness', zone_mm='0.02', zone_shape='width', source_ref='tolsrc:is-8000-1-1985', **_EX),
]
SEED_THREADS = [
    dict(name='example:clamp-screw', display_name='clamp screw M6 (no class written: 6g)', feature_ref='example:screw',
         kind='external', designation='M6', source_ref='tolsrc:is-14962-1-2001', **_EX),
    dict(name='example:plate-tap', display_name='tapped hole M6-6H, 9 mm of thread', feature_ref='example:plate-tap',
         kind='internal', designation='M6-6H', engagement_mm='9', source_ref='tolsrc:is-14962-1-2001', **_EX),
]
SEED_FITS = [
    dict(name='example:pin-fit', display_name='dowel pin in its hole, 8 H7/g6', hole_ref='example:pin-hole',
         shaft_ref='example:pin', intent='clearance', **_EX),
    dict(name='example:clamp-thread-fit', display_name='clamp screw in the tapped hole, M6 6H/6g',
         hole_ref='example:plate-tap', shaft_ref='example:clamp-screw', intent='clearance', **_EX),
]
SEED_STACKS = [
    dict(name='example:pin-protrusion', display_name='pin protrusion above the plate face',
         from_datum_ref='example:datum-A', method='worst-case',
         links_json=_j([{'ref': 'pin length 10 +/-0.05', 'sign': 1, 'nominal_mm': 10, 'plus_mm': 0.05, 'minus_mm': 0.05},
                        {'ref': 'plate thickness', 'sign': -1, 'size_ref': 'example:plate-thickness'}]),
         requirement_min_mm='3.8', requirement_max_mm='4.2', **_EX),
    # gdt-4: a real design's air gap (motors-axf-gap-stack reads it; the level decides the link tolerances)
    dict(name='axf-v1909-n50-2ph:gap-pair', display_name='v1909 axial flux: both air gaps together',
         from_datum_ref='', method='worst-case',
         links_json=_j([{'ref': 'magnet face to magnet face, both rotors', 'sign': 1, 'nominal_mm': 8.4,
                         'capability_ref': 'process:fdm-print', 'per_level': True},
                        {'ref': 'stator axial thickness (two printed plates)', 'sign': -1, 'nominal_mm': 6.4,
                         'capability_ref': 'process:fdm-print', 'per_level': True}]),
         requirement_min_mm='0', is_prior=True, provenance_id=PROV,
         notes='MotorDesignDefinition axf-v1909-n50-2ph: stator_axial_mm 6.4 (Michel Dhoore\'s stator Pad001) and '
               'gap_mm 1.0 each side (the design\'s own assumption, not drawn), so magnet face to magnet face = '
               '6.4 + 2 x 1.0 = 8.4 mm. What sets that spacing on the shaft is not drawn in v1909: one link stands '
               'for it, held to the printed process. Closing = the sum of both gaps; the requirement is that it '
               'stays open (motors-axf-gap-stack checks each gap).'),
]

SEED_SOURCES = SEED_SOURCES + SEED_GDT7_SOURCES
# gdt-13: fastener product grades (read 2026-12-18)
SEED_SOURCES = SEED_SOURCES + [
    _src('is-1367-2-2002', 'IS 1367 (Part 2):2002', 'Technical supply conditions for threaded steel fasteners, part '
         '2: tolerances for fasteners - bolts, screws, studs and nuts - product grades A, B and C',
         'ISO 4759-1:2000', '', 'is.1367.2.2002.pdf', '970774660c5e9686dbbbc9d3f4176ce9a688fefedada97ab5c438de01fc8772a', 2562828, fetched='2026-12-18'),
    _src('is-2269-2006', 'IS 2269:2006', 'Hexagon socket head cap screws', 'ISO 4762:2004', '', 'is.2269.2006.pdf',
         '8a18f73990b4f3584889d66d5a6b5c13f32c4c85ff3a5e801f19d41199fd37d0', 1705221, fetched='2026-12-18'),
    _src('is-6094-1-2006', 'IS 6094 (Part 1):2006', 'Hexagon socket set screws, part 1: with flat point',
         'ISO 4026:2003', '', 'is.6094.1.2006.pdf', 'f84c699d0e7d9cc241dbb95b3b691722fd0516be1f2c454f1cd9f94369bae940', 1223549, fetched='2026-12-18'),
    _src('is-15274-2003', 'IS 15274:2003', 'Tolerances for fasteners: plain washers for bolts, screws and nuts - '
         'product grades A and C', 'ISO 4759-3:2000', '', 'is.15274.2003.pdf', 'ba8844fc795f7d23116ddf8ab05b41a84aa94d91da9c5ccf8d024bbe9161511e', 1126823, fetched='2026-12-18'),
    _src('is-1364-3-2002', 'IS 1364 (Part 3):2002', 'Hexagon head bolts, screws and nuts of product grades A and B, '
         'part 3: hexagon nuts, style 1', 'ISO 4032:1999', '', 'is.1364.3.2002.pdf', 'cd235ea2ae3078a4094e1b38f3f59a3360a023b0a9fa24df92c5b2e9c02614db', 1282355, fetched='2026-12-18'),
    _src('is-1364-4-2003', 'IS 1364 (Part 4):2003', 'Hexagon head bolts, screws and nuts of product grades A and B, '
         'part 4: hexagon thin nuts (chamfered)', 'ISO 4035:1999', '', 'is.1364.4.2003.pdf', 'f7df617c480dd001a0f35785961ee8c96ed5a2b3af9faca6cd6157b5679339b5', 1265190, fetched='2026-12-18'),
    dict(_src('is-6477-1983', 'IS 6477:1983', 'Dimensions for wrought aluminium and aluminium alloys, extruded hollow '
              'sections', '', '', 'is.6477.1983.pdf', '27f2f365bfd28ee71a4ed662598d0273b498f76e070205c808658493bf22654c', 2187115, fetched='2026-12-18'),
         url=_BIS.replace('/S01/', '/S10/') + 'is.6477.1983.pdf',
         notes='not identical with an ISO standard; used only for estimates (gdt-15)'),
    _src('is-1364-2-2002', 'IS 1364 (Part 2):2002', 'Hexagon head bolts, screws and nuts of product grades A and B, '
         'part 2: hexagon head screws', 'ISO 4017:1999', '', 'is.1364.2.2002.pdf',
         'a51900a962758a54543a2d4892f54f33d439cfba5338b215614abcfe5aa16948', 1532202, fetched='2026-12-19'),
    _src('is-7485-1-2005', 'IS 7485 (Part 1):2005', 'Countersunk flat head screws (common head style) with type H or '
         'type Z cross recess, product grade A, part 1: steel of property class 4.8', 'ISO 7046-1:1994', '',
         'is.7485.1.2005.pdf', 'f7a148dc722120df03220dedc4d68303c0c4e552a4916171e2a3c03c97286d62', 1203233,
         fetched='2026-12-19'),
    dict(_src('is-2015-1977', 'IS 2015:1977', 'Specification for T-nuts (first revision)', '', '', 'is.2015.1977.pdf',
              'a2aa2dcda76286cd4ad632fac590732c0a5667bb952f10b0d0652135a3666330', 915039, fetched='2026-12-19'),
         notes='not identical with an ISO standard and not a copy of DIN 508; used only for estimates (gdt-17)'),
]
SEED_SIZES = SEED_SIZES + SEED_MAKER_SIZES
TABLES = {'TolSource': SEED_SOURCES, 'TolDatum': SEED_DATUMS + SEED_GDT9_DATUMS, 'TolSizeTolerance': SEED_SIZES,
          'TolFeatureControl': SEED_FRAMES + SEED_GDT9_FRAMES, 'TolFit': SEED_FITS, 'TolStack': SEED_STACKS, 'TolProcessCapability': SEED_GDT11_CAPABILITIES,
          'TolThreadTolerance': SEED_THREADS, 'TolGeneralTolerance': SEED_GENERAL + SEED_GDT9_GENERAL}
# gdt-10: position zones derived from the fit; computed from the tables above, so they are added after them
from tolerancing.tolerancing_gdt10_seed import plate_position_rows  # noqa: E402
SEED_GDT10_DATUMS, SEED_GDT10_FRAMES = plate_position_rows()
TABLES['TolStandardRelation'] = SEED_STANDARD_RELATIONS
from tolerancing.tolerancing_tables_seed import SEED_STANDARD_TABLES, SEED_STANDARD_TABLE_ENTRIES  # noqa: E402
from tolerancing.tolerancing_tables_data_seed import SEED_DATA_TABLES, SEED_DATA_TABLE_ENTRIES  # noqa: E402
TABLES['TolStandardTable'] = SEED_STANDARD_TABLES + SEED_DATA_TABLES     # gdt-19: the standards' tables as rows
TABLES['TolStandardTableEntry'] = SEED_STANDARD_TABLE_ENTRIES + SEED_DATA_TABLE_ENTRIES
TABLES['TolDatum'] = TABLES['TolDatum'] + SEED_GDT10_DATUMS
TABLES['TolFeatureControl'] = TABLES['TolFeatureControl'] + SEED_GDT10_FRAMES

_A = (
    ('gdt-limits', 'tol_limits', {'nominal_mm': 'nominal size in mm', 'tolerance_class': "ISO class, e.g. 'H7', 'g6'"},
     'The two limits of an ISO tolerance class at a size, from the IS 919-1 tables (metric).'),
    ('gdt-fit-check', 'tol_fit_check', {'fit': 'TolFit name', 'hole_class': 'or: hole class', 'shaft_class':
                                        'and shaft class', 'nominal_mm': 'and the nominal size in mm',
                                        'intent': 'clearance / transition / interference'},
     'A fit: smallest and largest clearance, its kind, and the verdict against its intent and requirement.'),
    ('gdt-frame-check', 'tol_frame_check', {'frame': 'TolFeatureControl name'},
     'One feature control frame: well formed for its characteristic (IS 8000-1), datums resolve, virtual size at MMC / '
     'LMC (IS 8000-2).'),
    ('gdt-bonus', 'tol_bonus', {'frame': 'TolFeatureControl name', 'actual_mm': 'measured size of the feature'},
     'The geometrical zone allowed at a measured size: the bonus of the maximum material principle.'),
    ('gdt-stack-check', 'tol_stack_check', {'stack': 'TolStack name'},
     'A dimension chain from a datum: worst case and RSS against its requirement.'),
    ('gdt-sources', 'tol_sources', {}, 'The free standards every rule is cited to, with checksums.'),
    ('gdt-formula-crosscheck', 'tol_formula_crosscheck', {},
     'IS 919-1 Annex A formulae against its published tables: how many agree, and where they do not.'),
    # gdt-2: ISO metric screw threads
    ('gdt-thread-limits', 'tol_thread_checks:tol_thread_limits',
     {'designation': "e.g. 'M10x1.25-6g', 'M8' (no class = medium 6H / 6g)", 'kind': 'internal / external',
      'engagement_mm': 'length of engagement (decides S / N / L)', 'thread': 'or: a TolThreadTolerance name'},
     'Pitch and crest diameter limits of an ISO metric thread, from the IS 14962-1 (= ISO 965-1) tables.'),
    ('gdt-thread-fit', 'tol_thread_checks:tol_thread_fit',
     {'designation': "a fit, e.g. 'M6-6H/6g'", 'internal': 'or: the internal thread', 'external': 'and the external',
      'engagement_mm': 'length of engagement'},
     'The flank clearance of a thread fit on the pitch diameter, and whether the fit is one IS 14962-1 prefers.'),
    ('gdt-thread-crosscheck', 'tol_thread_checks:tol_thread_crosscheck', {},
     'IS 14962-1 clause 13 formulae and the IS 14962-2 printed limits against the tables: how many agree.'),
    # gdt-3: mech's features read their tolerances
    ('gdt-feature-limits', 'tol_feature_checks:tol_feature_limits',
     {'feature': 'a MechFeature name', 'variant': 'or: every feature of a MechPartVariant', 'limit': 'rows shown'},
     'The limits of mech\'s thread / bore / shaft features and where each came from (a row, its dims, or the thread '
     'standard\'s default class); unknown where no class is stated.'),
    ('gdt-feature-fit', 'tol_feature_checks:tol_feature_fit',
     {'feature_a': 'a MechFeature name', 'feature_b': 'the mating MechFeature'},
     'Two mating mech features: their fit (threads on the pitch diameter, bores and shafts by ISO class).'),
    # gdt-5 / gdt-6: clearance holes (IS 1821 = ISO 273) and radial bearing rings (IS 5692 = ISO 492)
    ('gdt-clearance-hole', 'tol_hole_bearing_checks:tol_clearance_hole',
     {'thread': "e.g. 'M5' or 'M5x0.8-6g'", 'series': 'fine / medium / coarse', 'hole_mm': 'or: a drawn hole'},
     'A clearance hole: the d_h of a series (its H12 / H13 / H14 limits are informative) or where a drawn hole sits, '
     'and the room the bolt has against its major diameter limits.'),
    ('gdt-bearing-limits', 'tol_hole_bearing_checks:tol_bearing_limits',
     {'d': 'bore (mm)', 'D': 'outside diameter (mm)', 'tolerance_class': 'Normal / 6',
      'diameter_series': 'ISO 15 diameter series (picks V_dp)', 'capped': 'shielded / sealed'},
     'Radial bearing ring limits by IS 5692 (= ISO 492): mean bore and outside diameter, variations and runout.'),
    ('gdt-bearing-fit', 'tol_hole_bearing_checks:tol_bearing_fit',
     {'d': 'bore (mm)', 'shaft_class': "e.g. 'k5', 'h6'", 'D': 'outside diameter (mm)',
      'housing_class': "e.g. 'H7'", 'tolerance_class': 'Normal / 6'},
     'A bearing on its shaft and in its housing: clearance, transition or interference on the mean diameters.'),
    ('gdt-hole-bearing-crosscheck', 'tol_hole_bearing_checks:tol_hole_bearing_crosscheck', {},
     "mech's ISO 273 table against the standard, class 6 inside Normal, mech's bearing rings that carry an ISO 286 "
     'class, and mech\'s clearance holes drawn below the fine series.'),
    # gdt-7: what the standards alone left open
    ('gdt-general-tolerance', 'tol_general_checks:tol_general_tolerance',
     {'designation': "ISO 2768 class, e.g. 'm', 'mK'", 'nominal_mm': 'a size', 'kind': 'linear / broken-edge / '
      'angular / straightness / flatness / perpendicularity / symmetry / runout', 'length_mm': 'for angles and form'},
     'General tolerances (IS 2102-1 / -2 = ISO 2768-1 / -2) for a dimension without its own tolerance.'),
    ('gdt-trapezoid-limits', 'tol_general_checks:tol_trapezoid_limits',
     {'designation': "e.g. 'Tr8x2', 'Tr8x8(P2)-7e'", 'kind': 'internal / external', 'starts': 'number of starts',
      'engagement_mm': 'length of engagement'},
     'ISO metric trapezoidal thread limits (IS 7008-4 = ISO 2903); no class = the recommended 7H / 7e.'),
    ('gdt-washer-limits', 'tol_general_checks:tol_washer_limits',
     {'d1': 'hole (mm)', 'd2': 'outside (mm)', 'h': 'thickness (mm)'},
     'Plain washer limits, IS 5369 precision grade.'),
    ('gdt-bearing-series', 'tol_general_checks:tol_bearing_series', {'d': 'bore (mm)', 'D': 'outside (mm)'},
     'The ISO 15 diameter series of a radial bearing (IS 5669), which picks its V_dp.'),
    ('gdt-constraint-coverage', 'tol_general_checks:tol_constraint_coverage', {},
     "Over mech's features: how many are constrained, by what, and every reason the rest are not."),
    # gdt-9: a definition paired with its GD&T
    ('gdt-dimension-limits', 'tol_pairing_checks:tol_dimension_limits',
     {'feature': 'a MechFeature name', 'variant': 'or: a MechPartVariant', 'family': 'or: a MechPartFamily',
      'limit': 'rows shown'},
     'Every drawn linear dimension of mech features (slots, grid cells, counterbores, faces) with the limits the '
     "part's declared general tolerance gives it; unknown where none is declared."),
    # gdt-10: position zones from the fit, checked by simulation
    ('gdt-position-from-fit', 'tol_position_checks:tol_position_from_fit',
     {'hole': 'a clearance-hole MechFeature', 'mate': 'the thread it bolts to (fixed) or the second clearance hole '
      '(floating)', 'joint': 'fixed / floating', 'hole_share': "fixed joint: the hole's share of the budget (0.5)"},
     'The position zone a screw joint leaves: smallest hole minus largest screw, whole for a floating joint, shared '
     'with the thread for a fixed one; and whether the way the part is made can hold it.'),
    ('gdt-position-sim', 'tol_position_checks:tol_position_sim',
     {'hole': 'a clearance-hole MechFeature', 'mate': 'the thread or second hole', 'joint': 'fixed / floating',
      'hole_share': "the hole's share (0.5)", 'screws': 'screws in the pattern (4)', 'samples': 'assemblies (20000)',
      'seed': 'random seed (1)'},
     'A seeded simulation of the joint: it must assemble every time inside the derived zones and fail some of the '
     'time past them; also the fraction that fits when the part strays as far as its own tolerance allows.'),
    # gdt-11: an estimate of what a clearance hole should be drawn with
    ('gdt-position-estimate', 'tol_position_checks:tol_position_estimate',
     {'hole': 'a clearance-hole MechFeature', 'joint': 'fixed / floating', 'hole_share': "the hole's share (0.5)",
      'position_pm_mm': 'hole-centre accuracy per axis to assume (default: the estimate row)',
      'screws': 'screws in the pattern (4)', 'samples': 'assemblies (20000)', 'seed': 'random seed (1)'},
     'An ESTIMATE: the hole as drawn and as each IS 1821 clearance series with its tolerance field, simulated '
     'against an assumed hole-centre accuracy; names the tightest series that fits. Never a verdict.'),
    # gdt-14: DIN <-> ISO / EN counterparts
    ('gdt-standard-counterparts', 'tol_standard_relations:tol_standard_counterparts',
     {'standard': "a designation, either side: 'DIN 912' or 'ISO 4762'", 'family': 'or: a MechPartFamily'},
     'Which standards a list names as counterparts of this one, both directions, or for every mech part family. A '
     'counterpart is not an identity: no value is carried across.'),
    # gdt-18: how much of a parts list rests on open tolerances; assembly approaches in that order
    ('gdt-parts-coverage', 'tol_coverage:tol_parts_coverage',
     {'parts': 'a parts list: {"iso7380-1-M5x12": 80, ...} or "iso7380-1-M5x12 x 80, iso4035-M5 x 80"'},
     'How much of a parts list has tolerances from an open source: per part, dimensions with limits, estimated, '
     'unknown or outside; for a screw that is not fully covered, the fully covered screws of the same thread and '
     'length and what differs. It does not say the joint is strong enough.'),
    ('gdt-assembly-coverage', 'tol_coverage:tol_assembly_coverage',
     {'assembly': 'a MechAssembly'},
     'A stored assembly at three levels: how much of the whole assembly, of each sub-assembly unit of its assembly '
     'plan, and of each part rests on open tolerances, the lowest-covered first. It orders; it does not pass or fail.'),
    ('gdt-rank-approaches', 'tol_coverage:tol_rank_approaches',
     {'approaches': '{"approach name": {"variant": count, ...}, ...}'},
     'Several assembly approaches in order of how much of each rests on open tolerances. Every approach stays in '
     'the answer with its rank and what it is missing; the score orders, it does not pass or fail.'),
    ('gdt-definition-pairing', 'tol_pairing_checks:tol_definition_pairing',
     {'variant': 'a MechPartVariant', 'family': 'or: a MechPartFamily'},
     'Per part variant, whether its definition is paired with GD&T: sized features, drawn dimensions, datums and '
     'feature control frames, with every gap named.'),
)
SEED_GDT_ANALYSES = [dict(name=n, domain='tolerancing',
                          callable_ref='tolerancing.custom.' + (fn if ':' in fn else 'tol_checks:' + fn),
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc gdt', _converge=('callable_ref', 'description', 'params_json'))
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('gdt-', 'gdt-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': '', '_converge': ('definition', 'contract_json')}


SEED_GDT_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    import tolerancing.tolerancing_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in TABLES.items() if rows]
            + [('AnalysisDefinition', AnalysisDefinition, SEED_GDT_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_GDT_SOLUTIONS)])


TOLERANCING_SEED_PAIRS = _pairs()
