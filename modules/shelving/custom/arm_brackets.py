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
  shoulder(order)    the piece between joint 1's flange and joint 2's drive, milled from one block: a ring that lies against the front plate of joint 2's drive round its bearing housing, a neck, and a foot across on joint
      1's flange. Two plates screwed edge to face would hang the whole tilt on one row of screws a few millimetres from the edge.
      order dict(torque_nm, tilt_nm, hole_mm (round the housing), rods_mm (circle), rod_mm (hole), ring_mm (across, outside), back_mm (z of the ring's rear face), front_mm (it may come forward to this z), foot_mm (x span of
      the foot), axis_z_mm (joint 1's axis), circle_mm (of its screws), screw_mm, neck_mm (its width along y; None = as wide as the swinging arm lets it), arm (the row of upper_arm), swing_deg [toward joint 1, away], air_mm,
      metal, factor)
      The upper arm's side plates run round the ring when joint 2 turns: every part of this piece within their depth is held against their whole swing.
  shoulder_two(order, row, ring_t)   the same shoulder in two pieces, for one block of it is 650 of 746 cm3 of chips (econ 2026-12-31): the ring and its neck cut from flat plate, and a small angle, foot and tongue, whose
      tongue lies under the neck and is screwed to it by four M5 through the plates' faces, not into an edge. -> dict(ok, why, mpa, chips_cm3, chips_one_block_cm3, ...). order and row: shoulder's
  elbow_end(order, arm)   how the upper arm (a good row of upper_arm) takes joint 4 between its sides: on the left a holder, a ring round the bearing housing of joint 4's drive, lapped on the left side plate well below the
      shoulder; on the right a block with a plain bearing. The two together take the tilt as a pair of forces, so that no thin plate is bent by it
      order dict(torque_nm, tilt_nm, down_n (what hangs on the elbow), seats_mm (x of the middle of the housing's bearings, and of the plain bearing), side_mm (thickness of the left side plate), holder_mm, rods_mm, rod_mm, hole_mm,
      ring_mm, lap_y_mm [from, to], lap_z_mm [from, to] (its six M4: at both ends and the middle, along both edges), journal_mm, bearing_mm (length), bearing_mpa (what the plain bearing bears), bearing_basis, metal, factor)
  forearm(order)     from joint 4's flange to the wrist, joint 6's drive held in its middle: a root block on the elbow axis; on its right face a plate that is a ring round that drive's bearing housing and the right cheek of the
      wrist's fork; past the drive a bridge and the left cheek. It leans back to the drive, for straight down it would strike the upper arm when bent
      order dict(torque_nm, tilt_nm (both at the elbow: for the root's screws), loads [[mm straight below the elbow axis, tilt N m, turning about x N m], ...] (falling toward the hand), six_nm (joint 6's own torque, taken
      by the plate between its ring and the wrist), past_mm (what stays of the plate past the bridge), elbow_mm, six_mm, wrist_mm (y, z of the axes), root_r_mm (the boss), root_x_mm (its span), plate_from_mm (so far from the elbow axis the plate
      may begin: the bearing block), body_mm (radius of joint 6's drive, air in it), hole_mm, ring_mm, rods_mm, rod_mm, wide_mm (of the bars), fork_mm (clear, along x), cheek_mm, bush_mm [bore, outside], wrist_n (on one cheek), root_screw_mm (joint 4's: M3 or M4 on its 27),
      metal, factor)
  wrist(order)       two equal cranks and two rods from joint 6's flange to the wrist's shaft; the shaft's twist, the pin that holds a crank or the block on it, the rods' pivots, their buckling, and a stop pin in an arc
      order dict(torque_nm, crank_mm (axis to pivot), rod_mm (thick), rod_long_mm, most_deg (each way), pivot_mm (thick), offset_mm (from the middle of the crank to the middle of the rod, along the pivot), crank_t_mm,
      crank_wide_mm, hub_mm (radius), shaft_mm, pin_mm (across the shaft), stop_mm (pin), stop_r_mm, metal, factor)
  lighter(order)     what may be milled away where little is asked: -> dict(ok, why, mpa, shift_mm)
      order dict(arm (row of upper_arm), works_nm, hand_mm, shift_mm, tilt_nm, torque_nm, back_left_mm (what stays of the back plate outside flange and edges), pair_n (elbow_end), holder_left_mm, ring_mm, hole_mm, elbow_torque_nm, shaft_mm, bore_mm, wrist_nm, metal, factor)
  edges(order)       the screws along the edges of the upper arm's box: a closed box is stiff only if its edges hand the twist round, so much a millimetre. M4 through the side plates into the edges of the back plate, and into
      rivet nuts in the flanges of the cover -> dict(ok, why, pitch_mm, each_n, places_mm)
      order dict(arm (row of upper_arm), tilt_nm, long_mm (of the box), flange_mm (the cover's sheet), end_mm (first and last screw from the box's ends), metal, factor)
  rail_cradle(order)   what carries the arm on its rail, joint 1's axis ALONG the rail (plan A needs that: arm_mounts.PLANE): the base plate stands across it, joint 1's drive lies behind it between two cheeks, and a saddle
      plate under them rides on four carriages. The base plate is wider here, for its screws must stand outside the drive, in the cheeks' edges
      order dict(kg (arm and piece), push_n, tilt_nm, torque_nm, body_mm (radius of the drive), air_mm, cheek_mm (thick), high_mm (of the cheeks at the base plate, and the base plate's), long_mm (from the base plate back),
      saddle_mm (thick), rails_mm (apart), carriages_mm (apart along the rail), rods_mm, rod_mm, hole_mm, screw_mm, edge_mm (first screw from the plate's edge), carriage_n (what a carriage bears), carriage_basis, metal, factor)
  base_plate(order)  joint 1's new mounting plate: the unit's body behind it, its bearing housing through a hole in the middle, four rods on their circle, on the middles of the sides (rods_deg 0) or toward the corners (45), its own bolts at the corners -> dict(ok, why, holes, kg, pull on the
      bolts, bending)
      order dict(size_mm, thick_mm or None, hole_mm, rods_mm (circle), rods_deg (0 | 45), rod_mm (hole), bolts_mm (square, apart), bolt_mm (hole), tilt_nm, torque_nm, metal, factor)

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
                        best = dict(ok=True, elbow=list(o['elbow_mm']), back_mm=back, side_mm=side, cover_mm=cover, deep_mm=deep, wide_mm=wide, mpa=mpa, shift_mm=shift, kg=kg, plates=plates, section=s, shoulder_mm=shoulder,
                                    solids=dict(back=((x0, x1), (y1, head), (-back, 0.0)), cover=((x0 - side, x1 + side), (y1, head), (-deep, -deep + cover)),
                                                left=((x0 - side, x0), (-down, head), (-deep + cover, 0.0)), right=((x1, x1 + side), (-down, head), (-deep + cover, 0.0)),
                                                left_behind=((x0 - side, x0), (-down, shoulder), (0.0, back_z)), right_behind=((x1, x1 + side), (-down, shoulder), (0.0, back_z))))
    return best or dict(ok=False, why=why or 'no plate as thick as the pins ask for')


HEAD = 10.0                                                        # an M5 head and the key for it
THICK = (8.0, 10.0, 12.0, 14.0, 15.0, 16.0, 18.0, 20.0, 22.0, 25.0)


def swept(arm, swing, air):
    """for the upper arm's plates behind the flange: a function(x, y, z) telling whether that point is ever run over, with `air` round it. swing: degrees toward +x and away from it, from hanging straight down"""
    parts = [b for n, b in arm['solids'].items() if n.endswith('behind')]
    steps = [math.radians(-swing[1] + i * (swing[0] + swing[1]) / 800.0) for i in range(801)]
    turned = [(math.cos(a), math.sin(a)) for a in steps]

    def hit(x, y, z):
        near = [b for b in parts if b[2][0] - air <= z <= b[2][1] + air]
        for c, s in turned if near else ():                          # turn the point back into the hanging arm's frame
            u, v = x * c + y * s, -x * s + y * c
            if any(b[0][0] - air < u < b[0][1] + air and b[1][0] - air < v < b[1][1] + air for b in near):
                return True
        return False
    return hit


def shoulder(o):
    need = {'torque_nm', 'tilt_nm', 'hole_mm', 'rods_mm', 'rod_mm', 'ring_mm', 'back_mm', 'front_mm', 'foot_mm', 'axis_z_mm', 'circle_mm', 'screw_mm', 'neck_mm', 'arm', 'swing_deg', 'air_mm', 'metal', 'factor'}
    if set(o) != need or o['factor'] < 1 or not o['arm'].get('ok') or o['screw_mm'] not in HOLES:
        raise ValueError('arm_brackets: a shoulder states %s; arm is a good row of upper_arm' % ', '.join(sorted(need)))
    y, rho, _ = _metal(o['metal'])
    r0, r1, a = o['hole_mm'] / 2.0, o['ring_mm'] / 2.0, o['rods_mm'] / 2.0 / math.sqrt(2.0)              # rods at 45 degrees
    f0, f1 = o['foot_mm']
    hit = swept(o['arm'], o['swing_deg'], o['air_mm'])
    foot_z = o['circle_mm'] / 2.0 + HOLES[o['screw_mm']] / 2.0 + 4.0                                     # half the foot, along z and at least along y
    zs = (o['axis_z_mm'] - foot_z, o['back_mm'], o['axis_z_mm'] + foot_z)

    def free(half):
        """a neck and foot 2 half wide: corners and edges against the swing"""
        n = 12
        edge = [(f0 + (f1 - f0) * i / n, s * half) for i in range(n + 1) for s in (-1, 1)] + [(r1 * 0.8 + (f0 - r1 * 0.8) * i / n, s * half) for i in range(n + 1) for s in (-1, 1)]
        return not any(hit(x, y_, z) for x, y_ in edge for z in zs)
    why = []
    if any(hit(r1 * math.cos(i / 36.0 * math.pi), r1 * math.sin(i / 36.0 * math.pi), z) for i in range(72) for z in (o['front_mm'], o['back_mm'])):
        why.append('the arm runs over the ring')
    if o['rods_mm'] / 2.0 + o['rod_mm'] / 2.0 + 2.0 > r1 or o['rods_mm'] / 2.0 - o['rod_mm'] / 2.0 - 2.0 < r0:
        why.append('a rod comes nearer than 2 mm to an edge of the ring')
    neck = o['neck_mm']
    if neck is None:
        neck = 2.0 * next((h / 2.0 for h in range(int(2 * r1), int(2 * foot_z) - 1, -1) if free(h / 2.0)), 0.0)
    elif not free(neck / 2.0):
        why.append('the arm runs over a neck %.0f wide' % neck)
    if neck < 2.0 * foot_z:
        why.append('between the swings of the arm there is no room for the foot, %.0f wide' % (2.0 * foot_z))
    m, t_ = o['factor'] * o['tilt_nm'] * 1e3, o['factor'] * o['torque_nm'] * 1e3
    chord = lambda x: 2.0 * (math.sqrt(max(0.0, r1 ** 2 - x * x)) - math.sqrt(max(0.0, r0 ** 2 - x * x)))
    rows = []
    for t in THICK:
        if o['back_mm'] - t < o['front_mm']:
            break
        # tilt about y, out of the ring's plane: all of it beside the rods next to the foot, half of it across the middle; the torque about x bends the ring's two sides against each other
        cuts = {'beside the rods': (m, chord(a) - 2.0 * o['rod_mm']), 'across the middle': (m / 2.0, chord(0.0)), 'in the neck': (m, max(neck - 2.0 * HEAD, 1.0))}       # less the ways of two screw heads cut into it
        mpa = {k: q / (w * t * t / 6.0) for k, (q, w) in cuts.items()}
        side = t_ / (r0 + r1) * a / ((r1 - r0) * t * t / 6.0)
        mpa['the ring\'s sides under the torque'] = side
        k = max(mpa, key=mpa.get)
        w = why + (['%s: %.0f MPa, %.0f allowed' % (k, mpa[k], USE * y)] if mpa[k] > USE * y else [])
        area = math.pi * (r1 ** 2 - r0 ** 2) - math.pi * o['rod_mm'] ** 2 + max(0.0, (f0 - math.sqrt(max(0.0, r1 ** 2 - (neck / 2.0) ** 2))) * neck)
        kg = (area * t + (f1 - f0) * neck * 2.0 * foot_z) * rho * 1e-9
        rows.append(dict(ok=not w, why=w, thick_mm=t, mpa=mpa, neck_mm=neck, foot_high_mm=2.0 * foot_z, kg=kg, block_mm=(f1 + r1, 2.0 * r1, max(o['back_mm'], zs[2]) - min(o['back_mm'] - t, zs[0])), z_mm=(o['back_mm'] - t, o['back_mm'])))
        if not w:
            break
    return rows[-1] if rows else dict(ok=False, why=['no room for a ring between z %.0f and %.0f' % (o['front_mm'], o['back_mm'])])


LAP_AREA, LAP_YIELD, TONGUE_X, FOOT_X, BOLTS_Y = 14.2, 640.0, 47.0, 60.0, (33.0, 23.5)      # M5 of class 8.8, heads 8.5: M6 heads would meet one another; the tongue from x 47, the foot from 60: 1.5 clear of the drive; two bolts each side, beside the ways of the M5


def shoulder_two(o, row, ring_t=15.0):
    if not row.get('ok') or ring_t < row['thick_mm'] or row['neck_mm'] < 2.0 * (BOLTS_Y[0] + 2.75 + 3.0):
        return dict(ok=False, why=['it starts from a good shoulder, a plate at least as thick as its ring, and a neck of %.0f or more for the bolts' % (2.0 * (BOLTS_Y[0] + 5.75))])
    y, rho, _ = _metal(o['metal'])
    neck, high, f1, bx = row['neck_mm'], row['foot_high_mm'], o['foot_mm'][1], (TONGUE_X + FOOT_X) / 2.0
    zr, z0, z1 = o['back_mm'] - ring_t, o['axis_z_mm'] - high / 2.0, o['axis_z_mm'] + high / 2.0      # the ring's front face, the angle's lower and upper end
    tongue, m, t_ = zr - z0, o['factor'] * o['tilt_nm'] * 1e3, o['factor'] * o['torque_nm'] * 1e3
    lever = min(bx - TONGUE_X, FOOT_X - bx)                          # the plates press on the near edge of the lap, whichever way the tilt goes
    pull = m / lever / 4.0
    twist = t_ * BOLTS_Y[0] / (2.0 * sum(v * v for v in BOLTS_Y))
    bolt = (pull + twist) / LAP_AREA
    held = neck - 4 * 5.5 - 2 * HEAD
    mpa = {'an M5 of the lap': bolt, 'the tongue beside its bolts': m / (held * tongue ** 2 / 6.0), 'the neck beside them': m / (held * ring_t ** 2 / 6.0)}
    # the foot stands up over the tongue; the drive's screws above pull it over: the heads are let in, so 5.5 less there
    r, per = o['circle_mm'] / 2.0, 2.0 * m / 6.0 / (o['circle_mm'] / 2.0)
    over = sum(per * abs(c) * max(0.0, o['axis_z_mm'] + r * c - zr) * n for c, n in ((1.0, 1), (0.5, 2)))
    mpa['the foot over the tongue'] = over / ((neck - 3 * HEAD) * (f1 - FOOT_X) ** 2 / 6.0 + 3 * HEAD * (f1 - FOOT_X - 5.5) ** 2 / 6.0)
    allow = {k: (USE * LAP_YIELD if k == 'an M5 of the lap' else USE * y) for k in mpa}
    why = ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]]
    r0, r1 = o['hole_mm'] / 2.0, o['ring_mm'] / 2.0
    cutter = 6.0
    ring_chips = cutter * ring_t * (2.0 * math.pi * r0 + 2.0 * math.pi * r1 * 0.75 + neck + 2.0 * (FOOT_X - r1 * 0.75))          # plate: only a groove round it and round its hole
    foot = ((f1 - TONGUE_X) * neck * high, (FOOT_X - TONGUE_X) * neck * (z1 - zr))
    solid = row['kg'] / rho * 1e9
    return dict(ok=not why, why=why, mpa=mpa, ring_t_mm=ring_t, ring_z_mm=(zr, o['back_mm']), tongue_mm=tongue, foot_block_mm=(f1 - TONGUE_X, neck, high), bolt_n=pull + twist, chips_cm3=(ring_chips + foot[1]) * 1e-3,
                chips_one_block_cm3=(row['block_mm'][0] * row['block_mm'][1] * row['block_mm'][2] - solid) * 1e-3, bolt_x_mm=bx, bolts_y_mm=BOLTS_Y)


M4_AREA, EDGE = 8.78, 8.0                                            # M4 stressed area; a screw's middle so far from the edge of the lap


def elbow_end(o, arm):
    need = {'torque_nm', 'tilt_nm', 'down_n', 'seats_mm', 'side_mm', 'holder_mm', 'rods_mm', 'rod_mm', 'hole_mm', 'ring_mm', 'lap_y_mm', 'lap_z_mm', 'journal_mm', 'bearing_mm', 'bearing_mpa', 'bearing_basis', 'metal', 'factor'}
    if set(o) != need or not o['bearing_basis'] or o['factor'] < 1 or not arm.get('ok') or o['seats_mm'][0] >= o['seats_mm'][1]:
        raise ValueError('arm_brackets: an elbow end states %s, and a good upper arm' % ', '.join(sorted(need)))
    y, rho, _ = _metal(o['metal'])
    elbow = -220.0 if 'elbow' not in arm else arm['elbow'][0]
    f = o['factor']
    pair = f * (o['tilt_nm'] * 1e3 / (o['seats_mm'][1] - o['seats_mm'][0]) + o['down_n'])          # on either side: the tilt's force, and all of the weight as if on one
    (a0, a1), (b0, b1) = sorted(o['lap_y_mm']), sorted(o['lap_z_mm'])
    ys, zs = (a0 + EDGE, (a0 + a1) / 2.0, a1 - EDGE), (b0 + EDGE, b1 - EDGE)
    mid = (a0 + a1) / 2.0, (b0 + b1) / 2.0
    spots = [(u, v) for u in ys for v in zs]
    turn = f * o['torque_nm'] * 1e3 + pair * abs(mid[0] - elbow)
    far = max(math.hypot(u - mid[0], v - mid[1]) for u, v in spots)
    m4 = turn * far / sum((u - mid[0]) ** 2 + (v - mid[1]) ** 2 for u, v in spots) + pair / len(spots)
    thin = min(o['side_mm'], o['holder_mm'])
    wide = b1 - b0
    r0, r1 = o['hole_mm'] / 2.0, o['ring_mm'] / 2.0
    # the ring in its own plane, between the rods and the lap: both its sides, pulled and bent
    side = pair / 2.0 / ((r1 - r0) * o['holder_mm']) + (f * o['torque_nm'] * 1e3 / (r0 + r1)) * (r0 + r1) / 4.0 / (o['holder_mm'] * (r1 - r0) ** 2 / 6.0)
    mpa = {'an M4 of the lap': m4 / M4_AREA / SHEAR, 'the hole of an M4': m4 / (4.0 * thin), 'the left side plate': turn / (o['side_mm'] * (wide - 2 * HOLES[4.0]) ** 2 / 6.0), 'the ring': side, 'the plain bearing': pair / (o['journal_mm'] * o['bearing_mm'])}
    allow = {k: USE * y for k in mpa}
    allow['an M4 of the lap'], allow['the plain bearing'] = USE * LAP_YIELD, o['bearing_mpa']
    why = ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]]
    if o['rods_mm'] / 2.0 + o['rod_mm'] / 2.0 + 2.0 > r1 or o['rods_mm'] / 2.0 - o['rod_mm'] / 2.0 - 2.0 < r0:
        why.append('a rod comes nearer than 2 mm to an edge of the ring')
    if a0 < elbow + r0 + 2.0:
        why.append('the lap reaches down to the hole of the housing')
    return dict(ok=not why, why=why, pair_n=pair, m4_n=m4, mpa=mpa, screws=spots, elbow_y=elbow)


#: MPa, what a plain bronze bush bears where it turns slowly: ASSUMED, a usual figure is 14 and more; go by the maker
BUSH = 14.0


def slanting(t, wide, tilt, turn, sine):
    """MPa in a flat bar, t thick and `wide`, that slants: a tilt about the upright line of the arm bends it out of its plane with its cosine and TWISTS it with its sine; the turning bends it in its plane. N mm"""
    cosine = math.sqrt(1.0 - sine * sine)
    return math.hypot(tilt * cosine / (wide * t * t / 6.0) + turn / (t * wide * wide / 6.0), math.sqrt(3.0) * 3.0 * tilt * sine / (wide * t * t))


def between(loads, at):
    """tilt and turning, N m, at a height, straight lines between those told; beyond them the nearest"""
    if at <= loads[0][0]:
        return loads[0][1:]
    for a, b in zip(loads, loads[1:]):
        if at <= b[0]:
            g = (at - a[0]) / (b[0] - a[0])
            return [u + g * (v - u) for u, v in zip(a[1:], b[1:])]
    return loads[-1][1:]


def forearm(o):
    need = {'loads', 'six_nm', 'past_mm', 'torque_nm', 'tilt_nm', 'elbow_mm', 'six_mm', 'wrist_mm', 'root_r_mm', 'root_x_mm', 'plate_from_mm', 'body_mm', 'hole_mm', 'ring_mm', 'rods_mm', 'rod_mm', 'wide_mm', 'fork_mm', 'cheek_mm', 'bush_mm', 'wrist_n', 'root_screw_mm', 'metal', 'factor'}
    if set(o) != need or o['factor'] < 1 or o['root_screw_mm'] not in (3.0, 4.0):
        raise ValueError('arm_brackets: a forearm states %s' % ', '.join(sorted(need)))
    y, rho, _ = _metal(o['metal'])
    f, w = o['factor'], o['wide_mm']
    first, second = math.dist(o['elbow_mm'], o['six_mm']), math.dist(o['six_mm'], o['wrist_mm'])
    t_, m = f * o['torque_nm'] * 1e3, f * o['tilt_nm'] * 1e3
    r0, r1 = o['hole_mm'] / 2.0, o['ring_mm'] / 2.0
    why = []
    # the root's bar and the plate lie on one another from where the plate may begin to where the drive's body begins: four M5 there
    lap = (o['plate_from_mm'], first - o['body_mm'])
    long_ = lap[1] - lap[0]
    a, b = long_ / 2.0 - 7.0, w / 2.0 - 7.0                          # the screws' places from the lap's middle, along and across
    if a < 5.0 or b < 5.0:
        return dict(ok=False, why=['no room for four M5 where root and plate meet: %.0f by %.0f mm' % (long_, w)])
    side = t_ * math.hypot(a, b) / (4.0 * (a * a + b * b))
    heel = lambda half, at: m * (half + at) / (2.0 * ((half + at) ** 2 + (half - at) ** 2))      # tilted about the near edge
    pull = max(heel(long_ / 2.0, a), heel(w / 2.0, b))
    bolt = math.hypot(pull, side / SHEAR) / LAP_AREA
    bridge = (o['body_mm'] + 2.0, second - o['bush_mm'][1] / 2.0 - 25.0)      # along the second bar: from the drive to the room in which the hand's root turns
    if bridge[1] - bridge[0] < 14.0:
        why.append('no room for a bridge between drive and hand: %.0f mm' % (bridge[1] - bridge[0]))
    if o['rods_mm'] / 2.0 + o['rod_mm'] / 2.0 + 2.0 > r1 or o['rods_mm'] / 2.0 - o['rod_mm'] / 2.0 - 2.0 < r0:
        why.append('a rod comes nearer than 2 mm to an edge of the ring')
    wall = (w - o['bush_mm'][1]) / 2.0
    rows = []
    for t in PLATES:
        # the ring beside the housing: tilt out of its plane on both sides together, the elbow's torque in its plane as a pair of forces
        s1, s2 = (abs(q[1] - p_[1]) / math.dist(p_, q) for p_, q in ((o['elbow_mm'], o['six_mm']), (o['six_mm'], o['wrist_mm'])))
        c1, c2 = math.sqrt(1.0 - s1 * s1), math.sqrt(1.0 - s2 * s2)
        root = [f * 1e3 * v for v in between(o['loads'], lap[0] * c1)]
        ring = [f * 1e3 * v for v in between(o['loads'], abs(o['six_mm'][0] - o['elbow_mm'][0]) - r1 * 0.7)]      # where the ring's sides begin, on the elbow's side
        past = [f * 1e3 * v for v in between(o['loads'], abs(o['six_mm'][0] - o['elbow_mm'][0]) + (bridge[0] + 24.0) * c2)]
        own, b_, r_ = f * o['six_nm'] * 1e3, r1 - r0, r0 + r1
        # the ring's two sides, r0 + r1 apart: bent out of the plane together; twisted, one goes up and the other down, each held at both ends over the way past the housing; in the plane a pair of forces
        ring_mpa = ring[0] * c1 / (2.0 * b_ * t * t / 6.0) + ring[0] * s1 / r_ * (r1 * 0.7) / (b_ * t * t / 6.0) + (ring[1] + own) / r_ / (b_ * t)
        mpa = {'the ring beside the housing': ring_mpa, 'the plate at the root': slanting(t, w - 2 * HOLES[5.0], root[0], root[1], s1), 'the plate past the bridge': slanting(min(t, o['past_mm']), w, past[0], past[1] + own, s2),
               'a screw of the root': 2.0 * m / 6.0 / 13.5 / {3.0: 5.03, 4.0: M4_AREA}[o['root_screw_mm']], 'a bush of the wrist': f * o['wrist_n'] / (o['bush_mm'][0] * o['cheek_mm']), 'the lap\'s M5': bolt, 'the eye of the fork': f * o['wrist_n'] / (2.0 * wall * min(t, o['cheek_mm']))}
        allow = {k: (USE * LAP_YIELD if k in ('the lap\'s M5', 'a screw of the root') else BUSH if k == 'a bush of the wrist' else USE * y) for k in mpa}
        no = why + ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]]
        if t < o['cheek_mm']:
            no.append('thinner than the fork\'s cheek asks')
        rows.append(dict(ok=not no, why=no, plate_mm=t, mpa=mpa, lap_mm=lap, lap_at_mm=(a, b), first_mm=first, second_mm=second, bridge_mm=bridge, bolt_n=pull))
        if not no:
            break
    return rows[-1]


