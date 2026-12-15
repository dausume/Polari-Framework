"""
@module materialsScience.field_results

mpe-2 (MULTIPHYSICS_ENGINE_PLAN.md §2.9; consumer side ~/mech-suite/AI-Notes/designs/SIM_VISUALIZATION_CONTRACT.md,
agreed 2026-12-05): the field result a solver hands to a viewer.

One field result = one VTU file (meshio, MIT) + one manifest JSON beside it + one `FieldResultSet` row. The VTU holds
the mesh and the arrays; the manifest holds everything a consumer needs to read them WITHOUT guessing:

    frame        named right-handed frame, points in metres, which point columns mean what, any local-to-world
                 transform and whether it is already applied
    fields       per array: unit, association (point | cell), kind (scalar | vector | tensor), component order, basis.
                 Associations are declared, never inferred from array length.
    bands        tolerance and uncertainty bands are SIBLING arrays `<field>__tol_lo / __tol_hi / __unc_lo / __unc_hi`;
                 an absent band is "not assessed", never zero
    sample       static | transient | static-sweep. time_s is null unless transient (no fabricated physical time);
                 a static sweep says "independent static solves"
    solver       tier, library, version, linearity, method
    accountability  level (highest AP passed with everything below passed / not-applicable) and each point with reason
    labels       validity / warning labels, carried to every frame
    regions      cell array `region_id` -> {name, part_ref}; colours never assign material
    sha256       of the VTU bytes (immutable artefact)

Conventions the producer commits to (ack 2026-12-05):
    - metres always (a solver working in mm converts before writing);
    - 2d-planar: points lie in z = 0, columns (x, y, 0); A_z is a scalar; B = curl A is computed HERE as cell data so
      the viewer never differentiates;
    - 2d-axisymmetric: points are the (r, z) section, columns (r, z, 0); the axis origin/direction and the zero-angle
      radial direction are in the frame; vectors are in basis (r, theta, z); revolving is the consumer's job and every
      revolved frame is labelled "revolved axisymmetric field".

`validate()` is the consumer's refusal list (missing metadata, bad connectivity, non-finite data, association or
component mismatch, hash mismatch); `write_field_result()` runs it before writing and `read_field_result()` after
reading, so a file that would be refused is never produced.

Where files live (D-mpe-9, ruled): a local artefact directory first (POLARI_FIELD_RESULTS_DIR), pol-file-store later.
"""
import hashlib
import json
import math
import os
from types import SimpleNamespace

from objectTreeDecorators import treeObject, treeObjectInit

from materialsScience.physics_interface import DIMENSIONS, LINEARITY, TIERS

DEFAULT_DIR = '/app/data/field-results'
ASSOCIATIONS = ('point', 'cell')
KINDS = {'scalar': 1, 'vector': 3, 'tensor': 9}
BASES = ('cartesian', 'cylindrical')
SAMPLE_KINDS = ('static', 'transient', 'static-sweep')
BANDS = ('tol_lo', 'tol_hi', 'unc_lo', 'unc_hi')
AP_STATES = ('passed', 'not-yet', 'failed', 'not-applicable')
AP_POINTS = tuple('AP%d' % i for i in range(1, 10))
REVOLVED_LABEL = 'revolved axisymmetric field'
SWEEP_LABEL = 'independent static solves'
FORMAT = 'polari-field-result/1'


def results_dir():
    return os.environ.get('POLARI_FIELD_RESULTS_DIR', '') or DEFAULT_DIR


class FieldResultSet(treeObject):
    """One field result: a VTU file + its manifest (module docstring). Identified by `name`, which is unique per run
    when the producer states its inputs: '<display_name>--<run_id>' (run_id = hash of the input record). Two runs
    with the same display name and different inputs never share files."""

    @treeObjectInit
    def __init__(
        self,
        name: str = '',
        model_ref: str = '',                 # the study row (FEMModelDefinition / EngineModelTemplate name)
        run_ref: str = '',                   # the run that produced it (SimulationRun / fixture id)
        step: int = 0,
        sample_kind: str = 'static',         # static | transient | static-sweep
        time_s: float = 0.0,                 # meaningful only when sample_kind == transient
        sweep_ref: str = '',                 # static-sweep: the sweep's name; step is the index within it
        dimension: str = '',
        reduction_json: str = '{}',
        frame_json: str = '{}',
        fields_json: str = '[]',
        regions_json: str = '{}',
        honesty_labels_json: str = '[]',
        solver_json: str = '{}',
        accountability_json: str = '{}',
        file_ref: str = '',                  # path of the .vtu
        manifest_ref: str = '',              # path of the manifest .json
        sha256: str = '',
        notes: str = '',
        provenance_id: str = '',
        display_name: str = '',              # what a person calls it; NOT unique (review 2026-12-15 item 3)
        run_id: str = '',                    # hash of the full input record; part of `name`
        inputs_json: str = '{}',             # the full input record (design revision, current, angle, materials...)
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.run_id = run_id
        self.inputs_json = inputs_json
        self.model_ref = model_ref
        self.run_ref = run_ref
        self.step = step
        self.sample_kind = sample_kind
        self.time_s = time_s
        self.sweep_ref = sweep_ref
        self.dimension = dimension
        self.reduction_json = reduction_json
        self.frame_json = frame_json
        self.fields_json = fields_json
        self.regions_json = regions_json
        self.honesty_labels_json = honesty_labels_json
        self.solver_json = solver_json
        self.accountability_json = accountability_json
        self.file_ref = file_ref
        self.manifest_ref = manifest_ref
        self.sha256 = sha256
        self.notes = notes
        self.provenance_id = provenance_id


# ------------------------------------------------------------------------------------------------------------------
# validation (the consumer's refusal list, run by the producer too)

def _finite(arr):
    import numpy as np
    return bool(np.all(np.isfinite(np.asarray(arr, dtype=float))))


def _vec3(v):
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)


