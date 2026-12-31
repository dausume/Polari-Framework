"""
@module mech.custom.assembly_geometry

asi-2 step 2 (EMBEDDED_PLAN_SET_REVIEW_R1 R-4, R-5; ASSEMBLY_INSTRUCTIONS_PLAN §2c): the REAL B-rep solid of every part
variant of a generated assembly, built headless through FreeCAD from the same family / recipe parameters the rows
hold, placed at the assembly's poses, cached by revision hash, with mass, volume and centre of mass per part from the
B-rep compared against the rows' derived mass.

Where each solid comes from (no geometry is invented here: each family's own generator emits the MathShape rows and
corner_cube.native_shape, the existing FreeCAD interpreter for them, builds the solid):
  beam      MechExtrusionBeam row -> extrusion_rows._resolve_beam -> extrusion_beam.build (math bundle)
  cube3     corner_cube_3way.build(configuration) (its math bundle; the same CSG corner3_probe measured)
  mirror    the base variant's solid reflected through the plane x = y (mirror_cube_variant's reflection)
  recipe    parametric_parts.compile_recipe of the recipe REBUILT from the variant row (family_ref, dims_json minus
            volume_mm3, the bore features as through-holes) and CHECKED: its revision must equal the variant's
            size_key, else the variant is a named gap (the rows do not hold its recipe)
  fastener  catalogue dims (ISO 7380-1 button head screw, ISO 4035 nut, ISO 7093 washer) through the worker's
            builders; STATED SIMPLIFICATION: the screw thread is a plain cylinder of the nominal diameter (thread
            engagement is checked by fit_checks numbers, not by geometry), the nut and washer bores are nominal
Poses: placement_json (origin + quaternion) for every body; a SCREW is re-posed into the canonical screw frame of the
worker (+z = its insertion direction, z = 0 the head's bearing face): the cube screws from the cube's counterbore
feature (origin = seat, axis = insertion), the slot screws (furniture_units.fasten_into_slot) from their rotation
(local z = -insertion) and the through thickness of the hole they pass.

Output folder: OUTSIDE the repo (default <scratchpad>/assembly/<assembly>; path parameter out_dir). Each variant once:
<key>.brep (the proof) and <key>.stl (display only, never a verdict: R-5).

AnalysisCall `mech-assembly-geometry` (seeded in mech_assembly_steps_seed).
"""
from mech.custom import fastener_choice as _fc
import tempfile
import hashlib
import json
import math
import os
import select
import subprocess
import time

from mech.custom.library_rows import _all, _g

VERSION = 'asm-geometry-1'
#: the knob that names FreeCAD's own Python interpreter outright (the worker runs under it)
FREECAD_PY_KNOB = 'POLARI_FREECAD_PYTHON'
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'freecad', 'assembly_worker.py')
DEFAULT_ROOT = os.environ.get('ASM_OUT_ROOT', os.path.join(tempfile.gettempdir(), 'polari-mech', 'assembly'))
#: a common() volume at or below this is boolean noise, not an interference (stated, R-4)
VOL_TOL_MM3 = 1e-3
#: two faces within this distance, antiparallel and coplanar, are an intended contact (cft-5)
CONTACT_TOL_MM = 1e-3
#: fastener family -> the material assumed for its mass when the variant names none (K-4 spirit: the class the
#: product standard specifies; graded provisional and named)
def _tnut_block(p):
    """a T-slot nut as its rectangular bounding profile with the nominal bore: the base block, the stem above it, the
    bore cut through both"""
    base = dict(kind='box', size=[p['width_bottom'], p['length'], p['thickness']],
                origin=[-p['width_bottom'] / 2, -p['length'] / 2, 0])
    stem = dict(kind='box', size=[p['width_top'], p['length'], p['height'] - p['thickness']],
                origin=[-p['width_top'] / 2, -p['length'] / 2, p['thickness']])
    return dict(kind='cut', base=dict(kind='fuse', base=base, tool=stem),
                tool=dict(kind='cylinder', r=p['d'] / 2, h=p['height']))


#: B-rep builders that compose worker solids from their parameters. Any other builder a family row names
#: ('brep:screw-iso7380', 'brep:nut-hex' ...) is a worker spec kind taking its parameters as they are.
SPEC_COMPOSERS = {'tnut-block': _tnut_block}


