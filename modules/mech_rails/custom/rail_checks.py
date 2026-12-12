"""
@module mech_rails.custom.rail_checks

Read-only checks over the cited MechRailReference rows (arc mrl-1):

- mrl-life: rated travel life of a ball guide or ball bushing, L = (C / (fW P))^3 x basis (km; THK / Samick life
  equation rows), the static safety factor C0 / P, and, given a stroke and cycle rate, the hours of continuous running
  against the one-week continuous bar (long-term limits are hard). Roller guides use exponent 10/3 and a 100 km basis.
- mrl-rail-length: a rail cut to a length: hole count n and end distance E from L = (n - 1) P + 2 E with
  E_min <= E <= P / 2 (HIWIN MG Eq. 2.4); whether the length is a catalogue standard length.

A value the rows do not state stays unknown, never a pass.
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_rails.objects.rail._shared import loads

WEEK_H = 168.0


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager):
    return list(((getattr(manager, 'objectTables', {}) or {}).get('MechRailReference') or {}).values())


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


@read_only
def life(manager, guide='', load_N='', fw='', stroke_mm='', cycles_per_min='', **_):
    row = _find(manager, guide)
    if row is None:
        return dict(ok=False, status=404, knob='guide', error='no MechRailReference %r' % guide)
    p = _num(load_N)
    if p is None or p <= 0:
        return dict(ok=False, status=400, knob='load_N', error='load_N must be a positive number (N)')
    d = _data(row)
    c, c0, basis = _ratings(d)
    gaps = []
    roller = 'roller' in str(_g(row, 'family'))
    exp = 10.0 / 3.0 if roller else 3.0
    if basis is None:
        basis = 100.0 if roller else 50.0
        gaps.append('rating basis not stated on the row: %g km assumed from the THK life equation for %s guides'
                    % (basis, 'roller' if roller else 'ball'))
    f = _num(fw)
    if f is None:
        f = 1.0
        gaps.append('fW not given: 1.0 assumes no shock or vibration; the THK table gives 1.0 to 3.5 by speed, so the '
                    'real life can be far shorter')
    out = dict(ok=True, guide=guide, family=_g(row, 'family'), load_N=p, fw=f, C_N=c, C0_N=c0, basis_km=basis,
               source=_g(row, 'source'), gaps=gaps)
    if c is None:
        out.update(life_km=None, verdict='unknown')
        gaps.append('no dynamic load rating C held for this row')
    else:
        out['life_km'] = round((c / (f * p)) ** exp * basis, 3)
    out['static_safety'] = round(c0 / p, 3) if c0 else None
    s, cpm = _num(stroke_mm), _num(cycles_per_min)
    if out.get('life_km') is not None and s and cpm:
        km_per_h = 2 * s * cpm * 60 / 1e6
        out['life_h'] = round(out['life_km'] / km_per_h, 1)
        out['verdict'] = 'meets the one-week continuous bar' if out['life_h'] >= WEEK_H else \
            'below the one-week continuous bar'
    elif out.get('life_km') is not None:
        out['verdict'] = 'life in km only (give stroke_mm and cycles_per_min for hours)'
    gaps.append('static safety factor has no pass mark here: the required C0/P depends on the duty (THK table not '
                'held)')
    return out


@read_only
def rail_length(manager, family='', size='', length_mm='', **_):
    fam, sz = str(family).lower(), str(size)
    row = next((r for r in _rows(manager) if _g(r, 'family') == fam and 'std_lengths_mm' in _data(r)
                and str(_data(r).get('size')) == sz), None)
    if row is None:
        return dict(ok=False, status=404, knob='family / size', error='no rail length row for %s %s' % (fam, sz))
    L = _num(length_mm)
    if L is None or L <= 0:
        return dict(ok=False, status=400, knob='length_mm', error='length_mm must be positive')
    d = _data(row)
    P, emin = _num(d.get('hole_pitch_mm')), _num(d.get('E_min_mm'))
    options = []
    for n in range(2, int(L // P) + 2):
        e = (L - (n - 1) * P) / 2
        if e < 0:
            break
        if e <= P / 2 + 1e-9 and (emin is None or e >= emin - 1e-9):
            options.append(dict(holes=n, E_mm=round(e, 3)))
    gaps = [] if emin is not None else ['E_min not stated: only E <= P/2 is checked']
    if emin is not None and str(d.get('E_min_evidence', '')) not in ('', 'V'):
        gaps.append('E_min %g mm is %s evidence (HIWIN does not print it)' % (emin, d.get('E_min_evidence')))
    maxl = _num(d.get('max_len_mm'))
    verdict = 'ok' if options and (maxl is None or L <= maxl) else 'no valid hole layout'
    if maxl is not None and L > maxl:
        verdict = 'longer than the maximum single rail (%g mm)' % maxl
    return dict(ok=True, rail=_g(row, 'name'), length_mm=L, hole_pitch_mm=P, E_min_mm=emin, options=options,
                standard_length=L in [float(x) for x in d.get('std_lengths_mm') or []], verdict=verdict, gaps=gaps,
                source=_g(row, 'source'))