def validate_manifest(m):
    """Metadata problems of a manifest dict, in words ([] = fine)."""
    out = []
    for key in ('name', 'step', 'sample', 'dimension', 'frame', 'fields', 'solver', 'accountability', 'labels'):
        if key not in m:
            out.append('manifest needs %s' % key)
    if out:
        return out
    if not (m.get('model_ref') or m.get('run_ref')):
        out.append('manifest needs model_ref or run_ref')
    s = m['sample'] or {}
    if s.get('kind') not in SAMPLE_KINDS:
        out.append('sample.kind must be one of %s' % ', '.join(SAMPLE_KINDS))
    elif s['kind'] == 'transient':
        if not (isinstance(s.get('time_s'), (int, float)) and math.isfinite(s['time_s'])):
            out.append('a transient sample needs a finite time_s')
    elif s.get('time_s') is not None:
        out.append('a %s sample has time_s null (no fabricated physical time)' % s['kind'])
    if s.get('kind') == 'static-sweep' and (not s.get('sweep_ref') or SWEEP_LABEL not in (m.get('labels') or [])):
        out.append('a static-sweep sample needs sweep_ref and the label %r' % SWEEP_LABEL)
    if m['dimension'] not in DIMENSIONS:
        out.append('dimension %r is not one of %s' % (m['dimension'], ', '.join(DIMENSIONS)))
    f = m['frame'] or {}
    if not f.get('name'):
        out.append('frame needs a name')
    if f.get('handedness') != 'right':
        out.append('frame.handedness must be "right"')
    if f.get('length_unit') != 'm':
        out.append('frame.length_unit must be "m" (convert before writing)')
    cols = f.get('point_columns')
    if not (isinstance(cols, list) and len(cols) == 3):
        out.append('frame.point_columns must name the 3 point columns')
    if 'transform_applied' not in f or (f.get('transform') is not None and not (
            isinstance(f['transform'], list) and len(f['transform']) == 4
            and all(isinstance(r, list) and len(r) == 4 for r in f['transform']))):
        out.append('frame needs transform (4x4 or null) and transform_applied')
    if m['dimension'] == '2d-planar' and cols != ['x', 'y', '0']:
        out.append('2d-planar point_columns are ["x", "y", "0"] (points in z = 0)')
    if m['dimension'] == '2d-axisymmetric':
        if cols != ['r', 'z', '0']:
            out.append('2d-axisymmetric point_columns are ["r", "z", "0"] (the section)')
        ax = f.get('axis') or {}
        if not (_vec3(ax.get('origin')) and _vec3(ax.get('direction')) and _vec3(ax.get('zero_angle_direction'))):
            out.append('2d-axisymmetric frame.axis needs origin, direction, zero_angle_direction ([x,y,z] each)')
        if REVOLVED_LABEL not in (m.get('render_labels') or []):
            out.append('2d-axisymmetric needs render_labels containing %r' % REVOLVED_LABEL)
    names = set()
    for fd in m['fields'] or []:
        n = fd.get('name', '')
        if not n or '__' in n:
            out.append('field name %r is empty or uses "__" (reserved for bands)' % n)
        names.add(n)
        for key in ('unit', 'association', 'kind', 'components', 'basis'):
            if key not in fd:
                out.append('field %s needs %s' % (n, key))
        if fd.get('association') not in ASSOCIATIONS:
            out.append('field %s association must be point or cell' % n)
        if fd.get('kind') not in KINDS:
            out.append('field %s kind must be scalar, vector or tensor' % n)
        elif len(fd.get('components') or []) != KINDS[fd['kind']]:
            out.append('field %s: a %s has %d components' % (n, fd['kind'], KINDS[fd['kind']]))
        if fd.get('basis') not in BASES:
            out.append('field %s basis must be cartesian or cylindrical' % n)
        if fd.get('kind') == 'vector' and m['dimension'] == '2d-axisymmetric' and fd.get('basis') != 'cylindrical':
            out.append('field %s: axisymmetric vectors are in basis (r, theta, z)' % n)
        for b in fd.get('bands') or []:
            if b not in BANDS:
                out.append('field %s band %r is not one of %s' % (n, b, ', '.join(BANDS)))
    if not m['fields']:
        out.append('manifest has no fields')
    if 'region_id' in names:
        out.append('region_id is reserved (the region map)')
    sv = m['solver'] or {}
    for key in ('tier', 'library', 'version', 'linearity', 'method'):
        if not sv.get(key):
            out.append('solver needs %s' % key)
    if sv.get('tier') and sv['tier'] not in TIERS:
        out.append('solver.tier must be one of %s' % ', '.join(TIERS))
    if sv.get('linearity') and sv['linearity'] not in LINEARITY:
        out.append('solver.linearity must be one of %s' % ', '.join(LINEARITY))
    acc = m['accountability'] or {}
    pts = acc.get('points') or {}
    if acc.get('level') != accountability_level(pts):
        out.append('accountability.level %r does not follow from its points (%r)'
                   % (acc.get('level'), accountability_level(pts)))
    for ap, p in pts.items():
        if ap not in AP_POINTS or (p or {}).get('state') not in AP_STATES or not (p or {}).get('reason'):
            out.append('accountability point %s needs a state (%s) and a reason' % (ap, '/'.join(AP_STATES)))
    if not isinstance(m['labels'], list):
        out.append('labels must be a list')
    return out


