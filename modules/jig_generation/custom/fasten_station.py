"""
@module jig_generation.custom.fasten_station

One socket for hands and robots at every screw of a jig (Dustin 2026-12-30: jigs for hand screws and docks for robot arms "should be as
similar as possible and/or the docks can just be attachments onto the handscrew versions").

  socket   part of the jig, round every screw hole: two openings, a pocket under a ledge, two stops
  nose     the other half: a tube with two lugs. Put in, turned 90 degrees against the way a screw is tightened, it stands on its stops:
           tightening pushes it further into its lock, and its angle is then known (what two pegs in a screw's rim need)
  bush     a nose with a guide hole for the driver: by hand
  dock     a nose below, the same socket above, and a cone that catches an arm's miss. Added to the hand jig, nothing else changes
  inserter a nose with a snout that carries two pegs, or one pin, and a screw that pushes them out to a fixed depth: turned by a hand
           screwdriver or by an arm's screwdriver head
  drill    a nose that turns freely on the bit of any hand drill (Dustin 2026-12-30: "docking adapters for standard hand-drills"): pushed in, not
  sleeve   turned, because the drill's drag presses it against the socket's wrong-way stop. The drill's chuck lands on its top and the bit
           then slides out of the screw a little before the screw is home, so the drill never tightens it; the last turn is by hand
  lock peg dropped through the nose's rim into the socket's stop, so that undoing a screw does not open the lock; a loop to hook a finger or
           a gripper through, nothing to pinch. The dock's own peg lies flush under its cone and is pushed out from below, plate in hand

Every part is a spec for the CAD worker (box, cylinder, prism, cone) in mm with z pointing DOWN into the work: the socket's and the noses'
z = 0 is the socket's top face, the dock's z = 0 its mouth. Named by the hash of generator version, knobs and geometry.
Turned quarter lugs are long-standing practice; own design. MODEL, NOT MEASURED.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-station-1'
#: mm and degrees unless said; the live JigKnobSet row knobs:STATION@... goes before it
STATION = dict(fit_gap_mm=0.15, head_gap_mm=0.3, tube_wall_mm=1.6, lug_out_mm=2.4, lug_high_mm=3.0, ledge_mm=3.0, pilot_mm=6.0, wall_mm=2.0,
               lug_deg=60.0, turn_deg=90.0, enter_play_deg=6.0, rim_mm=4.0, shank_across_flats_mm=6.35, guide_gap_mm=0.2, guide_high_mm=26.0,
               paddle_mm=[56.0, 12.0], arm_miss_mm=3.0, arm_tilt_deg=2.0, catch_extra_mm=0.6, cone_from_axis_deg=30.0, turn_catch_deg=4.0, arm_push_n=10.0, wedge_tilt_deg=3.0, lug_low_mm=1.0, edge_round_mm=4.0, arm_stiffness_n_mm=2.0,
               # isle's MuJoCo runs of this very head and dock, M6, friction 0.3, nine ways of error and lean: did the nose go in, every time
               entry_runs=[dict(miss_mm=3, tilt_deg=2, push_n=10, stiffness_n_mm=2, home=True), dict(miss_mm=3, tilt_deg=1, push_n=5, stiffness_n_mm=2, home=False),
                           dict(miss_mm=3, tilt_deg=3, push_n=10, stiffness_n_mm=2, home=False), dict(miss_mm=3.5, tilt_deg=2, push_n=20, stiffness_n_mm=2, home=False)], plate_mm=4.0,
               fence_mm=5.0, lug_out_of_size=0.4, lug_high_of_size=0.35, wall_of_size=0.3, lock_peg_of_size=0.5, fence_down_mm=20.0, fence_play_mm=0.2, edge_mm=3.0, left_proud_mm=1.0, tip_gap_mm=0.3, peg_tip_of_size=0.3, peg_gap_mm=0.1,
               peg_push_n=20.0, snout_wall_mm=1.2, drive_screw_mm=12.0, drive_nut_flats_mm=20.4, drive_nut_high_mm=10.8, cap_mm=5.0, follower_mm=4.0,
               friction=0.3, reaction_factor=1.25, material='pla')
NOT_MODELLED = ['the arm\'s springiness and the forces while a nose slides down the cone (isle\'s MuJoCo runs)', 'wear of the lugs over many screws',
                'warping of a printed plate', 'the ledge and lugs bending']


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        g = (lambda k, r=r: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
        if g('name') == 'knobs:STATION@' + VERSION:
            return dict(STATION, **json.loads(g('knobs_json') or '{}')), 'live JigKnobSet row'
    return dict(STATION), 'seed knob set'


# ---- shapes ---------------------------------------------------------------------------------------------------------
def _star(r_out, r_in, sectors, step=4.0):
    """a polygon of radius r_in with r_out inside the sectors [(from, to) degrees]"""
    pts = []
    edges = sorted((a % 360.0, (a % 360.0) + (b - a)) for a, b in sectors)
    at = edges[0][0]
    for a, b in edges + [(edges[0][0] + 360.0, None)]:
        for r, x0, x1 in ((r_in, at, a), (r_out, a, b)):
            if x1 is None or x1 - x0 < 1e-9:
                continue
            n = max(2, int(math.ceil((x1 - x0) / step)) + 1)
            pts += [(r * math.cos(math.radians(x0 + (x1 - x0) * i / (n - 1))), r * math.sin(math.radians(x0 + (x1 - x0) * i / (n - 1)))) for i in range(n)]
        at = b if b is not None else at
    out = []
    for p in pts:
        if not out or math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    return out[:-1] if math.dist(out[0], out[-1]) < 1e-6 else out


def _prism(pts, z0, h, at=(0.0, 0.0)):
    return dict(kind='prism', points=[[round(x + at[0], 5), round(y + at[1], 5)] for x, y in pts], z0=round(z0, 5), h=round(h, 5))


def _cyl(r, z0, h, at=(0.0, 0.0)):
    return dict(kind='cylinder', r=round(r, 5), h=round(h, 5), origin=[round(at[0], 5), round(at[1], 5), round(z0, 5)])


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _fuse(specs):
    out = specs[0]
    for s in specs[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(base, tools):
    return dict(kind='cut', base=base, tool=_fuse(tools))


def _lugs(mid, half):
    return [(mid - half, mid + half), (mid + 180.0 - half, mid + 180.0 + half)]


# ---- the interface --------------------------------------------------------------------------------------------------
def interface(k, bore_r, size):
    """every measure of socket and nose from the hole that must stay free, radius bore_r, and the screw's size. The gap grows with the tube so
    that a nose tilted by the arm's stated tilt cannot wedge (tilt < 2 gap / diameter / friction)"""
    r1 = bore_r + k['tube_wall_mm']
    out, wall = max(k['lug_out_mm'], k['lug_out_of_size'] * size), max(k['wall_mm'], k['wall_of_size'] * size)
    r2 = r1 + out
    c = max(k['fit_gap_mm'], math.ceil(math.radians(k['wedge_tilt_deg']) * k['friction'] * r1 * 100 - 1e-9) / 100.0)
    tall = max(k['lug_high_mm'], k['lug_high_of_size'] * size)
    pocket = tall + 2 * c + k['lug_low_mm']                              # lugs set lower: a leaning nose still clears the ledge and can turn
    high = k['ledge_mm'] + pocket + k['pilot_mm']
    half = k['lug_deg'] / 2.0
    stop = 180.0 - k['lug_deg'] - k['turn_deg'] - k['enter_play_deg']
    if stop < 10.0 or k['turn_deg'] < k['lug_deg'] + k['enter_play_deg']:
        raise ValueError('lugs of %g degrees turned by %g leave no stop or do not get under the ledge' % (k['lug_deg'], k['turn_deg']))
    return dict(bore_r=bore_r, tube_r=r1, lug_r=r2, socket_r=r2 + c + wall, wall=wall, lug_out=out, lug_high=tall, peg=k['lock_peg_of_size'] * size, gap=c, pocket=pocket, high=high, lug_half=half, stop_deg=stop,
                nose_long=high - 0.5)


