"""
@module robot_mounts.custom.sleeve_mechanism

The three-position sliding dog sleeve of a switched joint (SwitchedJointSleeveMechanism): whether it is a sound
mechanism, from its own geometry, the material model's strength and friction, and plain statics; and the twin's
selector that moves such sleeves, so the controller's order of a change of joint is tested against the geometry.

All at the SLEEVE's shaft unless a name says `at_axis` (times the mount's ratio for torque, divided by it for angle).

  clearance per set        c = 2 pi r / N - 2 t                      what the pitch leaves beside two teeth
  allowables               sigma = yield / safety factor, tau = sigma / sqrt(3)   (distortion energy)
  force a set can carry    n = N * share; the least of
                             shear at the root        n w t tau
                             bearing on the flanks    n w h sigma
                             bending of the dog       n w t^2 sigma / (3 h)       (load at half depth)
  torque                   r * that force
  axial push of a flank    with phi = atan(mu):  F_axial = (T / r) tan(alpha - phi) pushing the sleeve OUT when
                           alpha > phi; otherwise the flanks hold themselves, and sliding out under load needs
                           (T / r) tan(phi - alpha)
  never free               overlap = h_ground + h_drive - stroke > 0
  middle place             x = (stroke - h_drive + h_ground) / 2: each set in by half the overlap

What follows from those, each in the answer: the torque the lock holds with no power (strength, and the spring
against the flanks' push), the torque the connection carries (strength, and the actuator against spring and push),
up to what load the lock can be released and the spring can pull the sleeve home, the window in which the joint
must rest for the lock to enter, the play of a locked joint, and how far a joint can move if power is lost.

Not modelled, said in every answer: the sleeve's spline, shafts and ring fixings; impact when dogs meet; wear and
fatigue; friction of the sleeve on its spline. Unknown is None with words.
"""
import math

from polariNoCode.analysis_calls import read_only
from robot_mounts.custom import mount_map as MM

CLASS = 'SwitchedJointSleeveMechanism'
NOT_MODELLED = ('the sleeve\'s spline, the shafts and how the rings are fixed', 'impact when the dogs meet',
                'wear and fatigue of the dog faces', 'friction of the sleeve on its spline')
METHOD = ('allowable stress = yield / safety factor; allowable shear = that / sqrt(3) (distortion energy); a set '
          'carries the least of root shear, flank bearing and dog bending over the stated share of its dogs; a flank '
          'at angle alpha with friction mu pushes the sleeve out with (T / r) tan(alpha - atan mu)')
_NUMS = ('dog_mean_radius_m', 'dog_radial_width_m', 'ground_engagement_m', 'ground_tooth_thickness_m', 'drive_engagement_m',
         'drive_tooth_thickness_m', 'stroke_m', 'spring_preload_n', 'actuator_force_n', 'actuator_stroke_m',
         'actuator_travel_time_s', 'load_sharing_fraction', 'safety_factor')


def read(manager, mount_name):
    """The sleeve mechanism of a switched mount, checked for being stated -> dict(the row's fields, mount, ratio)."""
    mount = MM.read(manager, mount_name)
    if mount['variant'] != 'switched':
        raise ValueError("mount '%s' is %s: a sleeve mechanism belongs to a switched joint" % (mount_name, mount['variant']))
    rows = [r for r in MM._rows(manager, CLASS) if MM._g(r, 'mount_ref') == mount_name]
    if len(rows) != 1:
        raise ValueError("mount '%s' has %d %s rows; it needs exactly one" % (mount_name, len(rows), CLASS))
    r = rows[0]
    d = dict(r) if isinstance(r, dict) else {k: v for k, v in vars(r).items() if not k.startswith('_')}
    name = d.get('name')
    for f in ('source', 'sleeve_material_ref', 'ring_material_ref', 'actuator_kind'):
        if not d.get(f):
            raise ValueError("sleeve mechanism '%s' does not state its %s" % (name, f))
    for f in _NUMS:
        d[f] = MM._pos("sleeve mechanism '%s': %s" % (name, f), d.get(f))
    for f in ('ground_dog_count', 'drive_dog_count'):
        MM._count("sleeve mechanism '%s': %s" % (name, f), d.get(f))
    for f in ('ground_flank_angle_deg', 'drive_flank_angle_deg', 'spring_rate_n_per_m'):
        v = d.get(f)
        if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError("sleeve mechanism '%s': %s is not stated (0 is a statement; nothing is not)" % (name, f))
        d[f] = float(v)
    if d['spring_rate_n_per_m'] < 0 or d['load_sharing_fraction'] > 1 or d['safety_factor'] < 1:
        raise ValueError("sleeve mechanism '%s': a spring rate is 0 or more, a load share at most 1, a safety factor 1 or more" % name)
    if max(abs(d['ground_flank_angle_deg']), abs(d['drive_flank_angle_deg'])) >= 45:
        raise ValueError("sleeve mechanism '%s': a flank angle of 45 degrees or more is not a dog" % name)
    t = MM.transmission(mount)
    return dict(d, mount=mount, ratio=t['ratio'], switched=t['switched'])