def accountability_level(points):
    """The highest AP with every point up to it passed or not-applicable ('AP0' when AP1 is not passed)."""
    level = 'AP0'
    for ap in AP_POINTS:
        if (points.get(ap) or {}).get('state') in ('passed', 'not-applicable'):
            level = ap
        else:
            break
    return level


def validate_mesh(m, points, cells, arrays):
    """Data problems: shapes, connectivity, finiteness, declared associations and components ([] = fine).
    points (N, 3); cells (M, 3) triangle node indices; arrays {name: array} with point arrays N long and cell arrays
    M long (the manifest says which, the length only confirms it)."""
    import numpy as np
    out = []
    p = np.asarray(points, dtype=float)
    t = np.asarray(cells)
    if p.ndim != 2 or p.shape[1] != 3 or p.shape[0] < 3:
        return ['points must be an (N >= 3, 3) array']
    if not _finite(p):
        out.append('points contain non-finite values')
    if m.get('dimension', '').startswith('2d') and np.any(p[:, 2] != 0):
        out.append('2-D results keep the third point column 0')
    if m.get('dimension') == '2d-axisymmetric' and np.any(p[:, 0] < 0):
        out.append('axisymmetric section points need r >= 0')
    if t.ndim != 2 or t.shape[1] != 3 or t.shape[0] < 1 or not np.issubdtype(t.dtype, np.integer):
        return out + ['cells must be an (M >= 1, 3) integer triangle array']
    if t.min() < 0 or t.max() >= p.shape[0]:
        return out + ['cell connectivity refers to points that do not exist']
    a = p[t[:, 1], :2] - p[t[:, 0], :2]
    b = p[t[:, 2], :2] - p[t[:, 0], :2]
    if np.any(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) <= 0):
        out.append('degenerate (zero-area) triangles')
    count = {'point': p.shape[0], 'cell': t.shape[0]}
    expect = {}
    for fd in m.get('fields') or []:
        ncomp = KINDS.get(fd.get('kind'), 0)
        expect[fd['name']] = (fd.get('association'), ncomp)
        for b_ in fd.get('bands') or []:
            expect['%s__%s' % (fd['name'], b_)] = (fd.get('association'), ncomp)
    if m.get('regions'):
        expect['region_id'] = ('cell', 1)
    for name, (assoc, ncomp) in expect.items():
        if name not in arrays:
            out.append('array %s is declared but missing' % name)
            continue
        arr = np.asarray(arrays[name], dtype=float)
        shape = (count.get(assoc, -1),) if ncomp == 1 else (count.get(assoc, -1), ncomp)
        if arr.shape != shape:
            out.append('array %s has shape %s; its declaration (%s, %d components) needs %s'
                       % (name, arr.shape, assoc, ncomp, shape))
        elif not _finite(arr):
            out.append('array %s contains non-finite values (a missing value is an absent band, not NaN)' % name)
    for name in arrays:
        if name not in expect:
            out.append('array %s is not declared in the manifest' % name)
    if m.get('regions') and 'region_id' in arrays:
        ids = {int(i) for i in np.asarray(arrays['region_id']).ravel()}
        unknown = ids - {int(k) for k in m['regions']}
        if unknown:
            out.append('region_id values %s are not in the region map' % sorted(unknown))
    return out


# ------------------------------------------------------------------------------------------------------------------
# write / read

def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def run_identity(inputs):
    """16-hex hash of a producer's full input record (canonical JSON: sorted keys, floats as repr). Everything that
    changes the result belongs in it: design revision, current, rotor angle, material dataset revision, solver and
    mesh settings."""
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(',', ':'), default=repr).encode()
                          ).hexdigest()[:16]


def identify(manifest):
    """Give a manifest that states `inputs` its unique identity in place: run_id, display_name (the producer's name),
    name = '<display_name>--<run_id>'. A manifest without inputs keeps its name (legacy producers)."""
    if isinstance(manifest.get('inputs'), dict):
        rid = run_identity(manifest['inputs'])
        disp = manifest.get('display_name') or manifest['name']
        manifest.update(run_id=rid, display_name=disp, name='%s--%s' % (disp, rid))
    return manifest


def write_field_result(out_dir, manifest, points, cells, arrays):
    """Validate, then write <name>.vtu (meshio) and <name>.json (manifest + sha256 + file names).
    -> {'ok', 'vtu', 'manifest_path', 'sha256', 'manifest', 'row'[, 'reused']} or {'ok': False, 'error', 'problems'}.
    A manifest with `inputs` is named by its run identity (identify()). An existing pair is NEVER overwritten: the
    same bytes are reused, different bytes under the same name are refused and the earlier pair is left as it was.
    `arrays` holds every declared field, band and (with regions) region_id; association decides point vs cell data."""
    import numpy as np
    try:
        import meshio
    except ImportError as e:
        return {'ok': False, 'error': 'meshio is not installed here (%s); add meshio to the backend' % e}
    manifest = identify(dict(manifest))
    manifest['format'] = FORMAT
    problems = validate_manifest(manifest) + validate_mesh(manifest, points, cells, arrays)
    if problems:
        return {'ok': False, 'error': 'field result refused: ' + '; '.join(problems), 'problems': problems}
    assoc = {}
    for fd in manifest['fields']:
        assoc[fd['name']] = fd['association']
        for b in fd.get('bands') or []:
            assoc['%s__%s' % (fd['name'], b)] = fd['association']
    assoc['region_id'] = 'cell'
    point_data = {k: np.asarray(v, dtype=float) for k, v in arrays.items() if assoc[k] == 'point'}
    cell_data = {k: [np.asarray(v, dtype=(np.int32 if k == 'region_id' else float))]
                 for k, v in arrays.items() if assoc[k] == 'cell'}
    os.makedirs(out_dir, exist_ok=True)
    name = manifest['name']
    vtu = os.path.join(out_dir, name + '.vtu')
    mpath = os.path.join(out_dir, name + '.json')
    tmp = os.path.join(out_dir, '.%s.%d.tmp.vtu' % (name, os.getpid()))
    meshio.write(tmp, meshio.Mesh(np.asarray(points, dtype=float), [('triangle', np.asarray(cells, dtype=np.int64))],
                                  point_data=point_data, cell_data=cell_data), binary=True, compression=None)
    sha = _sha256(tmp)
    if os.path.exists(vtu) or os.path.exists(mpath):
        os.remove(tmp)
        try:
            with open(mpath) as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            old = {}
        if old.get('sha256') == sha and _sha256(vtu) == sha and old.get('run_id') == manifest.get('run_id'):
            return {'ok': True, 'vtu': vtu, 'manifest_path': mpath, 'sha256': sha, 'manifest': old,
                    'row': row_kwargs(old, vtu, mpath), 'reused': True}
        return {'ok': False, 'problems': ['name-collision'],
                'error': 'field result refused: %s already holds a different result under this name; the earlier '
                         'pair is kept unchanged (state the run inputs so each run gets its own identity)' % name}
    os.replace(tmp, vtu)
    manifest['file'] = os.path.basename(vtu)
    manifest['sha256'] = sha
    manifest['meshio_version'] = meshio.__version__
    with open(mpath, 'w') as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
    return {'ok': True, 'vtu': vtu, 'manifest_path': mpath, 'sha256': manifest['sha256'], 'manifest': manifest,
            'row': row_kwargs(manifest, vtu, mpath)}