def cone_deep(k, i):
    """the cone runs on to the socket's bore, or a nose a little off its axis would land on the flat ring that carries the lugs"""
    return (i['lug_out'] + k['arm_miss_mm'] + k['catch_extra_mm']) / math.tan(math.radians(k['cone_from_axis_deg']))


def neck(k, i):
    """how high a head must stay slim above the socket so that it clears the dock's cone"""
    return cone_deep(k, i) + 0.5


def neck_solids(k, i):
    """the slim part: it widens with the cone's own slope, so that a head rests on the bore's edge of a bare socket and in a dock's cone at the
    same height; in steps, always inside the cone"""
    out, z, step, slope = [], 0.0, 0.4, math.tan(math.radians(k['cone_from_axis_deg']))
    while i['tube_r'] + i['gap'] + z * slope < i['lug_r']:
        out.append(_cyl(i['tube_r'] + i['gap'] + z * slope, -z - step, step + 0.0))
        z += step
    return out + [_cyl(i['lug_r'], -neck(k, i) - 0.01, neck(k, i) + 0.01 - z)]


def socket_cuts(k, i, z0=0.0, at=(0.0, 0.0), rot=0.0):
    """what is taken out of solid for a socket whose top is at z0. Seen with z down, the lock turns towards smaller angles"""
    c, e = i['gap'], k['enter_play_deg']
    r1, r2 = i['tube_r'] + c, i['lug_r'] + c
    z1 = z0 + k['ledge_mm']
    into = [(a - k['turn_deg'], b) for a, b in _lugs(rot, i['lug_half'])]
    into = [(a, b + e) for a, b in into]                                # the far side is the stop: no play there
    return [_prism(_star(r2, r1, _lugs(rot, i['lug_half'] + e)), z0 - 1.0, k['ledge_mm'] + 1.0, at),
            _prism(_star(r2, r1, into), z1 - 0.001, i['pocket'] + 0.001, at),
            _cyl(r1, z0 - 1.0, i['high'] + 2.0, at)]


def nose_solids(k, i, z0=0.0, long=None):
    """tube and lugs of a nose hanging from a shoulder at z0; the lugs drawn as put in (at 0 degrees)"""
    zl = z0 + k['ledge_mm'] + i['gap'] + k['lug_low_mm']
    return [_cyl(i['tube_r'], z0 - 0.5, (long or i['nose_long']) + 0.5), _prism(_star(i['lug_r'], i['tube_r'] - 0.5, _lugs(0.0, i['lug_half'])), zl, i['lug_high'])]


def lock_hole(k, i, nose):
    """where the lock peg goes: down one of the socket's two stops, solid from top to bottom. On a nose as drawn (put in, not yet turned) the
    same place is a quarter turn ahead"""
    r = (i['tube_r'] + i['gap'] + i['socket_r']) / 2.0
    a = math.radians(i['lug_half'] + k['enter_play_deg'] + i['stop_deg'] / 2.0 + (k['turn_deg'] if nose else 0.0))
    return (r * math.cos(a), r * math.sin(a))


