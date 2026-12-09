"""
@module materialsScience.solenoid_study_export

The solenoid actuator study as a browser-ready package (Claude; consumer: Codex's Polari D3/Three views and Blender).
Dustin's end goal: the study runs in Polari in the web browser. Blender is the first renderer, not the format of
record. So the producer exports, per case and core:

  study.json   the authoritative study manifest: parts with stable refs, roles, materials, region ids and exact
               axisymmetric geometry (m) at rest; winding; motion axis, q unit and the ONE mm -> m conversion; every
               file with sha256 (series, field manifests AND their VTUs, derived loads, thermal curve, glb); the
               static-field vs transient modes; corrected labels; the fails-hot result; validity and scope.
  study.glb    glTF 2.0 binary (three.js GLTFLoader, Blender's glTF importer): one node per part, node name = the
               part's id, extras = {partRef, role, regionId, material, moving, rect}; each part a revolved solid
               (flat-shaded lathe of its (r, z) rectangle). The recorded plunger travel q(t) of the nominal series is
               a glTF animation (translation keyframes, LINEAR, the series' own times; no resampling, no new motion
               solve). Coordinates stay in the study frame (metres, axis +z) under one root node whose rotation
               (-90 deg about x) maps study +z to glTF +y (glTF is y-up): the only axis conversion.

Cross-checks (the translation must be provable, not assumed):
  - geometry vs the field files: every region's (r, z) extent in each VTU equals the manifest rectangle at that
    sample's plunger offset (plunger moved by +x). This is how the HISTORICAL geometry of an already-run case is
    established: rebuilt from the producer spec, then confirmed against what was actually solved.
  - glb vs manifest: re-read the written glb and compare every node's world bounding box with its rectangle, and
    the animation keys with the series q.
  - compare_glb(a, b): per-part world bounding boxes of two glTF files (e.g. this one vs Blender's export of
    Codex's scene) - the renderer-parity check.

Nothing here recomputes physics. Hashes of existing files are recomputed and compared with the producer's summary.
"""
import hashlib
import json
import math
import os
import struct

FORMAT = 'polari-solenoid-study/1'
GLTF_ROOT_ROTATION = [-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5)]     # quaternion xyzw: study +z -> glTF +y
SEGMENTS = 96
PRODUCER_MODULES = ('materialsScience/solenoid_actuator_case.py', 'materialsScience/solenoid_frame_compare.py',
                    'materialsScience/engines/solenoid_actuator.py', 'materialsScience/engines/lookup_tables.py',
                    'materialsScience/engines/fem_axisym_magnetostatic_nl.py', 'materialsScience/engines/bh_curves.py',
                    'materialsScience/engines/winding_thermal.py', 'materialsScience/engines/eddy_lumped.py',
                    'materialsScience/solenoid_study_export.py')

#: Corrections to labels in series files written before 2026-12-06 (the files are kept byte-identical: hashed).
LABEL_CORRECTIONS = [
    {'was': 'saturating magnetics (anhysteretic B-H curves, no hysteresis or eddy loss)',
     'now': 'saturating magnetics (anhysteretic B-H curves, no hysteresis loss; eddy currents: see the eddy label)',
     'why': 'the B-H curves carry no eddy loss, but the transient adds iron eddy currents by a fitted network when '
            'eddyNetworkInTransient is true'},
    {'was': 'None', 'now': None,
     'why': 'an empty thermal-source label was written as the string None; drop it'},
    {'was': "units.drive = 'N'", 'now': "drive = magnetic actuating force on the plunger along +q (= force_N), N",
     'why': "'drive' keeps the mech motion-series meaning (the actuating force), not the electrical drive; the "
            'electrical drive is voltage_V / current_A and electricalDrive'},
    {'was': "summary honesty label 'no core eddy currents in the transient'",
     'now': 'iron eddy currents in the transient from a fitted passive network (linear harmonic solves); '
            'magnetostatic field files carry no eddy currents',
     'why': 'the summary label was not updated when the eddy network was added'}]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _framework_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ------------------------------------------------------------------ parts and geometry

