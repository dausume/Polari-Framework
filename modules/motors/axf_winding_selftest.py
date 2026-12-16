"""
Selftest (review 2026-12-15): the star-of-slots winding of motors.custom.axial_flux - a coreless axial-flux design given
only `coils` (no coil_sets) gets a balanced three-phase winding, phases 120 electrical degrees apart, for the common
fractional-slot combinations. Before the fix, round-half-even on the 30-degree belt edges and a first-coil sign
reference refused 10/12, 8/9 and 20/12 as unbalanced or 60 degrees apart.

Run from polari-framework/:   PYTHONPATH=.:modules python3 modules/motors/axf_winding_selftest.py
"""
import math
import sys

from motors.custom.axial_flux import STAR_OF_SLOTS, STAR_PHASE_AXIS_DEG, coil_layout, phase_sums

RES = []


def check(label, cond, extra=''):
    RES.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', label, ('  ' + str(extra)) if extra and not cond else ''))


def winding(magnets, coils):
    p = magnets // 2
    lay, how = coil_layout({'coils': coils}, p)
    sums = phase_sums(lay, p, STAR_PHASE_AXIS_DEG if how == STAR_OF_SLOTS else None)
    angs = sorted(math.degrees(math.atan2(s['phasor'].imag, s['phasor'].real)) % 360 for s in sums.values())
    seps = [round((b - a) % 360, 1) for a, b in zip(angs, angs[1:] + angs[:1])]
    return {k: v['count'] for k, v in sums.items()}, {k: v['winding_factor'] for k, v in sums.items()}, seps


# the expected distribution factor, derived: kd = sin(q a / 2) / (q sin(a / 2)) for the q coils of one phase belt a
# electrical degrees apart - 10/12 and 14/12: q 2, a 30 -> 0.9659; 8/9: q 3, a 20 -> 0.9598; the rest in phase -> 1
for mags, coils, kd in ((12, 9, 1.0), (10, 12, 0.9659), (8, 9, 0.9598), (20, 12, 1.0), (14, 12, 0.9659), (16, 12, 1.0)):
    counts, kw, seps = winding(mags, coils)
    check('%d magnets / %d coils: %d coils per phase, phases 120 apart, distribution factor %g'
          % (mags, coils, coils // 3, kd),
          set(counts.values()) == {coils // 3} and len(counts) == 3 and seps == [120.0, 120.0, 120.0]
          and all(abs(v - kd) < 1e-3 for v in kw.values()), (counts, kw, seps))

stated, how = coil_layout({'coil_sets': [{'count': 3, 'phase': 'A', 'start_deg': 0},
                                         {'count': 3, 'phase': 'B', 'start_deg': 40},
                                         {'count': 3, 'phase': 'C', 'start_deg': 80}]}, 6)
check('stated coil sets keep their own phases (first-coil reference)', how != STAR_OF_SLOTS and len(stated) == 9)

print('\n%d/%d checks passed' % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
