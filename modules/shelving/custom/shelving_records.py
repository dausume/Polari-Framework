"""
@module shelving.custom.shelving_records

The shelving analyses (seeded in shelving_seed). Each one runs mech's analyses BY NAME through
polariNoCode.analysis_calls.call_analysis and keeps what they return as shelving rows. mech is referred to by name only:
analysis names, and row classes read from manager.objectTables by class name. Nothing here imports mech, and mech does
not import shelving.

ROWS ARE KEPT, NEVER DELETED, KEYED BY REVISION (as mech's MechBeamStudy): '<design>@r<revision>', revision =
sha256[:12] of the inputs and the result. Re-running with the same inputs rewrites the same row (no duplicate).
Changed inputs (e.g. floor_thickness_mm=4) make a new revision beside the old one, and the old rows stay. Rows are
created with manager= (or as dicts on a selftest stub tree) and persisted by Polari (schedule_persist). There is no
direct DB call.

  shelving-design-record   run (or re-read) one mech-parametric-assembly design, store ShelvingDesign + ShelvingInterior
  shelving-load-study      mech-panel-load-check + mech-panel-option-study + mech-panel-hybrid-ladder on one panel ->
                           ShelvingLoadCheck, ShelvingOptionStudy, ShelvingOptionResult (options and ladder steps)
  shelving-stowage-record  mech-stowage-count for one item -> ShelvingStowageResult
  shelving-cost-record     mech-bom-cost -> one ShelvingCostResult per currency
  shelving-evaluate        all of the above for one design; returns the row names
"""
import datetime
import hashlib
import json
import re
from types import SimpleNamespace

from polariNoCode.analysis_calls import call_analysis

PROV = 'shelving'


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _tables(manager):
    if getattr(manager, 'objectTables', None) is None:
        manager.objectTables = {}
    return manager.objectTables


def _all(manager, cls):
    return list((_tables(manager).get(cls) or {}).values())


def _find(manager, cls, name):
    return next((r for r in _all(manager, cls) if _g(r, 'name') == name), None)


def _j(x):
    return json.dumps(x, sort_keys=True, default=str)


def _rev(*parts):
    return hashlib.sha256(_j(parts).encode()).hexdigest()[:12]


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s).lower()).strip('-') or 'item'


def _num(x, default=-1.0):
    try:
        return float(x) if x is not None else default
    except (TypeError, ValueError):
        return default


def _put(manager, cls_name, fields, written):
    """Create (manager=) or update (attributes) one row of a shelving class; Polari persists it. Never deletes."""
    from shelving import shelving_basis
    cls = getattr(shelving_basis, cls_name)
    row = _find(manager, cls_name, fields['name'])
    if row is None:
        if isinstance(manager, SimpleNamespace):                     # selftest stub tree
            row = dict(fields)
            _tables(manager).setdefault(cls_name, {})[fields['name']] = row
        else:
            row = cls(manager=manager, **fields)
        written.append('%s:%s (created)' % (cls_name, fields['name']))
        return row
    changed = False
    for k, v in fields.items():
        if k in ('created_at', 'sequence'):
            continue
        if isinstance(row, dict):
            if row.get(k) != v:
                row[k], changed = v, True
        elif getattr(row, k, None) != v:
            setattr(row, k, v)
            changed = True
    written.append('%s:%s (%s)' % (cls_name, fields['name'], 'updated' if changed else 'unchanged'))
    return row


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _run(manager, name, **params):
    return call_analysis(manager, name, params)


def _design_row(manager, design_ref):
    row = _find(manager, 'ShelvingDesign', design_ref)
    if row is None:
        return None, dict(ok=False, status=404, knob='design_ref', error='no ShelvingDesign named %r' % design_ref)
    return row, None


# ---- design + interior ---------------------------------------------------------------------------------------------