def strengths(manager, K):
    """what a printed jig may be asked, MPa, room and margin taken off: pull between layers, shear between layers, pressing"""
    from mech_fasteners.custom.fasteners import _g, _j, _rows
    from mech_fasteners.custom.print_layout import grain
    T, who, why = grain(manager, '')
    if why:
        return None, why
    crush = next((float(_j(_g(r, 'strengths_json'))['crush_flat']) for r in _rows(manager, 'MechPrintedPlastic') if _j(_g(r, 'strengths_json')).get('crush_flat')), None)
    f = K['use_at_most'] / K['margin_short']
    return dict(pull=T['layers'] * f, shear=T['shear_between'] * f, press=None if crush is None else crush * f, share=f), None


def holds(k, i, s):
    """what one locked socket holds: torque against its two stops, pull against its two lugs"""
    r = i['tube_r'] + i['lug_out'] / 2.0
    stop = (math.radians(i['stop_deg']) * r - i['peg'] / 2.0) * i['lug_high']   # two stops, one with the peg's hole down it
    face = i['lug_out'] * i['lug_high']
    lug = math.radians(k['lug_deg']) * i['tube_r'] * i['lug_high']
    seat = math.radians(k['lug_deg']) * r * i['lug_out']
    T = {'the stops shear off': 2 * stop * s['shear'] * r * 1e-3}
    F = {'the lugs shear off': 2 * lug * s['shear']}
    if s['press'] is not None:
        T['the stops are pressed flat'] = 2 * face * s['press'] * r * 1e-3
        F['the lugs are pressed flat'] = 2 * seat * s['press']
    a, b = min(T, key=T.get), min(F, key=F.get)
    return dict(torque_nm=T[a], torque_gives=a, pull_n=F[b], pull_gives=b)


def catches(k, i, docked, miss, tilt, turn, push=None, stiff=None):
    """what a nose still finds its way into; with the arm's push (N) and sideways stiffness (N/mm), whether the cone can shove it over"""
    c = i['gap']
    cone = k['arm_miss_mm'] + k['catch_extra_mm'] if docked else 0.0
    side = cone + c
    mu, D = k['friction'], 2 * i['tube_r']
    slide = math.degrees(math.atan(mu)) + k['cone_from_axis_deg'] < 90.0
    # two-point contact in the hole: no wedging once the nose is deeper than mu x D; before that its tilt must stay under 2 c / D / mu
    wedge = math.degrees(2 * c / D / mu)
    free = math.degrees(math.atan(2 * c / i['nose_long']))
    if docked:
        side = max([r['miss_mm'] for r in k['entry_runs'] if r['home']] or [0.0])
    out = dict(miss_mm=side, turn_deg=k['turn_catch_deg'], tilt_before_it_can_wedge_deg=wedge, tilt_left_when_home_deg=free, slides_down_the_cone=slide,
               cone_deep_mm=cone_deep(k, i) if docked else 0.0)
    out['tilt_across_the_cone_mm'] = math.sin(math.radians(tilt)) * i['nose_long']
    out['ok'] = (miss <= side if docked else miss + out['tilt_across_the_cone_mm'] <= side) and turn <= (k['turn_catch_deg'] if tilt <= 1 else 0.0) and slide
    out['tilt_ok'] = tilt <= wedge
    if docked:
        out['sideways_per_push'] = math.tan(math.radians(90.0 - k['cone_from_axis_deg']) - math.atan(mu)) if slide else 0.0
        push, stiff = k['arm_push_n'] if push is None else push, k['arm_stiffness_n_mm'] if stiff is None else stiff
        out.update(push_n=push, stiffness_n_mm=stiff, push_needed_at_least_n=stiff * miss / out['sideways_per_push'] if slide else None)
        easier = lambda r: miss <= r['miss_mm'] and tilt <= r['tilt_deg'] and push >= r['push_n'] and stiff <= r['stiffness_n_mm']  # noqa: E731
        harder = lambda r: miss >= r['miss_mm'] and tilt >= r['tilt_deg'] and push <= r['push_n'] and stiff >= r['stiffness_n_mm']  # noqa: E731
        seen = 'home' if any(r['home'] and easier(r) for r in k['entry_runs']) else 'stuck' if any(not r['home'] and harder(r) for r in k['entry_runs']) else 'not simulated'
        out.update(simulated=seen, ok=bool(out['ok'] and slide and push >= out['push_needed_at_least_n'] and seen == 'home'))
    return out


# ---- the parts ------------------------------------------------------------------------------------------------------
def bush(k, i):
    r = k['shank_across_flats_mm'] / math.sqrt(3.0) + k['guide_gap_mm']
    L, w = k['paddle_mm']
    nk = neck(k, i)
    top = -k['guide_high_mm']
    body = _fuse(nose_solids(k, i) + neck_solids(k, i) + [_cyl(i['socket_r'], -nk - k['rim_mm'], k['rim_mm']), _cyl(r + 3.0, top, k['guide_high_mm']),
                                      _box(-L / 2, L / 2, -w / 2, w / 2, -nk - k['rim_mm'] - 6.0, -nk - k['rim_mm'] + 0.5)])
    hole = lock_hole(k, i, True)
    deep = k['guide_high_mm'] + k['ledge_mm']
    return dict(spec=_cut(body, [_cyl(r, top - 1, deep + 1.0), _cyl(i['bore_r'], k['ledge_mm'], i['nose_long']),
                                 _cyl(i['peg'] / 2 + 0.1, -nk - k['rim_mm'] - 8, nk + k['rim_mm'] + 8.1, hole)]),
                guide_r_mm=r, guide_long_mm=deep)


