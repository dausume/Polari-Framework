"""
@module robot_grippers.custom.kit_parts

A machine's parts list (maker_kits custom/parts_lists: parts and shapes, econ's reading of its CAD) turned into parts as gripper_fingers.hold takes them, by sub-assembly. Pure; the lists are the caller's to read (their licence is the machine's: Voron, GPL-3.0).

  parts(parts, shapes, round_names, smooth, patch_mm, grooves) -> {section: [part with count]}
WHAT THE LISTS DO NOT SAY is told by the caller: round_names, parts that lie as rods (words in their names); smooth, parts with a whole smooth patch of patch_mm for a suction cup. grooves: {word in the name: groove_mm of gripper_fingers} for beams, as the sections are measured elsewhere. Holes and steel are not in the lists: no inside fingers, no magnet, unless the mass was reckoned with steel.
Where a list has measured columns they win over what the caller tells: round (round all over, on a stretch of at least half its length, and as wide as the part itself: a small cylinder on a flat part does not make it a rod), smooth_up (largest smooth circle on top; only if it reaches over the part's middle), material.
Two parts of one name and different sizes are told apart by their size. A part is round if its outline seen from above is a circle as wide as its box, if it is a screw, or if it is named.
"""
import math


def _circle(s):
    o = s.get('outline_mm') or []
    if len(o) < 10:
        return None
    x, y = [p[0] for p in o], [p[1] for p in o]
    cx, cy = (max(x) + min(x)) / 2.0, (max(y) + min(y)) / 2.0
    r = [math.hypot(a - cx, b - cy) for a, b in o]
    wide, less = max(max(x) - min(x), max(y) - min(y)), min(max(x) - min(x), max(y) - min(y))
    if less < 0.9 * wide:                                              # only corners are listed: those of a long plate lie at one distance too
        return None
    return 2.0 * max(r) if min(r) > 0.9 * max(r) and 2.0 * max(r) < 1.06 * wide else None


def parts(parts, shapes, round_names, smooth, patch_mm, grooves=None):
    key = lambda p: (p['name'], tuple(sorted((round(float(v), 1) for v in p['size_mm']), reverse=True)))
    by, out, same = {key(s): s for s in shapes}, {}, [p['name'] for p in parts]
    for p in parts:
        s = by.get(key(p), {})
        size = sorted((float(v) for v in p['size_mm']), reverse=True)
        d = p['screw']['head_mm'] if p.get('screw') else _circle(s)
        if d is None and any(w in p['name'].lower() for w in round_names):
            d = size[1]
        if d is None and p.get('round') and p['round'].get('all_round') and 2.0 * p['round']['long_mm'] >= p['round']['whole_mm'] and abs(p['round']['across_mm'] - size[1]) <= 0.1 * size[1]:
            d = p['round']['across_mm']
        name = p['name'] if same.count(p['name']) == 1 else '%s (%s)' % (p['name'], ' x '.join('%g' % v for v in size))
        q = dict(name=name, size_mm=tuple(size), g=float(p['g']), shape='round' if d else 'box', d_mm=d, steel='steel' in p['mass_basis'] or 'steel' in (p.get('material') or ''), flat_mm=patch_mm if p['name'] in smooth else None, free_below_mm=0.0, hole_mm=None)
        if 'smooth_up' in p:
            u = p['smooth_up']
            q.update(flat_mm=None, smooth_mm=u['across_mm'] if u and u['off_middle_mm'] <= u['across_mm'] / 2.0 else None)
        for word, g in (grooves or {}).items():
            if word in p['name']:
                q['groove_mm'] = dict(g)
        if not d and s.get('grips') is not None:
            q['grips'] = [(g['opens_mm'], g['touch_mm']) for g in s['grips']]
        for sec, n in p['sections'].items():
            out.setdefault(sec, []).append(dict(q, count=n))
    return out
