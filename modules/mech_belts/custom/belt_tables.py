"""
@module mech_belts.custom.belt_tables

Open-only reference tables for belts, pulleys, chains and hubs (arc mbl-1b, Dustin 2026-12-12: "remove the not open
ones completely"; "we have to have primary open source options for everything"). Two parts:

- RESEARCH: rows from suite AI-Notes/plans/research_notes/transmission_belts_pulleys_chains.md whose every source is
  open (NopSCADlib GPL-3.0, FreeCAD Gears GPL-3.0, bd_warehouse / cq_warehouse Apache-2.0, BOSL2 BSD-2, Wikipedia
  CC BY-SA, our own pitch math). Every catalogue, distributor and no-licence source was removed, not kept as reference.
- vendored(): parsed at import from pinned open files, never executed: FreeCAD Gears timinggear.py (this module's
  custom/upstream/freecad-gears-1c27042) and NopSCADlib belts.scad / pulleys.scad (mech's custom/upstream/
  nopscadlib-00ec289).
"""
# flake8: noqa
import ast
import os

from mech.custom.catalog_import import BELT_FIELDS, NOP_DIR, PULLEY_FIELDS, UPSTREAM, parse_scad_tuples

FCG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'upstream', 'freecad-gears-1c27042')
FCG_SRC = 'FreeCAD Gears timinggear.py @1c27042 (GPL-3.0)'
NOP_SRC = 'NopSCADlib %s @00ec289 (GPL-3.0-or-later)'
#: trade names are aliases only (D-mbl-1); the generic ident is G / H + pitch
_ALIAS = {'gt': 'GT', 'htd': 'HTD'}


def _fcg_data():
    tree = ast.parse(open(os.path.join(FCG, 'freecad', 'gears', 'timinggear.py')).read())
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == 'TimingGear':
            for st in node.body:
                if isinstance(st, ast.Assign) and any(getattr(t, 'id', '') == 'data' for t in st.targets):
                    return ast.literal_eval(st.value)
    return {}


def vendored():
    out = []
    rows = []
    for key, d in _fcg_data().items():
        fam = 'curvilinear-g' if key.startswith('gt') else 'curvilinear-h'
        letter = 'G' if fam.endswith('g') else 'H'
        rows.append(dict(family=fam, ident='%s%gM' % (letter, d['pitch']), aliases=[key.upper(), '%s %gM' % (
            _ALIAS['gt' if key.startswith('gt') else 'htd'], d['pitch'])], pitch_mm=d['pitch'], pld_mm=d.get('u'),
            tooth_height_mm=d.get('h'), belt_height_mm=d.get('H'),
            rack={k: d[k] for k in ('r0', 'r1', 'rs', 'offset') if k in d}, source=FCG_SRC, evidence='I'))
    out.append(('freecad_gears_timing_profiles', rows))
    tup = parse_scad_tuples(os.path.join(UPSTREAM, NOP_DIR, 'vitamins', 'belts.scad'))
    strips, profiles = [], {}
    for name, vals in tup.items():
        f = dict(zip(BELT_FIELDS, vals[1:]))
        prof = str(vals[0])
        if not isinstance(f.get('pitch'), (int, float)):
            continue                     # the file's `belts = [T5x6, ...]` list, not a belt
        strips.append(dict(family='belt-strip', ident=name, profile=prof, pitch_mm=f['pitch'], width_mm=f['width'],
                           belt_height_mm=f['thickness'], tooth_height_mm=f['tooth_height'],
                           pld_mm=f['pitch_line_offset'], source=NOP_SRC % 'belts.scad', evidence='I'))
        if prof.startswith('T') and prof not in profiles:
            profiles[prof] = dict(family='trapezoidal-metric', ident=prof, pitch_mm=f['pitch'],
                                  belt_height_mm=f['thickness'], tooth_height_mm=f['tooth_height'],
                                  pld_mm=f['pitch_line_offset'], source=NOP_SRC % 'belts.scad', evidence='I')
    out.append(('nopscadlib_belt_profiles', list(profiles.values())))
    out.append(('nopscadlib_belts', strips))
    tup = parse_scad_tuples(os.path.join(UPSTREAM, NOP_DIR, 'vitamins', 'pulleys.scad'))
    pul = []
    for name, vals in tup.items():
        if not name.endswith(('pulley', 'idler')) and '_pulley' not in name and '_idler' not in name:
            continue
        f = dict(zip(PULLEY_FIELDS, vals[1:]))
        pul.append(dict(family='pulley' if 'idler' not in name else 'idler', ident=name,
                        **{k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in f.items()},
                        source=NOP_SRC % 'pulleys.scad', evidence='I'))
    out.append(('nopscadlib_pulleys', pul))
    return out