def family_brep(manager, family, name, dims):
    """the B-rep spec of one variant from its family row: generator 'brep:<builder>' and generator_params_json
    {'params': {builder parameter: dims key}, 'how'}. -> dict(spec, source, material, how) or None (no builder)."""
    from mech.custom import fastener_choice as fc
    base = fc.base_family_of(manager, family) or family
    row = fc.family_row(manager, base)
    gen = (_g(row, 'generator') or '') if row is not None else ''
    if not gen.startswith('brep:'):
        return None
    g = _jl(_g(row, 'generator_params_json'), {})
    params = {p: dims[k] for p, k in (g.get('params') or {}).items()}
    builder = gen[len('brep:'):]
    spec = SPEC_COMPOSERS[builder](params) if builder in SPEC_COMPOSERS else dict(kind=builder, **params)
    std = _g(row, 'standard') or base
    return dict(spec=spec, source='catalogue %s: %s (%s; dimensions from %s; builder %s of family row %s)' % (
                    name, ', '.join('%s %g' % (p, v) for p, v in params.items()), std,
                    _g(row, 'dimension_source_ref') or '-', builder, base),
                material='', how=g.get('how') or '')


def _j(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'))


def _jl(text, default):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def sha(v):
    return hashlib.sha256(_j(v).encode()).hexdigest()


_FREECAD = {}


def freecad_python(manager=None):
    """-> (path or None, reason). FreeCAD's own Python interpreter on this device (iwd-7b): no path is written
    here. The knob POLARI_FREECAD_PYTHON names it outright; otherwise it is the `python` beside the device's
    freecad program (its NodeInstalledTool row when `manager` is given, then POLARI_FREECAD, then the PATH), which
    is where an unpacked AppImage and the CAD worker image keep it. Found once per process, then remembered, so
    the many places that start the worker need no manager."""
    if _FREECAD.get('py'):
        return _FREECAD['py'], _FREECAD['why']
    from resources.custom.tool_lookup import beside, is_program, not_here, program_for
    named = os.path.expanduser(os.environ.get(FREECAD_PY_KNOB, '').strip())
    if named:
        if not is_program(named):
            return None, '%s names %s, which is not a program' % (FREECAD_PY_KNOB, named)
        py, why = named, 'FreeCAD python at %s (knob %s)' % (named, FREECAD_PY_KNOB)
        found = dict(program='', found_by='knob ' + FREECAD_PY_KNOB, row='')
    else:
        hit = program_for('freecad', manager=manager)
        if not hit:
            return None, not_here('freecad')
        py = beside(hit['path'], 'python')
        if not py:
            return None, ('FreeCAD is at %s (found by %s), but no python sits beside it (a snap, or a start script '
                          'in front of the real program). Name the interpreter with the knob %s, or state the real '
                          'freecadcmd.' % (hit['path'], hit['found_by'], FREECAD_PY_KNOB))
        why = 'FreeCAD python at %s (beside the freecad program found by %s)' % (py, hit['found_by'])
        found = dict(program=hit['path'], found_by=hit['found_by'], row=hit['row'])
    _FREECAD.update(found, py=py, why=why)
    return py, why


def freecad_known():
    """What a stored record keeps of the FreeCAD that computed it: {freecad, freecad_row} once the worker of this
    process has said its version, {} before that (never starts a worker: code that only writes records stays usable
    on a device without FreeCAD)."""
    if 'version' not in _FREECAD:
        return {}
    return dict(freecad=_FREECAD['version'], freecad_row=_FREECAD.get('row', ''))


def freecad_install():
    """The FreeCAD this process computes with (iwd-7e), for an answer to carry: the version the running worker itself
    reports (asked once), the interpreter and program used, how they were found, and the name of the device's
    NodeInstalledTool row when the row was what found them ('' otherwise). Starts the worker if needed. A step that
    an answer reuses was computed earlier, maybe by another FreeCAD: its own record says which (freecad_known)."""
    if 'version' not in _FREECAD:
        v = [str(x) for x in (worker()('version').get('version') or [])]
        _FREECAD.update(version='.'.join(v[:3]), revision=v[3] if len(v) > 3 else '')
    return dict(tool='freecad', version=_FREECAD['version'], revision=_FREECAD['revision'], python=_FREECAD.get('py', ''),
                program=_FREECAD.get('program', ''), found_by=_FREECAD.get('found_by', ''), row=_FREECAD.get('row', ''))


def freecad_available(manager=None):
    """-> (bool, reason). The FreeCAD-dependent parts SKIP, named, when this is False."""
    py, why = freecad_python(manager)
    return bool(py), why


# ---- the worker process -------------------------------------------------------------------------------------------

class Worker:
    """One FreeCAD worker process (assembly_worker.py --server); requests with a hard timeout."""

    def __init__(self, timeout_s=600):
        ok, why = freecad_available()
        if not ok:
            raise RuntimeError(why)
        self.p = subprocess.Popen([freecad_python()[0], '-u', WORKER, '--server'], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.buf, self.n, self.timeout = b'', 0, timeout_s
        self.calls, self.seconds = 0, 0.0

    def __call__(self, op, timeout=None, **kw):
        self.n += 1
        t0 = time.time()
        req = dict(kw, op=op, id=self.n)
        self.p.stdin.write((json.dumps(req) + '\n').encode())
        self.p.stdin.flush()
        deadline = time.monotonic() + (timeout or self.timeout)
        while True:
            while b'\n' in self.buf:
                line, self.buf = self.buf.split(b'\n', 1)
                if not line.startswith(b'@@ASM '):
                    continue
                msg = json.loads(line[6:])
                if msg.get('id') == self.n:
                    self.calls += 1
                    self.seconds += time.time() - t0
                    if 'error' in msg:
                        raise RuntimeError('FreeCAD worker %s: %s' % (op, msg['error']))
                    return msg['result']
            rem = deadline - time.monotonic()
            # poll, not select.select: select cannot take a file number >= 1024, which a busy server reaches
            poller = select.poll()
            poller.register(self.p.stdout, select.POLLIN | select.POLLHUP | select.POLLERR)
            if rem <= 0 or not poller.poll(max(1, int(rem * 1000))):
                self.close()
                raise TimeoutError('FreeCAD worker %s exceeded %s s' % (op, timeout or self.timeout))
            chunk = os.read(self.p.stdout.fileno(), 1 << 16)
            if not chunk:
                raise RuntimeError('FreeCAD worker exited')
            self.buf += chunk

    def close(self):
        if self.p.poll() is None:
            try:
                self.p.stdin.write(b'{"op":"shutdown"}\n')
                self.p.stdin.flush()
                self.p.wait(timeout=5)
            except Exception:
                self.p.kill()
                self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()


_WORKER = {}


def worker():
    """The process-wide worker (started once, reused by every analysis of the run)."""
    w = _WORKER.get('w')
    if w is None or w.p.poll() is not None:
        w = _WORKER['w'] = Worker()
    return w


def close_worker():
    w = _WORKER.pop('w', None)
    if w is not None:
        w.close()


# ---- the isle's FreeCAD (mj-3) --------------------------------------------------------------------------------------
# Dustin 2026-12-21: "The freecad should be pointing to the freecad engine on the isle or freecad app bound to the
# isle, because this is meant to be isle functionality done via polari". The BUILD (B-rep, STL, mass properties) of a
# pure export resolves through the cad-engines ladder of mathshapes.cad_remote: the CAD_ENGINES_URL knob, then the
# isle binding 'cad', then the topology's provider. A declared engine never falls back to a local FreeCAD. The engine
# runs THIS file's sibling assembly_worker.py (baked into its image); the hash of the build's code
# (freecad/build_code.BUILD_FILES) must match ours (409 otherwise), not the whole framework commit.

class IsleBuilder:
    """build_geometry's 'build' op on the isle's cad-engines (POST /mech/assembly-build); files land in cache_dir."""

    def __init__(self, url):
        self.url, self.calls, self.seconds = url.rstrip('/'), 0, 0.0
        from mech.custom.freecad.build_code import build_code_sha
        self.build_code_sha = build_code_sha(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(WORKER)))))
        self.info = {}

    def __call__(self, op, specs=None, cache_dir='', timeout=3600, **_):
        if op != 'build':
            raise RuntimeError('the isle FreeCAD engine answers only build (op %r needs a local session worker)' % op)
        import base64
        import urllib.error
        import urllib.request
        t0 = time.time()
        body = json.dumps(dict(specs=specs, build_code_sha=self.build_code_sha)).encode()
        rq = urllib.request.Request(self.url + '/mech/assembly-build', data=body,
                                    headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                ans = json.loads(r.read().decode() or '{}')
        except urllib.error.HTTPError as e:
            raise RuntimeError('isle FreeCAD engine %s refused the build (%s): %s' % (
                self.url, e.code, e.read().decode('utf-8', 'replace')[:600]))
        if not ans.get('ok'):
            raise RuntimeError('isle FreeCAD engine %s: %s' % (self.url, ans.get('error')))
        os.makedirs(cache_dir, exist_ok=True)
        out = {}
        for key, r in ans['results'].items():
            if 'error' in r:
                out[key] = r
                continue
            r = dict(r)
            for ext in ('stl', 'brep'):
                data = base64.b64decode(r.pop(ext + '_b64'))
                if hashlib.sha256(data).hexdigest() != r[ext + '_sha256']:
                    raise RuntimeError('%s.%s arrived damaged (sha256 differs)' % (key, ext))
                path = os.path.join(cache_dir, '%s.%s' % (key, ext))
                with open(path, 'wb') as f:
                    f.write(data)
                r[ext] = path
            r['cached'] = 'isle'
            out[key] = r
        self.info = dict(tool='freecad', where='isle cad-engines %s' % self.url,
                         version='.'.join(str(x) for x in (ans.get('freecad_version') or [])[:3]),
                         build_code_sha=ans.get('build_code_sha'), framework_sha=ans.get('framework_sha'))
        self.calls += 1
        self.seconds += time.time() - t0
        return out


def isle_cad_url():
    """The isle's cad-engines URL by the mathshapes.cad_remote ladder, '' when nothing resolves."""
    try:
        from mathshapes.cad_remote import engines_url_for
        return engines_url_for() or ''
    except Exception:  # noqa: BLE001
        return ''


# ---- rotations ------------------------------------------------------------------------------------------------------

def quat_to_rot(q):
    w, x, y, z = [float(v) for v in q]
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def mv(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def frame_z(z):
    """A right-handed rotation whose third column is z."""
    z = unit(z)
    x = [1.0, 0.0, 0.0] if abs(z[0]) < 0.9 else [0.0, 1.0, 0.0]
    x = unit([x[i] - sum(x[k] * z[k] for k in range(3)) * z[i] for i in range(3)])
    y = cross(z, x)
    return [[x[i], y[i], z[i]] for i in range(3)]


def rround(R, nd=12):
    return [[round(v, nd) + 0.0 for v in row] for row in R]


# ---- variant -> spec ------------------------------------------------------------------------------------------------

def _variant(manager, name):
    return next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == name), None)


