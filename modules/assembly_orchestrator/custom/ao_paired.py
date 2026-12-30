"""
@module assembly_orchestrator.custom.ao_paired

ao-4e (ASSEMBLY_ORCHESTRATOR_PLAN): sim vs real BAKED INTO THE OBJECTS (Dustin 2026-12-24: "we want to start modelling
our data in a way so that simulations inherently have sim vs real baked into the objects").

Until now simReal and the twin were two separate worlds that happened to hold the same ids. Here every observed thing
is ONE object with two sides:

  sim    what the twin holds. Agents read this side, and only this side.
  real   what reality holds. Nothing reads it directly: only sensors (cameras, drive readings) come out of it.

and the object itself carries how the two relate: the tolerance within which they count as the same, whether they
are known to agree, when that was last confirmed, and the event that last proved them apart.

WHO PLAYS REAL is a property of the space, not of the objects:
  simreal    a simulation plays reality (training, testing). The real side is known exactly, so faults can be
             injected and every run scored against the truth.
  hardware   the real shelf. The real side of an object is NOT known: it holds only what sensors last measured (or
             None), and a fault can never be injected.
The same objects, the same agents and the same code run under both; only the space's `real_source` changes.

Kinds and their values:
  body     dict(part_ref, position_m, quaternion?, r_m?)       difference: position (m), part identity
  camera   an ao_cameras.view()                                 difference: position (mm), axis angle (deg)
  load     a number: a joint torque, a motor current, a force   difference: |real / sim - 1|
Absence is a value: a side of None means "not there" on that side (an object only in real is a new object; only in
sim, a removed one).

Pure: dicts in, dicts out.
"""
import copy
import math

import numpy as np

SIDES = ('sim', 'real')
REAL_SOURCES = ('simreal', 'hardware')
KINDS = ('body', 'camera', 'load')
UNKNOWN = '<unknown>'    # the real side on hardware before any sensor has measured it (distinct from None = absent)


def paired(kind, id_, sim, real=UNKNOWN, tolerance=None, confirmed_s=None, meta=None):
    """One object with both sides. real defaults to UNKNOWN (hardware, not yet measured).
    tolerance: body {'position_m': ...}; camera {'position_mm': ..., 'angle_deg': ...}; load {'ratio': ...}; a
    missing entry leaves that comparison unjudged. confirmed_s: when the two sides were last confirmed to agree."""
    if kind not in KINDS:
        raise ValueError('kind must be one of %s' % (KINDS,))
    return dict(kind=kind, id=id_, sim=copy.deepcopy(sim), real=copy.deepcopy(real), tolerance=dict(tolerance or {}),
                confirmed_s=confirmed_s, last_event=None, meta=dict(meta or {}))


def twin_of(kind, id_, value, tolerance=None, confirmed_s=0.0, meta=None):
    """An object whose two sides start identical (how a simReal space is set up)."""
    return paired(kind, id_, value, value, tolerance, confirmed_s, meta)


def gap(o):
    """How the two sides differ. -> dict(kind, ...) with the measured differences; {'unknown': True} when the real
    side has not been measured; {'presence': 'only real' | 'only sim'} when one side is absent."""
    s, r = o['sim'], o['real']
    if isinstance(r, str) and r == UNKNOWN:
        return dict(unknown=True)
    if s is None and r is None:
        return dict(presence='neither')
    if s is None:
        return dict(presence='only real')
    if r is None:
        return dict(presence='only sim')
    if o['kind'] == 'body':
        return dict(position_m=float(np.linalg.norm(np.asarray(r['position_m'], float)
                                                    - np.asarray(s['position_m'], float))),
                    part_differs=r.get('part_ref') != s.get('part_ref'))
    if o['kind'] == 'camera':
        d = float(np.linalg.norm(np.asarray(r['position_mm'], float) - np.asarray(s['position_mm'], float)))
        c = float(np.clip(np.dot(r['axis'], s['axis']), -1.0, 1.0))
        return dict(position_mm=d, angle_deg=math.degrees(math.acos(c)))
    return dict(ratio=None if not s else abs(r / s - 1.0), sim_zero=not s)


def aligned(o):
    """Do the sides agree within the object's tolerance? True / False / None (real unknown, or a difference with no
    tolerance to judge it by). -> (verdict, the event kind a False would be, why)."""
    g = gap(o)
    if g.get('unknown'):
        return None, None, 'the real side has not been measured'
    if g.get('presence') == 'neither':
        return True, None, ''
    if g.get('presence') == 'only real':
        return False, 'new_object' if o['kind'] == 'body' else 'object_update', 'in reality, not in the twin'
    if g.get('presence') == 'only sim':
        return False, 'object_update', 'in the twin, not in reality'
    tol = o['tolerance']
    if o['kind'] == 'body':
        if g['part_differs']:
            return False, 'object_update', 'another part'
        if g['position_m'] == 0:
            return True, None, ''
        if tol.get('position_m') is None:
            return None, 'object_update', 'moved %.4g m, no tolerance' % g['position_m']
        return (g['position_m'] <= tol['position_m'], 'object_update', 'moved %.4g m' % g['position_m'])
    if o['kind'] == 'camera':
        if g['position_mm'] == 0 and g['angle_deg'] == 0:
            return True, None, ''
        if tol.get('position_mm') is None or tol.get('angle_deg') is None:
            return None, 'camera_moved', 'moved, no tolerance'
        return (g['position_mm'] <= tol['position_mm'] and g['angle_deg'] <= tol['angle_deg'], 'camera_moved',
                '%.3g mm, %.3g deg' % (g['position_mm'], g['angle_deg']))
    if g['sim_zero']:
        return (True, None, '') if not o['real'] else (None, 'force_mismatch', 'the twin predicts 0: no ratio')
    if g['ratio'] == 0:
        return True, None, ''
    if tol.get('ratio') is None:
        return None, 'force_mismatch', 'differs by %.3g, no tolerance' % g['ratio']
    return g['ratio'] <= tol['ratio'], 'force_mismatch', 'differs by %.3g' % g['ratio']


