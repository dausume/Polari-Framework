"""Build a motor field scene in Blender, export per-layer glb files, render stills (arc mfv, mfv-8).

blender -b --factory-startup -noaudio --python-exit-code 1 --python axf_field_scene_bpy.py -- SCENE.json OUT_DIR stills

Self-contained (no framework import, no database): reads scene.json, arrays.npz and the tex_<layer>.png textures
written by motors.custom.axf_field_render.prepare_scene and writes into OUT_DIR:
  field_views.glb     ONE glTF 2.0 binary, textures embedded: nodes
                        field-<layer>    the sheet at r_mean textured with that layer (|B|, B axial, ...)
                        parts-full/*     every solved part r_inner..r_outer
                        parts-cutaway/*  the same parts r_inner..r_mean (with a field node: the cut face, any angle)
                        flux-lines       A_z contours as thin ribbons on the cut surface
                        arrows-B         B arrows (cones), coloured by |B|
                      a viewer shows parts-cutaway + one field node (+ flux lines or arrows), toggling node visibility
  still_<id>.png      a cutaway render per layer (window facing the excited tooth cut at r_mean, the rest whole)
  render_result.json  file list, triangle counts per node, texture sizes, sha256 of every file
glTF extras carry the field, unit, range, colour map, scale and the wrap label (custom properties -> extras).
"""
import hashlib
import json
import math
import os
import sys

import bpy
import numpy as np

if bpy.app.version < (3, 2, 0):
    raise SystemExit('Blender %s is too old: colour attributes need 3.2+ (tested 3.6.23)' % bpy.app.version_string)
SCENE = OUT = None
STILLS = True
sc, A = {}, {}
WINDOW_C, WINDOW_W = -math.pi / 2, math.radians(70)