RESEARCH = [('',
  [{'family': 'gt_g_check',
    'profile': '2M',
    'teeth': 16,
    'pd_mm': 10.186,
    'od_mm': 9.678,
    'source': 'PD=z*p/pi, OD=PD-2*PLD; PLD 0.254 from NopSCADlib belts.scad (GPL-3.0)',
    'evidence': 'D'},
   {'family': 'gt_g_check',
    'profile': '2M',
    'teeth': 20,
    'pd_mm': 12.732,
    'od_mm': 12.224,
    'source': 'PD=z*p/pi, OD=PD-2*PLD; PLD 0.254 from NopSCADlib belts.scad (GPL-3.0)',
    'evidence': 'D'}]),
 ('',
  [{'family': 'roller_chain_ansi',
    'ansi': '25',
    'pitch_in': 0.25,
    'roller_d_in': 0.13,
    'inner_width_in': 0.125,
    'uts_lb': 780,
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '35',
    'pitch_in': 0.375,
    'roller_d_in': 0.2,
    'inner_width_in': 0.1875,
    'uts_lb': 1760,
    'note': 'bushing chain (no roller)',
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '41',
    'pitch_in': 0.5,
    'roller_d_in': 0.306,
    'inner_width_in': 0.25,
    'uts_lb': 1500,
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '40',
    'pitch_in': 0.5,
    'roller_d_in': 0.312,
    'inner_width_in': 0.3125,
    'uts_lb': 3125,
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '50',
    'pitch_in': 0.625,
    'roller_d_in': 0.4,
    'inner_width_in': 0.375,
    'uts_lb': 4880,
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '60',
    'pitch_in': 0.75,
    'roller_d_in': 0.469,
    'inner_width_in': 0.5,
    'uts_lb': 7030,
    'source': 'S-WIKI-RC',
    'evidence': 'I'},
   {'family': 'roller_chain_ansi',
    'ansi': '80',
    'pitch_in': 1.0,
    'roller_d_in': 0.625,
    'inner_width_in': 0.625,
    'uts_lb': 12500,
    'source': 'S-WIKI-RC',
    'evidence': 'I'}]),
 ('',
  [{'family': 'parallel_key',
    'standard': 'DIN 6885',
    'rows': [{'shaft_mm': [6, 8], 'b': 2, 'h': 2, 'hub_t2': 1.0, 'shaft_t': 1.2},
             {'shaft_mm': [9, 10], 'b': 3, 'h': 3, 'hub_t2': 1.4, 'shaft_t': 1.8},
             {'shaft_mm': [11, 12], 'b': 4, 'h': 4, 'hub_t2': 1.8, 'shaft_t': 2.5},
             {'shaft_mm': [13, 17], 'b': 5, 'h': 5, 'hub_t2': 2.3, 'shaft_t': 3.0},
             {'shaft_mm': [18, 22], 'b': 6, 'h': 6, 'hub_t2': 2.8, 'shaft_t': 3.5},
             {'shaft_mm': [24, 30], 'b': 8, 'h': 7, 'hub_t2': 3.3, 'shaft_t': 4.0},
             {'shaft_mm': [32, 38], 'b': 10, 'h': 8, 'hub_t2': 3.3, 'shaft_t': 5.0},
             {'shaft_mm': [40, 44], 'b': 12, 'h': 8, 'hub_t2': 3.3, 'shaft_t': 5.0}],
    'source': 'bd_warehouse data/shaft_key_parameters.csv (Apache-2.0)',
    'evidence': 'I'},
   {'family': 'flanged_bearing_idler',
    'bearing': 'F623',
    'd_mm': 3,
    'D_mm': 10,
    'B_mm': 4,
    'flange_d_mm': 11.5,
    'flange_t_mm': 1.0,
    'C_kN': 0.54,
    'C0_kN': 0.18,
    'source': 'NopSCADlib ball_bearings.scad; bd_warehouse 623 ratings',
    'evidence': 'I'},
   {'family': 'flanged_bearing_idler',
    'bearing': 'F693',
    'd_mm': 3,
    'D_mm': 8,
    'B_mm': 3,
    'flange_d_mm': 9.5,
    'flange_t_mm': 0.7,
    'source': 'NopSCADlib',
    'evidence': 'I'},
   {'family': 'flanged_bearing_idler',
    'bearing': 'F695',
    'd_mm': 5,
    'D_mm': 13,
    'B_mm': 4,
    'flange_d_mm': 15,
    'flange_t_mm': 1.0,
    'source': 'NopSCADlib',
    'evidence': 'I'},
   {'family': 'flanged_bearing_idler',
    'bearing': 'F625',
    'd_mm': 5,
    'D_mm': 16,
    'B_mm': 5,
    'flange_d_mm': 18,
    'flange_t_mm': 1.0,
    'C_kN': 1.14,
    'C0_kN': 0.38,
    'source': 'NopSCADlib; bd_warehouse 625',
    'evidence': 'I'},
   {'family': 'flanged_bearing_idler',
    'bearing': 'F624',
    'd_mm': 4,
    'D_mm': 13,
    'B_mm': 5,
    'flange_d_mm': None,
    'flange_t_mm': None,
    'C_kN': 0.936,
    'C0_kN': 0.29,
    'source': 'bd_warehouse 624 (flange not found)',
    'evidence': 'I'}]),
 ('',
  [{'family': 'generator',
    'name': 'FreeCAD Gears workbench',
    'url': 'https://github.com/looooo/freecad.gears',
    'licence': 'GPL-3.0',
    'open': True,
    'profiles': ['gt1.5',
                 'gt2',
                 'gt3',
                 'gt5',
                 'gt8',
                 'htd3',
                 'htd5',
                 'htd8',
                 'T (generic trapezoidal)',
                 'involute',
                 'cycloid',
                 'lantern'],
    'data_cited': False,
    'evidence': 'I'},
   {'family': 'generator',
    'name': 'NopSCADlib',
    'url': 'https://github.com/nophead/NopSCADlib',
    'licence': 'GPL-3.0',
    'open': True,
    'profiles': ['GT2 6/9/12', 'T5', 'T2.5', 'F623/F625/F695 idlers'],
    'data_cited': False,
    'evidence': 'I'},
   {'family': 'generator',
    'name': 'bd_warehouse',
    'url': 'https://github.com/gumyr/bd_warehouse',
    'licence': 'Apache-2.0',
    'open': True,
    'profiles': ['roller-chain sprocket (simplified form)', 'chain', 'DIN 6885 keys', 'bearings'],
    'data_cited': 'keys yes (DIN 6885, ISO 286); sprocket form not ISO 606',
    'evidence': 'I'},
   {'family': 'generator',
    'name': 'cq_warehouse',
    'url': 'https://github.com/gumyr/cq_warehouse',
    'licence': 'Apache-2.0',
    'open': True,
    'profiles': ['sprocket', 'chain'],
    'data_cited': False,
    'evidence': 'I'},
   {'family': 'generator',
    'name': 'BOSL2',
    'url': 'https://github.com/BelfrySCAD/BOSL2',
    'licence': 'BSD-2-Clause',
    'open': True,
    'profiles': ['involute gears/racks/worms only; no belt pulleys or sprockets'],
    'evidence': 'I'}])]