def dock(k, i):
    """drawn from its mouth down"""
    cap = k['arm_miss_mm'] + k['catch_extra_mm']
    deep = cone_deep(k, i)
    r_in = i['lug_r'] + i['gap']
    mouth = r_in + cap
    foot = deep + i['high']                                              # where its own shoulder sits on the jig's socket
    # the worker's cone runs from dk_theo at z = 0 to d at z = k
    past = 0.4                                                          # a little into the bore, so that no two faces lie on each other
    cone = dict(kind='screw-iso7046', d=round(2 * (i['tube_r'] + i['gap'] - past * math.tan(math.radians(k['cone_from_axis_deg']))), 5), L=round(deep + past + 0.5, 5),
                dk=round(2 * mouth, 5), dk_theo=round(2 * mouth, 5), k=round(deep + past, 5))
    # the corner between cone and bore rounded, so that a leaning nose slides over it: in steps, never more than the round takes off
    R_, half = k['edge_round_mm'], math.radians(k['cone_from_axis_deg'])
    low, tall_ = deep + R_ * math.tan(half / 2.0), R_ * math.sin(half)
    n_ = max(1, int(math.ceil(tall_ / 0.2)))
    round_ = [_cyl(i['tube_r'] + i['gap'] + R_ - math.sqrt(R_ ** 2 - (tall_ * j / n_) ** 2), low - tall_ * (j + 1) / n_, tall_ / n_ + 0.05) for j in range(1, n_)]
    way_in = _prism(_star(r_in, i['tube_r'], _lugs(k['turn_deg'], i['lug_half'] + k['enter_play_deg'])), 0.0, deep + 0.5)
    wide = mouth + 1.2
    body = _fuse([_cyl(wide, 0.0, deep + 2.0), _cyl(i['socket_r'], 0.0, foot + k['rim_mm'])] + nose_solids(k, i, foot + k['rim_mm']))
    hole = lock_hole(k, i, True)
    return dict(spec=_cut(body, [cone, way_in] + round_ + socket_cuts(k, i, deep, rot=k['turn_deg']) + [_cyl(i['bore_r'], 0.0, foot + k['rim_mm'] + i['nose_long'] + 1),
                                                                   _cyl(i['peg'] / 2 + 0.1, 0.0, foot + k['rim_mm'] + 0.1, hole)]),
                mouth_r_mm=mouth, wide_r_mm=wide, cone_deep_mm=deep, raises_mm=foot + k['rim_mm'], lifts_mm=i['high'] + k['rim_mm'], peg_long_mm=i['high'] + k['rim_mm'] + k['ledge_mm'])


def drill_sleeve(k, i):
    """sleeve and setting gauge. `tip` = how deep the bit may reach, from the socket's top: the screw's head stands that much proud when let go"""
    r = k['shank_across_flats_mm'] / math.sqrt(3.0) + k['guide_gap_mm']
    nk, top = neck(k, i), k['guide_high_mm']
    body = _fuse(nose_solids(k, i) + neck_solids(k, i) + [_cyl(i['socket_r'], -top, top - nk)])
    tip = i['high'] - k['left_proud_mm']
    past = dict(jig=tip - i['nose_long'], dock=tip + i['high'] + k['rim_mm'] - i['nose_long'])      # bit beyond the sleeve's lower end
    deep = past['dock']
    gauge = _cut(_fuse([_cyl(i['tube_r'], 0.0, deep + 4.0), _cyl(i['bore_r'] - k['tip_gap_mm'], deep + 3.5, 0.5 - past['jig'])]), [_cyl(r + 1.0, -1.0, deep + 1.0)])
    return dict(sleeve=_cut(body, [_cyl(r, -top - 1.0, top + k['ledge_mm'] + 1.0), _cyl(i['bore_r'], k['ledge_mm'], i['nose_long'])]), gauge=gauge, past=past,
                bit_out_of_chuck_mm={w: top + i['nose_long'] + v for w, v in past.items()}, guide_long_mm=top + k['ledge_mm'], guide_r_mm=r)


def lock_peg(k, i):
    r = i['peg'] / 2.0
    ring = _cut(_cyl(11.0, 0.0, 3.0), [_cyl(8.0, -1.0, 5.0)])
    return _fuse([ring, _box(-r, r, 10.0, 10.0 + 7.0 + k['rim_mm'] + 6.0 + neck(k, i) + k['ledge_mm'], 1.5 - r * 0.7, 1.5 + r * 0.7)])


def inserter(k, i, holds_, d, long, at_r, snout):
    """barrel, follower: `holds_` pieces of size d and length long at radius at_r (0 = one pin in the middle); snout beyond the nose"""
    r_bore = d / 2.0 + k['peg_gap_mm']
    fl = neck(k, i) + k['rim_mm']                                           # floor under the cavity: slim below, full width above
    spots = [(at_r, 0.0), (-at_r, 0.0)] if holds_ == 2 else [(0.0, 0.0)]
    # turned home by -90 degrees the pieces must stand on the socket's 0 degree line: drawn a quarter ahead
    spots = [(-y, x) for x, y in spots]
    r_cav = max(at_r + r_bore + 0.6, k['drive_screw_mm'] / 2.0 + 0.8)
    nut = k['drive_nut_flats_mm'] + 0.3
    R = max(i['socket_r'], nut / math.sqrt(3.0) + 2.4, r_cav + 2.0)
    room = long + 1.0 + k['follower_mm']
    z_nut = -(fl + room + k['drive_nut_high_mm'] + 0.3)
    top = z_nut - k['cap_mm']
    end = i['nose_long'] + snout
    r_sn = i['bore_r'] - i['gap']
    # no lock peg here: drawing the screw back turns it with a tenth of what tightening asks
    body = [_cyl(R, top, -top - neck(k, i))] + neck_solids(k, i) + nose_solids(k, i)
    if snout > 0:
        body.append(_cyl(r_sn, i['nose_long'] - 0.5, snout + 0.5))
    cuts = [_cyl(k['drive_screw_mm'] / 2 + 0.3, top - 1, k['cap_mm'] + k['drive_nut_high_mm'] + 2), _box(-nut / 2, nut / 2, -R - 1, nut / 2 * 2 / math.sqrt(3.0), z_nut, z_nut + k['drive_nut_high_mm'] + 0.3),
            _cyl(r_cav, -fl - room, room)] + [_cyl(r_bore, -fl - 1, fl + end + 2, p) for p in spots]
    reach = fl + end                                            # from the cavity's floor to the snout's end
    prong = reach + 0.0
    foll = _fuse([_cyl(r_cav - 0.3, 0.0, k['follower_mm'])] + [_cyl(d / 2.0 - 0.1, k['follower_mm'] - 0.5, prong + 0.5, p) for p in spots])
    return dict(barrel=_cut(_fuse(body), cuts), follower=foll, outside_r_mm=R, high_mm=-top, end_mm=end, stroke_mm=long + 1.0, spots=spots,
                loads_from='below: push the pieces up into the snout; they push the follower back')


