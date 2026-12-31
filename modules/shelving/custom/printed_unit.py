"""
@module shelving.custom.printed_unit

A small shelving unit with pull-out drawers in which EVERY part, screws included, is printed PLA (Dustin 2026-12-30: for
nuts and bolts, and as a jewelry box; it must stand with a drawer full of steel bolts, and a drawer pulled all the way out
stays in the unit). Forces only: which sizes can be ruled out, before anything is drawn.

The unit: two side plates with grooves, standing on two SOLES side by side (the front one reaches out as a foot), a top, a
back. Screws come through soles and top, heads sunk, into printed nuts held in slots of the sides: no thread in a plate. The
back has none: it drops into a channel in the sides and the top closes it in. A drawer's flange runs its whole length along
both sides, so a shut drawer is carried in front too; behind the box a TAIL goes on, and there the flange is higher by a STEP. The
groove's mouth is as high as the plain flange only, so the step meets it when the box is right out: a drawer goes in from behind,
and the stop is part of the side plate, not a loose piece. That is `stop`='fixed'; with 'none' (Dustin 2026-12-30: "make it configurable") mouth
and flange are plain, a drawer goes in and out at the front like an old one's, and NOTHING holds it once its tail is out.

COLUMNS stand side by side (Dustin 2026-12-30: at least four drawers, on two layers). Each has soles, a top and a back of its own, all
alike, and two neighbours share one MIDDLE side as thick as two, with grooves on both faces. So every figure here is of ONE column and
holds for each: columns do not lean on one another. `drawers` is the number of layers.

RIBS on the soles (rib_t, rib_h, rib_play; all 0 = none) stand along the inner foot of each side, and one lug before its front edge: they place the sides and take
sideways and forward pushes, so that the screws only hold down. They end below the nut slots.

GRIPS (Dustin 2026-12-30: drawers that come right out, with places on their sides to grasp and hoist them by): a slot through each side wall over
the runner, in line with the middle of the contents, under a strap that carries the lift. grip_long, grip_high, grip_strap; all 0 = none. What
lies higher than the slot's lower edge can fall out of it: grip_fill_mm in sizes() is how deep the drawer may be filled.

A FIN (fin_t, fin_h; 0 = none) stands on the drawer's tail floor line, in its middle behind the box: a robot's jaw holds the drawer by it from behind, where the
tail's own walls leave no room for a finger beside the unit's sides (found in the arm's collision runs, 2026-12-30).

  loads(u)          what one full drawer weighs at most, and the forces on the unit when it is fully out
  tipping(u)        does the unit stand with that drawer out, whatever the fill, heaped to the front?
  checks(u, ...)    every stress, sag and fit, each with its verdict and figure
  against(u, ...)   all that speaks against it, in words
  fits_printer(u, room_mm)   is every part one piece on the printers chosen?

WHAT CAN BE SAID ABOUT STRENGTH. Printed PLA under a load that stays is judged by creep, not by its breaking stress. Held here is
one failure: 15 MPa broke all 39 specimens within 2.25 h (BREAKS_MPA); a stress at or above it is RULED OUT. Below it, a stress is
compared with a planning figure the caller STATES (along and across the layers, with its source): 'over plan' or 'within plan', the
latter still not proven. Sag needs the modulus after long load, which the caller states too, or None: then the sag is OPEN.

Loose bolts have no sourced bulk density, so a drawer is taken as SOLID STEEL: nothing heavier can be put in it.
Every plate that carries load is taken as printed solid: the strength data held is for 100 % infill.

Side view: x forward from the unit's front face, z up. mm, N, MPa. Pure: numbers in, dicts out. Nothing has a default.
"""
import math

G = 9.80665
STEEL_KG_M3 = 7850.0      # solid carbon steel; the upper bound for a drawer of steel parts
PLA_KG_M3 = 1240.0        # Fiberlogy Easy PLA, supplier figure in Kukla et al. 2022 (10.3390/ma15248740) Table 1
PLA_FRESH_E = 3800.0      # flexural, ISO 178: supplier figure for the same filament, same Table 1. As sold, not as printed: a print is softer and goes on yielding, so it can only show that a floor will NOT do
BREAKS_MPA = 15.0         # Waseem et al. 2020 (10.3390/polym12122962) Table 3: 25 C, MakerBot PLA, 39 of 39 broke, 1.18-2.25 h
KEYS = ('columns', 'inside_w', 'inside_d', 'inside_h', 'drawers', 'drawer_wall', 'drawer_floor', 'drawer_front', 'tail', 'flange_out',
        'flange_t', 'bearing', 'play_side', 'play_up', 'side_t', 'land_t', 'top_t', 'step', 'mouth',
        'back_t', 'back_play', 'back_rim', 'end_gap', 'foot', 'foot_lap', 'sole_t',
        'grip_long', 'grip_high', 'grip_strap', 'rib_t', 'rib_h', 'rib_play', 'fin_t', 'fin_h', 'head_d', 'head_h', 'head_rim', 'head_under')
