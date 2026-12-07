"""
@module shelving.custom.shelving_scenario

shelving-design-for-scenario (Dustin 2026-11-29: "we want generalizable solutions for these supports so we can
re-usably define shelves for different scenarios"; the order: "start with making it feasible with as many 3D printed
parts first, then we can find alternate solutions with other parts and materials"; "find key structural areas that
can be replaced ... keeping non-critical parts printed").

A ShelvingScenario row is a requirement (kind, size, levels, target load per level, items, corner preference,
constraint, machine and access profile). The search is a FIXED ORDERED LIST, not an optimiser: it generates each
candidate through mech-parametric-assembly (the shared support parameters of both generators), checks it with
mech-panel-load-check (panel 'governing': the cubby floor, or the weakest shelf tile), and stops at the FIRST candidate
whose checked allowable load meets the target, has no invalid joint and stows the items. mech is called by NAME only.

THE ORDER (per corner option: the preferred one, or three-way then bracket for 'any'):
  1 printed     as generated; ribs 3 x 4 x min(10, room - 1); ribs 3 x 4 x min(20, room - 1) (when deeper fits);
                four-edge capture; 1 support joist; 2 support joists (room = the room under the panel the check reads)
  2 hybrid      (constraint 'hybrid allowed' or 'any') swap ONLY the governing element of the as-generated design:
                when the panel governs, the panel to a bought sheet, in the order of SHEETS below, the first that
                meets; when the rails govern (a bearing check), no generator option swaps a rail (named)
  3 non-printed ('any') no generator option makes the frame members non-printed: named, nothing generated
The target per level: the cubby floor's allowable; for a shelf unit the governing tile's allowable x the tiles on a
level (a uniform load shares by area; the tiles of a level are equal). Items: their total mass is added to the target
when larger, and each item's count must fit (mech-stowage-count). NOT CHECKED by the search (named on every result):
the shelf beams (mech-shelf-unit-check checks them), the rails' strength and the corner joints (the hybrid ladder
chains the rails), creep, a load kind other than uniform.

RECORDED: the selected design with the existing rows (shelving-design-record: ShelvingDesign + ShelvingInterior;
shelving-cost-record: ShelvingCostResult with the print hours; ShelvingLoadCheck of its governing panel), and the
search itself as a ShelvingOptionStudy ('<scenario>:search@r<rev>') with one ShelvingOptionResult per candidate tried
(tier printed / hybrid / non-printed, rank = the order tried, allowable, governing check, status selected / failed /
refused, why it failed in missing_json). The scenario row points to the search. Nothing is deleted.
"""
import json

from polariNoCode.analysis_calls import call_analysis
from shelving.custom.shelving_records import _all, _find, _g, _j, _num, _persist, _put, _rev, cost_record, \
    design_record

PROV = 'shelving-scenario'
#: bought sheet materials tried for a hybrid floor, in this order (the sheet list of mech's panel option study)
SHEETS = ('aluminium-6061-t6', 'aluminium-6063', 'steel-s235', 'stainless-304', 'carbon-steel', 'birch-plywood',
          'mdf', 'polycarbonate-bpa', 'pvc', 'polypropylene')
NOT_CHECKED = ['shelf beams (mech-shelf-unit-check)', 'rail strength and corner joints (mech-panel-hybrid-ladder '
               'chains the rails)', 'creep (no data)', 'load kinds other than uniform']


def _run(manager, name, **p):
    return call_analysis(manager, name, p)


def _jl(x, default):
    if isinstance(x, (list, dict)):
        return x
    try:
        return json.loads(x) if x else default
    except (TypeError, ValueError):
        return default