def init(scene_path, out_dir='', stills=True, window_w_deg=70.0):
    """load scene.json + arrays.npz (and set the cut window facing the excited tooth): the video job imports this
    module and calls init() instead of main()"""
    global SCENE, OUT, STILLS, sc, A, WINDOW_C, WINDOW_W
    SCENE, OUT, STILLS = scene_path, out_dir, stills
    sc = json.load(open(SCENE))
    A = dict(np.load(os.path.join(os.path.dirname(SCENE), 'arrays.npz')))
    # stills: the window facing the camera is cut at r_mean; the camera faces the excited tooth
    WINDOW_C, WINDOW_W = float(sc.get('focus_theta', -math.pi / 2)), math.radians(window_w_deg)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh_obj(name, verts, faces=(), edges=(), colours=None, extras=None, uvs=None, image=None, flat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [tuple(map(int, e)) for e in edges],
                   [tuple(map(int, f)) for f in faces])
    me.update()
    if colours is not None:
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        rgba = np.concatenate([np.asarray(colours, 'float32'), np.ones((len(colours), 1), 'float32')], 1)
        ca.data.foreach_set('color', rgba.ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name + '-mat')
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    if uvs is not None:
        uvl = me.uv_layers.new(name='UVMap')
        loop_uv = [uvs[li] for poly in me.polygons for li in poly.vertices]
        uvl.data.foreach_set('uv', np.asarray(loop_uv, 'float32').ravel())
    if image is not None:
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(image)
        tex.interpolation = 'Closest'
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    elif colours is not None:
        node = nt.nodes.new('ShaderNodeVertexColor')
        node.layer_name = 'Col'
        nt.links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    if flat is not None:
        bsdf.inputs['Base Color'].default_value = (*flat, 1.0)
        mat.diffuse_color = (*flat, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.8
    me.materials.append(mat)
    for k, v in (extras or {}).items():
        if isinstance(v, (int, float, str)):
            ob[k] = v
        elif isinstance(v, (list, tuple)) and v and all(isinstance(x, (int, float)) for x in v):
            ob[k] = [float(x) for x in v]          # numeric arrays stay arrays in glTF extras
        else:
            ob[k] = json.dumps(v)
    return ob


def wedge(p, r1, th0=None, th1=None):
    """a part as an annular sector: theta0..theta1, r0..r1, z0..z1 (quads, n segments along theta)"""
    t0 = p['theta0'] if th0 is None else th0
    t1 = p['theta1'] if th1 is None else th1
    n = max(2, int(math.ceil((t1 - t0) / math.radians(3))))
    ts = np.linspace(t0, t1, n + 1)
    V, F = [], []
    for t in ts:
        c, s = math.cos(t), math.sin(t)
        for r in (p['r0'], r1):
            for z in (p['z0'], p['z1']):
                V.append((r * c, r * s, z))
    # 4 vertices per station: (r0,z0) (r0,z1) (r1,z0) (r1,z1)
    for i in range(n):
        a, b = 4 * i, 4 * (i + 1)
        F += [(a + 0, b + 0, b + 1, a + 1), (a + 2, a + 3, b + 3, b + 2),      # inner, outer
              (a + 0, a + 2, b + 2, b + 0), (a + 1, b + 1, b + 3, a + 3)]      # bottom, top
    m = 4 * n
    F += [(0, 1, 3, 2), (m + 0, m + 2, m + 3, m + 1)]                          # end caps
    return V, F


def part_objects(cut='full'):
    """cut: 'full' (r0..r_outer), 'cutaway' (r0..r_mean), 'window' (cut at r_mean only inside the front window)"""
    ro, rm = sc['ring']['r_outer_m'], sc['ring']['r_mean_m']
    obs = []
    for p in sc['parts']:
        pieces = []
        if cut == 'full':
            pieces = [(ro, None, None)]
        elif cut == 'cutaway':
            pieces = [(p['r1'], None, None)]
        else:
            lo, hi = WINDOW_C - WINDOW_W, WINDOW_C + WINDOW_W
            # bring the window into the part's theta range (parts are in 0..2 pi)
            for off in (0.0, 2 * math.pi):
                a, b = max(p['theta0'], lo + off), min(p['theta1'], hi + off)
                if b > a:
                    pieces.append((p['r1'], a, b))
            # the rest at full radius
            spans = [(p['theta0'], p['theta1'])]
            for _, a, b in [x for x in pieces]:
                nxt = []
                for s0, s1 in spans:
                    if b <= s0 or a >= s1:
                        nxt.append((s0, s1))
                        continue
                    if a > s0:
                        nxt.append((s0, a))
                    if b < s1:
                        nxt.append((b, s1))
                spans = nxt
            pieces += [(ro, s0, s1) for s0, s1 in spans if s1 - s0 > 1e-6]
        for k, (r1, a, b) in enumerate(pieces):
            V, F = wedge(p, r1, a, b)
            col = p['colour']
            if p['kind'] == 'coil' and p.get('sign'):
                col = (0.85, 0.30, 0.20) if p['sign'] > 0 else (0.20, 0.45, 0.85)
            prefix = 'parts-%s/' % cut if cut != 'window' else ''
            ob = mesh_obj('%s%s%s' % (prefix, p['name'], '' if k == 0 else '-%d' % k), V, F, flat=tuple(col),
                          extras=dict(part=p['name'], part_kind=p['kind'], cut=cut,
                                      current_sign=p.get('sign') or 0.0))
            obs.append(ob)
    return obs


def sheet_object(layer, window=False):
    """the solved section on the cylinder r = r_mean, textured with this layer (u = theta / 2 pi, v = axial)"""
    sh = sc['sheet']
    n = int(sh['segments'])
    t0, t1 = 0.0, 2 * math.pi
    if window:
        t0, t1 = WINDOW_C - WINDOW_W, WINDOW_C + WINDOW_W
        n = max(8, int(n * (t1 - t0) / (2 * math.pi)))
    ts = np.linspace(t0, t1, n + 1)
    V, UV, F = [], [], []
    for t in ts:
        u = (t % (2 * math.pi)) / (2 * math.pi) if window else t / (2 * math.pi)
        for z, v in ((sh['z0'], 0.0), (sh['z1'], 1.0)):
            V.append((sh['r'] * math.cos(t), sh['r'] * math.sin(t), z))
            UV.append((u, v))
    if window:   # a window across theta = 0 wraps u: split the strip there so no face interpolates across the seam
        pass
    for i in range(n):
        a, b = 2 * i, 2 * (i + 1)
        if window and UV[b][0] < UV[a][0]:
            continue
        F.append((a, b, b + 1, a + 1))
    ex = dict(layer=layer['id'], field=layer['field'], component=layer['component'] if layer['component'] is not None
              else -1, unit=layer['unit'], range=layer['range'], colour_map=layer['cmap'], scale=layer['scale'],
              description=layer['description'], wrap_label=sc['wrap_label'], source=sc['source_manifest'],
              source_sha256=sc.get('source_sha256') or '', labels=sc['labels'], texture_px=layer['texture_px'],
              texel_mm=layer['texel_mm'])
    return mesh_obj('field-%s' % layer['id'], V, F, extras=ex, uvs=UV,
                    image=os.path.join(os.path.dirname(SCENE), layer['texture']))


def flux_ribbons(width=0.00022, window=False):
    """flux lines for stills: thin ribbons lying on the cut surface (normal = radial), dark"""
    pts, lens = A['flux_pts'], A['flux_len']
    V, F, k = [], [], 0
    for n in lens:
        n = int(n)
        P = pts[k:k + n].astype(float)
        k += n
        if window:
            th = np.arctan2(P[:, 1], P[:, 0])
            d = np.abs((th - WINDOW_C + math.pi) % (2 * math.pi) - math.pi)
            if (d > WINDOW_W).all():
                continue
        for i in range(n - 1):
            a, b = P[i], P[i + 1]
            if window:
                for q in (a, b):
                    tq = math.atan2(q[1], q[0])
                    if abs((tq - WINDOW_C + math.pi) % (2 * math.pi) - math.pi) > WINDOW_W:
                        break
                else:
                    q = None
                if q is not None:
                    continue
            t = b - a
            ln = np.linalg.norm(t)
            if ln < 1e-9:
                continue
            rad = np.array([a[0], a[1], 0.0]) / (math.hypot(a[0], a[1]) or 1.0)
            nrm = np.cross(rad, t / ln) * width / 2
            i0 = len(V)
            V += [tuple(a - nrm), tuple(a + nrm), tuple(b + nrm), tuple(b - nrm)]
            F.append((i0, i0 + 1, i0 + 2, i0 + 3))
    if not V:
        return None
    return mesh_obj('flux-lines', V, F, flat=(0.03, 0.03, 0.03))


def arrow_object():
    P, D, Ln, C = A['arrow_pos'], A['arrow_dir'], A['arrow_len'], A['arrow_col']
    V, F, Col = [], [], []
    sides = 6
    for p, d, ln, c in zip(P, D, Ln, C):
        d = d / (np.linalg.norm(d) or 1.0)
        u = np.cross(d, [0.0, 0.0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0.0, 0.0])
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        base = p - 0.5 * ln * d
        tip = p + 0.5 * ln * d
        rad = 0.18 * ln
        i0 = len(V)
        for j in range(sides):
            a = 2 * math.pi * j / sides
            V.append(tuple(base + rad * (math.cos(a) * u + math.sin(a) * w)))
        V.append(tuple(tip))
        V.append(tuple(base))
        for j in range(sides):
            F.append((i0 + j, i0 + (j + 1) % sides, i0 + sides))
            F.append((i0 + (j + 1) % sides, i0 + j, i0 + sides + 1))
        Col += [tuple(c)] * (sides + 2)
    ob = mesh_obj('arrows-B', V, F, colours=Col, extras=dict(
        layer='arrows_B', field='B_T', description='B direction; length sqrt(|B| / max); colour |B| (viridis)',
        range=sc['arrows']['range'], unit='T', wrap_label=sc['wrap_label'], source=sc['source_manifest']))
    # stills (Workbench texture mode) draw untextured objects in the material's viewport colour: dark arrows there;
    # the glb keeps a white base colour x COLOR_0 (|B|, viridis)
    ob.active_material.diffuse_color = (0.08, 0.08, 0.08, 1.0)
    return ob


def export(path, objs, edges=False):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_extras=True, export_apply=True,
              export_yup=True, export_colors=True)
    if edges:
        kw['use_mesh_edges'] = True
    bpy.ops.export_scene.gltf(**kw)


