"""
@module composition.custom.joining

join-1 to join-3: judge one joint by every criterion that applies, for every process asked. Three rules (Dustin,
2026-12-17, D-join-2):

1. the RUN and the DESIGN are separate facts. A design that fails is a completed run, kept with its numbers;
2. every criterion answers with a signed margin, (limit - value) / limit for a maximum: +0.2 = 20 % of the limit spare,
   -0.3 = 30 % over it, 0 = on the limit. All criteria are computed; nothing stops at the first failure;
3. several standards judge side by side. Verdicts are per source; only the sources a joint names as governing are
   summed into one.

A missing value is `unknown`, never a pass and never 0. Other modules' rows (TolStack) are read by name, not imported
at load time.

@consumers the analyses join-evaluate, join-catalogue and join-life-options (composition.joining_seed)
"""
import hashlib
import json

from composition.custom import joining_fatigue as F
from composition.custom.data_refs import named, rows
from composition.objects.joining._shared import JOINT_FORMS, MATERIAL_GROUPS

VERSION = 'join-3.0'
_WORST = ('fails', 'unknown', 'meets')
FAILURE_OF = {'gap_mm': 'fm-weld-root-flaw', 'mismatch_mm': 'fm-weld-root-flaw', 'peaking_deg': 'fm-weld-root-flaw',
              'carbon_equivalent': 'fm-weld-hydrogen-crack'}
_FATIGUE_OF = {'member': 'fm-weld-toe-fatigue', 'throat': 'fm-weld-throat-fatigue'}
_FIT_UP = ('gap_mm', 'mismatch_mm', 'peaking_deg')


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


def _load(r, k, default):
    v = _g(r, k)
    if isinstance(v, (dict, list)):
        return v
    return json.loads(v) if v else default      # malformed JSON raises: the run is an 'error', never a silent default


def _num(v):
    if isinstance(v, bool) or v is None or v == '':
        return None
    v = float(v)
    return v if v == v and abs(v) != float('inf') else None


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))


def limit_of(rule, point):
    """-> (limit, why not)"""
    vals = []
    for t in rule.get('terms') or []:
        if 'const' in t:
            vals.append(float(t['const']))
        else:
            base = _num(point.get(t['of']))
            if base is None:
                return None, '%s is not stated' % t['of']
            vals.append(float(t['frac']) * base)
    if not vals:
        return None, 'the criterion has no rule'
    return round((max if rule.get('combine') == 'max' else min)(vals), 6), ''


def margin_of(value, limit, sense):
    if not limit:
        return None
    return round(((limit - value) if sense == 'max' else (value - limit)) / abs(limit), 6)


def applies(c, joint):
    """-> (True / False / None = cannot tell, why)"""
    a, unsure = _load(c, 'applies_json', {}), []
    forms, groups, t = a.get('joint_forms'), a.get('material_groups'), a.get('t_mm')
    if forms:
        if not joint['form']:
            unsure.append('joint form is not stated')
        elif joint['form'] not in forms:
            return False, 'for %s joints' % ' / '.join(forms)
    if groups:
        ms = joint['materials']
        if any(m and m not in groups for m in ms):
            return False, 'for %s' % '; '.join(groups)
        if not all(ms):
            unsure.append('a material is not stated')
    if t:
        v = _num(joint['point'].get(t['of']))
        if v is None:
            unsure.append('%s is not stated' % t['of'])
        else:
            lo, hi = t.get('low'), t.get('high')
            if (lo is not None and (v < lo or (t.get('low_open') and v == lo))) or \
                    (hi is not None and (v > hi or (t.get('high_open') and v == hi))):
                return False, 'thickness %g mm is outside this limit\'s range' % v
    return (None, '; '.join(unsure)) if unsure else (True, '')


def judge(c, joint):
    """one criterion -> one result dict"""
    q, sense = _g(c, 'quantity'), _g(c, 'sense') or 'max'
    out = dict(criterion=_g(c, 'name'), source=_g(c, 'source_ref'), clause=_g(c, 'clause'), stage=_g(c, 'stage'),
               quantity=q, value=None, limit=None, unit=_g(c, 'unit'), margin=None, verdict='unknown', why='',
               failure_mode='')
    ok, why = applies(c, joint)
    if ok is False:
        return dict(out, verdict='not-applicable', why=why)
    if _g(c, 'check_kind') == 'pair-listed':
        a, b = joint['materials']
        out['value'] = [a, b]
        if not (a and b):
            return dict(out, why='a material is not stated')
        if sorted((a, b)) in [sorted(p) for p in _load(c, 'pairs_json', [])]:
            return dict(out, verdict='meets', why='listed as weldable; says nothing about weld quality')
        return dict(out, why='not listed: the source has little or no experience of this pair')
    limit, no_limit = limit_of(_load(c, 'rule_json', {}), joint['point'])
    value = joint['worst'].get(q)
    out.update(limit=limit, value=value)
    if value is not None and limit:
        out['margin'] = margin_of(value, limit, sense)     # kept even when applicability is unsure
    missing = [x for x in (why, no_limit, '' if value is not None else (joint['missing'].get(q) or q + ' is not stated'))
               if x]
    if missing:
        return dict(out, why='; '.join(dict.fromkeys(missing)))
    good = value <= limit if sense == 'max' else value >= limit
    return dict(out, verdict='meets' if good else 'fails', failure_mode='' if good else FAILURE_OF.get(q, ''),
                why='%g against a %s of %g %s' % (value, 'maximum' if sense == 'max' else 'minimum', limit, out['unit']))


