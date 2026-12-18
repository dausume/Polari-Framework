"""
@module composition.custom.joining_rank

join-4: every way to make one joint, best first. The order is fixed (Dustin 2026-12-17): life, then whether a hidden
flaw can be found, then repair, then tools already provided, cost last. Each step only orders what the step before left
level, so cost can never outrank life. Within a step: known good, then unknown, then known bad. Unknown is never a pass.

@consumers composition.joining_seed (analysis join-rank)
"""
import json

from composition.custom import joining as J
from composition.custom.data_refs import named, rows
from composition.objects.joining._shared import FACT_LEVELS

STEPS = ('life', 'flaw-detection', 'repair', 'tools', 'cost')
_INF = float('inf')
_FIT_OK = ('meets', 'no check applies')


def fact_for(facts, process, aspect, form):
    """the facts of one aspect that hold for this process and joint -> (level or 'unknown', the facts used)

    Several facts: the worst level stated stands, so one source cannot hide another's warning."""
    mine = []
    for f in facts:
        if J._g(f, 'aspect') != aspect or process not in J._load(f, 'process_refs_json', []):
            continue
        forms = J._load(f, 'applies_json', {}).get('joint_forms')
        if forms and form not in forms:
            continue
        if J._g(f, 'level') in FACT_LEVELS[aspect] and J._g(f, 'source_ref') and J._g(f, 'quote'):
            mine.append(f)
    if not mine:
        return 'unknown', []
    level = max((J._g(f, 'level') for f in mine), key=FACT_LEVELS[aspect].index)
    return level, [dict(fact=J._g(f, 'name'), level=J._g(f, 'level'), source=J._g(f, 'source_ref'),
                        clause=J._g(f, 'clause'), quote=J._g(f, 'quote'), statement=J._g(f, 'statement'),
                        failure_mode=J._g(f, 'failure_mode_ref')) for f in mine]


def _place(level, levels):
    """known good 0, unknown 1, known bad 2 (a middle level, were there one, would sit with unknown)"""
    if level == levels[0]:
        return 0
    return 2 if level == levels[-1] else 1


def tools_for(tools, process):
    """-> ('provided' / 'not provided' / 'unknown', machine needs)"""
    need = [t for t in tools if J._g(t, 'process_ref') == process and J._g(t, 'kind') == 'machine']
    if not need:
        return 'unknown', []
    out = [dict(need=J._g(t, 'need'), provided_by=J._load(t, 'provided_by_json', []), context=J._g(t, 'context'))
           for t in need]
    return ('provided' if all(x['provided_by'] for x in out) else 'not provided'), out


def read_costs(costs):
    """-> ({process: (value, unit, source)}, [why a cost was not used])"""
    if not costs:
        return {}, []
    raw = json.loads(costs) if isinstance(costs, str) else costs
    good, bad, units = {}, [], set()
    for p, c in sorted(raw.items()):
        c = c if isinstance(c, dict) else {}
        try:
            v = J._num(c.get('value'))
        except (TypeError, ValueError):
            v = None
        if v is None or v < 0:
            bad.append('%s: no usable value' % p)
        elif not (c.get('source') and c.get('unit')):
            bad.append('%s: a cost needs a unit and a source' % p)
        else:
            good[p] = (v, c['unit'], c['source'])
            units.add(c['unit'])
    if len(units) > 1:
        return {}, bad + ['costs are in different units (%s): none used' % ', '.join(sorted(units))]
    return good, bad


