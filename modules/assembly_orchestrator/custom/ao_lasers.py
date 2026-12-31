"""
@module assembly_orchestrator.custom.ao_lasers

ARM-ALIGNMENT LASERS (Dustin 2026-12-28). In corners of the orchestration cube sit fixed PHOTO-SENSORS (beside the
fixed cameras). A laser is mounted at a stated place on an arm. In the twin a RAY is cast from that same place; in
the real space, or in simReal, the sensor is lit or dark. So for an alignment check (the arm sent to a pose at which
the beam should fall on a sensor):

    the twin's ray cast    what is EXPECTED: where the beam lands if the arm is where the twin believes
    the sensor's state     what IS: the validation, from the real space (or from simReal's own ray cast)

They agree: the arm is aligned WITHIN WHAT THIS CHECK CAN TELL, which is stated (below). They disagree: an
`alignment_mismatch` event (ao_composite.EVENT_KINDS): the arm is not where the twin believes, or the beam is blocked
by something the twin does not hold.

A laser is a PAIR like a camera (ao_cameras): the mount's pose in the real space and in the twin, both from the
arm's joint state. A sensor is fixed: a round aperture with a normal and an acceptance angle.

What one beam can tell: the spot must stay inside the aperture, so a sideways error of the mount above the aperture
radius a, or a tilt above about a / D at beam length D, turns the sensor dark. What it CANNOT tell: a shift along the
beam, a turn about the beam. Several checks together tell more: observability() takes a set of checks as readings of
ONE rigid error (the arm's base not being where the twin holds it) and says which of its six directions are caught
and which are not, so an apparatus is designed by adding sensors and check poses until none is left.

A dark sensor only says "outside"; it does not say by how much or which way. (A position-sensing detector would;
that is another sensor kind, not built.) Not modelled: beam divergence and spot size (the beam is a line),
reflections, ambient light, the sensor's threshold and response time.

Positions in mm, z up, angles in degrees where named so. Pure: numbers in, dicts out.
"""
import math

import numpy as np

from assembly_orchestrator.custom import ao_cameras as CAM
from assembly_orchestrator.custom import ao_composite as CO

EPS = 1e-9
NOT_MODELLED = ('beam divergence and spot size', 'reflections and ambient light', 'the sensor\'s threshold and response time')


def _pos(what, v):
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise ValueError('%s is not stated (a number above 0)' % what)
    return float(v)


def sensor(name, position_mm, normal, aperture_radius_mm, acceptance_half_angle_deg, basis=''):
    """A fixed photo-sensor: the centre of its round aperture, the normal pointing OUT of it (toward where light comes
    from), the aperture's radius, and the largest angle from the normal at which it still answers."""
    a = _pos('acceptance_half_angle_deg', acceptance_half_angle_deg)
    if a >= 90:
        raise ValueError('an acceptance half angle is below 90 degrees')
    if not np.all(np.isfinite(np.asarray(position_mm, float))) or not np.all(np.isfinite(np.asarray(normal, float))):
        raise ValueError("sensor '%s': its position and normal are finite numbers" % name)
    return dict(name=name, position_mm=list(np.asarray(position_mm, float)), normal=CAM._unit(normal).tolist(),
                aperture_radius_mm=_pos('aperture_radius_mm', aperture_radius_mm), acceptance_half_angle_deg=a, basis=basis)


def laser(name, parent, real, sim, basis=''):
    """A laser pair on an arm. real / sim: ao_cameras.view() of the mount in the real space and in the twin (None =
    not known). parent: the arm carrying it; the twin casts its ray from `sim`."""
    if not parent:
        raise ValueError('a laser names the arm that carries it')
    return dict(name=name, parent=parent, real=real, sim=sim, basis=basis)


def aim(position_mm, snr, basis=''):
    """The view of a laser mount at `position_mm` pointing at the centre of sensor `snr`."""
    return CAM.aim(position_mm, snr['position_mm'], basis)