#: every pre-mbl-1b row name; those not rebuilt from open sources converge to an empty removed stub
OLD_NAMES = ['mbl-timing-trapezoidal-inch-mxl',
 'mbl-timing-trapezoidal-inch-xl',
 'mbl-timing-trapezoidal-inch-l',
 'mbl-timing-trapezoidal-inch-h',
 'mbl-timing-trapezoidal-inch-xh',
 'mbl-timing-trapezoidal-inch-xxh',
 'mbl-timing-trapezoidal-metric-t2.5',
 'mbl-timing-trapezoidal-metric-t5',
 'mbl-timing-trapezoidal-metric-t10',
 'mbl-timing-trapezoidal-metric-t20',
 'mbl-timing-trapezoidal-metric-at5',
 'mbl-timing-trapezoidal-metric-at10',
 'mbl-timing-trapezoidal-metric-at20',
 'mbl-htd-3m',
 'mbl-htd-5m',
 'mbl-htd-8m',
 'mbl-htd-14m',
 'mbl-htd-20m',
 'mbl-std-s-s5m',
 'mbl-std-s-s8m',
 'mbl-std-s-s14m',
 'mbl-std-s-s2m',
 'mbl-std-s-s3m',
 'mbl-rpp-r-5m',
 'mbl-rpp-r-8m',
 'mbl-rpp-r-14m',
 'mbl-rpp-r-20m',
 'mbl-gt-g-2m-2gt-2mgt',
 'mbl-gt-g-3m-3gt-3mgt',
 'mbl-gt-g-5m-5gt-5mgt',
 'mbl-gt-g-8m-gt2-8m',
 'mbl-gt-g-14m-gt2-14m',
 'mbl-gt-g-check-2m',
 'mbl-gt-g-check-2m-b',
 'mbl-vbelt-groove-iso-z-spz',
 'mbl-vbelt-groove-iso-a-spa',
 'mbl-vbelt-groove-iso-b-spb',
 'mbl-vbelt-groove-iso-c-spc',
 'mbl-vbelt-groove-iso-d',
 'mbl-vbelt-groove-iso-e',
 'mbl-vbelt-section-z',
 'mbl-vbelt-section-a',
 'mbl-vbelt-section-b',
 'mbl-vbelt-section-c',
 'mbl-vbelt-section-d',
 'mbl-vbelt-section-e',
 'mbl-vbelt-section-spz',
 'mbl-vbelt-section-spa',
 'mbl-vbelt-section-spb',
 'mbl-vbelt-section-spc',
 'mbl-vbelt-rma-narrow-3v',
 'mbl-vbelt-rma-narrow-5v',
 'mbl-vbelt-rma-narrow-8v',
 'mbl-poly-v-ph',
 'mbl-poly-v-pj',
 'mbl-poly-v-pk',
 'mbl-poly-v-pl',
 'mbl-poly-v-pm',
 'mbl-flat-belt-iso-22-1991',
 'mbl-round-belt-row',
 'mbl-roller-chain-05b',
 'mbl-roller-chain-06b',
 'mbl-roller-chain-08a',
 'mbl-roller-chain-08b',
 'mbl-roller-chain-10a',
 'mbl-roller-chain-10b',
 'mbl-roller-chain-12a',
 'mbl-roller-chain-12b',
 'mbl-roller-chain-16a',
 'mbl-roller-chain-16b',
 'mbl-roller-chain-20a',
 'mbl-roller-chain-20b',
 'mbl-roller-chain-24a',
 'mbl-roller-chain-24b',
 'mbl-roller-chain-ansi-25',
 'mbl-roller-chain-ansi-35',
 'mbl-roller-chain-ansi-41',
 'mbl-roller-chain-ansi-40',
 'mbl-roller-chain-ansi-50',
 'mbl-roller-chain-ansi-60',
 'mbl-roller-chain-ansi-80',
 'mbl-sprocket-iso606-row',
 'mbl-parallel-key-din-6885',
 'mbl-flanged-bearing-idler-f623',
 'mbl-flanged-bearing-idler-f693',
 'mbl-flanged-bearing-idler-f695',
 'mbl-flanged-bearing-idler-f625',
 'mbl-flanged-bearing-idler-f624',
 'mbl-bushing-system-taper-lock-taper-bush',
 'mbl-generator-freecad-gears-workbench',
 'mbl-generator-nopscadlib',
 'mbl-generator-bd-warehouse',
 'mbl-generator-cq-warehouse',
 'mbl-generator-bosl2',
 'mbl-generator-droftarts-parametric-pulley',
 'mbl-generator-kekht-pulley-customizable']
#: rows merged in mbl-1b that were parse junk (NopSCADlib's `belts = [...]` list read as a belt); emptied the same way
OLD_NAMES += ['mbl-belt-strip-belts', 'mbl-trapezoidal-metric-t5x6']


TABLES = RESEARCH + vendored()