def study_parts(spec, core):
    """Parts of one case at rest (plunger offset 0): [{id, partRef, role, displayName, regionId, moving, material,
    rect {r0, r1, z0, z1} m}]. Region ids follow solenoid_actuator_case (0 air, 1 coil, 2 plunger, 3.. frame)."""
    g = spec['geometry']
    c, p = g['coil'], g['plunger']
    core_mat = {'name': core['name'], 'bh': core.get('bh') if spec.get('magnetics') == 'saturating' else None,
                'mu_r': core.get('mu_r'), 'source': core.get('source')}
    parts = [
        {'id': 'coil', 'partRef': c.get('part_ref') or 'fixture:solenoid-demo/coil', 'role': 'coil',
         'displayName': 'coil winding (%d turns, copper wire)' % spec['winding']['turns'], 'regionId': 1,
         'moving': False,
         'material': {'name': 'copper magnet wire (winding envelope, fill included)', 'source': 'winding spec'},
         'rect': {'r0': c['r_inner_m'], 'r1': c['r_outer_m'], 'z0': c['z0_m'], 'z1': c['z0_m'] + c['length_m']},
         'note': 'the winding envelope: wires, enamel and voids smeared into one region (uniform current density)'},
        {'id': 'plunger', 'partRef': p.get('part_ref') or 'fixture:solenoid-demo/plunger', 'role': 'armature',
         'displayName': 'plunger (moving armature)', 'regionId': 2, 'moving': True, 'material': core_mat,
         'rect': {'r0': 0.0, 'r1': p['radius_m'], 'z0': p['top_at_rest_m'] - p['length_m'], 'z1': p['top_at_rest_m']},
         'note': 'moves along +z by q; at rest its top is at the coil bottom'}]
    roles = {'return-sleeve': ('frame', 'return sleeve (outer flux return)'),
             'upper-cap': ('frame', 'upper cap (end plate)'),
             'pole': ('frame', 'pole piece (fixed stop face for the plunger)'),
             'lower-return-washer': ('frame', 'lower return washer (provisional fixture part)')}
    for i, f in enumerate(g.get('frame') or ()):
        role, name = roles.get(f['id'], ('frame', f['id']))
        mat = core_mat if f.get('material', 'core') == 'core' else dict(f['material'])
        note = ''
        if f['id'] == 'lower-return-washer':
            note = ('PROVISIONAL fixture fact, not a design requirement (Codex 2026-12-06): the plunger leaves the '
                    'washer bore after ~10 mm of travel, so the lower return path becomes an axial air gap')
        parts.append({'id': f['id'], 'partRef': f.get('part_ref') or 'fixture:%s/%s' % (spec['name'], f['id']),
                      'role': role, 'displayName': name, 'regionId': 3 + i, 'moving': False, 'material': mat,
                      'rect': {k: float(f[k]) for k in ('r0', 'r1', 'z0', 'z1')}, 'note': note})
    return parts


def _rect_at(part, x):
    r = dict(part['rect'])
    if part['moving']:
        r['z0'] += x
        r['z1'] += x
    return r


def check_fields_geometry(parts, field_manifests, positions_m, tol=1e-9):
    """Every region's (r, z) extent in each field VTU vs the part rectangle at that sample's offset.
    -> {'ok', 'worstM', 'checked', 'problems'}"""
    import meshio
    import numpy as np
    by_region = {p['regionId']: p for p in parts if p.get('regionId') is not None}
    worst, checked, problems = 0.0, 0, []
    for mpath in field_manifests:
        with open(mpath) as f:
            man = json.load(f)
        smp = man.get('sample') or {}
        x = smp.get('plunger_offset_m')
        if x is None:
            x = float(positions_m[int(man['step'])])
        mesh = meshio.read(os.path.join(os.path.dirname(mpath), man['file']))
        pts = np.asarray(mesh.points)
        tri = np.vstack([b.data for b in mesh.cells if b.type == 'triangle'])
        rid = np.concatenate([np.asarray(d).ravel() for d in mesh.cell_data['region_id']])
        for reg, part in by_region.items():
            sel = tri[rid == reg]
            if not len(sel):
                problems.append('%s: region %d (%s) has no cells' % (man['name'], reg, part['id']))
                continue
            p = pts[np.unique(sel)]
            got = {'r0': p[:, 0].min(), 'r1': p[:, 0].max(), 'z0': p[:, 1].min(), 'z1': p[:, 1].max()}
            want = _rect_at(dict(part, rect=part.get('physicsRect') or part['rect']), x)
            d = max(abs(got[k] - want[k]) for k in got)
            worst = max(worst, d)
            checked += 1
            if d > tol:
                problems.append('%s: %s extent %s != manifest %s (x = %g m)'
                                % (man['name'], part['id'], {k: round(v, 9) for k, v in got.items()}, want, x))
    return {'ok': not problems and checked > 0, 'worstM': worst, 'checked': checked, 'problems': problems[:20]}


# ------------------------------------------------------------------ glTF

