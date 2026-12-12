"""
@module mech_belts.custom.belt_checks

Read-only checks over the open MechBeltReference rows (arc mbl-1, rebased on open sources only in mbl-1b):

- mbl-pulley: pitch and outside diameter of a synchronous pulley, PD = z p / pi, OD = PD - 2 PLD (PLD unknown -> OD
  unknown); or of a roller-chain sprocket, PD = p / sin(180 deg / z); against the stated minimum teeth.
- mbl-drive-check: an open two-pulley drive with optional idlers: pitch length L = 2C + pi (D1 + D2) / 2 +
  (D2 - D1)^2 / (4C), belt teeth L / p, wrap angle and teeth in mesh on the small pulley, and each idler against the
  profile's idler rules (inside toothed: teeth; inside flat: diameter; backside: diameter). No open source held states
  idler or minimum-pulley rules yet, so those come back 'unknown' (never a pass, never a catalogue number).

Units mm, degrees. Inch values in the rows (_in) are converted by 25.4.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from mech_belts.objects.belt._shared import loads

IN = 25.4
CHAIN = ('roller_chain', 'roller_chain_ansi')


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager):
    """the open reference rows; rows removed in mbl-1b (not open, D-mbl-6) are never read"""
    t = (getattr(manager, 'objectTables', {}) or {}).get('MechBeltReference') or {}
    return [r for r in t.values() if _g(r, 'family') != 'removed']


def find(manager, profile):
    """a MechBeltReference by name, or the first row whose ident starts with the profile (case-insensitive)"""
    p = str(profile or '').strip().lower()
    if not p:
        return None
    rows = _rows(manager)
    for r in rows:
        if str(_g(r, 'name', '')).lower() == p:
            return r
    for r in rows:
        if str(_g(r, 'ident', '')).lower().split(' ')[0] == p:
            return r
    for r in rows:
        if p in [str(a).lower() for a in (_data(r).get('aliases') or [])]:
            return r
    return None


def _num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _data(row):
    return loads(_g(row, 'data_json'), {}) or {}


def _pitch(d):
    p = _num(d.get('pitch_mm'))
    if p is None and _num(d.get('pitch_in')) is not None:
        p = _num(d.get('pitch_in')) * 25.4
    return p


def _geom(d, family, z):
    p = _pitch(d)
    if p is None or not z or z < 3:
        return None, None
    if family in CHAIN:
        return p / math.sin(math.pi / z), None
    pd = z * p / math.pi
    pld = _num(d.get('pld_mm'))
    return pd, (pd - 2 * pld if pld is not None else None)


def _min_teeth(d, sprocket_rule=None):
    """the stated minimum pulley teeth (min_teeth), or for chain the ISO 606 sprocket teeth range; the idler rule
    (min_inside_idler_teeth) is a different rule and is never used here"""
    if _num(d.get('min_teeth')) is not None:
        return int(d['min_teeth']), 'min_teeth'
    tr = (sprocket_rule or {}).get('teeth_range')
    if isinstance(tr, list) and tr:
        return int(tr[0]), 'ISO 606 sprocket teeth_range'
    return None, ''


def _sprocket_rule(manager):
    for r in _rows(manager):
        if _g(r, 'family') == 'sprocket_iso606':
            return _data(r)
    return {}


@read_only
def pulley(manager, profile='', teeth='', **_):
    row = find(manager, profile)
    if row is None:
        return dict(ok=False, status=404, knob='profile', error='no MechBeltReference for %r' % profile)
    try:
        z = int(float(teeth))
    except (TypeError, ValueError):
        return dict(ok=False, status=400, knob='teeth', error='teeth must be a whole number')
    d, fam = _data(row), _g(row, 'family')
    pd, od = _geom(d, fam, z)
    if pd is None:
        return dict(ok=False, status=422, knob='profile', error='%s holds no pitch, so no pulley geometry'
                    % _g(row, 'name'))
    zmin, basis = _min_teeth(d, _sprocket_rule(manager) if fam in CHAIN else None)
    verdict = 'unknown' if zmin is None else ('ok' if z >= zmin else 'too few teeth')
    gaps = [] if od is not None or fam in CHAIN else ['no pitch-line differential held, so the outside diameter is '
                                                      'unknown']
    if zmin is None:
        gaps.append('no minimum teeth stated for this profile')
    return dict(ok=True, profile=_g(row, 'name'), family=fam, teeth=z, pitch_mm=_pitch(d),
                pitch_diameter_mm=round(pd, 3), outside_diameter_mm=round(od, 3) if od is not None else None,
                min_teeth=zmin, min_teeth_basis=basis, verdict=verdict, gaps=gaps, source=_g(row, 'source'),
                evidence=loads(_g(row, 'evidence_json'), ''))


def _idler(d, idl):
    kind = str(idl.get('kind') or '').lower()
    out = dict(idl, verdict='unknown', rule='')
    if kind == 'inside-toothed':
        lim, z = _num(d.get('min_inside_idler_teeth')), _num(idl.get('teeth'))
        if lim is not None and z is not None:
            out.update(verdict='ok' if z >= lim else 'too small', rule='teeth >= %g (min_inside_idler_teeth)' % lim)
        return out
    od = _num(idl.get('od_mm'))
    if kind == 'inside-flat':
        cands = [(_num(d.get('smooth_idler_min_pd_mm')), 'smooth_idler_min_pd_mm'),
                 (_num(d.get('min_inside_flat_idler_od_in')) and _num(d.get('min_inside_flat_idler_od_in')) * IN,
                  'min_inside_flat_idler_od_in'), (_num(d.get('min_idler_d_mm')), 'min_idler_d_mm')]
    elif kind == 'backside':
        cands = [(_num(d.get('min_backside_idler_od_in')) and _num(d.get('min_backside_idler_od_in')) * IN,
                  'min_backside_idler_od_in'), (_num(d.get('min_idler_d_mm')), 'min_idler_d_mm')]
    else:
        out['rule'] = 'kind must be inside-toothed | inside-flat | backside'
        return out
    cands = [(v, k) for v, k in cands if v]
    if cands and od is not None:
        lim, k = max(cands)        # the strictest stated rule governs
        out.update(verdict='ok' if od >= lim - 1e-9 else 'too small', rule='od >= %.1f mm (%s)' % (lim, k))
    return out


@read_only
def drive(manager, profile='', teeth_1='', teeth_2='', centre_mm='', idlers_json='[]', **_):
    row = find(manager, profile)
    if row is None:
        return dict(ok=False, status=404, knob='profile', error='no MechBeltReference for %r' % profile)
    try:
        z1, z2, c = int(float(teeth_1)), int(float(teeth_2)), float(centre_mm)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, knob='teeth_1 / teeth_2 / centre_mm', error='numbers required')
    d, fam = _data(row), _g(row, 'family')
    if fam in CHAIN:
        return dict(ok=False, status=422, knob='profile', error='roller chain: use mbl-pulley for sprockets; chain '
                                                                'length is not checked yet')
    p = _pitch(d)
    zs, zl = sorted((z1, z2))
    ds, dl = zs * p / math.pi, zl * p / math.pi
    if c <= (ds + dl) / 2:
        return dict(ok=False, status=422, knob='centre_mm', error='pulleys overlap at this centre distance')
    length = 2 * c + math.pi * (ds + dl) / 2 + (dl - ds) ** 2 / (4 * c)
    wrap = 180.0 - 2 * math.degrees(math.asin((dl - ds) / (2 * c)))
    zmin, basis = _min_teeth(d)
    idlers = [_idler(d, i) for i in (loads(idlers_json, []) or []) if isinstance(i, dict)]
    verdicts = ['unknown' if zmin is None else ('ok' if zs >= zmin else 'too few teeth')] + [
        i['verdict'] for i in idlers]
    overall = 'fails' if any(v not in ('ok', 'unknown') for v in verdicts) else (
        'unknown' if 'unknown' in verdicts else 'ok')
    teeth_belt = length / p
    gaps = ['the open-belt formula ignores idlers: with idlers the belt length is longer (not computed yet)'] if idlers \
        else []
    gaps.append('teeth in mesh against a minimum is not checked: no cited minimum is held')
    gaps.append('belt tension and power rating are not checked (rating tables held as data only)')
    return dict(ok=True, profile=_g(row, 'name'), small_teeth=zs, large_teeth=zl, ratio=round(zl / zs, 4),
                centre_mm=c, pitch_length_mm=round(length, 3), belt_teeth=round(teeth_belt, 3),
                belt_teeth_whole=abs(teeth_belt - round(teeth_belt)) < 1e-6, wrap_small_deg=round(wrap, 2),
                teeth_in_mesh_small=round(zs * wrap / 360.0, 2), min_teeth=zmin, min_teeth_basis=basis,
                idlers=idlers, verdict=overall, gaps=gaps, source=_g(row, 'source'))
