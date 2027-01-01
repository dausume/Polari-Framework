"""
@module maker_kits.custom.kit_derive

maker-kit-derive (arc kit-1; Dustin 2026-12-12: "Maker-Kits in themselves should be something we start implementing as
it's own module ... using the various shelving work we have already done"): from one MechAssembly, make the kit that
becomes it.

  1  the lines: mech-manufacturing-report (which variants, how many, print or buy, material, mass) and mech-bom-cost
     (each line's cost, print hours) - the bill of materials, never typed in;
  2  each line's size: the variant's own bbox (dims_json bbox_mm, or L x width x height, or mech's recipe bbox); a
     variant with no size is packed 'unknown-size' and named as a gap (never guessed);
  3  the container: a shelving design (a printed cubby / box: shelving-design-record, or one already recorded) and its
     Gridfinity grid filled with the sized lines (shelving-gridfinity-record): the bins and placements are shelving's
     own rows; a line too big for any bin travels loose in the box;
  4  cost per currency, never converted: the parts (mech-bom-cost), the container (shelving-cost-record) and the grid
     (the layout's own cost); print hours as a separate account;
  -> one MakerKit row ('kit:<slug>', current_ref '<kit>@r<revision>') and one MakerKitLine per variant.

mech and shelving are called by analysis NAME (call_analysis) and their rows read by class name; the only mech import
is the recipe bbox helper. Rows are made with manager= (or as dicts on a selftest stub tree) and persisted by Polari.
"""
import datetime
import hashlib
import json
import re
from types import SimpleNamespace

from polariNoCode.analysis_calls import call_analysis

from maker_kits.custom.kit_handlers import side_drawer_limit_g
from maker_kits.objects.kit._shared import DESTINATIONS, PROV, STATUSES, WOOD, loads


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


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s).lower()).strip('-')[:60] or 'kit'


def _cls(name):
    from maker_kits.maker_kits_basis import KitStorageDesign, KitStoragePlace, MakerKit, MakerKitContainerPart, MakerKitLine
    return {'KitStorageDesign': KitStorageDesign, 'KitStoragePlace': KitStoragePlace, 'MakerKit': MakerKit, 'MakerKitLine': MakerKitLine, 'MakerKitContainerPart': MakerKitContainerPart}[name]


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
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        else:
            setattr(row, k, v)
    written.append('%s:%s (updated)' % (cls_name, fields['name']))
    return row


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _run(manager, name, **p):
    return call_analysis(manager, name, p) or {}


#: bounding boxes of standard parts from the dimensions their catalogue rows hold (pure geometry, no new numbers):
#: family -> (keys needed, box from those keys, words)
STANDARD_BOX = {
    'iso4762': (('L', 'k', 'dk_max'), lambda d: [d['L'] + d['k'], d['dk_max'], d['dk_max']], 'dk x dk x (L + k)'),
    'iso7380-1': (('L', 'k', 'dk'), lambda d: [d['L'] + d['k'], d['dk'], d['dk']], 'dk x dk x (L + k)'),
    'iso10642': (('L', 'dk_theo'), lambda d: [d['L'], d['dk_theo'], d['dk_theo']], 'dk x dk x L (L includes the head)'),
    'iso4026': (('L', 'd'), lambda d: [d['L'], d['d'], d['d']], 'd x d x L'),
    'iso4032': (('e', 'm'), lambda d: [d['e'], d['e'], d['m']], 'e x e x m'),
    'iso4035': (('e', 'm'), lambda d: [d['e'], d['e'], d['m']], 'e x e x m'),
    'iso7089': (('d2_max', 'h_max'), lambda d: [d['d2_max'], d['d2_max'], d['h_max']], 'd2 x d2 x h'),
    'iso7093': (('d2_max', 'h_max'), lambda d: [d['d2_max'], d['d2_max'], d['h_max']], 'd2 x d2 x h'),
    'bearing-ball': (('od', 'w'), lambda d: [d['od'], d['od'], d['w']], 'od x od x w'),
    'rod': (('L', 'd'), lambda d: [d['L'], d['d'], d['d']], 'd x d x L'),
    'lm-bushing': (('L', 'od'), lambda d: [d['L'], d['od'], d['od']], 'od x od x L'),
    'leadscrew-tr8': (('L', 'd'), lambda d: [d['L'], d['d'], d['d']], 'd x d x L'),
}


