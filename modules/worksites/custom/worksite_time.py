"""
@module worksites.custom.worksite_time

arc wks-3 (Dustin 2026-12-12: "access hours limit how much a person could possibly choose to work ... define individual
people and their availability and certifications, this way we can define if they are able to do something or another
in terms of making a part or doing an assembly"): hours, cost and whole-job answers.

    access(manager, profile, worksite)   (read only)
        the person's standing (owner / member on a tier / staff / guest / none), the hours a week they can work there =
        their availability windows INTERSECTED with the tier's access hours and the site's open hours, capped by their
        own weekly maximum and the tier's hours cap; the cost per week and per period. Anything not stated stays
        unknown and is named - never a typical value.
    work_plan(manager, profile, worksite, hours_needed, machine, material, process, work)   (read only)
        worksite-check for the job + access: weeks to finish (hours_needed / usable hours a week) and the access cost
        over that time (whole fee periods, at least one).
    routing_check(manager, profile, worksite, routing, material)   (read only)
        an assembly / making routing: each RoutingOperation's tools (tool_use_json tool_refs) checked with
        worksite-check, and the routing's verdict (the worst step).

Windows: '' = not stated; "24/7" = always; or {"mon": [["09:00", "17:00"], ...], ...} (end "24:00" allowed).
"""
import math

from polariNoCode.analysis_calls import read_only

from worksites.custom.worksite_check import _by, _g, _rows, _site, check, standing
from worksites.objects.worksite._shared import DAYS, OPEN, VERDICTS, WEEKS_PER, loads

FULL = {d: [(0, 1440)] for d in DAYS}


def windows(text):
    """parse a windows value -> {day: [(start_min, end_min)]}, or None when not stated; raises ValueError if garbled"""
    if text in (None, ''):
        return None
    w = loads(text, text) if isinstance(text, str) and text.strip().startswith(('{', '"')) else text
    if isinstance(w, str) and w.strip().lower() in ('24/7', 'always'):
        return dict(FULL)
    if not isinstance(w, dict):
        raise ValueError('windows must be "24/7" or {"mon": [["09:00", "17:00"]]}, got %r' % (text,))
    out = {}
    for day, spans in w.items():
        if day not in DAYS:
            raise ValueError('unknown day %r (use %s)' % (day, ', '.join(DAYS)))
        for a, b in spans:
            sa, sb = _min(a), _min(b)
            if not 0 <= sa < sb <= 1440:
                raise ValueError('window %s-%s on %s is not a forward span within the day' % (a, b, day))
            out.setdefault(day, []).append((sa, sb))
    return out


def _min(hhmm):
    h, _, m = str(hhmm).partition(':')
    return int(h) * 60 + int(m or 0)


def intersect(a, b):
    out = {}
    for d in DAYS:
        for sa, ea in a.get(d, []):
            for sb, eb in b.get(d, []):
                s, e = max(sa, sb), min(ea, eb)
                if e > s:
                    out.setdefault(d, []).append((s, e))
    return out


def hours(w):
    return sum(e - s for spans in w.values() for s, e in _merge(spans)) / 60.0


