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
        # colours arrive display-referred (sRGB, as colour maps give them); FLOAT_COLOR attributes are scene-linear
        c_ = np.clip(np.asarray(colours, 'float32'), 0, 1)
        lin = np.where(c_ <= 0.04045, c_ / 12.92, ((c_ + 0.055) / 1.055) ** 2.4).astype('float32')
        rgba = np.concatenate([lin, np.ones((len(colours), 1), 'float32')], 1)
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
        if me is None or not hasattr(me, 'calc_loop_triangles'):
            continue
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
    return n


PHASE_COLOURS = {'A': (0.85, 0.15, 0.12), 'B': (0.10, 0.60, 0.20), 'C': (0.12, 0.35, 0.85), 'D': (0.7, 0.5, 0.1)}


def _offset_contour(poly, d, k=6):
    """the outline at distance d outside a convex CCW polygon: each vertex becomes an arc of k points (so every
    offset has the same point count and inner / outer contours pair up for faces)"""
    out = []
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]

        def normal(a, b):
            ex, ey = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(ex, ey)
            return (ey / ln, -ex / ln)                   # outward for CCW
        na, nb = normal(p0, p1), normal(p1, p2)
        a0, a1 = math.atan2(na[1], na[0]), math.atan2(nb[1], nb[0])
        while a1 < a0:
            a1 += 2 * math.pi
        for j in range(k):
            a = a0 + (a1 - a0) * j / (k - 1)
            out.append((p1[0] + d * math.cos(a), p1[1] + d * math.sin(a)))
    return out


def _cmap(name, t):
    lut = sc['cmaps'][name]
    t = min(max(float(t), 0.0), 1.0) * (len(lut) - 1)
    k = int(t)
    f = t - k
    a, b = lut[k], lut[min(k + 1, len(lut) - 1)]
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


def coil_index(tooth, upper):
    """series position of a phase-A coil (as axf_srm._electric numbers them): lower A+, lower A-, upper A+, upper A-"""
    return (2 if upper else 0) + (0 if tooth['polarity'] > 0 else 1)