def size_of(manager, variant):
    """([l, w, h] largest first, basis) of a part variant, or ([], why) - never guessed"""
    v = _find(manager, 'MechPartVariant', variant)
    if v is None:
        return [], 'no MechPartVariant row'
    d = loads(_g(v, 'dims_json'), {}) or {}
    box, basis = None, ''
    if isinstance(d.get('bbox_mm'), list) and len(d['bbox_mm']) == 3:
        box, basis = d['bbox_mm'], 'dims_json bbox_mm'
    elif all(k in d for k in ('L', 'width', 'height')):
        box, basis = [d['L'], d['width'], d['height']], 'dims_json L x width x height'
    elif _g(v, 'family_ref') in STANDARD_BOX and all(
            isinstance(d.get(k), (int, float)) and d[k] > 0 for k in STANDARD_BOX[_g(v, 'family_ref')][0]):
        keys, fn, how = STANDARD_BOX[_g(v, 'family_ref')]
        box, basis = fn(d), 'standard dims (%s): %s' % (_g(v, 'family_ref'), how)
    else:
        from mech.custom.manufacturing_report import recipe_bbox
        bb = recipe_bbox(v)
        if bb is not None:
            box, basis = bb[0], 'recipe bbox: %s' % bb[1]
    try:
        box = sorted((float(x) for x in box), reverse=True) if box else None
    except (TypeError, ValueError):
        box = None
    if not box or min(box) <= 0:
        return [], 'no size held for %s (dims_json %s)' % (variant, sorted(d) or 'empty')
    return [round(x, 3) for x in box], basis


def _label_method(route, material):
    """(made_by, label method or '', why): printed parts carry their label in the same print; plywood / wood parts
    are laser-engraved (Dustin 2026-12-12)"""
    mat = str(material or '').lower()
    if route == 'print':
        return 'print', 'printed-in', 'label text printed into the part in the same print'
    if any(w in mat for w in WOOD):
        return 'plywood' if 'plywood' in mat else 'wood', 'laser-engraved', 'label laser-engraved on the wood'
    return route or 'unknown', '', 'no label method for a %s part of %s' % (route or 'unknown', material or 'unknown')


def _pieces(manager, kit_title, box, layouts, lines, profile):
    """the container pieces with their labels and handling (kit-1c)"""
    out = []
    d = _find(manager, 'ShelvingDesign', box)
    rep = _run(manager, 'mech-manufacturing-report', assembly=_g(d, 'assembly_ref'), profile=profile,
               scenarios='now') if d is not None else {}
    parts = rep.get('parts') or []
    # the label goes on the box's made parts (printed, or wood); bought hardware (screws, nuts) carries none
    routes = sorted({(p.get('route', ''), p.get('material') or '') for p in parts
                     if p.get('route') == 'print' or any(w in str(p.get('material') or '').lower() for w in WOOD)})
    made = [_label_method(r, m_) for r, m_ in routes]
    meths = sorted({x[1] for x in made if x[1]})
    out.append(dict(piece_kind='box', piece_ref=box, made_by=','.join(sorted({x[0] for x in made})) or 'unknown',
                    material=','.join(sorted({m_ for _r, m_ in routes if m_})),
                    label_method=meths[0] if len(meths) == 1 else ('+'.join(meths) if meths else ''),
                    label_text='%s | kit box | %s' % (kit_title, '; '.join('%s %s' % (r, m_) for r, m_ in routes)),
                    lip='', why=[x[2] for x in made if not x[1]]))
    for ln in layouts:
        lay = _find(manager, 'ShelvingGridLayout', ln)
        mb, meth, why = _label_method('print', 'pla')
        out.append(dict(piece_kind='baseplate', piece_ref=ln, made_by=mb, material='pla', label_method=meth,
                        label_text='%s | Gridfinity baseplate %sx%s' % (kit_title, _g(lay, 'cells_x'),
                                                                         _g(lay, 'cells_y')), lip='', why=[],
                        bins=list(loads(_g(lay, 'placement_refs_json'), []) or [])))
        for ref in loads(_g(lay, 'placement_refs_json'), []) or []:
            pl = _find(manager, 'ShelvingBinPlacement', ref)
            held = ', '.join('%s x%s' % (c.get('kind'), c.get('count')) for c in loads(_g(pl, 'contents_json'), []) or [])
            out.append(dict(piece_kind='bin', piece_ref=ref, made_by='print', material='pla', label_method='printed-in',
                            label_text='%s | %s | printed pla' % (kit_title, held),
                            lip='Gridfinity stacking lip' if _g(lay, 'lip') else '', why=[]))
    return out


