"""
@module mech.mech_network_selftest
arc mns: mechanical networks from the drivetrains, their state space, and the level-by-level top-down drawings.
Hand numbers:
  lift direct (rigid belt): 1 coordinate (the rotor); M = J + m (s / 2 pi)^2 with J = 82 g cm2 = 8.2e-6 kg m2,
      m = 5 kg, s = 0.040 m  ->  M = 8.2e-6 + 5 x 4.053e-5 = 2.109e-4 kg m2; no resonance (belt stiffness unknown)
  Z TR8x8: k = E pi d3^2 / 4 / L, E 200 GPa, d3 = 8 - (2 + 0.5) = 5.5 mm, L 0.25 m -> 1.901e7 N/m;
      rotor reflected 51.2e-7 x (2 pi / 0.008)^2 = 3.158 kg, bed 3 kg:
      f = sqrt(k (1/3.158 + 1/3)) / 2 pi = 559 Hz
  bridge: two screws (k each, nominal d 16, L 0.6 m: 6.70e7 N/m), rotors 18.95 kg each reflected, beam 15 kg:
      racking (rotors opposite, beam still) f = sqrt(k / 18.95) / 2 pi = 299 Hz;
      in phase: f = sqrt(k (1/18.95 + 2/15)) / 2 pi = 562 Hz; one rigid-body mode
  CoreXY: two rotor coordinates, rigid belts -> 2 rigid-body modes; the coupler makes M non-diagonal only through the
      toolhead mass: M_ab = m (g/2)^2 (x) - m (g/2)^2 (y) = 0, M_aa = J + m g^2 / 2
"""
import json
import math
import types

from mech.custom import mech_network as MN
from mech.mech_motion_seed import mech_seed_pairs
from mech.objects.mech_network._shared import SEED_MECH_NETWORK_ELEMENT_KINDS

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def near(a, b, tol=0.005):
    return a is not None and abs(a - b) <= tol * max(abs(b), 1e-12)


def _mgr():
    import motors.motor_catalog_data as mc
    motors = next(v for v in vars(mc).values() if isinstance(v, list) and v and isinstance(v[0], dict)
                  and 'torque_speed_json' in v[0])
    pairs = {c: rows for c, _, rows in mech_seed_pairs()}
    t = lambda rows: {r['name']: types.SimpleNamespace(**r) for r in rows}
    m = types.SimpleNamespace(objectTables={c: t(pairs[c]) for c in (
        'MechDriveKind', 'MechLinearGuideKind', 'MechGantryLayoutKind', 'MechPartFamily', 'MechGantryDefinition',
        'MechAxisDriveTrain', 'MechMaterialOption', 'MechNetworkElementKind', 'MechNetworkPartGroup',
        'MechSchematicViewKind')})
    m.objectTables['MotorCatalogEntry'] = t(motors)
    return m