def row_kwargs(manifest, vtu, mpath):
    """FieldResultSet constructor kwargs for a written result (the row points at the files; the files are the data)."""
    s = manifest['sample']
    return {'name': manifest['name'], 'model_ref': manifest.get('model_ref', ''),
            'run_ref': manifest.get('run_ref', ''), 'step': int(manifest['step']), 'sample_kind': s['kind'],
            'time_s': float(s['time_s']) if s.get('time_s') is not None else 0.0,
            'sweep_ref': s.get('sweep_ref', '') or '', 'dimension': manifest['dimension'],
            'reduction_json': json.dumps(manifest.get('reduction') or {}),
            'frame_json': json.dumps(manifest['frame']), 'fields_json': json.dumps(manifest['fields']),
            'regions_json': json.dumps(manifest.get('regions') or {}),
            'honesty_labels_json': json.dumps({'labels': manifest['labels'],
                                               'render_labels': manifest.get('render_labels') or []}),
            'solver_json': json.dumps(manifest['solver']),
            'accountability_json': json.dumps(manifest['accountability']),
            'file_ref': vtu, 'manifest_ref': mpath, 'sha256': manifest['sha256'],
            'notes': manifest.get('notes', ''), 'display_name': manifest.get('display_name') or manifest['name'],
            'run_id': manifest.get('run_id', ''), 'inputs_json': json.dumps(manifest.get('inputs') or {},
                                                                              sort_keys=True)}


def read_field_result(manifest_path):
    """The consumer side: load manifest + VTU, refuse on any problem (hash, metadata, data).
    -> {'ok', 'manifest', 'points', 'cells', 'arrays'} or {'ok': False, 'error', 'problems'}."""
    import numpy as np
    import meshio
    try:
        with open(manifest_path) as fh:
            m = json.load(fh)
    except (OSError, ValueError) as e:
        return {'ok': False, 'error': 'manifest unreadable: %s' % e, 'problems': [str(e)]}
    vtu = os.path.join(os.path.dirname(manifest_path), m.get('file', ''))
    if m.get('format') != FORMAT:
        return {'ok': False, 'error': 'unknown format %r' % m.get('format'), 'problems': ['format']}
    if not os.path.isfile(vtu):
        return {'ok': False, 'error': 'VTU %s missing' % vtu, 'problems': ['file']}
    if _sha256(vtu) != m.get('sha256'):
        return {'ok': False, 'error': 'VTU hash does not match the manifest (file changed after writing)',
                'problems': ['sha256']}
    mesh = meshio.read(vtu)
    tris = [c.data for c in mesh.cells if c.type == 'triangle']
    if len(tris) != 1 or len(mesh.cells) != 1:
        return {'ok': False, 'error': 'expected one triangle block', 'problems': ['cells']}
    arrays = {k: np.asarray(v) for k, v in mesh.point_data.items()}
    arrays.update({k: np.asarray(v[0]) for k, v in mesh.cell_data.items()})
    problems = validate_manifest(m) + validate_mesh(m, mesh.points, tris[0], arrays)
    if problems:
        return {'ok': False, 'error': 'field result refused: ' + '; '.join(problems), 'problems': problems}
    return {'ok': True, 'manifest': m, 'points': np.asarray(mesh.points), 'cells': np.asarray(tris[0]),
            'arrays': arrays}


# ------------------------------------------------------------------------------------------------------------------
# producer helpers

def curl_az(points, cells, a_z):
    """B = curl(A_z e_z) for a P1 (piecewise-linear) A_z on triangles: B = (dA/dy, -dA/dx, 0), constant per cell.
    The gradient of the linear interpolant on triangle (p0, p1, p2) solves [p1-p0; p2-p0] g = [a1-a0; a2-a0]."""
    import numpy as np
    p = np.asarray(points, dtype=float)[:, :2]
    t = np.asarray(cells)
    a = np.asarray(a_z, dtype=float)
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    d1, d2 = a[t[:, 1]] - a[t[:, 0]], a[t[:, 2]] - a[t[:, 0]]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    with np.errstate(divide='ignore', invalid='ignore'):     # degenerate triangles -> non-finite, refused by validate
        gx = (d1 * e2[:, 1] - d2 * e1[:, 1]) / det
        gy = (e1[:, 0] * d2 - e2[:, 0] * d1) / det
    return np.stack([gy, -gx, np.zeros_like(gx)], axis=1)