STEEL_BOUGHT = 640.0                                               # MPa yield of class 8.8, for bought screws, pivots and pins


def wrist(o):
    need = {'torque_nm', 'crank_mm', 'rod_mm', 'rod_long_mm', 'most_deg', 'pivot_mm', 'offset_mm', 'crank_t_mm', 'crank_wide_mm', 'hub_mm', 'shaft_mm', 'pin_mm', 'stop_mm', 'stop_r_mm', 'metal', 'factor'}
    if set(o) != need or min(v for v in o.values() if not isinstance(v, str)) <= 0 or o['most_deg'] >= 80 or o['factor'] < 1:
        raise ValueError('arm_brackets: a wrist states %s; turned less than 80 degrees' % ', '.join(sorted(need)))
    y, _, _ = _metal(o['metal'])
    t = o['factor'] * o['torque_nm'] * 1e3
    rod = t / (2.0 * o['crank_mm'] * math.cos(math.radians(o['most_deg'])))          # one pulls, one pushes, at the far end of the turn
    buckles = math.pi ** 2 * 210000.0 * math.pi * o['rod_mm'] ** 4 / 64.0 / o['rod_long_mm'] ** 2
    mpa = {'a pivot': rod * o['offset_mm'] / (math.pi * o['pivot_mm'] ** 3 / 32.0), 'a crank beside its hub': rod * (o['crank_mm'] - o['hub_mm']) / (o['crank_t_mm'] * o['crank_wide_mm'] ** 2 / 6.0),
           'the shaft': 16.0 * t / (math.pi * o['shaft_mm'] ** 3), 'the pin across the shaft': t / o['shaft_mm'] / (math.pi / 4.0 * o['pin_mm'] ** 2), 'the stop': t / o['stop_r_mm'] / (math.pi / 4.0 * o['stop_mm'] ** 2)}
    allow = {'a pivot': USE * STEEL_BOUGHT, 'a crank beside its hub': USE * y, 'the shaft': USE * SHEAR * 140.0, 'the pin across the shaft': USE * SHEAR * STEEL_BOUGHT, 'the stop': USE * SHEAR * STEEL_BOUGHT}
    why = ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]] + (['a rod buckles at %.0f N and is pushed with %.0f' % (buckles, rod)] if rod > 0.5 * buckles else [])
    return dict(ok=not why, why=why, rod_n=rod, buckles_n=buckles, mpa=mpa)


