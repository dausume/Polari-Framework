"""
@module tolerancing.custom.tol_position_checks

arc gdt, gdt-10 (Dustin 2026-12-18: "work it out from the fit and then by testing it works in simulation we can
ascertain it"). The position zone of a hole is not chosen: it is what the fit leaves.

A screw of largest diameter F passes a clearance hole of smallest diameter H whose centre may be off by t / 2. The
hole's virtual size is H - t and the screw's is F (+ the zone of whatever holds the screw) - IS 8000-2 clauses 3.7,
3.8. The joint assembles in every case when hole virtual size >= screw virtual size, so with the BUDGET = H - F:

  floating   the screw passes two clearance holes and is held by neither (a bolt and nut):
             each hole may use its own whole budget          t1 = H1 - F,  t2 = H2 - F
  fixed      the screw is held by a thread in one part (a tapped hole, a motor's mounting thread):
             the clearance hole and the thread share one budget   t_hole + t_thread = H - F
             the split is a NAMED KNOB (equal by default): the standards give the sum, not who gets what

H is the hole's maximum material size from gdt-feature-limits (a row, a class, or the declared general tolerance);
F is the largest major diameter of the screw the hole is keyed for (IS 14962-1, 6g when no class is written). A hole
with no limits of its own gives no zone: unknown. A budget <= 0 fails: the parts cannot be relied on to assemble.

  tol_position_from_fit(hole, mate, joint, hole_share)   the zone(s), and what they rest on
  tol_position_sim(hole, mate, joint, ...)                a seeded Monte Carlo of the joint as rigid circles in the
       plane: sizes anywhere in their limits, centres anywhere in their zones, a pattern of n screws at once. It
       must assemble every time inside the zones, and fail some of the time when the zones are scaled past 1 -
       otherwise the zone is not the real edge. Evidence: simulated. Not modelled: a tilted screw (the projected
       zone over the clamped thickness), form error of the hole, thermal growth, and what locates the pattern.
"""
from tolerancing.custom.tol_tables import bound as _bound
import math
import random

from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom.estimate_basis import based_on
from tolerancing.custom import iso965
from tolerancing.custom.tol_checks import _g
from tolerancing.custom.tol_feature_checks import _M_KEY, _families, _features, resolve

HOLE_SHARE = 0.5      # fixed joint: the clearance hole's share of the budget (knob; the thread gets the rest)
SAMPLES = 20000
STRESS = 1.5          # the zones scaled by this must show failures, else the derived zone is not the edge
JOINTS = ('fixed', 'floating')


def _feature(manager, name):
    rows, _where = _features(manager)
    return next((f for f in rows if _g(f, 'name') == name), None)


def _hole(manager, name, fams):
    """(limits dict or None, why): a clearance hole keyed by an ISO metric thread, with its own limits"""
    f = _feature(manager, name)
    if f is None:
        return None, 'no MechFeature %r' % name
    if _g(f, 'kind') != 'bore' or not _M_KEY.match(_g(f, 'key') or ''):
        return None, '%s is not a clearance hole keyed by an ISO metric screw (kind %s, key %s)' % (
            name, _g(f, 'kind'), _g(f, 'key'))
    r = resolve(manager, f, fams)
    size = r.get('size') or {}
    if r['verdict'] != 'passes' or not size.get('ok') or size.get('mms_mm') is None or size.get('lms_mm') is None:
        return None, '%s has no limits of its own (%s): no zone can be derived' % (name, r.get('why', '')[:160])
    bolt = iso965.limits(_g(f, 'key'), False)
    if not bolt['ok']:
        return None, 'screw %s: %s' % (_g(f, 'key'), bolt.get('why', ''))
    return dict(feature=name, key=_g(f, 'key'), min_mm=size['min_mm'], max_mm=size['max_mm'],
                size_basis=size.get('basis', r.get('source', '')), bolt_class=bolt['tolerance_class'],
                bolt_max_mm=bolt['limits_mm']['d_max'], bolt_min_mm=bolt['limits_mm']['d_min']), ''