def cast(view, snr, obstacles=()):
    """A ray from `view` against one sensor -> dict(lit, why, miss_mm, incidence_deg, range_mm, spot_mm).
    miss_mm: how far from the aperture's centre the beam crosses the aperture's plane (None if it never does)."""
    o, u = np.asarray(view['position_mm'], float), np.asarray(view['axis'], float)
    c, n = np.asarray(snr['position_mm'], float), np.asarray(snr['normal'], float)
    out = dict(lit=False, why='', miss_mm=None, incidence_deg=None, range_mm=None, spot_mm=None)
    if not (np.all(np.isfinite(o)) and np.all(np.isfinite(u)) and np.all(np.isfinite(c)) and np.all(np.isfinite(n))):
        return dict(out, why='a position or direction is not a finite number: nothing is known of this beam')
    facing = -float(u @ n)                              # > 0: the beam travels against the normal, into the aperture
    if facing <= EPS:
        return dict(out, why='the beam does not travel toward the sensor\'s face')
    t = float((c - o) @ n) / float(u @ n)
    if t <= EPS:
        return dict(out, why='the sensor is behind the laser')
    spot = o + t * u
    miss = float(np.linalg.norm(spot - c))
    inc = math.degrees(math.acos(min(1.0, facing)))
    out.update(miss_mm=miss, incidence_deg=inc, range_mm=t, spot_mm=spot.tolist())
    if miss > snr['aperture_radius_mm'] + EPS:
        return dict(out, why='the beam passes %.3f mm from the aperture\'s centre (radius %.3f mm)' % (miss, snr['aperture_radius_mm']))
    if inc > snr['acceptance_half_angle_deg'] + 1e-9:
        return dict(out, why='the beam arrives %.2f deg off the sensor\'s normal (it accepts %.2f)' % (inc, snr['acceptance_half_angle_deg']))
    b = CAM._blocked(o, spot, obstacles)
    if b is not None:
        return dict(out, why='blocked by obstacle %d' % b)
    return dict(out, lit=True)


def check(name, lsr, snr, basis=''):
    """An alignment check: laser `lsr` (as posed now, real and sim) against sensor `snr`."""
    return dict(name=name, laser=lsr, sensor=snr, basis=basis)


def resolution(chk):
    """What this one check can tell, from the twin's pose: an error is CAUGHT (the sensor goes dark) when the mount is
    off sideways by more than lateral_mm, or tilted by more than tilt_deg; nothing along the beam or about it."""
    v = chk['laser']['sim']
    if v is None:
        return dict(ok=None, why='the twin holds no pose for the laser')
    e = cast(v, chk['sensor'])
    if not e['lit']:
        return dict(ok=False, why='in the twin the beam does not reach the sensor: %s' % e['why'])
    spare = chk['sensor']['aperture_radius_mm'] - e['miss_mm']
    return dict(ok=True, why='', lateral_mm=spare, tilt_deg=math.degrees(math.atan2(spare, e['range_mm'])), range_mm=e['range_mm'],
                blind=['a shift of the mount along the beam', 'a turn of the mount about the beam'])


def validate(chk, lit, time_s, twin_obstacles=()):
    """The twin's ray cast against the sensor's state. lit: what the real sensor (or simReal's) reports, True / False,
    None = no reading. -> dict(agree, expected_lit, lit, proves, event). agree None when there is nothing to compare."""
    v = chk['laser']['sim']
    if v is None or lit is None:
        return dict(agree=None, expected_lit=None, lit=lit, proves='', event=None,
                    why='the twin holds no pose for the laser' if v is None else 'the sensor gave no reading')
    e = cast(v, chk['sensor'], twin_obstacles)
    if e['lit'] == bool(lit):
        res = resolution(chk) if e['lit'] else None
        proves = ('the mount is within %.3f mm sideways and %.4f deg of tilt of where the twin holds it; not along or about '
                  'the beam' % (res['lateral_mm'], res['tilt_deg'])) if e['lit'] else \
            'nothing about alignment: the twin expected the sensor dark and it is'
        return dict(agree=True, expected_lit=e['lit'], lit=bool(lit), proves=proves, event=None, why='')
    why = ('the twin\'s beam falls on the sensor, the sensor is dark: the arm is not where the twin holds it, or something '
           'the twin does not hold blocks the beam') if e['lit'] else \
        ('the sensor is lit, the twin\'s beam misses it (%s): the arm is not where the twin holds it' % e['why'])
    return dict(agree=False, expected_lit=e['lit'], lit=bool(lit), proves='', why=why,
                event=CO.event('alignment_mismatch', chk['laser']['parent'], time_s,
                               dict(check=chk['name'], sensor=chk['sensor']['name'], expected_lit=e['lit'], lit=bool(lit), twin_cast=e)))