def places(m):
    """The sleeve's three places and what is engaged where -> dict(overlap_m, middle_m, stroke_m, never_free)."""
    overlap = m['ground_engagement_m'] + m['drive_engagement_m'] - m['stroke_m']
    return dict(overlap_m=overlap, never_free=overlap > 0, stroke_m=m['stroke_m'],
                middle_m=(m['stroke_m'] - m['drive_engagement_m'] + m['ground_engagement_m']) / 2.0 if overlap > 0 else None,
                free_band_m=-overlap if overlap <= 0 else 0.0)


def _set(m, which, depth, sigma):
    """One dog set at engagement `depth` -> dict(count, clearance_m, force_n by mode, torque_nm, governs)."""
    r, w = m['dog_mean_radius_m'], m['dog_radial_width_m']
    n, t = m[which + '_dog_count'], m[which + '_tooth_thickness_m']
    pitch = 2.0 * math.pi * r / n
    c = pitch - 2.0 * t
    if c <= 0:
        raise ValueError("sleeve mechanism '%s': %d %s dogs of %g m do not fit round a mean radius of %g m (two teeth "
                         "per pitch of %g m leave no clearance)" % (m['name'], n, which, t, r, pitch))
    out = dict(count=n, pitch_rad=2.0 * math.pi / n, clearance_m=c, play_rad=c / r, depth_m=depth, force_n=None, torque_nm=None, governs=None)
    if sigma is not None:
        share = n * m['load_sharing_fraction']
        f = dict(shear=share * w * t * sigma / math.sqrt(3.0), bearing=share * w * depth * sigma,
                 bending=share * w * t * t * sigma / (3.0 * depth))
        g = min(f, key=f.get)
        out.update(force_n=f, torque_nm=r * f[g], governs=g)
    return out


def _least(*v):
    """The least of some limits; None (unknown) wins over a number, inf means 'this does not limit'."""
    return None if any(x is None for x in v) else min(v)


