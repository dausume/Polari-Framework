"""
@module mech.custom.capability_coverage

dma-3 (DATA_MODEL_ALIGNMENT_PLAN §1a, EMBEDDED_PLAN_SET_REVIEW_R1 R-7): one ManufacturingCapability's limits, graded
with the same words as materialsScience.material_coverage:

  valid        every limit used is cited: basis measured / cited, a non-empty source, not a prior
  provisional  every limit used is held, but some are not cited; each is listed by key with why
  invalid      a requested limit has no row; each is listed by key as a named gap (never a 0 or a default)

"Used" = the requested limits when `requested` is given, else every limit row of the capability.

A request is 'group:key', optionally scoped '@material' and/or '#condition' (e.g. 'scale:min_wall@pla#printed-XY').
A row scoped to the requested material / condition is preferred; a row with an empty scope applies to every material
/ condition. A row scoped to a different material does not answer the request.

Reads manager.objectTables only (rows other modules seed are found by class name); writes nothing.
"""
import difflib
import json

from mech.objects.manufacturing._shared import LIMIT_GROUPS, OPERATION_KINDS, TRUSTED_BASES

CAP, LIM = 'ManufacturingCapability', 'ManufacturingLimit'


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def parse_request(text, material='', condition=''):
    """'group:key[@material][#condition]' -> dict; a bare 'key' leaves group open."""
    s = str(text).strip()
    cond = condition
    if '#' in s:
        s, cond = s.split('#', 1)
    mat = material
    if '@' in s:
        s, mat = s.split('@', 1)
    group, key = (s.split(':', 1) if ':' in s else ('', s))
    return dict(request=str(text).strip(), group=group.strip(), key=key.strip(), material=mat.strip(),
                condition=cond.strip())


def _requests(requested, material, condition):
    if requested in (None, '', []):
        return None
    if isinstance(requested, str):
        s = requested.strip()
        try:
            items = json.loads(s) if s.startswith('[') else [x for x in s.split(',')]
        except ValueError:
            items = s.split(',')
    else:
        items = list(requested)
    return [parse_request(x, material, condition) for x in items if str(x).strip()]


def limit_view(row):
    """One limit as a dict. An undetermined limit carries value None: an unknown is not a number."""
    kind = _g(row, 'kind', 'value') or 'value'
    basis = _g(row, 'basis', '') or ''
    out = dict(name=_g(row, 'name'), group=_g(row, 'group'), key=_g(row, 'key'), kind=kind, unit=_g(row, 'unit', ''),
               material_scope=_g(row, 'material_scope', '') or '', condition_scope=_g(row, 'condition_scope', '') or '',
               basis=basis, source=_g(row, 'source', '') or '', is_prior=bool(_g(row, 'is_prior', False)))
    if basis == 'undetermined':
        out['value'] = None
    elif kind == 'range':
        out['value'] = [_g(row, 'low'), _g(row, 'high')]
    elif kind == 'text':
        out['value'] = _g(row, 'text_value', '')
    else:
        out['value'] = _g(row, 'value')
    return out


def uncited_reasons(lim):
    """Why a limit is not cited ([] = cited)."""
    why = []
    if lim['basis'] not in TRUSTED_BASES:
        why.append('basis %s' % (lim['basis'] or 'not stated'))
    if not lim['source']:
        why.append('no source')
    if lim['is_prior']:
        why.append('prior (verify)')
    return why


def _label(lim):
    return '%s:%s' % (lim['group'], lim['key']) + ('@' + lim['material_scope'] if lim['material_scope'] else '') + \
        ('#' + lim['condition_scope'] if lim['condition_scope'] else '')


def _match(limits, req):
    """Best row for one request: exact scope first, then the unscoped row. None = gap."""
    def fits(lim):
        return lim['key'] == req['key'] and (not req['group'] or lim['group'] == req['group'])
    cands = [l for l in limits if fits(l)]

    def ok(scope, want):
        return scope == want or scope == ''
    cands = [l for l in cands if ok(l['material_scope'], req['material']) and ok(l['condition_scope'], req['condition'])]
    if not cands:
        return None
    return sorted(cands, key=lambda l: (l['material_scope'] != req['material'], l['condition_scope'] != req['condition']))[0]


