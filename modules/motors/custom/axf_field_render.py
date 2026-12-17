"""Motor field views, renderer side (arc mfv, mfv-8): a written field result -> a Blender scene -> per-layer glb files
for Polari (three.js) + still renders.

Dustin 2026-12-13: render the motors fully via Blender, export glTF renderable in Polari, isolate electric and magnetic
fields (magnitudes and the vector components composing them), thermal and force views; "render like most multiphysics
engines do, and we want it to work well". Blender runs as a code engine (resources.tool_lookup 'blender').

What is drawn (a CUTAWAY at the solved section):
- the field SHEET: the unrolled 2-D section wrapped back onto the cylinder r = r_mean, where it was solved. Each field
  layer is a node of that sheet with its own embedded TEXTURE, rasterised from the solved cells (Dustin 2026-12-13:
  store glTF with textures applied; three.js renders it with no frontend conversion). All layers, parts, flux lines
  and arrows are nodes of ONE glb per field result; a viewer toggles nodes and may drop textures under load.
- the parts: every solved region (back discs, teeth, rotor segments) and the coil sides, from r_inner to r_mean only,
  so the sheet is the visible cut face. End turns and the radial variation are not drawn: they were not solved.
- flux lines: contours of A_z (equal flux between neighbouring lines), as glTF line primitives.
- vectors: B arrows on a regular sample, length by |B|, in their own glb.
Every layer carries extras: field, component, unit, range, colour map, the wrap label and the source manifest.

Layers come only from fields the result holds; a field the solve did not produce (temperature, force density) is not
faked: those layers appear when their engines write them (mfv-3/4).
"""
import json
import math
import os
import subprocess

BPY_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blender', 'axf_field_scene_bpy.py')

#: layer id -> (array, component, colour map, scale kind, description)
#:   scale: 'mag' 0..max, 'div' symmetric about 0, 'log' log10 range, 'cat' categorical regions
LAYERS = (
    ('B_mag', 'B_mag_T', None, 'viridis', 'mag', '|B| flux density magnitude'),
    ('B_axial', 'B_T', 1, 'RdBu_r', 'div', 'B axial component (along the shaft)'),
    ('B_circ', 'B_T', 0, 'RdBu_r', 'div', 'B circumferential component (around the ring)'),
    ('H_mag', 'H_mag_A_m', None, 'magma', 'log', '|H| field strength (log scale)'),
    ('mu_r', 'mu_r', None, 'cividis', 'log', 'relative permeability (log): low where steel saturates'),
    ('J_z', 'J_z_A_m2', None, 'PuOr_r', 'div', 'coil current density (out of / into the section)'),
    ('regions', 'region_id', None, 'tab20', 'cat', 'solved regions (parts)'),
    # electric (mfv-10): inside the phase-A winding only, the rest painted neutral grey
    ('V_wind', 'V_wind_V', None, 'plasma', 'mag', 'winding potential at turn-on (MODEL: order assumed)'),
    ('E_wire', 'E_wire_z_V_m', None, 'PuOr_r', 'div', 'electric field along the wire (drives the current)'),
    ('p_cu', 'p_cu_W_m3', None, 'inferno', 'mag', 'copper loss density (I^2 R, smeared over the window)'),
)
#: layers defined only inside the winding: colour range from winding cells, everything else neutral
WINDING_ONLY = ('V_wind_V', 'E_wire_z_V_m', 'p_cu_W_m3')
NEUTRAL = (0.86, 0.86, 0.86)
ELECTRIC_LAYERS = ('V_wind', 'E_wire', 'p_cu')

PART_COLOURS = {'stator': (0.55, 0.57, 0.62), 'rotor': (0.78, 0.60, 0.30), 'coil': (0.80, 0.45, 0.20),
                'air': (0.9, 0.9, 0.9)}