def check(m, strength, demand=None):
    """The mechanism against statics. strength: dict(yield_pa, mu, sources [words], gaps [words]) from the material
    model (materials()); a value that is None leaves what depends on it unknown. demand: optional dict(
    hold_torque_at_axis_nm, drive_torque_at_axis_nm, unit_position_error_rad, joint_rest_error_at_axis_rad).
    -> dict(verdict sound | not-sound | unknown, findings, unknown, hazards, places, ground, drive, ...)"""
    demand = demand or {}
    findings, unknown, hazards = [], list(strength.get('gaps') or []), []
    ratio, r, sw = m['ratio'], m['dog_mean_radius_m'], m['switched']
    sigma = None if strength.get('yield_pa') is None else strength['yield_pa'] / m['safety_factor']
    mu = strength.get('mu')
    phi = None if mu is None else math.degrees(math.atan(mu))
    pl = places(m)
    if not pl['never_free']:
        findings.append('the two engagements together (%g m) are not longer than the stroke (%g m): over %g m of travel the '
                        'sleeve is in neither ring and the joint is free' % (m['ground_engagement_m'] + m['drive_engagement_m'],
                                                                           m['stroke_m'], pl['free_band_m']))
    if m['actuator_stroke_m'] < m['stroke_m']:
        findings.append('the actuator travels %g m; the sleeve needs %g m' % (m['actuator_stroke_m'], m['stroke_m']))
    half = pl['overlap_m'] / 2.0 if pl['never_free'] else None
    ground, drive = _set(m, 'ground', m['ground_engagement_m'], sigma), _set(m, 'drive', m['drive_engagement_m'], sigma)
    middle = None if half is None else dict(ground=_set(m, 'ground', half, sigma), drive=_set(m, 'drive', half, sigma))
    spring_home, spring_out = m['spring_preload_n'], m['spring_preload_n'] + m['spring_rate_n_per_m'] * m['stroke_m']
    net_home, net_out = m['actuator_force_n'] - spring_home, m['actuator_force_n'] - spring_out
    if net_out <= 0:
        findings.append('the actuator pushes with %g N; the spring pushes back with %g N at full stroke: the sleeve cannot be '
                        'held in the drive ring' % (m['actuator_force_n'], spring_out))

    def flank(alpha, force):
        """(torque up to which `force` keeps the sleeve IN against the flanks' push, torque up to which `force` can slide
        it OUT under load); inf = the flanks do not limit it."""
        if phi is None:
            return None, None
        keep = math.inf if alpha <= phi else max(force, 0.0) * r / math.tan(math.radians(alpha - phi))
        slide = math.inf if alpha >= phi else max(force, 0.0) * r / math.tan(math.radians(phi - alpha))
        return keep, slide
    spring_keeps_lock, _ = flank(m['ground_flank_angle_deg'], spring_home)
    _, release_under = flank(m['ground_flank_angle_deg'], net_home)
    actuator_keeps_drive, _ = flank(m['drive_flank_angle_deg'], net_out)
    _, spring_returns_under = flank(m['drive_flank_angle_deg'], spring_out)
    hold = _least(ground['torque_nm'], spring_keeps_lock)
    carry = _least(drive['torque_nm'], actuator_keeps_drive)
    at_axis = lambda v: None if v is None else v * ratio
    res = dict(lock_holds_at_axis_nm=at_axis(hold), lock_limited_by=None, connection_carries_at_axis_nm=at_axis(carry),
               connection_limited_by=None, lock_can_be_released_under_at_axis_nm=at_axis(release_under),
               spring_returns_sleeve_under_at_axis_nm=at_axis(spring_returns_under),
               lock_pitch_at_axis_rad=ground['pitch_rad'] / ratio, lock_places_per_axis_turn=ground['count'] * ratio,
               joint_rest_window_at_axis_rad=ground['play_rad'] / 2.0 / ratio, locked_play_at_axis_rad=ground['play_rad'] / ratio,
               unit_align_window_rad=drive['play_rad'] / 2.0, engage_places_per_shaft_turn=drive['count'],
               power_loss_worst_motion_at_axis_rad=ground['pitch_rad'] / ratio if pl['never_free'] else None,
               shift_time_s=m['actuator_travel_time_s'], friction_angle_deg=phi)
    if hold is not None:
        res['lock_limited_by'] = 'the spring against the flanks\' push' if spring_keeps_lock < ground['torque_nm'] else 'the dogs (%s)' % ground['governs']
    if carry is not None:
        res['connection_limited_by'] = 'the actuator against spring and flanks' if actuator_keeps_drive < drive['torque_nm'] else 'the dogs (%s)' % drive['governs']
    # ---- what the mount row says about this joint must be what the mechanism gives
    if sw['selector'] != 'dog-clutch' or sw['lock'] != 'dog-lock':
        findings.append("the mount states selector %s and lock %s; this sleeve is a dog-clutch and a dog-lock" % (sw['selector'], sw['lock']))
    else:
        places_axis = ground['count'] * ratio
        stated_lock = round(2.0 * math.pi / sw['lock_pitch_at_axis_rad'])
        if abs(places_axis - stated_lock) > 1e-9:
            findings.append('the mount states %d lock places per turn of the axis; %d dogs on a shaft turning %g times per axis '
                            'turn give %g' % (stated_lock, ground['count'], ratio, places_axis))
        stated_engage = round(2.0 * math.pi / (sw['engage_pitch_at_axis_rad'] * ratio))
        if stated_engage != drive['count']:
            findings.append('the mount states %d engage places per shaft turn; the drive ring has %d dogs' % (stated_engage, drive['count']))
    if sw['lock_holds_without_power'] is False:
        findings.append('the mount says the lock lets go without power; this sleeve is pushed into the ground ring by a spring')
    stated_hold = sw['lock_holding_torque_nm']
    if stated_hold is not None and hold is not None and stated_hold > hold * ratio * (1 + 1e-9):
        findings.append('the mount states the lock holds %g N m; the mechanism gives %g N m at the axis (%s)'
                        % (stated_hold, hold * ratio, res['lock_limited_by']))
    if sw['shift_time_s'] is not None and sw['shift_time_s'] < m['actuator_travel_time_s']:
        findings.append('the mount states a change takes %g s; the sleeve\'s own travel takes %g s' % (sw['shift_time_s'], m['actuator_travel_time_s']))
    # ---- demands, where given
    for key, have, what in (('hold_torque_at_axis_nm', at_axis(hold), 'the lock holds'), ('drive_torque_at_axis_nm', at_axis(carry), 'the connection carries')):
        want = demand.get(key)
        if want is None:
            continue
        if have is None:
            unknown.append('whether %s %g N m (strength or friction is not known)' % (what, want))
        elif abs(float(want)) > have:
            findings.append('%s %g N m at the axis; %g N m is asked' % (what, have, abs(float(want))))
    for key, have, what in (('joint_rest_error_at_axis_rad', res['joint_rest_window_at_axis_rad'], 'the lock enters only within +/- %g rad of a lock place at the axis; the joint rests within +/- %g rad'),
                            ('unit_position_error_rad', res['unit_align_window_rad'], 'the drive ring enters only within +/- %g rad of an engage place; the unit positions within +/- %g rad')):
        want = demand.get(key)
        if want is not None and abs(float(want)) > have:
            findings.append(what % (have, abs(float(want))))
    want = demand.get('hold_torque_at_axis_nm')
    if want is not None and release_under is not None and abs(float(want)) > release_under * ratio:
        hazards.append('under its full load of %g N m the lock cannot be pulled out (the actuator manages up to %g N m): the '
                       'drive unit must take the load first, which is the order the controller uses' % (abs(float(want)), release_under * ratio))
    if pl['never_free']:
        hazards.append('at the middle place the unit\'s shaft is tied to the link: the unit must stand still there')
        hazards.append('if power is lost off a lock place the sleeve rests tooth on tooth, still in the drive ring, until the '
                       'joint has turned at most one lock pitch (%g rad at the axis)' % res['power_loss_worst_motion_at_axis_rad'])
    hazards.append('nothing in this mechanism keeps two sleeves of one unit from being pushed at once: the controller does')
    verdict = 'not-sound' if findings else 'unknown' if unknown else 'sound'
    return dict(verdict=verdict, findings=findings, unknown=unknown, hazards=hazards, places=pl, ground=ground, drive=drive,
                middle=middle, spring_n=dict(home=spring_home, full_stroke=spring_out), actuator_net_n=dict(home=net_home, full_stroke=net_out),
                method=METHOD, not_modelled=list(NOT_MODELLED), sources=list(strength.get('sources') or []), **res)