def derive(manager, hole, mate='', joint='fixed', hole_share=None):
    """the zones of one joint; {'ok': False, verdict, why} when they cannot be derived"""
    if joint not in JOINTS:
        return dict(ok=False, verdict='refused', why='joint must be one of %s' % (JOINTS,))
    fams = _families(manager)
    h, why = _hole(manager, hole, fams)
    if h is None:
        return dict(ok=False, verdict='unknown', why=why)
    out = dict(ok=True, joint=joint, hole=h, units='mm', zone_shape='diameter',
               basis='virtual sizes, IS 8000-2:1992 clauses 3.7 and 3.8: hole MMS - t >= screw largest diameter '
                     '(+ the zone of the thread that holds it)',
               not_modelled=['screw tilt (projected zone over the clamped thickness)', 'hole form error',
                             'thermal growth'])
    budget = round(h['min_mm'] - h['bolt_max_mm'], 6)
    out['budget_mm'] = budget
    if joint == 'floating':
        zones = {hole: budget}
        if mate:
            h2, why2 = _hole(manager, mate, fams)
            if h2 is None:
                return dict(ok=False, verdict='unknown', why='second hole: ' + why2)
            if h2['key'] != h['key']:
                return dict(ok=False, verdict='refused', why='the two holes are keyed for different screws (%s, %s)'
                            % (h['key'], h2['key']))
            out['mate'] = h2
            zones[mate] = round(h2['min_mm'] - h2['bolt_max_mm'], 6)
        out['rule'] = 'floating: each clearance hole may use its own budget H - F'
    else:
        m = _feature(manager, mate) if mate else None
        if mate and (m is None or _g(m, 'kind') != 'thread'):
            return dict(ok=False, verdict='refused', why='a fixed joint\'s mate must be a thread MechFeature (%r)' % mate)
        if m is not None and _g(m, 'key') != h['key']:
            return dict(ok=False, verdict='refused', why='the hole is keyed %s but the thread is %s' % (
                h['key'], _g(m, 'key')))
        s = HOLE_SHARE if hole_share in (None, '') else R.num(hole_share)
        if s is None or not 0 < s <= 1:
            return dict(ok=False, verdict='refused', why='hole_share must be in (0, 1]')
        zones = {hole: round(budget * s, 6), (mate or 'thread'): round(budget * (1 - s), 6)}
        out['rule'] = 'fixed: t_hole + t_thread = H - F; the hole takes %g of it (a knob: the sum is derived, the ' \
                      'split is not)' % s
        out['hole_share'] = s
    out['zones_mm'] = zones
    t = round((h['max_mm'] - h['min_mm']) / 2.0, 6)
    need = round(2 * math.sqrt(2) * t, 6)
    out['process'] = dict(
        plus_minus_mm=t, zone_needed_mm=need, holds=bool(zones[hole] >= need - 1e-9),
        hole_min_needed_mm=round(h['bolt_max_mm'] + need / (out.get('hole_share') or 1.0), 6),
        basis='the hole\'s own +/- %g mm applied to both location coordinates of its centre (a general tolerance '
              'covers location dimensions too): the centre lies in a square of side %g mm, inside a circle of '
              'diameter 2 sqrt(2) t = %g mm' % (t, 2 * t, need),
        why=('the derived zone %g mm is at least what the part\'s own tolerance needs (%g mm)' % (zones[hole], need))
        if zones[hole] >= need - 1e-9 else
        ('the derived zone %g mm is smaller than the %g mm the part\'s own tolerance can stray: at the worst case '
         'this hole is too small for how it is made; a smallest hole of %g mm would cover it' % (
             zones[hole], need, round(h['bolt_max_mm'] + need / (out.get('hole_share') or 1.0), 6))))
    if min(zones.values()) < 0 or budget <= 0:
        out.update(verdict='fails', why='budget %g mm: the smallest hole %g mm does not clear the largest screw %g mm'
                                        % (budget, h['min_mm'], h['bolt_max_mm']))
    else:
        out.update(verdict='passes', why='smallest hole %g mm - largest %s screw %g mm = %g mm to share' % (
            h['min_mm'], h['key'], h['bolt_max_mm'], budget))
    return out