def planar_frame(name='study-xy'):
    return {'name': name, 'handedness': 'right', 'length_unit': 'm', 'point_columns': ['x', 'y', '0'],
            'transform': None, 'transform_applied': False}


def axisymmetric_frame(origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), zero_angle=(1.0, 0.0, 0.0),
                       name='study-rz'):
    return {'name': name, 'handedness': 'right', 'length_unit': 'm', 'point_columns': ['r', 'z', '0'],
            'transform': None, 'transform_applied': False,
            'axis': {'origin': list(origin), 'direction': list(direction), 'zero_angle_direction': list(zero_angle)}}


def field(name, unit, association, kind='scalar', basis='cartesian', components=None, description='', bands=()):
    comps = components or {'scalar': ['value'], 'vector': (['r', 'theta', 'z'] if basis == 'cylindrical'
                                                           else ['x', 'y', 'z'])}.get(kind)
    return {'name': name, 'unit': unit, 'association': association, 'kind': kind, 'basis': basis,
            'components': list(comps or []), 'description': description, 'bands': list(bands)}


def structured_triangles(x0, x1, y0, y1, nx, ny):
    """A structured triangulation of [x0,x1] x [y0,y1] (each square split in two), points in z = 0."""
    import numpy as np
    xs, ys = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    X, Y = np.meshgrid(xs, ys)
    pts = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], axis=1)
    tris = []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            b, c, d = a + 1, a + nx + 1, a + nx + 2
            tris += [[a, b, d], [a, d, c]]
    return pts, np.asarray(tris, dtype=np.int64)


def from_magnetostatic_2d(result, name, model_ref='', run_ref='', step=0, regions=None, region_of_cell=None,
                          accountability=None, labels=()):
    """A field result from fem_engine.solve_magnetostatic_2d(include_field=True), unchanged values: A_z (point, Wb/m)
    as the solver returned it, B_T (cell, T) = curl A_z computed here. -> (manifest, points, cells, arrays)."""
    import numpy as np
    from importlib.metadata import version
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld:
        raise ValueError('needs an ok result solved with include_field=True')
    p2 = np.asarray(fld['points'], dtype=float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], dtype=np.int64)
    a_z = np.asarray(fld['aZ'], dtype=float)
    arrays = {'A_z_Wb_m': a_z, 'B_T': curl_az(pts, tris, a_z)}
    fields = [field('A_z_Wb_m', 'Wb/m', 'point', description='out-of-plane magnetic vector potential (P1 nodal)'),
              field('B_T', 'T', 'cell', kind='vector',
                    description='B = curl(A_z e_z), constant per triangle (gradient of the P1 interpolant)')]
    manifest = {'name': name, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
                'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-planar', 'reduction': {},
                'frame': planar_frame(), 'fields': fields,
                'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                           'linearity': 'linear', 'method': result.get('method', '')},
                'accountability': accountability or {'level': 'AP0', 'points': {}},
                'labels': list(labels) + [result.get('validity', '')] + list(result.get('warnings') or []),
                'notes': 'inductanceH=%r peakBT=%r depth_m=%r' % (result.get('inductanceH'), result.get('peakBT'),
                                                                  result.get('depth'))}
    if regions:
        manifest['regions'] = regions
        arrays['region_id'] = np.asarray(region_of_cell, dtype=np.int32)
    manifest['labels'] = [x for x in manifest['labels'] if x]
    return manifest, pts, tris, arrays


def unrolled_ring_frame(r_mean_m, r_inner_m, r_outer_m, period_m, poles=None, name='unrolled-ring'):
    """A planar section that is an axial-flux ring cut at the mean radius and unrolled: x runs round the ring
    (circumferential, theta = x / r_mean), y is axial. ring{} tells a renderer how to wrap it; it must label every
    wrapped frame (WRAP_LABEL) because the radial variation was not solved (arc mfv, D-mfv-4)."""
    f = planar_frame(name)
    f['ring'] = {'r_mean_m': float(r_mean_m), 'r_inner_m': float(r_inner_m), 'r_outer_m': float(r_outer_m),
                 'period_m': float(period_m), 'poles': poles, 'x_is': 'circumferential arc length at r_mean',
                 'y_is': 'axial'}
    return f


WRAP_LABEL = '2-D section at the mean radius, wrapped round the ring; radial variation not solved'


