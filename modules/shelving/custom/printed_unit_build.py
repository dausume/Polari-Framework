"""
@module shelving.custom.printed_unit_build

The printed drawer unit put together, step by step, by a robot (Dustin 2026-12-30: "take on the robotics simulations and building the shelves from start to
finish"). What goes where, along which way, after what; which screw is driven from where; how heavy and how thick each part is to a hand or jaw.

IT IS BUILT STANDING ON ITS FACE: the front down in a fixture, the rear up. Then nothing has to be turned over between the first part and the last:
  - the uprights (sides, middles) are let down into the fixture's slots, the drawers drop in from above, which is from behind, the only way they go in;
  - the soles come on from one end and the tops from the other, and their screws are driven level, from outside, with nothing in the way;
  - the backs slide in along their channel from the top's end, before the tops close it.
At the end the finished unit is tipped onto its soles, once. The other way (upside down, soles first) turns the whole unit over in the middle.

  steps(u, w)          -> [dict(name, kind 'nut' | 'place' | 'drive' | 'tip', part, after, ...)] in the unit's own frame (x forward, y across, z up; mm)
  to_build(p)          a point or direction of the unit's frame in the fixture's: X across, Y from soles to top, Z up (rearward)
  handling(u, w)       -> {part: dict(mass_kg, grip_mm: the thickness a jaw closes on)}        arms(u, w)   which arm can lift which part, as stated
custom/freecad/printed_unit_steps.py moves the solids along these ways and looks for collisions. Pure; nothing has a default.
"""
from shelving.custom import printed_unit as P

SHORT = 12.0                                  # a back is let go this far before home, the jaw cannot follow it into its channel, and pushed in
DRIVER = dict(socket_d=24.9, long=120.0)      # room a driver head asks round a screw's axis: econ's M6 socket; the length is a choice of this check


def to_build(v):
    return (v[1], v[2], -v[0])


def _layout(u):
    s = P.sizes(u)
    n = int(u['columns'])
    return s, n, [(k - (n - 1) / 2.0) * s['width'] for k in range(n)]


def handling(u, w):
    """Masses from the plates' outer sizes, solid (grooves and holes not taken off: a little high)."""
    s, m = P.sizes(u), P.masses(u)
    side = m['sides'] / 2.0
    return {'side': dict(mass_kg=side, grip_mm=u['side_t']), 'middle': dict(mass_kg=2 * side, grip_mm=2 * u['side_t']), 'front sole': dict(mass_kg=m['front_sole'], grip_mm=u['sole_t']),
            'rear sole': dict(mass_kg=m['rear_sole'], grip_mm=u['sole_t']), 'top': dict(mass_kg=m['top'], grip_mm=u['top_t']), 'back': dict(mass_kg=m['back'], grip_mm=u['back_t']),
            'drawer': dict(mass_kg=m['drawer'], grip_mm=u['fin_t'] or u['drawer_wall'])}