def scenario_row(manager, scenario='', **fields):
    """Write (or update) the ShelvingScenario row from the given fields; -> (row dict view, written)."""
    written = []
    row = _find(manager, 'ShelvingScenario', scenario)
    given = {k: v for k, v in fields.items() if v not in (None, '')}
    if row is None or given:
        base = {k: _g(row, k) for k in ('kind', 'outer_size_json', 'interior_size_json', 'levels', 'target_load_kg',
                                        'load_kind', 'items_json', 'corner', 'constraint', 'capability', 'profile',
                                        'notes')} if row is not None else {}
        base = {k: v for k, v in base.items() if v is not None}
        f = dict(dict(kind='cubby', outer_size_json='[]', interior_size_json='[]', levels=0, target_load_kg=-1.0,
                      load_kind='uniform', items_json='[]', corner='any', constraint='all printed', capability='',
                      profile='', notes=''), **base)
        for k, v in given.items():
            f[k] = v if not isinstance(v, (list, dict)) else _j(v)
        f.update(name=scenario, is_prior=True, provenance_id=PROV)
        row = _put(manager, 'ShelvingScenario', f, written)
    return {k: _g(row, k) for k in ('name', 'kind', 'outer_size_json', 'interior_size_json', 'levels',
                                    'target_load_kg', 'load_kind', 'items_json', 'corner', 'constraint',
                                    'capability', 'profile')}, written


def _generate(manager, generator, params):
    return _run(manager, 'mech-parametric-assembly', generator=generator, parameters_json=json.dumps(params))


def _evaluate(manager, sc, generator, params, items, target):
    """Generate one candidate and check it. -> dict(params, assembly, allowable_level_kg, governing, ok, why[])."""
    out = dict(params=params, why=[])
    g = _generate(manager, generator, params)
    if not g.get('ok'):
        out.update(status='refused', why=[g.get('error') or 'refused'])
        return out
    out['assembly'] = g['assembly']
    inv = (g.get('counts') or {}).get('invalid_joints', 0)
    if inv:
        out['why'].append('%d invalid joint(s): %s' % (inv, '; '.join(sorted({x['why'] for x in g.get('invalid') or []}))
                                                       [:500]))
    chk = _run(manager, 'mech-panel-load-check', assembly=g['assembly'], panel='governing', load_kg=float(target))
    if not chk.get('ok') or chk.get('status') != 'evaluated':
        out.update(status='failed', why=out['why'] + ['panel check not evaluated: %s' % (
            chk.get('error') or '; '.join(chk.get('missing') or []))])
        return out
    n_tiles = sum(1 for x in chk.get('per_panel') or [] if x['panel'].startswith('tile-0-'))
    per = chk['allowable_udl_kg']
    level = per * n_tiles if generator == 'shelf-unit' and n_tiles else per
    out.update(panel=chk['panel'], allowable_panel_kg=per, allowable_level_kg=round(level, 4),
               governing=chk.get('governing'), tiles_per_level=n_tiles or None, check_words=chk.get('words'),
               check_grade=chk.get('grade'), room_below_mm=(chk.get('supports') or {}).get('room_below_mm'),
               level_rule=('governing tile %.4g kg x %d tiles on a level (uniform load shared by area)' % (per, n_tiles)
                           if generator == 'shelf-unit' and n_tiles else 'the floor panel allowable'))
    if level + 1e-9 < target:
        out['why'].append('allowable %.2f kg per level < target %.2f kg (governed by %s on %s)' % (
            level, target, chk.get('governing'), chk['panel']))
    stow = []
    for it in items:
        s = _run(manager, 'mech-stowage-count', assembly=g['assembly'], item_json=json.dumps(
            {k: v for k, v in it.items() if k != 'count'}))
        want = int(it.get('count') or 0)
        got = s.get('count') if s.get('ok') else None
        stow.append(dict(item=it.get('name'), wanted=want, fits=got))
        if got is None or got < want:
            out['why'].append('%s: %s fit, %d wanted' % (it.get('name'), got, want))
    out['stowage'] = stow
    out['status'] = 'met' if not out['why'] else 'failed'
    return out


def _corners(sc):
    c = str(sc.get('corner') or 'any').strip()
    return [c] if c in ('three-way', 'bracket') else ['three-way', 'bracket']


def _base_params(sc, corner):
    p = dict(corner=corner)
    size = _jl(sc.get('outer_size_json'), []) or []
    if len(size) == 3:
        p.update(width_mm=float(size[0]), depth_mm=float(size[1]), height_mm=float(size[2]))
    if sc['kind'] == 'shelf-unit':
        cap = sc.get('capability') or ''
        p.update(tile_capability=cap, split_capability=cap)
        if int(float(sc.get('levels') or 0)) >= 2:
            p['levels'] = int(float(sc['levels']))
    return p