def lathe(rect, segments=SEGMENTS, sweep=None):
    """Flat-shaded solid of revolution of an (r, z) rectangle about z: (positions [n][3], normals, indices).
    sweep (a0, a1) rad: a partial revolution closed by two radial end faces (a slot cut through a flange)."""
    r0, r1, z0, z1 = rect['r0'], rect['r1'], rect['z0'], rect['z1']
    pos, nor, idx = [], [], []
    a_lo, a_hi = sweep if sweep else (0.0, 2 * math.pi)
    angles = [a_lo + (a_hi - a_lo) * k / segments for k in range(segments + 1)]

    def quad(a, b, c, d, n):
        base = len(pos)
        for v in (a, b, c, d):
            pos.append(v)
            nor.append(n)
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    for k in range(segments):
        a0, a1 = angles[k], angles[k + 1]
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        am = 0.5 * (a0 + a1)
        nr = (math.cos(am), math.sin(am), 0.0)
        quad((r1 * c0, r1 * s0, z0), (r1 * c1, r1 * s1, z0), (r1 * c1, r1 * s1, z1), (r1 * c0, r1 * s0, z1), nr)
        if r0 > 0:
            quad((r0 * c1, r0 * s1, z0), (r0 * c0, r0 * s0, z0), (r0 * c0, r0 * s0, z1), (r0 * c1, r0 * s1, z1),
                 (-nr[0], -nr[1], 0.0))
        # top (+z) and bottom (-z) annuli (a disc when r0 = 0: the inner edge collapses to the axis)
        quad((r0 * c0, r0 * s0, z1), (r1 * c0, r1 * s0, z1), (r1 * c1, r1 * s1, z1), (r0 * c1, r0 * s1, z1),
             (0.0, 0.0, 1.0))
        quad((r0 * c1, r0 * s1, z0), (r1 * c1, r1 * s1, z0), (r1 * c0, r1 * s0, z0), (r0 * c0, r0 * s0, z0),
             (0.0, 0.0, -1.0))
    if sweep:                                   # the two cut faces
        for a, sgn in ((a_lo, -1.0), (a_hi, 1.0)):
            c, sn = math.cos(a), math.sin(a)
            n = (-sn * sgn, c * sgn, 0.0)
            pts = [(r0 * c, r0 * sn, z0), (r1 * c, r1 * sn, z0), (r1 * c, r1 * sn, z1), (r0 * c, r0 * sn, z1)]
            quad(*(pts if sgn > 0 else pts[::-1]), n)
    return pos, nor, idx


ROLE_COLOURS = {'coil': [0.80, 0.45, 0.15, 1.0], 'armature': [0.55, 0.60, 0.68, 1.0], 'frame': [0.35, 0.37, 0.40, 1.0],
                'spool': [0.92, 0.90, 0.82, 1.0], 'wire': [0.85, 0.50, 0.20, 1.0], 'stator': [0.35, 0.37, 0.40, 1.0]}


