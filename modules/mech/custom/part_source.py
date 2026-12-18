"""
@module mech.custom.part_source

dma-2 (EMBEDDED_PLAN_SET_REVIEW_R1 §3.3): a GENERATED part becomes a catalogue part. One AnalysisCall entry point
(`fn(manager, **params) -> dict`, seeded in mech_part_source_seed as `mech-part-from-source`, run through
/executeSolutionStepped as `mech-run-part-from-source`):

  part_from_source(manager, source, material='', recipe='')
      source = 'MechExtrusionBeam:<name>'        a lattice beam row (custom/extrusion_rows)
             | 'MechExtrusionFitting:<name>'     a joining plate, end cap or slot cover row
             | 'tslot-corner-cube:<configuration>'   a corner cube size (custom/families/corner_cube)
             | 'tslot-corner-cube-3way:<configuration>'   a three-way corner cube (custom/families/corner_cube_3way)
             | 'parametric:<family>'             a parametric_parts recipe (recipe = its JSON; '' = the default)
      -> one MechPartVariant (source_kind 'generated', source_ref = source) plus its MechFeature rows and its mass.

Nothing here draws geometry. Every number comes from the generator that already owns the part:
  beam     extrusion_beam.analyse over the resolved beam (slot runs, end bores, length); mass = the beam row's own
           mass_kg (extrusion_rows._beam_evaluate_row, the row is evaluated first when it never was)
  fitting  extrusion_fittings.build / cap_parts (holes, keys, thickness); mass = the fitting row's mass_g
  cube     corner_cube.build (configuration, screw holes, key); volume = the FreeCAD volume of the SAME CSG rows,
           measured headless on econ 2026-11-28 (corner_cube.native_shape, FreeCAD 1.1.4) and pinned to the build
           identity; an edited or unknown identity gets volume -1 (knob: run the native relay)
  cube3    corner_cube_3way.build (three faces, three counterbores, three keys); volume = the FreeCAD volume of the
           same CSG rows, measured by custom/freecad/corner3_probe.py (FreeCAD 1.1.4, 2026-11-28) and pinned to the
           build identity exactly as the two-way cube is
  recipe   parametric_parts.compile_recipe (interfaces); volume by closed form for the four primitive families
Mass for the cube and the recipe needs a density: the core material model (extrusion_rows.material_check).
No density -> mass -1, basis 'undetermined', and the reason is in the notes.

Rows are made with manager= (or updated by attribute) through library_rows._put and persisted by Polari
(schedule_persist); nothing is deleted. A variant is keyed by its source AND the generator identity
('<source>@<identity 12>'), so editing the source makes a new variant and the old one keeps its meaning.
Each new definition is also recorded once as a MechBenchGeneratedPart (kind MechPartVariant / MechFeature,
INSERT OR IGNORE: the Bench path for generated catalogue entries), so the Bench resolves it like its own.
"""
import json
import math

from mech import mech_catalog_basis as catalog
from mech import mech_bench_basis as bench
from mech.custom.library_rows import _all, _g, _persist, _put

PROV = 'dma-2'

#: corner_cube configuration -> (build identity[:24], FreeCAD volume mm3). Measured 2026-11-28 on econ with
#: ~/opt/freecad/bin/freecadcmd over corner_cube.build(..., emit_equations=False) -> native_shape(...).Volume;
#: every shape was one valid solid. The same numbers are in AI-Notes/designs/mech-reference/
#: corner_cube_native_report.json (the native selftest's report: 2020 is +0.53 %, 3030 +0.27 % over the author's
#: STEP, inside its omitted-detail budget).
CUBE_NATIVE_VOLUME_MM3 = {
    '2020': ('e7b9882d218ce20bcfef6d60', 3474.42),
    '3030': ('285d571675320685495f54bb', 15004.98),
    '1515-misumi-hfs3': ('a868ec756eddc40843f4eec3', 1873.04),
    '2020-misumi-hfs5': ('a63f11f24e299ea3ab110262', 4166.66),
    '4040-item-8': ('e1cf28a3704c7af5c8a236ea', 39120.58),
    '4040-misumi-hfs8': ('0517ab88cc9c1ff2bbd6489f', 31323.69),
    '4545-misumi-hfs8': ('3bdf617543348ad1d2348607', 48475.42),
    '5050-misumi-hfs6': ('7b84747ea1b9cf6494b73fa7', 80763.15),
    '5050-misumi-hfs8': ('a5bc4b06f6fbfdb6dfbd5b65', 70401.92),
}
#: corner_cube_3way configuration -> (build identity[:24], FreeCAD volume mm3). Measured 2026-11-28 on econ with
#: ~/opt/freecad/bin/freecadcmd custom/freecad/corner3_probe.py (FreeCAD 1.1.4 R20260928) over
#: corner_cube_3way.build(..., emit_equations=False) -> native_shape(...).Volume; one valid solid each. The probe's
#: full record (screw, access, key and overhang checks) is custom/families/corner_cube_3way_probe.py (RECORD).
CUBE3_NATIVE_VOLUME_MM3 = {
    '2020': ('2a2c43d9671a0f231267b3b1', 4875.61),
    '3030': ('f58a4cb31f33f2d2b355a48b', 16926.35),
}
#: The corner cube is a printed part (Malawey's corner20 / corner30 are printed); its family default material.
CUBE_MATERIAL = 'pla'
CUBE_CONDITION = 'printed-XY'
#: parametric_parts interface kind -> MechFeature kind (catalog._shared.FEATURE_KINDS).
RECIPE_KINDS = {'plane': 'face', 'bore': 'bore', 'axial': 'shaft', 'counterbored-through-hole': 'counterbore',
                'slot-key': 'key'}           # bracket corner: the corner-bracket's alignment tab (a key in a slot)