@read_only
@_bound
def tol_position_from_fit(manager=None, hole='', mate='', joint='fixed', hole_share=''):
    return derive(manager, hole, mate, joint or 'fixed', hole_share)


def _disc(rng, radius):
    r, a = radius * math.sqrt(rng.random()), 2 * math.pi * rng.random()
    return r * math.cos(a), r * math.sin(a)


def simulate(d, screws=4, samples=SAMPLES, seed=1, scale=1.0, square_half=None):
    """assemble the derived joint `samples` times; -> (failures, worst margin mm). margin = room left around the
    tightest screw (>= 0 assembles)."""
    rng = random.Random(seed)
    h, zones = d['hole'], d['zones_mm']
    names = list(zones)
    t1 = zones[names[0]] * scale
    t2 = (zones[names[1]] * scale) if len(names) > 1 else 0.0
    h2 = d.get('mate') if d['joint'] == 'floating' else None
    fails, worst = 0, float('inf')
    for _ in range(int(samples)):
        ok = True
        for _s in range(int(screws)):
            f = rng.uniform(h['bolt_min_mm'], h['bolt_max_mm'])
            hd = rng.uniform(h['min_mm'], h['max_mm'])
            x1, y1 = _disc(rng, t1 / 2) if square_half is None else (
                rng.uniform(-square_half, square_half), rng.uniform(-square_half, square_half))
            x2, y2 = _disc(rng, t2 / 2)
            off = math.hypot(x1 - x2, y1 - y2)
            if d['joint'] == 'floating' and h2 is not None:
                room = (hd - f) / 2 + (rng.uniform(h2['min_mm'], h2['max_mm']) - f) / 2
            elif d['joint'] == 'floating':
                room, off = (hd - f) / 2, math.hypot(x1, y1)
            else:
                room = (hd - f) / 2
            margin = room - off
            worst = min(worst, margin)
            ok = ok and margin >= -1e-12
        fails += 0 if ok else 1
    return fails, worst


def worst_case(d, scale=1.0):
    """the corner the derivation is built on: smallest hole(s), largest screw, centres pushed apart to the zone edge"""
    h, zones = d['hole'], d['zones_mm']
    names = list(zones)
    t1 = zones[names[0]] * scale
    t2 = (zones[names[1]] * scale) if len(names) > 1 else 0.0
    if d['joint'] == 'floating' and d.get('mate'):
        return (h['min_mm'] - h['bolt_max_mm']) / 2 + (d['mate']['min_mm'] - h['bolt_max_mm']) / 2 - (t1 + t2) / 2
    if d['joint'] == 'floating':
        return (h['min_mm'] - h['bolt_max_mm']) / 2 - t1 / 2
    return (h['min_mm'] - h['bolt_max_mm']) / 2 - (t1 + t2) / 2


