"""
@module shelving.custom.rope_drum

THE ROPE DRUM OF A HOIST, on the output flange of one of our drive units (econ's joint 1 unit: disc 47 across, six M5 and three 6 mm pins on 32), with the pad brake's disc on its other end. One cup milled from a block:
floor on the flange, its screws reached from inside the cup, a lip that keeps the rope off the drive, the rope in one layer round the wall, the disc screwed on the rim as the other lip. No lathe is asked for.

  size(order, r_mm, falls)  one drum -> dict(ok, why, lifts_kg, rope_n, turns, long_mm, ...)
  build(order)              all radii and falls asked for -> dict(front: those that no other beats in lifts_kg and hook speed, refused)
      order dict(torque_nm (of the unit, one motor failed), speed_rad_s (its fastest), travel_mm (of the hook), radii_mm, falls [..], rope_mm, rope_breaks_n, rope_basis, bend_least (drum over rope across, at least), dead (turns that
      stay on), loss (a sheave's, heavy_lift), block_kg, out_mm (the rope may pull so far in front of the flange face), wall_mm, metal, factor)
A thin drum pulls harder and slower. But it needs more turns, so the rope runs out farther from the bearing; it bends the rope sharper; and the flange's screws no longer fit inside it. mm, N, N m, kg; pure. Nothing made.
"""
import math

from shelving.custom import arm_brackets as AB
from shelving.custom import heavy_lift as H

LIP, FLOOR, PITCH, DISC_SCREW = 3.0, 8.0, 1.1, 4.0                  # the lip by the drive, the floor under the screws, turns so many rope thicknesses apart, M4 in the rim
INSIDE = 16.0 + 4.25 + 1.0                                          # least inner radius: the flange's screws on 32, half an M5 head, air


def size(o, r, falls):
    y, rho, _ = AB._metal(o['metal'])
    d = o['rope_mm']
    body = r - d / 2.0
    turns = o['travel_mm'] * falls / (2.0 * math.pi * r) + o['dead']
    zone = math.ceil(turns) * d * PITCH + d / 2.0
    far = LIP + zone
    pull = o['torque_nm'] * 1e3 / r
    _, part = H.tackle(pull, falls, o['loss'])
    load = min(pull / part / H.STATIC, o['rope_breaks_n'] / H.ROPE / part)
    rope = load * part
    press = o['factor'] * rope / (d * PITCH * o['wall_mm'])         # the rope squeezes each ring of the wall
    inner = body - o['wall_mm']
    why = [w for w, bad in (('the flange\'s screws do not go into it: %.1f inside, %.1f asked' % (inner, INSIDE), inner < INSIDE), ('the rope runs out to %.0f mm, %.0f allowed' % (far, o['out_mm']), far > o['out_mm']),
                            ('it bends the rope over %.0f times its thickness, %.0f asked' % (2 * r / d, o['bend_least']), 2 * r / d < o['bend_least']), ('the wall bears %.0f MPa' % press, press > AB.USE * y),
                            ('it does not lift its own block', load / H.G <= o['block_kg']), ('a wall of %.1f is too thin for M4 in its rim' % o['wall_mm'], o['wall_mm'] < 2.0 * DISC_SCREW)) if bad]
    kg = (math.pi * (body ** 2 - inner ** 2) * (far - LIP) + math.pi * (r + d) ** 2 * LIP + math.pi * inner ** 2 * FLOOR) * rho * 1e-9
    return dict(ok=not why, why=why, r_mm=r, falls=falls, lifts_kg=load / H.G - o['block_kg'], hook_mm_s=o['speed_rad_s'] * r / falls, rope_n=rope, turns=turns, long_mm=far, body_mm=body, inner_mm=inner, lip_mm=r + d, press_mpa=press, kg=kg,
                rim_mm=(body + inner) / 2.0, rope_long_mm=turns * 2.0 * math.pi * r)


def build(o):
    need = {'torque_nm', 'speed_rad_s', 'travel_mm', 'radii_mm', 'falls', 'rope_mm', 'rope_breaks_n', 'rope_basis', 'bend_least', 'dead', 'loss', 'block_kg', 'out_mm', 'wall_mm', 'metal', 'factor'}
    if set(o) != need or not o['rope_basis'] or not o['radii_mm'] or not o['falls'] or min(o['radii_mm']) <= o['rope_mm'] or min(o['falls']) < 1 or o['dead'] < 2 or o['factor'] < 1:
        raise ValueError('rope_drum: an order states %s; two dead turns or more; where the rope\'s strength is from' % ', '.join(sorted(need)))
    rows = [size(o, r, n) for r in o['radii_mm'] for n in o['falls']]
    good = [r for r in rows if r['ok']]
    front = [r for r in good if not any(q is not r and q['lifts_kg'] >= r['lifts_kg'] and q['hook_mm_s'] >= r['hook_mm_s'] and (q['lifts_kg'], q['hook_mm_s']) != (r['lifts_kg'], r['hook_mm_s']) for q in good)]
    return dict(fits=bool(good), front=sorted(front, key=lambda r: -r['lifts_kg']), refused=[r for r in rows if not r['ok']],
                not_checked=['how the rope\'s end is held', 'that the turns lie side by side: the wall is smooth, no groove', 'rope life', 'the disc\'s screws when the pads bite hard', 'balance and run-out', 'the milling: wall and cup are as deep as the drum is long, a long cutter'])