GRIP_EDGE = 2.0                         # mm of wall left between a grip and the runner, and at each end
LIFT_FACTOR = 1.25                      # static test factor for lifting gear, EU 2006/42 Annex I 4.1.2.3 (as D-mfc-1)
STOPS = ('fixed', 'none')               # what holds a drawer when it is right out
SIDE_PRINT = ('standing', 'lying')   # standing: the drawer's way is up on the printer, so a groove's land is loaded along the layers
NOT_MODELLED = ('a person pulling hard, or leaning, on an open drawer', 'the steady stress with more than one drawer of a column left out for years', 'the shock when a drawer '
                'hits its stop', 'the slots and nuts in the sides (not laid out), screw torque', 'heat: PLA softens near 60 C',
                'wear of the grooves')

#: how many times over a unit is to stand with every drawer full and right out (Dustin 2026-12-30: "Margin of 2.5 should be plenty"); for solve_foot()
STANDS = 2.5

#: its foot is what solve_foot() finds for it (Dustin 2026-12-30: 40 mm "sure go ahead, but we should be solving per solution anyways"); another body or other contents get their own.
#: the first unit (2026-12-30): for the Prusa CORE One and the Voron 0.2, M6 screws printed lying. Proposed, nothing printed yet
FIRST = dict(columns=2, inside_w=82.4, inside_d=69, inside_h=44, drawers=2, drawer_wall=2.4, drawer_floor=4.4, drawer_front=4, tail=30, flange_out=5, flange_t=17,
             bearing=12, play_side=.4, play_up=.3, side_t=14, land_t=16, top_t=12, step=5, mouth=6, back_t=5, back_play=.4, back_rim=3, end_gap=1,
             grip_long=0, grip_high=0, grip_strap=0,
             rib_t=4, rib_h=3.4, rib_play=0.3, fin_t=12, fin_h=30, foot=40, foot_lap=76, sole_at=(12, 40, 68), sole_t=12, head_d=12, head_h=6.6, head_rim=1, head_under=5, side_print='standing',
             stop='fixed')

#: its screws and nuts, mm (econ 2026-12-30: nut 10 across flats x 7.5 high, slot 10.3 x 7.8, 4 mm of plate to the edge). Where the
#: screws sit (x from the front face) is this layout's choice: three a side in the front sole, one in the rear sole, two in the top
#: the nut is SQUARE, and one rib in each slot is squeezed flat as it goes in and keeps it (econ, computed: 6 to 19 N in, 3 to 10 N hold it). It stands on the wall that
#: faces the screw's head from beyond the nut, in the plane of the layers of a side printed standing: how proud, how wide, how long, how far its middle lies
#: behind the inner face
FIRST_SCREW = dict(crush=(0.6, 0.6, 2.0, 2.5), d=6, length=18, tighten_nm=0.15, hole_d=6.6, sink_d=12.6, slot_af=10.3, slot_h=7.8, ledge=4, reach=14, sole_screws=[[-12, 'front'], [-40, 'front'], [-68, 'front'], [-97, 'rear']],
                   top_screws=[-20, -85])

#: a shelf of three by two drawers with framed fronts, modelled after photographs of an old box but no copy of it (Dustin 2026-12-30: "just guess on measurements and/or adjust it to a size
#: just large enough to where it is realistic for the printers"). Same construction as FIRST; shallower, so that the top may stand out over the fronts
FRAMED = dict(FIRST, columns=3, inside_d=60, foot=32, foot_lap=84, sole_at=(12, 50, 76))
#: its fronts: separate plates that slide sideways onto a dovetail rail on the drawer, so that handle, label and looks can be changed (mm). The bar has the
#: room behind it and the length that maker_kits.custom.handles asks for people, and the height a jaw closes on (20)
FRONT = dict(plate_w=112, plate_h=46, plate_t=10, frame=13, sunk=3, mitre=0.8, rail_out=5, rail_mouth=12, rail_wide=20, rail_play=0.3, clear=32, bar_long=65, post=8, bar_t=8, bar_h=20,
             top_over=10)
#: the handle of a front plate is a choice (Dustin 2026-12-30: "Make it configurable and try both"). 'slim bar' stands out less and looks nearer the original;
#: its room for fingers is LESS than the figures maker_kits.custom.handles holds for people (32 x 65 mm), so it is not shown to suit them
FRONTS = {'full bar': FRONT, 'slim bar': dict(FRONT, clear=20, bar_long=50, post=6, bar_t=6, bar_h=10)}