def from_magnetostatic_2d_nl(result, name, model_ref='', run_ref='', step=0, regions=None, frame=None,
                             accountability=None, labels=(), sample=None):
    """A field result from fem_planar_magnetostatic_nl.solve_planar_magnetostatic_nl(include_field=True), the
    solver's values unchanged (arc mfv, mfv-1):
      A_z (point, Wb/m)          flux lines are its contours
      B   (cell, T, vector)      as the engine evaluated it, plus |B|
      H   (cell, A/m, vector)    = nu(|B|) B, nu from the region's B-H curve at the solved |B|, plus |H|
      mu_r (cell)                = 1 / (mu0 nu): secant permeability, shows saturation
      J_z (cell, A/m^2)          the source current density (zero outside coils)
    regions {id: {name, part_ref}} maps the engine's owner index (-2 air, -1 coil, i = regions[i]) to region_id:
    pass ids for every owner value present, or None to get a generic map. -> (manifest, points, cells, arrays)"""
    import numpy as np
    from importlib.metadata import version
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld or 'nu_cell' not in fld:
        raise ValueError('needs an ok nonlinear planar result solved with include_field=True')
    p2 = np.asarray(fld['points'], dtype=float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], dtype=np.int64)
    bxy = np.asarray(fld['B_xy_cell'], dtype=float)
    b = np.column_stack([bxy, np.zeros(len(bxy))])
    nu = np.asarray(fld['nu_cell'], dtype=float)
    h = b * nu[:, None]
    mu0 = 4e-7 * math.pi
    arrays = {'A_z_Wb_m': np.asarray(fld['aZ'], dtype=float), 'B_T': b, 'B_mag_T': np.linalg.norm(b, axis=1),
              'H_A_m': h, 'H_mag_A_m': np.linalg.norm(h, axis=1), 'mu_r': 1.0 / (mu0 * nu),
              'J_z_A_m2': np.asarray(fld['J_z_cell'], dtype=float)}
    fields = [field('A_z_Wb_m', 'Wb/m', 'point', description='out-of-plane magnetic vector potential (P1 nodal); '
                                                             'flux lines are its contours'),
              field('B_T', 'T', 'cell', kind='vector', description='flux density, constant per triangle'),
              field('B_mag_T', 'T', 'cell', description='|B|'),
              field('H_A_m', 'A/m', 'cell', kind='vector', description='H = nu(|B|) B from the region B-H curve'),
              field('H_mag_A_m', 'A/m', 'cell', description='|H|'),
              field('mu_r', '1', 'cell', description='secant relative permeability B / (mu0 H): low in saturated '
                                                     'steel, 1 in air and copper'),
              field('J_z_A_m2', 'A/m^2', 'cell', description='source current density out of the plane (coils)')]
    owner = np.asarray(fld['owner_cell'], dtype=np.int64)
    if regions is None:
        regions = {int(o): {'name': {-2: 'air', -1: 'coil'}.get(int(o), 'region-%d' % o), 'part_ref': ''}
                   for o in sorted(set(owner.tolist()))}
    region_id = owner + 2                                   # -2 air -> 0, -1 coil -> 1, region i -> i + 2
    rmap = {str(int(k) + 2): v for k, v in regions.items()}
    fr = frame or planar_frame()
    lab = list(labels) + [result.get('validity', '')] + list(result.get('warnings') or [])
    if fr.get('ring'):
        lab.append(WRAP_LABEL)
    manifest = {'name': name, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
                'sample': sample or {'kind': 'static', 'time_s': None}, 'dimension': '2d-planar', 'reduction': {},
                'frame': fr, 'fields': fields, 'regions': rmap,
                'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                           'linearity': 'nonlinear-material', 'method': result.get('method', '')},
                'accountability': accountability or {'level': 'AP0', 'points': {}},
                'labels': [x for x in lab if x],
                'notes': 'fluxLinkageWb=%r energyJ=%r peakBT=%r depth_m=%r newton=%r' % (
                    result.get('fluxLinkageWb'), result.get('energyJ'), result.get('peakBT'), result.get('depthM'),
                    result.get('newtonIterations'))}
    arrays['region_id'] = region_id.astype(np.int32)
    return manifest, pts, tris, arrays


def _export_magnetostatic_2d_nl(result, name, model_ref, accountability, reduction=None):
    return from_magnetostatic_2d_nl(result, name, model_ref=model_ref, accountability=accountability)


# ------------------------------------------------------------------------------------------------------------------
# runs leave field results (mpe-2): model_execution calls persist_from_run after a successful run

def _export_magnetostatic_2d(result, name, model_ref, accountability, reduction=None):
    return from_magnetostatic_2d(result, name, model_ref=model_ref, accountability=accountability)


def from_axisym_magnetostatic(result, name, model_ref='', run_ref='', step=0, reduction=None, accountability=None,
                              labels=(), regions=None, region_of_cell=None):
    """A field result from fem_axisym_magnetostatic.solve_axisym_magnetostatic(include_field=True), values unchanged:
    A_phi (point, Wb/m) as solved and B (cell, T) in basis (r, theta, z) as the engine evaluated it. Points are the
    (r, z) section; the study's axis (reduction.axis) places it in the world and is copied into the frame.
    regions {id: {name, part_ref}} with region_of_cell (one id per triangle) adds the region_id cell array.
    -> (manifest, points, cells, arrays)"""
    import numpy as np
    from importlib.metadata import version
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld:
        raise ValueError('needs an ok result solved with include_field=True')
    p2 = np.asarray(fld['points'], dtype=float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], dtype=np.int64)
    brz = np.asarray(fld['B_rz_cell'], dtype=float)
    arrays = {'A_phi_Wb_m': np.asarray(fld['aPhi'], dtype=float),
              'B_T': np.stack([brz[:, 0], np.zeros(len(brz)), brz[:, 1]], axis=1)}
    axis = ((reduction or {}).get('axis') or {})
    origin, direction = axis.get('point') or [0.0, 0.0, 0.0], axis.get('direction') or [0.0, 0.0, 1.0]
    zero = [1.0, 0.0, 0.0] if abs(direction[0]) < 0.9 * math.sqrt(sum(d * d for d in direction)) else [0.0, 1.0, 0.0]
    fields = [field('A_phi_Wb_m', 'Wb/m', 'point', description='azimuthal magnetic vector potential A_phi (P1 nodal)'),
              field('B_T', 'T', 'cell', kind='vector', basis='cylindrical',
                    description='B = curl(A_phi e_phi) per cell: B_r = -dA/dz, B_z = dA/dr + A/r at the centroid')]
    manifest = {'name': name, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
                'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-axisymmetric',
                'reduction': {'axis': {'point': list(origin), 'direction': list(direction)}},
                'frame': axisymmetric_frame(origin=origin, direction=direction, zero_angle=zero),
                'fields': fields,
                'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                           'linearity': 'linear', 'method': result.get('method', '')},
                'accountability': accountability or {'level': 'AP0', 'points': {}},
                'labels': [x for x in list(labels) + [result.get('validity', '')] + list(result.get('warnings') or [])
                           if x],
                'render_labels': [REVOLVED_LABEL],
                'notes': 'inductanceH=%r peakBT=%r; section z is measured from the box bottom along the axis'
                         % (result.get('inductanceH'), result.get('peakBT'))}
    if regions:
        manifest['regions'] = regions
        arrays['region_id'] = np.asarray(region_of_cell, dtype=np.int32)
    return manifest, pts, tris, arrays