def tri_count(objs):
    n = 0
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
    return n


def camera_and_light(scene):
    cam = bpy.data.cameras.new('cam')
    cam.lens = 50
    ob = bpy.data.objects.new('cam', cam)
    scene.collection.objects.link(ob)
    R = sc['ring']['r_outer_m']
    d = 5.2 * R
    el = math.radians(24)
    ob.location = (d * math.cos(el) * math.cos(WINDOW_C), d * math.cos(el) * math.sin(WINDOW_C), d * math.sin(el))
    tgt = bpy.data.objects.new('target', None)
    scene.collection.objects.link(tgt)
    con = ob.constraints.new('TRACK_TO')
    con.target, con.track_axis, con.up_axis = tgt, 'TRACK_NEGATIVE_Z', 'UP_Y'
    scene.camera = ob
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'FLAT'
    sh.color_type = 'TEXTURE'   # textured sheet; untextured parts / arrows show their material colour
    sh.show_cavity = False
    sh.show_object_outline = True
    scene.display.render_aa = '8'
    scene.render.resolution_x, scene.render.resolution_y = 1400, 1000
    scene.render.film_transparent = False
    world = bpy.data.worlds.new('w')
    scene.world = world
    world.color = (1.0, 1.0, 1.0)
    scene.view_settings.view_transform = 'Standard'