def coil_object(tooth, z0, z1, upper, explode=0.0, colour_by=None, chevrons=False):
    """one coil wound round one stator tooth (the design's coil, mfv-10): a rounded loop offset from the tooth by the
    clearance, as wide as the coil window, as tall as the coil. Walls are banded per turn and top / bottom per
    layer, so a coil can be coloured turn by turn:
      colour_by None       the wire texture (stripes = turns, larger than life)
      colour_by f(l, t)    flat colour per (layer l, turn-in-layer t): outer wall = outer layer, inner wall = layer 0,
                           top = each layer's top turn, bottom = its bottom turn
    chevrons: arrows round the loop showing the direction of the current / E along the wire (polarity: + runs
    counter-clockwise seen from +z, as the section's coil-side signs give)"""
    mc = sc['machine']
    co = mc['coil']
    ri, ro, a = mc['r_inner_m'], mc['r_outer_m'], mc['tooth_arc_rad']
    t = math.tan(a / 2)
    poly = [(ri, -ri * t), (ro, -ro * t), (ro, ro * t), (ri, ri * t)]          # the tooth footprint, local frame
    d0, d1 = co['clearance_m'], co['clearance_m'] + co['width_m']
    nl, nt = max(int(co['layers']), 1), max(int(co['turns_per_layer']), 1)
    nl_t, nt_t = nl, nt                       # texture stripes (always the real counts)
    if not colour_by:                         # geometry bands only when colouring per turn; texture draws turns
        nl, nt = 1, 1
    c, s_ = math.cos(tooth['theta_c']), math.sin(tooth['theta_c'])
    dz = explode if upper else -explode

    def w(pt, z):
        return (pt[0] * c - pt[1] * s_, pt[0] * s_ + pt[1] * c, z + dz)
    conts = [_offset_contour(poly, d0 + (d1 - d0) * j / nl) for j in range(nl + 1)]
    cin, cout = conts[0], conts[-1]
    n = len(cin)
    per = [0.0]
    for i in range(1, n + 1):
        q0, q1 = cout[i - 1], cout[i % n]
        per.append(per[-1] + math.hypot(q1[0] - q0[0], q1[1] - q0[1]))
    pitch_z = (z1 - z0) / nt
    pitch_r = (d1 - d0) / nl
    tz_, tr_ = (z1 - z0) / nt_t, (d1 - d0) / nl_t     # one texture stripe per real turn / layer
    V, F, UV, COL = [], [], [], []

    def ring(cont, z, uv_fn, col):
        base = len(V)
        for i in range(n + 1):                 # closed with a duplicated seam vertex (clean UVs)
            V.append(w(cont[i % n], z))
            UV.append(uv_fn(i))
            COL.append(col)
        return base

    def band(cont_a, za, cont_b, zb, uva, uvb, col, flip):
        b0 = ring(cont_a, za, uva, col)
        b1 = ring(cont_b, zb, uvb, col)
        for i in range(n):
            f = (b0 + i, b0 + i + 1, b1 + i + 1, b1 + i)
            F.append(f[::-1] if flip else f)
    grey = (0.8, 0.45, 0.2)
    for cont, layer, flip in ((cout, nl - 1, False), (cin, 0, True)):       # walls, one band per turn
        for k in range(nt):
            za, zb = z0 + k * pitch_z, z0 + (k + 1) * pitch_z
            col = colour_by(layer, k) if colour_by else grey
            band(cont, za, cont, zb, lambda i, za=za: (per[i] / 0.004, (za - z0) / tz_),
                 lambda i, zb=zb: (per[i] / 0.004, (zb - z0) / tz_), col, flip)
    for z, tt, flip in ((z1, nt - 1, False), (z0, 0, True)):                 # top / bottom, one ring per layer
        for j in range(nl):
            col = colour_by(j, tt) if colour_by else grey
            band(conts[j], z, conts[j + 1], z, lambda i, j=j: (per[i] / 0.004, j * pitch_r / tr_),
                 lambda i, j=j: (per[i] / 0.004, (j + 1) * pitch_r / tr_), col, flip)
    img = os.path.join(os.path.dirname(SCENE), sc['wire_texture']) if sc.get('wire_texture') else None
    nm = 'coil-%s%s-%s-tooth%d' % (tooth['phase'], '+' if tooth['polarity'] > 0 else '-',
                                   'upper' if upper else 'lower', tooth['index'])
    ex = dict(part_kind='coil', phase=tooth['phase'], polarity=tooth['polarity'],
              energised=int(tooth['energised']), current_a=tooth['current_a'], turns=co['turns'],
              drawn_not_solved=int(not tooth['energised']))
    if colour_by:
        ob = mesh_obj('field-' + nm, V, F, colours=COL, extras=dict(ex, part_kind='coil-field'))
    else:
        ob = mesh_obj(nm, V, F, uvs=UV, image=img, flat=None if img else grey, extras=ex)
        if img:
            for nd in ob.active_material.node_tree.nodes:
                if nd.type == 'TEX_IMAGE':
                    nd.interpolation = 'Linear'
                    nd.extension = 'REPEAT'
    objs = [ob]
    if chevrons:
        sgn = 1 if tooth['polarity'] > 0 else -1
        L = per[-1]
        zc = 0.5 * (z0 + z1)
        l = 0.22 * (z1 - z0)
        CV, CF = [], []
        for q in range(8):
            target = L * (q + 0.5) / 8
            i = max(k for k in range(n) if per[k] <= target)
            pa, pb = cout[i], cout[(i + 1) % n]
            f = (target - per[i]) / max(per[i + 1] - per[i], 1e-12)
            px, py = pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f
            tx, ty = (pb[0] - pa[0]), (pb[1] - pa[1])
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = sgn * tx / tl, sgn * ty / tl
            nx, ny = (pb[1] - pa[1]) / tl, -(pb[0] - pa[0]) / tl           # outward normal (CCW contour)
            off = 0.0004
            bx, by = px + nx * off, py + ny * off
            tip = (bx + tx * l, by + ty * l)
            b1 = (bx - tx * l * 0.6, by - ty * l * 0.6)
            k0 = len(CV)
            CV += [w(tip, zc), w(b1, zc + 0.7 * l), w((bx, by), zc), w(b1, zc - 0.7 * l)]
            CF += [(k0, k0 + 1, k0 + 2), (k0, k0 + 2, k0 + 3)]
        objs.append(mesh_obj('field-chevrons-' + nm, CV, CF, colours=[(0.02, 0.02, 0.02)] * len(CV),
                             extras=dict(part_kind='coil-field', phase=tooth['phase'],
                                         meaning='direction of the current and of E along the wire')))
    # phase tag: a small coloured block on the outer end turn, top
    rt = ro + d1 + 0.0012
    tz = (z1 if upper else z0) + dz
    tg = 0.0016
    cx, cy = rt * c, rt * s_
    TV = [(cx + sx * tg, cy + sy * tg, tz + sz * tg) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    TF = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tag = mesh_obj('tag-' + nm, TV, TF, flat=PHASE_COLOURS.get(tooth['phase'], (0.5, 0.5, 0.5)),
                   extras=dict(part_kind='phase-tag', phase=tooth['phase']))
    anchor = (rt * c, rt * s_, 0.5 * (z0 + z1) + dz)
    return objs + [tag], anchor


def machine_objects(explode=0.0, electric=None, chevrons_all=False):
    """the machine as built (mfv-10 materials view): stator and rotor steel from the solved section (full radius),
    the design's coils on every tooth of both stators; explode > 0 opens the stators axially by that much.
    -> (objects, anchors {key: (xyz, text)})"""
    mc = sc['machine']
    objs, anchors = [], {}
    for o in part_objects('full'):
        if o.get('part_kind') == 'coil':
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        nm = o.name
        if explode and ('upper' in nm or 'lower' in nm):
            o.location.z += explode if 'upper' in nm else -explode
        objs.append(o)
    cz = [p for p in sc['parts'] if p['kind'] == 'coil']
    lo = next((p for p in cz if p['name'].endswith('lower')), None)
    up = next((p for p in cz if p['name'].endswith('upper')), None)
    teeth = [p for p in sc['parts'] if p['name'].startswith('stator-tooth-lower')]
    if lo is None and teeth:
        lo = dict(z0=teeth[0]['z0'], z1=teeth[0]['z0'] + mc['coil']['height_m'])
    t_up = [p for p in sc['parts'] if p['name'].startswith('stator-tooth-upper')]
    if up is None and t_up:
        up = dict(z0=t_up[0]['z1'] - mc['coil']['height_m'], z1=t_up[0]['z1'])
    el = sc.get('electric') or {}
    co = mc['coil']
    for tooth in mc['teeth']:
        for upper, zz in ((False, lo), (True, up)):
            fn, chev = None, False
            if electric and tooth['energised'] and el:
                if electric == 'V_wind':
                    N, nt = int(co['turns']), max(int(co['turns_per_layer']), 1)
                    kc = coil_index(tooth, upper)

                    def fn(l, t_, kc=kc, N=N, nt=nt):
                        k = min(l * nt + (t_ if l % 2 == 0 else nt - 1 - t_), N - 1)
                        return _cmap('plasma', (kc * N + k + 0.5) * el['volts_per_turn'] / el['bus_v'])
                elif electric == 'E_wire':
                    fn, chev = (lambda l, t_: _cmap('PuOr_r', 0.85)), True
                elif electric == 'p_cu':
                    fn = lambda l, t_: _cmap('inferno', 0.8)
            o2, anc = coil_object(tooth, zz['z0'], zz['z1'], upper, explode, colour_by=fn,
                                  chevrons=chev or chevrons_all)
            objs += o2
            anchors['coil-%s-%s-%d' % (tooth['phase'], 'upper' if upper else 'lower', tooth['index'])] = anc
    return objs, anchors


def _wrap(text, width=30):
    words, lines, cur = text.split(), [], ''
    for wd in words:
        if cur and len(cur) + 1 + len(wd) > width:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + ' ' + wd).strip()
    lines.append(cur)
    return '\n'.join(lines)