def steps(u, w):
    s, n, mids = _layout(u)
    h, out = handling(u, w), []
    add = lambda name, kind, part, after, **k: out.append(dict(dict(name=name, kind=kind, part=part, after=list(after)), **k))
    zs, zt = u['sole_t'], u['sole_t'] + s['side_h']
    yn = s['box_w'] / 2.0 + u['play_side'] + w['slot_af'] / 2.0
    uprights = ['side right'] + ['middle %d' % k for k in range(1, n)] + ['side left']
    screws = [(x, 'low') for x, _ in w['sole_screws']] + [(x, 'high') for x in w['top_screws']]
    # ---- nuts, on the bench, each into its slot through the upright's inner face
    for i, up in enumerate(uprights):
        kind = 'middle' if up.startswith('middle') else 'side'
        for col, sy in ([(i - 1, 1)] if i > 0 else []) + ([(i, -1)] if i < n else []):
            for x, end in screws:
                z = zs + w['ledge'] + w['slot_h'] / 2.0 if end == 'low' else zt - w['ledge'] - w['slot_h'] / 2.0
                add('nut %s col %d %s %g' % (up, col + 1, end, x), 'nut', 'nut', [], into=up, at=(x, mids[col] + sy * yn, z), way=(0, sy, 0), travel_mm=20.0)
        nuts = [q['name'] for q in out if q['kind'] == 'nut' and q['into'] == up]
        add('place %s' % up, 'place', up, nuts, way=(1, 0, 0), travel_mm=s['depth'] + 20.0, **h[kind])
    # ---- where a jaw holds each part, standing: the middle of its upper (rear) edge, and across which way it closes
    y_up = {up: y for up, y in zip(uprights, [mids[0] - s['width'] / 2.0 + u['side_t'] / 2.0] + [(a + b) / 2.0 for a, b in zip(mids, mids[1:])] + [mids[-1] + s['width'] / 2.0 - u['side_t'] / 2.0])}
    zm = zs + s['side_h'] / 2.0
    for q in out:
        if q['kind'] == 'place':
            q.update(hold=(-s['depth'], y_up[q['part']], zm), jaw=(0, 1, 0))
    placed = ['place %s' % up for up in uprights]
    drive = lambda part, col, x, sy, z, way, after: add('drive %s col %d %g %s' % (part, col + 1, x, 'left' if sy > 0 else 'right'), 'drive', 'screw', after, holds=part,
                                                       at=(x, mids[col] + sy * yn, z), way=way, torque_nm=w['tighten_nm'], length_mm=w['length'])
    # ---- soles: from below, that is from one end; their screws pass through them
    for col in range(n):
        for sole, mine in (('front sole', 'front'), ('rear sole', 'rear')):
            part = '%s, column %d' % (sole, col + 1)
            add('place %s' % part, 'place', part, placed, way=(0, 0, 1), travel_mm=60.0, hold=(-u['foot_lap'] if mine == 'front' else -s['depth'], mids[col], zs / 2.0), jaw=(0, 0, 1), **h[sole])
            for x, whose in w['sole_screws']:
                for sy in (1, -1) if whose == mine else ():
                    drive(part, col, x, sy, u['head_h'], (0, 0, 1), ['place %s' % part])
    soles = [q['name'] for q in out if q['kind'] == 'drive']
    for col in range(n):
        inside = []
        for k in range(int(u['drawers'])):
            part = 'drawer %d, column %d' % (k + 1, col + 1)
            add('place %s' % part, 'place', part, soles, way=(1, 0, 0), travel_mm=s['depth'] + 20.0,
                hold=(-s['drawer_l'], mids[col], zs + u['land_t'] + k * s['pitch'] + u['play_up'] + u['fin_h'] / 2.0), jaw=(0, 1, 0), **h['drawer'])      # by the fin on its tail
            inside.append('place %s' % part)
        back, top = 'back, column %d' % (col + 1), 'top, column %d' % (col + 1)
        add('place %s' % back, 'place', back, inside, way=(0, 0, -1), travel_mm=s['side_h'] + 20.0 - SHORT, short_mm=SHORT, hold=(-s['depth'] + u['back_rim'] + u['back_t'] / 2.0, mids[col], zt + SHORT), jaw=(1, 0, 0), level=True, by='edge', **h['back'])
        add('push home %s' % back, 'push', back, ['place %s' % back], way=(0, 0, -1), travel_mm=SHORT, at=(-s['depth'] + u['back_rim'] + u['back_t'] / 2.0, mids[col], zt))
        x1, x2 = w['top_screws'][:2]
        add('place %s' % top, 'place', top, ['push home %s' % back], way=(0, 0, -1), travel_mm=60.0, hold=((x1 + x2) / 2.0, mids[col] + yn, zt + u['top_t']), jaw=(1, 0, 0), level=True, by='holes',
            **dict(h['top'], grip_mm=abs(x1 - x2)))      # two tips spread in two of its sunk holes, from outside
        for x in w['top_screws']:
            for sy in (1, -1):
                drive(top, col, x, sy, zt + u['top_t'] - u['head_h'], (0, 0, -1), ['place %s' % top])
    whole = n * (sum(P.masses(u).values()) + P.masses(u)['drawer'] * (u['drawers'] - 1))
    add('tip the unit onto its soles', 'tip', 'unit', [q['name'] for q in out if q['kind'] == 'drive'], mass_kg=whole, grip_mm=None)
    return out