def _colour(values, cmap, kind, vmin=None, vmax=None):
    import numpy as np
    from matplotlib import colormaps
    v = np.asarray(values, dtype=float)
    if kind == 'log':
        v = np.log10(np.maximum(v, 1e-12))
    if kind == 'div':
        m = float(np.nanmax(np.abs(v))) or 1.0
        lo, hi = -m, m
    elif kind == 'cat':
        lo, hi = 0.0, 19.0
        v = np.mod(v, 20)
    else:
        lo = float(np.nanmin(v)) if vmin is None else vmin
        hi = float(np.nanmax(v)) if vmax is None else vmax
        if kind == 'mag':
            lo = 0.0
    t = np.clip((v - lo) / ((hi - lo) or 1.0), 0.0, 1.0)
    rgba = colormaps[cmap](t)
    rng = (lo, hi) if kind != 'log' else (10 ** lo, 10 ** hi)
    return rgba[:, :3].astype('float32'), rng


def _wire_tile(path, w=64, h=32):
    """one turn of enamelled copper wire as a tiling texture (v across the wire): a lit cylinder with dark enamel
    grooves either side. Stylised on purpose (D-mfv-10): real turns are too fine to see at motor scale, the stripes
    say 'this is a coil' at a glance; their pitch follows the real turns per layer."""
    import numpy as np
    from PIL import Image
    v = (np.arange(h) + 0.5) / h                     # across the wire, 0..1
    prof = np.sqrt(np.clip(1 - (2 * v - 1) ** 2, 0, 1))  # cylinder normal . view
    shade = 0.35 + 0.65 * prof ** 0.8
    spec = np.clip((prof - 0.86) / 0.14, 0, 1) ** 2 * 0.5   # a highlight line along the wire
    groove = np.where(np.abs(2 * v - 1) > 0.88, 0.25, 1.0)
    base = np.array([0.80, 0.42, 0.20])
    col = base[None, :] * (shade * groove)[:, None] + spec[:, None]
    img = np.repeat(np.clip(col, 0, 1)[:, None, :], w, axis=1)
    Image.fromarray((img * 255 + 0.5).astype('uint8'), 'RGB').save(path)
    return path