def machine_coils_for_glb():
    """realtime tier (mfv-10): the design's coils on every tooth (wire-textured; the turns are the texture, so the
    geometry stays light) as 'machine/' nodes, and one empty per part kind carrying a label for the viewer"""
    mc = sc['machine']
    out = []
    cz = [p for p in sc['parts'] if p['kind'] == 'coil']
    lo = next((p for p in cz if p['name'].endswith('lower')), None)
    up = next((p for p in cz if p['name'].endswith('upper')), None)
    if lo is None or up is None:
        return out
    for tooth in mc['teeth']:
        for upper, zz in ((False, lo), (True, up)):
            o2, anc = coil_object(tooth, zz['z0'], zz['z1'], upper)
            for o in o2:
                o.name = 'machine/' + o.name
            out += o2
    mats = mc.get('materials') or {}
    ro = mc['r_outer_m']
    for key, text, xyz in (('stator', 'stator: %s' % mats.get('stator', 'steel'), (ro, 0, 0.018)),
                           ('rotor', 'rotor: %s' % mats.get('rotor', 'steel'), (ro, 0, 0.0)),
                           ('coil', 'coils: %s' % mats.get('coil', 'copper'), (ro + 0.004, 0, -0.01))):
        e = bpy.data.objects.new('machine/label-' + key, None)
        bpy.context.scene.collection.objects.link(e)
        e.location = xyz
        e['label'] = text
        e['part_kind'] = key
        out.append(e)
    return out


