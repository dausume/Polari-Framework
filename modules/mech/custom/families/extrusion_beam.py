"""An extrusion BEAM: lattice profiles (extrusion_lattice) placed one after another along the beam axis (z).

A beam is a sequence of SEGMENTS, each a length and a profile configuration. Every segment uses the same system and
the same N x M grid, so a transition changes element kinds only: a sub-beam (cell) can stop or start (open <-> occupied),
a side can change from t-slot to smooth, a boundary from hollow to wall, a core from tapped to none, and so on.

Transition rules (checked by `analyse`; each failure names the segment or transition):
  segment-valid      every segment's own profile passes extrusion_lattice.check
  same-lattice       same system, nx and ny in every segment
  segment-length     every segment at least 1 mm; beam 1..12000 mm; at most 32 segments
  continuity         at every transition at least one cell is occupied on both sides (a sub-beam runs through it),
                     and the two sections share material area at the interface
  machined-stock     process 'machined-from-stock' only: one profile segment (the stock section) must contain every
                     other segment's material. Machining removes material, it never adds any. A 'printed' beam (printed,
                     cast, or joined from parts) has no such rule.
Segment kinds: {length_mm, profile: <lattice spec>} or {length_mm, machined: {from: <profile segment number>,
remove_cells: [...]}}. A machined segment is exactly its stock section minus whole cells; the faces it exposes are
raw cuts, not designed slots (opening a cell in a lattice profile instead designs new walls and slots there).
Reported, not refused:
  through cells      the cells occupied over the whole length (empty means no single sub-beam runs end to end)
  slot runs          each open slot's runs along the axis. A run that reaches neither beam end takes only drop-in T-nuts.
  end bores          the bores (end taps) available on the two end faces
"""
import copy
import hashlib
import json
import math

import numpy as np

from . import extrusion_lattice as el

VERSION = 'extrusion-beam-1'
FAMILY = 'tslot-extrusion-beam'
PROCESSES = {
    'printed': 'Printed, cast or joined: any transition is allowed if the continuity rules hold.',
    'machined-from-stock': 'Cut from one extruded stock section: every segment must be that section with material removed.',
}
MAX_SEGMENTS = 32