def fatigue_classes(manager):
    return {c['name']: c for c in (F.load_class(r, _g) for r in rows(manager, 'JoinDetailClass'))}


def detail_keys(classes, keys):
    """the stated details plus what each one brings with it (a load carrying fillet is also checked on its throat)"""
    out = []
    for k in keys:
        _c, d = F.find_detail(classes, k)
        if d is None:
            raise ValueError('no fatigue detail %r' % k)
        out += [x for x in [k] + d['also'] if x not in out]
    return out


def judge_fatigue(c, joint, req, classes, process):
    """the fatigue criterion -> one result per weld detail of the joint"""
    base = dict(criterion=_g(c, 'name'), source=_g(c, 'source_ref'), clause=_g(c, 'clause'), stage=_g(c, 'stage'),
                quantity=_g(c, 'quantity'), value=None, limit=limit_of(_load(c, 'rule_json', {}), {})[0],
                unit=_g(c, 'unit'), margin=None, verdict='unknown', why='', failure_mode='')
    ok, unsure = applies(c, joint)
    if ok is False:
        return [dict(base, verdict='not-applicable', why=unsure)]
    mine = {n: k for n, k in classes.items() if k['source'] == _g(c, 'source_ref')}
    stated = _load(req, 'weld_details_json', [])
    if not stated:
        return [dict(base, why='which weld detail this joint is has not been stated')]
    out = []
    for key in detail_keys(mine, stated):
        r = dict(base, **F.judge_detail(mine, key, _load(req, 'duty_json', {}), _load(req, 'required_life_json', {}),
                                        joint['form'], process))
        if r['verdict'] in ('meets', 'fails') and ok is None:
            r.update(verdict='unknown', why='; '.join((unsure, r['why'])))
        if r['verdict'] == 'fails':
            r['failure_mode'] = _FATIGUE_OF[r['stress_at']]
        out.append(r)
    return out


def _worst(verdicts):
    vs = [v for v in verdicts if v in _WORST]
    return min(vs, key=_WORST.index) if vs else ''


def _stack(manager, ref):
    """the worst-case closing range of a tolerancing TolStack -> (low, high, why not)"""
    try:
        from tolerancing.custom.tol_checks import evaluate_stack
    except ImportError:
        return None, None, 'the tolerancing module is not available to read stack %s' % ref
    r = evaluate_stack(manager, ref)
    if not r.get('ok'):
        return None, None, 'stack %s is %s: %s' % (ref, r.get('verdict'), r.get('why'))
    if r.get('method') != 'worst-case':
        return None, None, 'stack %s is %s, not worst case' % (ref, r.get('method'))
    return r['closing_min_mm'], r['closing_max_mm'], ''


def read_joint(manager, req):
    """a JoinRequirement -> the numbers a criterion reads, worst case first"""
    geo = _load(req, 'geometry_json', {})
    point = {k: _num(v) for k, v in geo.items()}
    ts = [point.get('t_a_mm'), point.get('t_b_mm')]
    if any(t is not None and t <= 0 for t in ts):
        raise ValueError('a thickness must be above 0')
    if all(t is not None for t in ts):
        point['t_thin_mm'] = min(ts)
    form = _g(req, 'joint_form')
    if form and form not in JOINT_FORMS:
        raise ValueError('joint form %r is not one of %s' % (form, ', '.join(JOINT_FORMS)))
    mats = [_g(req, 'material_group_a'), _g(req, 'material_group_b')]
    for m in mats:
        if m and m not in MATERIAL_GROUPS:
            raise ValueError('material group %r is not one of the IS 15728 Annex C names' % m)
    worst, missing = {}, {}
    fit = _load(req, 'fit_up_json', {})
    for q in _FIT_UP:
        f = fit.get(q)
        if not f:
            continue
        if f.get('stack_ref'):
            lo, hi, why = _stack(manager, f['stack_ref'])
        else:
            lo, hi, why = _num(f.get('low')), _num(f.get('high')), ''
        if why or hi is None:
            missing[q] = why or q + ' has no upper bound stated'
            continue
        # a step or an angle counts either way; a gap below 0 is parts touching
        worst[q] = max(hi, 0.0) if q == 'gap_mm' else max(abs(hi), abs(lo if lo is not None else 0.0))
    ce = _load(req, 'material_facts_json', {}).get('carbon_equivalent')
    if ce:
        if not ce.get('source'):
            missing['carbon_equivalent'] = 'carbon_equivalent has no source'
        elif _num(ce.get('value')) is not None:
            worst['carbon_equivalent'] = _num(ce['value'])
    duty = _load(req, 'duty_json', {})
    throat = [abs(float(b[k])) for b in duty.get('throat_blocks') or [] for k in ('max_mpa', 'min_mpa')]
    if throat and not duty.get('source'):
        missing['throat_stress_mpa'] = 'the duty has no source'
    elif throat:
        worst['throat_stress_mpa'] = max(throat)
    return dict(form=form, materials=mats, point=point, worst=worst, missing=missing)