def label_objects(items, cam, R, size=None):
    """billboard labels with leader lines. items: [(anchor xyz, text)]; placed outside the motor silhouette, left
    or right of it by the anchor's side in the camera view, spread so they do not overlap"""
    from mathutils import Vector
    size = size or 0.07 * R
    cm = cam.matrix_world
    right = (cm.to_3x3() @ Vector((1, 0, 0))).normalized()
    up = (cm.to_3x3() @ Vector((0, 1, 0))).normalized()
    fwd = (cm.to_3x3() @ Vector((0, 0, -1))).normalized()
    sides = {-1: [], 1: []}
    order = sorted(((Vector(a).dot(right), Vector(a), text) for a, text in items), key=lambda x: x[0])
    half = len(order) // 2
    for k, (_, av, text) in enumerate(order):         # the left half of the anchors label on the left
        sides[-1 if k < half else 1].append((av.dot(up), av, _wrap(text)))
    objs = []
    mat_t = bpy.data.materials.new('label-text')
    mat_t.use_nodes = True
    b = mat_t.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1)
    b.inputs['Emission'].default_value = (0.02, 0.02, 0.02, 1)
    mat_t.diffuse_color = (0.02, 0.02, 0.02, 1)
    mat_b = bpy.data.materials.new('label-back')
    mat_b.use_nodes = True
    b = mat_b.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (1, 1, 1, 1)
    b.inputs['Emission'].default_value = (1, 1, 1, 1)
    b.inputs['Emission Strength'].default_value = 0.9
    mat_b.diffuse_color = (1, 1, 1, 1)
    for sx, lst in sides.items():
        lst.sort(key=lambda x: -x[0])
        ys, last = [], None
        for y, _, tx_ in lst:                               # spread top-down, no two boxes overlapping
            hh = (tx_.count('\n') + 1) * 1.25 * size + 0.8 * size
            yy = y if last is None else min(y, last - hh)
            last_h = hh
            ys.append(yy)
            last = yy
        if ys and ys[-1] < -1.3 * R:                        # pushed off the bottom: shift the column up
            k = -1.3 * R - ys[-1]
            ys = [v + k for v in ys]
        for (y, av, text), yy in zip(lst, ys):
            depth = av.dot(fwd)
            pos = right * (sx * 1.2 * R) + up * yy + fwd * depth
            cu = bpy.data.curves.new('label', 'FONT')
            cu.body = text
            cu.size = size
            cu.align_x = 'LEFT' if sx > 0 else 'RIGHT'
            cu.align_y = 'CENTER'
            to = bpy.data.objects.new('label-' + text[:24], cu)
            bpy.context.scene.collection.objects.link(to)
            to.location = pos
            to.rotation_mode = 'QUATERNION'
            to.rotation_quaternion = cm.to_quaternion()
            cu.materials.append(mat_t)
            bpy.context.view_layer.update()
            w_, h_ = to.dimensions.x, to.dimensions.y
            pad = 0.3 * size
            x0 = 0 - pad if sx > 0 else -w_ - pad
            x1 = w_ + pad if sx > 0 else pad
            BV = [(x0, -h_ / 2 - pad, -0.0004), (x1, -h_ / 2 - pad, -0.0004), (x1, h_ / 2 + pad, -0.0004),
                  (x0, h_ / 2 + pad, -0.0004)]
            bg = mesh_obj('label-bg-' + text[:20], BV, [(0, 1, 2, 3)])
            bg.data.materials.clear()
            bg.data.materials.append(mat_b)
            bg.parent = to
            # leader: a thin ribbon from the anchor to the label edge, facing the camera
            end = pos - right * (sx * 0.15 * size)
            dv = end - av
            nrm = dv.cross(fwd).normalized() * 0.04 * size
            LV = [av - nrm, av + nrm, end + nrm, end - nrm]
            ld = mesh_obj('label-leader-' + text[:16], [tuple(v) for v in LV], [(0, 1, 2, 3)])
            ld.data.materials.clear()
            ld.data.materials.append(mat_t)
            dot = 0.06 * size
            DV = [tuple(av + right * dx * dot + up * dy * dot) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            dd = mesh_obj('label-dot-' + text[:16], DV, [(0, 1, 2, 3)])
            dd.data.materials.clear()
            dd.data.materials.append(mat_t)
            objs += [to, bg, ld, dd]
    return objs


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
    if sc.get('machine'):
        objs += machine_coils_for_glb()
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