def what_is_missing(req):
    """what a joint has not stated, and what each gap stops -> [{what, stops}]; nothing is filled in for it"""
    geo, duty = J._load(req, 'geometry_json', {}), J._load(req, 'duty_json', {})
    life, fit = J._load(req, 'required_life_json', {}), J._load(req, 'fit_up_json', {})
    gaps = [
        (not J._g(req, 'joint_form'), 'joint form', 'which limits and weld details apply'),
        (J._num(geo.get('t_a_mm')) is None or J._num(geo.get('t_b_mm')) is None, 'thickness of both parts',
         'every limit that scales with thickness'),
        (not (J._g(req, 'material_group_a') and J._g(req, 'material_group_b')), 'material of both parts',
         'whether a process and its life table cover this joint at all'),
        (not any(fit.get(k) for k in J._FIT_UP), 'fit-up (gap, step or angle at the joint, worst case)',
         'ruling a process in or out'),
        (not J._load(req, 'weld_details_json', []), 'which weld detail it is (how the weld is made and finished)',
         'any fatigue life'),
        (not (duty.get('blocks') or duty.get('throat_blocks')), 'duty (stresses at the weld and how often)',
         'any fatigue life'),
        (bool(duty.get('blocks') or duty.get('throat_blocks')) and not duty.get('source'), 'the source of the duty',
         'using the duty at all'),
        (not (life.get('repeats') or life.get('cycles')), 'required life of this machine',
         'saying whether a life is enough, so any recommendation'),
        (not J._load(req, 'governing_source_refs_json', []), 'which standards govern this joint',
         'nothing: every source is then applied, the strictest included'),
        (not J._g(req, 'consequence'), 'what a failure of this joint would cost (category A, B or C)',
         'choosing how much inspection it needs'),
    ]
    return [dict(what=w, stops=s) for miss, w, s in gaps if miss]


def _fitness(run, sources):
    """every check of a run except fatigue life -> (verdict, the failing results)

    Where the sources that judge this joint have no such check for the process, nothing is left open."""
    res = [r for r in run['results'] if r['quantity'] != 'fatigue_damage' and r['verdict'] != 'not-applicable'
           and (not sources or r['source'] in sources)]
    if not res:
        return 'no check applies', []
    return J._worst([r['verdict'] for r in res]), [r for r in res if r['verdict'] == 'fails']


def _key(c):
    life = {'meets': 0, 'unknown': 1, 'fails': 2}[c['life']['verdict']]
    n = c['life']['repeats']
    return (life, -(n if n is not None else 0.0),          # a longer life leads, also among the unknown and failing
            _place(c['flaw_detection']['level'], FACT_LEVELS['flaw-detection']),
            _place(c['repair']['level'], FACT_LEVELS['repair']),
            {'provided': 0, 'unknown': 1, 'not provided': 2}[c['tools']['state']],
            c['cost']['value'] if c['cost']['value'] is not None else _INF)


def _steps(key):
    return (key[0:2], key[2:3], key[3:4], key[4:5], key[5:6])