def _features(manager, variant):
    return [f for f in _all(manager, 'MechFeature') if _g(f, 'variant_ref') == variant]


def variant_spec(manager, name):
    """-> dict(spec, source, material, how) or dict(gap=...). Never invents geometry."""
    v = _variant(manager, name)
    if v is None:
        return dict(gap='no MechPartVariant %s' % name)
    src = _g(v, 'source_ref') or ''
    fam = _g(v, 'family_ref') or ''
    dims = _jl(_g(v, 'dims_json'), {})
    if src.startswith('voron-native:'):
        from mech.custom.voron.build_rows import asset_path
        try:
            asset = dims['native']
            path = asset_path(asset)
        except (OSError, ValueError, KeyError) as exc:
            return dict(gap='Unresolved native asset %s: %s' % (src, exc))
        return dict(spec=dict(kind='voron-native', path=str(path), **asset), source=src, material='',
                    how='Pinned native product geometry; transform on occurrence')
    if src.startswith('formed-steel:'):
        from mech.custom.families import formed_steel
        params = {k: val for k, val in dims.items() if k != 'volume_mm3'}
        try:
            model = formed_steel.build(fam, params)
        except (TypeError, ValueError) as exc:
            return dict(gap='Invalid formed-steel dimensions: %s' % exc)
        if src != 'formed-steel:' + fam or model['identity'][:12] != _g(v, 'size_key'):
            return dict(gap='Formed-steel source identity differs from variant')
        return dict(spec=dict(kind='formed-steel', family=fam, parameters=params),
                    source=src, material='steel', how='revision-checked nominal formed section')
    if src.startswith('MechExtrusionBeam:'):
        from mech.custom import extrusion_rows as er
        from mech.custom.families import extrusion_beam as eb
        row = er._beam(manager, src.split(':', 1)[1])
        if row is None:
            return dict(gap='beam row %s not found' % src)
        beam, missing = er._resolve_beam(manager, _jl(_g(row, 'beam_json'), {}))
        if missing:
            return dict(gap='beam %s does not resolve: %s' % (src, missing))
        d = eb.build(eb.FAMILY, beam, emit_equations=False)
        if d['identity'][:12] != name.rsplit('@', 1)[-1][:12]:
            return dict(gap='beam %s identity %s is not the variant\'s %s (edited since)' % (
                src, d['identity'][:12], name.rsplit('@', 1)[-1]))
        mb = d['math_bundle']
        return dict(spec=dict(kind='csg', rows=mb['rows']['MathShapeDefinition'], shape_ref=mb['shape_ref']),
                    source='extrusion_beam.build(%s), identity %s' % (src, d['identity'][:12]),
                    material=_g(row, 'material_ref') or 'aluminium-6060', how='family generator')
    if src.startswith('tslot-corner-cube-3way:'):
        from mech.custom.families import corner_cube_3way as c3
        from mech.custom.part_source import CUBE3_NATIVE_VOLUME_MM3, CUBE_MATERIAL
        cfg = src.split(':', 1)[1]
        d = c3.build(c3.FAMILY, dict(units='mm', configuration=cfg), emit_equations=False)
        pinned = CUBE3_NATIVE_VOLUME_MM3.get(cfg)
        mb = d['math_bundle']
        return dict(spec=dict(kind='csg', rows=mb['rows']['MathShapeDefinition'], shape_ref=mb['shape_ref']),
                    source='corner_cube_3way.build(%s), identity %s%s' % (
                        cfg, d['identity'][:24], '' if not pinned or pinned[0] == d['identity'][:24]
                        else ' (NOT the pinned identity %s)' % pinned[0]),
                    material=CUBE_MATERIAL, how='family generator')
    if src.startswith('mirror:'):
        base = variant_spec(manager, src.split(':', 1)[1])
        if 'gap' in base:
            return base
        return dict(base, spec=dict(kind='mirror', base=base['spec']),
                    source='reflection x <-> y of ' + base['source'], how='mirror of a family part')
    if src.startswith('parametric:'):
        from mech.custom import parametric_parts as pp
        family = src.split(':', 1)[1]
        params = {k: val for k, val in dims.items() if k != 'volume_mm3'}
        feats = []
        if family in ('panel', 'drilled-plate'):
            for f in _features(manager, name):
                if _g(f, 'kind') == 'bore':
                    o = _jl(_g(f, 'origin_json'), [0, 0, 0])
                    fd = _jl(_g(f, 'dims_json'), {})
                    feats.append(dict(id=_g(f, 'name').rsplit(':', 1)[-1], kind='through-hole', x_mm=round(o[0], 6),
                                      y_mm=round(o[1], 6), diameter_mm=fd.get('diameter_mm')))
        rec = dict(schema='polari.compact-part.v1', family=family, units='mm', parameters=params, features=feats)
        try:
            out = pp.compile_recipe(rec)
        except (ValueError, KeyError, TypeError) as exc:
            return dict(gap='recipe %s rebuilt from the variant row is refused: %s' % (name, exc))
        if out['revision'][:12] != (_g(v, 'size_key') or ''):
            return dict(gap='recipe rebuilt from the rows of %s has revision %s, not its size_key %s: the rows do not '
                            'hold its whole recipe' % (name, out['revision'][:12], _g(v, 'size_key')))
        if 'rows' not in out:
            return dict(gap='%s is an analytic profile (no MathShape rows)' % name)
        mat = name.split('~', 1)[1] if '~' in name else ''
        return dict(spec=dict(kind='csg', rows=out['rows']['MathShapeDefinition'], shape_ref=out['shape_ref']),
                    source='parametric_parts.compile_recipe(%s), revision %s (= size_key)' % (family, out['revision'][:12]),
                    material=mat, how='recipe rebuilt from the rows and revision-checked')
    built = family_brep(manager, fam, name, dims)
    if built is not None:
        return built
    return dict(gap='no B-rep builder for variant %s (family %s, source %s)' % (name, fam, src or '-'))