@read_only
@_bound
def tol_position_sim(manager=None, hole='', mate='', joint='fixed', hole_share='', screws='', samples='', seed=''):
    d = derive(manager, hole, mate, joint or 'fixed', hole_share)
    if not d.get('ok') or d['verdict'] != 'passes':
        return dict(d, evidence='none', simulated=False)
    n = int(R.num(screws) or 4)
    k = int(R.num(samples) or SAMPLES)
    sd = int(R.num(seed) or 1)
    if not (1 <= n <= 64 and 100 <= k <= 2000000):
        return dict(ok=False, verdict='refused', why='screws 1..64, samples 100..2000000')
    fails, worst = simulate(d, n, k, sd, 1.0)
    s_fails, s_worst = simulate(d, n, k, sd, STRESS)
    corner, s_corner = worst_case(d, 1.0), worst_case(d, STRESS)
    p_fails, p_worst = simulate(d, n, k, sd, 1.0, square_half=d['process']['plus_minus_mm'])
    holds = fails == 0 and corner >= -1e-9
    edge = s_corner < 0
    return dict(d, evidence='simulated', simulated=True, screws=n, samples=k, seed=sd,
                inside_zones=dict(failures=fails, worst_margin_mm=round(worst, 6),
                                  worst_corner_margin_mm=round(corner, 6)),
                as_made=dict(failures=p_fails, fit_fraction=round(1 - p_fails / float(k), 5),
                             worst_margin_mm=round(p_worst, 6),
                             basis='hole centres spread evenly over the +/- %g mm square the part\'s own tolerance '
                                   'allows (an even spread is an assumption, not a measured print)'
                                   % d['process']['plus_minus_mm']),
                stressed=dict(scale=STRESS, failures=s_fails, worst_margin_mm=round(s_worst, 6),
                              worst_corner_margin_mm=round(s_corner, 6)),
                verdict='passes' if holds and edge else 'fails',
                why=('inside the derived zones all %d assemblies of %d screws fit and the worst corner has %g mm '
                     'left; at %g x the zones the worst corner interferes by %g mm (%d of %d random assemblies '
                     'fail): the zone is the edge' % (k, n, round(corner, 6), STRESS, round(-s_corner, 6), s_fails,
                                                      k)) if holds and edge else
                    ('assemblies fail inside the derived zones' if not holds else
                     'the stressed corner still fits: the derived zone is not the edge'),
                note='rigid circles in the plane; a simulated result, not a measured one')


# ---- gdt-11: an ESTIMATE of what such a hole should be drawn with (Dustin 2026-12-18: "attempt to find specs for
# what drawn stuff like that should have as tolerances and make a guess"). Never a verdict: an estimate stays unknown.
POSITION_CAPABILITY = 'process:fdm-print:position'
FIT_TARGET = 0.999


def _position_guess(manager, given):
    """(+/- mm, where it came from, basis) of the made part's hole-centre accuracy per axis"""
    g = R.num(given)
    if g is not None and g >= 0:
        return g, 'given with the request', 'knob'
    from tolerancing.custom.tol_checks import _rows
    for r in _rows(manager, 'TolProcessCapability'):
        if POSITION_CAPABILITY in (_g(r, 'name'), _g(r, 'process')):
            t = R.num(_g(r, 'plus_minus_mm'))
            if t is not None and t >= 0:
                return t, 'TolProcessCapability %s (%s)' % (_g(r, 'name'), _g(r, 'basis')), _g(r, 'basis')
    return None, 'no %s row and none given' % POSITION_CAPABILITY, ''


def _case(h, lo, hi, joint, share, pm, screws, samples, seed, label, basis):
    budget = round(lo - h['bolt_max_mm'], 6)
    d = dict(joint=joint, hole=dict(h, min_mm=lo, max_mm=hi),
             zones_mm=({'hole': budget} if joint == 'floating' else
                       {'hole': round(budget * share, 6), 'thread': round(budget * (1 - share), 6)}))
    row = dict(case=label, hole_min_mm=lo, hole_max_mm=hi, basis=basis, budget_mm=budget,
               hole_zone_mm=d['zones_mm']['hole'])
    if budget <= 0:
        return dict(row, fit_fraction=0.0, why='the smallest hole does not clear the largest screw')
    need = round(2 * math.sqrt(2) * pm, 6)
    fails, worst = simulate(d, screws, samples, seed, 1.0, square_half=pm)
    return dict(row, zone_needed_mm=need, worst_case_holds=bool(d['zones_mm']['hole'] >= need - 1e-9),
                fit_fraction=round(1 - fails / float(samples), 5), worst_margin_mm=round(worst, 6))