def _j(value):
    return json.dumps(value, sort_keys=True)


def _thread_key(size):
    from mech.custom.catalog_import import thread_key
    size = size.split()[0]
    try:
        return thread_key(size)
    except KeyError:
        return size


def slot_key(opening_mm, pitch_mm):
    """The compatibility key of a lattice slot: opening / pitch ('slot-8/30'). A corner cube key for the same
    opening and profile size carries the same key, so the pairing lookup matches them."""
    return 'slot-%g/%g' % (opening_mm, pitch_mm)


def _feature(variant, tag, kind, key, role, origin, axis, extent=-1.0, dims=None, dof_free=(), basis='derived',
             notes=''):
    return dict(name='%s:%s' % (variant, tag), variant_ref=variant, kind=kind, key=key, role=role,
                origin_json=_j([round(float(v), 4) for v in origin]), axis_json=_j([float(v) for v in axis]),
                extent_mm=float(extent), dims_json=_j(dims or {}), dof_free_json=_j(list(dof_free)),
                load_rating_json=_j({'axial_n': -1, 'shear_n': -1, 'moment_nm': -1, 'basis': 'undetermined'}),
                basis=basis, is_prior=True, provenance_id=PROV, notes=notes)


def _density(manager, material, condition=''):
    from mech.custom.extrusion_rows import material_check
    mc = material_check(manager, material, ['fdm-print', 'casting', 'machining'], condition=condition)
    return mc['density'], mc['material'], mc['status']


def _find(manager, cls, name):
    return next((r for r in _all(manager, cls) if _g(r, 'name') == name), None)


# ---- per source ------------------------------------------------------------------------------------------------