def build_glb(parts, path, animation=None, scene_extras=None, segments=SEGMENTS):
    """Write a glTF 2.0 binary. animation: {'node': part id, 'times_s': [...], 'offsets_m': [...] along +z,
    'name': str, 'extras': {...}} -> translation keyframes on that node (LINEAR)."""
    import numpy as np
    bin_parts, views, accessors, meshes, nodes, materials = [], [], [], [], [], []
    offset = [0]

    def add_view(arr, target=None):
        data = arr.tobytes()
        pad = (-len(data)) % 4
        views.append(dict({'buffer': 0, 'byteOffset': offset[0], 'byteLength': len(data)},
                          **({'target': target} if target else {})))
        bin_parts.append(data + b'\0' * pad)
        offset[0] += len(data) + pad
        return len(views) - 1

    def add_accessor(arr, ctype, typ, target=None, minmax=False):
        v = add_view(arr, target)
        acc = {'bufferView': v, 'componentType': ctype, 'count': int(arr.shape[0]), 'type': typ}
        if minmax:
            a2 = arr.reshape(arr.shape[0], -1)
            acc['min'] = [float(x) for x in a2.min(axis=0)]
            acc['max'] = [float(x) for x in a2.max(axis=0)]
        accessors.append(acc)
        return len(accessors) - 1

    role_mat = {}
    for role, rgba in ROLE_COLOURS.items():
        materials.append({'name': role, 'pbrMetallicRoughness': {'baseColorFactor': rgba, 'metallicFactor': 0.6,
                                                                 'roughnessFactor': 0.5},
                          'extras': {'meaning': 'display colour by part role; colours never assign material'}})
        role_mat[role] = len(materials) - 1
    child_ids, node_of = [], {}
    keep = ('partRef', 'role', 'displayName', 'regionId', 'moving', 'material', 'rect', 'note', 'parent', 'features',
            'magnetic', 'kind')
    for part in parts:
        if part.get('kind') == 'group':           # a sub-assembly node (no mesh); children attach below
            nodes.append({'name': part['id'], 'extras': {k: part[k] for k in keep if k in part}})
            node_of[part['id']] = len(nodes) - 1
            continue
        if part.get('mesh'):
            p, n, ix, mode = part['mesh']
        else:
            (p, n, ix), mode = lathe(part['rect'], segments), 4
        pa = np.asarray(p, dtype=np.float32)
        attrs = {'POSITION': add_accessor(pa, 5126, 'VEC3', 34962, True)}
        if n is not None:
            attrs['NORMAL'] = add_accessor(np.asarray(n, dtype=np.float32), 5126, 'VEC3', 34962)
        prim = {'attributes': attrs, 'mode': mode, 'material': role_mat.get(part['role'], 0)}
        if ix is not None:
            prim['indices'] = add_accessor(np.asarray(ix, dtype=np.uint32), 5125, 'SCALAR', 34963)
        meshes.append({'name': part['id'], 'primitives': [prim]})
        nodes.append({'name': part['id'], 'mesh': len(meshes) - 1, 'translation': [0.0, 0.0, 0.0],
                      'extras': {k: part[k] for k in keep if k in part}})
        node_of[part['id']] = len(nodes) - 1
    for part in parts:                            # hierarchy: parent ids that are nodes, else the root
        i = node_of[part['id']]
        par = part.get('parent')
        if par in node_of and par != part['id']:
            nodes[node_of[par]].setdefault('children', []).append(i)
        else:
            child_ids.append(i)
    nodes.append({'name': 'study-frame', 'rotation': GLTF_ROOT_ROTATION, 'children': child_ids,
                  'extras': {'meaning': 'children are in the study frame (metres, axis +z, r in the x-y plane); this '
                                        'rotation maps study +z to glTF +y (y-up). The only axis conversion.'}})
    root = len(nodes) - 1
    anims = []
    if animation:
        t = np.asarray(animation['times_s'], dtype=np.float32)
        tr = np.zeros((len(t), 3), dtype=np.float32)
        tr[:, 2] = np.asarray(animation['offsets_m'], dtype=np.float32)
        a_in = add_accessor(t, 5126, 'SCALAR', None, True)
        a_out = add_accessor(tr, 5126, 'VEC3')
        anims.append({'name': animation.get('name', 'recorded'), 'samplers': [
            {'input': a_in, 'output': a_out, 'interpolation': 'LINEAR'}],
            'channels': [{'sampler': 0, 'target': {'node': node_of[animation['node']], 'path': 'translation'}}],
            'extras': animation.get('extras', {})})
    binary = b''.join(bin_parts)
    gltf = {'asset': {'version': '2.0', 'generator': 'Polari materialsScience.solenoid_study_export'},
            'scene': 0, 'scenes': [{'name': 'solenoid study', 'nodes': [root], 'extras': scene_extras or {}}],
            'nodes': nodes, 'meshes': meshes, 'materials': materials, 'accessors': accessors,
            'bufferViews': views, 'buffers': [{'byteLength': len(binary)}]}
    if anims:
        gltf['animations'] = anims
    js = json.dumps(gltf, separators=(',', ':')).encode()
    js += b' ' * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack('<II', len(binary), 0x004E4942))
        f.write(binary)
    return path


def read_glb(path):
    """-> (gltf dict, binary bytes)"""
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, total = struct.unpack_from('<III', data, 0)
    if magic != 0x46546C67 or ver != 2:
        raise ValueError('not a glTF 2.0 binary')
    pos, js, binary = 12, None, b''
    while pos < total:
        ln, typ = struct.unpack_from('<II', data, pos)
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == 0x4E4F534A:
            js = json.loads(chunk.decode())
        elif typ == 0x004E4942:
            binary = chunk
        pos += 8 + ln
    return js, binary


def _accessor(gltf, binary, i):
    import numpy as np
    acc = gltf['accessors'][i]
    view = gltf['bufferViews'][acc['bufferView']]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[acc['componentType']]
    width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[acc['type']]
    start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = view.get('byteStride')
    item = np.dtype(dt).itemsize * width
    if stride and stride != item:
        raw = np.frombuffer(binary, dtype=np.uint8, count=stride * acc['count'], offset=start)
        raw = raw.reshape(acc['count'], stride)[:, :item].copy()
        return np.frombuffer(raw.tobytes(), dtype=dt).reshape(acc['count'], width)
    return np.frombuffer(binary, dtype=dt, count=acc['count'] * width, offset=start).reshape(acc['count'], width)


def _quat_matrix(q):
    import numpy as np
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _local(node):
    import numpy as np
    m = np.eye(4)
    if 'matrix' in node:
        return np.asarray(node['matrix'], float).reshape(4, 4).T          # glTF matrices are column-major
    s = np.diag(list(node.get('scale', [1, 1, 1])) + [1])
    r = np.eye(4)
    r[:3, :3] = _quat_matrix(node.get('rotation', [0, 0, 0, 1]))
    m[:3, 3] = node.get('translation', [0, 0, 0])
    return m @ r @ s