#: its screws: the rear one sits further forward than in the first unit, or its nut's slot would break into the channel of the back
#: one of its front plates, full bar: kg from its solid (custom/freecad/printed_unit_parts.py, 2026-12-30), and how far its middle stands before the drawer, reckoned from
#: plate and bar; see tipping()
FRAMED_FRONT = (0.0752, 14.0)
FRAMED_SCREW = dict(FIRST_SCREW, sole_screws=[[-12, 'front'], [-50, 'front'], [-76, 'front'], [-91.3, 'rear']])

def unit(**u):
    """The stated sizes, checked. Every key of KEYS, nothing else."""
    u = dict(u)
    side_print = u.pop('side_print', None)
    if side_print not in SIDE_PRINT:
        raise ValueError("unit: state side_print, 'standing' or 'lying'")
    stop = u.pop('stop', None)
    if stop not in STOPS:
        raise ValueError("unit: state stop, 'fixed' or 'none'")
    sole_at = u.pop('sole_at', None)                        # the front sole's screws on each side, mm behind the front face
    if not isinstance(sole_at, (list, tuple)) or not sole_at or not all(isinstance(x, (int, float)) and 0 < x < u.get('foot_lap', 0) for x in sole_at):
        raise ValueError('unit: state sole_at, how far behind the face the screws of the front sole sit, each within its lap')
    bad = sorted(set(KEYS) ^ set(u))
    if bad:
        raise ValueError('unit: state exactly these sizes: %s (wrong or missing: %s)' % (', '.join(KEYS), ', '.join(bad)))
    for k, v in u.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (v == 0 and k not in ('foot', 'grip_long', 'grip_high', 'grip_strap', 'rib_t', 'rib_h', 'rib_play', 'fin_t', 'fin_h')):
            raise ValueError('unit: %s must be a number above 0 (foot may be 0), got %r' % (k, v))
    if any(u[k] != int(u[k]) for k in ('drawers', 'columns')):
        raise ValueError('unit: drawers and columns are whole numbers')
    if u['flange_out'] <= u['play_side']:
        raise ValueError('unit: the flange (%g mm) does not reach past its side play (%g mm)' % (u['flange_out'], u['play_side']))
    if u['side_t'] <= u['flange_out']:
        raise ValueError('unit: the groove for a %g mm flange cuts through a %g mm side' % (u['flange_out'], u['side_t']))
    ribs = [u[k] for k in ('rib_t', 'rib_h', 'rib_play')]
    if any(ribs) and (not all(ribs) or u['rib_h'] >= u['land_t'] or u['rib_t'] + u['rib_play'] > u['foot']):
        raise ValueError('unit: ribs have a thickness, a height below the lowest groove, a play, and a foot in front to stand on; or none of them')
    grip = [u[k] for k in ('grip_long', 'grip_high', 'grip_strap')]
    if any(grip) and not all(grip):
        raise ValueError('unit: a grip has a length, a height and a strap over it, or none of them')
    if any(grip) and (u['grip_long'] + 2 * GRIP_EDGE > u['inside_d'] or u['flange_t'] + GRIP_EDGE + u['grip_high'] + u['grip_strap'] > u['inside_h'] + u['drawer_floor'] + 1e-9):
        raise ValueError('unit: a grip of %g x %g mm under a %g mm strap does not go into the drawer\'s side over its runner' % tuple(grip))
    if u['mouth'] >= u['tail'] - u['bearing']:
        raise ValueError('unit: the mouth of the groove (%g mm) leaves the step of a %g mm tail no way to hold it down' % (u['mouth'], u['tail']))
    if u['bearing'] > u['tail']:
        raise ValueError('unit: the flange cannot bear over %g mm with a tail of %g mm' % (u['bearing'], u['tail']))
    return dict(u, stop=stop, side_print=side_print, sole_at=tuple(sole_at))


def sag_limit(u):
    """How far a drawer's floor may sag before it scrapes the drawer below it as either slides: the air between them, both resting on their grooves (mm)."""
    s = sizes(u)
    return s['pitch'] - s['box_h']


