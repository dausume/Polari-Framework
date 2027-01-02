"""
@module robot_mounts.custom.offset_head

A FLAT HEAD FOR SCREWS NO STRAIGHT SCREWDRIVER REACHES (2027-01-02: 12 screws of Bill the Bootstrap Mill, in a pocket 29 wide and inside two sensor mounts). Three spur gears side by side between two plates: the screwdriver stands BESIDE the screw, parallel to it, and the
head reaches in. Bevel gears in a head as small would see some 1000 MPa at the 10 N m of an M6; spur gears a third of that.

  lay_out(...)     sizes: how far beside, how high, how wide at the screw and at the middle gear
  strength(...)    teeth, bushes, the middle gear's pin and the bit at a torque; margin of each
  envelope(...)    the head and the screwdriver behind it as ao_screw_sides.beside takes them
  outlines(...)    the three gears' outlines in mesh, by mech_gearbox's gear generator, for drawing
ONE TO ONE AND THE SAME WAY ROUND: the middle gear only hands on. What the screw asks, the screwdriver gives; nothing is left that would turn the head itself, so it needs a loose stop on the screwdriver's nose, no arm.
Hand formulas (Lewis; the gear rows' own check is mech_gearbox's). NOT here: wear, shock, grease, dirt, the stop on the nose, how the bit is changed. mm, N m, MPa; pure.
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


def envelope(tool, h=None, gap_mm=5.0, step=2.0):
    """tool: [(radius, from, to)] of the screwdriver, from its front on. The case is a bar with round ends, as wide as the end gears ask, and a round belly at the middle gear; the bar drawn as circles a step apart"""
    q = lay_out(h)
    out, x = [], 0.0
    while x <= q['beside_mm'] + 1e-9:
        out.append((q['end_r'], 0.0, q['high_mm'], x))
        x += step
    # the ears of the two case screws, on the screwdriver's half: a circle round them both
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