@read_only
@_bound
def tol_position_estimate(manager=None, hole='', joint='fixed', hole_share='', position_pm_mm='', screws='',
                          samples='', seed=''):
    """What the hole would need to be drawn with: the hole as drawn, and as each IS 1821 clearance series with its
    tolerance field, against an ESTIMATED hole-centre accuracy of the process. evidence 'estimate', verdict unknown."""
    from tolerancing.custom import iso273
    joint = joint or 'fixed'
    if joint not in JOINTS:
        return dict(ok=False, verdict='refused', why='joint must be one of %s' % (JOINTS,))
    f = _feature(manager, hole)
    if f is None or _g(f, 'kind') != 'bore' or not _M_KEY.match(_g(f, 'key') or ''):
        return dict(ok=False, verdict='refused', why='%r is not a clearance hole keyed by an ISO metric screw' % hole)
    pm, where, pbasis = _position_guess(manager, position_pm_mm)
    if pm is None:
        return dict(ok=False, verdict='unknown', why='no estimate of the process\'s hole-centre accuracy: ' + where)
    share = HOLE_SHARE if hole_share in (None, '') else R.num(hole_share)
    if joint == 'fixed' and (share is None or not 0 < share <= 1):
        return dict(ok=False, verdict='refused', why='hole_share must be in (0, 1]')
    n, k, sd = int(R.num(screws) or 4), int(R.num(samples) or SAMPLES), int(R.num(seed) or 1)
    key = _g(f, 'key')
    bolt = iso965.limits(key, False)
    if not bolt['ok']:
        return dict(ok=False, verdict='unknown', why='screw %s: %s' % (key, bolt.get('why', '')))
    h = dict(feature=hole, key=key, bolt_max_mm=bolt['limits_mm']['d_max'], bolt_min_mm=bolt['limits_mm']['d_min'])
    cases = []
    own, _why = _hole(manager, hole, _families(manager))
    if own is not None:
        cases.append(_case(h, own['min_mm'], own['max_mm'], joint, share, pm, n, k, sd, 'as drawn',
                           own['size_basis']))
    for series in ('fine', 'medium', 'coarse'):
        sh = iso273.hole(key, series)
        if not sh.get('ok'):
            continue
        cases.append(_case(h, sh['min_mm'], sh['max_mm'], joint, share, pm, n, k, sd,
                           'IS 1821 %s series, %g %s' % (series, sh['d_h_mm'], sh['tolerance_class']), sh['basis']))
    fits = [c for c in cases if c.get('fit_fraction', 0) >= FIT_TARGET and c['case'] != 'as drawn']
    suggestion = fits[0]['case'] if fits else None
    return dict(ok=True, evidence='estimate', verdict='unknown', hole=hole, key=key, joint=joint,
                hole_share=share if joint == 'fixed' else None, screws=n, samples=k, seed=sd,
                position_estimate=dict(plus_minus_mm=pm, source=where, basis=pbasis),
                based_on=based_on(
                    ('no document: ' + where) if (pbasis or 'knob') == 'knob' else where,
                    'hole-centre accuracy +/- %g mm per axis (%s), with the hole sizes and tolerance fields of '
                    'IS 1821 clearance series and the screw limits of the thread rules' % (pm, where),
                    POSITION_CAPABILITY if where.startswith('TolProcessCapability') else '',
                    ('hole centres stray uniformly and independently per axis within the +/- value',
                     '%d screws in the pattern, %d simulated assemblies, seed %d' % (n, k, sd),
                     'the pass bar is %g of assemblies going together' % FIT_TARGET),
                    ('the hole-centre accuracy is a guess: not measured and not cited' if (pbasis or 'knob') == 'knob'
                     else 'the hole-centre accuracy is not measured on this machine',
                     'the series tolerance fields are informative in the standard'),
                    'a measured TolProcessCapability row from a printed hole-pattern coupon'),
                cases=cases, suggestion=suggestion,
                why=('with hole centres within +/- %g mm (%s), the tightest standard clearance hole that fits in at '
                     'least %g of simulated %d-screw assemblies is: %s' % (pm, pbasis or 'knob', FIT_TARGET, n,
                                                                          suggestion or 'none of the three series')),
                note='an estimate: the position accuracy is not measured and the series tolerance fields are '
                     'informative. It never changes a verdict or a drawn size; a measured '
                     'TolProcessCapability replaces the estimate.')