def sizes(u):
    """Outer sizes that follow from the stated ones."""
    box_w = u['inside_w'] + 2 * u['drawer_wall']
    box_l = u['inside_d'] + u['drawer_front'] + u['drawer_wall']
    box_h = u['inside_h'] + u['drawer_floor']
    pitch = box_h + 2 * u['play_up']
    # the flange stands out into the groove; the box itself runs clear of the side plates by play_side
    return dict(box_w=box_w, box_l=box_l, box_h=box_h, pitch=pitch, width=box_w + 2 * u['play_side'] + 2 * u['side_t'],
                depth=box_l + u['tail'] + u['end_gap'] + u['back_t'] + u['back_play'] + u['back_rim'],
                side_h=u['land_t'] + u['drawers'] * pitch, height=u['land_t'] + u['drawers'] * pitch + u['top_t'] + u['sole_t'],
                drawer_l=box_l + u['tail'],
                grip_fill_mm=u['inside_h'] if u['grip_long'] == 0 else box_h - u['grip_strap'] - u['grip_high'] - u['drawer_floor'])


def masses(u, share=None):
    """share: {part: what is left of its solid weight when it is printed with a hollow fill}, by the slicer; a part not named is solid. The unit's own weight is what keeps it
    from tipping (tipping()), so a hollow fill is never only a question of strength. kg of plastic, printed solid, for one column."""
    s, k = sizes(u), PLA_KG_M3 * 1e-9
    side_h, out_ = s['side_h'], u['flange_out']
    # as custom/freecad/printed_unit_parts.py draws them, screw holes and nut slots left out: within 7 % of its solids, each part (selftest)
    drawer = k * (s['box_w'] * s['box_l'] * u['drawer_floor'] + 2 * u['drawer_wall'] * u['inside_h'] * s['box_l']
                  + (s['box_w'] - 2 * u['drawer_wall']) * u['inside_h'] * (u['drawer_front'] + u['drawer_wall']) + u['fin_t'] * u['fin_h'] * u['tail']
                  + 2 * u['drawer_wall'] * s['box_h'] * u['tail'] + 2 * out_ * u['flange_t'] * s['drawer_l'] + 2 * out_ * u['step'] * (u['tail'] - u['mouth']))
    groove = u['flange_t'] + u['step'] + 2 * u['play_up']
    cut = out_ * (u['drawers'] * (groove * s['depth'] - u['step'] * u['mouth']) + (u['back_t'] + u['back_play']) * (side_h - u['drawers'] * groove))
    out = dict(drawer=drawer, sides=2 * k * (u['side_t'] * side_h * s['depth'] - cut), top=k * s['width'] * s['depth'] * u['top_t'],
                front_sole=k * s['width'] * (u['foot'] + u['foot_lap']) * u['sole_t'],
                rear_sole=k * s['width'] * (s['depth'] - u['foot_lap']) * u['sole_t'],
                back=k * u['back_t'] * (s['box_w'] + 2 * u['flange_out']) * side_h)
    for part, left in (share or {}).items():
        if part not in out or not 0 < left <= 1:
            raise ValueError("masses: share names a part of %s and a number above 0, up to 1; got %s: %s" % (', '.join(out), part, left))
        out[part] *= left
    return out


def loads(u):
    """One full drawer, fully out: its contents as solid steel, and what the grooves carry."""
    s = sizes(u)
    kg = STEEL_KG_M3 * 1e-9 * u['inside_w'] * u['inside_d'] * s['grip_fill_mm']        # what lies higher than a side grip falls out of it
    c = u['drawer_wall'] + u['inside_d'] / 2.0                   # the middle of the contents, in front of the unit's face
    own = masses(u)['drawer']
    w, wo = kg * G, own * G
    co = s['drawer_l'] / 2.0 - u['tail']
    moment = w * c + wo * co
    # the tail is held down at its end and rests on the front end of the groove; both forces sit half a bearing in
    arm = u['tail'] - u['bearing']
    if arm <= 0:
        raise ValueError('loads: a tail of %g mm leaves no distance between two bearings of %g mm' % (u['tail'], u['bearing']))
    # moments about the front bearing's middle, bearing/2 behind the face
    rear = (moment + (w + wo) * u['bearing'] / 2.0) / arm
    return dict(contents_kg=kg, contents_n=w, drawer_n=wo, centre_mm=c, moment_nmm=moment, rear_n=rear, front_n=rear + w + wo)