def _merge(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _availability(manager, profile):
    return next((r for r in _rows(manager, 'PersonAvailability') if _g(r, 'profile_ref') == profile), None)


#: CalendarEvent categories that mean "this person can make things then" (prj-1: people keep their own schedules on
#: the calendar; Dustin 2026-12-12 "the capability for individual people to manage their own schedules")
MAKER_TIME = ('maker-time',)


def calendar_windows(manager, profile, week_of=''):
    """(windows or None, why): the person's 'maker-time' CalendarEvents (one-off spans and recurrences) over the week
    starting on the Monday of `week_of` (ISO date; '' = the current week), as weekly windows. None when they have
    none: the caller falls back to PersonAvailability."""
    from datetime import date, datetime, timedelta
    import json as _json
    evs = [e for e in ((getattr(manager, 'objectTables', None) or {}).get('CalendarEvent') or {}).values()
           if _g(e, 'person_name') == profile and _g(e, 'category') in MAKER_TIME and _g(e, 'status') != 'cancelled']
    if not evs:
        return None, ''
    try:
        d0 = datetime.fromisoformat(week_of).date() if week_of else date.today()
    except ValueError:
        raise ValueError('week_of must be an ISO date, got %r' % week_of)
    ws = datetime.combine(d0 - timedelta(days=d0.weekday()), datetime.min.time())
    we = ws + timedelta(days=7)
    spans, skipped = [], []
    for e in evs:
        rec = _g(e, 'recurrence') or '{}'
        if rec not in ('', '{}'):
            from polariNoCode.recurrence import expand_schedule
            try:
                occ = expand_schedule(rec, ws, we)
            except ValueError as err:
                skipped.append('%s: %s' % (_g(e, 'name'), err))
                continue
            for o in occ:
                if o.get('end') is None:
                    skipped.append('%s: an occurrence with no end time' % _g(e, 'name'))
                    continue
                spans.append((o['start'], o['end']))
        else:
            sp = loads(_g(e, 'span'), {}) or {}
            if not sp.get('start') or not sp.get('end'):
                skipped.append('%s: span has no start and end' % _g(e, 'name'))
                continue
            spans.append((datetime.fromisoformat(sp['start']), datetime.fromisoformat(sp['end'])))
    out = {}
    for a, b in spans:
        a, b = max(a, ws), min(b, we)
        while a < b:
            day_end = datetime.combine(a.date(), datetime.min.time()) + timedelta(days=1)
            e = min(b, day_end)
            out.setdefault(DAYS[a.weekday()], []).append(
                (a.hour * 60 + a.minute, 1440 if e == day_end else e.hour * 60 + e.minute))
            a = e
    return out, '; '.join(skipped)



@read_only
def access(manager=None, profile='', worksite='', week_of='', **_):
    """A person's standing at a worksite, the hours a week they can work there, and what access costs."""
    site = _site(manager, worksite or '')
    if site is None:
        return {'ok': False, 'error': 'no Worksite %r' % worksite}
    if not profile:
        return {'ok': False, 'error': 'name a profile (AccessProfile)'}
    role, tier, why = standing(manager, profile, site)
    own = _g(site, 'ownership')
    gaps, limits = [], []
    out = {'ok': True, 'worksite': _g(site, 'name'), 'profile': profile, 'ownership': own, 'role': role,
           'standing': why, 'tier': _g(tier, 'name') if tier is not None else ''}
    if role is None and own not in OPEN:
        out.update(can_access=False, verdict='blocked', hours_per_week=0.0, gaps=[why if own else
                                                                                   'site ownership not stated'])
        return out
    try:
        parts = [('site open hours', windows(_g(site, 'open_hours_json')))]
        if tier is not None:
            parts.append(('tier access hours', windows(_g(tier, 'access_hours_json'))))
        elif role in ('member', 'staff', 'guest'):
            gaps.append('%s has no tier recorded, so its access hours are unknown' % why)
            parts.append(('tier access hours', None))
        av = _availability(manager, profile)
        cal, cal_why = calendar_windows(manager, profile, week_of)
        if cal is not None:
            parts.append(('%s calendar (maker-time)' % profile, cal))
            if cal_why:
                gaps.append('calendar: ' + cal_why)
        else:
            parts.append(('%s availability' % profile, windows(_g(av, 'windows_json')) if av is not None and
                          _g(av, 'stated') else None))
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    w = dict(FULL)
    for label, pw in parts:
        if pw is None:
            tier_hours = tier is not None and _g(tier, 'access_hours_json')
            # a tier's stated access hours are the site's hours for its holders; an owner keeps their own hours
            if label != 'site open hours' or not (role in ('owner', 'household') or tier_hours):
                gaps.append('%s not stated' % label)
            continue
        w = intersect(w, pw)
        limits.append(label)
    weekly = hours(w)
    caps = []
    if av is not None and _g(av, 'stated') and float(_g(av, 'hours_per_week_max') or 0) > 0:
        caps.append(('%s weekly maximum' % profile, float(_g(av, 'hours_per_week_max'))))
    if tier is not None and _g(tier, 'hours_cap_stated') and float(_g(tier, 'hours_cap') or 0) > 0:
        per = _g(tier, 'period') or 'month'
        if per in WEEKS_PER:
            caps.append(('tier cap %g h / %s' % (float(_g(tier, 'hours_cap')), per),
                         float(_g(tier, 'hours_cap')) / WEEKS_PER[per]))
    for label, c in caps:
        if c < weekly:
            weekly, limits = c, limits + [label]
    cost = None
    if role in ('owner', 'household'):
        cost = {'per_week': 0.0, 'currency': '', 'basis': 'owner / household: no access fee'}
    elif own in OPEN and tier is None:
        cost = {'per_week': 0.0, 'currency': '', 'basis': '%s site with no tier' % own}
    elif tier is not None and _g(tier, 'fee_stated'):
        per = _g(tier, 'period') or 'month'
        fee = float(_g(tier, 'fee') or 0.0)
        cost = {'fee': fee, 'period': per, 'currency': _g(tier, 'currency'),
                'per_week': fee / WEEKS_PER[per] if per in WEEKS_PER else None, 'basis': _g(tier, 'source')}
    else:
        cost_gap = 'access fee not stated'
    hour_gaps = list(gaps)
    if cost is None:
        gaps.append(cost_gap)
    out.update(can_access=True, hours_per_week=round(weekly, 2) if not hour_gaps or weekly == 0 else None,
               hours_per_week_upper_bound=round(weekly, 2), limited_by=limits, cost=cost, gaps=gaps,
               verdict='allowed' if not gaps else 'unknown')
    return out


@read_only
def work_plan(manager=None, profile='', worksite='', hours_needed='', machine='', material='', process='', work='',
              week_of='', **_):
    """Can this person do this job at this site, how many weeks it takes at their usable hours, and what access costs."""
    try:
        need = float(hours_needed)
    except (TypeError, ValueError):
        return {'ok': False, 'error': 'hours_needed must be a number of hours (the job\'s working time)'}
    if need <= 0:
        return {'ok': False, 'error': 'hours_needed must be more than 0'}
    c = check(manager, worksite=worksite, profile=profile, machine=machine, material=material, process=process,
              work=work)
    if not c.get('ok'):
        return c
    a = access(manager, profile=profile, worksite=worksite, week_of=week_of)
    if not a.get('ok'):
        return a
    out = {'ok': True, 'worksite': c['worksite'], 'profile': profile, 'hours_needed': need, 'check': c, 'access': a}
    gaps = list(a.get('gaps') or [])
    weekly = a.get('hours_per_week')
    if not a.get('can_access'):
        out.update(verdict='blocked', weeks=None, cost=None)
        return out
    if weekly is None:
        ub = a.get('hours_per_week_upper_bound') or 0.0
        out['weeks_at_least'] = round(need / ub, 2) if ub > 0 else None
        out.update(weeks=None)
    elif weekly <= 0:
        out.update(weeks=None, verdict='blocked', reason='no hours a week overlap: %s' % ', '.join(a['limited_by']))
        return out
    else:
        out['weeks'] = round(need / weekly, 2)
    cost = a.get('cost')
    if cost is not None and out.get('weeks') is not None:
        per = cost.get('period')
        if per in WEEKS_PER and per != 'one-time':
            periods = max(1, math.ceil(out['weeks'] / WEEKS_PER[per] - 1e-9))
            cost = dict(cost, periods=periods, total=round(periods * cost['fee'], 2))
        elif per == 'one-time':
            cost = dict(cost, periods=1, total=cost['fee'])
        else:
            cost = dict(cost, total=0.0)
    out['cost'] = cost
    order = {v: i for i, v in enumerate(VERDICTS)}
    v = c['verdict']
    if gaps and order[v] > order['unknown']:
        v = 'unknown'
    out.update(verdict=v, gaps=gaps)
    return out


@read_only
def routing_check(manager=None, profile='', worksite='', routing='', material='', **_):
    """Each operation of a routing (making or assembling): can this person do it with the tools at this worksite."""
    ops = sorted((o for o in _rows(manager, 'RoutingOperation') if _g(o, 'routing_ref') == routing),
                 key=lambda o: float(_g(o, 'sequence') or 0))
    if not ops:
        return {'ok': False, 'error': 'no RoutingOperation rows for routing %r' % routing}
    steps = []
    for o in ops:
        use = loads(_g(o, 'tool_use_json'), {}) or {}
        tools = [t for t in (use.get('tool_refs') or []) if t]
        if not tools:
            r = check(manager, worksite=worksite, profile=profile, material=material, work=_g(o, 'kind'))
            steps.append({'operation': _g(o, 'name'), 'tools': [], 'verdict': 'unknown' if r.get('ok') else 'blocked',
                          'why': 'the operation names no tool', 'rules': r.get('rules', [])})
            continue
        per = [check(manager, worksite=worksite, profile=profile, machine=t, material=material, work=_g(o, 'kind'))
               for t in tools]
        order = {v: i for i, v in enumerate(VERDICTS)}
        worst = min((p.get('verdict', 'blocked') for p in per), key=lambda v: order.get(v, 0))
        steps.append({'operation': _g(o, 'name'), 'tools': tools, 'verdict': worst,
                      'rules': [x for p in per for x in p.get('rules', []) if x['status'] != 'passes']})
    order = {v: i for i, v in enumerate(VERDICTS)}
    verdict = min((s['verdict'] for s in steps), key=lambda v: order.get(v, 0))
    return {'ok': True, 'routing': routing, 'worksite': worksite, 'profile': profile, 'verdict': verdict,
            'steps': steps, 'blocked_steps': [s['operation'] for s in steps if s['verdict'] == 'blocked']}


def set_availability(manager=None, profile='', windows_json=None, hours_per_week_max=None, stated_by='', **_):
    """Set one person's availability by hand: windows ("24/7" or {"sat": [["09:00", "17:00"]]}) and / or their weekly
    maximum. Either may be left out (None / '') to keep it; windows are validated before anything is written."""
    rows = ((getattr(manager, 'objectTables', None) or {}).get('PersonAvailability') or {}) if manager else {}
    row = next((r for r in rows.values() if _g(r, 'profile_ref') == profile), None)
    if row is None:
        return {'ok': False, 'error': 'no PersonAvailability for %r in the live table' % profile}
    if windows_json not in (None, ''):
        try:
            w = windows(windows_json)
        except ValueError as e:
            return {'ok': False, 'error': str(e)}
        row.windows_json = windows_json if isinstance(windows_json, str) else __import__('json').dumps(windows_json)
        row.stated = True
    if hours_per_week_max not in (None, ''):
        try:
            h = float(hours_per_week_max)
        except (TypeError, ValueError):
            return {'ok': False, 'error': 'hours_per_week_max must be a number'}
        if not 0 <= h <= 168:
            return {'ok': False, 'error': 'hours_per_week_max must be 0..168 (0 = no cap)'}
        row.hours_per_week_max = h
    row.source = stated_by or row.source or 'set on the page'
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='person-availability')
    except Exception:                                      # noqa: BLE001
        pass
    w = windows(row.windows_json) if row.windows_json else None
    return {'ok': True, 'profile': profile, 'stated': bool(row.stated), 'window_hours_per_week':
            hours(w) if w is not None else None, 'hours_per_week_max': row.hours_per_week_max}