def _printed_options(room):
    opts = [('as generated', {})]
    if room is not None and room >= 3.0:
        d1 = min(10.0, room - 1.0)
        opts.append(('ribs 3 x 4 x %g' % d1, dict(rib_count=3, rib_width_mm=4.0, rib_depth_mm=d1)))
        d2 = min(20.0, room - 1.0)
        if d2 > d1 + 1e-9:
            opts.append(('ribs 3 x 4 x %g' % d2, dict(rib_count=3, rib_width_mm=4.0, rib_depth_mm=d2)))
    opts += [('four-edge capture', dict(four_edge='yes')), ('1 support joist', dict(support_joists=1)),
             ('2 support joists', dict(support_joists=2))]
    return opts


def design_for_scenario(manager, scenario='', kind='', outer_size_json='', interior_size_json='', levels='',
                        target_load_kg='', load_kind='', items_json='', corner='', constraint='', capability='',
                        profile='', design='', **_):
    """shelving-design-for-scenario (module doc)."""
    scenario = str(scenario or '').strip()
    if not scenario:
        return dict(ok=False, status=400, knob='scenario', error='name the scenario (a ShelvingScenario id)')
    sc, written = scenario_row(manager, scenario, kind=kind, outer_size_json=outer_size_json,
                               interior_size_json=interior_size_json, levels=levels, target_load_kg=target_load_kg,
                               load_kind=load_kind, items_json=items_json, corner=corner, constraint=constraint,
                               capability=capability, profile=profile)
    if sc['kind'] not in ('cubby', 'shelf-unit'):
        return dict(ok=False, status=400, knob='kind', error="kind must be 'cubby' or 'shelf-unit'")
    if sc['constraint'] not in ('all printed', 'hybrid allowed', 'any'):
        return dict(ok=False, status=400, knob='constraint', error="constraint: 'all printed' | 'hybrid allowed' | 'any'")
    target = _num(sc['target_load_kg'])
    if target <= 0:
        return dict(ok=False, status=400, knob='target_load_kg', error='state the target load per level (kg)')
    if sc['kind'] == 'shelf-unit' and not sc.get('capability'):
        return dict(ok=False, status=400, knob='capability', error='a shelf unit needs the machine its tiles and '
                                                                   'splits are made for (capability)')
    items = _jl(sc['items_json'], []) or []
    item_kg = sum(float(it.get('mass_g') or 0) * int(it.get('count') or 0) for it in items) / 1000.0
    notes = []
    if item_kg > target:
        notes.append('target raised from %g kg to the items\' %g kg' % (target, item_kg))
        target = item_kg
    if (sc.get('load_kind') or 'uniform') != 'uniform':
        notes.append('load kind %r is not checked: the search checks a uniform load' % sc['load_kind'])
    if _jl(sc.get('interior_size_json'), []):
        notes.append('interior_size_json is recorded but not searched over: the outer size is used (named)')
    generator = 'cubby' if sc['kind'] == 'cubby' else 'shelf-unit'
    tried, chosen, best = [], None, None

    def attempt(tier, label, corner, params):
        nonlocal chosen, best
        r = _evaluate(manager, sc, generator, params, items, target)
        r.update(tier=tier, option=label, corner=corner, order=len(tried) + 1)
        tried.append(r)
        if r.get('allowable_level_kg') is not None and not any('invalid joint' in w for w in r['why']) and (
                best is None or r['allowable_level_kg'] > best['allowable_level_kg']):
            best = r
        if r['status'] == 'met' and chosen is None:
            chosen = r
        return r

    # 1 printed
    gov_first = {}
    for corner in _corners(sc):
        base = _base_params(sc, corner)
        r0 = attempt('printed', 'as generated', corner, base)
        gov_first[corner] = r0
        if chosen:
            break
        for label, extra in _printed_options(r0.get('room_below_mm'))[1:]:
            attempt('printed', label, corner, dict(base, **extra))
            if chosen:
                break
        if chosen:
            break
    # 2 hybrid: only the governing element of the as-generated design
    if chosen is None and sc['constraint'] in ('hybrid allowed', 'any'):
        for corner in _corners(sc):
            r0 = gov_first.get(corner) or {}
            if str(r0.get('governing') or '').startswith('bearing'):
                tried.append(dict(tier='hybrid', option='rails to a bought member', corner=corner, status='refused',
                                  order=len(tried) + 1, params={}, why=[
                                      'the rails govern (%s): no generator option swaps a rail' % r0.get('governing')]))
                continue
            for mat in SHEETS:
                attempt('hybrid', 'floor panel -> %s sheet' % mat, corner,
                        dict(_base_params(sc, corner), support_material=mat))
                if chosen:
                    break
            if chosen:
                break
    # 3 non-printed
    if chosen is None and sc['constraint'] == 'any':
        tried.append(dict(tier='non-printed', option='non-printed frame members', corner='', status='refused',
                          order=len(tried) + 1, params={}, why=['no generator option makes the posts or rails '
                                                                'non-printed (named, not generated)']))
    pick = chosen or best
    out = dict(ok=True, scenario=scenario, met=chosen is not None, target_kg=target, notes=notes,
               not_checked=NOT_CHECKED, search='ordered list (module doc), not an optimiser',
               tried=[dict(order=t['order'], tier=t['tier'], option=t['option'], corner=t['corner'],
                           status=t['status'], allowable_level_kg=t.get('allowable_level_kg'),
                           allowable_panel_kg=t.get('allowable_panel_kg'), tiles_per_level=t.get('tiles_per_level'),
                           governing=t.get('governing'), panel=t.get('panel'), why=t['why'],
                           assembly=t.get('assembly')) for t in tried])
    rows = dict(scenario=scenario, written=written)
    if pick is not None:
        dname = str(design or '').strip() or '%s-design' % scenario
        dr = design_record(manager, design=dname, generator=generator, parameters_json=json.dumps(pick['params']),
                           profile=sc.get('profile') or '')
        if dr.get('ok'):
            rows['design'] = dr['design']
            cr = cost_record(manager, design_ref=dr['design'], profile=sc.get('profile') or '')
            rows['cost'] = cr.get('rows', [])
            costs = [_find(manager, 'ShelvingCostResult', n) for n in rows['cost']]
            out['cost'] = [dict(currency=_g(c, 'currency'), consumed=_g(c, 'consumed_total'),
                                purchase=_g(c, 'purchase_total'), grade=_g(c, 'grade'),
                                unpriced=_jl(_g(c, 'unpriced_json'), [])) for c in costs if c is not None]
            out['print_hours'] = _g(costs[0], 'print_hours') if costs and costs[0] is not None else None
            acct = _jl(_g(costs[0], 'rate_basis_json'), {}).get('account', {}) if costs and costs[0] is not None \
                else {}
            out['print_hours_basis'] = acct.get('lookup_order')
            out['print_time_display'] = acct.get('display')     # days above 24 h (24 h of continuous printing each)
            lc = _record_check(manager, dr['design'], pick, target)
            rows['load_check'] = lc
        out['selected'] = dict(option=pick['option'], tier=pick['tier'], corner=pick['corner'],
                               assembly=pick.get('assembly'), params=pick['params'],
                               allowable_level_kg=pick.get('allowable_level_kg'), governing=pick.get('governing'),
                               panel=pick.get('panel'), level_rule=pick.get('level_rule'),
                               stowage=pick.get('stowage'), why_not_met=pick['why'] if not chosen else [])
    # the search as an option study with one result per candidate tried
    srev = _rev('scenario', sc, [(t['option'], t['corner'], t.get('allowable_level_kg'), t['status']) for t in tried])
    sname = '%s:search@r%s' % (scenario, srev)
    refs = []
    for t in tried:
        rn = '%s:%02d-%s' % (sname, t['order'], t['option'].replace(' ', '-'))
        refs.append(rn)
        status = 'selected' if (chosen is not None and t is chosen) else ('best-found' if (chosen is None and t is best)
                                                                           else t['status'])
        _put(manager, 'ShelvingOptionResult', dict(
            name=rn, study_ref=sname, key=t['option'], tier=t['tier'], status=status, rank=t['order'],
            material=t['params'].get('support_material', 'pla') if t.get('params') else '',
            thickness_mm=-1.0, change='%s (%s corners): %s' % (t['option'], t['corner'] or '-', _j(t.get('params'))),
            allowable_kg=_num(t.get('allowable_level_kg')), allowable_strength_kg=-1.0,
            governing=t.get('governing') or '', governs_next='', panel_mass_g=-1.0, printed_mass_g=-1.0,
            non_printed_mass_g=-1.0, non_printed_count=-1, cost=-1.0, currency='', cost_grade='', cost_gap='',
            printed_hours=-1.0, hours_gap='see the selected design\'s ShelvingCostResult',
            missing_json=_j(t['why']), detail_json=_j(dict(assembly=t.get('assembly'), panel=t.get('panel'),
                                                           level_rule=t.get('level_rule'),
                                                           stowage=t.get('stowage'))),
            is_prior=True, provenance_id=PROV, notes='shelving-design-for-scenario candidate %d' % t['order']),
            written)
    _put(manager, 'ShelvingOptionStudy', dict(
        name=sname, design_ref=rows.get('design', ''), revision=srev, panel='governing',
        masses_kg_json=_j([target]), capability=sc.get('capability') or '', tiers_json=_j(dict(
            tried=len(tried), met=chosen is not None)), best_printed=(best or {}).get('option', ''),
        best_printed_kg=_num((best or {}).get('allowable_level_kg')), as_generated_kg=_num(
            tried[0].get('allowable_level_kg') if tried else None), rail_study_ref='', result_refs_json=_j(refs),
        words='', is_prior=True, provenance_id=PROV, notes='shelving-design-for-scenario: the candidates tried, in '
                                                           'order'), written)
    words = ('%s: %s at %g kg per level -> %s' % (
        scenario, sc['constraint'], target,
        ('MET by %s (%s corners): %.2f kg (%s)' % (pick['option'], pick['corner'], pick['allowable_level_kg'],
                                                     pick.get('governing'))) if chosen else
        ('NOT MET: best found %s (%s corners) %.2f kg (%s)' % (pick['option'], pick['corner'],
                                                               pick['allowable_level_kg'], pick.get('governing'))
         if pick else 'NOT MET: nothing evaluated')))
    if out.get('print_time_display'):
        words += '; printing %s (stored as %.2f h)' % (out['print_time_display']['text'], out['print_hours'])
    srow = _find(manager, 'ShelvingOptionStudy', sname)
    if isinstance(srow, dict):
        srow['words'] = words
    elif srow is not None:
        srow.words = words
    _put(manager, 'ShelvingScenario', dict(
        name=scenario, search_ref=sname, status='met' if chosen else ('not-met' if pick else 'refused'),
        selected_design_ref=rows.get('design', ''), words=words), written)
    _persist(manager, 'shelving-design-for-scenario')
    rows['search'] = sname
    rows['results'] = refs
    out.update(rows=rows, words=words)
    return out