def tipping(u, out_at_once, share=None, front=None):
    """About the front edge of the foot, `out_at_once` drawers of EVERY column full and right out at the same time, the others empty and shut (one column alone: tipping_with()). The contents may lie heaped to the front: with a
    share f of the drawer filled from the front, the pull forward is f * (reach - f*d/2 - foot), worst at f = (reach - foot)/d.
    -> dict(need_kg_mm, have_kg_mm, stands, margin, worst_fill, foot_for_any_weight: a foot this long stands with no help)"""
    if out_at_once not in range(1, int(u['drawers']) + 1):
        raise ValueError('tipping: out_at_once is 1 to %d drawers of a column' % u['drawers'])
    s, m, l = sizes(u), masses(u, share), loads(u)
    d, foot = u['inside_d'], u['foot']
    reach = u['drawer_wall'] + d                                  # the far end of the contents
    f = min(1.0, max(0.0, (reach - foot) / d))
    need = out_at_once * l['contents_kg'] * f * (reach - f * d / 2.0 - foot)
    mid = s['depth'] / 2.0
    out = s['drawer_l'] / 2.0 - u['tail']
    shut = -(s['drawer_l'] / 2.0)
    have = ((m['sides'] + m['top']) * (mid + foot) + m['front_sole'] * (foot + u['foot_lap']) / 2.0
            + m['rear_sole'] * (foot + (s['depth'] + u['foot_lap']) / 2.0)
            + m['back'] * (s['depth'] - u['back_rim'] - u['back_play'] / 2.0 - u['back_t'] / 2.0 + foot)
            + m['drawer'] * (out_at_once * (foot - out) + (u['drawers'] - out_at_once) * (foot - shut)))
    if front:                                                     # separate front plates: (kg of one, how far its middle stands before the drawer), out over the foot with it
        kg, ahead = front
        have += kg * (out_at_once * (foot - s['box_l'] - ahead) + (u['drawers'] - out_at_once) * (foot - ahead))
    return dict(need_kg_mm=need, have_kg_mm=have, stands=have > need, margin=(have / need) if need > 0 else math.inf,
                worst_fill=f, foot_for_any_weight=reach)


def tipping_with(u, body, out):
    """tipping() for a unit whose body is not the printed one, plywood boards for instance; the whole unit, not one column.
    body: [(name, kg, back_mm: its middle's distance behind the front face, negative before it)], drawers not among them. out: for each column how many of its drawers are
    full and right out; the others are empty and shut. -> dict(need_kg_mm, have_kg_mm, margin, body_kg)"""
    if len(out) != int(u['columns']) or any(k not in range(int(u['drawers']) + 1) for k in out) or not any(out) or any(kg <= 0 for _, kg, _ in body):
        raise ValueError('tipping_with: out is a number of drawers for each column, not all 0; every piece weighs more than 0')
    one = tipping(u, 1)
    s, foot, d = sizes(u), u['foot'], masses(u)['drawer']
    forward, shut = s['drawer_l'] / 2.0 - u['tail'], s['drawer_l'] / 2.0
    n = sum(out)
    have = sum(kg * (back + foot) for _, kg, back in body) + d * (n * (foot - forward) + (u['columns'] * u['drawers'] - n) * (foot + shut))
    return dict(need_kg_mm=n * one['need_kg_mm'], have_kg_mm=have, margin=have / (n * one['need_kg_mm']), body_kg=sum(kg for _, kg, _ in body))


def solve_foot(given, w, want, longest_mm, step_mm, sag_max_mm, plan, body=None, front=None):
    """The shortest foot with which THIS solution stands at least `want` times over with every drawer full and right out, or None if there is none. given: as for unit(), its
    foot, foot_lap and sole_at are found here; w: its screws. longest_mm: the front sole's length that still is one print: what the foot gains, the lap behind the face loses.
    body: None for the printed one, else a function of the unit that gives tipping_with() its pieces (boards); then the soles and their screws are not looked at.
    -> dict(foot, foot_lap, sole_at, sole_screws, margin)"""
    if want <= 0 or step_mm <= 0:
        raise ValueError('solve_foot: want and step_mm are above 0')
    rear = [x for x in w['sole_screws'] if x[1] == 'rear']
    room = math.floor(min(-x for x, _ in rear) - w['sink_d'] / 2.0 - 0.7) if rear else longest_mm      # the front sole ends before the rear one's nearest sunk head
    foot = step_mm
    while longest_mm - foot >= 40:                            # three heads side by side under the lap
        if foot < given['rib_t'] + given['rib_play']:         # no room for the lug before the sides
            foot += step_mm
            continue
        lap = min(longest_mm - foot, room)
        at = (12, round((12 + lap - 8) / 2.0), lap - 8)
        u = unit(**dict(given, foot=foot, foot_lap=lap, sole_at=at))
        screws = [[-x, 'front'] for x in at] + rear
        all_out = tipping_with(u, body(u), (u['drawers'],) * int(u['columns'])) if body else tipping(u, u['drawers'], front=front)
        bad = [] if body else [k for k, c in checks(u, sag_max_mm, plan).items() if c['verdict'] not in ('ok', 'within plan', 'open')] + slots_clear(u, dict(w, sole_screws=screws), 0.7)
        if all_out['margin'] >= want and not bad:
            return dict(foot=foot, foot_lap=lap, sole_at=at, sole_screws=screws, margin=all_out['margin'])
        foot += step_mm
    return None