def spec_key(spec):
    return 'v-' + sha(dict(spec=spec, version=VERSION))[:20]


# ---- the assembly model ---------------------------------------------------------------------------------------------

def _short(n):
    return n.split('/part/', 1)[-1]


def assembly_model(manager, assembly):
    """Every instance with its variant, role, world pose (the worker's frame for screws) and the joints. Pure."""
    insts = [i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly]
    joints = [j for j in _all(manager, 'MechJoint') if _g(j, 'assembly_ref') == assembly]
    asm = next((a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly), None)
    if asm is None:
        return dict(ok=False, error='no MechAssembly %r' % assembly)
    feats = {}
    bodies, gaps = {}, []
    for i in insts:
        pl = _jl(_g(i, 'placement_json'), {})
        bodies[_short(_g(i, 'name'))] = dict(id=_short(_g(i, 'name')), variant=_g(i, 'variant_ref'),
                                             role=_g(i, 'quantity_role') or 'body', pos=list(pl.get('origin', [0, 0, 0])),
                                             rot=quat_to_rot(pl.get('rotation', [1, 0, 0, 0])), pose_basis='placement')
    jl = []
    for j in joints:
        jd = dict(name=_g(j, 'name').split('/joint/', 1)[-1], kind=_g(j, 'kind'), a=_short(_g(j, 'instance_a')),
                  b=_short(_g(j, 'instance_b')), fa=_g(j, 'feature_a'), fb=_g(j, 'feature_b'),
                  fasteners=[_short(x) for x in _jl(_g(j, 'fastener_refs_json'), [])], valid=bool(_g(j, 'valid', True)),
                  limits=_jl(_g(j, 'limits_json'), {}), notes=_g(j, 'notes') or '')
        jl.append(jd)

    def feature(name):
        if name not in feats:
            feats[name] = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == name), None)
        return feats[name]
    # screws: the canonical worker frame (+z = insertion, z = 0 = head bearing face)
    for j in jl:
        for f in j['fasteners']:
            b = bodies.get(f)
            if b is None or not _fc.is_headed_screw((b['variant'] or '')) or b['pose_basis'] != 'placement':
                continue                          # a screw shared by two joints (a seam clamp) is re-posed once
            hole = None
            for side in ('fb', 'fa'):
                ft = feature(j[side]) if j[side] else None
                if ft is not None and _g(ft, 'kind') == 'counterbore':
                    hole = (ft, j['b'] if side == 'fb' else j['a'])
            if hole is not None:               # cube screw: seat = instance origin, axis = R_cube . feature axis
                ft, owner = hole
                R = bodies[owner]['rot']
                axis = unit(mv(R, _jl(_g(ft, 'axis_json'), [0, 0, 1])))
                b['rot'] = rround(frame_z(axis))
                b['pose_basis'] = 'cube counterbore %s: seat = placement origin, +z = R_cube . feature axis' % _g(ft, 'name')
                b['insert_axis'] = axis
                continue
            R = b['rot']
            into = [-R[i][2] for i in range(3)]
            thr = 0.0
            for side in ('fa', 'fb'):
                ft = feature(j[side]) if j[side] else None
                if ft is not None and _g(ft, 'kind') == 'bore':
                    fd = _jl(_g(ft, 'dims_json'), {})
                    thr = float(fd.get('leg_thickness_mm', fd.get('depth_mm', 0.0)) or 0.0)
            if thr == 0.0:                       # no bore on the through part (a seam clamp between two tiles): its
                av = _variant(manager, bodies[j['a']]['variant'])          # own thickness is the through length
                thr = float(_jl(_g(av, 'dims_json'), {}).get('thickness_mm', 0.0) or 0.0)
            wsh = next((bodies[x] for x in j['fasteners'] if _fc.is_washer((bodies.get(x, {}).get('variant') or ''))),
                       None)
            if wsh is not None:
                wd = _jl(_g(_variant(manager, wsh['variant']), 'dims_json'), {})
                thr += float(wd.get('h', 0.0))
            point = list(b['pos'])
            b['pos'] = [point[i] - into[i] * thr for i in range(3)]
            b['rot'] = rround(frame_z(into))
            b['pose_basis'] = 'slot screw: head on the through part (%g mm from the slot face), +z = insertion' % thr
            b['insert_axis'] = into
            if wsh is not None and wsh.get('pose_basis') == 'placement':
                wd = _jl(_g(_variant(manager, wsh['variant']), 'dims_json'), {})
                wsh['pos'] = [point[i] - into[i] * thr for i in range(3)]
                wsh['rot'] = rround(frame_z(into))
                wsh['pose_basis'] = 'washer under the screw head, on the through part'
                wsh['insert_axis'] = into
            tn = next((bodies[x] for x in j['fasteners'] if (bodies.get(x, {}).get('variant') or '').startswith(
                'gen-tslot-nut')), None)
            nut = next((bodies[x] for x in j['fasteners'] if _fc.is_nut((bodies.get(x, {}).get('variant') or ''))), None)
            if tn is not None and tn.get('pose_basis') == 'placement':
                # the T-nut's shoulders (its local x) must lie ACROSS the slot: x = slot axis x insertion; the row's
                # rotation only fixes its z (the generator chose x arbitrarily)
                mem = j['b']
                Rm = bodies[mem]['rot']
                sa = [Rm[i][2] for i in range(3)]
                zt = [-v for v in into]
                xt = cross(sa, zt)
                if sum(v * v for v in xt) > 1e-12:
                    xt = unit(xt)
                    yt = cross(zt, xt)
                    tn['rot'] = rround([[xt[i], yt[i], zt[i]] for i in range(3)])
                td = _jl(_g(_variant(manager, tn['variant']), 'dims_json'), {})
                lip = float(td.get('slot_lip_mm', 0.0) or 0.0)
                # the recipe's z = 0 is the lip UNDERSIDE (its shoulder plane; its stem top is at lip - top below
                # the face), while the row places that origin ON the slot face: moved in by the lip (a generator pose
                # convention difference, reported; checked by the B-rep: no overlap with the slot or the part on it)
                tn['pos'] = [tn['pos'][i] + into[i] * lip for i in range(3)]
                tn['insert_axis'] = into
                tn['pose_basis'] = ('T-nut: the row origin moved %g mm into the slot (recipe z = 0 is the lip '
                                    'underside); local z out of the slot, shoulders (local x) across the slot of %s'
                                    % (lip, mem))
            if tn is not None and nut is not None and nut.get('pose_basis') == 'placement':
                td = _jl(_g(_variant(manager, tn['variant']), 'dims_json'), {})
                z0 = float(td.get('slot_lip_mm', 0)) - float(td.get('nut_top_mm', 0)) - float(td.get('nut_height_mm', 0))
                nut['pos'] = [tn['pos'][i] + tn['rot'][i][2] * z0 for i in range(3)]
                nut['rot'] = tn['rot']
                nut['pose_basis'] = ('captive nut in the T-nut pocket: z %g .. %g in the T-nut frame (slot_lip - '
                                     'nut_top - nut_height)' % (z0, z0 + float(td.get('nut_height_mm', 0))))
                nut['insert_axis'] = into
    return dict(ok=True, assembly=assembly, ground=_short(_g(asm, 'ground_instance') or ''), bodies=bodies, joints=jl,
                parameters=_jl(_g(asm, 'parameters_json'), {}), generator=_g(asm, 'generator'), gaps=gaps)