# ---- analyses -------------------------------------------------------------------------------------------------------
def _setup(manager, size, head_d, bore_d, pegs):
    """-> (knobs, where from, printed screw rule, screw answer, interface, strengths, why not)"""
    from mech_fasteners.custom.printed_screws import printed_screw, rule
    k, src = knobs(manager)
    K, why = rule(manager, '')
    if why:
        return None, why
    d = _num(size)
    if d is None:
        return None, 'size_mm not stated: which screw?'
    scr = printed_screw(manager, d_mm=d)
    if not scr.get('ok'):
        return None, scr.get('refusal')
    hd = _num(head_d) or scr['head_d_mm']
    peg = K['peg_of_size'] * d if pegs else 0.0
    r = max((_num(bore_d) or 0.0) / 2.0, hd / 2.0 + k['head_gap_mm'], (hd / 2.0 + peg / 2.0 + k['snout_wall_mm'] + k['peg_gap_mm'] + 2 * k['fit_gap_mm']) if pegs else 0.0)
    try:
        i = interface(k, r, d)
    except ValueError as e:
        return None, str(e)
    s, why = strengths(manager, K)
    if why:
        return None, why
    return dict(k=k, src=src, K=K, d=d, scr=scr, head_d=hd, peg=peg, i=i, s=s), None


def _yes(v):
    return str(v).strip().lower() in ('yes', 'true', '1', 'on')


def _name(q, what):
    from mech.custom.assembly_geometry import sha
    return 'jig:%s-%s' % (what, sha(dict(v=VERSION, k=q['k'], i=q['i'], d=q['d']))[:12])


def _five(q, share):
    """torque a recess stands with only a share of its depth in use"""
    b = q['scr'].get('bed_flat')
    whole = b['recess_breaks_at_nm'] if b else q['scr']['twists']['recess is crushed']
    return whole / q['K']['margin_short'] * max(0.0, share)


@read_only
def fasten_station(manager=None, size_mm='', head_d_mm='', bore_d_mm='', pegs='', torque_nm='', arm_miss_mm='', arm_tilt_deg='', arm_turn_deg='', arm_push_n='',
                   arm_stiffness_n_mm=''):
    """analysis jgn-fasten-station"""
    q, why = _setup(manager, size_mm, head_d_mm, bore_d_mm, _yes(pegs))
    if why:
        return dict(ok=False, error=why)
    k, i, scr = q['k'], q['i'], q['scr']
    say = lambda v, key: k[key] if _num(v) is None else _num(v)  # noqa: E731
    miss, tilt, turn = say(arm_miss_mm, 'arm_miss_mm'), say(arm_tilt_deg, 'arm_tilt_deg'), _num(arm_turn_deg) or 0.0
    T = _num(torque_nm) or scr['allowed_torque_nm']
    h, need = holds(k, i, q['s']), k['reaction_factor'] * T
    B, D = bush(k, i), dock(k, i)
    peg = math.pi / 4 * i['peg'] ** 2 * q['s']['shear'] * math.hypot(*lock_hole(k, i, True)) * 1e-3
    checks = dict(
        torque=dict(verdict='passes' if h['torque_nm'] >= need else 'fails', needs_nm=need, holds_nm=h['torque_nm'], gives_way=h['torque_gives'],
                    why='tightening torque x %g (ruling D-mfc-1); the lock is turned further shut by it' % k['reaction_factor']),
        lock_peg=dict(verdict='passes' if peg >= need else 'fails', holds_nm=peg, d_mm=i['peg'], why='only for undoing a screw'))
    tip = {}
    for who, extra in (('hand', 0.0), ('arm, dock on', D['lifts_mm'])):
        long = B['guide_long_mm'] if who == 'hand' else i['nose_long']
        slack = k['guide_gap_mm'] if who == 'hand' else i['gap']
        lean = math.degrees(math.atan(2 * slack / long))
        below = i['high'] - k['ledge_mm'] if who == 'hand' else i['high'] + 0.5
        tip[who] = dict(leans_at_most_deg=lean, bit_off_axis_mm=slack + i['gap'] * (1 if who == 'hand' else 2) + 2 * slack / long * below,
                        head_off_axis_mm=k['head_gap_mm'], bit_longer_by_mm=extra)
        point = tip[who]['bit_off_axis_mm'] + tip[who]['head_off_axis_mm']
        tip[who].update(bit_point_needed_mm=point, torque_left_with_that_point_nm=scr['allowed_torque_nm'] if point < 0 else min(
            scr['allowed_torque_nm'], _five(q, 1.0 - point / scr['recess']['depth'])))
    caught = {w: catches(k, i, w == 'dock', miss, tilt, turn, _num(arm_push_n), _num(arm_stiffness_n_mm)) for w in ('dock', 'bare socket')}
    checks['arm_entry'] = dict(verdict='passes' if caught['dock']['ok'] and caught['dock']['tilt_ok'] else 'fails', asked=dict(miss_mm=miss, tilt_deg=tilt, turn_deg=turn), **caught['dock'])
    return dict(ok=True, design=_name(q, 'station'), knob_source=q['src'], version=VERSION, size_mm=q['d'], pegs=bool(q['peg']), head_d_mm=q['head_d'],
                interface={a: (round(b, 4) if isinstance(b, float) else b) for a, b in i.items()}, holds=h, checks=checks,
                verdict='passes' if all(c['verdict'] == 'passes' for c in checks.values()) else 'fails',
                catches=caught, at_the_screw=tip, least_pitch_mm=dict(sockets=2 * i['socket_r'] - i['wall'], docks_at_once=2 * D['wide_r_mm'] + 0.5,
                                                                    dock_beside_a_bush=D['wide_r_mm'] + k['paddle_mm'][0] / 2),
                high_mm=dict(socket=i['high'], with_bush=i['high'] + k['guide_high_mm'], with_dock=i['high'] + D['raises_mm']),
                parts=dict(bush=dict(spec=B['spec'], quantity=1), dock=dict(spec=D['spec'], quantity=1), **{'lock-peg': dict(spec=lock_peg(k, i), quantity=1), 'dock-peg': dict(spec=_cyl(i['peg'] / 2.0, 0.0, D['peg_long_mm']), quantity=1)}),
                routes=dict(hand='drop the screw in, put the bush in, turn it with the paddle, drive through it; move the bush to the next socket',
                            machine='the dock stays on by the same quarter turn; the arm lowers its head into the cone, turns 90 degrees and drives'),
                not_modelled=NOT_MODELLED)