def checks(u, sag_max_mm, plan):
    """-> {name: dict(verdict, value, unit, what)}; verdict 'ruled out' | 'over plan' | 'within plan' | 'open' | 'ok'.
    sag_max_mm: the floor sag the caller accepts. plan: dict(along_mpa, across_mpa: the steady stress planned with; shear_mpa: steady shear
    between layers; shear_in_mpa: the same inside the layers; screw_n: steady pull on one screw; use: the share of those figures a
    part may take, above 0 up to 1 (room for a long life and for what was not foreseen: Dustin 2026-12-30); e_long_mpa: the modulus after long load, or None; source: where they come from)."""
    if not sag_max_mm > 0:
        raise ValueError('checks: state the sag you accept, above 0 mm')
    if set(plan) != {'along_mpa', 'across_mpa', 'shear_mpa', 'shear_in_mpa', 'screw_n', 'use', 'e_long_mpa', 'source'} or not plan['source']:
        raise ValueError('checks: plan states along_mpa, across_mpa, shear_mpa, shear_in_mpa, screw_n, use, e_long_mpa (or None) and their source')
    if not (all(plan[k] > 0 for k in ('along_mpa', 'across_mpa', 'shear_mpa', 'shear_in_mpa', 'screw_n')) and (plan['e_long_mpa'] is None or plan['e_long_mpa'] > 0)):
        raise ValueError('checks: the planning figures are above 0')
    if not 0 < plan['use'] <= 1:
        raise ValueError('checks: use is the share of the planning figures a part may take, above 0 up to 1')
    use = plan['use'] * (1 + 1e-9)

    def _stress(mpa, along, what):
        allowed = plan['across_mpa'] if along == 'across' else plan['along_mpa']
        return dict(verdict='ruled out' if mpa >= BREAKS_MPA else 'over plan' if mpa > allowed * use else 'within plan', value=mpa,
                    unit='MPa', of_plan=mpa / allowed, along=along, what=what)
    s, l, m, t = sizes(u), loads(u), masses(u), tipping(u, 1)
    q = l['contents_n'] / (u['inside_w'] * u['inside_d'])         # N/mm^2 on the floor
    span, ft = u['inside_w'], u['drawer_floor']
    out = {}
    # the floor as strips across the drawer, resting on the two sides: the front and back walls and the walls' stiffness help
    # and are left out, so both figures are high
    out['floor stress'] = _stress(6 * q * span ** 2 / 8.0 / ft ** 2, 'along', 'drawer floor, full, bending across')
    e = plan['e_long_mpa']
    sag = None if e is None else 5 * q * span ** 4 / (384 * e * ft ** 3 / 12.0)
    out['floor sag'] = dict(verdict='open' if e is None else 'ruled out' if sag > sag_max_mm else 'ok', value=sag, unit='mm',
                            what='no modulus after long load is stated; it must be %.0f MPa or more to stay within %g mm'
                                 % (5 * q * span ** 4 / (384 * sag_max_mm * ft ** 3 / 12.0), sag_max_mm))
    # the two side walls carry the whole box past the front face (the floor's help is left out)
    out['drawer side stress'] = _stress(6 * l['moment_nmm'] / (2 * u['drawer_wall'] * s['box_h'] ** 2), 'along',
                                        'drawer sides at the unit\'s face, fully out')
    # flange and groove land as short ledges, the load at the flange's tip
    side = l['front_n'] / 2.0
    out['flange stress'] = _stress(6 * side * u['flange_out'] / (u['bearing'] * u['flange_t'] ** 2), 'along',
                                   'drawer flange at the front end of the groove, the drawer printed floor down')
    out['groove stress'] = _stress(6 * side * u['flange_out'] / (u['bearing'] * u['land_t'] ** 2), 'across' if u['side_print'] == 'lying'
                                   else 'along', 'the land under the lowest groove, the side printed %s (between two grooves the side is thicker)' % u['side_print'])
    out['groove pressure'] = _stress(side / (u['bearing'] * (u['flange_out'] - u['play_side'])), 'pressing', 'flange on groove; held to the figure for pull: '
                                     'none is held for steady pressing')
    # the flange's root is sheared between its layers (drawer printed floor down); the peak of a parabola, 1.5 x the mean
    tau = 1.5 * side / (u['bearing'] * u['flange_t'])
    out['flange shear'] = dict(verdict='over plan' if tau > plan['shear_mpa'] * use else 'within plan', value=tau, unit='MPa',
                               of_plan=tau / plan['shear_mpa'], along='between layers', what='drawer flange at its root')
    tau, allowed = 1.5 * side / (u['bearing'] * u['land_t']), plan['shear_mpa' if u['side_print'] == 'lying' else 'shear_in_mpa']
    out['groove shear'] = dict(verdict='over plan' if tau > allowed * use else 'within plan', value=tau, unit='MPa', of_plan=tau / allowed,
                               along='between layers' if u['side_print'] == 'lying' else 'inside the layers', what='the land under the lowest groove, at its root')
    if u['foot'] > 0:
        # at worst the whole unit, one drawer full and out, is carried by the front edge of the foot
        on = l['contents_n'] + G * (sum(m.values()) + m['drawer'] * (u['drawers'] - 1))
        # the sole turns about the sides' front edge; its screws, alike, share the moment by their distance from it
        far = max(u['sole_at'])
        pull = on * u['foot'] * far / sum(x * x for x in u['sole_at']) / 2.0
        out['foot stress'] = _stress(6 * on * u['foot'] / (s['width'] * u['sole_t'] ** 2), 'along', 'front sole at the unit\'s face')
        out['sole screw pull'] = dict(verdict='over plan' if pull > plan['screw_n'] * use else 'within plan', value=pull, unit='N',
                                      of_plan=pull / plan['screw_n'], what='the rearmost screw on each side of the front sole, '
                                      'tightening NOT counted')
    out['room for the head'] = dict(verdict='ok' if u['side_t'] >= u['head_d'] + 2 * u['head_rim'] - 1e-9 else 'ruled out',
                                    value=(u['side_t'] - u['head_d']) / 2.0, unit='mm', what='plastic between a head under the middle of a side and the sole\'s edge')
    out['sole under the head'] = dict(verdict='ok' if u['sole_t'] >= u['head_h'] + u['head_under'] - 1e-9 else 'ruled out', value=u['sole_t'] - u['head_h'],
                                      unit='mm', what='plastic left of the sole where a head is sunk')
    out['droop'] = dict(verdict='ok', value=2 * u['play_up'] * s['box_l'] / u['tail'], unit='mm', what='the open drawer\'s front '
                        'dips this far from the groove play alone')
    out['stands'] = dict(verdict='ok' if t['stands'] else 'ruled out', value=t['margin'], unit='x', what='holds against '
                         'tipping, the worst fill %.0f %%, heaped to the front' % (100 * t['worst_fill']))
    held = u['stop'] == 'fixed'
    out['held when right out'] = dict(verdict='ok' if held else 'not held', value=1.0 if held else 0.0, unit='', what='a stop in the side meets the drawer\'s tail' if held
                                      else 'no stop: a drawer pulled past its tail falls, with up to %.1f kg in it' % l['contents_kg'])
    if u['grip_long'] > 0:
        # each strap carries half the full drawer as a beam between the slot's ends, held at neither (both on the safe side)
        half = LIFT_FACTOR * (l['contents_n'] + l['drawer_n']) / 2.0
        out['grip strap stress'] = dict(verdict='ruled out' if 6 * half * u['grip_long'] / 4.0 / (u['drawer_wall'] * u['grip_strap'] ** 2) >= BREAKS_MPA else 'short load',
                                        value=6 * half * u['grip_long'] / 4.0 / (u['drawer_wall'] * u['grip_strap'] ** 2), unit='MPa',
                                        what='strap over a side grip, the full drawer hoisted by both, %.0f N on each: minutes, not years' % half)
    if u['drawers'] > 1:
        every = tipping(u, int(u['drawers']))
        out['stands, all out'] = dict(verdict='ok' if every['stands'] else 'ruled out', value=every['margin'], unit='x', what='every drawer full and right out at once')
    return out