def evaluate_joint(manager, req, process, criteria, classes=None):
    """one joint x one process -> one JoinEvaluation record"""
    pname, rname = _g(process, 'name'), _g(req, 'name')
    rec = dict(requirement_ref=rname, process_ref=pname, run_status='completed', run_note='', governing_verdict='',
               by_source_json='{}', results_json='[]', design_point_json='{}', failure_mode_refs_json='[]',
               evidence='derived', is_prior=False, provenance_id=VERSION)
    inputs = {k: _g(req, k) for k in ('joint_form', 'geometry_json', 'fit_up_json', 'material_group_a',
                                      'material_group_b', 'material_facts_json', 'governing_source_refs_json',
                                      'duty_json', 'required_life_json', 'weld_details_json')}
    classes = fatigue_classes(manager) if classes is None else classes
    used = []
    try:
        used = [c for c in criteria if pname in _load(c, 'process_refs_json', [])]
        joint = read_joint(manager, req)
        results = []
        for c in used:
            results += judge_fatigue(c, joint, req, classes, pname) if _g(c, 'check_kind') == 'fatigue-damage' \
                else [judge(c, joint)]
        live = [r for r in results if r['verdict'] != 'not-applicable']
        by = {s: _worst([r['verdict'] for r in live if r['source'] == s]) for s in sorted({r['source'] for r in live})}
        governing = _load(req, 'governing_source_refs_json', [])
        # a governing standard with nothing to say about this joint leaves it unknown, not passed
        gov = _worst([by.get(s, 'unknown') for s in governing]) if governing else ''
        inputs['read'] = [joint['worst'], joint['missing']]        # a stack can change without this row changing
        rec.update(governing_verdict=gov, by_source_json=canonical(by), results_json=canonical(results),
                   design_point_json=canonical(dict(
                       {k: v for k, v in joint['point'].items() if v is not None}, **joint['worst'],
                       joint_form=joint['form'], materials=joint['materials'])),
                   failure_mode_refs_json=canonical(sorted({r['failure_mode'] for r in results if r['failure_mode']})))
        if not any(r['verdict'] in ('meets', 'fails') for r in live):
            why = sorted({r['why'] for r in live}) or ['no criterion here covers this joint with this process']
            rec.update(run_status='refused', run_note='; '.join(why))
    except (TypeError, ValueError, KeyError, AttributeError) as e:
        rec.update(run_status='error', run_note='%s: %s' % (type(e).__name__, e))
    rules = [[_g(c, k) for k in ('name', 'sense', 'rule_json', 'applies_json', 'pairs_json')] for c in used]
    if any(_g(c, 'check_kind') == 'fatigue-damage' for c in used):
        rules.append(sorted(classes.items()))
    rec['input_version'] = hashlib.sha256(canonical([VERSION, inputs, rules]).encode()).hexdigest()[:12]
    rec['name'] = 'join-eval:%s:%s:%s' % (rname, pname, rec['input_version'])
    return rec


def _keep(manager, rec):
    """a run is never overwritten; the same inputs are the same run"""
    if named(manager, 'JoinEvaluation', rec['name']) is not None:
        return False
    from composition.objects.joining.JoinEvaluation import JoinEvaluation
    JoinEvaluation(manager=manager, **rec)
    return True