def _from_beam(manager, name):
    from mech.custom import extrusion_rows as er
    from mech.custom.families import extrusion_beam as eb
    from mech.custom.families import extrusion_lattice as el
    row = er._beam(manager, name)
    if row is None:
        return None, dict(ok=False, error='no MechExtrusionBeam named %r' % name,
                          suggestion=dict(knob='source', evidence=sorted(_g(r, 'name') for r in _all(manager, 'MechExtrusionBeam'))[:20]))
    if _g(row, 'status') != 'valid' or not _g(row, 'evaluated_at'):
        er._beam_evaluate_row(manager, row)
    if _g(row, 'status') != 'valid':
        return None, dict(ok=False, error='beam %r is %s: %s' % (name, _g(row, 'status'), _g(row, 'problems_json')))
    beam, missing = er._resolve_beam(manager, json.loads(_g(row, 'beam_json') or '{}'))
    a = eb.analyse(beam)
    if missing or a['problems']:
        return None, dict(ok=False, error='beam %r refused: %s' % (name, missing or a['problems']))
    spec = a['_resolved'][0]['spec']
    sysd = el.SYSTEMS[spec['system']]
    p, L = sysd['pitch_mm'], a['length_mm']
    x0, y0 = -spec['nx'] * p / 2, -spec['ny'] * p / 2
    identity = _g(row, 'identity')
    v = 'gen-beam-%s@%s' % (name, identity[:12])
    key = slot_key(sysd['slot_opening_mm'], p)
    w, h = spec['nx'] * p, spec['ny'] * p
    feats = [_feature(v, 'end:start', 'face', 'plane', 'plane', (0, 0, 0), (0, 0, -1), dims={'normal': [0, 0, -1],
                      'area_mm2': -1}, dof_free=('tx', 'ty', 'rz'), notes='beam start face; the part datum is its centre'),
             _feature(v, 'end:end', 'face', 'plane', 'plane', (0, 0, L), (0, 0, 1), dims={'normal': [0, 0, 1],
                      'area_mm2': -1}, dof_free=('tx', 'ty', 'rz'), notes='beam end face')]
    sloped = {}
    if el.lip_underside_deg(sysd) > 0:          # flat-printable slot: only on sloped systems (flat rows unchanged)
        sh = el.undercut_shape(sysd)
        sloped = {'lip_underside_deg': sh['theta_deg'], 'inner_width_effective': sh['widest_mm']}
    for r in a['slot_runs']:                    # one channel per continuous run of one open slot
        i, j, s = r['side'].split(',')
        ox, oy = el.OUT[s]
        cx, cy = x0 + (int(i) + 0.5) * p + ox * p / 2, y0 + (int(j) + 0.5) * p + oy * p / 2
        feats.append(_feature(v, 'slot:%s:%g' % (r['side'], r['start_mm']), 'slot', key, 'channel',
                              (cx, cy, r['start_mm']), (0, 0, 1), extent=r['end_mm'] - r['start_mm'],
                              dims=dict({'opening': sysd['slot_opening_mm'], 'depth': sysd['slot_depth_mm'],
                                         'inner_width': sysd['slot_undercut_mm'], 'side_kind': r['kind'],
                                         'slot_lip_mm': sysd['slot_lip_mm'], 'pitch_mm': p,
                                         'outward': [ox, oy, 0], 'ends': r['ends']}, **sloped),
                              dof_free=('tz',), notes='slot run %g..%g mm, %s' % (r['start_mm'], r['end_mm'], r['ends'])))
    for where, z, ax in (('start', 0.0, -1), ('end', L, 1)):
        for b in a['end_bores'][where]:
            cx, cy = b['centre_mm']
            feats.append(_feature(v, 'tap:%s:%d,%d' % (where, b['cell'][0], b['cell'][1]), 'thread',
                                  _thread_key(b['end_tap']), 'female', (cx, cy, z), (0, 0, ax),
                                  dims={'pitch': -1, 'engagement_available_mm': -1, 'core': b['kind'],
                                        'bore_mm': b['diameter_mm'], 'end_tap': b['end_tap']},
                                  dof_free=('rz',), basis='cited',
                                  notes='end tap from the lattice system table; tap depth is not modelled (-1)'))
    mass_kg = float(_g(row, 'mass_kg') or -1.0)
    mass_g = round(mass_kg * 1000.0, 1) if mass_kg >= 0 else -1.0
    variant = dict(name=v, family_ref=eb.FAMILY, size_key='%s-L%g' % (spec['system'], L),
                   designation='%s beam, %d segment(s), L%g' % (sysd['label'], len(beam['segments']), L),
                   axis_values_json=_j({'series': spec['system'], 'cut_length': L}),
                   dims_json=_j({'L': L, 'width': w, 'height': h, 'segments': len(beam['segments']),
                                 'process': beam['process'], 'through_cells': a['through_cells']}),
                   length_mm=float(L), mass_g=mass_g, mass_g_basis='derived' if mass_g >= 0 else 'undetermined',
                   notes='mass = MechExtrusionBeam %s mass_kg x 1000 (%s, material %s: %s)' % (
                       name, 'sum of segment area x length x density', _g(row, 'material_ref') or 'aluminium-6060',
                       _g(row, 'material_status')))
    return (variant, feats, identity), None