def join_rank(manager=None, requirement='', costs='', **_):
    """analysis join-rank"""
    req = named(manager, 'JoinRequirement', requirement)
    if req is None:
        return dict(ok=False, error='no JoinRequirement %r' % requirement)
    try:
        cost, cost_notes = read_costs(costs)
    except (TypeError, ValueError, AttributeError) as e:
        return dict(ok=False, error='costs: %s' % e)
    ev = J.join_evaluate(manager, requirement, write='no')
    if not ev.get('ok'):
        return ev
    lo = J.join_life_options(manager, requirement)
    if not lo.get('ok'):
        return lo
    facts, tools = rows(manager, 'JoinProcessFact'), rows(manager, 'JoinToolRequirement')
    form, governing = J._g(req, 'joint_form'), J._load(req, 'governing_source_refs_json', [])
    stated = J._load(req, 'weld_details_json', [])
    ranked, ruled_out, not_run = [], [], []
    for run in ev['runs']:
        p = run['process_ref']
        if run['run_status'] == 'error':
            not_run.append(dict(process=p, why=run['run_note']))
            continue
        fit, failing = _fitness(run, governing)
        if fit == 'fails':
            ruled_out.append(dict(process=p, by=[dict(
                criterion=r['criterion'], source=r['source'], why=r['why'], failure_mode=r['failure_mode'],
                change=('bring %s down by %g %s' % (r['quantity'], round(r['value'] - r['limit'], 6), r['unit']))
                if isinstance(r['value'], (int, float)) and r['limit'] and r['margin'] is not None and r['margin'] < 0
                else '') for r in failing]))
            continue
        ways = [o for o in lo['options'] if p in o['processes']] or [None]
        for o in ways:
            life = dict(verdict='unknown', repeats=None, life_is='unknown', detail='', detail_class='', needs=[],
                        why=lo['no_life_data'].get(p, 'no fatigue table here covers this process'))
            if o is not None:
                # a joint that fits only as far as is known cannot be said to last
                v = o['verdict'] if o['verdict'] in ('meets', 'fails') else 'unknown'
                if v == 'meets' and fit not in _FIT_OK:
                    v = 'unknown'
                unlimited = o['life_is'].startswith('not limited')
                life = dict(verdict=v, repeats=_INF if unlimited and v == 'meets' else o['life_repeats'],
                            life_is=o['life_is'], detail=o['detail'], detail_class=o['detail_class'], needs=o['needs'],
                            stated=o['stated'], source=o['source'],
                            why='; '.join(x for x in ['fit-up and material checks: %s' % fit if fit not in _FIT_OK else ''] +
                                          sorted({c['why'] for c in o['checks'] if c['why']}) if x))
            dl, df = fact_for(facts, p, 'flaw-detection', form)
            rl, rf = fact_for(facts, p, 'repair', form)
            ts, tn = tools_for(tools, p)
            cv = cost.get(p)
            ranked.append(dict(
                process=p, detail=life['detail'], fit=fit, life=life,
                flaw_detection=dict(level=dl, facts=df), repair=dict(level=rl, facts=rf),
                tools=dict(state=ts, machines=tn),
                cost=dict(value=cv[0] if cv else None, unit=cv[1] if cv else '', source=cv[2] if cv else ''),
                failure_modes=sorted({f['failure_mode'] for f in df + rf if f['failure_mode']}
                                     | set(json.loads(run['failure_mode_refs_json'])))))
    ranked.sort(key=lambda c: (_key(c), c['process'], c['detail']))
    keys = [_key(c) for c in ranked]
    for i, c in enumerate(ranked):
        nxt = keys[i + 1] if i + 1 < len(ranked) else None
        c['rank'] = i + 1
        c['ahead_of_next_by'] = '' if nxt is None else next(
            (s for s, a, b in zip(STEPS, _steps(keys[i]), _steps(nxt)) if a != b), 'nothing: level on every step')
        if c['life']['repeats'] == _INF:
            c['life']['repeats'] = None                    # stays readable as JSON; life_is says "not limited"
    best = ranked[0] if ranked else None
    recommended = bool(best) and best['life']['verdict'] == 'meets'
    suggestions = []
    mine = [c for c in ranked if c['detail'] in stated]
    if mine and best and best['detail'] not in stated and best['life']['verdict'] == 'meets':
        was = min(mine, key=lambda c: c['rank'])
        gain = ''
        if best['life']['repeats'] and was['life']['repeats']:
            gain = ': about %.3g times the life%s' % (
                best['life']['repeats'] / was['life']['repeats'],
                ' (a life worked out past the table\'s last column)' if 'past the last column' in best['life']['life_is']
                else '')
        suggestions.append('make it as %s (class %s) instead of %s (class %s)%s. It demands: %s' % (
            best['detail'], best['life']['detail_class'], was['detail'], was['life']['detail_class'], gain,
            '; '.join(best['life']['needs']) or 'nothing further stated'))
    for r in ruled_out:
        for b in r['by']:
            if b['change']:
                suggestions.append('%s: %s and %s no longer rules it out' % (r['process'], b['change'], b['criterion']))
    if not stated:
        suggestions.append('state which weld detail this joint is: without it no life can be worked out')
    return dict(
        ok=True, requirement=requirement, order=list(STEPS), ranked=ranked, ruled_out=ruled_out, not_run=not_run,
        recommended=dict(process=best['process'], detail=best['detail']) if recommended else None,
        why_none='' if recommended else 'nothing here is known to last the required life' if ranked
        else 'every process is ruled out or could not be run',
        judged_by=governing or 'every source with a criterion for the process (the joint names no governing standard)',
        suggestions=suggestions, cost_notes=cost_notes, missing=what_is_missing(req),
        note='Rank 1 is recommended only when its life is known to meet the requirement. Life is fatigue life by the '
             'cited table; fit-up and material checks must not fail. Corrosion and the strength of the parts are not '
             'judged. Unknown means no source here says; it is never counted as good.')