def _record_check(manager, design_ref, pick, target):
    """A ShelvingLoadCheck row of the selected design's governing panel at the target load."""
    chk = _run(manager, 'mech-panel-load-check', assembly=pick['assembly'], panel=pick.get('panel') or 'governing',
               load_kg=float(target))
    if not chk.get('ok'):
        return ''
    written = []
    crev = _rev('load', pick['assembly'], chk.get('panel'), target, chk.get('allowable_udl_kg'), chk.get('checks'))
    cname = '%s:load:%s@r%s' % (design_ref, chk.get('panel'), crev)
    gaps = dict(chk.get('gaps') or {}, always=chk.get('always') or [], not_evaluated=chk.get('not_evaluated') or [])
    _put(manager, 'ShelvingLoadCheck', dict(
        name=cname, design_ref=design_ref, revision=crev, panel=chk.get('panel'),
        supports_json=_j(chk.get('supports') or {}), material=chk.get('material', ''),
        condition=chk.get('condition', ''), thickness_mm=_num(chk.get('thickness_mm')),
        span_json=_j(chk.get('span') or {}), load_kg=float(target), point_kg=0.0,
        checks_json=_j([{k: v for k, v in c.items() if k != 'utilisation_raw'} for c in chk.get('checks') or []]),
        allowable_by_check_json=_j(chk.get('allowable_by_check') or []), governing=chk.get('governing') or '',
        allowable_kg=_num(chk.get('allowable_udl_kg')), allowable_strength_kg=_num(chk.get('allowable_strength_kg')),
        grade=chk.get('grade') or '', gaps_json=_j(gaps), knobs_json=_j((chk.get('gaps') or {}).get('knobs', [])),
        words=chk.get('words') or '', is_prior=True, provenance_id=PROV,
        notes='mech-panel-load-check of the scenario\'s selected design'), written)
    return cname


_ = _all