def _from_fitting(manager, name):
    from mech.custom import extrusion_rows as er
    from mech.custom.families import extrusion_fittings as ef
    from mech.custom.families import extrusion_lattice as el
    row = er._fitting(manager, name)
    if row is None:
        return None, dict(ok=False, error='no MechExtrusionFitting named %r' % name,
                          suggestion=dict(knob='source', evidence=sorted(_g(r, 'name') for r in _all(manager, 'MechExtrusionFitting'))[:20]))
    if _g(row, 'status') != 'valid':
        er._fitting_evaluate_row(manager, row)
    if _g(row, 'status') != 'valid':
        return None, dict(ok=False, error='fitting %r is %s: %s' % (name, _g(row, 'status'), _g(row, 'problems_json')))
    cfg = json.loads(_g(row, 'config_json') or '{}')
    d = ef.build(ef.FAMILY, cfg, emit_equations=False)
    f, identity = d['fitting'], d['identity']
    v = 'gen-fitting-%s@%s' % (name, identity[:12])
    feats = []
    if f['kind'] == 'plate':
        t, sysd = f['thickness_mm'], el.SYSTEMS[cfg['system']]
        feats += [_feature(v, 'face:bottom', 'face', 'plane', 'plane', (0, 0, 0), (0, 0, -1), dof_free=('tx', 'ty', 'rz'),
                           dims={'normal': [0, 0, -1], 'area_mm2': f['area_mm2']}, notes='seats on the profile faces'),
                  _feature(v, 'face:top', 'face', 'plane', 'plane', (0, 0, t), (0, 0, 1), dof_free=('tx', 'ty', 'rz'),
                           dims={'normal': [0, 0, 1], 'area_mm2': f['area_mm2']})]
        for n, (x, y) in enumerate(f['holes_mm']):
            feats.append(_feature(v, 'hole:%d' % n, 'bore', _thread_key(f['screw']), 'socket', (x, y, 0), (0, 0, 1),
                                  extent=t, dims={'d': f['hole_mm'], 'head': f['head']}, dof_free=('tz', 'rz')))
        size, length = '%s-%s' % (cfg['system'], cfg.get('shape', '')), -1.0
    elif f['kind'] == 'end-cap':
        spec = cfg['profile'] if 'cells' in cfg['profile'] else el.normalize(cfg['profile'])
        sysd = el.SYSTEMS[spec['system']]
        _outline, keys, screws, _b = ef.cap_parts(spec)
        feats.append(_feature(v, 'face:seat', 'face', 'plane', 'plane', (0, 0, 0), (0, 0, -1), dof_free=('tx', 'ty', 'rz'),
                              dims={'normal': [0, 0, -1], 'area_mm2': -1}, notes='seats on the beam end face'))
        for n, k in enumerate(keys):
            feats.append(_feature(v, 'key:%d' % n, 'key', slot_key(sysd['slot_opening_mm'], sysd['pitch_mm']), 'rider',
                                  ((k[1] + k[2]) / 2, (k[3] + k[4]) / 2, -f['key_depth_mm']), (0, 0, 1),
                                  extent=f['key_depth_mm'], dof_free=('tz',)))
        for n, s in enumerate(screws):
            x, y = s['centre_mm']
            feats.append(_feature(v, 'hole:%d' % n, 'bore', _thread_key(s['end_tap']), 'socket', (x, y, 0), (0, 0, 1),
                                  extent=f['thickness_mm'], dims={'head': 'countersunk'}, dof_free=('tz', 'rz')))
        size, length = spec['system'], -1.0
    else:                                                 # slot-cover
        sysd = el.SYSTEMS[cfg['system']]
        feats.append(_feature(v, 'slot', 'slot', slot_key(sysd['slot_opening_mm'], sysd['pitch_mm']), 'rider',
                              (0, 0, 0), (0, 0, 1), extent=f['length_mm'], dof_free=('tz',),
                              notes='flush cover: rides in the slot over its whole length'))
        size, length = '%s-L%g' % (cfg['system'], f['length_mm']), float(f['length_mm'])
    mass_g = float(_g(row, 'mass_g') or -1.0)
    variant = dict(name=v, family_ref=ef.FAMILY, size_key=size, designation=_g(row, 'label') or name,
                   axis_values_json=_j({'series': cfg.get('system') or (cfg.get('profile') or {}).get('system', '')}),
                   dims_json=_j({k: f[k] for k in ('thickness_mm', 'hole_mm', 'length_mm', 'volume_mm3', 'key_depth_mm')
                                 if k in f}),
                   length_mm=length, mass_g=mass_g, mass_g_basis='derived' if mass_g > 0 else 'undetermined',
                   notes='mass = MechExtrusionFitting %s mass_g (volume x density, %s)' % (name, _g(row, 'material_status')))
    return (variant, feats, identity), None


def _from_cube(manager, configuration, material=''):
    from mech.custom.families import corner_cube as cc
    try:
        d = cc.build(cc.FAMILY, dict(units='mm', configuration=configuration), emit_equations=False)
    except ValueError as exc:
        return None, dict(ok=False, error='corner cube %r refused: %s' % (configuration, exc),
                          suggestion=dict(knob='source', evidence=sorted(cc.configurations())))
    return cube_rows(d, manager=manager, material=material), None