def lighter(o):
    need = {'arm', 'works_nm', 'hand_mm', 'shift_mm', 'tilt_nm', 'torque_nm', 'back_left_mm', 'pair_n', 'holder_left_mm', 'ring_mm', 'hole_mm', 'elbow_torque_nm', 'shaft_mm', 'bore_mm', 'wrist_nm',
            'metal', 'factor'}
    if set(o) != need or not o['arm'].get('ok') or o['bore_mm'] >= o['shaft_mm']:
        raise ValueError('arm_brackets: lighter states %s' % ', '.join(sorted(need)))
    y, _, e = _metal(o['metal'])
    a, f = o['arm'], o['factor']
    s = _box(a['wide_mm'], a['deep_mm'], o['back_left_mm'], a['side_mm'], a['cover_mm'])      # the thin back all over: its thick edges and flange left out
    m, t, w = f * o['tilt_nm'] * 1e3, f * o['torque_nm'] * 1e3, o['works_nm'] * 1e3
    in_plane, twist = t * (a['wide_mm'] / 2.0) / s['iy'], m / (2.0 * s['ring'] * min(o['back_left_mm'], a['side_mm'], a['cover_mm']))
    long_ = abs(a['solids']['back'][1][0])
    shift = max(w * long_ / (e * s['ix']), w * long_ / (e / 2.66 * s['j'])) * o['hand_mm'] + w * long_ ** 2 / (2.0 * e * s['ix'])
    r0, r1, h = o['hole_mm'] / 2.0, o['ring_mm'] / 2.0, o['holder_left_mm']
    d, b = o['shaft_mm'], o['bore_mm']
    mpa = {'the box': max(m * s['far'] / s['ix'] + in_plane, math.hypot(in_plane, math.sqrt(3.0) * twist)),
           'the holder\'s ring': o['pair_n'] / 2.0 / ((r1 - r0) * h) + f * o['elbow_torque_nm'] * 1e3 / 4.0 / (h * (r1 - r0) ** 2 / 6.0), 'the bored shaft': 16.0 * f * o['wrist_nm'] * 1e3 * d / (math.pi * (d ** 4 - b ** 4))}
    allow = {k: USE * y for k in mpa}
    allow['the bored shaft'] = USE * SHEAR * 140.0
    why = ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]] + (['the hand moves %.2f mm, %.2f allowed' % (shift, o['shift_mm'])] if shift > o['shift_mm'] else [])
    return dict(ok=not why, why=why, mpa=mpa, shift_mm=shift)


