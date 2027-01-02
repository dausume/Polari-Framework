"""
@module robot_mounts.custom.offset_head

A FLAT HEAD FOR SCREWS NO STRAIGHT SCREWDRIVER REACHES (2027-01-02: 12 screws of Bill the Bootstrap Mill, in a pocket 29 wide and inside two sensor mounts). Three spur gears side by side between two plates: the screwdriver stands BESIDE the screw, parallel to it, and the
head reaches in. Bevel gears in a head as small would see some 1000 MPa at the 10 N m of an M6; spur gears a third of that.

  lay_out(...)     sizes: how far beside, how high, how wide at the screw and at the middle gear
  strength(...)    teeth, bushes, the middle gear's pin and the bit at a torque; margin of each
  envelope(...)    the head and the screwdriver behind it as ao_screw_sides.beside takes them
  cup(...)         the sprung cup on the bit that carries a screw in: grip, stress, how far the screw's tip hangs off, the press that lets the bit find its recess
  stop(...)        the snap-on stop between head and screwdriver: what its three hooks must hold, what they hold, the pull to take it off
  lasts(...)       fatigue of cup and hooks, bent at every screw and every change of head
  outlines(...)    the three gears' outlines in mesh, by mech_gearbox's gear generator, for drawing
ONE TO ONE AND THE SAME WAY ROUND: the middle gear only hands on. What the screw asks, the screwdriver gives; nothing is left that would turn the head itself, so no arm against turning. BUT the press on the bit acts 50 beside the screwdriver and wants to tip the head: the stop must hold that.
Hand formulas (Lewis; the gear rows' own check is mech_gearbox's). NOT here: wear, shock, grease, dirt, how the bit is changed by itself. How the screwdriver knows the head is on and keeps to its 10 N m: offset_head_guard. mm, N m, MPa; pure.
"""
import math

#: Lewis form factor, 20 degrees, full depth teeth (the usual table of machine design books)
LEWIS = {14: 0.277, 15: 0.290, 16: 0.296, 17: 0.303, 18: 0.309, 19: 0.314, 20: 0.322, 22: 0.331, 24: 0.337, 26: 0.346, 30: 0.359}
HEX_CORNERS = 7.33                                                   # 1/4 inch hexagon over its corners
#: the head as drawn. shift: the outer teeth stand a tenth of a module further out, the middle ones as much further in: 16 teeth would be undercut else; the distance stays
HEAD = dict(module_mm=1.25, shift=0.1, outer=16, middle=24, face_mm=10.0, plate_mm=4.0, play_mm=0.5, wall_mm=1.0, tip_gap_mm=0.25, journal_d=11.0, pin_d=8.0, bit_long=25.0, bit_in=14.0)
#: ears for the two M3 that hold the lid: short of the screwdriver's axis, to each side, radius
EAR = (9.0, 14.6, 3.6)
#: what the materials bear, ASSUMED until chosen from the material rows: gear steel, hardened; bronze, slowly turning; a good bit
BEARS = dict(tooth_mpa=600.0, bush_mpa=40.0, pin_mpa=500.0, bit_mpa=1800.0)

#: socket head cap screws, ISO 4762: head across (least and most, knurled or plain), head high, recess across flats, recess deep at least; tip: across the screw's pointed end, ASSUMED 0.8 of the thread
SCREWS = {'M6': dict(d=6.0, dk=(9.78, 10.22), k=6.0, s=5.0, t=3.0, tip=4.8, bit_play=0.19, hole=7.0), 'M4': dict(d=4.0, dk=(6.78, 7.22), k=4.0, s=3.0, t=2.0, tip=3.2, bit_play=0.14, hole=4.5)}
#: the cup turns FREELY on a round neck of the bit, under the hexagon's shoulder, kept by a wire ring: one fixed to the bit would turn the screw along and the bit never find its recess (174 N of press for an M6, computed). Fingers cut from a thin tube of spring steel, a lip inside at their ends. off_lid: free under the lid; base: its ring on the neck; neck_d, groove, wire: of the bit's neck and the ring; above_seat: how far it stays off the seat; flare: below the lip the fingers bend outward by so much, over the same height, to find a screw's head; under: how much narrower than the smallest head
CUP = dict(wall_mm=0.28, fingers=20, slit_mm=0.4, neck_d=5.9, groove_mm=0.25, wire_mm=0.5, off_lid_mm=0.5, base_mm=3.0, above_seat_mm=1.0, lip_mm=1.0, flare_mm=0.7, under_mm=0.1, room_mm=0.15, bears_mpa=1000.0)
#: the stop: a round plate on the head (saddle) against a ring on the screwdriver's nose; three leaf hooks reach over the ring into its groove, two pins fall into two of its holes
STOP = dict(plate_r=34.0, plate_mm=5.0, ring_r=32.8, ring_mm=8.0, ring_bore_r=14.0, hooks_deg=(0.0, 120.0, 240.0), leaf_mm=0.5, leaf_wide=16.0, groove_mm=0.4, groove_at_mm=6.0, off_deg=30.0, on_deg=20.0, foot_mm=8.0, foot_low_mm=2.2, pin_d=3.0, pin_r=22.0, pin_in=5.0, pin_holes=24, bears_mpa=1000.0)
STEEL_E = 200000.0


