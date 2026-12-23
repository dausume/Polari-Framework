"""Selftest for openmachines_press_tiers: tier rows are cited or named gaps, and the seeded presses match honestly."""
import sys

from openmachines import openmachines_press_tiers as pt
from openmachines import openmachines_seed as s

checks = []


def check(name, ok, detail=''):
    checks.append((name, bool(ok)))
    print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, (' -- ' + str(detail)) if detail and not ok else ''))


NAMES = ['press-tier:p0-cold-uniaxial-die', 'press-tier:p1-field-aligning-die', 'press-tier:p2-low-temp-hot-press',
         'press-tier:p3-graphite-die-hot-press', 'press-tier:p4-pulsed-current-sps', 'ose:kiln']
check('six tiers under the agreed names', [t['name'] for t in pt.TIERS] == NAMES)

bad = [(t['name'], r['key']) for t in pt.TIERS for r in t['requires']
       if (r['held'] and r['kind'] != 'none' and not r['source']) or (not r['held'] and not r['why'])]
check('every held requirement has a source; every unheld one says why', not bad, bad)
check('an unheld requirement carries no number',
      all(r['low'] is None and r['high'] is None for t in pt.TIERS for r in t['requires'] if not r['held']))

T = {t['name']: t for t in pt.TIERS}
p2 = {r['key']: r for r in T[NAMES[2]]['requires']}
check('Fe16N2 window: 498-598 K held as 225-325 C, 40-80 MPa, 3-8 min',
      (p2['temperature']['low'], p2['temperature']['high'], p2['pressure']['low'], p2['pressure']['high'],
       p2['hold']['low'], p2['hold']['high']) == (225.0, 325.0, 40.0, 80.0, 3.0, 8.0))
check('498 K and 598 K round to the held 225 / 325 C', round(498 - 273.15) == 225 and round(598 - 273.15) == 325)
k = {r['key']: r for r in T['ose:kiln']['requires']}
check('kiln range is the review\'s general 1100-1350 C', (k['temperature']['low'], k['temperature']['high']) ==
      (1100.0, 1350.0) and '1100 C and 1350 C' in k['temperature']['source'])

check('die area: 35.58 kN at 60 MPa = 5.93 cm2 (econ\'s 5.9)', abs(pt.die_area_cm2(35.58, 60.0) - 5.93) < 0.005)
check('die area: 8 t (7258 kg) at 60 MPa = 11.86 cm2 (econ\'s 11.9)',
      abs(pt.die_area_cm2(7258 * pt.G0 / 1e3, 60.0) - 11.86) < 0.01)

lim = {l['name']: l for l in pt.REFERENCE_LIMITS}
fp = pt.FAST + ':force-torque:press_force'
check('FAST press force is derived from 3628 kg and agrees with the stated 0.38 MPa over 929 cm2',
      lim[fp]['basis'] == 'derived' and abs(lim[fp]['value'] / 1e3 / 0.0929 - 0.383) < 0.001)
check('FAST press holds no invented low temperature (only the stated 350 C top)',
      pt.FAST + ':scale:max_platen_temperature' in lim and not any('min' in n or n.endswith(':platen_temperature')
                                                                   for n in lim))
check('every reference figure is cited with a read date, or derived from one',
      all('(read 2026-12-22)' in l['source'] and l['basis'] in ('cited', 'derived') for l in pt.REFERENCE_LIMITS))
check('the FAST press stays an outside reference: no seeded capability of that name',
      not [c for c in s.SEED_OPEN_CAPABILITIES + s.SEED_OSE4_CAPABILITIES if 'fast' in c['name']])

fig = pt.machine_figures([l for l in s.SEED_OPEN_LIMITS + s.SEED_OSE4_LIMITS
                          if l['capability_ref'] == 'ose-liberator-beta-v1.0'])
check('23 short tons -> 204.6 kN', abs(fig['force_kn'][0] - 23 * 0.90718474 * pt.G0) < 1e-9
      and abs(fig['force_kn'][0] - 204.6) < 0.05)
fig = pt.machine_figures([l for l in s.SEED_OSE4_LIMITS if l['capability_ref'] == 'ose-ceb-press-1'])
check('an unqualified "ton" is not converted', 'force_kn' not in fig and fig['unconverted'], fig)

cov = {c['tier']: c for c in pt.from_seed()}
m2 = {m['capability']: m for m in cov[NAMES[2]]['machines']}
fc = m2[pt.FAST]['checks']
check('P2: FAST press meets temperature, pressure (die area) and heating',
      [fc[x]['status'] for x in ('temperature', 'pressure', 'heating')] == ['met'] * 3
      and abs(fc['pressure']['die_area_cm2'][0] - 8.89) < 0.01)
check('P2: atmosphere is unknown for the FAST press, never a pass', fc['atmosphere']['status'] == 'unknown')
check('P2: the FAST press is marked as a reference machine', m2[pt.FAST]['reference']
      and not m2['ose-liberator-beta-v1.0']['reference'])
check('no tier is met by the seeded open machines (an honest gap)', all(c['verdict'] == 'gap' for c in cov.values()))
m4 = {m['capability']: m for m in cov[NAMES[4]]['machines']}
check('P4: heated platens are not joule heating through the die',
      m4[pt.FAST]['checks']['heating']['status'] == 'unmet')
check('P0/P1 name the green-compact pressure gap; P1 names the field strength gap',
      any(g.startswith('pressure:') for g in cov[NAMES[0]]['gaps'])
      and any(g.startswith('field_strength:') for g in cov[NAMES[1]]['gaps']))
check('kiln: no press is a kiln candidate; the missing machine is a named gap',
      not cov['ose:kiln']['machines'] and any(g.startswith('machine:') for g in cov['ose:kiln']['gaps']))
m10 = {m['capability']: m for m in cov[NAMES[2]]['machines']}
check('Precious Plastic 10 kPa is below 40 MPa (unmet, not unknown)',
      m10['pp-sheetpress-pro']['checks']['pressure']['status'] == 'unmet')

n = sum(ok for _, ok in checks)
print('%d/%d checks passed' % (n, len(checks)))
sys.exit(0 if n == len(checks) else 1)
