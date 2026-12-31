"""
@module shelving.custom.arm_brackets

BRACKETS FOR THE OPENARM WITH OUR OWN DRIVES, in metal we can cut (no stainless: Dustin 2026-12-31), at the faces econ settled for plan A that day (its rows MechArmJointFace): the maker's screw circles, and two dowel pins on
the same circle between screws, which take the turning; the screws bear the tilt only.

  flange(order)   a bracket's plate at such a face: pins, webs between the holes, the plate under the pins -> dict(ok, why, ...), and thick_mm: the thinnest of our plates that does
      order dict(torque_nm, tilt_nm, screws, screw_mm, circle_mm, pins, pin_mm, metal (of case_studies: aluminium = 5052-H32, steel = DC01), thick_mm (to judge) or None (to find), factor)
  pins(order)     the same order without pins and pin_mm: which number and size of pins asks for the thinnest plate. Thick pins stand too near the screws; more and thinner ones leave the metal between
  upper_arm(order)   one stiff piece from joint 2's flange to the elbow, for plan A, which drives neither joint 3 nor 5
      order dict(torque_nm, tilt_nm (the most, for strength), works_nm (what tilts it at ordinary work, for how far the hand moves), hand_mm (from the elbow box to the hand, arm stretched), shift_mm (the hand may move by the
      bending and twisting of this piece alone), elbow_mm (y, z of joint 4's axis), free_mm (the room kept for joint 4: x, y, z spans), body_mm (radius of the drive behind the flange, air in it), pins (the row of pins() for the
      flange), front_mm (how far it may stand out in front of the flange face), metal, factor)
      Frame (econ, from the CAD): origin on joint 2's axis in its flange face, y up, z back into the drive, x toward the post. In front of the drive it is a flat BOX: a back plate on the flange, two side plates beside it, a
      cover; below the drive the side plates widen backward and take the elbow between them. Four flat plates, screwed at their edges. Its back plate alone would twist many times as much. The screws along its edges are taken as holding like one
      piece; holes, screws and the elbow's seat are not drawn yet, nor holes to make it lighter.
  base_plate(order)  joint 1's new mounting plate: the unit's body behind it, its bearing housing through a hole in the middle, four rods on their circle, its own bolts at the corners -> dict(ok, why, holes, kg, pull on the
      bolts, bending)
      order dict(size_mm, thick_mm or None, hole_mm, rods_mm (circle), rod_mm (hole), bolts_mm (square, apart), bolt_mm (hole), tilt_nm, torque_nm, metal, factor)

NOT here: the plate bent by the tilt (its shape decides that), and whether several pins share evenly: only in holes reamed together. Stress held against `use` of the yield point; shear 0.577 of it (von Mises). The web between a pin and the screw beside it is taken as torn out alone along both sides of the pin, the screw in its hole not helping: on the
safe side. mm, N, N m, MPa, kg; pure. Nothing made.
"""
import math

from shelving.custom import case_studies as C

USE, SHEAR = 0.75, 0.577
PLATES = (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 15.0)
HOLES = {2.0: 2.4, 3.0: 3.4, 4.0: 4.5, 5.0: 5.5, 6.0: 6.6}            # ISO 273, medium


def _metal(name):
    m = C.STOCK[name]
    return m['limit'], m['kg_m3'], m['e']


def flange(o):
    if set(o) != {'torque_nm', 'tilt_nm', 'screws', 'screw_mm', 'circle_mm', 'pins', 'pin_mm', 'metal', 'thick_mm', 'factor'} or o['screw_mm'] not in HOLES or o['pins'] < 2 or o['factor'] < 1:
        raise ValueError('arm_brackets: a flange states torque_nm, tilt_nm, screws, screw_mm, circle_mm, pins (2 or more), pin_mm, metal, thick_mm or None, factor')
    y, _, _ = _metal(o['metal'])
    r = o['circle_mm'] / 2.0
    apart = 2.0 * r * math.sin(math.pi / o['screws'] / 2.0)               # a pin half way between two screws
    web = apart - o['pin_mm'] / 2.0 - HOLES[o['screw_mm']] / 2.0
    each = o['factor'] * o['torque_nm'] * 1e3 / o['pins'] / r
    screw = o['factor'] * 2.0 * o['tilt_nm'] * 1e3 / o['screws'] / r       # the hardest pulled of a ring of screws: 2 M / n r
    rows = []
    for t in ([o['thick_mm']] if o['thick_mm'] else PLATES):
        why = []
        press, tear = each / (o['pin_mm'] * t), each / (2.0 * max(web, 1e-9) * t)
        if web < 1.0:
            why.append('only %.1f mm of metal between pin and screw hole' % web)
        if press > USE * y:
            why.append('a pin presses %.0f MPa into the plate, %.0f allowed' % (press, USE * y))
        if tear > USE * SHEAR * y:
            why.append('a pin tears toward the screw beside it: %.0f MPa, %.0f allowed' % (tear, USE * SHEAR * y))
        rows.append(dict(thick_mm=t, web_mm=web, pin_n=each, press_mpa=press, tear_mpa=tear, screw_pull_n=screw, pin_shear_mpa=each / (math.pi / 4.0 * o['pin_mm'] ** 2), pin_yield_least=each / (math.pi / 4.0 * o['pin_mm'] ** 2) / USE / SHEAR, ok=not why, why=why))
        if not why:
            break
    return rows[-1]