def capability_coverage(manager, capability='', requested='', material='', condition='', **_):
    """AnalysisCall `mech-capability-coverage`: one capability's limits grouped, a grade, the uncited and missing
    limits by key."""
    capability, material, condition = (str(x or '').strip() for x in (capability, material, condition))  # unset = None
    caps = _rows(manager, CAP)
    if not caps:
        return dict(ok=False, status='refused', knob='ManufacturingCapability rows',
                    error='No ManufacturingCapability rows are loaded. mech seeds none: load a module that seeds '
                          'capabilities (e.g. voron, shopprofiles) or add rows.')
    names = [_g(c, 'name') for c in caps]
    cap = next((c for c in caps if _g(c, 'name') == capability), None)
    if cap is None:
        return dict(ok=False, status=404, error='Unknown ManufacturingCapability %r.' % capability,
                    suggestion=difflib.get_close_matches(str(capability), names, n=3, cutoff=0.4))
    limits = [limit_view(r) for r in _rows(manager, LIM) if _g(r, 'capability_ref') == capability]
    grouped = {}
    for lim in limits:
        grouped.setdefault(lim['group'], []).append(lim)
    warnings = []
    if _g(cap, 'operation_kind') not in OPERATION_KINDS:
        warnings.append('operation_kind %r is not one of %s' % (_g(cap, 'operation_kind'), ', '.join(OPERATION_KINDS)))
    for lim in limits:
        if lim['group'] not in LIMIT_GROUPS:
            warnings.append('%s: group %r is not one of %s' % (lim['name'], lim['group'], ', '.join(LIMIT_GROUPS)))

    reqs = _requests(requested, material, condition)
    missing, used = [], []
    if reqs is None:
        used = limits
    else:
        for req in reqs:
            hit = _match(limits, req)
            if hit is None:
                where = ''.join([' for material %s' % req['material'] if req['material'] else '',
                                 ' in condition %s' % req['condition'] if req['condition'] else ''])
                missing.append(dict(request=req['request'], group=req['group'], key=req['key'], material=req['material'],
                                    condition=req['condition'],
                                    message='%s holds no %s limit%s' % (capability, req['group'] + ':' + req['key']
                                                                        if req['group'] else req['key'], where)))
            else:
                used.append(dict(hit, request=req['request']))
    uncited = [dict(key=l['key'], group=l['group'], limit=_label(l), name=l['name'], why='; '.join(uncited_reasons(l)))
               for l in used if uncited_reasons(l)]
    status = 'invalid' if missing else 'provisional' if uncited else 'valid'
    return dict(ok=True, capability=capability, label=_g(cap, 'label', ''), operation_kind=_g(cap, 'operation_kind'),
                process=_g(cap, 'process'), tool_ref=_g(cap, 'tool_ref', ''), status=status, limits=grouped,
                used=used, uncited=uncited, missing=missing, warnings=warnings,
                limit_count=len(limits), requested_count=None if reqs is None else len(reqs))


# ---- tool x material junction limits (2026-11-30, Dustin: the minimum feasible thread "should actually be a
# manufacturing tool and material junction based property not just a material property") ---------------------------
#
# Home: the existing ManufacturingLimit row, which already carries material_scope / condition_scope next to its
# capability_ref, so a (tool or process class) x material value needs no new class. A process CLASS is an ordinary
# ManufacturingCapability row named 'process:<process>' with no tool_ref. Reader order (stated): the specific machine's
# capability x material -> the process class x material -> a named gap. A row with no material_scope is NOT used as a
# material value (no material-only or tool-only fallback for a junction key).
JUNCTION_KEYS = ('min_thread_d_mm',)


def junction_limit(manager, key, material, capability='', process='', condition=''):
    """-> dict(value, unit, basis, source, credibility, resolved_by, capability, reasons) or dict(value=None, gap=...)."""
    from mech.custom.library_rows import _all as _rows_all
    lims = [r for r in _rows_all(manager, 'ManufacturingLimit') if _g(r, 'key') == key]
    tried = []
    for cap, how in ((capability, 'machine x material'), ('process:%s' % process if process else '', 'process class x material')):
        if not cap:
            continue
        tried.append(cap)
        hits = [r for r in lims if _g(r, 'capability_ref') == cap and (_g(r, 'material_scope') or '') == material
                and (_g(r, 'condition_scope') or '') in (condition, '')]
        hits.sort(key=lambda r: (_g(r, 'condition_scope') or '') != condition)
        if hits:
            lim = limit_view(hits[0])
            why = uncited_reasons(lim)
            return dict(value=lim['value'], unit=lim['unit'], basis=lim['basis'], source=lim['source'],
                        credibility='trusted' if not why else 'provisional', reasons=why, resolved_by=how,
                        capability=cap, material=material, condition=_g(hits[0], 'condition_scope') or '')
    return dict(value=None, gap='no %s limit for material %s on %s' % (key, material or '?', ' or '.join(tried) or
                                                                      'any tool'), material=material, capability='',
                resolved_by='none', credibility='invalid')
