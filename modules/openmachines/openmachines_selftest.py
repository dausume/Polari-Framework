"""
@module openmachines.openmachines_selftest

ose-1 checks on the REAL seed rows (no fixtures):
  1. Every row's keys are parameters of mech's class (resolved by name), and the vocabularies are mech's own
     (OPERATION_KINDS, LIMIT_GROUPS, LIMIT_KINDS, BASES).
  2. Every capability names its source page, the date read and a licence that passes the source licence rule
     (CC BY-SA 4.0 or CC BY 4.0 here). No NC or ND licence appears.
  3. Every cited limit has a source with the URL and the date read. Every limit names a seeded capability. Names
     are unique.
  4. The research-stage machines whose pages state no numbers have NO limits (named gaps, never zeros).
  5. The Aluminum Extractor carries the D-ose-3 warning in its label and notes, and on each of its limits. It names
     hydrogen fluoride and the ATSDR and EPA sources, and has no emission or tolerance limit.
  6. The BioBeast press force by hand: pi x 2.5^2 = 19.6350 in2; x 3000 psi = 58,904.9 lbf;
     x 4.4482216 N/lbf = 262,022 N = 262.0 kN (26.72 tf at 9.80665 kN/tf). Basis `derived`.
  7. No D3D bed is seeded as build_x / build_y (a bed is not an envelope).
  8. The module imports nothing from mech at import time.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m openmachines.openmachines_selftest
"""
import inspect
import math
import sys

FAILS = []


def check(label, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', label, ('  -- ' + str(detail)) if (detail and not ok) else ''))
    if not ok:
        FAILS.append(label)


from openmachines import openmachines_seed as S  # noqa: E402

check('8. importing the seed imported nothing from mech', not any(k.split('.')[0] == 'mech' for k in sys.modules))

from mech.objects.manufacturing import _shared as M  # noqa: E402

caps, lims = S.SEED_OPEN_CAPABILITIES, S.SEED_OPEN_LIMITS
cap_names = [c['name'] for c in caps]
lim_names = [l['name'] for l in lims]

# 1. class signatures and vocabularies
pairs = {n: (cls, rows) for n, cls, rows in S.OPENMACHINES_SEED_PAIRS}
for cname, (cls, rows) in pairs.items():
    params = set(inspect.signature(cls.resolve().__init__).parameters) - {'self', 'manager'}
    bad = [sorted(set(r) - params) for r in rows if set(r) - params]
    check('1. %s rows use only %s parameters (%d rows)' % (cname, cname, len(rows)), not bad, bad[:3])
check('1. operation kinds are mech\'s', all(c['operation_kind'] in M.OPERATION_KINDS for c in caps),
      [c['operation_kind'] for c in caps if c['operation_kind'] not in M.OPERATION_KINDS])
check('1. limit groups / kinds / bases are mech\'s',
      all(l['group'] in M.LIMIT_GROUPS and l['kind'] in M.LIMIT_KINDS and l['basis'] in M.BASES for l in lims),
      [l['name'] for l in lims if not (l['group'] in M.LIMIT_GROUPS and l['kind'] in M.LIMIT_KINDS
                                       and l['basis'] in M.BASES)])

# 2. sources and licences
check('2. every capability names a source URL and the date read',
      all('https://' in c['notes'] and S.READ in c['notes'] for c in caps))
check('2. every capability states a passing licence (CC BY-SA 4.0 / CC BY 4.0)',
      all(('CC BY-SA 4.0' in c['notes']) or ('CC BY 4.0' in c['notes']) for c in caps))
check('2. no NC / ND licence anywhere', not any(('-NC' in c['notes'] or '-ND' in c['notes'] or 'BY-NC' in c['notes'])
                                                for c in caps))

# 3. limits
check('3. capability and limit names unique', len(set(cap_names)) == len(cap_names)
      and len(set(lim_names)) == len(lim_names))
check('3. every limit names a seeded capability', all(l['capability_ref'] in cap_names for l in lims),
      [l['name'] for l in lims if l['capability_ref'] not in cap_names])
cited = [l for l in lims if l['basis'] == 'cited']
check('3. every cited limit has URL + date read, and is not prior (%d)' % len(cited),
      all(l['source'].startswith('https://') and ('(read %s)' % S.READ) in l['source'] and not l['is_prior']
          for l in cited))
check('3. range limits have low < high', all(l['low'] < l['high'] for l in lims if l['kind'] == 'range'))
check('3. no knob (uncited) limits seeded', not [l for l in lims if l['basis'] == 'knob'])

# 4. named gaps
with_lims = {l['capability_ref'] for l in lims}
check('4. research machines with no stated numbers have no limits (%s)' % ', '.join(S.NO_LIMIT_CAPABILITIES),
      not (set(S.NO_LIMIT_CAPABILITIES) & with_lims))
check('4. every other capability has at least one limit',
      set(cap_names) - set(S.NO_LIMIT_CAPABILITIES) <= with_lims, set(cap_names) - set(S.NO_LIMIT_CAPABILITIES) - with_lims)

# 5. Aluminum Extractor warning (D-ose-3)
alx = [c for c in caps if c['name'] == S.ALX][0]
alx_lims = [l for l in lims if l['capability_ref'] == S.ALX]
check('5. extractor label flags the warning', 'WARNING' in alx['label'] and 'closure' in alx['label'])
check('5. extractor notes carry the D-ose-3 warning and the failed-closure statement',
      S.ALX_WARNING in alx['notes'] and 'does not meet closure' in alx['notes'])
check('5. extractor names hydrogen fluoride, PFCs, and the ATSDR + EPA sources',
      all(s in alx['notes'] for s in ('hydrogen fluoride', 'CF4', S.SRC_ATSDR_F, S.SRC_EPA_GWP)))
check('5. every extractor limit carries the warning', alx_lims and all(S.ALX_WARNING in l['notes'] for l in alx_lims))
check('5. no emission / tolerance limit on the extractor',
      not [l for l in alx_lims if l['group'] == 'tolerance' or 'emission' in l['key']])

# 6. BioBeast force by hand
f = [l for l in lims if l['name'] == '%s:force-torque:press_force' % S.BIOBEAST][0]
hand_kn = 19.6350 * 3000.0 * 4.4482216 / 1000.0
check('6. BioBeast press force %.1f kN = hand %.1f kN' % (f['value'], hand_kn), abs(f['value'] - hand_kn) < 0.1)
check('6. ... = 26.7 tf', abs(f['value'] / 9.80665 - 26.72) < 0.01, f['value'] / 9.80665)
check('6. ... basis derived, not cited', f['basis'] == 'derived' and not f['is_prior'])
check('6. at 5 MPa it presses ~0.052 m2 (~229 mm square)',
      abs(f['value'] * 1000.0 / 5e6 - 0.0524) < 0.001 and abs(math.sqrt(f['value'] * 1000.0 / 5e6) - 0.229) < 0.001)

# 7. beds are not envelopes
check('7. no build_x / build_y / build_z seeded (beds are bed_x / bed_y)',
      not [l for l in lims if l['key'].startswith('build_')])

print('\n%d capabilities, %d limits (%d cited, %d derived)' % (len(caps), len(lims), len(cited),
                                                             len([l for l in lims if l['basis'] == 'derived'])))
print('RESULT: %s' % ('ALL PASS' if not FAILS else 'FAIL (%d): %s' % (len(FAILS), FAILS)))
sys.exit(1 if FAILS else 0)
