"""
@module shelving.custom.bench_frame

THE FRAME OF A BENCH: slotted aluminium bars that carry the top and hold the drawer cabinets off the ground, so that the cabinets carry only themselves (econ's search 2026-12-31: cabinets are at most 590
high on our laser, a bench is 900). Dustin the same day: above a certain size "dedicated shelving where the top of the shelving is the assembly space".

  build(order, stock)    -> dict(fits, best, others, why_not, not_checked): bar and bracing chosen, the lightest of each kind, lightest first
  order   dict(bays_mm [clear width between the legs, for each cabinet], deep_mm (of the frame, front to back), high_mm (upper side of the frame), lift_mm (upper side of the bars the cabinets stand on),
          cabinet_kg [each, full], top_kg (the top and what lies on it, spread), press_n (a press or a leaning person, anywhere on the top), push_n (sideways, at the top), sway_mm (allowed for that push),
          sag_mm (allowed of the top's bars), load_factor, machines [..., may be empty], place_mm, hz_least (or None))
          and, if the bench must be held to the floor, anchor_n: the pull along its far edge, all of it, as the search finds it; then every ground rail gets two holes for floor anchors, and rail and leg are
          judged for that pull

  MACHINES (Dustin 2026-12-31: the bench "will likely need to account for both ... and also dealing with the load of robotic arms and gantries if it is being used as the assembly or [orc]hestrator bench").
  Each: dict(name, kg (all of it, on the top), moving_kg, reach_mm, held_kg, jolt_n (the hardest it pushes on its mount, speeding up or
  stopping; NOT moving weight times the tip's acceleration: links near the base hardly move), jam_n (its lasting push at
  full torque against something that does NOT stand on the bench), shares_top (True: what it works on stands on the
  SAME top)). Two cases, for people and moving machines do not work at the same time (the doorway is locked while arms move):
    a person   leans and pushes while every machine stands there with its weight and its arm stretched out, and the strongest of them is jammed against something beside the bench and still presses
    machines   all of them speed up at once, the same way; a sudden push moves the frame twice as far as a slow one, then it rings
  A PERSON ASKS WHETHER IT IS STRONG, A MACHINE WHETHER IT STAYS PUT: machines_sway_mm must stay within place_mm when a machine works on something that does NOT stand on the same top. When arm, jig and
  parts share one top they sway together, so it is only told, not judged. hz: how fast the loaded frame rings; well above the machine's own pace is good, hz_least states how much is wanted.

  FRAME   legs in pairs, front and rear, one pair more than there are cabinets; under each pair a rail along the ground; bars front and rear under the top and under the cabinets in every bay; bars front to
          back at the top and at the lift in every pair.
  BRACES  none, or two crossed steel wires in the back of one bay and in both outer sides, where nobody reaches in. Only the pulled one works.

Legs are taken as fixed to the top bars and free to turn at the ground: slotted joints yield, so this errs to the safe side only as far as the joints hold, which is a test still owed (sample-slip-t-slot).
BARS OF TWO KINDS. Slotted aluminium: mech.custom.families.extrusion_lattice, 6063-T5 as bar_unit holds it; bought, and there is no metal saw among our tools. LAYERED PLYWOOD (econ 2026-12-31): square,
glued from strips of the 6 mm sheet, the grain along the bar, cut on our laser. A strip is at most as long as the laser's bed, so every layer has butt joints; they are staggered evenly, never two at one
place. For that the bar pays twice: everywhere it is reckoned WITHOUT ONE OUTER LAYER, as if the joint sat at the worst place, and its stress may be no more than the glue can hand past a joint to the next
layer within the distance to the next one. Its bars under the top may be TALLER than wide, from wider strips on edge: more only where the load is. mm, N, MPa, kg; pure. The loads are the caller's to state, none is assumed here.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import bar_unit as B
from shelving.custom import plywood_cabinet as PC
from shelving.custom import plywood_unit as W

G = 9.80665
#: bars by their preset name; use: share of the yield point; wire: steel, diameter, stress allowed (soft DC01's, as case_studies), stiffness
STOCK = dict(bars=('20x20-4', '30-4', '40x40-4-s10', 'plywood-6', 'plywood-8', 'plywood-10'), use=0.75, tall=(80.0, 100.0), wire=2.0, wire_mpa=105.0, wire_e=210000.0, turn=1.0)
_SEC = {}
_HOW = 'computed by econ 2026-12-31 from the maker\'s model file: arm stretched out, first joint at the full torque in its file; an upper figure for that pose, not a measured stop'
_OWN = ('econ 2026-12-31, from the MechArmJointDrive rows (arm-openarm-a-general, arm-openarm-b7-dock) and the maker\'s links less its bought motors; motors and gears SIMULATED, none built. A LOW weight: motor '
        'electronics, brakes, cords and the stronger links such drives may need are not in it')
#: arms as makers ship them, to put into an order with shares_top added. jolt_n of the OpenArm: 89 N along its swing while speeding
#: up and 56 N outward along the arm AT 5 RAD/S, at right angles: 105 N; the 56 grows with the square of the speed. NOT here: PAROL6 (5.5 kg, its moving weight is not
#: held), any gantry (no weighed one is held), a blow at top speed (some 49 J with our
#: drives), which no figure here covers. jam_n: at full reach, see arm(); of the two small arms rounded up from
#: econ's 13 and 11 N
#: reach: to the tips of our narrow tray fingers, 212 below the wrist (the maker's own end at 172, measured in his CAD; 98 as first told was wrong: econ and isle, 2026-12-31): 220 + 216 + 212. jam_n is the same torque at
#: the shoulder, so less at the longer reach
#: held_kg is the load a bench is reckoned with, on the safe side; holds_kg is what the arm really holds in its WORST pose at margin 1.3 (econ 2026-12-31, whole drive weights; plan A holds 4 in half its poses); None = not held here. B7's weights are
#: ESTIMATED like A's, and it is to be planned anew: draw and order nothing for B7 by these rows
ARMS = {'openarm-v2': dict(holds_kg=3.6, name='OpenArm v2 with the maker\'s bought drives, one arm, 2 kg held', kg=6.1, moving_kg=5.0, reach_mm=648.0, held_kg=2.0, jolt_n=round(math.hypot(89.0, 56.0), 1), jam_n=61.8, source=_HOW + ', and swinging at no more than 5 rad/s (openarm_description v2.urdf); sellers say 5.5 kg an arm'),
        'so-arm-102': dict(holds_kg=0.3, name='SO-ARM-102, 0.3 kg held', kg=0.89, moving_kg=0.71, reach_mm=414.0, held_kg=0.3, jolt_n=15.0, jam_n=15.0, source=_HOW + ' (so_arm_102.urdf); its second joint gives the larger push'),
        'openmanipulator-x': dict(holds_kg=0.5, name='OpenMANIPULATOR-X, 0.5 kg held', kg=0.70, moving_kg=0.52, reach_mm=380.0, held_kg=0.5, jolt_n=12.0, jam_n=12.0, source='weight by the maker; push with 4.1 N m, a figure still to be checked'),
        # OUR bench uses these: open source drives of our own (Dustin 2026-12-31: an OpenArm with actual open source drives weighs more)
        'openarm-own-a': dict(name='OpenArm with our own drives, plan A (4 joints), 2 kg held', holds_kg=1.1, kg=16.5, moving_kg=12.0, reach_mm=648.0, held_kg=2.0, jolt_n=5.0, jam_n=115.0, source=_OWN),
        'openarm-own-b7': dict(name='OpenArm with our own drives, plan B7 (all 7 joints), 2 kg held', holds_kg=0.4, not_yet='NOT TO BE BUILT AS IT IS: planned with its true weights it wants 19 motors and 39 kg of drives to hold 1 kg (econ 2026-12-31); it waits for a light drive for joints 5 to 7', kg=26.5, moving_kg=19.2, reach_mm=648.0, held_kg=2.0, jolt_n=7.0, jam_n=193.7, source=_OWN)}


def arm(name, shares_top, nearest_mm):
    """one arm for an order. nearest_mm: how near to its base something beside the bench can stand that it could press on; the same torque presses harder nearer in, so its jam_n (held at full reach) grows with
    reach / nearest. In the middle of a top 665 deep that is about 330. Size the frame for this; that the control limits the force in running is a second fence, no proof against a fault (econ 2026-12-31)."""
    a = ARMS[name]
    if not 0 < nearest_mm <= a['reach_mm']:
        raise ValueError('bench_frame: the nearest contact lies between 0 and the reach, %g mm' % a['reach_mm'])
    return dict({k: v for k, v in a.items() if k not in ('source', 'holds_kg', 'not_yet')}, jam_n=a['jam_n'] * a['reach_mm'] / nearest_mm, shares_top=shares_top)


#: birch plywood of 6.5 mm along its outer grain, in the plane of the sheet, characteristic: pulled, pressed, and the mean stiffness (Handbook of Finnish Plywood, table 3-2, as plywood_cabinet.SOURCE)
#: a lean, a push or a jam lasts less than a week: table 4-1 leaves 0.90 of the strength then, 0.60 for loads that stay; where both act together the shorter one's factor holds (EN 1995-1-1, 3.1.3), and what
#: stays is judged by itself as well
SHORT = 0.90
IN_PLANE = dict(pull=42.2, press=29.3, e=9844.0)


def bar(name, use=0.75):
    """-> dict(kind, size, area, i, z, e (at once), e_long (after years), allow MPa, kg_m)"""
    if (name, use) in _SEC:
        return _SEC[name, use]
    if name.startswith('plywood-'):
        n, (t, plies) = int(name.split('-')[1]), PC.KNOBS['stock']['thick']
        size, room = n * t, max(PC.KNOBS['bed_mm']) - 2 * PC.KNOBS['edge_mm']
        h = size - t                                             # one outer layer cut through
        i, gone = size * h ** 3 / 12.0, PC.LASTS / PC.SAFETY
        lap = PC.allowed(plies)['between'] * (room / n) / t      # what the glue hands over between one joint and the next, as stress in a layer
        out = dict(kind='plywood', size=size, area=size * size, i=i, z=i / (h / 2.0), e=IN_PLANE['e'], e_long=IN_PLANE['e'] / (1 + PC.SAGS_ON), allow=min(IN_PLANE['pull'] * gone, IN_PLANE['press'] * gone, lap), short=SHORT / PC.LASTS,
                   lap_mpa=lap, stagger=room / n, layers=n, strip=room, kg_m=size * size * PC.DENSITY * 1e-6)
    else:
        from mech.custom.families import extrusion_lattice as X
        spec, m = X.presets()[name]['spec'], B.MATERIALS['metal']
        s = X.build(X.FAMILY, spec, emit_equations=False)['section']
        out = dict(kind='slotted aluminium', size=float(X.SYSTEMS[spec['system']]['pitch_mm']), area=float(s['area_mm2']), i=float(min(s['ixx_mm4'], s['iyy_mm4'])), z=float(min(s['wx_mm3'], s['wy_mm3'])), e=m['e'],
                   e_long=m['e'], allow=use * m['yield_mpa'], short=1.0, kg_m=float(s['area_mm2']) * m['kg_m3'] * 1e-6)
    _SEC[name, use] = out
    return out


def taller(s, high):
    """a plywood bar of the same layers, on edge and `high`: every layer bends in its own plane, one of them is taken as cut through"""
    t = s['size'] / s['layers']
    i = (s['size'] - t) * high ** 3 / 12.0
    return dict(s, high=high, i=i, z=i / (high / 2.0), area=s['size'] * high, kg_m=s['size'] * high * PC.DENSITY * 1e-6)


def strips(cut, s, wide=None):
    """a frame's plywood bars as strips: -> (how many, whole sheets of the laser's bed). Off-cuts are used again only within one length: a little too many, never too few"""
    k, count = PC.KNOBS, 0
    for _, n, long_ in cut:
        full, rest = divmod(long_, s['strip'])
        count += n * s['layers'] * int(full)
        if rest > 1e-6:
            count += math.ceil(n * s['layers'] / max(1, math.floor((s['strip'] + k['gap_mm']) / (rest + k['gap_mm']))))
    row = math.floor((min(k['bed_mm']) - 2 * k['edge_mm'] + k['gap_mm']) / ((wide or s['size']) + k['gap_mm']))
    return count, math.ceil(count / row)


def lengths(o, b):
    """-> [(what, how many, length)]"""
    n = len(o['bays_mm'])
    deep = o['deep_mm'] - 2 * b
    out = [('rail on the ground', n + 1, o['deep_mm']), ('leg', 2 * (n + 1), o['high_mm'] - 2 * b), ('side bar at the top', n + 1, o['deep_mm']), ('side bar under the cabinets', n + 1, deep)]
    for w in sorted(set(o['bays_mm'])):
        out += [(what, 2 * o['bays_mm'].count(w), float(w)) for what in ('front and rear bar at the top', 'front and rear bar under the cabinets')]
    return out


def machines_ask(o):
    """-> dict(push_n: all speeding up at once, press_n: the heaviest pressing on one bar with its arm stretched out over it, kg)"""
    ms = o['machines']
    push, jam = sum(m['jolt_n'] for m in ms), max((m['jam_n'] for m in ms), default=0.0)
    press = max((m['kg'] * G + (m['moving_kg'] * G * m['reach_mm'] / 2.0 + m['held_kg'] * G * m['reach_mm']) / o['deep_mm'] for m in ms), default=0.0)
    return dict(push_n=push, jam_n=jam, press_n=press, kg=sum(m['kg'] for m in ms))


def anchors(o, s, n):
    """pull on the floor anchors of one edge: each pair of legs has one near each end of its ground rail. M8, the washer 24 across. The leg hands the pull to the rail through its foot: joint_n is what that joint
    must hold, in plywood layers lapped and glued or a bolt right through. -> dict(count, each_n, holes_mm (from the rail's ends), checks {what: (MPa, allowed)}, joint_n)"""
    each, wash, hole = o['anchor_n'] / (n + 1), 24.0, 9.0
    b, checks = s['size'], {}
    if s['kind'] == 'plywood':
        short = PC.SHORT_LASTS / PC.SAFETY
        checks['the washer pressed through the rail'] = (each / (math.pi * wash * b), 9.5 * short)
        checks['the rail bent beside its leg'] = (each * b / ((b - hole) * b ** 2 / 6.0), s['allow'] * s['short'])
    else:
        checks['the rail bent beside its leg'] = (each * b / s['z'], s['allow'])
    return dict(count=2 * (n + 1), each_n=each, bolt='M8', hole_mm=hole, holes_mm=1.5 * b, joint_n=each, checks=checks, ok=all(x <= y for x, y in checks.values()))


def corner(size, layers, moment, wide=None, force=0.0):
    """a leg and a bar, `size` across, their layers passing one another by turns; layers - 1 glued faces of size x wide (the bar's height, the same if None) share the moment, each twisted in its own plane, and
    the force that the bar hangs on it. The two are added as if they met at one point in one direction: on the safe side"""
    b = wide or size
    polar = size * b * (size ** 2 + b ** 2) / 12.0
    tau = (moment * math.hypot(size, b) / 2.0 / polar + force / (size * b)) / (layers - 1)
    allow = PC.PLIES[PC.KNOBS['stock']['thick'][1]]['between'] * PC.SHORT_LASTS / PC.SAFETY
    # at the edge of the lap only every other layer runs on, the fewer half of them, each bending in its own plane; butt joints are kept away from there
    wood = moment / (layers // 2 * PC.KNOBS['stock']['thick'][0] * min(size, b) ** 2 / 6.0)
    bears = min(IN_PLANE['pull'], IN_PLANE['press']) * PC.SHORT_LASTS / PC.SAFETY
    return dict(mpa=tau, allow=allow, wood_mpa=wood, wood_allow=bears, ok=tau <= allow and wood <= bears, faces=layers - 1)


#: a sheet glued over each end of a plywood frame. A leg's layers can be lapped with bars of ONE way only: here the front and rear bars; so front to back the corners hold nothing and these sheets do it. Panel
#: shear of the thick sheet: modulus and strength, MPa (table 3-7, as plywood_cabinet cites it); seam: width of the strip behind a joint, mm
END = dict(shear_e=620.0, shear=9.5, seam=60.0)


def ends(o, b, force):
    """both end sheets: one is force / 2 -> dict(k: stiffness of both N/mm, mpa, allow, rows, pieces [(count, wide, high)], area_mm2)"""
    t = PC.KNOBS['stock']['thick'][0]
    room = [x - 2 * PC.KNOBS['edge_mm'] for x in PC.KNOBS['bed_mm']]
    wide, high = o['deep_mm'], o['high_mm'] - b                    # over the legs' outside, from under the top bar's middle down
    along, up = (room[0], room[1]) if wide <= room[0] else (room[1], room[0])
    cols, rows = math.ceil(wide / along - 1e-9), math.ceil(high / up - 1e-9)
    pieces = [(2 * cols * rows, wide / cols, high / rows)]
    if rows > 1:
        pieces.append((2 * cols * (rows - 1), wide / cols - 2 * b if cols == 1 else wide / cols - b, END['seam']))
    if cols > 1:
        pieces.append((2 * rows * (cols - 1), END['seam'], high / rows - END['seam']))
    return dict(k=2.0 * END['shear_e'] * t * wide / high, mpa=force / 2.0 / (wide * t), allow=END['shear'] * PC.SHORT_LASTS / PC.SAFETY, rows=rows, cols=cols, pieces=pieces, area_mm2=sum(c * w * h for c, w, h in pieces))


def judge(o, name, braced, st):
    ask = machines_ask(o)
    o = dict(o, press_n=o['press_n'] + ask['press_n'], person_press_n=o['press_n'])
    s = bar(name, st['use'])
    b, e, f = s['size'], s['e'], o['load_factor']
    n = len(o['bays_mm'])
    wide, most = max(o['bays_mm']), max(o['cabinet_kg'])
    run = sum(o['bays_mm'])
    leg = o['high_mm'] - 2 * b
    cut = lengths(o, b)
    kg = sum(c * l for _, c, l in cut) * s['kg_m'] * 1e-3
    allow, brief = s['allow'], s['allow'] * s['short']           # for what stays, and for a lean, a push or a jam on top of it
    # the top's bars: half the spread load of their bay on each, and the press on the middle of one
    q = o['top_kg'] * G / run / 2.0
    for h in (s,) + tuple(taller(s, x) for x in st['tall'] if s['kind'] == 'plywood' and x > b):
        top_mpa = f * (q * wide ** 2 / 8.0 + o['press_n'] * wide / 4.0) / h['z']
        top_sag = (5 * q * wide ** 4 / 8.0 / h['e_long'] + o['press_n'] * wide ** 3 / e) / (48.0 * h['i'])      # what lies there for years, and a press for a moment
        stay_mpa = f * q * wide ** 2 / 8.0 / h['z']
        if top_mpa <= brief and stay_mpa <= allow and top_sag <= o['sag_mm']:
            break
    high = h.get('high', b)
    under = [c for c in cut if c[0] == 'front and rear bar at the top']
    kg += sum(c * l for _, c, l in under) * (h['kg_m'] - s['kg_m']) * 1e-3
    # the bars under the cabinets, each half of the heaviest
    c = most * G / 2.0 / wide
    lift_mpa = f * c * wide ** 2 / 8.0 / s['z']
    # a leg: its share of all that stands on it, the press beside it, and the bending of a push when nothing braces it
    down = f * ((sum(o['cabinet_kg']) + o['top_kg'] + ask['kg'] + kg) * G / (2 * n if n > 1 else 4) + o['press_n'] + o.get('leg_n', 0.0))      # leg_n: what an arm's post hands to the leg beside it (arm_post)
    legs = 2 * (n + 1)
    each = 3 * e * s['i'] / leg ** 3
    wood = s['kind'] == 'plywood'
    shut = ends(o, b, 0.0) if wood and not braced else None
    kg += shut['area_mm2'] * PC.KNOBS['stock']['thick'][0] * PC.DENSITY * 1e-9 if shut else 0.0
    out = {}
    for way, long_ in (('sideways', wide), ('front to back', o['deep_mm'] - 2 * b)):
        diag = math.hypot(leg, long_)
        cos = long_ / diag
        count = 1 if way == 'sideways' else 2                       # wires pulled at a time: one bay's back, both outer sides
        k_wire = count * st['wire_e'] * math.pi * st['wire'] ** 2 / 4.0 / diag * cos ** 2 if braced else 0.0
        lapped = not wood or way == 'sideways'                      # a plywood leg is lapped with the front and rear bars only
        k = (legs * each if lapped else 0.0) + k_wire + (shut['k'] if shut and not lapped else 0.0)
        x, hard = o['push_n'] / k, max(o['push_n'] + ask['jam_n'], 2.0 * ask['push_n']) / k      # sway for a person; strength for the harder of the two cases, a sudden push twice
        ring = math.sqrt(k * 1e3 / (o['top_kg'] + ask['kg'] + kg / 2.0)) / (2.0 * math.pi)       # half the frame moves with the top; the cabinets below are left out
        out[way] = dict(sway=x, machines=2.0 * ask['push_n'] / k, hz=ring, moment=f * each * hard * leg if lapped else 0.0, end_n=f * shut['k'] * hard if shut and not lapped else 0.0, leg_mpa=f * each * hard * leg / s['z'] if lapped else 0.0, wire_mpa=f * k_wire * hard / count / cos / (math.pi * st['wire'] ** 2 / 4.0) if braced else 0.0)
    sway = max(v['sway'] for v in out.values())
    shift, hz = max(v['machines'] for v in out.values()), min(v['hz'] for v in out.values())
    joint = corner(b, s['layers'], max(v['moment'] for v in out.values()), high, f * (o['press_n'] + q * wide) / 2.0) if wood else None
    shut = ends(o, b, max(v['end_n'] for v in out.values())) if shut else None
    apart = [m['name'] for m in o['machines'] if not m['shares_top']]
    crush = down / s['area'] + max(v['leg_mpa'] for v in out.values())
    free = 1.0 if braced else 2.0                                   # held at its head by the braces, or not
    buckle = math.pi ** 2 * s['e_long'] * s['i'] / (free * leg) ** 2
    wire = max(v['wire_mpa'] for v in out.values())
    why = [w for w, bad in (('the bars under the top bear %.0f MPa, %.0f allowed' % (top_mpa, brief), top_mpa > brief), ('the bars under the top bear %.0f MPa for years, %.0f allowed' % (stay_mpa, allow), stay_mpa > allow), ('they sag %.1f mm, %.1f allowed' % (top_sag, o['sag_mm']), top_sag > o['sag_mm']),
                            ('the bars under the cabinets bear %.0f MPa, %.0f allowed' % (lift_mpa, allow), lift_mpa > allow), ('the top sways %.1f mm when pushed, %.1f allowed' % (sway, o['sway_mm']), sway > o['sway_mm']),
                            ('a leg bears %.0f MPa, %.0f allowed' % (crush, brief), crush > brief), ('a leg bears %.0f MPa for years, %.0f allowed' % (down / s['area'], allow), down / s['area'] > allow), ('a leg bears %.0f N and would buckle at %.0f' % (down, buckle), down > st['use'] * buckle),
                            ('a wire bears %.0f MPa, %.0f allowed' % (wire, st['wire_mpa']), wire > st['wire_mpa']),
                            ('its machines move it %.2f mm, %.2f allowed for %s' % (shift, o['place_mm'], ', '.join(apart)), bool(apart) and shift > o['place_mm']),
                            ('it rings at %.1f a second, %.1f wanted' % (hz, o['hz_least'] or 0.0), o['hz_least'] is not None and hz < o['hz_least'])) if bad]
    why += ['a corner bears %.2f MPa in its glue, %.2f allowed, and %.1f in its wood, %.1f allowed' % (joint['mpa'], joint['allow'], joint['wood_mpa'], joint['wood_allow'])] if joint and not joint['ok'] else []
    why += ['the sheets over the ends bear %.1f MPa, %.1f allowed' % (shut['mpa'], shut['allow'])] if shut and shut['mpa'] > shut['allow'] else []
    count = sheets = 0
    if s['kind'] == 'plywood':
        for part, wide_ in (([c for c in cut if c not in under], b), (under, high)) if high > b else ((cut, b),):
            x = strips(part, s, wide_)
            count, sheets = count + x[0], sheets + x[1]
    bed = PC.KNOBS['bed_mm'][0] * PC.KNOBS['bed_mm'][1] * 1e-6
    if shut:
        flat, bad = PC.blanks([W._piece('end sheet %d.%d' % (i, j), 'end', 'thick', PC.KNOBS['stock']['thick'][0], 'xy', 0.0, 'x' if w_ >= h_ else 'y', [(0.0, w_, 0.0, h_)]) for i, (c_, w_, h_) in enumerate(shut['pieces']) for j in range(c_)], PC.KNOBS)
        sheets += len(flat)
        why += bad
    hold = anchors(o, s, n) if o.get('anchor_n') else None
    why += ['%s bears %.1f MPa from the floor anchors, %.1f allowed' % (w, x, y) for w, (x, y) in hold['checks'].items() if x > y] if hold else []
    return dict(bar=name, kind=s['kind'], corner=joint, end_sheets=shut, anchors=hold, strips=count, sheets_used={'%g' % PC.KNOBS['stock']['thick'][0]: dict(count=sheets, m2=sheets * bed)} if sheets else {}, bar_m=sum(c * l for _, c, l in cut) * 1e-3,
                size_mm=b, top_bar_high_mm=high, braced=braced, kg=kg, parts=sum(c for _, c, _ in cut) + (6 if braced else 0), cut=cut, why=why, sway_mm=sway, machines_push_n=ask['push_n'], machines_jam_n=ask['jam_n'], machines_sway_mm=shift, hz=hz, sag_mm=top_sag, top_mpa=top_mpa, leg_mpa=crush, brief_mpa=brief, stays_mpa=allow, leg_n=down, wire_mpa=wire,
                cabinet_joint_n=f * most * G / 4.0, press_joint_n=f * (o['press_n'] + q * wide) / 2.0)


def build(order, st):
    need = {'bays_mm', 'deep_mm', 'high_mm', 'lift_mm', 'cabinet_kg', 'top_kg', 'press_n', 'push_n', 'sway_mm', 'sag_mm', 'load_factor', 'machines', 'place_mm', 'hz_least'}
    parts = {'name', 'kg', 'moving_kg', 'reach_mm', 'held_kg', 'jolt_n', 'jam_n', 'shares_top'}
    if set(order) - {'anchor_n', 'leg_n'} != need or order.get('leg_n', 0.0) < 0 or order.get('anchor_n', 0.0) < 0 or not order['bays_mm'] or len(order['bays_mm']) != len(order['cabinet_kg']) or order['load_factor'] < 1 or min(order['bays_mm'] + [order['deep_mm'], order['high_mm'], order['sway_mm'], order['sag_mm']]) <= 0:
        raise ValueError('bench_frame: an order states %s; a load for each bay; sizes above 0; a factor of 1 or more' % ', '.join(sorted(need)))
    if any(set(m) != parts or m['moving_kg'] > m['kg'] or min(m['kg'], m['moving_kg'], m['reach_mm'], m['held_kg'], m['jolt_n'], m['jam_n']) < 0 for m in order['machines']) or order['place_mm'] <= 0:
        raise ValueError('bench_frame: a machine states %s, none below 0, and moves no more than it weighs' % ', '.join(sorted(parts)))
    if not 0 < order['lift_mm'] < order['high_mm']:
        raise ValueError('bench_frame: the cabinets stand somewhere between the ground and the top')
    rows = [judge(order, n, w, st) for n in st['bars'] for w in (False, True)]
    good = sorted((r for r in rows if not r['why']), key=lambda r: (r['kg'], r['parts']))
    front, kinds = [], {}
    for r in good:                                               # the lightest of each kind and bracing: which is cheaper is for the caller, who has the prices
        kinds.setdefault((r['kind'], r['braced']), r)
    front = sorted(kinds.values(), key=lambda r: (r['kg'], r['parts']))
    b = front[0] if front else None
    return dict(fits=bool(front), best=b, others=front[1:], ruled_out=[r for r in rows if r['why']], why_not='' if front else '; '.join(rows[-1]['why']),
                not_checked=['corners: a cabinet asks %.0f N of each of its four, a press %.0f N; at what force a slotted joint slips is not held; the glue of a lapped plywood corner is reckoned (corner), not tried' % ((b['cabinet_joint_n'], b['press_joint_n']) if b else (0, 0)),
                             'whether corners are as stiff as taken here: legs fixed to the top bars', 'how the bars that run front to back meet the legs: the end sheets are glued over both; the middle ones are not drawn yet', 'whether the bench tips: the search does that with all its weights and states anchor_n; what a floor holds an anchor with', 'the top itself', 'how cabinets are fastened to their bars',
                             'a machine that shakes at the pace the frame rings at; an arm that strikes the bench', 'a blow of a moving arm', 'how a machine is bolted down: the top must carry its tilting', 'slotted bars: no metal saw is among our tools yet', 'plywood bars: damp, and how well eight layers are pressed'])


@read_only
def frame_build(manager=None, order_json=''):
    """the analysis shelving-bench-frame: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json, STOCK), ok=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