def edges(o):
    if set(o) != {'arm', 'tilt_nm', 'long_mm', 'flange_mm', 'end_mm', 'metal', 'factor'} or not o['arm'].get('ok') or o['long_mm'] <= 2.0 * o['end_mm']:
        raise ValueError('arm_brackets: edges state arm, tilt_nm, long_mm, flange_mm, end_mm, metal, factor')
    y, _, _ = _metal(o['metal'])
    a = o['arm']
    flow = o['factor'] * o['tilt_nm'] * 1e3 / (2.0 * a['section']['ring'])      # N along each mm of every edge, all of the tilt as twist
    thin = min(a['side_mm'], o['flange_mm'])
    run = o['long_mm'] - 2.0 * o['end_mm']
    for n in range(3, 60):                                          # the fewest that do
        pitch = run / (n - 1)
        each = flow * o['long_mm'] / n
        mpa = {'an M4': each / M4_AREA, 'a hole of the thinner sheet': each / (4.0 * thin)}
        allow = {'an M4': USE * SHEAR * LAP_YIELD, 'a hole of the thinner sheet': USE * y}
        if all(v <= allow[k] for k, v in mpa.items()) and pitch <= 40.0:      # and no sheet of 2 to 3 mm left free over more than 40
            return dict(ok=True, why=[], flow_n_mm=flow, screws=n, pitch_mm=pitch, each_n=each, mpa=mpa, places_mm=[o['end_mm'] + i * pitch for i in range(n)])
    return dict(ok=False, why=['no row of screws will do'])