def _j(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def beam_of(profile_spec, length_mm=None, process='printed'):
    spec = copy.deepcopy(profile_spec)
    L = float(length_mm if length_mm is not None else spec.get('length_mm', 1000.0))
    return dict(units='mm', process=process, segments=[dict(length_mm=L, profile=spec)])


def _connected(cells):
    cells = set(cells)
    if not cells:
        return False
    seen, todo = set(), [next(iter(cells))]
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        i, j = map(int, k.split(','))
        for di, dj in el.OUT.values():
            n = '%d,%d' % (i + di, j + dj)
            if n in cells:
                todo.append(n)
    return seen == cells


def _resolve(specs, seg, n, bad):
    """One segment as {spec, tree, feats, bounds, occ, slotted}. A machined segment is its stock section minus whole cells."""
    if 'machined' in seg:
        m = seg['machined'] or {}
        k = m.get('from')
        if not isinstance(k, int) or not 1 <= k <= len(specs) or specs[k - 1] is None or specs[k - 1].get('_machined'):
            bad('machined-from', 'segment %d' % (n + 1), 'A machined segment must name an earlier-listed profile segment as its stock.')
            return None
        stock = specs[k - 1]
        tree, feats, bd = el.profile_tree(stock)
        occ0 = {c for c in el.cell_keys(stock) if stock['cells'][c] != 'open'}
        removed = set(m.get('remove_cells') or [])
        if not removed <= occ0:
            bad('machined-cells', 'segment %d' % (n + 1), 'remove_cells must name occupied cells of the stock section.')
            return None
        occ = occ0 - removed
        if not _connected(occ):
            bad('machined-cells', 'segment %d' % (n + 1), 'The cells left after machining must stay connected.')
            return None
        p = el.SYSTEMS[stock['system']]['pitch_mm']
        x0, y0 = -stock['nx'] * p / 2, -stock['ny'] * p / 2
        boxes = []
        for c in sorted(removed):
            i, j = map(int, c.split(','))
            boxes.append(('box', x0 + i * p - 0.01, x0 + (i + 1) * p + 0.01, y0 + j * p - 0.01, y0 + (j + 1) * p + 0.01))
        tree = el._minus(tree, *boxes)
        keep = lambda f: '%d,%d' % tuple(f['cell']) not in removed if 'cell' in f else \
            all('%d,%d' % (f['junction'][0] + da, f['junction'][1] + db) not in removed for da in (-1, 0) for db in (-1, 0))
        feats = dict(feats, slots=[f for f in feats['slots'] if keep(f)], bores=[f for f in feats['bores'] if keep(f)])
        slotted = {f['id'][5:].replace('-', ','): f['kind'] for f in feats['slots']}
        spec = dict(stock, _machined=dict(from_segment=k, remove_cells=sorted(removed)))
        return dict(spec=spec, tree=tree, feats=feats, bounds=bd, occ=occ, slotted=slotted)
    spec = copy.deepcopy(seg.get('profile') or {})
    try:
        spec = el.complete(spec) if isinstance(spec.get('nx'), int) and isinstance(spec.get('ny'), int) else spec
        sub = el.check(spec)
    except (KeyError, TypeError, ValueError) as exc:
        sub = [dict(rule='spec', element='', message=str(exc))]
    for p in sub:
        bad('segment-valid', 'segment %d %s' % (n + 1, p['element']), p['message'])
    if sub:
        return None
    tree, feats, bd = el.profile_tree(spec)
    occ = {c for c in el.cell_keys(spec) if spec['cells'][c] != 'open'}
    slotted = {k: v for k, v in spec['sides'].items() if el.SIDE_KINDS[v]['slotted']}
    return dict(spec=spec, tree=tree, feats=feats, bounds=bd, occ=occ, slotted=slotted)


def analyse(beam):
    problems = []

    def bad(rule, element, message):
        problems.append(dict(rule=rule, element=element, message=message))
    out = dict(problems=problems, segments=[], transitions=[], slot_runs=[], through_cells=[], end_bores=dict(start=[], end=[]),
               stock_segment=None)
    if not isinstance(beam, dict) or beam.get('units') != 'mm':
        bad('units', '', 'Explicit mm units required.')
        return out
    process = beam.get('process', 'printed')
    if process not in PROCESSES:
        bad('process', '', 'Unknown process %r.' % process)
    segs = beam.get('segments') or []
    if not 1 <= len(segs) <= MAX_SEGMENTS:
        bad('segment-count', '', 'A beam needs 1..%d segments.' % MAX_SEGMENTS)
        return out
    z, specs = 0.0, []
    for n, seg in enumerate(segs):                      # profile segments first, so machined ones can name any of them
        specs.append(None if 'machined' in seg else (el.complete(dict(seg['profile'], length_mm=1.0))
                                                     if isinstance((seg.get('profile') or {}).get('nx'), int)
                                                     and isinstance((seg.get('profile') or {}).get('ny'), int) else seg.get('profile')))
    res = []
    for n, seg in enumerate(segs):
        L = seg.get('length_mm')
        if isinstance(L, bool) or not isinstance(L, (int, float)) or not math.isfinite(L) or L < 1:
            bad('segment-length', 'segment %d' % (n + 1), 'Segment length must be at least 1 mm.')
            L = 1.0
        r = _resolve(specs, seg, n, bad)
        res.append(r)
        out['segments'].append(dict(index=n + 1, start_mm=z, end_mm=z + float(L), length_mm=float(L), valid=r is not None,
                                    kind='machined' if 'machined' in seg else 'profile',
                                    machined=(r or {}).get('spec', {}).get('_machined')))
        z += float(L)
    out['length_mm'] = z
    if not 1 <= z <= 12000:
        bad('segment-length', '', 'Beam length must be 1..12000 mm.')
    if problems:
        return out
    lattice = {(r['spec']['system'], r['spec']['nx'], r['spec']['ny']) for r in res}
    if len(lattice) != 1:
        bad('same-lattice', '', 'Every segment must use the same system and grid (found %s).' % sorted(map(str, lattice)))
        return out
    sysd = el.SYSTEMS[res[0]['spec']['system']]
    step = max(res[0]['spec']['nx'], res[0]['spec']['ny']) * sysd['pitch_mm'] / 400
    b = res[0]['bounds']
    X, Y = np.meshgrid(np.arange(b[0] + step / 2, b[1], step), np.arange(b[2] + step / 2, b[3], step))
    fields = [el.distance(r['tree'], X, Y) for r in res]
    for n in range(len(res) - 1):
        a, c = res[n], res[n + 1]
        shared = sorted(a['occ'] & c['occ'])
        overlap = float(((fields[n] <= 0) & (fields[n + 1] <= 0)).sum()) * step * step
        smaller = min(float((fields[n] <= 0).sum()), float((fields[n + 1] <= 0).sum())) * step * step
        changes = []
        if c['spec'].get('_machined') or a['spec'].get('_machined'):
            ra = set(a['spec'].get('_machined', {}).get('remove_cells', []))
            rc = set(c['spec'].get('_machined', {}).get('remove_cells', []))
            changes += ['machined away: cell %s' % k for k in sorted(rc - ra)] + ['restored: cell %s' % k for k in sorted(ra - rc)]
        sa, sc = a['spec'], c['spec']
        for part in ('cells', 'sides', 'boundaries', 'cores', 'junctions'):
            for k in sorted(set(sa.get(part, {})) | set(sc.get(part, {}))):
                va, vb = sa.get(part, {}).get(k, '-'), sc.get(part, {}).get(k, '-')
                if va != vb:
                    changes.append('%s %s: %s -> %s' % ({'boundaries': 'boundary'}.get(part, part[:-1]), k, va, vb))
        t = dict(index=n + 1, at_mm=out['segments'][n]['end_mm'], continuous_cells=shared, overlap_mm2=round(overlap, 1),
                 overlap_fraction=round(overlap / smaller, 3) if smaller else 0.0, changes=changes, ok=True)
        if not shared:
            bad('continuity', 'transition %d' % (n + 1), 'No cell is occupied on both sides at %.1f mm: the two segments '
                'would not form one beam.' % t['at_mm'])
            t['ok'] = False
        elif overlap <= 0:
            bad('continuity', 'transition %d' % (n + 1), 'The two sections share no material at %.1f mm.' % t['at_mm'])
            t['ok'] = False
        out['transitions'].append(t)
    out['through_cells'] = sorted(set.intersection(*[r['occ'] for r in res]))
    if process == 'machined-from-stock':
        tol = 1.5 * step
        prof = [n for n in range(len(res)) if not res[n]['spec'].get('_machined')]
        stock = next((n for n in prof if all(not ((fields[k] < -tol) & (fields[n] > tol)).any() for k in range(len(res)) if k != n)), None)
        if stock is None:
            bad('machined-stock', '', 'No profile segment contains all the others: machining removes material, it cannot add '
                'any. Use machined segments (stock minus cells) for the cut-down lengths, or process "printed".')
        else:
            out['stock_segment'] = stock + 1
    # slot runs along the axis
    for k in sorted({k for r in res for k in r['slotted']}):
        run = None
        for n, r in enumerate(res):
            kind = r['slotted'].get(k)
            seg = out['segments'][n]
            if kind and run and run['kind'] == kind:
                run['end_mm'] = seg['end_mm']
                continue
            if run:
                out['slot_runs'].append(run)
            run = dict(side=k, kind=kind, start_mm=seg['start_mm'], end_mm=seg['end_mm']) if kind else None
        if run:
            out['slot_runs'].append(run)
    for r in out['slot_runs']:
        s0, s1 = r['start_mm'] <= 1e-9, abs(r['end_mm'] - z) <= 1e-9
        r['ends'] = 'both open' if s0 and s1 else 'start open' if s0 else 'end open' if s1 else 'closed (drop-in T-nuts only)'
    out['end_bores']['start'] = res[0]['feats']['bores']
    out['end_bores']['end'] = res[-1]['feats']['bores']
    out['_resolved'] = res
    return out


def normalize(beam):
    a = analyse(beam)
    if a['problems']:
        raise ValueError('Beam refused: ' + '; '.join('%s: %s' % (p['element'] or p['rule'], p['message']) for p in a['problems']))
    b = copy.deepcopy(beam)
    b.setdefault('process', 'printed')
    for seg in b['segments']:
        seg['length_mm'] = float(seg['length_mm'])
        if 'profile' in seg:
            seg['profile'] = el.complete(dict(seg['profile'], length_mm=seg['length_mm']))
    return b, a


def build(family_id, beam, *, emit_equations=True):
    if family_id != FAMILY:
        raise ValueError('Unknown family ' + str(family_id))
    beam, a = normalize(beam)
    identity = hashlib.sha256(_j(dict(beam=beam, version=VERSION, lattice=el.VERSION)).encode()).hexdigest()
    rows, parts, z0, sections, mass = [], [], 0.0, [], 0.0
    total = a['length_mm']
    for n, seg in enumerate(beam['segments']):
        tree, bd = a['_resolved'][n]['tree'], a['_resolved'][n]['bounds']
        bounds_cm = [[bd[0] / 10 - 0.1, bd[1] / 10 + 0.1], [bd[2] / 10 - 0.1, bd[3] / 10 + 0.1], [-0.1, total / 10 + 0.1]]
        r, ref = el._emit(tree, seg['length_mm'], 'beam-%s-s%02d' % (identity[:16], n + 1), bounds_cm, z0=z0)
        rows += r
        parts.append(ref)
        props = el.section_properties(tree, bd)
        mass += props['area_mm2'] * seg['length_mm'] * props['density_g_cm3'] / 1e6
        sections.append(dict(segment=n + 1, start_mm=z0, length_mm=seg['length_mm'], **{k: props[k] for k in
                             ('area_mm2', 'ixx_mm4', 'iyy_mm4', 'wx_mm3', 'wy_mm3', 'mass_kg_per_m')}))
        z0 += seg['length_mm']
    if len(parts) > 1:
        top = 'beam-%s-solid' % identity[:16]
        rows.append(dict(name=top, family='csg', csg_json=_j(dict(op='union', shapes=parts)), parameters_json='{}',
                         bounds_json=rows[-1]['bounds_json'], provenance_id=VERSION))
    else:
        top = parts[0]
    bundle = dict(rows=dict(MathShapeDefinition=rows), shape_ref=top, shape_units='cm', mm_per_shape_unit=10)
    if emit_equations:
        from ..threads.metric_basic import manager_from_rows
        from mathshapes.custom.shape_equations import shape_equation_rows
        emitted = shape_equation_rows(manager_from_rows({'MathShapeDefinition': rows}), top)
        if not emitted.get('ok'):
            raise ValueError('Existing equation emitter refused: ' + str(emitted)[:400])
        bundle['rows'].update(MatrixDefinition=emitted['matrixRows'], MatrixEquationDefinition=emitted['equationRows'])
        bundle['field_ref'] = emitted['equationRefs']['field']
    return dict(schema='polari.family-math-definition.v1', family_id=FAMILY, category_id='extrusions',
                generator=dict(entrypoint=__name__ + '.build', version=VERSION), parameters=beam, units='mm', identity=identity,
                length_mm=total, mass_kg=round(mass, 4), sections=sections,
                governing=dict(min_ixx_mm4=min(s['ixx_mm4'] for s in sections), min_iyy_mm4=min(s['iyy_mm4'] for s in sections)),
                segments=[{k: v for k, v in x.items()} for x in a['segments']], transitions=a['transitions'], through_cells=a['through_cells'], slot_runs=a['slot_runs'],
                end_bores=a['end_bores'], stock_segment=a['stock_segment'], math_bundle=bundle,
                qualification=dict(native_geometry_equivalence=False, physical_qualification=False, fit_certified=False,
                                   not_a_signed_distance_field=True,
                                   note='Section stiffness is per segment; beam deflection belongs to the materialsScience engines.'))