def design_record(manager, design='', generator='cubby', parameters_json='', assembly='', profile='', **_):
    """shelving-design-record: one design (a generator + parameters, or an existing generated MechAssembly by name)
    -> ShelvingDesign + ShelvingInterior rows (module doc)."""
    params = {}
    if assembly:
        a = _find(manager, 'MechAssembly', assembly)
        if a is None:
            return dict(ok=False, status=404, knob='assembly', error='no MechAssembly named %r' % assembly)
        generator = _g(a, 'generator', '') or generator
        try:
            params = json.loads(_g(a, 'parameters_json') or '{}')
        except ValueError:
            params = {}
        params = {k: v for k, v in params.items() if k not in ('generator', 'generator_version')}
        if generator == 'cubby' and 'floor_thickness_mm' not in params:
            # a cubby stored before floor_thickness_mm existed had floor = panel thickness (mech's regenerate rule)
            params['floor_thickness_mm'] = params.get('panel_thickness_mm', 4.0)
    else:
        try:
            params = json.loads(parameters_json) if parameters_json else {}
        except ValueError as e:
            return dict(ok=False, status=400, knob='parameters_json', error=str(e))
    res = _run(manager, 'mech-parametric-assembly', generator=generator, parameters_json=json.dumps(params))
    if not res.get('ok'):
        return dict(ok=False, status=422, knob='parameters', error=res.get('error'))
    full = res.get('parameters') or {}
    kind = 'cubby' if generator == 'cubby' else 'shelf-unit'
    corner = full.get('corner', '')
    design = str(design or '').strip() or '%s-%s' % (kind, corner)
    bom = _run(manager, 'mech-bom-cost', assembly=res['assembly'], profile=profile)
    lines = bom.get('lines') or [] if bom.get('ok') else []
    printed = [x for x in lines if x['route'] == 'print']
    summary = dict(assembly=res['assembly'], counts=res.get('counts'), mass_g=res.get('mass_g'))
    rev = _rev(generator, full, summary)
    name = '%s@r%s' % (design, rev)
    written = []
    existing = _find(manager, 'ShelvingDesign', name)
    seq = _g(existing, 'sequence') if existing is not None else 1 + len([
        r for r in _all(manager, 'ShelvingDesign') if _g(r, 'design') == design])
    n_print = sum(x['count'] for x in printed)
    n_inst = (res.get('counts') or {}).get('instances', -1)
    fields = dict(
        name=name, design=design, revision=rev, sequence=seq, kind=kind, generator=generator,
        parameters_json=_j(full), corner=corner,
        outer_size_json=_j([full.get('width_mm'), full.get('depth_mm'), full.get('height_mm')]),
        assembly_ref=res['assembly'], part_count=n_inst, printed_count=n_print if lines else -1,
        bought_count=(n_inst - n_print) if lines else -1,
        printed_mass_g=round(sum(x['mass_g'] for x in printed if x['mass_g'] is not None), 4) if printed else -1.0,
        printed_volume_cm3=_num(bom.get('printed_volume_cm3')) if bom.get('ok') else -1.0,
        summary='%s %s (%s): %s instances, %s printed (%.1f g solid), assembly %s' % (
            kind, design, corner or '-', n_inst, n_print, sum(x['mass_g'] or 0 for x in printed), res['assembly']),
        created_at=_g(existing, 'created_at') if existing is not None else _now(), is_prior=True,
        provenance_id=PROV,
        notes='from mech-parametric-assembly (%s) and mech-bom-cost lines (counts, solid mass and volume)%s' % (
            generator, '' if bom.get('ok') else '; mech-bom-cost refused: %s' % bom.get('error')))
    _put(manager, 'ShelvingDesign', fields, written)
    it = (res.get('layout') or {}).get('interior') or {}
    spaces = it['spaces'] if 'spaces' in it else ([dict(it, space=0)] if it else [])
    interiors = []
    for sp in spaces:
        iname = '%s:%s' % (name, 'interior' if kind == 'cubby' else 'space-%d' % sp.get('space', 0))
        cb = sp.get('clear_box') or {}
        _put(manager, 'ShelvingInterior', dict(
            name=iname, design_ref=name, space=sp.get('space', 0), opening_json=_j(sp.get('opening') or {}),
            clear_box_json=_j(cb), enclosed_box_json=_j(sp.get('enclosed_box') or {}),
            floor_well_json=_j(sp.get('floor_well') or {}), ceiling_recess_json=_j(sp.get('ceiling_recess') or {}),
            volume_l_json=_j(sp.get('volume_l') or {}), clear_volume_l=_num(cb.get('volume_l')),
            method=sp.get('method') or it.get('method') or '', is_prior=True, provenance_id=PROV, notes=''), written)
        interiors.append(iname)
    _persist(manager, 'shelving-design-record')
    return dict(ok=True, design=name, interiors=interiors, assembly=res['assembly'], written=written,
                words=fields['summary'])


