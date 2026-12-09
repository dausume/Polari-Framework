"""
@module materialsScience.solenoid_detail_rows

mpe-18 detail: attach the DETAILED geometry of a design to the SolenoidStudyPart rows of a run, so the run's scenes
draw real parts instead of r-z envelopes (Dustin 2026-12-07: "the parts seem too abstract to be useful", "a wire
needs to actually look like a wire not just a block in the 3d picture").

  2-D  display:section-polygon   the geometry bundle's true section (solenoid_geometry_bundle.sections): every wire
                                  turn a circle, printed grooves as notches; rings made LOCAL to the row's section
                                  position (the renderer draws rings about the object's position)
  3-D  display:glb-part           Codex's Blender assets (assets.json, schema polari.solenoid-render-assets.v1):
                                  preferred LOD 'full' (the winding = the wire swept along every turn), 'envelope'
                                  kept as a LOD; assetOrigin / assetScale per the render contract
  rows RenderPartAsset            one per asset file (asset_ref = path#sha256, the existing convention)

Fail-closed, per part: the bundle part must have the row's partRef AND the same r-z rect (1 nm) as the solved study,
else that part keeps its envelope and the reason is reported. Asset files are re-hashed against the manifest. A
manifest built from a different bundle than the one attached is attached but LABELLED (assetsFromBundleSha256).
The analysis is idempotent; a re-import of the study resets the rows to envelopes (write_part_rows).
"""
import hashlib
import json
import os

ROUND_M = 1e-7          # 0.1 um: section ring coordinates (wires are >= 0.2 mm)
#: parts that ENCLOSE the rest stay envelopes in 3-D: the full GLBs are uncut (no cutaway), so an opaque housing GLB
#: hides the spool and the wire (seen live 2026-12-07); the envelope carries the display quarter-cutaway. Their GLBs
#: are still registered (RenderPartAsset) for when the GLB renderer clips.
ENCLOSING_3D = ('housing', 'top-plate', 'bottom-plate')


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _g(r, k, default=None):
    return r.get(k, default) if isinstance(r, dict) else getattr(r, k, default)


def _local_rings(rings, cx, cy):
    q = lambda v: round(v / ROUND_M) * ROUND_M
    return [[[q(x - cx), q(z - cy)] for x, z in ring] for ring in rings]