def lay_out(h=None):
    h = dict(HEAD, **(h or {}))
    m, r1, r2 = h['module_mm'], h['module_mm'] * h['outer'] / 2.0, h['module_mm'] * h['middle'] / 2.0
    root = r1 - (1.25 - h['shift']) * m
    out = dict(beside_mm=2.0 * (r1 + r2), between_mm=r1 + r2, high_mm=h['face_mm'] + 2.0 * (h['plate_mm'] + h['play_mm']), end_r=r1 + m * (1.0 + h['shift']) + h['tip_gap_mm'] + h['wall_mm'], middle_r=r2 + m * (1.0 - h['shift']) + h['tip_gap_mm'] + h['wall_mm'], bit_out_mm=h['bit_long'] - h['bit_in'], rim_mm=root - HEX_CORNERS / 2.0, journal_wall_mm=(h['journal_d'] - HEX_CORNERS) / 2.0)
    if out['rim_mm'] < 1.2 * m:
        raise ValueError('offset_head: %.1f mm between the bit\'s hole and the teeth, %.1f are wanted' % (out['rim_mm'], 1.2 * m))
    if h['journal_d'] > 2.0 * root:
        raise ValueError('offset_head: the journal is wider than the gear\'s root')
    #: how thick a wall beside the screw, measured from the screw's axis, may still lie between head's end and the middle gear's case
    return dict(out, past_r=out['between_mm'] - out['middle_r'])


def strength(nm, flats, h=None, bears=None):
    """nm at the screw; flats: of the bit's own hexagon (M6: 5)"""
    h, b = dict(HEAD, **(h or {})), dict(BEARS, **(bears or {}))
    m = h['module_mm']
    f = nm * 1000.0 / (m * h['outer'] / 2.0)
    side = f / math.cos(math.radians(20.0))
    o = dict(tooth_n=f, outer_tooth=f / (h['face_mm'] * m * LEWIS[h['outer']]), middle_tooth=f / (h['face_mm'] * m * LEWIS[h['middle']]), journal_mpa=side / 2.0 / (h['journal_d'] * h['plate_mm']), pin_bush_mpa=2.0 * f / (h['pin_d'] * h['face_mm']))
    # the middle gear is pushed the same way by both neighbours; what presses it sideways cancels
    o['pin_bend_mpa'] = 2.0 * f * (h['face_mm'] + 2.0 * h['play_mm'] + h['plate_mm']) / 8.0 / (math.pi * h['pin_d'] ** 3 / 32.0)
    o['bit_mpa'] = math.sqrt(3.0) * nm * 1000.0 / (0.188 * flats ** 3)
    o['margins'] = dict(outer_tooth=b['tooth_mpa'] / o['outer_tooth'], middle_tooth=b['tooth_mpa'] / o['middle_tooth'], journals=b['bush_mpa'] / o['journal_mpa'], pin_bush=b['bush_mpa'] / o['pin_bush_mpa'], pin=b['pin_mpa'] / o['pin_bend_mpa'], bit=b['bit_mpa'] / o['bit_mpa'])
    o['margin'] = min(o['margins'].values())
    return o