def materials(manager, m):
    """Yield strength (the weaker of sleeve and ring) and their static friction, from the material model only.
    -> dict(yield_pa or None, mu or None, sources, gaps)"""
    from materialsScience import material_view as mv
    gaps, sources, ys = [], [], []
    for ref in sorted({m['sleeve_material_ref'], m['ring_material_ref']}):
        v = mv.value(manager, ref, 'yieldStrength', condition=m.get('material_condition') or '')
        if not v or v.get('value') is None:
            gaps.append('the material model holds no yieldStrength of %s' % ref)
        else:
            ys.append(float(v['value']))
            sources.append('yieldStrength of %s: %s (%s)' % (ref, v.get('source') or 'no source', v.get('basis')))
    f = mv.interaction(manager, m['sleeve_material_ref'], m['ring_material_ref'], 'friction', 'mu_static')
    if f.get('value') is None:
        gaps.append('friction %s on %s: %s' % (m['sleeve_material_ref'], m['ring_material_ref'], '; '.join(f.get('gaps') or ['not held'])))
    else:
        sources.append('mu_static: %s (%s, %s)' % (f.get('source') or 'no source', f.get('basis'), f.get('credibility')))
    return dict(yield_pa=min(ys) if len(ys) == len({m['sleeve_material_ref'], m['ring_material_ref']}) else None,
                mu=None if f.get('value') is None else float(f['value']), sources=sources, gaps=gaps)


@read_only
def sleeve_check(manager, mount_name='', hold_torque_at_axis_nm=None, drive_torque_at_axis_nm=None,
                 unit_position_error_rad=None, joint_rest_error_at_axis_rad=None, **_):
    """Is the lock-and-connect mechanism of one switched joint mechanically sound, and what does it give?"""
    def run():
        m = read(manager, mount_name)
        demand = dict(hold_torque_at_axis_nm=MM._opt('hold_torque_at_axis_nm', hold_torque_at_axis_nm),
                      drive_torque_at_axis_nm=MM._opt('drive_torque_at_axis_nm', drive_torque_at_axis_nm),
                      unit_position_error_rad=MM._opt('unit_position_error_rad', unit_position_error_rad),
                      joint_rest_error_at_axis_rad=MM._opt('joint_rest_error_at_axis_rad', joint_rest_error_at_axis_rad))
        return dict(ok=True, mount=mount_name, mechanism=m['name'], axis=m['mount']['axis'], ratio=m['ratio'],
                    **check(m, materials(manager, m), demand))
    return MM._answer(run)


