"""
@module shelving.custom.shelving_gridfinity

shelving-gridfinity-record (seeded in shelving_gridfinity_seed; Dustin 2026-11-29: shelves are defined reusably "and
within those shelves we would likely embed gridfinity subdividers for the specific parts"): for a recorded
ShelvingDesign, run mech's Gridfinity analyses BY NAME (call_analysis) and keep what they return:

  mech-gridfinity-layout   per shelf space: cells, margins, padding, height units, baseplate tiles and mass
  mech-gridfinity-fill     the bins for the given part kinds, placed on that grid, the mass against the floor, the
                           printed mass / cost / hours of the Gridfinity parts (when parts are given)
  -> one ShelvingGridLayout per space and one ShelvingBinPlacement per bin placed.

mech is referred to by name only (analysis names; MechAssembly / ShelvingDesign rows read by class name); nothing here
imports mech. Rows are keyed as the other shelving rows: '<design>:grid:<space>@r<revision>', revision = sha256[:12]
of the inputs and the result; the same inputs rewrite the same rows, changed inputs add a revision, nothing is
deleted. Rows are made with manager= (or as dicts on a selftest stub tree) and persisted by Polari (schedule_persist).

  gridfinity_record(manager, design_ref, space='' (every space of the design), mode='auto', capability='',
                    parts_json='', profile='dustin', fit_clearance_mm=0, pad='fill', lip='yes', heights_json='',
                    rate_g_per_h_json='')
The part kinds (parts_json) are INPUTS (typical figures), kept as such on the layout row.
"""
import datetime
import hashlib
import json
from types import SimpleNamespace

from polariNoCode.analysis_calls import call_analysis

PROV = 'shelving-gridfinity'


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


def _num(x, default=-1.0):
    try:
        return float(x) if x is not None else default
    except (TypeError, ValueError):
        return default


def _cls(name):
    if name == 'ShelvingGridLayout':
        from shelving.objects.shelving.ShelvingGridLayout import ShelvingGridLayout
        return ShelvingGridLayout
    from shelving.objects.shelving.ShelvingBinPlacement import ShelvingBinPlacement
    return ShelvingBinPlacement


def _put(manager, cls_name, fields, written):
    """Create (manager=) or update (attributes) one row; Polari persists it. Never deletes."""
    row = _find(manager, cls_name, fields['name'])
    if row is None:
        if isinstance(manager, SimpleNamespace):                     # selftest stub tree
            row = dict(fields)
            _tables(manager).setdefault(cls_name, {})[fields['name']] = row
        else:
            row = _cls(cls_name)(manager=manager, **fields)
        written.append('%s:%s (created)' % (cls_name, fields['name']))
        return row
    changed = False
    for k, v in fields.items():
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


def _spaces(manager, design_ref, design_kind):
    rows = [r for r in _all(manager, 'ShelvingInterior') if _g(r, 'design_ref') == design_ref]
    sp = sorted({int(_g(r, 'space', 0) or 0) for r in rows})
    return sp or [0]