def prepare_scene(manifest_path, out_dir, texel_mm=0.08, arrow_mm=2.0, flux_lines=24, sheet_segments=720):
    """Read a field result written on an unrolled-ring frame and write scene.json + arrays.npz for the Blender script.
    -> {'ok', 'scene', 'layers': [...]} or {'ok': False, 'error'}"""
    import numpy as np
    import matplotlib.tri as mtri
    from materialsScience import field_results as FR
    man = json.load(open(manifest_path))
    ring = (man.get('frame') or {}).get('ring')
    if not ring:
        return {'ok': False, 'error': 'not an unrolled-ring field result (frame.ring missing): nothing to wrap'}
    import meshio
    msh = meshio.read(os.path.join(os.path.dirname(manifest_path), man['file']))
    p = msh.points[:, :2]
    tri = msh.cells_dict['triangle']
    cd = {k: v[0] for k, v in msh.cell_data.items()}
    pd = dict(msh.point_data)
    rm, ri = ring['r_mean_m'], ring['r_inner_m']
    L = ring['period_m']
    regions = {int(k): v for k, v in man['regions'].items()}
    # region rectangles from the cells (each solved region is an axis-aligned rectangle in the section)
    rects = {}
    rid = cd['region_id']
    c = p[tri].mean(axis=1)
    for k, reg in regions.items():
        sel = rid == k
        if not sel.any() or reg['name'] == 'air':
            continue
        pts = p[tri[sel]].reshape(-1, 2)
        if reg['name'] == 'phase-A-coil':
            # coil sides are separate rectangles: split by connected x clusters and y halves
            cc = c[sel]
            xs = np.sort(np.unique(np.round(cc[:, 0], 4)))
            groups, cur = [], [xs[0]]
            for x in xs[1:]:
                if x - cur[-1] > 1.5e-3:
                    groups.append(cur)
                    cur = [x]
                else:
                    cur.append(x)
            groups.append(cur)
            ymid = 0.5 * (p[:, 1].min() + p[:, 1].max())
            j = cd['J_z_A_m2'][sel]
            for gi, g in enumerate(groups):
                for half, ysel in (('lower', cc[:, 1] < ymid), ('upper', cc[:, 1] >= ymid)):
                    m = (cc[:, 0] >= g[0] - 1e-4) & (cc[:, 0] <= g[-1] + 1e-4) & ysel
                    if not m.any():
                        continue
                    sub = p[tri[sel][m]].reshape(-1, 2)
                    rects['coil-side-%d-%s' % (gi, half)] = dict(
                        x0=float(sub[:, 0].min()), x1=float(sub[:, 0].max()), y0=float(sub[:, 1].min()),
                        y1=float(sub[:, 1].max()), kind='coil', sign=float(np.sign(j[m].mean())))
            continue
        kind = 'rotor' if reg['name'].startswith('rotor') else 'stator'
        rects[reg['name']] = dict(x0=float(pts[:, 0].min()), x1=float(pts[:, 0].max()), y0=float(pts[:, 1].min()),
                                  y1=float(pts[:, 1].max()), kind=kind)
    # the sheet: a cylinder strip at r_mean over the parts' axial extent; each layer is a TEXTURE rasterised from the
    # solved cells (pixel centre -> containing triangle -> its value: crisp region edges, no interpolation)
    from PIL import Image
    y_lo = min(r['y0'] for r in rects.values()) - 1e-3
    y_hi = max(r['y1'] for r in rects.values()) + 1e-3
    W = int(math.ceil(L / (texel_mm * 1e-3)))
    H = int(math.ceil((y_hi - y_lo) / (texel_mm * 1e-3)))
    px = (np.arange(W) + 0.5) * L / W
    py = y_hi - (np.arange(H) + 0.5) * (y_hi - y_lo) / H          # image row 0 = top (z high)
    PX, PY = np.meshgrid(px, py)
    T = mtri.Triangulation(p[:, 0], p[:, 1], tri)
    finder = T.get_trifinder()
    cell = finder(PX.ravel(), PY.ravel())
    if (cell < 0).any():
        return {'ok': False, 'error': '%d texture pixels fall outside the solved mesh' % int((cell < 0).sum())}
    os.makedirs(out_dir, exist_ok=True)
    arrays = {}
    layers = []
    for lid, arr, comp, cmap, kind, desc in LAYERS:
        if arr not in cd:
            continue
        v = cd[arr][cell] if comp is None else cd[arr][cell, comp]
        if arr in WINDING_ONLY and 'in_winding' in cd:
            inw = cd['in_winding'][cell] > 0
            if not inw.any():
                continue
            wv = cd[arr][cd['in_winding'] > 0]
            lo_, hi_ = float(wv.min()), float(wv.max())
            if kind == 'mag' and arr == 'V_wind_V':
                lo_ = 0.0
            if hi_ - lo_ < 1e-12 * max(abs(hi_), 1.0):         # uniform (DC copper): still show it, one colour
                lo_, hi_ = (0.0, hi_) if hi_ > 0 else (hi_, -hi_ or 1.0)
            rgb, rng = _colour(v, cmap, 'lin' if kind == 'mag' else kind, vmin=lo_, vmax=hi_)
            if kind == 'div':
                m_ = max(abs(lo_), abs(hi_)) or 1.0
                rgb, rng = _colour(np.clip(v, -m_, m_), cmap, 'div')
            rgb[~inw] = NEUTRAL
        else:
            rgb, rng = _colour(v, cmap, kind)
        img = (np.clip(rgb.reshape(H, W, 3), 0, 1) * 255 + 0.5).astype('uint8')
        tex = 'tex_%s.png' % lid
        Image.fromarray(img, 'RGB').save(os.path.join(out_dir, tex), optimize=True)
        fd = next((f for f in man['fields'] if f['name'] == arr), {'unit': '1' if arr == 'region_id' else ''})
        layers.append(dict(id=lid, field=arr, component=comp, cmap=cmap, scale=kind, description=desc,
                           unit=fd.get('unit', ''), range=[float(rng[0]), float(rng[1])], texture=tex,
                           texture_px=[W, H], texel_mm=texel_mm))
    zc = 0.5 * (y_lo + y_hi)
    sheet = dict(r=rm, z0=y_lo - zc, z1=y_hi - zc, segments=sheet_segments,
                 uv='u = theta / 2 pi (x / L), v = (z - z0) / (z1 - z0); texture row 0 = z1')
    # flux lines: A_z contours on the section, wrapped; slightly outside the sheet so they draw on top
    az = pd['A_z_Wb_m']
    lim = float(np.abs(az).max())
    levels = np.linspace(-lim, lim, flux_lines + 2)[1:-1]
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig_ = plt.figure()
    cs = fig_.gca().tricontour(T, az, levels=levels)
    segs, seg_lev = [], []
    for lev, lines in zip(levels, cs.allsegs):
        for ln in lines:
            if len(ln) < 2:
                continue
            ln = ln[(ln[:, 1] >= y_lo) & (ln[:, 1] <= y_hi)]
            if len(ln) < 2:
                continue
            step = max(1, len(ln) // 400)
            ln = ln[::step]
            t_ = ln[:, 0] / rm
            r_ = rm * 1.002
            segs.append(np.stack([r_ * np.cos(t_), r_ * np.sin(t_), ln[:, 1] - zc], 1).astype('float32'))
            seg_lev.append(float(lev))
    plt.close(fig_)
    arrays['flux_pts'] = np.concatenate(segs) if segs else np.zeros((0, 3), 'float32')
    arrays['flux_len'] = np.array([len(s) for s in segs], dtype='int32')
    # B arrows on a regular sample (steel, gap and coil; not far air), in the wrapped frame
    ax_ = np.arange(arrow_mm * 1e-3 / 2, L, arrow_mm * 1e-3)
    ay_ = np.arange(y_lo + arrow_mm * 1e-3 / 2, y_hi, arrow_mm * 1e-3)
    AX, AY = np.meshgrid(ax_, ay_)
    ac = finder(AX.ravel(), AY.ravel())
    ok = ac >= 0
    B = cd['B_T'][ac[ok]]
    bm = np.hypot(B[:, 0], B[:, 1])
    keep = bm > 0.02 * bm.max()
    axs, ays, B, bm = AX.ravel()[ok][keep], AY.ravel()[ok][keep], B[keep], bm[keep]
    t_ = axs / rm
    r_ = rm * 1.004
    pos = np.stack([r_ * np.cos(t_), r_ * np.sin(t_), ays - zc], 1)
    # B_x is circumferential: unit tangent (-sin, cos, 0); B_y is axial: (0, 0, 1)
    tang = np.stack([-np.sin(t_), np.cos(t_), np.zeros_like(t_)], 1)
    vec = tang * B[:, :1] + np.array([0.0, 0.0, 1.0]) * B[:, 1:2]
    arrays['arrow_pos'] = pos.astype('float32')
    arrays['arrow_dir'] = (vec / np.maximum(bm[:, None], 1e-12)).astype('float32')
    arrays['arrow_len'] = (arrow_mm * 1e-3 * 0.9 * np.sqrt(bm / bm.max())).astype('float32')
    arrays['arrow_col'], arrow_rng = _colour(bm, 'viridis', 'mag')
    # parts: wedges from r_inner to r_mean (cutaway), theta from the rectangle's x, z from its y
    parts = []
    for name, r in rects.items():
        parts.append(dict(name=name, kind=r['kind'], theta0=r['x0'] / rm, theta1=r['x1'] / rm, r0=ri, r1=rm * 0.999,
                          z0=r['y0'] - zc, z1=r['y1'] - zc, colour=PART_COLOURS[r['kind']], sign=r.get('sign')))
    np.savez(os.path.join(out_dir, 'arrays.npz'), **arrays)
    machine = man.get('machine')
    if machine:
        _wire_tile(os.path.join(out_dir, 'tex_wire.png'))
    labels = [x for x in man.get('labels', [])]
    # the excited tooth: the section is centred on the phase-A (+) tooth (axf_srm._section), so the views look there
    focus_theta = (L / 2) / rm
    scene = dict(format='polari-motor-field-scene/2', focus_theta=focus_theta,
                 source_manifest=os.path.basename(manifest_path),
                 source_sha256=man.get('sha256'), name=man['name'], model_ref=man.get('model_ref'),
                 ring=ring, sheet=sheet, layers=layers, parts=parts,
                 flux=dict(lines=len(segs), levels=flux_lines, description='contours of A_z: equal flux between '
                                                                           'neighbouring lines'),
                 arrows=dict(count=int(len(pos)), field='B_T', spacing_mm=arrow_mm, range=list(arrow_rng),
                             length='sqrt(|B| / max) x 0.9 spacing'),
                 labels=labels, wrap_label=FR.WRAP_LABEL, machine=machine, electric=man.get('electric'),
                 cmaps={k: [list(map(float, c[:3])) for c in __import__('matplotlib').colormaps[k](
                     np.linspace(0, 1, 64))] for k in ('plasma', 'inferno', 'PuOr_r')},
                 wire_texture='tex_wire.png' if machine else None,
                 cutaway='parts drawn from r_inner to r_mean; the sheet at r_mean is the solved section; end '
                         'turns and radial variation not drawn (not solved)')
    with open(os.path.join(out_dir, 'scene.json'), 'w') as fh:
        json.dump(scene, fh, indent=1)
    return {'ok': True, 'scene': os.path.join(out_dir, 'scene.json'), 'layers': [x['id'] for x in layers],
            'texture_px': [W, H], 'arrows': int(len(pos)), 'flux_lines': len(segs)}


#: the browser realtime profiles (mech/custom/visualization/browser_budget.mjs PROFILES, mirrored; keep in step)
BROWSER_PROFILES = {
    'low': dict(triangles=80000, draw_calls=100, download_bytes=8 * 2 ** 20, gpu_bytes=32 * 2 ** 20),
    'balanced': dict(triangles=250000, draw_calls=200, download_bytes=16 * 2 ** 20, gpu_bytes=64 * 2 ** 20),
}


def compose_views(render, profile='low'):
    """the views a viewer composes from the one glb (cutaway parts + one field node + flux lines or arrows) and how
    each is DELIVERED (Dustin 2026-12-13: past the browser realtime limit, store a playback video, not glTF):
      realtime-gltf    within the profile: triangles, draw calls, the glb download, GPU bytes (geometry estimate
                       32 B per vertex, 3 per triangle, + the texture as RGBA8)
      playback-video   over it: no glTF for this view; it is rendered as a recorded video (mfv-9) and played back"""
    p = BROWSER_PROFILES[profile]
    t = render.get('node_triangles', {})
    tex = render.get('textures', {})
    glb_bytes = render['files']['field_views.glb']['bytes']
    cut = [k for k in t if k.startswith('parts-cutaway/')]
    views = {}
    mach = [k for k in t if k.startswith('machine/')]
    if mach:
        nodes = [k for k in t if k.startswith('parts-full/')] + mach
        tri_ = sum(t.get(n, 0) for n in nodes)
        wire = 64 * 32 * 4
        gpu = tri_ * 3 * 32 + wire
        over = [k for k, v, lim in (('triangles', tri_, p['triangles']), ('draw_calls', len(nodes), p['draw_calls']),
                                    ('download_bytes', glb_bytes, p['download_bytes']),
                                    ('gpu_bytes', gpu, p['gpu_bytes'])) if v > lim]
        views['parts-full+machine'] = dict(triangles=tri_, draw_calls=len(nodes), download_bytes=glb_bytes,
                                           gpu_bytes_estimate=gpu, texture_gpu_bytes=wire, profile=profile,
                                           over=over, delivery='playback-video' if over else 'realtime-gltf')
    for lid, (w, h) in tex.items():
        for extra in ('flux-lines', 'arrows-B'):
            nodes = cut + ['field-%s' % lid, extra]
            tri_ = sum(t.get(n, 0) for n in nodes)
            gpu = tri_ * 3 * 32 + w * h * 4
            over = [k for k, v, lim in (('triangles', tri_, p['triangles']), ('draw_calls', len(nodes),
                                                                              p['draw_calls']),
                                        ('download_bytes', glb_bytes, p['download_bytes']),
                                        ('gpu_bytes', gpu, p['gpu_bytes'])) if v > lim]
            views['parts-cutaway+field-%s+%s' % (lid, extra)] = dict(
                triangles=tri_, draw_calls=len(nodes), download_bytes=glb_bytes, gpu_bytes_estimate=gpu,
                texture_gpu_bytes=w * h * 4, profile=profile, over=over,
                delivery='playback-video' if over else 'realtime-gltf')
    return views


def colourbars(scene_path):
    """one colour-bar PNG per layer (unit, range, scale) beside the stills"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import colormaps
    from matplotlib.colors import LogNorm, Normalize
    sc = json.load(open(scene_path))
    d = os.path.dirname(scene_path)
    out = []
    for ly in sc['layers']:
        if ly['scale'] == 'cat':
            continue
        fig, ax = plt.subplots(figsize=(4.2, 0.65))
        lo, hi = ly['range']
        norm = LogNorm(max(lo, 1e-12), hi) if ly['scale'] == 'log' else Normalize(lo, hi)
        cb = matplotlib.colorbar.ColorbarBase(ax, cmap=colormaps[ly['cmap']], norm=norm, orientation='horizontal')
        cb.set_label('%s (%s)' % (ly['description'], ly['unit']), fontsize=7)
        ax.tick_params(labelsize=6)
        fig.subplots_adjust(bottom=0.55, top=0.95, left=0.05, right=0.95)
        p = os.path.join(d, 'colourbar_%s.png' % ly['id'])
        fig.savefig(p, dpi=150)
        plt.close(fig)
        out.append(p)
    return out


def run_blender(scene_path, blender=None, stills=True, timeout=900):
    """build the scene in Blender, export per-layer glb files, render stills. -> {'ok', 'files', 'log'}"""
    from resources.custom.tool_lookup import program_for
    hit = program_for('blender', explicit=blender)
    if not hit:
        return {'ok': False, 'error': 'no Blender on this device (tool lookup: NodeInstalledTool, POLARI_BLENDER, '
                                      'PATH)'}
    d = os.path.dirname(os.path.abspath(scene_path))
    cmd = [hit['path'], '-b', '--factory-startup', '-noaudio', '--python-exit-code', '1', '--python', BPY_SCRIPT,
           '--', os.path.abspath(scene_path), d, 'stills' if stills else 'nostills']
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    log = (r.stdout or '')[-3000:] + (r.stderr or '')[-2000:]
    if r.returncode != 0:
        why = 'blender exited %d' % r.returncode
        if 'too old' in log:
            why += ': %s is older than 3.2; state a newer Blender (POLARI_BLENDER or a NodeInstalledTool row)' % hit[
                'path']
        return {'ok': False, 'error': why, 'log': log}
    res = os.path.join(d, 'render_result.json')
    if not os.path.exists(res):
        return {'ok': False, 'error': 'blender wrote no render_result.json', 'log': log}
    out = dict(json.load(open(res)), ok=True, log=log[-800:])
    out['views'] = compose_views(out)
    out['glb_bytes'] = out['files']['field_views.glb']['bytes']
    return out


def render_field_views(manifest_path, out_dir, stills=True, blender=None, texel_mm=0.08):
    prep = prepare_scene(manifest_path, out_dir, texel_mm=texel_mm)
    if not prep.get('ok'):
        return prep
    bars = colourbars(prep['scene'])
    res = run_blender(prep['scene'], blender=blender, stills=stills)
    res.update(prep=prep, colourbars=[os.path.basename(b) for b in bars])
    return res


DISPLAY_MODE = {'flux_lines': 'flux-lines', 'arrows_B': 'vector-arrows', 'parts_full': 'parts',
                'parts_cutaway': 'parts', 'machine': 'parts'}


def _upsert(manager, cls, rec):
    table = manager.objectTables.setdefault(cls.__name__, {})
    row = next((r for r in table.values() if getattr(r, 'name', '') == rec['name']), None)
    if row is None:
        return cls(manager=manager, **rec)
    for k, v in rec.items():
        if k != 'name':
            setattr(row, k, v)
    return row


def write_render_rows(manager, design, field_result, render, out_dir):
    """one MotorFieldRender row per viewable node of the field glb (each field layer, flux lines, arrows, the two part
    sets) + a FieldViewGroup listing them (arc mfv, mfv-8). All rows name the same glb file."""
    from motors.objects.motor_field.MotorFieldRender import MotorFieldRender
    sc = json.load(open(os.path.join(out_dir, 'scene.json')))
    glb = render['files']['field_views.glb']
    nt, views = render.get('node_triangles', {}), render.get('views', {})
    labels = [sc['wrap_label']] + list(sc.get('labels') or [])
    items = [('field-' + ly['id'], ly['id'], ly) for ly in sc['layers']]
    items += [('flux-lines', 'flux_lines', dict(field='A_z_Wb_m', description=sc['flux']['description'])),
              ('arrows-B', 'arrows_B', dict(field='B_T', unit='T', range=sc['arrows']['range'], cmap='viridis',
                                            scale='mag', description='B arrows: direction, length sqrt(|B| / max)')),
              ('parts-full', 'parts_full', dict(description='every solved part, r_inner..r_outer')),
              ('parts-cutaway', 'parts_cutaway', dict(description='parts r_inner..r_mean: the cut face'))]
    if any(k.startswith('machine/') for k in nt):
        items.append(('machine', 'machine', dict(description='the design\'s coils on every tooth (wire-textured, '
                                                             'turns drawn larger than life) + part labels')))
    names = []
    for node, lid, ly in items:
        tri_ = sum(v for k, v in nt.items() if k == node or k.startswith(node + '/'))
        mine = {k: v for k, v in views.items() if node in k.split('+')}
        realtime = any(v['delivery'] == 'realtime-gltf' for v in mine.values()) if mine else node.startswith(
            ('parts-', 'machine'))
        still = 'still_%s.png' % lid
        cbar = 'colourbar_%s.png' % ('B_mag' if lid == 'arrows_B' else lid)
        rec = dict(name='%s-%s' % (field_result, lid), display_name='%s: %s' % (
            design, ly.get('description') or lid.replace('_', ' ')), design_ref=design,
            field_result_ref=field_result, layer=lid, field=ly.get('field', ''),
            component=ly.get('component') if ly.get('component') is not None else -1, unit=ly.get('unit', ''),
            range_json=json.dumps(ly.get('range') or []), colour_map=ly.get('cmap', ''), scale=ly.get('scale', ''),
            display_mode=DISPLAY_MODE.get(lid, 'colour-map'), asset_dir=os.path.basename(out_dir),
            glb_file='field_views.glb' if realtime else '', glb_node=node if realtime else '',
            glb_sha256=glb['sha256'] if realtime else '',
            delivery='realtime-gltf' if realtime else 'playback-video',
            texture_px_json=json.dumps(ly.get('texture_px') or []),
            still_file=still if still in render['files'] else '',
            colourbar_file=cbar if os.path.exists(os.path.join(out_dir, cbar)) else '',
            triangles=int(tri_), bytes=int(glb['bytes']),
            budget_json=json.dumps(mine),
            labels_json=json.dumps(labels), renderer='Blender %s (Workbench stills, glTF 2.0 export, textures '
                                                      'embedded)' % render.get('blender', ''), provenance_id='mfv-8')
        _upsert(manager, MotorFieldRender, rec)
        names.append(rec['name'])
    try:
        from magnetics.objects.field_view.FieldViewGroup import FieldViewGroup
        _upsert(manager, FieldViewGroup, dict(name='%s-views' % field_result, display_name='%s field views (%s)' % (
            design, field_result), view_refs_json=json.dumps(names), is_prior=False, provenance_id='mfv-8',
            notes='MotorFieldRender rows, one glb (field_views.glb); ' + sc['wrap_label']))
    except ImportError:
        pass
    return names


def axf_field_render(manager, design='', position='aligned', blender='', stills='yes', texel_mm='', **_):
    """analysis motors-axf-field-render: solve (if needed) and render the field views of an axial-flux SRM design"""
    from materialsScience import field_results as FR
    from motors.custom.axf_srm import srm_field_study
    if not design:
        return {'error': 'pass design (an axial-flux SRM MotorDesignDefinition)'}
    from motors.custom.axf_srm import srm_field_result_name
    try:
        fr_name = srm_field_result_name(manager, design, position or 'aligned')   # identity, not display name
    except ValueError as exc:
        return {'error': str(exc)}
    row = next((r for r in manager.objectTables.get('FieldResultSet', {}).values()
                if (r.get('name') if isinstance(r, dict) else getattr(r, 'name', '')) == fr_name), None)
    mpath = (row.get('manifest_ref') if isinstance(row, dict) else getattr(row, 'manifest_ref', '')) if row else ''
    if not mpath or not os.path.exists(mpath):
        st = srm_field_study(manager, design)
        if not st.get('ok'):
            return {'error': st.get('error')}
        hit = next((x for x in st['results'] if x['name'] == fr_name), None)
        if hit is None:
            return {'error': 'no %s result (position must be aligned or unaligned)' % fr_name}
        mpath = hit['manifest']
    out_dir = os.path.join(FR.results_dir(), fr_name + '-render')
    res = render_field_views(mpath, out_dir, stills=str(stills).lower() in ('yes', 'true', '1'),
                             blender=blender or None, texel_mm=float(texel_mm) if texel_mm else 0.08)
    if not res.get('ok'):
        return {'error': res.get('error'), 'log': (res.get('log') or '')[-1200:]}
    rows = write_render_rows(manager, design, fr_name, res, out_dir)
    views = res.get('views') or {}
    playback = sorted(k for k, v in views.items() if v['delivery'] == 'playback-video')
    if views and len(playback) == len(views):
        # nothing fits the browser realtime profile: keep no glTF (stills and the scene stay for the video jobs)
        os.remove(os.path.join(out_dir, 'field_views.glb'))
        from motors.objects.motor_field.MotorFieldRender import MotorFieldRender
        for nm in rows:
            _upsert(manager, MotorFieldRender, dict(name=nm, delivery='playback-video', glb_file='', glb_node='',
                                                    glb_sha256=''))
    return dict(ok=True, field_result=fr_name, asset_dir=out_dir, rows=rows, views=views, blender=res.get('blender'),
                playback_views=playback,
                next=('render these as recorded videos: motors-axf-field-video-plan then motors-axf-field-video-render'
                      if playback else ''))