def cube_rows(d, manager=None, material=''):
    """(variant, features, identity) for one built corner cube. With no manager (the seed), mass stays -1."""
    from mech.custom.families import corner_cube as cc
    r, fx = d['configuration'], d['fixed']
    config = d['parameters']['configuration']
    identity = d['math_bundle']['shape_ref'][len('corner-cube-'):].split('-')[0]
    P, h = r['profile_mm'], r['profile_mm'] / 2
    v = '%s-%s' % (cc.FAMILY, config) + ('~' + material if material and material != CUBE_MATERIAL else '')
    feats = [_feature(v, 'face:+x', 'face', 'plane', 'plane', (h, 0, 0), (1, 0, 0), dof_free=('tx', 'ty', 'rz'),
                      dims={'normal': [1, 0, 0], 'area_mm2': -1}, notes='mating face for the beam along +X'),
             _feature(v, 'face:+y', 'face', 'plane', 'plane', (0, h, 0), (0, 1, 0), dof_free=('tx', 'ty', 'rz'),
                      dims={'normal': [0, 1, 0], 'area_mm2': -1}, notes='mating face for the beam along +Y')]
    for f in d['features']:
        if f['kind'] == 'counterbored-clearance-hole':
            feats.append(_feature(v, f['id'], 'counterbore', _thread_key(f['fastener']['size']), 'socket',
                                  f['seat_origin_mm'], f['axis'], extent=r['seat_wall_mm'],
                                  dims={'d': f['clearance_mm'], 'counterbore': f['counterbore_mm'],
                                        'seat_wall': f['seat_wall_mm'], 'screw_length_mm': f['fastener']['length_mm'],
                                        'thread_engagement_mm': f['fastener']['thread_engagement_mm']},
                                  dof_free=('tz', 'rz'), basis='cited' if r['status'] == 'source-measured' else 'derived',
                                  notes='screw head on the seat plane, shank along +axis into the extrusion end tap'))
        elif f['kind'] == 'anti-rotation-key':
            kw = f['width_mm']
            y = -h + (fx['key_floor_mm'] + fx['key_reach_mm']) / 2
            feats.append(_feature(v, f['id'], 'key', slot_key(r['slot_width_mm'], P), 'rider',
                                  (h + f['depth_mm'] / 2, y, 0), (1, 0, 0), extent=f['depth_mm'],
                                  dims={'width': kw, 'depth': f['depth_mm'], 'face': f['face']}, dof_free=('tz',),
                                  notes='the ONLY key: it enters the slot of the beam on +X; the +Y face has none'))
    pinned = CUBE_NATIVE_VOLUME_MM3.get(config)
    volume = pinned[1] if pinned and pinned[0] == identity else -1.0
    mass_g, basis, why = -1.0, 'undetermined', 'material density not resolved (seed: run mech-part-from-source)'
    if volume < 0:
        why = 'no native volume pinned for build identity %s (knob: run corner_cube.native_shape on a FreeCAD worker)' % identity
    elif manager is not None:
        own = not material or material == CUBE_MATERIAL
        rho, name, status = _density(manager, CUBE_MATERIAL if own else material, CUBE_CONDITION if own else '')
        if rho:
            mass_g, basis = round(volume * rho / 1e6, 2), 'derived'
            why = 'FreeCAD volume %.2f mm3 x %s density %g kg/m3' % (volume, name, rho)
        else:
            why = '%s: %s' % (name, status)
    variant = dict(name=v, family_ref=cc.FAMILY, size_key=config,
                   designation='T-slot corner cube %s (%s, %s x%g)' % (config, r['status'], r['screw'], r['screw_length_mm']),
                   axis_values_json=_j({'profile_series': config}),
                   dims_json=_j(dict({k: r[k] for k in cc.ROW_KEYS}, volume_mm3=volume,
                                     volume_basis='measured: FreeCAD 1.1.4 native_shape of the same CSG, 2026-11-28'
                                     if volume >= 0 else 'undetermined')),
                   length_mm=-1.0, mass_g=mass_g, mass_g_basis=basis, notes=why)
    return variant, feats, identity


def _from_cube3(manager, configuration, material=''):
    from mech.custom.families import corner_cube_3way as c3
    try:
        d = c3.build(c3.FAMILY, dict(units='mm', configuration=configuration), emit_equations=False)
    except ValueError as exc:
        return None, dict(ok=False, error='three-way corner cube %r refused: %s' % (configuration, exc),
                          suggestion=dict(knob='source', evidence=sorted(c3.configurations()),
                                          not_seeded={k: v['problems'] for k, v in c3.fit_table().items() if not v['ok']}))
    return cube3_rows(d, manager=manager, material=material), None


def cube3_rows(d, manager=None, material=''):
    """(variant, features, identity) for one built three-way corner cube; the two-way cube_rows pattern."""
    from mech.custom.families import corner_cube_3way as c3
    r = d['configuration']
    config = d['parameters']['configuration']
    identity = d['identity'][:24]
    h = r['profile_mm'] / 2
    v = '%s-%s' % (c3.FAMILY, config) + ('~' + material if material and material != CUBE_MATERIAL else '')
    feats = []
    for f in d['features']:
        if f['kind'] == 'mating-face':
            a = f['face'][1].lower()
            feats.append(_feature(v, 'face:+' + a, 'face', 'plane', 'plane', f['origin_mm'], f['normal'],
                                  dof_free=('tx', 'ty', 'rz'), dims={'normal': f['normal'], 'area_mm2': -1},
                                  notes='mating face for the beam along %s' % f['face']))
        elif f['kind'] == 'counterbored-clearance-hole':
            feats.append(_feature(v, f['id'], 'counterbore', _thread_key(f['fastener']['size']), 'socket',
                                  f['seat_origin_mm'], f['axis'], extent=r['seat_wall_mm'],
                                  dims={'d': f['clearance_mm'], 'counterbore': f['counterbore_mm'],
                                        'seat_wall': f['seat_wall_mm'], 'screw_length_mm': f['fastener']['length_mm'],
                                        'thread_engagement_mm': f['fastener']['thread_engagement_mm'],
                                        'access_from': f['access_from'], 'order': f['order']},
                                  dof_free=('tz', 'rz'), basis='derived',
                                  notes='screw head on the seat plane, driven straight from the %s back face; '
                                        'shank along +axis into the extrusion end tap' % f['access_from']))
        elif f['kind'] == 'anti-rotation-key':
            a = f['face'][1].lower()
            axis = [1.0 if a == x else 0.0 for x in 'xyz']
            feats.append(_feature(v, f['id'], 'key', slot_key(r['slot_width_mm'], r['profile_mm']), 'rider',
                                  f['origin_mm'], axis, extent=f['depth_mm'],
                                  dims={'width': f['width_mm'], 'depth': f['depth_mm'], 'face': f['face'],
                                        'side': f['side'], 'slot_opening': f['slot_opening_mm']}, dof_free=('tz',),
                                  notes='enters the %s slot of the beam on %s' % (f['side'], f['face'])))
    pinned = CUBE3_NATIVE_VOLUME_MM3.get(config)
    volume = pinned[1] if pinned and pinned[0] == identity else -1.0
    mass_g, basis, why = -1.0, 'undetermined', 'material density not resolved (seed: run mech-part-from-source)'
    if volume < 0:
        why = ('no native volume pinned for build identity %s (knob: run custom/freecad/corner3_probe.py on a '
               'FreeCAD worker)' % identity)
    elif manager is not None:
        own = not material or material == CUBE_MATERIAL
        rho, name, status = _density(manager, CUBE_MATERIAL if own else material, CUBE_CONDITION if own else '')
        if rho:
            mass_g, basis = round(volume * rho / 1e6, 2), 'derived'
            why = 'FreeCAD volume %.2f mm3 x %s density %g kg/m3' % (volume, name, rho)
        else:
            why = '%s: %s' % (name, status)
    keys = ('lattice_system', 'screw') + c3.ROW_KEYS + ('head_gap_mm', 'thread_engagement_mm')
    variant = dict(name=v, family_ref=c3.FAMILY, size_key=config,
                   designation='T-slot three-way corner cube %s (new design, %s x%g)' % (config, r['screw'],
                                                                                       r['screw_length_mm']),
                   axis_values_json=_j({'profile_series': config}),
                   dims_json=_j(dict({k: r[k] for k in keys}, volume_mm3=volume, new_design=True,
                                     volume_basis='measured: FreeCAD 1.1.4 corner3_probe of the same CSG, 2026-11-28'
                                     if volume >= 0 else 'undetermined')),
                   length_mm=-1.0, mass_g=mass_g, mass_g_basis=basis, notes=why)
    return variant, feats, identity