@read_only
def fasten_jig(manager=None, size_mm='', stations='', width_mm='', edge_in_mm='', sole_mm='', head_d_mm='', bore_d_mm='', pegs='', torque_nm='', mirror='', fence='', deck='', rows=''):
    """analysis jgn-fasten-jig: jigs with a socket at every screw of a flat part with two rows of screws, one along each side edge"""
    q, why = _setup(manager, size_mm, head_d_mm, bore_d_mm, _yes(pegs))
    if why:
        return dict(ok=False, error=why)
    try:
        X = sorted(float(x) for x in (json.loads(stations) if isinstance(stations, str) else stations))
    except (TypeError, ValueError):
        X = []
    W, e, t = _num(width_mm), _num(edge_in_mm), _num(sole_mm)
    try:
        Ys = sorted(float(y) for y in (json.loads(rows) if isinstance(rows, str) and rows.strip() else rows or ([e, W - e] if e and W else [])))
    except (TypeError, ValueError):
        Ys = []
    if not X or not W or not Ys or not t or Ys[0] <= 0 or Ys[-1] >= W:
        return dict(ok=False, error='state stations (JSON list, mm from the edge of THIS part that the short fence touches; a foot that reaches out moves that edge), width_mm, sole_mm (part thickness) and where the rows lie: edge_in_mm (one along each side) or rows (JSON list, mm '
                                    'from the fence side)')
    e = Ys[0]
    fence = fence or 'both'
    if fence not in ('both', 'own-edge'):
        return dict(ok=False, error='a fence reaches down over the part below (both) or stays on the part\'s own edge (own-edge), not %r' % fence)
    k, i = q['k'], q['i']
    pitch = 2 * i['socket_r'] - i['wall']
    near = min((b - a for a, b in zip(Ys, Ys[1:])), default=pitch)
    if near < pitch - 1e-9:
        return dict(ok=False, error='two rows are %.3g mm apart, two sockets need %.3g' % (near, pitch))
    sets = []
    for x in X:                                                         # screws too close for one jig go to the next
        for s_ in sets:
            if x - s_[-1] >= pitch - 1e-9:
                s_.append(x)
                break
        else:
            sets.append([x])
    from mech.custom.part_source import _density
    rho, _nm, rho_from = _density(manager, k['material'])
    T = _num(torque_nm) or q['scr']['allowed_torque_nm']
    need = k['reaction_factor'] * T
    jigs = []
    for n, xs in enumerate(sets):
        g, f = k['fence_play_mm'], k['fence_mm']
        x1 = xs[-1] + i['socket_r'] + k['edge_mm']
        spots = [(x, y) for x in xs for y in Ys]
        zb, zt = i['high'], i['high'] - k['plate_mm']
        reach = max(i['socket_r'] - (W - Ys[-1]), 0.0)
        solids = [_box(-g - f, x1, -g - f, W + reach, zt, zb), _box(-g - f, -g, -g - f, W + reach, zt, zb + t * 0.7),
                  _box(-g - f, x1, -g - f, -g, zt, zb + (t + k['fence_down_mm'] if fence == 'both' else t - 1.0))] + [_cyl(i['socket_r'], 0.0, i['high'], p) for p in spots]
        sg = -1.0 if _yes(mirror) else 1.0
        spots = [(x, sg * y) for x, y in spots]
        for b_ in solids[:3]:                                           # the twin for the other hand: plate and fences only, never the lock's sense
            if sg < 0:
                b_['origin'][1] = round(-b_['origin'][1] - b_['size'][1], 5)
        solids[3:] = [_cyl(i['socket_r'], 0.0, i['high'], p) for p in spots]
        lh = lock_hole(k, i, False)
        cuts = [c for p in spots for c in socket_cuts(k, i, 0.0, p)] + [_cyl(i['peg'] / 2 + 0.1, -1.0, i['high'] + 2.0, (p[0] + lh[0], p[1] + lh[1])) for p in spots]
        window = (e + i['socket_r'] + 4, Ys[-1] - i['socket_r'] - 4)
        if not _yes(deck) and window[1] - window[0] > 20 and x1 - 12 > 12:
            ya, yb = sorted((sg * window[0], sg * window[1]))
            cuts.append(_box(12.0, x1 - 12.0, ya, yb, zt - 1, zb + 1))
        span = max(xs) - min(xs) if len(xs) > 1 else x1
        jigs.append(dict(name=_name(q, 'plate%d' % (n + 1)), stations_mm=xs, sockets=len(spots), spec=_cut(_fuse(solids), cuts),
                         box_mm=[round(x1 + g + f, 1), round(W + reach + g + f, 1), round(i['high'] + (t + k['fence_down_mm'] if fence == 'both' else t - 1.0), 1)],
                         sockets_at_mm=[[round(a, 3), round(b, 3)] for a, b in spots],
                         fence_push_n=need / (span * 1e-3), density=rho, density_from=rho_from))
    scr = q['scr']
    lift = k['peg_push_n'] * k['reaction_factor']
    free = (scr['hole_d_mm'] - (q['d'] - q['K']['gap_mm'] / 2)) / 2.0
    return dict(ok=True, version=VERSION, knob_source=q['src'], size_mm=q['d'], jigs=jigs, least_pitch_mm=pitch,
                split_why='' if len(sets) == 1 else 'screws nearer than %.3g mm cannot have a socket each in one jig' % pitch,
                fence=fence, locates=['the outer side face: a long fence that also reaches the part below, so both stand flush' if fence == 'both' else
                         'the part\'s own side edge, clear of what it stands on: something else must set the part below', 'the edge the stations are counted from: a short fence on this part only; it does not set this part along the one below'],
                mirrored=_yes(mirror), other_edge='a part whose free side is on the other hand takes the mirrored twin (mirror=yes); screw each part on '
                                                  'while one of its sides is still free: a middle part first, never last. No jig locates in a screw\'s hole',
                axis_error_mm=dict(jig=k['fence_play_mm'], screw_can_take=free, verdict='passes' if k['fence_play_mm'] <= free else 'fails'),
                held='by the flat of the hand on the plate, or a clamp on its land; nothing to pinch and nothing screwed on',
                hold_down=dict(what='only the inserter lifts it, through the lugs into the plate', lift_n=lift, weight_kg=lift * Ys[-1] / (W / 2.0) / 9.81, where='on the '
                               'closed deck between the sockets (deck=yes)', why='the lift at the far row tips the plate over its fence side, the weight in the middle'), not_modelled=NOT_MODELLED)