def sense(chk, obstacles=()):
    """What the sensor reports in the real space or in simReal: the ray cast from the laser's REAL pose, past the
    real obstacles. None if the real pose is not known (then only a real sensor can say)."""
    v = chk['laser']['real']
    return None if v is None else cast(v, chk['sensor'], obstacles)['lit']


def moved(view, shift_mm=(0.0, 0.0, 0.0), turn_deg=(0.0, 0.0, 0.0), about_mm=(0.0, 0.0, 0.0)):
    """A view carried by a small rigid error of what holds it: turned by turn_deg (a rotation vector, degrees) about
    the point about_mm, then shifted. For simReal: the real arm's base is not where the twin holds it."""
    w = np.radians(np.asarray(turn_deg, float))
    th = float(np.linalg.norm(w))
    if th < EPS:
        R = np.eye(3)
    else:
        k = w / th
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R = np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)
    c = np.asarray(about_mm, float)
    p = R @ (np.asarray(view['position_mm'], float) - c) + c + np.asarray(shift_mm, float)
    return CAM.view(p, R @ np.asarray(view['axis'], float), view.get('basis', ''))


def observability(checks, about_mm, tol=1e-6):
    """A set of checks as readings of ONE small rigid error of the arm's base: a shift (mm) and a turn (rad) about
    `about_mm`. Each check's beam spot moves on its sensor's plane as a linear function of the six numbers; together
    they catch the directions those functions span.
    -> dict(rank, of 6, caught_all, unobserved [six-vectors: shift x y z, turn x y z], used [check names],
            unusable {check: why})"""
    rows, used, unusable = [], [], {}
    c0 = np.asarray(about_mm, float)
    for chk in checks:
        v = chk['laser']['sim']
        if v is None:
            unusable[chk['name']] = 'the twin holds no pose for the laser'
            continue
        e = cast(v, chk['sensor'])
        if not e['lit']:
            unusable[chk['name']] = 'in the twin the beam does not reach the sensor: %s' % e['why']
            continue
        o, u, n = np.asarray(v['position_mm'], float), np.asarray(v['axis'], float), np.asarray(chk['sensor']['normal'], float)
        s = np.asarray(e['spot_mm'], float)
        # spot = o + t u with t = ((c - o) . n) / (u . n). For a shift d and a turn w about c0: o' = o + d + w x (o - c0),
        # u' = u + w x u. The spot's change, to first order, is P (d + w x (s - c0)) with P = I - u n^T / (u . n):
        # the projection onto the sensor's plane along the beam.
        P = np.eye(3) - np.outer(u, n) / float(u @ n)
        r = s - c0
        cross = np.array([[0, r[2], -r[1]], [-r[2], 0, r[0]], [r[1], -r[0], 0]])     # w x r = cross @ w
        J = np.hstack([P, P @ cross])                                            # 3 x 6
        rows.append(J)
        used.append(chk['name'])
    if not rows:
        return dict(rank=0, of=6, caught_all=False, unobserved=np.eye(6).tolist(), used=[], unusable=unusable)
    A = np.vstack(rows)
    A = A / np.array([1.0, 1.0, 1.0, 1e3, 1e3, 1e3])        # a turn of 1 mrad counted like a shift of 1 mm
    _u, sv, vt = np.linalg.svd(A)
    rank = int(np.sum(sv > tol * max(1.0, sv[0])))
    null = vt[rank:]
    return dict(rank=rank, of=6, caught_all=rank == 6, unobserved=[[0.0 if abs(x) < 1e-9 else float(x) for x in v] for v in null],
                used=used, unusable=unusable)
