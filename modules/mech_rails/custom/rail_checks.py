"""
@module mech_rails.custom.rail_checks

Read-only checks over the open MechRailReference rows (arc mrl-1, rebased on open sources only in mrl-1b):

- mrl-life: basic life ratio L / L_basis = (C / (fW P))^p with p = 3 for ball and 3.33 for roller elements
  (Wikipedia, Rolling-element bearing, "Life calculation models", CC BY-SA). It needs a dynamic rating C, and a
  rating basis distance, from an open source. None is held for linear guides yet (no open source states them; our own
  rating math is owed), so the result is unknown rather than a catalogue number.
- mrl-rail-length: holes for a profile rail cut to a length, using NopSCADlib's rail data (hole pitch P and minimum
  end distance Emin, GPL-3.0): our own rule, as many holes as fit with both ends at least Emin, centred, so
  L = (n - 1) P + 2 E with E >= Emin. No upper E limit is held from an open source.
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_rails.objects.rail._shared import loads

WEEK_H = 168.0


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager):
    """the open reference rows; rows removed in mrl-1b (not open, D-mbl-6) are never read"""
    return [r for r in ((getattr(manager, 'objectTables', {}) or {}).get('MechRailReference') or {}).values()
            if _g(r, 'family') != 'removed']


def _data(row):
    return loads(_g(row, 'data_json'), {}) or {}


def _num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _find(manager, name):
    return next((r for r in _rows(manager) if _g(r, 'name') == name), None)


def _ratings(d):
    """(C, C0) in N, rating basis km"""
    c = _num(d.get('C_kN'))
    c0 = _num(d.get('C0_kN'))
    c = c * 1000 if c is not None else _num(d.get('C_N'))
    c0 = c0 * 1000 if c0 is not None else _num(d.get('C0_N'))
    return c, c0, _num(d.get('rating_basis_km')) or None


EXP = {'ball': 3.0, 'roller': 3.33}


@read_only
def life(manager, guide='', load_N='', fw='', stroke_mm='', cycles_per_min='', **_):
    row = _find(manager, guide)
    if row is None:
        return dict(ok=False, status=404, knob='guide', error='no open MechRailReference %r' % guide)
    p = _num(load_N)
    if p is None or p <= 0:
        return dict(ok=False, status=400, knob='load_N', error='load_N must be a positive number (N)')
    d = _data(row)
    c, c0, basis = _ratings(d)
    kind = 'roller' if 'roller' in str(_g(row, 'family')) else 'ball'
    f = _num(fw)
    gaps = []
    if f is None:
        f = 1.0
        gaps.append('fW not given: 1.0 assumes no shock or vibration, so the real life can be far shorter')
    out = dict(ok=True, guide=guide, family=_g(row, 'family'), load_N=p, fw=f, C_N=c, C0_N=c0, exponent=EXP[kind],
               basis_km=basis, life_ratio=None, life_km=None, static_safety=round(c0 / p, 3) if c0 else None,
               formula='L / L_basis = (C / (fW P))^p, p = 3 ball, 3.33 roller (Wikipedia, CC BY-SA)',
               source=_g(row, 'source'), gaps=gaps)
    if c is None:
        gaps.append('no dynamic load rating C from an open source for this row: our own rating math is owed')
        out['verdict'] = 'unknown'
        return out
    out['life_ratio'] = round((c / (f * p)) ** EXP[kind], 3)
    if basis is None:
        gaps.append('no open rating basis distance held, so life is a ratio to the basis, not km or hours')
        out['verdict'] = 'unknown'
        return out
    out['life_km'] = round(out['life_ratio'] * basis, 3)
    s, cpm = _num(stroke_mm), _num(cycles_per_min)
    if s and cpm:
        out['life_h'] = round(out['life_km'] / (2 * s * cpm * 60 / 1e6), 1)
        out['verdict'] = 'meets the one-week continuous bar' if out['life_h'] >= WEEK_H else \
            'below the one-week continuous bar'
    else:
        out['verdict'] = 'life in km only (give stroke_mm and cycles_per_min for hours)'
    return out


@read_only
def rail_length(manager, rail='', length_mm='', **_):
    row = _find(manager, rail) or next((r for r in _rows(manager) if _g(r, 'family') == 'profile-rail'
                                        and str(_g(r, 'ident')).lower() == str(rail).lower()), None)
    if row is None or _g(row, 'family') != 'profile-rail':
        return dict(ok=False, status=404, knob='rail', error='no open profile-rail row %r (e.g. MGN7)' % rail)
    L = _num(length_mm)
    if L is None or L <= 0:
        return dict(ok=False, status=400, knob='length_mm', error='length_mm must be positive')
    d = _data(row)
    P, emin = _num(d.get('hole_pitch_mm')), _num(d.get('E_min_mm'))
    if P is None or emin is None:
        return dict(ok=False, status=422, knob='rail', error='%s holds no hole pitch or minimum end distance'
                    % _g(row, 'name'))
    n = int((L - 2 * emin) // P) + 1 if L >= 2 * emin else 0
    e = (L - (n - 1) * P) / 2 if n >= 1 else None
    return dict(ok=True, rail=_g(row, 'name'), length_mm=L, hole_pitch_mm=P, E_min_mm=emin, holes=n,
                E_mm=round(e, 3) if e is not None else None,
                verdict='ok' if n >= 2 else 'too short for two holes',
                rule='as many holes as fit with both ends >= Emin, centred (our rule on NopSCADlib data)',
                gaps=['no open upper limit on the end distance E is held',
                      'no open standard rail lengths or maximum single-rail length are held'],
                source=_g(row, 'source'))