@read_only
def pin_inserter(manager=None, size_mm='', kind='', pin_d_mm='', pin_long_mm='', push_n='', dock_on='', head_d_mm='', bore_d_mm=''):
    """analysis jgn-pin-inserter"""
    kind = kind or 'pegs'
    if kind not in ('pegs', 'pin'):
        return dict(ok=False, error='an inserter holds pegs (two, for a screw\'s rim) or a pin (one), not %r' % kind)
    q, why = _setup(manager, size_mm, head_d_mm, bore_d_mm, kind == 'pegs')
    if why:
        return dict(ok=False, error=why)
    from mech_fasteners.custom import printed_screw as P
    from mech_fasteners.custom.printed_screws import COARSE
    k, i, K, s = q['k'], q['i'], q['K'], q['s']
    d = q['peg'] if kind == 'pegs' else _num(pin_d_mm)
    long = _num(pin_long_mm) or (K['peg_depth_of_head'] * q['scr']['head_h_mm'] if kind == 'pegs' else None)
    if not d or not long:
        return dict(ok=False, error='state pin_d_mm and pin_long_mm')
    at_r = q['head_d'] / 2.0 if kind == 'pegs' else 0.0
    room = i['bore_r'] - i['gap'] - k['snout_wall_mm'] - k['peg_gap_mm'] - at_r - d / 2.0
    if room < -1e-9:
        return dict(ok=False, error='a pin of %.3g mm does not fit through a station made for M%g: it takes at most %.3g' % (d, q['d'], d + 2 * room))
    D = dock(k, i)
    on = _yes(dock_on)
    snout = 0.5 + (D['lifts_mm'] if on else 0.0)
    g = inserter(k, i, 2 if kind == 'pegs' else 1, d, long, at_r, snout)
    F = _num(push_n) or k['peg_push_n']
    n = 2 if kind == 'pegs' else 1
    t = P.thread_dims(k['drive_screw_mm'], COARSE[k['drive_screw_mm']], K['gap_mm'])
    per = P.torque_per_newton(t, k['friction'], k['friction'], 6.0)      # its rounded end rubs on the follower, 6 mm across
    T = F * per['all'] * 1e-3
    h = holds(k, i, s)
    press = None if s['press'] is None else n * math.pi / 4 * (d - 2 * k['peg_tip_of_size'] * d * 0.5) ** 2 * s['press']
    chain = dict(jig=k['fence_play_mm'], sockets=i['gap'] * (2 if on else 1), snout=k['peg_gap_mm'])
    err, catch = sum(chain.values()), k['peg_tip_of_size'] * d
    checks = dict(finds_its_hole=dict(verdict='passes' if err <= catch else 'fails', off_by_at_most_mm=err, tip_catches_mm=catch, adds_up=chain,
                                      if_not='use it without the dock, where the arm is taught its place, or a longer point on the pin'),
                  push=dict(verdict='unknown' if press is None else 'passes' if press >= F else 'fails', push_n=F, pieces_take_n=press),
                  lock=dict(verdict='passes' if h['pull_n'] >= F * k['reaction_factor'] and h['torque_nm'] >= T * k['reaction_factor'] else 'fails',
                            lifts_n=F, socket_holds_n=h['pull_n'], turning_nm=T, socket_holds_nm=h['torque_nm']))
    lifts = k['lug_low_mm'] + 2 * i['gap']                               # before its lugs meet the ledge
    order = ('fails', 'unknown', 'passes')
    return dict(ok=True, design=_name(q, 'inserter-' + kind), version=VERSION, head_kind='pin-inserter', holds=kind, pieces=n, piece=dict(d_mm=d, long_mm=long, tip_mm=catch),
                dock_on=on, stroke_mm=g['stroke_mm'], turns=g['stroke_mm'] / COARSE[k['drive_screw_mm']], drive=dict(
                    screw='printed M%g with its nut (mech-printed-screw, mech-printed-nut)' % k['drive_screw_mm'], bit=printed_bit(manager, k), torque_nm=T, push_n=F),
                box_mm=dict(across=2 * g['outside_r_mm'], above_the_socket=g['high_mm'], below=g['end_mm']),
                parts=dict(barrel=dict(spec=g['barrel'], quantity=1), follower=dict(spec=g['follower'], quantity=1)),
                pieces_at_mm=g['spots'], may_end_proud_mm=lifts, proud_why='the push lifts the head until its lugs meet the ledge: hold it down, or press the last bit home', loads=g['loads_from'], jig_hold_down_n=F * k['reaction_factor'], checks=checks,
                verdict=min((c['verdict'] for c in checks.values()), key=order.index),
                grip='a rubber ring or a strip of foam in the snout keeps the pieces from falling: they weigh a tenth of a gram, but no grip is held or tested',
                routes=dict(hand='load, put it in the socket, turn to the stop, turn the screw until it stops', machine='the same barrel on the arm\'s coupling, its screw '
                            'turned by the arm\'s driver'), not_modelled=NOT_MODELLED + ['the push a printed pin really needs: %g N is a KNOB' % k['peg_push_n']])