class SleeveSelector:
    """The twin's selector made of real sleeves (the interface of controlspace SimSelector: act, tick, report).

    mechs: {loop: a mechanism (read())}; period_s: the gateway's period; sleeve_angle: {loop: f() -> the angle of
    that joint's sleeve shaft now, rad}. ring_angle: f() -> the drive ring's angle, or None: then whether the drive
    ring is aligned is NOT simulated (the twin gives each loop its own unit) and its dogs always enter.

    The controller's actions are places of the sleeve:  engage -> the middle (both rings);  release-lock -> full
    stroke;  lock -> back to the middle;  disengage -> home (x = 0);  align -> noted (the unit's own move).
    A sleeve moves at stroke / actuator_travel_time_s. Its dogs enter the ground ring only when the joint stands
    within the clearance of a lock place; otherwise it stops tooth on tooth, at the ground ring's face, and is not
    locked. `jammed` is a set of loops whose sleeve does not move at all."""

    EPS = 1e-9

    def __init__(self, mechs, period_s, sleeve_angle, ring_angle=None):
        self.m, self.period, self.angle, self.ring = dict(mechs), MM._pos('period_s', period_s), dict(sleeve_angle), ring_angle
        self.pl = {l: places(m) for l, m in self.m.items()}
        for l, p in self.pl.items():
            if not p['never_free']:
                raise ValueError("the sleeve of %s can be in neither ring: it is not simulated as a lock" % l)
        self.x = {l: 0.0 for l in self.m}
        self.to = dict(self.x)
        self.aligned, self.jammed, self.log, self.butted = '', set(), [], set()

    def _in_window(self, angle, count, clearance_rad):
        pitch = 2.0 * math.pi / count
        off = (angle + pitch / 2.0) % pitch - pitch / 2.0
        return abs(off) <= clearance_rad / 2.0 + self.EPS

    def act(self, action, loop):
        if loop not in self.m:
            raise ValueError('selector: no sleeve for %r' % loop)
        self.log.append((action, loop))
        p = self.pl[loop]
        if action == 'align':
            self.aligned = loop
        elif action == 'engage':
            self.to[loop] = max(self.to[loop], p['middle_m'])
        elif action == 'release-lock':
            self.to[loop] = p['stroke_m']
        elif action == 'lock':
            self.to[loop] = min(self.to[loop], p['middle_m'])
        elif action == 'disengage':
            self.to[loop] = 0.0
        else:
            raise ValueError('selector: %r is not something it does' % action)

    def tick(self):
        for l, m in self.m.items():
            if l in self.jammed or abs(self.to[l] - self.x[l]) <= self.EPS:
                continue
            step = m['stroke_m'] / m['actuator_travel_time_s'] * self.period
            x = self.x[l] + max(-step, min(step, self.to[l] - self.x[l]))
            face_g, face_d = m['ground_engagement_m'], m['stroke_m'] - m['drive_engagement_m']
            g = _set(m, 'ground', m['ground_engagement_m'], None)
            d = _set(m, 'drive', m['drive_engagement_m'], None)
            self.butted.discard(l)
            if x < face_g <= self.x[l] and not self._in_window(self.angle[l](), g['count'], g['play_rad']):
                x = face_g                                   # tooth on tooth at the ground ring: it does not enter
                self.butted.add(l)
            if self.ring is not None and x > face_d >= self.x[l] and not self._in_window(
                    self.ring() - self.angle[l](), d['count'], d['play_rad']):
                x = face_d
                self.butted.add(l)
            self.x[l] = x

    def report(self):
        """locked: in the ground ring by at least half the overlap; engaged: the loop whose sleeve is in the drive ring
        by at least that (the first, if two are: `both` then names them)."""
        locked = {l: self.x[l] <= self.pl[l]['middle_m'] + self.EPS for l in self.m}
        eng = sorted(l for l in self.m if self.x[l] >= self.pl[l]['middle_m'] - self.EPS)
        return dict(locked=locked, engaged=eng[0] if eng else '', aligned=self.aligned, both=eng if len(eng) > 1 else [],
                    position_m=dict(self.x), tooth_on_tooth=sorted(self.butted))