# ---- load check, option study, hybrid ladder ------------------------------------------------------------------------

def _tier(o):
    return 'printed' if o.get('tier') == 1 else 'non-printed'


def load_study(manager, design_ref='', panel='', load_kg=0.0, masses_kg_json='[]', capability='', **_):
    """shelving-load-study (module doc). panel defaults to 'bottom' (cubby) or, for a shelf unit, the GOVERNING tile:
    mech-panel-load-check panel='governing' checks every tile as generated and reports the one with the lowest
    allowable load (ruled 2026-11-29: "go with your recommendations")."""
    d, err = _design_row(manager, design_ref)
    if err:
        return err
    asm = _g(d, 'assembly_ref')
    if not panel:
        panel = 'bottom' if _g(d, 'kind') == 'cubby' else 'governing'
    written = []
    chk = _run(manager, 'mech-panel-load-check', assembly=asm, panel=panel, load_kg=float(load_kg or 0))
    if not chk.get('ok'):
        return dict(ok=False, status=422, knob='panel', error=chk.get('error'))
    panel = chk.get('panel') or panel
    crev = _rev('load', asm, panel, load_kg, chk.get('allowable_udl_kg'), chk.get('checks'))
    cname = '%s:load:%s@r%s' % (design_ref, panel, crev)
    gaps = dict(chk.get('gaps') or {}, always=chk.get('always') or [], not_evaluated=chk.get('not_evaluated') or [])
    _put(manager, 'ShelvingLoadCheck', dict(
        name=cname, design_ref=design_ref, revision=crev, panel=panel, supports_json=_j(chk.get('supports') or {}),
        material=chk.get('material', ''), condition=chk.get('condition', ''), thickness_mm=_num(chk.get('thickness_mm')),
        span_json=_j(chk.get('span') or {}), load_kg=float(load_kg or 0), point_kg=0.0,
        checks_json=_j([{k: v for k, v in c.items() if k != 'utilisation_raw'} for c in chk.get('checks') or []]),
        allowable_by_check_json=_j(chk.get('allowable_by_check') or []), governing=chk.get('governing') or '',
        allowable_kg=_num(chk.get('allowable_udl_kg')), allowable_strength_kg=_num(chk.get('allowable_strength_kg')),
        grade=chk.get('grade') or '', gaps_json=_j(gaps),
        knobs_json=_j([e for e in (chk.get('gaps') or {}).get('knobs', [])]), words=chk.get('words') or '',
        is_prior=True, provenance_id=PROV, notes='mech-panel-load-check'), written)
    st = _run(manager, 'mech-panel-option-study', assembly=asm, panel=panel, masses_kg_json=masses_kg_json or '[]',
              capability=capability)
    if not st.get('ok'):
        return dict(ok=False, status=422, knob='panel', error=st.get('error'), load_check=cname)
    ld = _run(manager, 'mech-panel-hybrid-ladder', assembly=asm, panel=panel, capability=capability) \
        if capability else dict(ok=False, error='no capability given: the ladder needs the capability the rails are '
                                                'printed on')
    srev = _rev('options', asm, panel, masses_kg_json, capability,
                [(r['key'], r.get('allowable_kg')) for t in ('tier1', 'tier2') for r in st[t]['ranked']],
                [(s_['step'], s_['allowable_kg']) for s_ in ld.get('steps') or []])
    sname = '%s:options:%s@r%s' % (design_ref, panel, srev)
    refs = []

    def put_option(r, tier, rank):
        key = r['key']
        cost = r.get('cost') or {}
        mv = r.get('material_values') or {}
        rn = '%s:%s' % (sname, key)
        refs.append(rn)
        detail = {k: r.get(k) for k in ('sag_at', 'gaps', 'ribs', 'joist', 'supports', 'span_mm', 'condition',
                                        'beyond_best_printed_kg', 'hours_basis')}
        hb = r.get('hours_basis') or {}
        detail['material_values'] = mv
        _put(manager, 'ShelvingOptionResult', dict(
            name=rn, study_ref=sname, key=key, tier=tier, status=r.get('status', ''), rank=rank,
            material=r.get('material', ''), thickness_mm=_num(r.get('thickness_mm')), change=r.get('change', ''),
            allowable_kg=_num(r.get('allowable_kg')), allowable_strength_kg=_num(r.get('allowable_strength_kg')),
            governing=r.get('governing') or '', governs_next='', panel_mass_g=_num(
                (r.get('panel_mass_g') or 0) + (r.get('joist_mass_g') or 0) if r.get('panel_mass_g') else None),
            printed_mass_g=-1.0, non_printed_mass_g=-1.0, non_printed_count=-1,
            cost=_num(cost.get('cost')) if cost else -1.0, currency=cost.get('currency', '') if cost else '',
            cost_grade=('estimate' if cost.get('is_estimate') else 'priced') if cost else 'gap',
            cost_gap=r.get('cost_gap', '') if not cost else '', printed_hours=_num(r.get('printed_hours')),
            hours_gap=('' if r.get('printed_hours') is not None else (hb.get('missing') or 'not evaluated'))
            if tier == 'printed' else 'not printed',
            missing_json=_j(r.get('missing') or []), detail_json=_j(detail), hours_basis_json=_j(hb),
            is_prior=True, provenance_id=PROV, notes='mech-panel-option-study'), written)

    counts = {}
    for t, tier in (('tier1', 1), ('tier2', 2)):
        for i, r in enumerate(st[t]['ranked'], 1):
            put_option(r, _tier(dict(tier=tier)), i)
        for r in st[t]['not_ranked']:
            put_option(r, _tier(dict(tier=tier)), -1)
        counts[_tier(dict(tier=tier))] = dict(ranked=len(st[t]['ranked']), not_evaluated=len(st[t]['not_ranked']))
    steps = ld.get('steps') or []
    for i, s_ in enumerate(steps):
        rn = '%s:ladder-%d' % (sname, s_['step'])
        refs.append(rn)
        nxt = steps[i + 1]['governing']['element'] if i + 1 < len(steps) else (s_.get('stop') or '')
        cost = s_.get('cost') or {}
        _put(manager, 'ShelvingOptionResult', dict(
            name=rn, study_ref=sname, key='ladder-%d' % s_['step'], tier='hybrid', status='evaluated',
            rank=s_['step'], material=s_['state']['material'], thickness_mm=_num(s_['state']['thickness_mm']),
            change=s_['state']['change'] + ('; rails %s' % s_['state']['rail']), allowable_kg=_num(s_['allowable_kg']),
            allowable_strength_kg=-1.0, governing='%s: %s' % (s_['governing']['element'], s_['governing']['check']),
            governs_next=nxt, panel_mass_g=-1.0, printed_mass_g=_num(s_['printed_mass_g']),
            non_printed_mass_g=_num(s_['non_printed_mass_g']), non_printed_count=s_['non_printed_count'],
            cost=_num(cost.get('printed')), currency=cost.get('currency') or '',
            cost_grade='priced (printed only)' if cost.get('printed') is not None else 'gap',
            cost_gap=cost.get('non_printed_gap') or ('' if cost.get('printed') is not None else cost.get(
                'printed_basis', '')),
            printed_hours=_num(s_.get('printed_hours')), hours_gap=s_.get('printed_hours_gap') or '',
            missing_json=_j(s_.get('not_chained') or []), detail_json=_j(dict(elements=s_['elements'],
                                                                            next_swap=s_.get('next_swap'),
                                                                            hours_basis=s_.get('hours_basis'))),
            hours_basis_json=_j(s_.get('hours_basis') or {}), is_prior=True, provenance_id=PROV,
            notes='mech-panel-hybrid-ladder'), written)
    counts['hybrid'] = dict(steps=len(steps), error='' if ld.get('ok') else ld.get('error'))
    b1 = st.get('best_printed') or {}
    ag = st.get('as_generated') or {}
    _put(manager, 'ShelvingOptionStudy', dict(
        name=sname, design_ref=design_ref, revision=srev, panel=panel, masses_kg_json=masses_kg_json or '[]',
        capability=capability, tiers_json=_j(counts), best_printed=b1.get('key', ''),
        best_printed_kg=_num(b1.get('allowable_kg')), as_generated_kg=_num(ag.get('allowable_kg')),
        rail_study_ref=ld.get('rail_study', '') if ld.get('ok') else '', result_refs_json=_j(refs),
        words=st.get('words', '') + ('; ladder: ' + ld['words'] if ld.get('ok') else '; ladder not run: %s' %
                                     ld.get('error')),
        is_prior=True, provenance_id=PROV, notes='mech-panel-option-study + mech-panel-hybrid-ladder'), written)
    _persist(manager, 'shelving-load-study')
    return dict(ok=True, load_check=cname, study=sname, results=refs, written=written,
                ladder_ok=bool(ld.get('ok')), ladder_error='' if ld.get('ok') else ld.get('error'),
                words='%s: allowable %s kg (%s); %s%s' % (
                    cname, chk.get('allowable_udl_kg'), chk.get('governing'), st.get('words'),
                    ('; ladder printing ' + '; '.join('step %d %s' % (s_['step'], s_['hours_basis']['display']['text'])
                                                      for s_ in steps if (s_.get('hours_basis') or {}).get('display')))
                    if steps else ''))