def world_boxes(path, key='name'):
    """{node name (or extras[key]) : (min xyz, max xyz) in glTF world coordinates} for every node with a mesh."""
    import numpy as np
    gltf, binary = read_glb(path)
    out = {}
    nodes = gltf['nodes']

    def walk(i, parent):
        node = nodes[i]
        m = parent @ _local(node)
        if 'mesh' in node:
            pts = np.vstack([_accessor(gltf, binary, pr['attributes']['POSITION'])
                             for pr in gltf['meshes'][node['mesh']]['primitives']]).astype(float)
            w = (m[:3, :3] @ pts.T).T + m[:3, 3]
            name = node.get('extras', {}).get(key) if key != 'name' else node.get('name')
            out[name or node.get('name')] = (w.min(axis=0), w.max(axis=0))
        for c in node.get('children', ()):
            walk(c, m)
    for r in gltf['scenes'][gltf.get('scene', 0)]['nodes']:
        walk(r, np.eye(4))
    return out


def compare_glb(path_a, path_b, key='name', tol_m=1e-4):
    """Renderer parity: per-part world bounding boxes of two glTF files, matched by node name (or extras[key]).
    -> {'ok', 'worstM', 'parts': {name: max abs difference m}, 'onlyIn': {...}}"""
    a, b = world_boxes(path_a, key), world_boxes(path_b, key)
    parts, worst = {}, 0.0
    for name in sorted(set(a) & set(b)):
        d = float(max(abs(a[name][0] - b[name][0]).max(), abs(a[name][1] - b[name][1]).max()))
        parts[name] = d
        worst = max(worst, d)
    only = {'a': sorted(set(a) - set(b)), 'b': sorted(set(b) - set(a))}
    return {'ok': bool(parts) and worst <= tol_m and not only['a'] and not only['b'], 'worstM': worst,
            'parts': parts, 'onlyIn': only, 'tolM': tol_m}


def check_glb(path, parts, series_rows=None, tol=1e-6):
    """The written glb against the manifest: each node's world box vs its revolved rectangle (study z -> glTF y,
    study y -> glTF -z), and the animation keys vs the series q (mm -> m)."""
    import numpy as np
    boxes = world_boxes(path)
    worst, problems = 0.0, []
    for p in parts:
        if p.get('regionId') is None or not p.get('rect'):
            continue                       # groups, the spool (slotted flange) and the wire line: display only
        r = p['rect']
        want_min = np.array([-r['r1'], r['z0'], -r['r1']])
        want_max = np.array([r['r1'], r['z1'], r['r1']])
        if p['id'] not in boxes:
            problems.append('node %s missing' % p['id'])
            continue
        lo, hi = boxes[p['id']]
        d = float(max(abs(lo - want_min).max(), abs(hi - want_max).max()))
        worst = max(worst, d)
        if d > tol:
            problems.append('%s box differs by %.3g m' % (p['id'], d))
    anim_err = None
    if series_rows is not None:
        gltf, binary = read_glb(path)
        an = gltf['animations'][0]
        smp = an['samplers'][0]
        t = _accessor(gltf, binary, smp['input'])[:, 0]
        v = _accessor(gltf, binary, smp['output'])
        q = np.array([row['q'] for row in series_rows]) / 1000.0
        ts = np.array([row['t_s'] for row in series_rows])
        anim_err = float(max(abs(v[:, 2] - q).max(), abs(t - ts).max())) if len(t) == len(q) else float('inf')
        if not anim_err <= 1e-6:                     # float32 storage: ~1e-8 m on 0.04 m, ~1e-6 s on 10 s
            problems.append('animation keys differ from the series (%.3g)' % anim_err)
    return {'ok': not problems, 'worstBoxM': worst, 'animationMaxErr': anim_err, 'problems': problems}


# ------------------------------------------------------------------ the study manifest

def _spool_thermal(spec, case_dir, core_name):
    """Printed (FDM) spool vs the steady winding hot spot (solenoid_spool_fdm.thermal_verdict); None otherwise."""
    sp = (((spec or {}).get('generated') or {}).get('params') or {}).get('spool') or {}
    if sp.get('kind') != 'fdm':
        return None
    from materialsScience.solenoid_spool_fdm import thermal_verdict
    path = os.path.join(case_dir, core_name, 'thermal-long-run.json')
    if not os.path.exists(path):
        return {'ok': None, 'why': 'no thermal-long-run.json (run without the thermal network)'}
    lr = json.load(open(path))
    v = thermal_verdict(sp, lr['hot_spot_K'][-1], lr['winding_mean_K'][-1])
    v['meaning'] = ('the printed %s spool stays below its heat deflection temperature at the steady duty-cycle hot '
                    'spot' % sp['material'] if v['ok'] else
                    'the printed %s spool would SOFTEN in steady operation: the winding hot spot (%.1f C) is above its '
                    'heat deflection temperature (%.0f C); change the duty / drive or the spool polymer'
                    % (sp['material'], v.get('spoolFaceC', float('nan')), v.get('limitC', float('nan'))))
    return v