def pins(o, pin_yield=None):
    """-> rows, the thinnest plate first, then the fewest pins. A pin may stand in every gap, in every other, or in two opposite ones. pin_yield: MPa of the pins, those too weak left out; None = not looked at, each row says
    what it asks (pin_yield_least)"""
    out = []
    for n in sorted({2, o['screws'] // 2, o['screws']}):
        for d in (3.0, 4.0, 5.0, 6.0, 8.0):
            r = flange(dict(o, pins=n, pin_mm=d, thick_mm=None))
            if r['ok'] and (pin_yield is None or r['pin_yield_least'] <= pin_yield):
                out.append(dict(r, pins=n, pin_mm=d))
    return sorted(out, key=lambda r: (r['thick_mm'], r['pins'], r['pin_yield_least']))


BACKS, SIDES_T, COVERS, DEEP = (6.0, 8.0, 10.0), (3.0, 4.0, 5.0, 6.0), (2.0, 3.0, 4.0), (16.0, 20.0, 25.0, 30.0, 35.0)


def _box(wide, deep, back, side, cover):
    """closed section, outer wide (x) by deep (z): second moments about x and y, the torsion figure (Bredt) and least outer distances"""
    parts = [(wide, back, back / 2.0), (wide, cover, deep - cover / 2.0)]                       # (along x, along z, middle in z from the back)
    inner = deep - back - cover
    a = [(w * t, z, w * t ** 3 / 12.0, t * w ** 3 / 12.0) for w, t, z in parts] + [(side * inner, back + inner / 2.0, side * inner ** 3 / 12.0, inner * side ** 3 / 12.0 + side * inner * ((wide - side) / 2.0) ** 2)] * 2
    area = sum(q[0] for q in a)
    mid = sum(q[0] * q[1] for q in a) / area
    ix, iy = sum(q[2] + q[0] * (q[1] - mid) ** 2 for q in a), sum(q[3] for q in a)
    ring = (wide - side) * (deep - (back + cover) / 2.0)
    j = 4.0 * ring ** 2 / ((wide - side) / back + (wide - side) / cover + 2.0 * (deep - (back + cover) / 2.0) / side)
    return dict(area=area, ix=ix, iy=iy, j=j, ring=ring, far=max(mid, deep - mid))


def upper_arm(o):
    need = {'torque_nm', 'tilt_nm', 'works_nm', 'hand_mm', 'shift_mm', 'elbow_mm', 'free_mm', 'body_mm', 'pins', 'front_mm', 'metal', 'factor'}
    if set(o) != need or o['factor'] < 1 or min(o[k] for k in ('torque_nm', 'tilt_nm', 'works_nm', 'hand_mm', 'shift_mm', 'body_mm', 'front_mm')) <= 0:
        raise ValueError('arm_brackets: an upper arm states %s' % ', '.join(sorted(need)))
    y, rho, e = _metal(o['metal'])
    g = e / 2.66
    (x0, x1), (y0, y1), (z0, z1) = (sorted(v) for v in o['free_mm'])
    clear, best, why = x1 - x0, None, ''
    head = 30.0                                                    # the box stands so far over joint 2's axis, round the flange
    for back in (t for t in BACKS if t >= o['pins']['thick_mm']):
        for side in SIDES_T:
            wide = clear + 2.0 * side
            # beside x = the side plates' inner faces the drive's round body ends here: from there down they may widen backward
            inner = min(abs(x0), abs(x1))
            shoulder = -math.sqrt(max(0.0, o['body_mm'] ** 2 - inner ** 2))
            for cover in COVERS:
                for deep in DEEP:
                    if deep > o['front_mm']:
                        continue
                    s = _box(wide, deep, back, side, cover)
                    m, t = o['factor'] * o['tilt_nm'] * 1e3, o['factor'] * o['torque_nm'] * 1e3
                    # the tilt may come about x or about y (then it twists the box), the drive's torque bends it in its own plane
                    bend = m * s['far'] / s['ix'] + t * (wide / 2.0) / s['iy']
                    twist = m / (2.0 * s['ring'] * min(back, side, cover)) + 0.0
                    mpa = max(bend, math.hypot(t * (wide / 2.0) / s['iy'], math.sqrt(3.0) * twist))
                    # how far the hand goes at ordinary work: the box from the flange to the elbow's room, turned at its end, times the way to the hand
                    long_ = abs(y1)
                    w = o['works_nm'] * 1e3
                    turn = max(w * long_ / (e * s['ix']), w * long_ / (g * s['j']))
                    shift = turn * o['hand_mm'] + w * long_ ** 2 / (2.0 * e * s['ix'])
                    if mpa > USE * y or shift > o['shift_mm']:
                        why = 'the strongest tried bears %.0f MPa and lets the hand move %.2f mm' % (mpa, shift)
                        continue
                    down, back_z = abs(o['elbow_mm'][0]) + 20.0, max(z1, o['elbow_mm'][1] + 20.0)
                    plates = [('back plate', wide - 2.0 * side, long_ + head, back, 1), ('cover', wide, long_ + head, cover, 1), ('side plate, in front', deep - cover, down + head, side, 2),
                              ('side plate, the part behind', back_z, down + shoulder, side, 2)]
                    kg = sum(n * a_ * b_ * c_ for _, a_, b_, c_, n in plates) * rho * 1e-9
                    if best is None or kg < best['kg']:
                        best = dict(ok=True, back_mm=back, side_mm=side, cover_mm=cover, deep_mm=deep, wide_mm=wide, mpa=mpa, shift_mm=shift, kg=kg, plates=plates, section=s, shoulder_mm=shoulder,
                                    solids=dict(back=((x0, x1), (y1, head), (-back, 0.0)), cover=((x0 - side, x1 + side), (y1, head), (-deep, -deep + cover)),
                                                left=((x0 - side, x0), (-down, head), (-deep + cover, 0.0)), right=((x1, x1 + side), (-down, head), (-deep + cover, 0.0)),
                                                left_behind=((x0 - side, x0), (-down, shoulder), (0.0, back_z)), right_behind=((x1, x1 + side), (-down, shoulder), (0.0, back_z))))
    return best or dict(ok=False, why=why or 'no plate as thick as the pins ask for')


def base_plate(o):
    if set(o) != {'size_mm', 'thick_mm', 'hole_mm', 'rods_mm', 'rod_mm', 'bolts_mm', 'bolt_mm', 'tilt_nm', 'torque_nm', 'metal', 'factor'} or o['factor'] < 1:
        raise ValueError('arm_brackets: a base plate states size_mm, thick_mm or None, hole_mm, rods_mm, rod_mm, bolts_mm, bolt_mm, tilt_nm, torque_nm, metal, factor')
    y, rho, _ = _metal(o['metal'])
    s, a = o['size_mm'], o['rods_mm'] / 2.0
    # rods on the middles of the sides, bolts in the corners: the farthest apart they can be
    rods = [(a, 0.0), (0.0, a), (-a, 0.0), (0.0, -a)]
    bolts = [(i * o['bolts_mm'] / 2.0, j * o['bolts_mm'] / 2.0) for i in (-1, 1) for j in (-1, 1)]
    why = []
    if a + o['rod_mm'] / 2.0 + 2.0 > s / 2.0 or o['bolts_mm'] / 2.0 + o['bolt_mm'] / 2.0 + 2.0 > s / 2.0:
        why.append('a hole comes nearer than 2 mm to the edge')
    if a - o['rod_mm'] / 2.0 - 2.0 < o['hole_mm'] / 2.0:
        why.append('a rod comes nearer than 2 mm to the middle hole')
    near = min(math.hypot(p[0] - q[0], p[1] - q[1]) for p in rods for q in bolts)
    if near < (o['rod_mm'] + o['bolt_mm']) / 2.0 + 2.0:
        why.append('a rod and a bolt stand in each other')
    m = o['factor'] * o['tilt_nm'] * 1e3
    pull = m / 2.0 / o['bolts_mm']                                          # two bolts of one side
    side = o['factor'] * o['torque_nm'] * 1e3 / 4.0 / (o['bolts_mm'] / math.sqrt(2.0))
    # the tilt comes in at a rod on the middle of a side (two rods in line: m / rods_mm each) and goes out at the corner bolts: the strip outside the middle hole bent between them
    rod = m / o['rods_mm']
    wide = (s - o['hole_mm']) / 2.0 - o['rod_mm']
    bend = rod * o['bolts_mm'] / 4.0
    rows = []
    for t in ([o['thick_mm']] if o['thick_mm'] else PLATES):
        mpa = bend / (wide * t * t / 6.0)
        w = why + (['bends with %.0f MPa beside a rod, %.0f allowed' % (mpa, USE * y)] if mpa > USE * y else [])
        area = s * s - math.pi / 4.0 * (o['hole_mm'] ** 2 + 4 * o['rod_mm'] ** 2 + 4 * o['bolt_mm'] ** 2)
        rows.append(dict(thick_mm=t, mpa=mpa, ok=not w, why=w, kg=area * t * rho * 1e-9, rods=rods, bolts=bolts, bolt_pull_n=pull, bolt_side_n=side, rod_n=rod))
        if not w:
            break
    return rows[-1]
