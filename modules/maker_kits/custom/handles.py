"""
@module maker_kits.custom.handles

Which handle suits whom: people, one robot arm or another, or both (Dustin 2026-12-30: "different kinds of handles and whether they are suitable to
humans, particular robots, or both"). A handle is judged against every row of kit_handlers.HANDLERS, whose figures are cited there; what a maker does
not state stays 'unknown'.

  handle(kind, ...)              one handle's figures       pull_needed(normal_n, friction)   the pull that slides a drawer
  suits(h, handler, pull_n)      -> dict(verdict 'yes' | 'no' | 'unknown', why [words], accessible)
  who(h, pull_n)                 -> dict(people, accessible, robots {name: verdict}, for: 'people and N robots' ...)

People, as cited:
  knob    diameter 13 to 38 mm held by the fingers (MIL-STD-1472F Figure 18), standing out 13 mm or more (Figure 8 a)
  grip    room behind it for two fingers: 32 mm deep, 65 mm long (MIL-STD-1472F, as in kit_handlers)
  force   18 N at most for pulling a panel control with the fingers (5.4.3.1.8.7)
  accessible   works "with one hand and shall not require tight grasping, pinching, or twisting of the wrist", 22.2 N at most (2010 ADA 309.4): a knob
          that must be pinched is not, whatever its size; a bar, cup or slot the fingers hook behind is
Robots: the jaw must open over the part gripped, its fingers must find room beside it, and the arm must pull hard enough. mm, N; nothing has a default.
"""
import math

from maker_kits.custom.kit_handlers import HANDLERS

KINDS = ('knob', 'grip', 'slot')       # held between fingers or jaws | a bar or tab with room behind it | a recess the fingers go into
KNOB_D, KNOB_OUT = (13.0, 38.0), 13.0
FINGERS_DEEP, FINGERS_LONG = 32.0, 65.0
PULL_FINGERS_N, PULL_ACCESSIBLE_N = 18.0, 22.2


def handle(name, kind, across_mm, out_mm, behind_mm, long_mm, beside_mm, holds_by):
    """across_mm: the width a jaw closes on (a knob's diameter, a bar's thickness; None for a slot). out_mm: how far it stands out (a slot: how deep).
    behind_mm: free height or depth for fingers behind or in it (0 = none). long_mm: length a hand finds. beside_mm: free room on each side for a jaw's
    finger. holds_by: 'shape' (something for the jaw or finger to hook behind) | 'friction' (nothing but squeeze)."""
    if kind not in KINDS or holds_by not in ('shape', 'friction') or (across_mm is None) != (kind == 'slot'):
        raise ValueError("handle '%s': kind %s; holds_by 'shape' or 'friction'; a slot has no across_mm, the others do" % (name, ', '.join(KINDS)))
    for k, v in dict(across_mm=across_mm if across_mm is not None else 1.0, out_mm=out_mm, behind_mm=behind_mm, long_mm=long_mm, beside_mm=beside_mm).items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (v == 0 and k in ('across_mm', 'out_mm', 'long_mm')):
            raise ValueError("handle '%s': %s is a number above 0 (behind_mm and beside_mm may be 0)" % (name, k))
    return dict(name=name, kind=kind, across_mm=across_mm, out_mm=out_mm, behind_mm=behind_mm, long_mm=long_mm, beside_mm=beside_mm, holds_by=holds_by)


def pull_needed(normal_n, friction):
    """normal_n: everything the slides press on, added up. friction: of the pair, at rest."""
    if not (normal_n >= 0 and friction > 0):
        raise ValueError('pull_needed: a load of 0 or more and a friction above 0')
    return normal_n * friction