def export_study(spec, case_dir, core_name, out_dir=None, summary=None):
    """Write study.json + study.glb for one case/core from a finished run_case output directory (case_dir =
    <out_dir>/<case>). The spec must be the one the run used: its geometry is CHECKED against the field files and
    the export refuses on any mismatch. -> {'ok', 'study', 'glb', 'checks', 'error'}"""
    summary = summary or json.load(open(os.path.join(case_dir, 'summary.json')))
    if spec is None:                     # runs since 2026-12-06 write the spec they used next to the summary
        sp = os.path.join(case_dir, 'spec.json')
        if not os.path.exists(sp):
            return {'ok': False, 'error': 'no spec given and %s absent (older run: pass the rebuilt spec)' % sp}
        spec = json.load(open(sp))
    core = next((c for c in spec['cores'] if c['name'] == core_name), None)
    if core is None or core_name not in summary['cores']:
        return {'ok': False, 'error': 'core %r not in the spec and summary' % core_name}
    cs = summary['cores'][core_name]
    cdir = os.path.join(case_dir, core_name)
    out_dir = out_dir or cdir
    os.makedirs(out_dir, exist_ok=True)
    display = None
    if spec.get('generated'):              # a design from the reusable generator: its full sub-part tree
        from materialsScience.solenoid_geometry import study_parts_generated
        parts, display, gen = study_parts_generated(spec, core)
    else:
        parts = study_parts(spec, core)
    fdir = os.path.join(cdir, 'fields')
    manifests = sorted(os.path.join(fdir, f) for f in os.listdir(fdir) if f.endswith('.json')) \
        if os.path.isdir(fdir) else []
    geo = check_fields_geometry(parts, manifests, spec['positions_m'])
    if manifests and not geo['ok']:
        return {'ok': False, 'error': 'the spec geometry does not match the solved fields', 'checks': {'geometry': geo}}
    series_path = os.path.join(cdir, 'series-nominal.json')
    series = json.load(open(series_path))
    # files: recompute every hash, compare with the producer's summary record
    recorded = {f['path']: f['sha256'] for f in summary.get('files', ()) if f.get('path')}
    files, mismatched = [], []

    def add(path, kind, extra=None):
        h = sha256(path)
        rec = recorded.get(path)
        if rec and rec != h:
            mismatched.append(path)
        files.append(dict({'kind': kind, 'path': os.path.abspath(path), 'sha256': h,
                           'recordedSha256Matches': (rec == h) if rec else None}, **(extra or {})))
    add(series_path, 'series', {'rows': len(series['rows']), 'unitsOf': 'series.units'})
    statics = []
    for m in manifests:
        man = json.load(open(m))
        smp = man.get('sample') or {}
        x = smp.get('plunger_offset_m')
        if x is None:
            x = float(spec['positions_m'][int(man['step'])])
        cur = smp.get('coil_current_A')
        if cur is None:
            cur = float(cs['fieldResults'][0].get('current_A')) if cs.get('fieldResults') and \
                cs['fieldResults'][0].get('current_A') is not None else None
        add(m, 'field-manifest', {'name': man['name']})
        add(os.path.join(fdir, man['file']), 'field-vtu', {'name': man['name']})
        statics.append({'name': man['name'], 'mode': 'static-field', 'plungerOffsetM': float(x),
                        'plungerOffsetMm': float(x) * 1000.0, 'positionIndex': int(man['step']),
                        'coilCurrentA': cur, 'quantities': [f['name'] for f in man['fields']],
                        'manifest': os.path.abspath(m)})
    ddir = os.path.join(cdir, 'derived')
    if os.path.isdir(ddir):
        for f in sorted(os.listdir(ddir)):
            add(os.path.join(ddir, f), 'derived-load', {'name': f})
    tpath = os.path.join(cdir, 'thermal-long-run.json')
    if os.path.exists(tpath):
        add(tpath, 'thermal-curve')
    # field current: the saturating case solved at V/R (nominal), machine-readable from the spec
    w = summary.get('winding') or {}
    dv = spec['drive']
    i_ss = float(dv['value']) / float(w['R_ohm']) if dv.get('kind') == 'voltage' and w.get('R_ohm') else None
    for s in statics:
        if s['coilCurrentA'] is None:
            s['coilCurrentA'] = i_ss if spec.get('magnetics') == 'saturating' else 1.0
    ts = cs.get('thermalSettling') or {}
    hot = ts.get('hotPullIn') or {}
    pulls_cold = (cs.get('summary') or {}).get('pullInTimeS') is not None
    fails_hot = pulls_cold and bool(hot) and hot.get('atSteadyPullInS') is None
    eddy_in = bool(spec.get('eddy')) and bool(cs.get('eddyNetwork'))
    labels = [lb for lb in series.get('honesty_labels', []) if lb not in ('None', None)]
    labels = [LABEL_CORRECTIONS[0]['now'] if lb == LABEL_CORRECTIONS[0]['was'] else lb for lb in labels]
    case = summary['case']
    study_ref = 'study:%s:%s' % (case, core_name)
    glb_path = os.path.join(out_dir, 'study.glb')
    rows = series['rows']
    build_glb(display or parts, glb_path, animation={
        'node': 'plunger', 'times_s': [r['t_s'] for r in rows], 'offsets_m': [r['q'] / 1000.0 for r in rows],
        'name': 'recorded plunger travel (series-nominal)',
        'extras': {'source': os.path.abspath(series_path), 'sourceSha256': sha256(series_path),
                   'conversion': 'translation z [m] = q [mm] / 1000', 'mode': 'transient-playback',
                   'meaning': 'recorded rows of the nominal transient; keys at the series times, no resampling'}},
        scene_extras={'studyRef': study_ref, 'case': case, 'core': core_name, 'units': 'm',
                      'warnings': (['DOES NOT PULL IN even at ambient: the plunger never leaves rest (magnetic force '
                                    'at rest below the spring preload)'] if not pulls_cold else
                                   ['FAILS HOT: at the steady winding temperature this design does not pull in; the '
                                    'cold playback is not sustained operation'] if fails_hot else [])})
    gl = check_glb(glb_path, parts, rows)
    if not gl['ok']:
        return {'ok': False, 'error': 'glb check failed', 'checks': {'geometry': geo, 'glb': gl}}
    root = _framework_root()
    producer = [{'path': p, 'sha256': sha256(os.path.join(root, p))} for p in PRODUCER_MODULES
                if os.path.exists(os.path.join(root, p))]
    g = spec['geometry']
    study = {
        'format': FORMAT, 'studyRef': study_ref, 'case': case, 'core': core_name,
        'subject': 'solenoid linear actuator (demo design, not a real part): coil, moving plunger%s'
                   % (' and iron frame' if g.get('frame') else ', no frame (open magnetic circuit)'),
        'purpose': 'engine demonstration of the woven chain: magnetostatic field table -> transient circuit + '
                   'motion + thermal; renders and replays must not be read as a validated product',
        'assembly': ({'ref': gen['ref'] + '/assembly', 'name': gen['params']['title'],
                      'generator': {'module': 'materialsScience.solenoid_geometry', 'design': gen['design'],
                                    'params': gen['params'], 'windingModel': spec['generated'].get('winding_model'),
                                    'winding': {k: gen['winding'][k] for k in ('style', 'nLayers', 'turnsPerFullLayer',
                                                                               'build_m', 'length_m', 'R_ohm_20C',
                                                                               'fill_cu_pack', 'fill_cu_window')},
                                    'derived': gen['derived']},
                      'children': [p['partRef'] for p in parts if p.get('parent') == 'assembly'],
                      'rowsExist': False,
                      'note': 'generated refs (gen:solenoid/<design>/<part>): the part tree is reproducible from '
                              'generator.params; no part rows exist yet'} if display is not None else
                     {'ref': 'fixture:%s/assembly' % case, 'name': '%s assembly' % case,
                      'children': [p['partRef'] for p in parts],
                      'rowsExist': False, 'note': 'fixture refs: no part rows exist yet; a part row replaces its '
                                                  'fixture ref without changing the geometry'}),
        'parts': parts,
        'regions': {'0': {'name': 'air (background)', 'partRef': ''},
                    **{str(p['regionId']): {'name': p['id'], 'partRef': p['partRef']} for p in parts
                       if p.get('regionId') is not None}},
        'winding': {'turns': spec['winding']['turns'], 'wireDiameterM': spec['winding']['wire_d_m'],
                    'R_ohm_at_ambient': w.get('R_ohm'), 'partRef': next(p['partRef'] for p in parts if p.get('regionId') == 1)},
        'frame': {'name': 'study-rz', 'lengthUnit': 'm', 'origin': [0.0, 0.0, 0.0], 'axis': [0.0, 0.0, 1.0],
                  'zeroAngle': [1.0, 0.0, 0.0],
                  'box': {'rMaxM': g['box']['r_max_m'], 'zMaxM': g['box']['z_max_m']},
                  'reduction': 'axisymmetric: every part is a solid of revolution about the z axis; the (r, z) '
                               'section IS the model. Cutaways and partial revolutions in views are display '
                               'operations, not removed material.',
                  'gltf': {'rootRotationXYZW': GLTF_ROOT_ROTATION,
                           'meaning': 'glTF root node maps study +z to glTF +y; part nodes keep study coordinates'}},
        'motion': {'movingPart': next(p['partRef'] for p in parts if p.get('moving')), 'axis': [0.0, 0.0, 1.0],
                   'q': {'unit': 'mm', 'meaning': series.get('q_axis'),
                         'toGeometry': 'z_part = z_part_at_rest + q / 1000 (m); the ONE conversion, at binding'},
                   'restOffsetM': spec['stroke_m'][0] if spec.get('stroke_m') else 0.0,
                   'strokeM': list(spec.get('stroke_m') or []),
                   'stops': 'hard inelastic stops at the stroke ends (rest seat and the pole face)'},
        'drive': {'electrical': dict(dv), 'nominalSteadyCurrentA': i_ss,
                  'seriesFieldMeanings': {
                      'drive': 'magnetic actuating force on the plunger along +q (= force_N), N; NOT the '
                               'electrical drive',
                      'voltage_V': 'coil terminal voltage (the electrical drive)',
                      'current_A': 'coil terminal current = magnetizing_current_A + eddy_current_A'}},
        'modes': {
            'transient-playback': {'source': os.path.abspath(series_path), 'rows': len(rows),
                                   'tEndS': rows[-1]['t_s'], 'glbAnimation': 'study.glb animations[0]',
                                   'quantities': [k for k in series['fields']]},
            'static-field': {'samples': statics,
                             'meaning': 'independent magnetostatic solves at a fixed plunger offset and coil '
                                        'current; NOT frames of the transient. Never interpolate or scale them to '
                                        'follow the playback (the magnetics are nonlinear).'}},
        'eddyNetworkInTransient': eddy_in,
        'engineering': {
            'pullsInCold': pulls_cold,
            'failsHot': fails_hot,
            'hotPullIn': hot,
            'steadyWindingK': ts.get('steadyWindingK') or hot.get('atSteadyWindingK'),
            'meaning': ('the plunger does not pull in even at ambient: the magnetic force at rest is below the '
                        'spring preload; nothing moves in the playback' if not pulls_cold else
                        'at the steady winding temperature of this drive and duty the plunger does not pull in '
                        'within one period: the cold playback is NOT sustained operation' if fails_hot else
                        'pulls in at the steady winding temperature' if hot else 'no hot-operation check in run'),
            'thermalAssumptions': (spec.get('thermal') or {}).get('sources'),
            'lowerWasher': next((p['note'] for p in parts if p['id'] == 'lower-return-washer'), None),
            'spoolThermal': _spool_thermal(spec, case_dir, core_name)},
        'labels': {'honesty': labels, 'corrections': LABEL_CORRECTIONS,
                   'summary': [lb for lb in summary.get('honesty_labels', [])]},
        'validity': 'demo design; prior material values (see each part material source), not measured; '
                    'axisymmetric; anhysteretic B-H; lumped thermal; hard stops',
        'files': files + [{'kind': 'glb', 'path': os.path.abspath(glb_path), 'sha256': sha256(glb_path)}],
        'hashesMismatched': mismatched,
        'producer': {'modules': producer,
                     'note': 'module hashes at EXPORT time; the run itself may predate them (see runWrittenAt)'},
        'runWrittenAt': _mtime(series_path),
        'persistence': {'state': 'offline', 'note': 'files only until the SimulationRun import exists; no stored '
                                                    'run rows are claimed'},
        'checks': {'geometryVsFields': geo, 'glbVsManifest': gl},
    }
    spath = os.path.join(out_dir, 'study.json')
    with open(spath, 'w') as f:
        json.dump(study, f, indent=1, default=float)
    return {'ok': True, 'study': spath, 'glb': glb_path, 'checks': study['checks'],
            'hashesMismatched': mismatched, 'failsHot': fails_hot, 'pullsInCold': pulls_cold}


def _mtime(path):
    import datetime
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec='seconds')


def saturation_case_spec(variant='framed'):
    """The spec run_saturation_comparison used for its open / framed case (default arguments, 2026-12-05/06)."""
    from materialsScience.solenoid_frame_compare import variant_specs
    open_, framed = variant_specs()
    sp = framed if variant == 'framed' else open_
    sp['magnetics'] = 'saturating'
    sp['name'] = sp['name'] + '-sat'
    return sp