def parts(u):
    """Outer sizes of every part as it lies on the bed (x, y, z), and how many."""
    s = sizes(u)
    side_h = s['side_h']
    n, stand = int(u['columns']), u['side_print'] == 'standing'
    plate = lambda thick: (side_h, thick, s['depth']) if stand else (side_h, s['depth'], thick)
    out = {'drawer': (n * int(u['drawers']), (s['box_w'] + 2 * u['flange_out'], s['drawer_l'], s['box_h'])), 'side': (2, plate(u['side_t'])),
           'top': (n, (s['width'], s['depth'], u['top_t'])), 'front sole': (n, (s['width'], u['foot'] + u['foot_lap'], u['sole_t'] + u['rib_h'])),
           'rear sole': (n, (s['width'], s['depth'] - u['foot_lap'], u['sole_t'] + u['rib_h'])), 'back': (n, (s['box_w'] + 2 * u['flange_out'], side_h, u['back_t']))}
    if n > 1:
        out['middle'] = (n - 1, plate(2 * u['side_t']))
    return out


#: no patented way of printing (Dustin 2026-12-30: "only open source or expired"): no offset (brick) walls, no plugs through the layers
#: how each part must be printed for the planning figures to apply (econ's direction model, 2026-12-30): all solid
PRINT_AS = {'drawer': 'floor down; lines along the outline at the flanges',
            'side': 'standing on its front or back edge; outline lines through the whole land between two grooves, no crossed fill there',
            'front sole': 'flat; lines front to back (0/180), NOT the usual crossed 45 degrees',
            'middle': 'as the sides', 'rear sole': 'flat', 'top': 'flat', 'back': 'flat', 'screw': 'lying', 'nut': 'flat, hole upright, lines along the outline'}