def main():
    check('every element kind is mech-prefixed and has a bond role',
          all(k['name'].startswith('mech-el:') and k['bond_role'] for k in SEED_MECH_NETWORK_ELEMENT_KINDS))
    m = _mgr()
    built = {}
    for name in m.objectTables['MechAxisDriveTrain']:
        built[name] = MN.network_from_drivetrain(m, name, write='no')
    check('a network for every drivetrain', all(b['ok'] for b in built.values()),
          {k: v.get('error') for k, v in built.items() if not v['ok']})
    d = built['mech-train:lift-direct']['state_space']
    check('lift direct: one coordinate, M = J + m (s/2pi)^2 = 2.109e-4 (hand)',
          d['dof'] == 1 and near(d['M'][0][0], 8.2e-6 + 5 * (0.04 / (2 * math.pi)) ** 2), d['M'])
    check('lift direct: rigid belt -> no resonance, said so', not d['natural_frequencies_hz'] and
          any('rigid' in n for n in d['notes']), d['notes'])
    p = built['mech-train:lift-planetary16']['state_space']
    check('lift through 16:1: the carriage reflects to the rotor as m (s / 2 pi 16)^2',
          near(p['M'][0][0], 8.2e-6 + 5 * (0.04 / (2 * math.pi * 16)) ** 2), p['M'])
    z = built['mech-train:z-tr8-4118m']['state_space']
    k = 200e9 * math.pi * 0.0055 ** 2 / 4 / 0.25
    mr = 51.2e-7 * (2 * math.pi / 0.008) ** 2
    check('Z TR8x8: 2 coordinates, one rigid mode, screw mode 559 Hz (hand)',
          z['dof'] == 2 and z['rigid_body_modes'] == 1 and
          near(z['natural_frequencies_hz'][0], math.sqrt(k * (1 / mr + 1 / 3.0)) / (2 * math.pi), 0.002),
          z['natural_frequencies_hz'])
    b = built['mech-train:bridge-y-st5918']['state_space']
    kb = 200e9 * math.pi * 0.016 ** 2 / 4 / 0.6
    mb = 480e-7 * (2 * math.pi / 0.010) ** 2
    check('bridge: racking mode sqrt(k / m_rotor) = 299 Hz (hand)',
          near(b['natural_frequencies_hz'][0], math.sqrt(kb / mb) / (2 * math.pi), 0.002), b['natural_frequencies_hz'])
    check('bridge: in-phase mode 562 Hz (hand)',
          near(b['natural_frequencies_hz'][1], math.sqrt(kb * (1 / mb + 2 / 15.0)) / (2 * math.pi), 0.002),
          b['natural_frequencies_hz'])
    c = built['mech-train:corexy-x-ms17hd6']['state_space']
    gg = 0.04 / (2 * math.pi)
    check('CoreXY: 2 rotor coordinates, 2 rigid modes',
          c['dof'] == 2 and c['rigid_body_modes'] == 2 and not c['natural_frequencies_hz'], c['dof'])
    check('CoreXY: x and y masses cancel off-diagonal (M_ab = 0), M_aa = J + m g^2 / 2',
          abs(c['M'][0][1]) < 1e-15 and near(c['M'][0][0], 82e-7 + 1.0 * gg * gg / 2), c['M'])
    check('CoreXY: x = (a + b)/2 node map', near(c['node_maps']['mech-net:corexy-x-ms17hd6/n:toolhead-x'][
        'mech-net:corexy-x-ms17hd6/n:motor-a:rotor'], gg / 2), c['node_maps'])
    check('A is 2n x 2n and B has one column per motor', len(c['A']) == 4 and len(c['B'][0]) == 2)
    # drawings: per level x behaviour view
    from mech.objects.mech_network._shared import MECH_SCHEMATIC_VIEW_KINDS
    nv = len(MECH_SCHEMATIC_VIEW_KINDS)
    v = built['mech-train:lift-planetary16']
    check('two reference levels x %d behaviour views -> %d drawings' % (nv, 2 * nv), len(v['views']) == 2 * nv,
          len(v['views']))
    svgs = v['svgs']
    sv = lambda net, level, kind: built[net]['svgs']['mech-schematic:%s:%s:%s' % (
        net.split(':', 1)[1], level, kind)]
    drive = sv('mech-train:lift-planetary16', 'drive', 'structure')
    car = sv('mech-train:lift-planetary16', 'carriage', 'structure')
    check('every drawing says it is seen from above', all('seen from above' in s for s in svgs.values()))
    check('the vertical belt crosses levels: an off-level connector with its z-angle (+90) on the drive level',
          '<polygon' in drive and '&#8736;z +90&#176;' in drive)
    check('the vertical carriage axis is drawn end-on (dot in circle) with its angle on the carriage level',
          'moves along &#8736;z +90&#176;' in car)
    check('the planetary symbol is drawn and in the legend', 'planetary reducer' in drive)
    zd = sv('mech-train:z-tr8-4118m', 'drive', 'structure')
    check('Z: the vertical motor shaft is end-on and labelled (turns about z +90)', 'turns about &#8736;z +90&#176;' in zd)
    check('CoreXY: the coupler symbol appears on the belt level',
          'CoreXY coupler' in sv('mech-train:corexy-x-ms17hd6', 'belts', 'structure'))
    check('bridge: the screws climb to the beam level - labelled as out of plane',
          any('&#8736;z +' in s and '<polygon' in s for s in built['mech-train:bridge-y-st5918']['svgs'].values()))
    check('every drawing is one SVG document', all(s.startswith('<svg') and s.endswith('</svg>') for s in svgs.values()))
    # part filter: element groups carry their classes, the SVG's own style dims the rest
    check('part filter: a planetary is classed k-planetary p-reducers p-transmission',
          'class="mel k-planetary p-reducers p-transmission"' in drive)
    check('part filter: the style dims everything outside the focused group',
          '[data-focus="mech-part:reducers"] .mel:not(.p-reducers){opacity:.12}' in drive and
          '[data-focus="mech-el:planetary"] .mel:not(.k-planetary){opacity:.12}' in drive)
    # behaviour views (hand numbers)
    mo = sv('mech-train:lift-planetary16', 'carriage', 'motion')
    check('motion: carriage 2.5 mm per motor rev through 16:1 on 40 mm/rev (hand)', '2.5 mm per motor rev' in mo)
    ffd = sv('mech-train:lift-direct', 'carriage', 'force-flow')
    check('force flow, direct: carriage carries 0.473 x 2 pi / 0.04 x 0.95 = 70.6 N (hand)', 'carries 70.6 N' in ffd, ffd[-3000:])
    ffp = sv('mech-train:lift-planetary16', 'carriage', 'force-flow')
    check('force flow, planetary: 70.6 x 16 x 0.78 = 881 N (hand)', 'carries 881 N' in ffp)
    ffc = sv('mech-train:corexy-x-ms17hd6', 'belts', 'force-flow')
    check('force flow, CoreXY: toolhead X carries both belts, 2 x 70.6 = 141 N (hand)', 'carries 141 N' in ffc)
    iv = sv('mech-train:lift-planetary16', 'drive', 'inertia')
    pct = 100 * 8.2e-6 / (8.2e-6 + 5 * (0.04 / (2 * math.pi * 16)) ** 2)
    check('inertia: through 16:1 the rotor is %.0f %% of what the motor sees (hand)' % pct,
          '= %.0f %%' % pct in iv, pct)
    mdz = sv('mech-train:z-tr8-4118m', 'carriage', 'modes')
    check('modes: Z shows 559 Hz and the screw stiffness', '559 Hz' in mdz and 'k 1.9e+07 N/m' in mdz)
    mdl = sv('mech-train:lift-direct', 'carriage', 'modes')
    check('modes: the belt lift says no resonance, stiffness undetermined', 'no resonance' in mdl and
          'k undetermined' in mdl)
    ll = sv('mech-train:lift-planetary16', 'drive', 'losses-loads')
    check('losses: chain efficiency 0.78 x 0.95 = 0.741 (hand)', '0.741' in ll)
    bv = sv('mech-train:lift-direct', 'carriage', 'basis')
    check('basis: undetermined friction drawn red, legend present', '#c62828' in bv and 'red undetermined' in bv)
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