def extents(u, part):
    """The outer box of a part in its place, (x0, x1, y0, y1, z0, z1) in the unit's frame: what an arm may not touch."""
    s, n, mids = _layout(u)
    d, zs, zt, half = s['depth'], u['sole_t'], u['sole_t'] + s['side_h'], s['width'] / 2.0
    if part in ('side right', 'side left'):
        a, b = sorted((abs(mids[0]) + half, abs(mids[0]) + half - u['side_t']))
        return (-d, 0, a, b, zs, zt) if part == 'side left' else (-d, 0, -b, -a, zs, zt)
    if part.startswith('middle'):
        k = int(part.split()[1])
        y = (mids[k - 1] + mids[k]) / 2.0
        return (-d, 0, y - u['side_t'], y + u['side_t'], zs, zt)
    name, y = part.split(',')[0], mids[int(part.split()[-1]) - 1]
    if name in ('front sole', 'rear sole'):
        return ((-u['foot_lap'], u['foot']) if name == 'front sole' else (-d, -u['foot_lap'])) + (y - half, y + half, 0, zs)
    if name == 'top':
        return -d, 0, y - half, y + half, zt, zt + u['top_t']
    if name == 'back':
        x = -d + u['back_rim'] + u['back_play'] / 2.0
        return x, x + u['back_t'], y - s['box_w'] / 2.0 - u['flange_out'], y + s['box_w'] / 2.0 + u['flange_out'], zs, zt
    z = zs + u['land_t'] + (int(name.split()[1]) - 1) * s['pitch'] + u['play_up']
    return -s['drawer_l'], 0, y - s['box_w'] / 2.0, y + s['box_w'] / 2.0, z, z + s['box_h']


def twist_kg_mm(u, q):
    """How hard a part turns in the jaw that holds it: its mass times how far its middle lies to the side of the hold (kg mm). The middle of its outer box
    stands for its centre of mass. A part held by two holes is kept from turning by their shape: 0."""
    if q.get('by') == 'holes':
        return 0.0
    x0, x1, y0, y1, z0, z1 = extents(u, q['part'])
    a, b, c = to_build(((x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0)), to_build(q['hold']), to_build(q['way'])
    b = tuple(p - w * q.get('short_mm', 0.0) * -1.0 for p, w in zip(b, c))                    # where the hold is when the part is home
    return q['mass_kg'] * ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def in_order(plan):
    """Every step's `after` names a step before it, no name twice. -> the plan, or ValueError"""
    seen = set()
    for q in plan:
        late = [a for a in q['after'] if a not in seen]
        if late or q['name'] in seen:
            raise ValueError("build: '%s' comes before %s" % (q['name'], late or 'itself'))
        seen.add(q['name'])
    return plan


def arms(u, w):
    """-> {arm: dict(payload_kg or None, cannot_lift [parts], jaw [words])} by what the makers state (maker_kits kit_handlers). Not reach, not the head's
    or the jaw's own mass, which come off the payload."""
    from maker_kits.custom.kit_handlers import HANDLERS
    out = {}
    for a in HANDLERS:
        if a['kind'] == 'human':
            continue
        kg = a['payload_g'] / 1000.0 if a['payload_g'] > 0 else None
        words = []
        for part, h in handling(u, w).items():
            if a['jaw_max_mm'] > 0 and not a['jaw_min_mm'] <= h['grip_mm'] <= a['jaw_max_mm']:
                words.append('%s %g mm' % (part, h['grip_mm']))
        out[a['name']] = dict(payload_kg=kg, cannot_lift=None if kg is None else [p for p, h in handling(u, w).items() if h['mass_kg'] > kg], jaw_does_not_close_on=words if a['jaw_max_mm'] > 0 else None)
    return out
