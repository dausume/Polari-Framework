"""
@module shelving.custom.arm_brackets

BRACKETS FOR THE OPENARM WITH OUR OWN DRIVES, in metal we can cut (no stainless: Dustin 2026-12-31), at the faces econ settled for plan A that day (its rows MechArmJointFace): the maker's screw circles, and two dowel pins on
the same circle between screws, which take the turning; the screws bear the tilt only.

  flange(order)   a bracket's plate at such a face: pins, webs between the holes, the plate under the pins -> dict(ok, why, ...), and thick_mm: the thinnest of our plates that does
      order dict(torque_nm, tilt_nm, screws, screw_mm, circle_mm, pins, pin_mm, metal (of case_studies: aluminium = 5052-H32, steel = DC01), thick_mm (to judge) or None (to find), factor)
  pins(order)     the same order without pins and pin_mm: which number and size of pins asks for the thinnest plate. Thick pins stand too near the screws; more and thinner ones leave the metal between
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