def _person(h, pull_n):
    why, hook = [], h['kind'] in ('grip', 'slot') and h['behind_mm'] >= FINGERS_DEEP and h['long_mm'] >= FINGERS_LONG
    if h['kind'] == 'knob':
        if not KNOB_D[0] <= h['across_mm'] <= KNOB_D[1]:
            why.append('%g mm across; fingers hold %g to %g' % (h['across_mm'], *KNOB_D))
        if h['out_mm'] < KNOB_OUT:
            why.append('stands out %g mm, %g wanted' % (h['out_mm'], KNOB_OUT))
    elif not hook:
        why.append('room for fingers %g x %g mm, %g x %g wanted' % (h['behind_mm'], h['long_mm'], FINGERS_DEEP, FINGERS_LONG))
    if pull_n > PULL_FINGERS_N:
        why.append('needs %.1f N, fingers are asked for %g at most' % (pull_n, PULL_FINGERS_N))
    return dict(verdict='no' if why else 'yes', why=why, accessible=hook and pull_n <= PULL_ACCESSIBLE_N)


def suits(h, handler, pull_n):
    """handler: a dict like those of HANDLERS (-1 = not stated)."""
    if handler['kind'] == 'human':
        return _person(h, pull_n)
    no, open_ = [], []
    lo, hi, finger, pull = (handler[k] for k in ('jaw_min_mm', 'jaw_max_mm', 'finger_mm', 'pull_N'))
    if h['kind'] == 'slot':                                      # the arm hooks a finger in
        if finger < 0:
            open_.append('finger thickness not stated')
        elif finger > h['behind_mm']:
            no.append('a %g mm finger does not go into %g mm' % (finger, h['behind_mm']))
    else:
        if hi < 0:
            open_.append('jaw opening not stated')
        elif not lo <= h['across_mm'] <= hi:
            no.append('its jaw closes on %g to %g mm, this is %g' % (lo, hi, h['across_mm']))
        if finger < 0:
            open_.append('finger thickness not stated: does it find room in the %g mm beside the handle?' % h['beside_mm'])
        elif finger > h['beside_mm']:
            no.append('a %g mm finger does not go into the %g mm beside it' % (finger, h['beside_mm']))
        if h['holds_by'] == 'friction':
            open_.append('held by squeeze alone: how hard its jaw closes is not held')
    if pull < 0:
        open_.append('pulling force not stated (%.1f N needed)' % pull_n)
    elif pull < pull_n:
        no.append('pulls %g N, %.1f needed' % (pull, pull_n))
    return dict(verdict='no' if no else 'unknown' if open_ else 'yes', why=no or open_, accessible=None)


def who(h, pull_n):
    got = {r['name']: suits(h, r, pull_n) for r in HANDLERS}
    man = next(got[r['name']] for r in HANDLERS if r['kind'] == 'human')
    robots = {r['name']: got[r['name']] for r in HANDLERS if r['kind'] != 'human'}
    sure = [n for n, g in robots.items() if g['verdict'] == 'yes']
    maybe = [n for n, g in robots.items() if g['verdict'] == 'unknown']
    return dict(people=man, accessible=man['accessible'], robots=robots, sure=sure, not_known=maybe,
                suits='both' if sure and man['verdict'] == 'yes' else 'people' if man['verdict'] == 'yes' else 'robots' if sure else 'nobody for certain')


#: PROPOSED handles for the printed drawers (front 97 x 48 mm); the first is the knob of the box in the photographs, its size judged from photographs, not measured
PROPOSED = [
    handle('round knob', 'knob', 20.0, 22.0, 0.0, 20.0, 38.0, 'shape'),
    handle('knob with two flats', 'knob', 20.0, 25.0, 0.0, 20.0, 38.0, 'shape'),
    handle('bar pull', 'grip', 12.0, 44.0, 32.0, 65.0, 16.0, 'shape'),
    handle('thick bar pull', 'grip', 20.0, 52.0, 32.0, 65.0, 16.0, 'shape'),
    handle('hook slot in the front', 'slot', None, 25.0, 32.0, 65.0, 16.0, 'shape'),
    handle('flat tab', 'grip', 4.0, 10.0, 10.0, 60.0, 18.0, 'friction'),
]