def cup(size, long_mm, c=None, h=None, friction=(0.1, 0.2), spare=3.0):
    """size of SCREWS, long_mm of the screw. grip_n: what pulls it out, least (thinnest head, low friction) and most. neck_mpa: twist of the neck for each N m. sag_mm: the tip's hang from the bit's play in the recess, about the lip. press_n: the press on the screw's seat in the tray at which the seat holds the screw while the bit turns on it until it falls in, the cup's push on its shoulder dragging along; uneven: how much more slippery than the bit's end the tray's seat may be at most (line it with rubber).
    enters_mm: how far off the bit may be for the tip to go into the hole of the first part, aimed half the sag high"""
    s, c, q = SCREWS[size], dict(CUP, **(c or {})), lay_out(h)
    stands = q['bit_out_mm'] - s['t']
    root, lip = c['off_lid_mm'] + c['base_mm'], stands + s['k'] - c['above_seat_mm']
    L, r_in = lip - c['lip_mm'] / 2.0 - root, s['dk'][1] / 2.0 + c['room_mm']
    r, t = r_in + c['wall_mm'] / 2.0, c['wall_mm']
    a = math.pi / c['fingers'] - c['slit_mm'] / 2.0 / r                # half the angle a finger spans
    mid = r * math.sin(a) / a
    i = r ** 3 * t * (a + math.sin(a) * math.cos(a) - 2.0 * math.sin(a) ** 2 / a) + 2.0 * a * r * t ** 3 / 12.0
    far = max(r + t / 2.0 - mid, mid - (r - t / 2.0) * math.cos(a))
    k = 3.0 * STEEL_E * i / L ** 3
    bore = s['dk'][0] / 2.0 - c['under_mm']
    bend = [d / 2.0 - bore for d in s['dk']]
    push = [k * b for b in bend]
    grip = [c['fingers'] * p * f for p, f in zip(push, friction)]
    kg = 7.85e-6 * math.pi / 4.0 * (s['dk'][1] ** 2 * s['k'] + s['d'] ** 2 * long_mm)
    lever = s['k'] - c['above_seat_mm'] - c['lip_mm'] / 2.0          # from the head's top to the lip
    sag = s['bit_play'] / 2.0 / lever * (long_mm + s['k'] - lever)
    f = sum(friction) / 2.0                                            # seat and bit rub alike; their radii differ
    seat_r, bit_r = (s['dk'][0] + 1.1 * s['d']) / 4.0, s['s'] / 3.0 ** 0.5
    net = f * (seat_r - bit_r)
    return dict(stands_mm=stands, root_mm=root, lip_mm=lip, finger_mm=L, r_in=r_in, r_out=r_in + t, flare_r=r_in + t + c['flare_mm'], bore_r=bore, push_n=push, grip_n=grip, mpa=push[1] * L * far / i, margin=c['bears_mpa'] / (push[1] * L * far / i), kg=kg, holds_g=grip[0] / (kg * 9.80665), sag_mm=sag,
                enters_mm=(s['hole'] - s['tip']) / 2.0 - sag / 2.0, press_n=grip[1] * friction[1] * (c['neck_d'] / 2.0 + HEX_CORNERS / 2.0) / 2.0 / net, uneven=seat_r / bit_r, neck_mpa=16.0 * 1000.0 / (math.pi * (c['neck_d'] - 2.0 * c['groove_mm']) ** 3), ok=c['flare_mm'] < c['above_seat_mm'] and s['s'] * 2.0 / 3.0 ** 0.5 < c['neck_d'] and c['bears_mpa'] > push[1] * L * far / i and grip[0] > spare * kg * 9.80665)


def stop(press_n, pull_n, kg, lost=0.1, nm=10.0, behind_n=1.2, s=None, h=None, friction=(0.1, 0.2), shake=2.0):
    """press_n at the screw, pull_n when the cup lets go of the screw, kg of head and plate (its middle taken at the middle gear), shake: times its weight, head hanging or standing. lost: share of the torque nm the gears lose, which alone turns the head: the pins take it.
    behind_n: springs (and a solenoid that tries the shut gear) pushing the pins out, shared by the hooks.
    The plate tips over its rim; a hook only pulls. Beside the rim nearest the screw the far hook holds alone; for a pull the two near ones together"""
    s, q = dict(STOP, **(s or {})), lay_out(h)
    R, b = min(s['plate_r'], s['ring_r']), q['beside_mm']
    w = shake * kg * 9.80665
    at = [s['ring_r'] * math.cos(math.radians(a)) for a in s['hooks_deg']]      # along the line from screw to screwdriver, away from the screw counted up
    far, near = max(at), min(at)
    need_press = max(0.0, press_n * (b - R) + w * (R - q['between_mm'])) / (far + R)
    need_pull = (pull_n * (b + R) + w * (q['between_mm'] + R)) / (sum(1 for a in at if a < near + 1e-6) * (R - near))
    need_press, need_pull = (v + behind_n / len(at) for v in (need_press, need_pull))
    L = s['plate_mm'] + s['groove_at_mm']
    i = s['leaf_wide'] * s['leaf_mm'] ** 3 / 12.0
    side = 3.0 * STEEL_E * i * s['groove_mm'] / L ** 3
    slope = lambda deg, f: math.tan(math.radians(deg) + math.atan(f))
    holds, off, on = side * slope(s['off_deg'], friction[0]), side * slope(s['off_deg'], friction[1]), side * slope(s['on_deg'], friction[1])
    mpa = 1.5 * STEEL_E * s['leaf_mm'] * s['groove_mm'] / L ** 2
    return dict(need_press_n=need_press, need_pull_n=need_pull, holds_n=holds, margin=holds / max(need_press, need_pull), off_n=off * len(at), on_n=on * len(at), leaf_mpa=mpa, leaf_margin=s['bears_mpa'] / mpa, pin_n=lost * nm * 1000.0 / (2.0 * s['pin_r']), step_deg=360.0 / s['pin_holes'], hole_wall_mm=2.0 * s['pin_r'] * math.sin(math.pi / s['pin_holes']) - s['pin_d'])