@read_only
def drill_adapter(manager=None, size_mm='', head_d_mm='', bore_d_mm='', hand_miss_mm='', hand_tilt_deg=''):
    """analysis jgn-drill-sleeve"""
    q, why = _setup(manager, size_mm, head_d_mm, bore_d_mm, False)
    if why:
        return dict(ok=False, error=why)
    k, i, scr = q['k'], q['i'], q['scr']
    if k['left_proud_mm'] >= scr['recess']['depth']:
        return dict(ok=False, error='left %.3g mm proud, the bit would never have reached into a recess %.3g deep' % (k['left_proud_mm'], scr['recess']['depth']))
    d = drill_sleeve(k, i)
    lean = math.degrees(math.atan(2 * k['guide_gap_mm'] / d['guide_long_mm']))
    miss, tilt = _num(hand_miss_mm), _num(hand_tilt_deg) or 0.0
    caught = {w: catches(k, i, w == 'dock', miss or 0.0, tilt, 0.0) for w in ('dock', 'bare socket')}
    out = dict(ok=True, design=_name(q, 'drill-sleeve'), version=VERSION, size_mm=q['d'], parts=dict(sleeve=dict(spec=d['sleeve'], quantity=1), gauge=dict(spec=d['gauge'], quantity=1)),
               fits='any drill that takes a 1/4 inch hexagon bit or bit holder; nothing is fixed to the drill',
               bit=dict(tip=scr['recess'].get('bit'), out_of_chuck_mm=d['bit_out_of_chuck_mm'], beyond_the_sleeve_mm=d['past'],
                        set_by='the gauge: its hollow end for use with the dock, its stepped end without'),
               lets_go=dict(head_left_proud_mm=k['left_proud_mm'], turns_left=k['left_proud_mm'] / _pitch(q), finish_by_hand_at_nm=scr['allowed_torque_nm']),
               leans_at_most_deg=lean, catches=caught,
               screw_breaks_at_nm=scr['breaking_torque_nm'],
               careful=['a screw that binds on the way in still gets the drill\'s whole torque and breaks: lowest clutch step, slowest speed, first on a '
                        'spare screw and nut', 'what torque a drill\'s lowest clutch step gives is not held', 'the chuck rubs on the sleeve\'s top while it '
                        'lands: let go of the trigger then'],
               test=dict(what='does the dock help a hand?', ways=['free hand, no jig', 'drill sleeve in the bare socket', 'drill sleeve in the dock'], screws_each=10,
                         order='mixed, not one way after the other', write_down=['seconds from picking the drill up to letting go', 'tries until the sleeve or bit was in',
                                                                                'screws that went in crooked, broke or stripped', 'how far the head stands proud, mm']),
               not_modelled=NOT_MODELLED + ['heat of the turning bit in the sleeve'])
    if miss is not None:
        out['hand_entry'] = dict(asked=dict(miss_mm=miss, tilt_deg=tilt), **{w.replace(' ', '_'): bool(c['ok'] and c['tilt_ok']) for w, c in caught.items()})
    return out


def _pitch(q):
    from mech_fasteners.custom.printed_screws import COARSE
    return COARSE[q['d']]


def printed_bit(manager, k):
    from mech_fasteners.custom.printed_screws import printed_screw
    r = printed_screw(manager, d_mm=k['drive_screw_mm'])
    return r['recess'].get('bit') if r.get('ok') else None