def main():
    files, counts = {}, {}
    # 1. ONE glb: every layer node, both part sets, flux lines, arrows (textures embedded)
    clear()
    objs = part_objects('full') + part_objects('cutaway')
    for ly in sc['layers']:
        objs.append(sheet_object(ly))
    fr = flux_ribbons(width=0.00025)
    for k, v in dict(layer='flux_lines', field='A_z_Wb_m', description=sc['flux']['description'],
                     wrap_label=sc['wrap_label'], source=sc['source_manifest']).items():
        fr[k] = v
    objs += [fr, arrow_object()]
    for o in objs:
        counts[o.name] = tri_count([o])
    p = os.path.join(OUT, 'field_views.glb')
    export(p, objs)
    files['field_views.glb'] = p
    # 2. stills: per layer, the window facing the excited tooth cut at r_mean, flux lines over the field layers
    stills = {}
    if STILLS:
        for ly in sc['layers'] + [dict(id='arrows_B')]:
            clear()
            scene = bpy.context.scene
            part_objects('window')
            if ly['id'] == 'arrows_B':
                sheet_object(next(x for x in sc['layers'] if x['id'] == 'regions'), window=True)
                arrow_object()
            else:
                sheet_object(ly, window=True)
            if ly['id'] in ('B_mag', 'B_axial', 'B_circ', 'H_mag', 'mu_r', 'regions'):
                flux_ribbons(window=True)
            camera_and_light(scene)
            q = os.path.join(OUT, 'still_%s.png' % ly['id'])
            scene.render.filepath = q
            bpy.ops.render.render(write_still=True)
            stills[ly['id']] = q
    allf = dict(files, **{os.path.basename(v): v for v in stills.values()})
    res = dict(format='polari-motor-field-render/2', scene=os.path.basename(SCENE), blender=bpy.app.version_string,
               files={k: dict(file=os.path.basename(v), bytes=os.path.getsize(v),
                              sha256=hashlib.sha256(open(v, 'rb').read()).hexdigest()) for k, v in allf.items()},
               node_triangles=counts, textures={ly['id']: ly['texture_px'] for ly in sc['layers']},
               stills=sorted(os.path.basename(v) for v in stills.values()))
    with open(os.path.join(OUT, 'render_result.json'), 'w') as fh:
        json.dump(res, fh, indent=1)


if __name__ == '__main__':
    _a = sys.argv[sys.argv.index('--') + 1:]
    init(_a[0], _a[1], len(_a) < 3 or _a[2] == 'stills')
    main()