def _clear_box(manager, design):
    """the box's clear interior [l, w, h] largest first (shelving ShelvingInterior.clear_box_json), or None"""
    for r in _all(manager, 'ShelvingInterior'):
        if _g(r, 'design_ref') != design:
            continue
        cb = loads(_g(r, 'clear_box_json'), {}) or {}
        dims = cb.get('size') or cb.get('size_mm') or [cb.get(k) for k in ('x', 'y', 'z') if cb.get(k) is not None]
        try:
            dims = sorted((float(v) for v in dims), reverse=True)
        except (TypeError, ValueError):
            continue
        if len(dims) == 3 and min(dims) > 0:
            return dims
    return None


def derive(manager, title='', assembly='', container_design='', container_generator='cubby',
           container_params_json='', destination='maker', parent_kit='', capability='', profile='',
           currency='', write='yes', **_):
    """maker-kit-derive (module doc)."""
    # a solution passes '' for inputs it was not given: restore the defaults
    container_generator = container_generator or 'cubby'
    destination = destination or 'maker'
    profile = str(profile or '').strip()    # blank: no profile - mech judges no one's access (a code default is never a person)
    write = write or 'yes'
    assembly = str(assembly or '').strip()
    if destination not in DESTINATIONS:
        return dict(ok=False, status=400, knob='destination', error='destination must be one of %s' % (DESTINATIONS,))
    if not assembly or _find(manager, 'MechAssembly', assembly) is None:
        return dict(ok=False, status=404, knob='assembly', error='no MechAssembly named %r' % assembly)
    if parent_kit and _find(manager, 'MakerKit', parent_kit) is None:
        return dict(ok=False, status=404, knob='parent_kit', error='no MakerKit named %r' % parent_kit)
    name = 'kit:%s' % _slug(title or assembly)
    gaps = []

    # 1 the lines (bill of materials)
    rep = _run(manager, 'mech-manufacturing-report', assembly=assembly, profile=profile, scenarios='now')
    if not rep.get('ok'):
        return dict(ok=False, status=422, knob='assembly', error='mech-manufacturing-report: %s' % rep.get('error'))
    bom = _run(manager, 'mech-bom-cost', assembly=assembly, profile=profile, currency=currency, capability=capability)
    bl = {x['variant']: x for x in (bom.get('lines') or [])} if bom.get('ok') else {}
    if not bom.get('ok'):
        gaps.append('parts not costed: mech-bom-cost %s' % bom.get('error'))
    lines = []
    for p in rep.get('parts') or []:
        size, basis = size_of(manager, p['variant'])
        b = bl.get(p['variant']) or {}
        lines.append(dict(variant=p['variant'], count=int(p['count']), role=p.get('role', ''), route=p.get('route', ''),
                          material=p.get('material') or '', mass_each_g=p.get('mass_each_g'), size=size,
                          size_basis=basis, cost=b.get('cost'), currency=b.get('currency', ''),
                          unpriced=b.get('unpriced', ''), print_hours=(b.get('print_time') or {}).get('hours')))
        if not size:
            gaps.append('%s x %d: %s, so it is not placed in a bin' % (p['variant'], int(p['count']), basis))
    if not lines:
        return dict(ok=False, status=422, knob='assembly', error='%s has no parts in its manufacturing report' % assembly)

    # 2 the container (a shelving design) and its Gridfinity grid
    if container_design:
        if _find(manager, 'ShelvingDesign', container_design) is None:
            return dict(ok=False, status=404, knob='container_design', error='no ShelvingDesign named %r'
                        % container_design)
        box = container_design
    else:
        rec = _run(manager, 'shelving-design-record', design='kit-box-%s' % _slug(title or assembly),
                   generator=container_generator, parameters_json=container_params_json or '{}', profile=profile)
        if not rec.get('ok'):
            return dict(ok=False, status=422, knob='container_generator / container_params_json',
                        error='shelving-design-record: %s' % rec.get('error'))
        box = rec['design']
    sized = [dict(name=x['variant'], l_mm=x['size'][0], w_mm=x['size'][1], h_mm=x['size'][2], count=x['count'],
                  mass_g=x['mass_each_g'] if x['mass_each_g'] is not None else 0.0) for x in lines if x['size']]
    layouts, bins_of, loose, grid_cost, grid_hours = [], {}, set(), {}, None
    if sized:
        gr = _run(manager, 'shelving-gridfinity-record', design_ref=box, space='0', capability=capability,
                  parts_json=_j(sized), profile=profile)
        if not gr.get('ok'):
            return dict(ok=False, status=422, knob='container', error='shelving-gridfinity-record: %s' % gr.get('error'))
        layouts = list(gr.get('layouts') or [])
        for ln in layouts:
            lay = _find(manager, 'ShelvingGridLayout', ln)
            for ref in loads(_g(lay, 'placement_refs_json'), []) or []:
                pl = _find(manager, 'ShelvingBinPlacement', ref)
                for c in loads(_g(pl, 'contents_json'), []) or []:
                    bins_of.setdefault(c.get('kind'), []).append(ref)
            for d in (loads(_g(lay, 'did_not_fit_json'), []) or []) + (loads(_g(lay, 'skipped_json'), []) or []):
                loose.add(d.get('name'))
            grid_cost = loads(_g(lay, 'cost_json'), {}) or {}
            h = _g(lay, 'print_hours')
            grid_hours = h if h is not None and h >= 0 else None
            gaps += [x for x in loads(_g(lay, 'gaps_json'), []) or []][:3]
    clear = _clear_box(manager, box)
    if clear is None:
        gaps.append('%s holds no clear interior size, so loose parts are not checked against the box' % box)
    for x in lines:
        if not x['size']:
            x['packing'] = 'unknown-size'
        elif x['variant'] in bins_of:
            x['packing'] = 'bin'
        else:
            x['packing'] = 'loose'           # too big for any bin (or not placed): travels loose in the box
            if clear is not None and any(a > b + 1e-9 for a, b in zip(x['size'], clear)):
                x['fits_box'] = False
                gaps.append('%s (%s mm) does not fit in %s (clear %s mm): it needs a bigger box or ships beside it'
                            % (x['variant'], 'x'.join('%g' % v for v in x['size']), box,
                               'x'.join('%g' % v for v in clear)))
        x['bins'] = sorted(set(bins_of.get(x['variant'], [])))

    # 2b access per bin and per line (D-kit-9): a bin whose loaded mass (bin + contents) is within the lightest stated
    # payload of an open robot arm can sit in a side drawer; heavier bins and loose (bulky) parts are top-lift
    limit_g, limit_by = side_drawer_limit_g()
    no_mass = {x['variant'] for x in lines if x['mass_each_g'] is None}
    bin_access = {}
    for ln in layouts:
        lay = _find(manager, 'ShelvingGridLayout', ln)
        for ref in loads(_g(lay, 'placement_refs_json'), []) or []:
            pl = _find(manager, 'ShelvingBinPlacement', ref)
            kinds = {c.get('kind') for c in loads(_g(pl, 'contents_json'), []) or []}
            bm, pm = _g(pl, 'bin_mass_g', -1.0), _g(pl, 'parts_mass_g', -1.0)
            if limit_g is None or bm is None or pm is None or bm < 0 or pm < 0 or kinds & no_mass:
                bin_access[ref] = ('unknown', 'loaded mass not known (bin %s g, parts %s g%s)' % (
                    bm, pm, ', a part has no mass held' if kinds & no_mass else ''))
            else:
                load = bm + pm
                mode = 'side-drawer' if load <= limit_g + 1e-9 else 'top-lift'
                bin_access[ref] = (mode, '%.1f g loaded %s %g g (%s rated payload)' % (
                    load, '<=' if mode == 'side-drawer' else '>', limit_g, limit_by))
    for x in lines:
        if x['packing'] == 'bin':
            modes = {bin_access.get(r, ('unknown', ''))[0] for r in x['bins']}
            x['access'] = 'top-lift' if 'top-lift' in modes else ('unknown' if 'unknown' in modes else 'side-drawer')
            x['access_basis'] = '; '.join('%s: %s' % (r, bin_access.get(r, ('unknown', 'no placement'))[1])
                                          for r in x['bins'])
        elif x['packing'] == 'loose':
            x['access'] = 'top-lift'
            x['access_basis'] = 'too big for any bin: bulky, lifted from the top tray'
        else:
            x['access'] = 'unknown'
            x['access_basis'] = 'no size held'

    # 3 cost per currency (never converted) and print hours (separate account)
    cr = _run(manager, 'shelving-cost-record', design_ref=box, profile=profile, currency=currency)
    box_cost, box_hours = {}, None
    for rn in cr.get('rows') or []:
        r = _find(manager, 'ShelvingCostResult', rn)
        if r is not None and _g(r, 'currency'):
            box_cost[_g(r, 'currency')] = _g(r, 'consumed_total')
        if r is not None and (_g(r, 'print_hours') or -1) >= 0:
            box_hours = _g(r, 'print_hours')
    unpriced = [x['variant'] for x in lines if x['cost'] is None]
    cost = {'parts': {c: round(t.get('materials_cost', 0.0), 2) for c, t in (bom.get('totals') or {}).items()},
            'container': box_cost, 'grid': grid_cost.get('totals', grid_cost),
            'unpriced_lines': unpriced, 'complete': not unpriced,
            'excluded': 'raw materials only: energy, machine time, labour, shipping and tax are not included'}
    if unpriced:
        gaps.append('%d line(s) unpriced, so the parts cost is a lower bound' % len(unpriced))
    hours = {'parts': (bom.get('print_time') or {}).get('total_h'), 'container': box_hours, 'grid': grid_hours}

    rev = _rev(assembly, box, layouts, [(x['variant'], x['count'], x['size'], x['packing'], x['access'])
                                        for x in lines])
    cur = '%s@r%s' % (name, rev)
    n_bin = sum(1 for x in lines if x['packing'] == 'bin')
    n_loose = sum(1 for x in lines if x['packing'] == 'loose')
    n_unk = sum(1 for x in lines if x['packing'] == 'unknown-size')
    words = ('%s: %d line(s), %d piece(s) to make %s; %d line(s) in Gridfinity bins in %s, %d loose in the box, %d '
             'with no size held. Parts %s; container %s. Print hours: parts %s, container %s, grid %s.' % (
                 name, len(lines), sum(x['count'] for x in lines), assembly, n_bin, box, n_loose, n_unk,
                 cost['parts'] or 'not priced', box_cost or 'not priced', hours['parts'], box_hours, grid_hours))
    words += ' Access (D-kit-9): %d side-drawer, %d top-lift, %d unknown line(s); side-drawer limit %s g (%s).' % (
        sum(1 for x in lines if x['access'] == 'side-drawer'), sum(1 for x in lines if x['access'] == 'top-lift'),
        sum(1 for x in lines if x['access'] == 'unknown'), limit_g, limit_by)
    gaps.append('loose parts are checked one by one against the box; packing them all together with the grid is '
                'not checked')
    pieces = _pieces(manager, title or assembly, box, layouts, lines, profile)
    for pc in pieces:
        pc['gaps'] = list(pc.pop('why'))
        if not pc['label_method']:
            pc['gaps'].append('no label method: only printed-in (printed parts) and laser-engraved (plywood / wood) '
                              'are defined')
        if pc['piece_kind'] == 'bin':
            pc['access_mode'] = bin_access.get(pc['piece_ref'], ('unknown', ''))[0]
            pc['grip_options'] = ['grip-pinch-block', 'grip-fiducial-face']      # lifted out of its drawer or tray
        elif pc['piece_kind'] == 'baseplate':
            mine = [bin_access.get(r, ('unknown', ''))[0] for r in pc.pop('bins', [])]
            pc['access_mode'] = 'top-lift' if 'top-lift' in mine else ('unknown' if 'unknown' in mine or not mine
                                                                       else 'side-drawer')
            pc['grip_options'] = (['grip-hook-slot'] if pc['access_mode'] == 'side-drawer' else ['grip-bail']) + [
                'grip-fiducial-face']
        else:
            pc['access_mode'] = 'top-lift'
            pc['grip_options'] = ['grip-bail', 'grip-fiducial-face']
        pc['gaps'] += ['grip options chosen (%s) but no grip geometry generated yet (human and robot)'
                       % ', '.join(pc['grip_options'])]
        if not pc['lip']:
            pc['gaps'].append('no lid or lip designed to keep the parts in while it is carried')
        pc['handling_status'] = 'grip options chosen, geometry missing'
    if pieces:
        gaps.append('handling: %d container pieces have grip options chosen by access mode (D-kit-9) but no grip '
                    'geometry yet; %d have no lid or lip (kit-1d)' % (len(pieces), sum(1 for pc in pieces
                                                                                       if not pc['lip'])))
        gaps.append('drawers and the top tray are not generated yet: bins carry an access mode but still sit in one '
                    'grid; drawer slide rating and drawer pull force (robot target 3 N, no arm states one) not checked')
    out = dict(ok=True, kit=name, current_ref=cur, container_design=box, layouts=layouts, lines=lines, pieces=pieces,
               cost=cost,
               print_hours=hours, gaps=list(dict.fromkeys(gaps)), words=words, written=[])
    if str(write).lower() not in ('yes', 'true', '1'):
        return out
    written = out['written']
    old = _find(manager, 'MakerKit', name)
    status = _g(old, 'status') if old is not None and _g(old, 'status') in STATUSES else 'planned'
    _put(manager, 'MakerKit', dict(
        name=name, title=title or assembly, assembly_ref=assembly, parent_kit_ref=parent_kit or '',
        destination=destination, status=status, revision=rev, current_ref=cur, container_design_ref=box,
        layout_refs_json=_j(layouts), line_count=len(lines), bin_lines=n_bin, loose_lines=n_loose,
        unknown_size_lines=n_unk, part_count=sum(x['count'] for x in lines), cost_json=_j(cost),
        print_hours_json=_j(hours), gaps_json=_j(out['gaps']), words=words,
        derived_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), is_prior=False,
        provenance_id=PROV, notes='maker-kit-derive'), written)
    for x in lines:
        _put(manager, 'MakerKitLine', dict(
            name='%s|%s' % (cur, x['variant']), kit_ref=cur, variant_ref=x['variant'], count=x['count'],
            role=x['role'], route=x['route'], material=x['material'],
            mass_each_g=float(x['mass_each_g']) if x['mass_each_g'] is not None else -1.0,
            size_mm_json=_j(x['size']), size_basis=x['size_basis'], packing=x['packing'], access=x['access'],
            access_basis=x['access_basis'],
            bin_refs_json=_j(x['bins']), cost=float(x['cost']) if x['cost'] is not None else -1.0,
            cost_stated=x['cost'] is not None, currency=x['currency'], unpriced=x['unpriced'] or '',
            print_hours=float(x['print_hours']) if x['print_hours'] is not None else -1.0, is_prior=False,
            provenance_id=PROV, notes='derived from the bill of materials'), written)
    for k, pc in enumerate(out['pieces']):
        _put(manager, 'MakerKitContainerPart', dict(
            name='%s|%s-%02d' % (cur, pc['piece_kind'], k), kit_ref=cur, piece_kind=pc['piece_kind'],
            piece_ref=pc['piece_ref'], made_by=pc['made_by'], material=pc['material'],
            label_method=pc['label_method'], label_text=pc['label_text'], human_grip='', robot_grip='',
            lid_or_lip=pc['lip'], access_mode=pc['access_mode'], grip_options_json=_j(pc['grip_options']),
            handling_status=pc['handling_status'], gaps_json=_j(pc['gaps']), is_prior=False,
            provenance_id=PROV, notes='kit-1c labels by process; kit-1e access mode and grip options'),
            written)
    _persist(manager, 'maker-kit-derive')
    return out


def set_status(manager, kit='', status='', **_):
    """maker-kit-set-status: move a kit along planned -> kitted -> shipped -> ingested -> assembled."""
    r = _find(manager, 'MakerKit', kit)
    if r is None:
        return dict(ok=False, status=404, knob='kit', error='no MakerKit named %r' % kit)
    if status not in STATUSES:
        return dict(ok=False, status=400, knob='status', error='status must be one of %s' % (STATUSES,))
    _put(manager, 'MakerKit', dict(name=kit, status=status), [])
    _persist(manager, 'maker-kit-set-status')
    return dict(ok=True, kit=kit, status=status)
