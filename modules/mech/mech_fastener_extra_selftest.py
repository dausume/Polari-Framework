"""
@module mech.mech_fastener_extra_selftest

The Milo's extra fasteners: every number taken from a table is the table's, nothing outside a table carries the standard's name, every reference leads somewhere.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/mech/mech_fastener_extra_selftest.py
"""
import hashlib
import inspect
import json
import os
import sys

from mech import mech_catalog_seed as K, mech_fastener_extra_seed as S
from mech.custom import catalog_import as C
from mech.mech_catalog_basis import DimensionSource, MechFeature, MechPartFamily, MechPartVariant

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


U = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'upstream', 'fasteners-wb-fddd07a', 'FsData')
src, fam, var, feat = S.rows()
V, F = {v['name']: v for v in var}, {f['name']: f for f in fam}
J = json.loads
for kind, rows, seeds in ((DimensionSource, src, K.SEED_DIMENSION_SOURCES), (MechPartFamily, fam, K.SEED_PART_FAMILIES), (MechPartVariant, var, K.SEED_PART_VARIANTS), (MechFeature, feat, K.SEED_FEATURES)):
    names = [r['name'] for r in rows]
    check('%s: rows fit the class, their names are new and single' % kind.__name__, all(set(r) <= set(inspect.signature(kind.__init__).parameters) for r in rows) and len(set(names)) == len(names) and not set(names) & {r['name'] for r in seeds}, names)
have = {s['name'] for s in src} | {s['name'] for s in K.SEED_DIMENSION_SOURCES}
check('every family names a source that is held, every variant a family, every feature a variant', all(f['dimension_source_ref'] in have for f in fam) and all(v['family_ref'] in F or v['family_ref'] in {f['name'] for f in K.SEED_PART_FAMILIES} for v in var) and all(x['variant_ref'] in V for x in feat)
      and {n for v in var for n in J(v['interfaces_json'])} == {x['name'] for x in feat})
_held = J(next(f for f in K.SEED_PART_FAMILIES if f['name'] == 'iso4762')['dimension_table_json'])
check('the M10x40 of Bill is the table\'s row M10, the M6x120 its row M6 but without the standard\'s name', all(J(V['iso4762-M10x40']['dims_json'])[k] == v for k, v in _held['M10'].items()) and all(J(V['cap-screw-long-M6x120']['dims_json'])[k] == v for k, v in _held['M6'].items()) and F['cap-screw-long']['standard'] == '')
tab = lambda f: C.parse_fs_csv(os.path.join(U, f))  # noqa: E731
pins, sh = tab('iso2338def.csv'), tab('iso7379def.csv')
d = {k.replace(' mm', ''): r for k, r in C._table_by_size(pins['ISO2338def']).items()}
reach = {k.replace(' mm', ''): r for k, r in C._range_table(pins['ISO2338range']).items()}
series = {r[0] for r in pins['ISO2338length']['rows']}
check('pins: diameter and chamfer are the table\'s, and so are the ranges', all((d[k]['d'], d[k]['c']) == (q['d'], q['c']) and reach[k] == S.PIN_RANGE[k] for k, q in S.PINS.items()))
check('a pin is called ISO 2338 only where the series has its length', all((str(J(v['dims_json'])['L']) in series) == (v['family_ref'] == 'iso2338') for v in var if v['family_ref'] in ('iso2338', 'pin-shop-length')))
row = C._table_by_size(sh['ISO7379def'])['M5']
check('shoulder screw: head, hexagon, shoulder across are row M5; its shoulder and thread are not the table\'s, and it says so', all(row[k] == S.SHOULDER[k] for k in ('P', 'd1', 'd3', 'l3', 'SW')) and S.SHOULDER['l1'] < C._range_table(sh['ISO7379range'])['M5'][0]
      and S.SHOULDER['l2'] != row['l2'] and F['shoulder-screw-short']['standard'] == '')
rng = {'cap-screw-long': C._range_table(tab('iso4762def.csv')['ISO4762range']), 'csk-screw-short': C._range_table(tab('iso10642def.csv')['ISO10642range'])}
check('the long and the short screws do lie outside the standard\'s range, and claim no standard', all(not rng[v['family_ref']][v['size_key']][0] <= v['length_mm'] <= rng[v['family_ref']][v['size_key']][1] and F[v['family_ref']]['standard'] == '' and 'no standard claimed' in v['notes'] for v in var if v['family_ref'] in rng))
check('only ISO 2338 is claimed', [f['name'] for f in fam if f['standard']] == ['iso2338'])
check('a thread ends at the screw\'s tip', all(abs(-J(x['origin_json'])[2] + x['extent_mm'] - V[x['variant_ref']]['length_mm']) < 1e-9 for x in feat if x['kind'] == 'thread' and x['variant_ref'].startswith(('cap-screw', 'csk'))))
check('copied tables are the ones the source rows name', all(hashlib.sha256(open(os.path.join(U, os.path.basename(s['path'])), 'rb').read()).hexdigest() == s['sha256'] for s in src if s['path']))
check('what nobody states is -1, not a guess', J(V['disc-spring-20x10.2x0.6']['dims_json'])['l0'] == -1 and S.OWED)
from mech.mech_motion_seed import mech_seed_pairs as pairs  # noqa: E402
got = {c: {r['name'] for r in rows} for c, _, rows in pairs() if c in ('MechPartFamily', 'MechPartVariant', 'MechFeature', 'DimensionSource')}
check('they ride the catalogue\'s own seed entries', set(V) <= got['MechPartVariant'] and set(F) <= got['MechPartFamily'])
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
