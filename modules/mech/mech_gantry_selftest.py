"""
@module mech.mech_gantry_selftest
arc mgt: mechanical drive / guide / layout kinds and the gantry check. Hand numbers: GT2 20T pulley = 20 x 2 mm =
40 mm per motor rev; TR8x8 = 8 mm; SFU1610 = 10 mm.
"""
import json
import types

from mech.custom import mech_gantry as MG
from mech.mech_motion_seed import mech_seed_pairs
from mech.objects.mech_gantry._shared import (MECH_DRIVE_FUNCTIONS, SEED_MECH_DRIVE_KINDS, SEED_MECH_GANTRIES,
                                              SEED_MECH_GUIDE_KINDS, SEED_MECH_LAYOUT_KINDS)

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def _mgr(extra_gantries=()):
    pairs = {c: rows for c, _, rows in mech_seed_pairs()}
    m = types.SimpleNamespace()
    t = lambda rows: {r['name']: types.SimpleNamespace(**r) for r in rows}
    m.objectTables = {c: t(pairs[c]) for c in ('MechDriveKind', 'MechLinearGuideKind', 'MechGantryLayoutKind',
                                               'MechPartFamily')}
    m.objectTables['MechGantryDefinition'] = t(list(SEED_MECH_GANTRIES) + list(extra_gantries))
    return m


def _g(name, layout, axes):
    return dict(name=name, display_name=name, layout_ref=layout, axes_json=json.dumps(axes))


def main():
    every = [r['name'] for r in SEED_MECH_DRIVE_KINDS + SEED_MECH_GUIDE_KINDS + SEED_MECH_LAYOUT_KINDS +
             SEED_MECH_GANTRIES]
    check('every row name is mech-prefixed (Dustin 2026-12-08)', all(n.startswith('mech-') for n in every))
    check('every drive function is mech-prefixed', all(f.startswith('mech-') for f in MECH_DRIVE_FUNCTIONS))
    names = {r['name'] for r in SEED_MECH_DRIVE_KINDS}
    check('drives include planetary, cycloidal, belt, strain-wave, capstan, worm',
          {'mech-drive:' + k for k in ('planetary', 'cycloidal', 'belt-reduction', 'strain-wave', 'capstan',
                                       'worm')} <= names)
    check('linear drives include belt, lead screw, ball screw, rack and pinion',
          {'mech-drive:' + k for k in ('belt-linear', 'lead-screw', 'ball-screw', 'rack-pinion')} <= names)
    m = _mgr()
    fams = m.objectTables['MechPartFamily']
    for d in SEED_MECH_DRIVE_KINDS + SEED_MECH_GUIDE_KINDS:
        missing = [f for f in json.loads(d['part_family_refs_json']) if f not in fams]
        check('%s names only existing part families' % d['name'], not missing, missing)
    r = MG.gantry_check(m, 'mech-gantry:corexy-mgn9-gt2')
    check('CoreXY MGN9 / GT2 is consistent', r['verdict'] == 'consistent', r)
    check('GT2 20T belt axis: 40 mm per motor rev (hand)', all(a['mech_travel_per_motor_rev_mm'] == 40
                                                                for a in r['axes']))
    r = MG.gantry_check(m, 'mech-gantry:z-tr8-rod8')
    check('Z TR8x8 on 8 mm rods: consistent, 8 mm per rev', r['verdict'] == 'consistent' and
          r['axes'][0]['mech_travel_per_motor_rev_mm'] == 8, r)
    r = MG.gantry_check(m, 'mech-gantry:bridge-sfu1610-mgn15')
    check('bridge SFU1610 on MGN15: consistent, 10 mm per rev', r['verdict'] == 'consistent' and
          r['axes'][0]['mech_travel_per_motor_rev_mm'] == 10, r)
    r = MG.gantry_check(m, 'mech-gantry:drawer-guide-only')
    check('drawer: guide-only axis is stated, not an error', r['verdict'] == 'consistent' and
          any('mech-guide-only' in n for n in r['notes']), r)
    r = MG.gantry_check(m, 'mech-gantry:vwheel-belt')
    check('V-wheel gantry carries the missing V-wheel family as a gap', r['verdict'] == 'consistent with gaps' and
          any('V-wheel' in g for g in r['gaps']), r)
    bad = [
        _g('t-reducer', 'mech-layout:single-axis', [dict(axis='x', guide_ref='mech-guide:profile-rail',
             guide_family='rail-mgn', guide_size_key='9C', guide_count=1, drive_ref='mech-drive:planetary',
             drive_family='', drive_size_key='', travel_mm=200, motor_count=1)]),
        _g('t-corexy-screw', 'mech-layout:corexy', [dict(axis='x', guide_ref='mech-guide:profile-rail',
             guide_family='rail-mgn', guide_size_key='9C', guide_count=1, drive_ref='mech-drive:lead-screw',
             drive_family='leadscrew-tr8', drive_size_key='TR8x8', travel_mm=200, motor_count=1),
             dict(axis='y', guide_ref='mech-guide:profile-rail', guide_family='rail-mgn', guide_size_key='9C',
                  guide_count=2, drive_ref='mech-drive:belt-linear', drive_family='pulley-gt2',
                  drive_size_key='20T-b5', travel_mm=200, motor_count=1)]),
        _g('t-long', 'mech-layout:single-axis', [dict(axis='x', guide_ref='mech-guide:profile-rail',
             guide_family='rail-mgn', guide_size_key='9H', guide_count=1, drive_ref='mech-drive:belt-linear',
             drive_family='pulley-gt2', drive_size_key='20T-b5', travel_mm=990, motor_count=1)]),
        _g('t-size', 'mech-layout:single-axis', [dict(axis='z', guide_ref='mech-guide:round-rod-bushing',
             guide_family='rod', guide_size_key='9', guide_count=2, drive_ref='mech-drive:ball-screw',
             drive_family='ballscrew-sfu', drive_size_key='SFU1605', travel_mm=200, motor_count=1)]),
    ]
    m = _mgr(bad)
    r = MG.gantry_check(m, 't-reducer')
    check('a planetary reducer as an axis drive is refused', r['verdict'] == 'refused' and
          any('speed reducer' in e for e in r['errors']), r)
    r = MG.gantry_check(m, 't-corexy-screw')
    check('CoreXY with a lead screw on X is refused', any('allows only' in e for e in r['errors']), r)
    r = MG.gantry_check(m, 't-long')
    check('990 mm travel + 39.9 mm MGN9H carriage exceeds the 1000 mm rail limit',
          any('exceeds' in e for e in r['errors']), r)
    r = MG.gantry_check(m, 't-size')
    check('an uncatalogued size (rod 9, SFU1605) is refused with the sizes held',
          sum('has no size' in e for e in r['errors']) == 2, r)
    check('an unknown gantry is refused', not MG.gantry_check(m, 'nope')['ok'])
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