def fits_printer(u, room_mm):
    """-> {part: '' or why it does not fit}. room_mm (x, y, z): what every printer chosen leaves, margins taken off
    (mech.custom.fab_constraints.common); a part may turn a quarter on the bed."""
    bx, by, bz = room_mm
    return {k: '' if z <= bz and ((x <= bx and y <= by) or (y <= bx and x <= by)) else
            '%.0f x %.0f x %.0f mm in %g x %g x %g mm' % (x, y, z, bx, by, bz) for k, (_, (x, y, z)) in parts(u).items()}


def slots_clear(u, w, least_mm):
    """What the screws' places run into, in words ([] = nothing): a nut's slot against the channel of the back, a sunk head against the joint between the two
    soles or an edge, two slots against one another; each must leave least_mm of plastic."""
    s, half, r = sizes(u), w['slot_af'] / 2.0, w['sink_d'] / 2.0
    channel, out = -(s['drawer_l'] + u['end_gap']), []
    if sorted(-x for x, who in w['sole_screws'] if who == 'front') != sorted(u['sole_at']):
        out.append('the front sole\'s screws are not where sole_at puts them')
    for x, who in w['sole_screws']:
        lo, hi = (-u['foot_lap'], u['foot']) if who == 'front' else (-s['depth'], -u['foot_lap'])
        if x - r < lo + least_mm - 1e-9 or x + r > hi - least_mm + 1e-9:
            out.append('the head at %g comes within %g mm of the edge of the %s sole' % (x, least_mm, who))
    for xs in ([x for x, _ in w['sole_screws']], list(w['top_screws'])):
        out += ['the nut at %g comes within %g mm of the channel of the back' % (x, least_mm) for x in xs if x - half < channel + least_mm - 1e-9]
        out += ['the nuts at %g and %g share their wall' % (a, b) for a, b in zip(sorted(xs), sorted(xs)[1:]) if b - a - 2 * half < least_mm]
    return out


def front_pull(f, rail_long, pull_n):
    """One pull on the bar of a front plate (a FRONTS entry), for a moment, shared by its two posts. The posts stand on the web between the sunk middle and
    the groove for the rail; from there the pull runs into the lips that hook behind the rail. rail_long: mm of rail in the groove.
    -> dict(web_mm, shear_mpa: the web beside the posts, straight out of the plate, between its layers when it is printed on its back; bend_mpa: the web
    as the 45 degree flanks spread the lips, along the layers; plate_mpa: the web bent between
    a post lower than it and the lips; post_mpa: the posts pulled across their layers). No corner's stress raiser is counted."""
    if not (pull_n > 0 and rail_long > 0):
        raise ValueError('front_pull: a pull and a length of rail above 0')
    web = f['plate_t'] - f['sunk'] - f['rail_out'] - f['rail_play']
    if web <= 0:
        raise ValueError('front_pull: the sunk middle opens into the groove')
    lever = (f['rail_out'] + f['rail_play']) / 2.0 + web / 2.0
    span = f['rail_wide'] + 2 * f['rail_play']               # the web's free height; a stiff post presses at its own upper and lower edge
    free = max(0.0, (span - f['bar_h']) / 2.0)
    return dict(web_mm=web, plate_mpa=6.0 * pull_n / 4.0 * free / ((f['post'] + 2 * free) * web ** 2), shear_mpa=1.5 * pull_n / (4.0 * f['post'] * web), bend_mpa=6.0 * pull_n / 2.0 * lever / (rail_long * web ** 2),
                post_mpa=pull_n / (2.0 * f['post'] * f['bar_h']))


def against(u, room_mm, sag_max_mm, plan):
    """Everything that speaks against this unit, in words: ruled out, over the planning figure, or not fitting the printers.
    [] = nothing held speaks against it (which is not yet 'it holds'); what is open is in checks()."""
    return ['%s: %.3g %s, %s (%s)' % (k, c['value'], c['unit'], c['verdict'], c['what']) for k, c in checks(u, sag_max_mm, plan).items()
            if c['verdict'] in ('ruled out', 'over plan')] + ['%s does not fit the printers: %s' % kv for kv in fits_printer(u, room_mm).items() if kv[1]]