# ---- stowage --------------------------------------------------------------------------------------------------------

def stowage_record(manager, design_ref='', item_json='', panel='', **_):
    """shelving-stowage-record (module doc). The item box is an input."""
    d, err = _design_row(manager, design_ref)
    if err:
        return err
    try:
        item = json.loads(item_json) if isinstance(item_json, str) else dict(item_json)
    except ValueError as e:
        return dict(ok=False, status=400, knob='item_json', error=str(e))
    p = dict(assembly=_g(d, 'assembly_ref'), item_json=json.dumps(item))
    if panel:
        p['panel'] = panel
    r = _run(manager, 'mech-stowage-count', **p)
    if not r.get('ok'):
        return dict(ok=False, status=422, knob='item_json', error=r.get('error'))
    fl = r.get('floor') or {}
    rev = _rev('stow', _g(d, 'assembly_ref'), item, r.get('count'), r.get('safe_count'), fl.get('allowable_udl_kg'))
    name = '%s:stow:%s@r%s' % (design_ref, _slug(item.get('name', 'item')), rev)
    best = r['packing']['best']
    written = []
    _put(manager, 'ShelvingStowageResult', dict(
        name=name, design_ref=design_ref, revision=rev, item_name=item.get('name', ''),
        item_box_json=_j([item.get('l_mm'), item.get('w_mm'), item.get('h_mm')]),
        item_mass_g=_num(item.get('mass_g')), upright_only=bool(item.get('upright_only')), item_is_input=True,
        count=r['count'], layers=r['layers'], orientation_json=_j(dict(dims=best['dims'], nx=best['nx'], ny=best['ny'],
                                                                      nz=best['nz'])),
        passes_opening=bool(r['packing']['passes_entry']), total_mass_g=_num(r.get('total_mass_g')),
        floor_verdict=fl.get('verdict_at_count') or 'not checked', floor_allowable_kg=_num(fl.get('allowable_udl_kg')),
        safe_count=r['safe_count'] if r.get('safe_count') is not None else -1, gaps_json=_j(r.get('gaps') or []),
        words=r.get('words', ''), is_prior=True, provenance_id=PROV,
        notes='mech-stowage-count; the item figures are inputs (typical figures), not catalogue facts'), written)
    _persist(manager, 'shelving-stowage-record')
    return dict(ok=True, row=name, count=r['count'], safe_count=r.get('safe_count'), written=written, words=r['words'])