def _recipe_volume(recipe):
    p, fam = recipe['parameters'], recipe['family']
    if fam == 'annular-spacer':
        return math.pi / 4 * (p['outer_diameter_mm'] ** 2 - p['inner_diameter_mm'] ** 2) * p['thickness_mm']
    if fam == 'solid-round-rod':
        return math.pi / 4 * p['diameter_mm'] ** 2 * p['length_mm']
    if fam == 'rectangular-tube':
        w, h, t = p['width_mm'], p['height_mm'], p['wall_mm']
        return (w * h - (w - 2 * t) * (h - 2 * t)) * p['length_mm']
    if fam == 'drilled-plate':
        return (p['width_mm'] * p['height_mm'] - sum(math.pi / 4 * f['diameter_mm'] ** 2 for f in recipe['features'])) \
            * p['thickness_mm']
    from mech.custom.parametric_parts import closed_form_volume      # pfp-1b: panel, shelf-bracket (-1 otherwise)
    return closed_form_volume(recipe)


def _from_recipe(manager, family, recipe, material):
    from mech.custom import parametric_parts as pp
    try:
        rec = json.loads(recipe) if isinstance(recipe, str) and recipe.strip() else recipe
        if not rec:
            rec = next(s['default'] for s in pp.family_schemas() if s['id'] == family)
        out = pp.compile_recipe(rec)
    except (ValueError, StopIteration, TypeError) as exc:
        return None, dict(ok=False, error='parametric recipe for %r refused: %s' % (family, exc),
                          suggestion=dict(knob='recipe', evidence=sorted(pp.FAMILY_GENERATORS)))
    rec, rev = out['recipe'], out['revision']
    if family and rec['family'] != family:
        return None, dict(ok=False, error='recipe family %r is not the source family %r' % (rec['family'], family))
    v = 'gen-%s@%s' % (rec['family'], rev[:12]) + ('~' + material if material else '')
    feats, skipped = [], []
    for i in out['interfaces']:
        kind = RECIPE_KINDS.get(i.get('kind'))
        if kind is None:
            skipped.append(i.get('kind'))
            continue
        d = i.get('diameter_mm', i.get('d_mm', -1))
        key = {'face': 'plane', 'bore': 'bore-%g' % d, 'shaft': 'shaft-%g' % d, 'counterbore': 'counterbore-%s' % i.get('screw', d),
               'key': 'tab-%gx%g' % (i.get('width_mm', -1), i.get('depth_mm', -1))}[kind]
        role = {'face': 'plane', 'bore': 'socket', 'shaft': 'male', 'counterbore': 'socket', 'key': 'rider'}[kind]
        feats.append(_feature(v, i['id'], kind, key, role, i.get('origin_mm', [0, 0, 0]), i.get('axis', [0, 0, 1]),
                              extent=i.get('depth_mm', i.get('length_mm', -1)),
                              dims={k: i[k] for k in i if k not in ('id', 'kind', 'origin_mm', 'axis')},
                              dof_free={'face': ('tx', 'ty', 'rz'), 'bore': ('tz', 'rz'), 'shaft': ('tz', 'rz'),
                                        'counterbore': ('tz', 'rz'), 'key': ('tz',)}[kind]))
    volume = _recipe_volume(rec)
    mass_g, basis = -1.0, 'undetermined'
    why = 'no closed-form volume for %s' % rec['family'] if volume < 0 else 'no material named (knob: material)'
    if volume >= 0 and material:
        rho, name, status = _density(manager, material)
        if rho:
            mass_g, basis = round(volume * rho / 1e6, 2), 'derived'
            why = 'closed-form volume %.2f mm3 x %s density %g kg/m3' % (volume, name, rho)
        else:
            why = '%s: %s' % (name, status)
    if skipped:
        why += '; interfaces not mapped to a feature kind: %s' % ', '.join(sorted(set(map(str, skipped))))
    p = rec['parameters']
    variant = dict(name=v, family_ref=rec['family'], size_key=rev[:12], designation='%s %s' % (rec['family'], _j(p)),
                   axis_values_json='{}', dims_json=_j(dict(p, volume_mm3=round(volume, 3))),
                   length_mm=float(p.get('length_mm', -1.0)), mass_g=mass_g, mass_g_basis=basis, notes=why)
    return (variant, feats, rev), None