def rail_cradle(o):
    need = {'kg', 'push_n', 'tilt_nm', 'torque_nm', 'body_mm', 'air_mm', 'cheek_mm', 'high_mm', 'long_mm', 'saddle_mm', 'rails_mm', 'carriages_mm', 'rods_mm', 'rod_mm', 'hole_mm', 'screw_mm', 'edge_mm', 'carriage_n', 'carriage_basis',
            'metal', 'factor'}
    if set(o) != need or not o['carriage_basis'] or o['factor'] < 1 or o['screw_mm'] not in (4.0, 5.0, 6.0) or min(o[k] for k in need - {'carriage_basis', 'metal'}) <= 0:
        raise ValueError('arm_brackets: a cradle states %s' % ', '.join(sorted(need)))
    y, rho, _ = _metal(o['metal'])
    f, area = o['factor'], {4.0: 8.78, 5.0: 14.2, 6.0: 20.1}[o['screw_mm']]
    m, t, w = f * o['tilt_nm'] * 1e3, f * o['torque_nm'] * 1e3, f * o['kg'] * 9.80665
    inside = o['body_mm'] + o['air_mm']                              # the cheeks' inner faces, from the axis
    across, up = 2.0 * inside + o['cheek_mm'], o['high_mm'] - 2.0 * o['edge_mm']      # between the screws, one way and the other
    screw = m / min(across, up) / 2.0 / area, math.hypot(t / 2.0 / math.hypot(across, up), (w + f * o['push_n']) / 4.0) / area / SHEAR
    plate = None
    rod = m / o['rods_mm']
    wide = (o['high_mm'] - o['hole_mm']) / 2.0 - o['rod_mm']         # the strip of the base plate over or under the housing's hole, bent between the cheeks
    for th in PLATES:
        if rod * max(across, up) / 4.0 / (wide * th * th / 6.0) <= USE * y:
            plate = th
            break
    # the cheeks as beams from the saddle: at the base plate the tilt and the torque come in, as forces up and down in the two of them
    cheek = (m / 2.0 + t / across * o['long_mm'] / 2.0) / (o['cheek_mm'] * (o['high_mm'] / 2.0) ** 2 / 6.0)
    each = m / 2.0 / min(o['carriages_mm'], o['rails_mm']) + t / 2.0 / o['rails_mm'] + (w + f * o['push_n']) / 4.0      # the hardest pressed of four, all of it as if it met there
    over = (o['rails_mm'] - across) / 2.0                             # the saddle reaches out past the cheeks to the rails
    saddle = 2.0 * each * max(over, 0.0) / (o['long_mm'] * 0.5 * o['saddle_mm'] ** 2 / 6.0)
    mpa = {'a screw in the cheek\'s edge': math.hypot(*screw), 'the cheek': cheek, 'the saddle': saddle}
    allow = {'a screw in the cheek\'s edge': USE * LAP_YIELD, 'the cheek': USE * y, 'the saddle': USE * y}
    why = ['%s: %.0f MPa, %.0f allowed' % (k, v, allow[k]) for k, v in mpa.items() if v > allow[k]]
    if plate is None:
        why.append('no base plate will do')
    if each > o['carriage_n']:
        why.append('a carriage bears %.0f N, %.0f allowed' % (each, o['carriage_n']))
    if o['cheek_mm'] < 2.0 * o['screw_mm']:
        why.append('a cheek of %.0f is too thin for M%.0f in its edge' % (o['cheek_mm'], o['screw_mm']))
    wide_ = 2.0 * (inside + o['cheek_mm'])
    kg = ((plate or 0.0) * (wide_ * o['high_mm'] - math.pi / 4.0 * o['hole_mm'] ** 2) + 2.0 * o['cheek_mm'] * o['long_mm'] * o['high_mm'] * 0.65 + o['saddle_mm'] * o['long_mm'] * (o['rails_mm'] + 40.0)) * rho * 1e-9
    return dict(ok=not why, why=why, mpa=mpa, plate_mm=plate, plate_size_mm=(wide_, o['high_mm']), screws_mm=(across, up), carriage_n=each, inside_mm=inside, kg=kg, saddle_size_mm=(o['long_mm'], o['rails_mm'] + 40.0))