# ---- cost -----------------------------------------------------------------------------------------------------------

def cost_record(manager, design_ref='', profile='', currency='', infill_fraction=1.0, waste_fraction=0.0,
                rate_g_per_h_json='', **_):
    """shelving-cost-record (module doc): one ShelvingCostResult per currency the lines are priced in (one row with
    no currency when nothing is priced)."""
    d, err = _design_row(manager, design_ref)
    if err:
        return err
    r = _run(manager, 'mech-bom-cost', assembly=_g(d, 'assembly_ref'), profile=profile, currency=currency,
             infill_fraction=infill_fraction, waste_fraction=waste_fraction, rate_g_per_h_json=rate_g_per_h_json)
    if not r.get('ok'):
        return dict(ok=False, status=422, knob='design_ref', error=r.get('error'))
    unpriced = [dict(variant=x['variant'], count=x['count'], why=x.get('unpriced')) for x in r['lines']
                if x.get('cost') is None]
    pt = r.get('print_time') or {}
    rates = [dict(variant=x['variant'], **{k: v for k, v in (x.get('print_time') or {}).items()})
             for x in r['lines'] if x['route'] == 'print']
    names, written = [], []
    for cur, t in (sorted(r['totals'].items()) or [('', None)]):
        cites = [dict(citation=c['citation'], observed_at=c['observed_at'], price=c['price'], amount=c['amount'],
                      is_estimate=c['is_estimate'], url=c['url']) for c in r['citations'] if c['currency'] == cur]
        rev = _rev('cost', _g(d, 'assembly_ref'), profile, cur, infill_fraction, waste_fraction, rate_g_per_h_json,
                   t, cites, unpriced, pt.get('total_h'))
        name = '%s:cost:%s@r%s' % (design_ref, cur or 'none', rev)
        _put(manager, 'ShelvingCostResult', dict(
            name=name, design_ref=design_ref, revision=rev, currency=cur,
            printed_cost=_num(t['printed_cost']) if t else -1.0, bought_cost=_num(t['bought_cost']) if t else -1.0,
            consumed_total=_num(t['materials_cost']) if t else -1.0,
            purchase_total=_num(t['purchase_cost']) if t else -1.0, grade=r['grade'], unpriced_json=_j(unpriced),
            citations_json=_j(cites), printed_volume_cm3=_num(r.get('printed_volume_cm3')),
            printed_mass_g=_num(r.get('printed_mass_g')), print_hours=_num(pt.get('total_h')),
            rate_basis_json=_j(dict(account=pt, lines=rates)),
            knobs_json=_j(dict(infill_fraction=infill_fraction, waste_fraction=waste_fraction)), words=r['words'],
            is_prior=True, provenance_id=PROV,
            notes='mech-bom-cost; raw materials only (energy, machine time, labour excluded); print hours are a '
                  'separate account'), written)
        names.append(name)
    _persist(manager, 'shelving-cost-record')
    return dict(ok=True, rows=names, grade=r['grade'], written=written, words=r['words'])