def join_evaluate(manager=None, requirement='', write='yes', **_):
    """analysis join-evaluate"""
    req = named(manager, 'JoinRequirement', requirement)
    if req is None:
        return dict(ok=False, error='no JoinRequirement %r' % requirement)
    want = _load(req, 'process_refs_json', [])
    procs = [p for p in rows(manager, 'JoinProcess') if not want or _g(p, 'name') in want]
    lost = sorted(set(want) - {_g(p, 'name') for p in procs})
    if lost:
        return dict(ok=False, error='no JoinProcess %s' % ', '.join(lost))
    crit, classes = rows(manager, 'JoinCriterion'), fatigue_classes(manager)
    recs = [evaluate_joint(manager, req, p, crit, classes) for p in sorted(procs, key=lambda p: _g(p, 'name'))]
    kept = sum(_keep(manager, r) for r in recs) if str(write or 'yes').lower() in ('yes', 'true', '1') else 0
    return dict(ok=True, requirement=requirement, runs=[
        dict(r, by_source=json.loads(r['by_source_json']), results=json.loads(r['results_json'])) for r in recs],
        rows_written=kept, note='fit-up, material limits, fillet throat stress and weld fatigue. The strength of the joined parts '
                                   'themselves is not judged')


def join_life_options(manager=None, requirement='', **_):
    """analysis join-life-options: the same joint and duty, made every way the standard has a class for"""
    req = named(manager, 'JoinRequirement', requirement)
    if req is None:
        return dict(ok=False, error='no JoinRequirement %r' % requirement)
    classes = fatigue_classes(manager)
    crit = [c for c in rows(manager, 'JoinCriterion') if _g(c, 'check_kind') == 'fatigue-damage']
    want = _load(req, 'process_refs_json', [])
    try:
        joint, duty, life = read_joint(manager, req), _load(req, 'duty_json', {}), _load(req, 'required_life_json', {})
        stated, options, silent = _load(req, 'weld_details_json', []), {}, {}
        for p in rows(manager, 'JoinProcess'):
            pname = _g(p, 'name')
            if want and pname not in want:
                continue
            mine = [c for c in crit if pname in _load(c, 'process_refs_json', [])]
            live = [(c, applies(c, joint)) for c in mine]
            if not any(a[0] is not False for _c, a in live):
                silent[pname] = live[0][1][1] if live else 'no fatigue table here covers this process'
                continue
            for c, (_ok, unsure) in live:
                held = {n: k for n, k in classes.items() if k['source'] == _g(c, 'source_ref')}
                for key in [d['key'] for k in held.values() for d in k['details'] if d['stress_at'] == 'member']:
                    parts = [F.judge_detail(held, k, duty, life, joint['form'], pname) for k in detail_keys(held, [key])]
                    if parts[0]['verdict'] == 'not-applicable':
                        continue
                    if key in options:
                        options[key]['processes'].append(pname)
                        continue
                    # the weakest place decides; an unknown place leaves the option's life open
                    lives = [x['life_repeats'] if x['life_repeats'] else
                             float('inf') if x['life_is'].startswith('not limited') else None for x in parts]
                    shortest = None if None in lives else min(lives)
                    options[key] = dict(
                        detail=key, detail_class=parts[0]['detail_class'], source=_g(c, 'source_ref'), processes=[pname],
                        stated=key in stated, needs=parts[0]['needs'],
                        life_repeats=None if shortest in (None, float('inf')) else shortest,
                        life_is=('unknown' if shortest is None else parts[lives.index(shortest)]['life_is']),
                        verdict=_worst([x['verdict'] for x in parts]), checks=parts, unsure=unsure)
    except (TypeError, ValueError, KeyError, AttributeError) as e:
        return dict(ok=False, error='%s: %s' % (type(e).__name__, e))

    def order(o):
        n = {'unknown': -1.0}.get(o['life_is'], o['life_repeats'] if o['life_repeats'] is not None else float('inf'))
        return -n, o['detail']
    return dict(ok=True, requirement=requirement, options=sorted(options.values(), key=order), no_life_data=silent,
                note='fatigue life only, in repeats of the stated duty; longest first. "needs" must really be done and '
                     'checked for the class to hold. Not a verdict on fit-up, strength or corrosion')


def join_catalogue(manager=None, process='', **_):
    """analysis join-catalogue"""
    out = []
    for p in rows(manager, 'JoinProcess'):
        n = _g(p, 'name')
        if process and n != process:
            continue
        out.append(dict(
            process=n, family=_g(p, 'family'), melts=_g(p, 'melts'), summary=_g(p, 'summary'),
            criteria=[_g(c, 'name') for c in rows(manager, 'JoinCriterion') if n in _load(c, 'process_refs_json', [])],
            needs=[dict(kind=_g(t, 'kind'), need=_g(t, 'need'), provided_by=_load(t, 'provided_by_json', []))
                   for t in rows(manager, 'JoinToolRequirement') if _g(t, 'process_ref') == n]))
    if process and not out:
        return dict(ok=False, error='no JoinProcess %r' % process)
    return dict(ok=True, processes=out)