def base_plate(o):
    if set(o) != {'size_mm', 'thick_mm', 'hole_mm', 'rods_mm', 'rods_deg', 'rod_mm', 'bolts_mm', 'bolt_mm', 'tilt_nm', 'torque_nm', 'metal', 'factor'} or o['factor'] < 1 or o['rods_deg'] not in (0, 45):
        raise ValueError('arm_brackets: a base plate states size_mm, thick_mm or None, hole_mm, rods_mm, rods_deg (0 or 45), rod_mm, bolts_mm, bolt_mm, tilt_nm, torque_nm, metal, factor')
    y, rho, _ = _metal(o['metal'])
    s, a = o['size_mm'], o['rods_mm'] / 2.0
    # bolts in the corners; rods on the middles of the sides, the farthest from them, or beside them on the diagonals
    d = a / math.sqrt(2.0)
    rods = [(d, d), (-d, d), (-d, -d), (d, -d)] if o['rods_deg'] else [(a, 0.0), (0.0, a), (-a, 0.0), (0.0, -a)]
    bolts = [(i * o['bolts_mm'] / 2.0, j * o['bolts_mm'] / 2.0) for i in (-1, 1) for j in (-1, 1)]
    why = []
    if max(p[0] for p in rods) + o['rod_mm'] / 2.0 + 2.0 > s / 2.0 or o['bolts_mm'] / 2.0 + o['bolt_mm'] / 2.0 + 2.0 > s / 2.0:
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
    if o['rods_deg']:
        # the worst tilt is about a diagonal: one rod gives all of it to the bolt outside it, taken as a cantilever as wide as the load spreads at 45 degrees (safe side: the neighbours help)
        wide, bend = 2.0 * near - o['rod_mm'], rod * near
    rows = []
    for t in ([o['thick_mm']] if o['thick_mm'] else PLATES):
        mpa = bend / (wide * t * t / 6.0)
        w = why + (['bends with %.0f MPa beside a rod, %.0f allowed' % (mpa, USE * y)] if mpa > USE * y else [])
        area = s * s - math.pi / 4.0 * (o['hole_mm'] ** 2 + 4 * o['rod_mm'] ** 2 + 4 * o['bolt_mm'] ** 2)
        rows.append(dict(thick_mm=t, hole_mm=o['hole_mm'], mpa=mpa, ok=not w, why=w, kg=area * t * rho * 1e-9, rods=rods, bolts=bolts, bolt_pull_n=pull, bolt_side_n=side, rod_n=rod))
        if not w:
            break
    return rows[-1]