# ---- all of it ------------------------------------------------------------------------------------------------------

def evaluate(manager, design='', generator='cubby', parameters_json='', assembly='', profile='', capability='',
             items_json='[]', panel='', masses_kg_json='', rate_g_per_h_json='', **_):
    """shelving-evaluate: design record, cost record, load study and a stowage record per item for one design."""
    dr = design_record(manager, design=design, generator=generator, parameters_json=parameters_json,
                       assembly=assembly, profile=profile)
    if not dr.get('ok'):
        return dr
    name = dr['design']
    out = dict(ok=True, design=name, interiors=dr['interiors'], assembly=dr['assembly'])
    out['cost'] = cost_record(manager, design_ref=name, profile=profile, rate_g_per_h_json=rate_g_per_h_json)
    items = json.loads(items_json) if isinstance(items_json, str) and items_json else (items_json or [])
    stows = [stowage_record(manager, design_ref=name, item_json=json.dumps(it), panel=panel) for it in items]
    out['stowage'] = stows
    masses = masses_kg_json or _j(sorted({round((s_.get('count') or 0) * float(it.get('mass_g') or 0) / 1000.0, 4)
                                          for s_, it in zip(stows, items) if s_.get('ok')}))
    out['load'] = load_study(manager, design_ref=name, panel=panel, masses_kg_json=masses, capability=capability)
    out['rows'] = dict(design=name, interiors=dr['interiors'], cost=out['cost'].get('rows', []),
                       stowage=[s_.get('row') for s_ in stows], load_check=out['load'].get('load_check'),
                       option_study=out['load'].get('study'), option_results=out['load'].get('results', []))
    out['words'] = '%s: %s; cost %s; %s' % (name, dr['words'], out['cost'].get('words', out['cost'].get('error')),
                                            out['load'].get('words', out['load'].get('error')))
    return out