def _export_axisym_magnetostatic(result, name, model_ref, accountability, reduction=None):
    return from_axisym_magnetostatic(result, name, model_ref=model_ref, reduction=reduction,
                                     accountability=accountability)


def from_axisym_elasticity(result, name, model_ref='', run_ref='', step=0, reduction=None, accountability=None,
                           labels=()):
    """A field result from fem_axisym_elasticity.solve_axisym_elasticity(include_field=True), values unchanged:
    u (point, m) in basis (r, theta, z) at the mesh vertices, the stress components sigma_rr / sigma_tt / sigma_zz /
    sigma_rz and von Mises (cell, Pa, each the mean over the cell). -> (manifest, points, cells, arrays)"""
    import numpy as np
    from importlib.metadata import version
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld:
        raise ValueError('needs an ok result solved with include_field=True')
    p2 = np.asarray(fld['points'], dtype=float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], dtype=np.int64)
    u = np.asarray(fld['u_rz'], dtype=float)
    sc = np.asarray(fld['stress_cell'], dtype=float)
    arrays = {'u_m': np.stack([u[:, 0], np.zeros(len(u)), u[:, 1]], axis=1),
              'sigma_rr_Pa': sc[:, 0], 'sigma_tt_Pa': sc[:, 1], 'sigma_zz_Pa': sc[:, 2], 'sigma_rz_Pa': sc[:, 3],
              'sigma_vm_Pa': np.asarray(fld['vm_cell'], dtype=float)}
    axis = ((reduction or {}).get('axis') or {})
    origin, direction = axis.get('point') or [0.0, 0.0, 0.0], axis.get('direction') or [0.0, 0.0, 1.0]
    zero = [1.0, 0.0, 0.0] if abs(direction[0]) < 0.9 * math.sqrt(sum(d * d for d in direction)) else [0.0, 1.0, 0.0]
    fields = [field('u_m', 'm', 'point', kind='vector', basis='cylindrical',
                    description='displacement at the vertices (show magnification explicitly)')]
    for k, d in (('sigma_rr_Pa', 'radial stress'), ('sigma_tt_Pa', 'hoop stress'), ('sigma_zz_Pa', 'axial stress'),
                 ('sigma_rz_Pa', 'r-z shear stress'), ('sigma_vm_Pa', 'von Mises stress')):
        fields.append(field(k, 'Pa', 'cell', description=d + ' (mean over the cell)'))
    manifest = {'name': name, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
                'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-axisymmetric',
                'reduction': {'axis': {'point': list(origin), 'direction': list(direction)}},
                'frame': axisymmetric_frame(origin=origin, direction=direction, zero_angle=zero),
                'fields': fields,
                'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                           'linearity': 'linear', 'method': result.get('method', '')},
                'accountability': accountability or {'level': 'AP0', 'points': {}},
                'labels': [x for x in list(labels) + [result.get('validity', '')] + list(result.get('warnings') or [])
                           if x] + ['ends: %s' % result.get('ends', '')],
                'render_labels': [REVOLVED_LABEL],
                'notes': 'uRInnerM=%r sigmaVmMaxPa=%r; section z is measured from the z = 0 end along the axis'
                         % (result.get('uRInnerM'), result.get('sigmaVmMaxPa'))}
    return manifest, pts, tris, arrays


def _export_axisym_elasticity(result, name, model_ref, accountability, reduction=None):
    return from_axisym_elasticity(result, name, model_ref=model_ref, reduction=reduction, accountability=accountability)


def from_scalar_field(result, name, value_key, value_unit, flux_key, flux_unit, model_ref='', run_ref='', step=0,
                      reduction=None, accountability=None, labels=(), extra_cells=()):
    """A field result from fem_scalar_field (heat or current), values unchanged: the scalar at the vertices (point),
    its flux per cell (vector; axisymmetric basis (r, theta, z), planar (x, y, z)), and extra cell scalars.
    -> (manifest, points, cells, arrays)"""
    import numpy as np
    from importlib.metadata import version
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld:
        raise ValueError('needs an ok result solved with include_field=True')
    axi = result.get('geometry') == 'axisymmetric'
    p2 = np.asarray(fld['points'], dtype=float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], dtype=np.int64)
    q = np.asarray(fld[flux_key + '_cell'], dtype=float)
    vec = (np.stack([q[:, 0], np.zeros(len(q)), q[:, 1]], axis=1) if axi
           else np.stack([q[:, 0], q[:, 1], np.zeros(len(q))], axis=1))
    vname = {'T_K': 'T_K', 'V': 'V_V'}[value_key]
    arrays = {vname: np.asarray(fld[value_key], dtype=float), flux_key: vec}
    fields = [field(vname, value_unit, 'point', description='at the vertices (P2 solution)'),
              field(flux_key, flux_unit, 'cell', kind='vector', basis='cylindrical' if axi else 'cartesian',
                    description='flux -c grad u, mean over the cell')]
    for key, unit, desc in extra_cells:
        arrays[key] = np.asarray(fld[key + '_cell'], dtype=float)
        fields.append(field(key, unit, 'cell', description=desc))
    manifest = {'name': name, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
                'sample': {'kind': 'static', 'time_s': None},
                'dimension': '2d-axisymmetric' if axi else '2d-planar', 'fields': fields,
                'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                           'linearity': 'linear', 'method': result.get('method', '')},
                'accountability': accountability or {'level': 'AP0', 'points': {}},
                'labels': [x for x in list(labels) + [result.get('validity', '')] + list(result.get('warnings') or [])
                           if x]}
    if axi:
        axis = ((reduction or {}).get('axis') or {})
        origin, direction = axis.get('point') or [0.0, 0.0, 0.0], axis.get('direction') or [0.0, 0.0, 1.0]
        zero = [1.0, 0.0, 0.0] if abs(direction[0]) < 0.9 * math.sqrt(sum(d * d for d in direction)) else [0., 1., 0.]
        manifest.update(reduction={'axis': {'point': list(origin), 'direction': list(direction)}},
                        frame=axisymmetric_frame(origin=origin, direction=direction, zero_angle=zero),
                        render_labels=[REVOLVED_LABEL])
    else:
        manifest.update(reduction=reduction or {}, frame=planar_frame())
    return manifest, pts, tris, arrays


