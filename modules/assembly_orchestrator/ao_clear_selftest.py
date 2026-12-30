"""Selftest of assembly_orchestrator.custom.ao_clear: which steps of a plan could bring two arms closer than a stated
clearance, from what the plan itself orders. Two made-up planar arms (two links of 0.4 m, bases 1 m apart, the right
one the left one's mirror image), each three spheres of 0.05 m (elbow, half-way along the forearm, tool). Every
number is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_clear_selftest
"""
import math
import sys

from assembly_orchestrator.custom import ao_clear as CL

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


L, R = 0.4, 0.05


def arm(base_x, side):
    def spheres(pose):
        a, b = pose['a'], pose['b']
        ex, ey = L * math.cos(a), L * math.sin(a)
        tx, ty = ex + L * math.cos(a + b), ey + L * math.sin(a + b)
        return [((base_x + side * x, y, 0.0), R) for x, y in ((ex, ey), ((ex + tx) / 2, (ey + ty) / 2), (tx, ty))]
    return spheres


REACH = dict(left=arm(0.0, 1), right=arm(1.0, -1))
HOME, UP = dict(a=2.0, b=0.0), dict(a=1.6, b=0.3)
MID = dict(a=1.318, b=-1.287)                        # the tool at (0.5, 0.4) of its own side: the same spot for both arms
START = dict(left=HOME, right=HOME)
mv = lambda dev, name, pose, after=(), **k: dict(name='%s: %s' % (dev, name), device=dev, kind='move_to', goal=dict(pose=pose, seconds=2.0, profile='smooth'),
                                                 after=['%s: %s' % (dev, a) if ':' not in a else a for a in after], **k)
both_in = [mv('left', 'in', MID), mv('left', 'out', HOME, ['in']), mv('right', 'in', MID), mv('right', 'out', HOME, ['in'])]
go = lambda steps, clearance=0.05, samples=10, start=START, reach=REACH: CL.may_meet(steps, reach, start, clearance, samples)
A = go(both_in)
pairs = lambda r: sorted((x['a'][1] + ' ' + x['a'][2], x['b'][1] + ' ' + x['b'][2]) for x in r['may_meet'])
tool = REACH['left'](MID)[-1][0]
check('two arms whose plans both go to the same spot (each tool at (%.2f, %.2f) m) and back, with nothing in the plan ordering one '
      'arm against the other: %d pairs of steps could meet, the worst with the spheres %.3f m INTO each other (0.05 m asked '
      'between them). No time is trusted: what the plan does not order is taken as possibly at the same time. An arm that STANDS '
      'at the spot between its two moves counts like a move (%s)'
      % (tool[0], tool[1], len(A['may_meet']), -min(x['gap_m'] for x in A['may_meet']),
         'left standing after "in" against right moving in' if ('left: in standing', 'right: in moving') in pairs(A) else 'not found'),
      not A['ok'] and min(x['gap_m'] for x in A['may_meet']) < -0.09 and ('left: in moving', 'right: in moving') in pairs(A)
      and ('left: in standing', 'right: in moving') in pairs(A) and ('left: in standing', 'right: in standing') in pairs(A)
      and not any('(at the start)' in p[0] and '(at the start)' in p[1] for p in pairs(A)), (pairs(A), A['may_meet'][:2]))
ordered = [both_in[0], both_in[1], dict(both_in[2], after=['left: out']), both_in[3]]
placed = [dict(both_in[0], takes=['middle']), dict(both_in[1], frees=['middle']), dict(both_in[2], takes=['middle']), dict(both_in[3], frees=['middle'])]
half = [dict(both_in[0], takes=['middle']), dict(both_in[1], frees=['middle']), both_in[2], both_in[3]]
B, P, H = go(ordered), go(placed), go(half)
check('the cures: the right arm\'s move in put AFTER the left arm\'s move out: nothing can meet; or both arms TAKE the shared place '
      '"middle" with their move in and free it with their move out (ao_plan holds the second arm back): nothing can meet. If '
      'only one arm takes it, the place orders nothing and the %d pairs are found again'
      % len(H['may_meet']), B['ok'] and P['ok'] and not H['ok'] and len(H['may_meet']) == len(A['may_meet']), (B, P['may_meet'][:2], pairs(H)))
parked = [mv('left', 'in', MID), mv('right', 'in', MID, ['left: in']), mv('right', 'out', HOME, ['in'])]
K = go(parked)
check('an arm PARKED in the way: the left arm goes to the spot and its plan ends there; the right arm\'s move in comes after it, so '
      'the two MOVES can never overlap, and a check of moves alone would pass. Found: %s'
      % '; '.join('%s against %s' % p for p in pairs(K)),
      not K['ok'] and ('left: in standing', 'right: in moving') in pairs(K) and ('left: in moving', 'right: in moving') not in pairs(K), pairs(K))
far = [mv('left', 'wave', UP), mv('left', 'back', HOME, ['wave']), mv('right', 'wave', UP), mv('right', 'back', HOME, ['wave'])]
F = go(far)
check('no false alarm: both arms moving at once on their own sides, with nothing ordered, pass (the closest any two spheres come '
      'is far more than the clearance), and so does one arm alone at the shared spot', F['ok'] and go(both_in[:2])['ok'], F)
sweep = [mv('left', 'sweep', dict(a=0.2, b=0.0))]
at_mid = dict(left=HOME, right=MID)
S2, S20 = go(sweep, 0.1, 2, at_mid), go(sweep, 0.1, 20, at_mid)
check('how finely a move is looked at is stated, because it matters: the left arm sweeps past the right arm standing at the spot. '
      'Looked at only at its ends and its middle (samples 2) nothing is found; at 20 samples the pass is found, and it is not a '
      'near miss: the spheres are %.3f m INTO each other' % (-S20['may_meet'][0]['gap_m'] if S20['may_meet'] else float('nan')),
      S2['ok'] and not S20['ok'] and -0.1 < S20['may_meet'][0]['gap_m'] < 0.0 and S20['may_meet'][0]['b'] == ('right', '(at the start)', 'standing'),
      (S2, S20))
loose = [mv('left', 'in', MID), mv('left', 'out', HOME), mv('right', 'wave', UP)]
N = go(loose)
check('what cannot be checked is named, not passed: a device whose own steps the plan does not put in one order has no known '
      'start for each ("%s"). A device with no spheres stated is not in this space and is left out. Refused: no clearance, '
      'fewer than 2 samples, a device whose start pose is not stated'
      % (N['not_checked'][0][:90] if N['not_checked'] else ''),
      not N['ok'] and len(N['not_checked']) == 1 and "'left'" in N['not_checked'][0]
      and go(both_in, reach=dict(left=REACH['left']))['ok']
      and 'clearance_m' in bad(lambda: go(both_in, clearance=None)) and 'samples' in bad(lambda: go(both_in, samples=1))
      and 'at the start' in bad(lambda: go(both_in, start=dict(left=HOME))), N)

print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