#: mpe-9 (Dustin 2026-12-06, generated solenoid parts as catalogue parts): annealed copper density, IEC 60028
#: (8.89 g/cm3 at 20 C); the winding's mass is its copper (wire length x conductor area), not its envelope.
CU_DENSITY_KG_M3 = 8890.0


def solenoid_part(design, part_id, winding_model='pack'):
    """-> (gen, part, normalised revolved part, identity) for one solid part of a generated solenoid (pure)."""
    import hashlib
    from materialsScience import solenoid_geometry as sg
    from mech.custom.families import revolved_parts as rp
    gen = sg.generate(design, winding_model=winding_model)
    if not gen.get('ok'):
        raise ValueError('solenoid design %r refused: %s' % (design, gen.get('error')))
    part = next((p for p in gen['parts'] if p['id'] == part_id), None)
    if part is None or not part.get('rect'):
        raise ValueError('no solid part %r in design %r (solid parts: %s)' % (
            part_id, design, ', '.join(p['id'] for p in gen['parts'] if p.get('rect'))))
    r = part['rect']
    slots = [dict(id='lead', width_mm=f['width_m'] * 1e3, angle_deg=math.degrees(f.get('angle_rad', 0.0)))
             for f in part['features'] if f['kind'] == 'lead-slot']
    rev = rp.normalise(r['r0'] * 1e3, r['r1'] * 1e3, (r['z1'] - r['z0']) * 1e3, slots)
    ident = hashlib.sha256(_j([rp.GENERATOR, design, winding_model, part_id, rev, part['features'],
                               part.get('material')]).encode()).hexdigest()
    return gen, part, rev, ident


def _from_solenoid(manager, ref, material='', recipe=''):
    """'solenoid:<design>/<part>' -> one revolved catalogue part (recipe: optional JSON {"winding_model": ...})."""
    from mech.custom.families import revolved_parts as rp
    design, _s, part_id = (ref or '').partition('/')
    try:
        opts = json.loads(recipe) if isinstance(recipe, str) and recipe.strip() else (recipe or {})
        gen, part, rev, ident = solenoid_part(design, part_id, opts.get('winding_model', 'pack'))
    except (ValueError, KeyError, TypeError) as exc:
        from materialsScience import solenoid_geometry as sg
        return None, dict(ok=False, error='solenoid part %r refused: %s' % (ref, exc),
                          suggestion=dict(knob='source', evidence=['solenoid:%s/<part>' % d for d in sorted(sg.DESIGNS)]))
    v = 'gen-solenoid-%s@%s' % (part_id, ident[:12]) + ('~' + material if material else '')
    built = rp.rows(v + '-shape', rev)
    feats = []
    for i in built['interfaces']:
        kind = RECIPE_KINDS[i['kind']]
        d = i.get('diameter_mm', -1)
        key = {'face': 'plane', 'bore': 'bore-%g' % d, 'shaft': 'shaft-%g' % d}[kind]
        role = {'face': 'plane', 'bore': 'socket', 'shaft': 'male'}[kind]
        feats.append(_feature(v, i['id'], kind, key, role, i['origin_mm'], i['axis'],
                              extent=i.get('depth_mm', i.get('length_mm', -1)),
                              dims={k: i[k] for k in i if k not in ('id', 'kind', 'origin_mm', 'axis')},
                              dof_free={'face': ('tx', 'ty', 'rz'), 'bore': ('tz', 'rz'), 'shaft': ('tz', 'rz')}[kind]))
    volume = rp.volume_mm3(rev)
    mass_g, basis = -1.0, 'undetermined'
    if part['role'] == 'coil':
        a_cu = math.pi * gen['params']['wire_d_m'] ** 2 / 4
        mass_g, basis = round(gen['winding']['length_m'] * a_cu * CU_DENSITY_KG_M3 * 1e3, 3), 'derived'
        why = ('copper mass = wire length %.3f m x conductor area %.4g m2 x %g kg/m3 (IEC 60028); the solid is the '
               'winding pack envelope (%.2f mm3), not the wire' % (gen['winding']['length_m'], a_cu,
                                                                    CU_DENSITY_KG_M3, volume))
    elif material:
        rho, name, status = _density(manager, material)
        if rho:
            mass_g, basis = round(volume * rho / 1e6, 3), 'derived'
            why = 'closed-form volume %.3f mm3 x %s density %g kg/m3' % (volume, name, rho)
        else:
            why = '%s: %s' % (name, status)
    else:
        why = ('no material named (knob: material); the generator says: %s'
               % ((part.get('material') or {}).get('note') or (part.get('material') or {}).get('source') or '-'))
    unmodelled = [f['kind'] for f in part['features'] if f['kind'] not in ('lead-slot', 'lead')]
    if unmodelled:
        why += '; features not in the solid: %s' % ', '.join(unmodelled)
    variant = dict(name=v, family_ref='solenoid-' + part_id, size_key=ident[:12],
                   designation='%s %s (%s)' % (design, part_id, part['displayName']), axis_values_json='{}',
                   dims_json=_j(dict(rev, volume_mm3=round(volume, 4), design=design, part=part_id,
                                     part_ref=part['partRef'], shape_rows=built['rows']['MathShapeDefinition'],
                                     shape_ref=built['shape_ref'], generator=rp.GENERATOR)),
                   length_mm=float(rev['height_mm']), mass_g=mass_g, mass_g_basis=basis, notes=why)
    return (variant, feats, ident), None