def lasts(mpa, strength_mpa=1700.0, surface=0.8, sure=0.8, edge=1.3):
    """a leaf bent from rest to mpa and back, without end: margin by Goodman's line. Hardened strip of strength_mpa; its endurance half of that (no more than 700), less for surface, for being sure and for a stamped edge: all ASSUMED, textbook factors, no test of ours"""
    half = mpa / 2.0
    endures = min(700.0, 0.5 * strength_mpa) * surface * sure
    return 1.0 / (edge * half / endures + half / strength_mpa)


def carrying(size, long_mm=0.0, h=None):
    """what hangs under the head besides the bit, as envelope gives the rest: cup and, with long_mm, the screw in it"""
    s, c = SCREWS[size], cup(size, max(long_mm, 1.0), h=h)
    out = [(c['r_out'] + 0.3, -c['lip_mm'], 0.0, 0.0), (c['flare_r'] + 0.3, -c['lip_mm'] - CUP['flare_mm'], -c['lip_mm'] + 0.5, 0.0)]
    return out + ([(s['dk'][1] / 2.0, -c['stands_mm'] - s['k'], 0.0, 0.0), (s['d'] / 2.0, -c['stands_mm'] - s['k'] - long_mm, 0.0, 0.0)] if long_mm else [])


def envelope(tool, h=None, gap_mm=5.0, step=2.0):
    """tool: [(radius, from, to)] of the screwdriver, from its front on. The case is a bar with round ends, as wide as the end gears ask, and a round belly at the middle gear; the bar drawn as circles a step apart"""
    q = lay_out(h)
    out, x = [], 0.0
    while x <= q['beside_mm'] + 1e-9:
        out.append((q['end_r'], 0.0, q['high_mm'], x))
        x += step
    # the ears of the two case screws, on the screwdriver's half: a circle round them both
    # the feet of the stop's hooks hang a little under its plate, beside the case
    out.append((math.hypot(STOP['ring_r'] + 0.1 + STOP['leaf_mm'], STOP['leaf_wide'] / 2.0), q['high_mm'] - STOP['foot_low_mm'], q['high_mm'] + gap_mm, q['beside_mm']))
    return out + [(q['middle_r'], 0.0, q['high_mm'], q['between_mm']), (math.hypot(EAR[0], EAR[1]) + EAR[2], 0.0, q['high_mm'], q['beside_mm'])] + [(r, q['high_mm'] + gap_mm + lo, q['high_mm'] + gap_mm + hi, q['beside_mm']) for r, lo, hi in tool]


def outlines(h=None, clear_mm=0.04):
    """-> [(name, centre x, outline)], in mesh: a tooth of the middle gear in a gap of each neighbour"""
    from mech_gearbox.custom import gear_generator as GG
    h, out = dict(HEAD, **(h or {})), []
    a = lay_out(h)['between_mm']
    for name, z, x in (('outer', h['outer'], 0.0), ('middle', h['middle'], a), ('outer', h['outer'], 2.0 * a)):
        turn = 0.0 if name == 'middle' else 180.0 / z
        g, why = GG.member(z, h['module_mm'], shift=-h['shift'] if name == 'middle' else h['shift'], face_width_mm=h['face_mm'], fit_clearance_mm=clear_mm, center=(x, 0.0), rotation_deg=turn)
        if g is None:
            raise ValueError('offset_head: %s' % why)
        out.append((name, x, g['outline']))
    return out