# ---------------------------------------------------------------- the space

def space(objects, real_source, time_s=0.0):
    """Every paired object of one scene, and who plays real."""
    if real_source not in REAL_SOURCES:
        raise ValueError('real_source must be one of %s' % (REAL_SOURCES,))
    ids = [o['id'] for o in objects]
    if len(set(ids)) != len(ids):
        raise ValueError('object ids must be unique')
    return dict(objects={o['id']: copy.deepcopy(o) for o in objects}, real_source=real_source, time_s=time_s)


def agent_view(sp):
    """What an agent is given: the sim side of every object the twin holds, with how long ago it was confirmed
    and its last event. The real side is NOT in it: an agent cannot read reality, only the twin."""
    out = {}
    for i, o in sp['objects'].items():
        if o['sim'] is None:
            continue
        out[i] = dict(kind=o['kind'], value=copy.deepcopy(o['sim']),
                      age_s=None if o['confirmed_s'] is None else sp['time_s'] - o['confirmed_s'],
                      last_event=o['last_event'], meta=dict(o['meta']))
    return out


def sensor_side(sp):
    """What sensors act on: the real side of every object present in reality. On hardware this is whatever was
    last measured; an unmeasured object is absent from it."""
    return {i: dict(kind=o['kind'], value=copy.deepcopy(o['real']), meta=dict(o['meta']))
            for i, o in sp['objects'].items()
            if o['real'] is not None and not (isinstance(o['real'], str) and o['real'] == UNKNOWN)}


def set_real(sp, id_, value, kind=None, tolerance=None):
    """Change reality: a FAULT. Allowed only where a simulation plays reality; on hardware reality is not ours to
    set (measure it instead). An id the space does not hold yet is a new object, present in reality only."""
    if sp['real_source'] != 'simreal':
        raise PermissionError('the real side can be set only in a simReal space; on hardware use measure()')
    if id_ not in sp['objects']:
        if kind is None:
            raise ValueError('a new object needs its kind')
        sp['objects'][id_] = paired(kind, id_, None, value, tolerance)
    else:
        sp['objects'][id_]['real'] = copy.deepcopy(value)
    return sp['objects'][id_]


def measure(sp, id_, value, kind=None, tolerance=None):
    """A sensor measured the real side (hardware or simReal alike): store it. An unknown id is something seen that
    the twin does not hold."""
    if id_ not in sp['objects']:
        if kind is None:
            raise ValueError('a new object needs its kind')
        sp['objects'][id_] = paired(kind, id_, None, value, tolerance)
    else:
        sp['objects'][id_]['real'] = copy.deepcopy(value)
    return sp['objects'][id_]


def check(sp):
    """Compare both sides of every object. -> dict(events, confirmed, unjudged, unknown). An object that agrees is
    marked confirmed at the space's time; one that does not gets its event recorded on itself."""
    events, confirmed, unjudged, unknown = [], [], [], []
    for i, o in sp['objects'].items():
        ok, ev, why = aligned(o)
        if ok is True:
            o['confirmed_s'] = sp['time_s']
            confirmed.append(i)
        elif ok is False:
            o['last_event'] = dict(kind=ev, time_s=sp['time_s'], why=why, gap=gap(o))
            events.append(dict(kind=ev, subject=i, time_s=sp['time_s'], why=why))
        elif gap(o).get('unknown'):
            unknown.append(i)
        else:
            unjudged.append('%s: %s' % (i, why))
    return dict(events=events, confirmed=confirmed, unjudged=unjudged, unknown=unknown)


def correct(sp, id_):
    """After an event: bring the twin to reality for one object (sim := real), and mark it confirmed now. Refused
    while the real side is unknown: the twin is never corrected toward a guess."""
    o = sp['objects'][id_]
    if isinstance(o['real'], str) and o['real'] == UNKNOWN:
        raise ValueError('%s: the real side has not been measured' % id_)
    o['sim'] = copy.deepcopy(o['real'])
    o['confirmed_s'] = sp['time_s']
    if o['sim'] is None:
        del sp['objects'][id_]
    return o


# ---------------------------------------------------------------- to the two-world form (ao_simreal's scoring)

def split(sp):
    """The same space as ao_simreal's two worlds (sim_real, twin), so its scoring and experiments run on paired
    objects unchanged. Cameras come back as ao_cameras pairs through meta['camera'] (the camera's cone, range,
    mount)."""
    from assembly_orchestrator.custom import ao_simreal as S
    real_b, twin_b, real_c, twin_c, real_l, twin_l = [], [], [], [], {}, {}
    for i, o in sp['objects'].items():
        r_known = not (isinstance(o['real'], str) and o['real'] == UNKNOWN)
        if o['kind'] == 'body':
            if r_known and o['real'] is not None:
                real_b.append(dict(o['real'], id=i))
            if o['sim'] is not None:
                twin_b.append(dict(o['sim'], id=i))
        elif o['kind'] == 'load':
            if r_known and o['real'] is not None:
                real_l[i] = o['real']
            if o['sim'] is not None:
                twin_l[i] = o['sim']
        else:
            c = dict(o['meta']['camera'], name=i, real=o['real'] if r_known else None, sim=o['sim'])
            real_c.append(c)
            twin_c.append(c)
    return S.world(real_b, real_c, real_l), S.world(twin_b, twin_c, twin_l)