def _decimate_circle(ring, keep=12):
    step = max(1, len(ring) // keep)
    return ring[::step]


def attach_detail(manager, run, bundle_path, assets_dir='', asset_url_base='/solenoid-assets'):
    """-> {'ok', 'attached2d', 'attached3d', 'skipped': {partId: reason}, 'assets', 'labels'}"""
    from materialsScience.solenoid_study_part import SolenoidStudyPart
    from materialsScience.solenoid_study_rows import _upsert, SCENE_3D_SCALE, SEED_BINDINGS
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    # the bindings must carry display.shapeRefField (the core seeder only creates missing rows)
    for bd in SEED_BINDINGS:
        _upsert(manager, SimSpaceBindingDefinition, bd)
    b = json.load(open(bundle_path))
    if not str(b.get('schema', '')).startswith('polari.solenoid-geometry.'):
        return {'ok': False, 'error': 'not a geometry bundle: %s' % b.get('schema')}
    bsha = _sha(bundle_path)
    bparts = {p['partRef']: p for p in b['parts']}
    sec = (b.get('sections') or {}).get('parts') or {}
    rows = [r for r in manager.objectTables.get('SolenoidStudyPart', {}).values()
            if _g(r, 'simulation_run_ref') == run]
    if not rows:
        return {'ok': False, 'error': 'run %s has no SolenoidStudyPart rows (import the study first)' % run}
    man, msha, assets_by_ref = None, '', {}
    if assets_dir:
        mp = os.path.join(assets_dir, 'assets.json')
        if os.path.exists(mp):
            man = json.load(open(mp))
            msha = _sha(mp)
            for a in man.get('assets', []):
                assets_by_ref.setdefault(a['partRef'], []).append(a)
    labels, skipped, n2, n3, n_assets = [], {}, 0, 0, 0
    stale = bool(man) and man.get('bundleSha256') != bsha
    if stale:
        labels.append('3-D assets were built from bundle %s, the attached section from %s (rebuild pending): '
                      'part rects verified equal; wire path may differ by the v2 crossover fix'
                      % (man.get('bundleSha256', '')[:12], bsha[:12]))
    for r in rows:
        pid, pref = _g(r, 'part_id'), _g(r, 'part_ref')
        bp = bparts.get(pref)
        if bp is None:
            skipped[pid] = 'no bundle part with partRef %s' % pref
            continue
        rc = bp.get('rect') or {}
        diff = max(abs(rc.get(k, 1e9) - _g(r, k + '_m', -1e9)) for k in ('r0', 'r1', 'z0', 'z1'))
        if diff > 1e-9:
            skipped[pid] = 'bundle rect differs from the solved rect by %.3g m: not the same geometry' % diff
            continue
        ud = json.loads(_g(r, 'display_json') or '{}')
        upd = {'name': _g(r, 'name')}
        s = sec.get(bp['id'])
        if s:
            rings = s['rings']
            if s.get('kind') == 'wire-turns':
                rings = [_decimate_circle(x) for x in rings]
            ud['sectionPolygons'] = _local_rings(rings, _g(r, 'section_x_m'), _g(r, 'section_y_m'))
            ud['sectionKind'] = s.get('kind')
            ud['sectionPlane'] = b['sections']['plane']
            if s.get('kind') == 'wire-turns':
                ud['wireTurns'] = s['turns']
                ud['copperRadius_m'] = s['copperRadius_m']
                ud['enamelOuterRadius_m'] = s['enamelOuterRadius_m']
            upd['shape_ref_2d'] = 'display:section-polygon'
            n2 += 1
        assets = assets_by_ref.get(pref) or []
        ok_assets = []
        for a in assets:
            path = a['path']
            if not os.path.exists(path) or _sha(path) != a['sha256']:
                skipped[pid + ':' + a['lod']] = 'asset missing or sha256 mismatch: %s' % path
                continue
            url = '%s/%s/%s' % (asset_url_base.rstrip('/'), man['design'], os.path.basename(path))
            ok_assets.append(dict(a, url=url))
            _upsert(manager, _render_asset_cls(), {
                'name': '%s:%s:%s' % (man['design'], a['lod'], pref), 'model_ref': man['design'],
                'source_sha256': man.get('bundleSha256', ''), 'part_ref': pref, 'level_ref': a['lod'],
                'asset_ref': '%s#sha256=%s' % (path, a['sha256']), 'triangles': int(a.get('triangles') or 0),
                'geometry_bytes': int(a.get('bytes') or 0), 'download_bytes': int(a.get('bytes') or 0),
                'material_ref': '', 'transform_group': pref, 'visibility_group': '', 'grouping_certified': False,
                'physical_geometry_usable': False})
            n_assets += 1
        full = next((a for a in ok_assets if a['lod'] == 'full'), None)
        if full and pid in ENCLOSING_3D:
            ud['assetHeldBack'] = 'enclosing part kept as the cut-away envelope in 3-D (the GLB is uncut)'
            upd['shape_ref_3d'] = ''
        elif full:
            ud.update({'assetUrl': full['url'], 'nodeName': full['nodeName'], 'preferredLod': 'full',
                       'assetLods': [{'lod': a['lod'], 'assetUrl': a['url'], 'nodeName': a['nodeName']}
                                     for a in ok_assets],
                       'assetOrigin': full['assetOrigin'], 'assetScale': SCENE_3D_SCALE,
                       'assetTriangles': full.get('triangles'), 'assetBlender': man.get('blenderVersion')})
            if stale:
                ud['assetNote'] = labels[0]
            upd['shape_ref_3d'] = 'display:glb-part'
            n3 += 1
        upd['display_json'] = json.dumps(ud)
        upd['detail_ref'] = '%s#sha256=%s' % (bundle_path, bsha) + (
            ' | %s#sha256=%s' % (os.path.join(assets_dir, 'assets.json'), msha) if man else '')
        _upsert(manager, SolenoidStudyPart, upd)
    return {'ok': n2 + n3 > 0, 'run': run, 'attached2d': n2, 'attached3d': n3, 'renderAssets': n_assets,
            'skipped': skipped, 'labels': labels, 'bundleSha256': bsha,
            'assetsFromBundleSha256': (man or {}).get('bundleSha256')}


def _render_asset_cls():
    try:
        from mech.objects.visualization.RenderPartAsset import RenderPartAsset
        return RenderPartAsset
    except ImportError:                       # selftests without the mech module on the path
        class RenderPartAsset:                # noqa: D401 - a stand-in carrying the same name
            pass
        return RenderPartAsset


ATTACH = 'msci-solenoid-attach-detail'


def attach_detail_analysis(manager, run='', bundle_path='', assets_dir='', asset_url_base=''):
    """AnalysisDefinition msci-solenoid-attach-detail: draw a run's parts from the design's geometry bundle (2-D true
    section: wires as circles) and its Blender assets (3-D: the wire swept along every turn)."""
    run, bundle_path = (run or '').strip(), (bundle_path or '').strip()
    if not run or not bundle_path:
        return {'ok': False, 'error': 'run and bundle_path are required'}
    if not os.path.exists(bundle_path):
        return {'ok': False, 'error': 'no bundle at %s' % bundle_path}
    return attach_detail(manager, run, bundle_path, (assets_dir or '').strip(),
                         (asset_url_base or '').strip() or '/solenoid-assets')