# ---- the analysis ----------------------------------------------------------------------------------------------

def part_from_source(manager, source='', material='', recipe='', **_):
    """mech-part-from-source: a generated part -> MechPartVariant + MechFeature rows + mass (see module doc)."""
    cls, _sep, ref = (source or '').partition(':')
    if cls == 'formed-steel':
        from mech.mech_formed_steel_seed import steel_rows
        if material not in ('', 'steel'):
            return dict(ok=False, error='Formed-stock models use the steel material')
        try:
            options = json.loads(recipe) if isinstance(recipe,str) and recipe else ({} if recipe == '' else recipe)
            made, err = steel_rows(ref, options, manager), None
        except (ValueError, TypeError) as exc:
            return dict(ok=False, error=str(exc))
    elif cls == 'MechExtrusionBeam':
        made, err = _from_beam(manager, ref)
    elif cls == 'MechExtrusionFitting':
        made, err = _from_fitting(manager, ref)
    elif cls == 'tslot-corner-cube':
        made, err = _from_cube(manager, ref, material)
    elif cls == 'tslot-corner-cube-3way':
        made, err = _from_cube3(manager, ref, material)
    elif cls == 'parametric':
        made, err = _from_recipe(manager, ref, recipe, material)
    elif cls == 'solenoid':                                  # mpe-9: generated solenoid parts (appended)
        made, err = _from_solenoid(manager, ref, material, recipe)
    else:
        return dict(ok=False, error='unknown source %r' % source,
                    suggestion=dict(knob='source', evidence=['formed-steel:<family>', 'MechExtrusionBeam:<name>', 'MechExtrusionFitting:<name>',
                                                             'tslot-corner-cube:<configuration>',
                                                             'tslot-corner-cube-3way:<configuration>', 'parametric:<family>',
                                                             'solenoid:<design>/<part>']))
    if err:
        return err
    variant, feats, identity = made
    before = _find(manager, 'MechPartVariant', variant['name'])
    variant = dict(variant, source_kind='generated', source_ref=source, interfaces_json=_j([f['name'] for f in feats]),
                   item_ref='', is_prior=True, provenance_id=PROV)
    _put(manager, catalog.MechPartVariant, variant)
    for f in feats:
        _put(manager, catalog.MechFeature, f)
    for kind, row in [('MechPartVariant', variant)] + [('MechFeature', f) for f in feats]:
        key = '%s:%s' % (kind, row['name'])
        if _find(manager, 'MechBenchGeneratedPart', key) is None:          # INSERT OR IGNORE, as the Bench does
            _put(manager, bench.MechBenchGeneratedPart, dict(name=key, kind=kind, part_name=row['name'],
                                                             definition_json=json.dumps(row, sort_keys=True)))
    _persist(manager, 'mech-part-from-source')
    counts = {}
    for f in feats:
        counts[f['kind']] = counts.get(f['kind'], 0) + 1
    return dict(ok=True, variant=variant['name'], created=before is None, source=source, identity=identity,
                mass_g=variant['mass_g'], mass_g_basis=variant['mass_g_basis'], feature_count=len(feats),
                features_by_kind=counts, features=[f['name'] for f in feats], notes=variant['notes'])