def model_revision(manager, model):
    """The hash of everything the geometry depends on: variant specs and poses (the 'revision' of the script)."""
    specs = {}
    for b in model['bodies'].values():
        if b['variant'] not in specs:
            specs[b['variant']] = variant_spec(manager, b['variant'])
    rev = sha(dict(version=VERSION, specs={k: v.get('spec', v.get('gap')) for k, v in specs.items()},
                   poses={k: [b['variant'], [round(x, 6) for x in b['pos']], b['rot']] for k, b in model['bodies'].items()}))
    return rev[:16], specs


def density(manager, material, family=''):
    """(g/mm^3, basis, provisional reason or '')."""
    from mech.custom.part_source import _density
    reason = ''
    if not material:
        material, mbasis = _fc.family_material(manager, family)
        if not material:
            return None, mbasis, 'no material'
        reason = 'variant names no material; %s, the default of %s: provisional' % (material, mbasis)
    rho, nm, status = _density(manager, material)
    if not rho:
        return None, '%s: %s' % (nm, status), 'no density'
    return rho * 1e-6, 'core density of %s %g kg/m3 (%s)' % (nm, rho, status), reason


def build_geometry(manager, assembly, out_dir='', place=True, jigs=False):
    """Build (or load from cache) every variant's B-rep, export STL + BREP once per variant, place the bodies.
    jigs=True adds the generated T-nut locating jigs (custom/assembly_jigs) as temporary tool bodies.
    -> dict(ok, revision, out_dir, variants{name: props}, bodies{id: mass, com_world}, gaps, seconds)."""
    t0 = time.time()
    model = assembly_model(manager, assembly)
    if not model.get('ok'):
        return model
    rev, specs = model_revision(manager, model)
    if jigs:
        from mech.custom.assembly_jigs import JIG, jig_bodies, pin_bodies, use_rows
        model['jig_knob_source'] = use_rows(manager)   # jgn step 2: live JigKnobSet / JigStrategy rows, else the code
        jb = jig_bodies(manager, model)
        pins_ = pin_bodies(manager, model)
        if jigs != 'solid':                          # r8: no loose pins / pegs in the default (one solid jig)
            jb.update(pins_)
        if jigs in ('saddle', 'solid'):              # r6/r8: the saddle / solid jig candidates, chosen after placing
            from mech.custom.assembly_jigs import saddle_candidates
            cands = saddle_candidates(manager, model, pins_, solid=(jigs == 'solid'))
            for gid, rec in cands.items():
                for n_, (label, opt) in enumerate(rec['options']):
                    for bid, bd in opt.items():
                        jb['cand%d:%s' % (n_, bid)] = dict(bd, id='cand%d:%s' % (n_, bid))
                if jigs == 'solid':
                    continue
                for pid, pg in rec['pegs'].items():
                    jb['cand:' + pid] = dict(pg, id='cand:' + pid)
                for pid, pg in rec.get('pegs_relieved', {}).items():
                    jb['candr:' + pid] = dict(pg, id='candr:' + pid)
        for jid, jbd in jb.items():
            model['bodies'][jid] = {k: v for k, v in jbd.items() if k != 'spec'}
            specs.setdefault(jbd['variant'], dict(spec=jbd['spec'], source='assembly_jigs (generated %s, %s)' % (
                                                  jbd['design'].get('form', 'slot comb'), jbd['design']['datum']),
                                                  material=JIG['material'],
                                                  how='generated locating jig (MathShape boxes; knobs stated)'))
        model['jigs'] = sorted(jb)
        rev = sha(dict(rev=rev, jigs=sorted(set(b['variant'] for b in jb.values()))))[:16]
    out_dir = out_dir or os.path.join(DEFAULT_ROOT, assembly.replace('@', '-'))
    cache = os.path.join(out_dir, 'parts')
    gaps = ['%s: %s' % (k, v['gap']) for k, v in specs.items() if 'gap' in v]
    keyed = {k: spec_key(v['spec']) for k, v in specs.items() if 'spec' in v}
    isle = isle_cad_url() if not place else ''           # mj-3: a pure export builds on the isle's FreeCAD
    w = IsleBuilder(isle) if isle else worker()
    built = w('build', specs={keyed[k]: specs[k]['spec'] for k in keyed}, cache_dir=cache, timeout=3600)
    variants = {}
    for name, key in keyed.items():
        p = built[key]
        if 'error' in p:
            gaps.append('%s: the worker refused its solid: %s' % (name, p['error']))
            continue
        if not p['valid'] or p['solids'] < 1 or p['volume_mm3'] <= 0:
            gaps.append('%s: invalid or empty native solid; source geometry retained for inspection' % name)
        v = _variant(manager, name)
        fam = (_g(v, 'family_ref') or '') if v is not None else ''
        rho, rbasis, prov = density(manager, specs[name].get('material', ''), fam)
        mass = p['volume_mm3'] * rho if rho else None              # rho in g/mm^3
        variants[name] = dict(key=key, volume_mm3=round(p['volume_mm3'], 3), com_mm=[round(x, 4) for x in p['com_mm']],
                              bbox_mm=[round(x, 4) for x in p['bbox_mm']], valid=p['valid'], solids=p['solids'],
                              faces=p['faces'], cached=p['cached'], brep=p['brep'], stl=p['stl'],
                              area_mm2=p.get('area_mm2'), inertia_unit_density_mm5=p.get('inertia_unit_density_mm5'),
                              tessellation=p.get('tessellation'),
                              source=specs[name]['source'], how=specs[name]['how'],
                              material=specs[name].get('material') or _fc.family_material(manager, fam)[0],
                              density_basis=rbasis, provisional=prov,
                              mass_g=round(mass, 3) if mass is not None else None,
                              rows_mass_g=float(_g(v, 'mass_g') or -1) if v is not None else -1.0,
                              rows_mass_basis=_g(v, 'mass_g_basis') if v is not None else 'no row (a generated tool)')
        rm = variants[name]['rows_mass_g']
        if mass is not None and rm and rm > 0:
            dev = (mass - rm) / rm * 100.0
            variants[name]['mass_vs_rows_pct'] = round(dev, 3)
    if place:
        w('place', bodies={bid: dict(key=keyed[b['variant']], pos=b['pos'], rot=b['rot'])
                           for bid, b in model['bodies'].items() if b['variant'] in variants})
    if jigs in ('saddle', 'solid'):                  # placed in the worker; chosen per join by the proof session
        model['saddle_cands'] = cands                # against what is there at that join's fit step
        for k in [k for k in model['bodies'] if k.startswith('cand')]:
            model['bodies'].pop(k)
    bodies = {}
    for bid, b in model['bodies'].items():
        vv = variants.get(b['variant'])
        if vv is None:
            continue
        com = [b['pos'][i] + mv(b['rot'], vv['com_mm'])[i] for i in range(3)]
        bodies[bid] = dict(variant=b['variant'], role=b['role'], mass_g=vv['mass_g'], com_world_mm=[round(x, 4) for x in com],
                           pos=b['pos'], rot=b['rot'], pose_basis=b['pose_basis'])
    return dict(ok=True, assembly=assembly, revision=rev, out_dir=out_dir, variants=variants, bodies=bodies,
                model=model, gaps=gaps, seconds=round(time.time() - t0, 2), worker_calls=w.calls,
                engine=w.info if isle else freecad_install())


def mass_difference_note(name, v):
    """Words for a B-rep vs rows mass difference over 1 %."""
    d = v.get('mass_vs_rows_pct')
    if d is None or abs(d) <= 1.0:
        return ''
    return ('%s: B-rep mass %.2f g vs rows %.2f g (%+.2f %%)' % (name, v['mass_g'], v['rows_mass_g'], d))


def assembly_geometry(manager, assembly='', out_dir='', **_):
    """mech-assembly-geometry: B-rep of every variant of an assembly (module doc)."""
    ok, why = freecad_available(manager)
    if not ok:
        return dict(ok=False, status='skipped', error=why, suggestion=dict(knob='FreeCAD worker'))
    g = build_geometry(manager, assembly, out_dir)
    if not g.get('ok'):
        return g
    g = dict(g)
    g.pop('model', None)
    g['mass_differences'] = [x for x in (mass_difference_note(k, v) for k, v in g['variants'].items()) if x]
    return g