def _export_heat(result, name, model_ref, accountability, reduction=None):
    return from_scalar_field(result, name, 'T_K', 'K', 'q_W_m2', 'W/m2', model_ref=model_ref, reduction=reduction,
                             accountability=accountability)


def _export_current(result, name, model_ref, accountability, reduction=None):
    return from_scalar_field(result, name, 'V', 'V', 'J_A_m2', 'A/m2', model_ref=model_ref, reduction=reduction,
                             accountability=accountability,
                             extra_cells=[('joule_W_m3', 'W/m3', 'Joule heat |J|^2 / sigma (the heat source it '
                                                                'hands to heat conduction)')])


#: registry key -> exporter(result, name, model_ref, accountability, reduction) -> (manifest, points, cells, arrays).
#: An engine listed here leaves a FieldResultSet when its run returns a field; the others return scalars only.
FIELD_EXPORTERS = {
    'fem.magnetostatic-2d': _export_magnetostatic_2d,
    'fem.magnetostatic-2d-nl': _export_magnetostatic_2d_nl,
    'fem.axisym-magnetostatic': _export_axisym_magnetostatic,
    'fem.axisym-elasticity': _export_axisym_elasticity,
    'fem.axisym-heat': _export_heat,
    'fem.axisym-current': _export_current,
    'fem.planar-current': _export_current,
}


def _run_accountability(picked):
    """What a single run can claim. AP1 needs the study to state its physics (resolved through domain.physics +
    dimension); AP2 needs a reference compared in this run, which a run alone never does."""
    if picked and picked.get('ok'):
        ap1 = {'state': 'passed', 'reason': 'the study states physics %s, dimension %s; the cell states its assumption'
                                            % (picked.get('physics'), picked.get('dimension'))}
    else:
        ap1 = {'state': 'not-yet', 'reason': 'the study names an engine template, not its physics and dimension'}
    pts = {'AP1': ap1, 'AP2': {'state': 'not-yet', 'reason': 'no reference compared in this run'}}
    return {'level': accountability_level(pts), 'points': pts}


def _existing(manager, model_name):
    table = (getattr(manager, 'objectTables', None) or {}).get('FieldResultSet') or {}
    return [r for r in table.values()
            if (r.get('model_ref') if isinstance(r, dict) else getattr(r, 'model_ref', '')) == model_name]


def persist_from_run(manager, model_name, engine_key, payload, picked=None, out_dir='', reduction=None):
    """Write the run's field (if its engine has an exporter and the run returned one) and add the FieldResultSet row.
    -> None (nothing to export), {'ok': True, 'name', 'vtu', 'manifest', 'sha256', 'persisted'} or a refusal."""
    exporter = FIELD_EXPORTERS.get(engine_key)
    if exporter is None or not (payload or {}).get('field'):
        return None
    step = len(_existing(manager, model_name))
    name = '%s-field-%d' % (model_name, step)
    try:
        m, p, t, arrays = exporter(dict(payload, ok=True), name, model_name, _run_accountability(picked),
                                   reduction=reduction)
    except Exception as e:                                   # a malformed field never fails the run itself
        return {'ok': False, 'error': 'field export failed: %s: %s' % (type(e).__name__, e)}
    m['step'] = step
    w = write_field_result(out_dir or os.path.join(results_dir(), model_name), m, p, t, arrays)
    if not w['ok']:
        return {'ok': False, 'error': w['error']}
    out = {'ok': True, 'name': name, 'vtu': w['vtu'], 'manifest': w['manifest_path'], 'sha256': w['sha256'],
           'accountability': m['accountability']['level']}
    out.update(save_row(manager, name, w['row']))
    return out


def save_row(manager, name, row_kwargs):
    """Add one FieldResultSet row (write_field_result's 'row'). -> {'persisted': bool[, 'persist_error']}."""
    table = getattr(manager, 'objectTables', None)
    try:
        if not hasattr(manager, 'getObjectTyping'):          # a plain table manager (selftests) holds dict rows
            table.setdefault('FieldResultSet', {})[name] = dict(row_kwargs)
            manager.db.saveInstanceInDB(SimpleNamespace(**row_kwargs))
        else:
            row = FieldResultSet(manager=manager, **row_kwargs)
            manager.db.saveInstanceInDB(row)
        return {'persisted': True}
    except Exception as e:
        return {'persisted': False, 'persist_error': '%s: %s' % (type(e).__name__, e)}
