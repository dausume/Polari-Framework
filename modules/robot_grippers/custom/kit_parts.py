"""
@module robot_grippers.custom.kit_parts

A machine's parts list (maker_kits custom/parts_lists: parts and shapes, econ's reading of its CAD) turned into parts as gripper_fingers.hold takes them, by sub-assembly. Pure; the lists are the caller's to read (their licence is the machine's: Voron, GPL-3.0).

  parts(parts, shapes, round_names, smooth, patch_mm) -> {section: [part with count]}
WHAT THE LISTS DO NOT SAY is told by the caller: round_names, parts that lie as rods (words in their names); smooth, parts with a whole smooth patch of patch_mm for a suction cup. Holes and steel are not in the lists: no inside fingers, no magnet, unless the mass was reckoned with steel.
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
    wide = max(max(x) - min(x), max(y) - min(y))
    return 2.0 * max(r) if min(r) > 0.9 * max(r) and 2.0 * max(r) < 1.06 * wide else None


def parts(parts, shapes, round_names, smooth, patch_mm):
    key = lambda p: (p['name'], tuple(sorted((round(float(v), 1) for v in p['size_mm']), reverse=True)))
    by, out, same = {key(s): s for s in shapes}, {}, [p['name'] for p in parts]
    for p in parts:
        s = by.get(key(p), {})
        size = sorted((float(v) for v in p['size_mm']), reverse=True)
        d = p['screw']['head_mm'] if p.get('screw') else _circle(s)
        if d is None and any(w in p['name'].lower() for w in round_names):
            d = size[1]
        name = p['name'] if same.count(p['name']) == 1 else '%s (%s)' % (p['name'], ' x '.join('%g' % v for v in size))
        q = dict(name=name, size_mm=tuple(size), g=float(p['g']), shape='round' if d else 'box', d_mm=d, steel='steel' in p['mass_basis'], flat_mm=patch_mm if p['name'] in smooth else None, free_below_mm=0.0, hole_mm=None)
        if not d and s.get('grips') is not None:
            q['grips'] = [(g['opens_mm'], g['touch_mm']) for g in s['grips']]
        for sec, n in p['sections'].items():
            out.setdefault(sec, []).append(dict(q, count=n))
    return out