def gridfinity_record(manager, design_ref='', space='', mode='auto', capability='', parts_json='', profile='dustin',
                      fit_clearance_mm=0.0, pad='fill', lip='yes', heights_json='', rate_g_per_h_json='', **_):
    """shelving-gridfinity-record (module doc)."""
    d = _find(manager, 'ShelvingDesign', design_ref)
    if d is None:
        return dict(ok=False, status=404, knob='design_ref', error='no ShelvingDesign named %r' % design_ref)
    asm = _g(d, 'assembly_ref')
    spaces = [int(space)] if str(space).strip() not in ('', 'all') else _spaces(manager, design_ref, _g(d, 'kind'))
    try:
        parts = json.loads(parts_json) if isinstance(parts_json, str) and parts_json.strip() else (parts_json or [])
    except ValueError as e:
        return dict(ok=False, status=400, knob='parts_json', error=str(e))
    written, layouts, words = [], [], []
    for sp in spaces:
        lp = dict(assembly=asm, space=sp, mode=mode, capability=capability, fit_clearance_mm=fit_clearance_mm,
                  pad=pad, lip=lip)
        lay = call_analysis(manager, 'mech-gridfinity-layout', lp)
        if not lay.get('ok'):
            return dict(ok=False, status=422, knob='space / mode', error=lay.get('error'), written=written)
        fill = None
        if parts:
            fill = call_analysis(manager, 'mech-gridfinity-fill', dict(
                layout_json=json.dumps(lay, default=str), parts_json=json.dumps(parts), capability=capability,
                profile=profile, heights_json=heights_json, rate_g_per_h_json=rate_g_per_h_json))
            if not fill.get('ok'):
                return dict(ok=False, status=422, knob='parts_json', error=fill.get('error'), written=written)
        bins = (fill or {}).get('bins') or []
        mass = (fill or {}).get('mass') or {}
        flr = (fill or {}).get('floor') or {}
        cost = (fill or {}).get('cost') or {}
        rev = _rev('grid', asm, sp, lp, parts, profile, heights_json, rate_g_per_h_json, lay.get('cells'),
                   lay.get('height_units'), (lay.get('baseplate') or {}).get('mass_g'),
                   [(b['nx'], b['ny'], b['u'], b['dividers'], b['cell'], b['contents']) for b in bins],
                   mass.get('total_g'), flr.get('verdict'), flr.get('allowable_kg'),
                   cost.get('totals'))
        name = '%s:grid:%d@r%s' % (design_ref, sp, rev)
        refs = []
        for k, b in enumerate(bins):
            bn = '%s:bin:%02d' % (name, k)
            refs.append(bn)
            first = b['contents'][0] if b['contents'] else {}
            _put(manager, 'ShelvingBinPlacement', dict(
                name=bn, layout_ref=name, index=k, cells_x=b['nx'], cells_y=b['ny'], height_units=b['u'],
                dividers_json=_j(b['dividers']), cell_json=_j(b['cell']), footprint_cells_json=_j(b['footprint_cells']),
                turned=bool(b.get('turned')), position_mm_json=_j(b.get('position_mm')),
                variant_ref=b.get('variant', ''), pocket_mm_json=_j(b.get('pocket_mm')), contents_json=_j(b['contents']),
                part_kind=first.get('kind', ''), count=int(first.get('count', -1)),
                per_pocket=int(first.get('per_pocket', -1)), bin_mass_g=_num(b.get('bin_mass_g')),
                parts_mass_g=_num(b.get('parts_mass_g')), how=b.get('how', ''), is_prior=True, provenance_id=PROV,
                notes='mech-gridfinity-fill; the part kinds and counts are inputs'), written)
        bp = lay.get('baseplate') or {}
        pr = lay.get('print') or {}
        pt = cost.get('print_time') or {}
        gaps = list(dict.fromkeys(((fill or {}).get('gaps') or lay.get('gaps') or [])))
        w = (fill or {}).get('words') or lay.get('words', '')
        _put(manager, 'ShelvingGridLayout', dict(
            name=name, design_ref=design_ref, revision=rev, space=sp, mode=lay['floor']['mode'],
            floor_json=_j(lay['floor']), cells_x=lay['cells'][0], cells_y=lay['cells'][1],
            margins_json=_j(dict(x=lay['x'], y=lay['y'])), padding_json=_j(bp.get('pad_mm')),
            height_units=lay['height_units'], height_detail_json=_j(lay.get('height_detail')),
            lip=bool(lay.get('lip', True)), capability=capability, print_verdict=pr.get('verdict', ''),
            tiles_json=_j([{k: t.get(k) for k in ('i', 'j', 'nx', 'ny', 'pad', 'variant', 'bbox_mm', 'mass_g',
                                                  'verdict', 'grade')} for t in (pr.get('tiles') or [])]),
            baseplate_json=_j(bp), baseplate_mass_g=_num(bp.get('mass_g')),
            bins_mass_g=_num(mass.get('bins_g')) if fill else -1.0,
            parts_mass_g=_num(mass.get('parts_g')) if fill else -1.0,
            total_mass_g=_num(mass.get('total_g')) if fill else _num(bp.get('mass_g')),
            floor_verdict=flr.get('verdict', 'not checked') if fill else 'not checked (no parts)',
            floor_allowable_kg=_num(flr.get('allowable_kg')), floor_json_check=_j(flr),
            parts_json=_j([dict(p, input=True) for p in parts]), stored_json=_j((fill or {}).get('stored') or {}),
            did_not_fit_json=_j((fill or {}).get('did_not_fit') or []), skipped_json=_j((fill or {}).get('skipped') or []),
            cost_json=_j({k: cost.get(k) for k in ('assembly', 'printed_mass_g', 'totals', 'grade', 'unpriced',
                                                   'citations', 'cost_words', 'hours_words')}),
            print_hours=_num(pt.get('total_h')), fill_assembly_ref=cost.get('assembly', '') or '',
            placement_refs_json=_j(refs), gaps_json=_j(gaps),
            knobs_json=_j(list(dict.fromkeys(((fill or {}).get('knobs') or lay.get('knobs') or [])))), words=w,
            is_prior=True, provenance_id=PROV,
            notes='mech-gridfinity-layout%s (by name); parts are inputs' % (' + mech-gridfinity-fill' if fill else '')),
            written)
        layouts.append(name)
        words.append('space %d: %s' % (sp, w))
    _persist(manager, 'shelving-gridfinity-record')
    return dict(ok=True, design=design_ref, layouts=layouts, written=written, words=' | '.join(words))
