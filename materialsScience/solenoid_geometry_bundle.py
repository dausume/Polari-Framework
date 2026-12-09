"""
@module materialsScience.solenoid_geometry_bundle

mpe-18: the FULL generated definition of one solenoid design as a file Blender (Codex) and the browser can build a
detailed render from: schema 'polari.solenoid-geometry.v1'. It is everything materialsScience.solenoid_geometry knows,
not the r-z rectangles the physics uses:

  parts[]      tree (id, partRef, parent, partType, role, kind, displayName, material, magnetic, moving, rect r0/r1/z0/z1
               in metres, features[] with every parameter: pitch-groove {printable, depth_m, radius_m, pitch_m, turns,
               z_first_m, handed, layersPerPitch, overhangFromVerticalDeg, note}, lead-slot {width_m, angle_rad, r0_m,
               r1_m}, lead {...}), note
  winding      layout (style, nLayers, turnsPerFullLayer, build_m, pack, length_m, fills, R_ohm_20C) and layers[]
               {r_m, n, z_first_m, z_last_m, pitch_m (= wire OD), path 'crossover', crossoverFraction, direction}:
               each turn a circle one OD from the next, stepping over the last crossoverFraction of a revolution
               (all turns at the same angle); helix[] = the wire centreline, every turn
               (x, y, z metres, pts_per_turn per turn); wire {d_m, od_m, grade, enamel}
  print        FDM sizing when the spool is printed (printer, rules, groove decision, coats, coat zones, changes)
  checks / labels / sources   the generator's own checks and honesty labels, carried unchanged
  sections     true r-z section polygons at theta = pi/2 (display:section-polygon): solid parts as rings, printed
               spools/shells with a notch per groove turn, windings as ONE CIRCLE PER TURN (never a block)
  frame        axis +z, metres, origin = the solver's (z values are the solved positions, ~0.2-0.5 m)
  provenance   design name or the design dict, module sha256s, written_at

The rectangles stay the physics' truth; features are what the physics drops (axisymmetric reduction) and a render
must show. A part whose feature says printable False (e.g. a 0.2 mm wire groove below 4 print layers per turn) is to
be drawn WITHOUT that feature: the absence is the design decision, not missing data.
"""
import hashlib
import json
import math
import os
from datetime import datetime, timezone

SCHEMA = 'polari.solenoid-geometry.v2'


def _sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _part(p):
    from materialsScience.solenoid_study_rows import part_type
    q = {k: p.get(k) for k in ('id', 'partRef', 'parent', 'role', 'kind', 'displayName', 'magnetic', 'moving',
                               'rect', 'features', 'note')}
    q['partType'] = part_type(p['id'], p.get('role', ''))
    m = p.get('material')
    q['material'] = m if isinstance(m, (str, type(None))) else ({k: m.get(k) for k in ('name', 'source', 'note')
                                                                 if k in m} if isinstance(m, dict) else str(m))
    return q


def _winding(lay, od, pts_per_turn, part_id, index=None):
    """One winding: layout summary, layers (pitch = the helix's), the helix through every turn."""
    from materialsScience import solenoid_geometry as g
    layers = []
    for i, L in enumerate(lay.get('layers') or []):
        n = int(L['n'])
        # crossover winding (helix_centreline): turn k a circle at z_first + k od (up layers; down layers mirror),
        # stepping one OD over the last crossoverFraction of each revolution; odd layers wind back down
        layers.append(dict(L, index=i, pitch_m=od, path='crossover', crossoverFraction=g.CROSSOVER_FRACTION,
                           direction='up' if i % 2 == 0 else 'down', z_last_m=L['z_first_m'] + (n - 1) * od))
    helix, info = g.helix_centreline(lay, od, pts_per_turn, with_info=True)
    return {'partId': part_id, 'index': index,
            'summary': {k: lay.get(k) for k in ('style', 'nLayers', 'turnsPerFullLayer', 'build_m', 'pack', 'length_m',
                                                'fill_cu_pack', 'fill_cu_window', 'R_ohm_20C', 'turns', 'wire_d_m',
                                                'wire_od_m')},
            'layers': layers, 'helix': {'pointsPerTurn': pts_per_turn, 'layerStarts': info['layerStarts'],
                                        'transitionMinClearance_m': info['transitionMinClearance_m'],
                                        'wireEnd': dict(info['wireEnd'], note='the wire ends where the final turn\'s '
                                                        'crossover zone begins; the lead leaves here (no lead path '
                                                        'generated yet)'),
                                        'transitionNote': 'at each layer change the last turn climbs to the next layer over its '
                                        'crossover zone; centre-to-centre clearance there is od/sqrt(2) at mid-ramp '
                                        '(a real coil bulges / rides over here); elsewhere neighbours are one OD apart',
                                        'points_m': [list(map(float, pt)) for pt in helix]}}


#: the section half-plane: theta = pi/2 (+y), clear of the lead slot (cut at theta = 0 through the lower flange).
#: At theta = pi/2 every turn of a crossover winding sits exactly at z_first + i od (the crossover zone is the last
#: 1/12 of each revolution), so the section is EXACT for the generated path, not an approximation of a helix.
SECTION_THETA = math.pi / 2
CIRCLE_PTS = 24


def _circle(rc, zc, rad, n=CIRCLE_PTS):
    return [[rc + rad * math.cos(2 * math.pi * i / n), zc + rad * math.sin(2 * math.pi * i / n)] for i in range(n)]


def _grooved_ring(rect, g, arc_pts=9):
    """Counter-clockwise r-z ring of a revolved part whose OUTER face (r1) carries the printed groove: one circular
    notch per groove turn (centre rc = r1 - depth + a, radius a, at z_first + k pitch)."""
    r0, r1, z0, z1 = rect['r0'], rect['r1'], rect['z0'], rect['z1']
    ring = [[r0, z0], [r1, z0]]
    if g:
        a, dep = g['radius_m'], g['depth_m']
        rc = r1 - dep + a
        phi0 = math.acos((r1 - rc) / a)
        w = math.sqrt(a * a - (r1 - rc) ** 2)
        for k in range(int(g['turns'])):
            zk = g['z_first_m'] + k * g['pitch_m']
            if zk - w <= z0 or zk + w >= z1:
                continue
            for i in range(arc_pts):                 # from the low edge (phi = 2 pi - phi0) through the bottom (pi)
                ph = (2 * math.pi - phi0) - (2 * math.pi - 2 * phi0) * i / (arc_pts - 1)
                ring.append([rc + a * math.cos(ph), zk + a * math.sin(ph)])
    ring += [[r1, z1], [r0, z1]]
    return ring


def sections(parts, windings, wire_by_winding):
    """True r-z section polygons on the half-plane theta = SECTION_THETA, for display:section-polygon.
    Coordinates: ABSOLUTE solver-frame (r, z) metres; anchor_m = [0, z centre of the part's rect] (the same origin as
    the GLB assetOrigin: subtract it, then apply the row placement). fillRule even-odd.
    Winding: NOT a block: one circle per turn (radius od/2, the enamelled wire), centres listed, copper radius given."""
    out = {}
    wmap = {w['partId']: w for w in windings}
    for p in parts:
        r = p.get('rect')
        if not r or p['kind'] == 'group':
            continue
        anchor = [0.0, (r['z0'] + r['z1']) / 2]
        if p['kind'] == 'winding' and p['id'] in wmap:
            w = wmap[p['id']]
            od, d = wire_by_winding[p['id']]
            centres = [[L['r_m'], L['z_first_m'] + i * od] for L in w['layers'] for i in range(int(L['n']))]
            out[p['id']] = {'partRef': p['partRef'], 'partType': p['partType'], 'anchor_m': anchor,
                            'fillRule': 'evenodd', 'kind': 'wire-turns',
                            'rings': [_circle(c[0], c[1], od / 2) for c in centres],
                            'wireCentres_m': centres, 'enamelOuterRadius_m': od / 2, 'copperRadius_m': d / 2,
                            'turns': len(centres)}
            continue
        g = next((f for f in (p.get('features') or []) if f.get('kind') == 'pitch-groove' and f.get('printable')
                  and f.get('depth_m')), None)
        out[p['id']] = {'partRef': p['partRef'], 'partType': p['partType'], 'anchor_m': anchor,
                        'fillRule': 'evenodd', 'kind': 'grooved' if g else 'solid',
                        'rings': [_grooved_ring(r, g)], 'grooveNotches': int(g['turns']) if g else 0}
    return {'plane': {'theta_rad': SECTION_THETA, 'axis': '+z', 'coords': 'absolute solver r,z (m)',
                      'note': 'half-plane theta = pi/2 (+y), clear of the lead slot at theta = 0; turns sit exactly '
                              'at z_first + i od there (crossover winding); mirror for -r'},
            'parts': out}


def _assemble(family, gen, parts, windings, provenance_design, extra=None, sources=()):
    pr = gen['params']
    first = windings[0]
    out = {
        'ok': True, 'schema': SCHEMA, 'family': family, 'design': pr.get('title') or (
            provenance_design if isinstance(provenance_design, str) else provenance_design.get('name')),
        'ref': gen['ref'], 'title': pr.get('title'),
        'frame': {'axis': '+z', 'unit': 'm', 'origin': 'solver origin (z values are the solved positions)'},
        'parts': [_part(p) for p in parts],
        # single-winding fields kept for v1 readers: the FIRST (innermost) winding
        'winding': first['summary'], 'layers': first['layers'], 'helix': first['helix'],
        'windings': windings,
        'wire': {'d_m': pr['wire_d_m'], 'od_m': pr['wire_od_m'], 'turns': pr.get('turns'), 'tol_m': pr.get('wire_d_tol_m')},
        'plunger': {'r_m': pr['plunger_r_m'], 'len_m': pr['plunger_len_m'], 'stroke_m': pr['stroke_m'],
                    'mass_kg': pr.get('plunger_mass_kg')},
        'print': pr.get('fdmSizing') and {'spool': pr.get('spool'), 'sizing': pr.get('fdmSizing')},
        'checks': gen.get('checks'), 'labels': gen.get('labels'), 'sources': pr.get('sources'),
        'provenance': {'design': provenance_design if isinstance(provenance_design, str) else dict(provenance_design),
                       'modules': {os.path.basename(s): _sha(s) for s in sources},
                       'written_at': datetime.now(timezone.utc).isoformat(timespec='seconds')},
    }
    wires = {w['partId']: (w['summary'].get('wire_od_m') or pr['wire_od_m'],
                           w['summary'].get('wire_d_m') or pr['wire_d_m']) for w in windings}
    out['sections'] = sections(out['parts'], windings, wires)
    out.update(extra or {})
    return out


def bundle(design, winding_model='pack', pts_per_turn=24):
    """Round family. design: a solenoid_geometry.DESIGNS name or a design dict -> the bundle dict (no file)."""
    from materialsScience import solenoid_geometry as g
    gen = g.generate(design, winding_model=winding_model)
    if not gen.get('ok', True) or 'parts' not in gen:
        return {'ok': False, 'error': gen.get('error') or 'generate failed'}
    from materialsScience import solenoid_spool_fdm as sf
    w = _winding(gen['winding'], gen['params']['wire_od_m'], pts_per_turn, 'winding')
    return _assemble('round', gen, gen['parts'], [w], design, sources=(g.__file__, sf.__file__))


def bundle_multispool(design, outer, gap_fill=None, shell_coat=None, shell_coat_thickness_m=None, pts_per_turn=24):
    """Concentric family (solenoid_multispool.compose): spool 1 from the round generator + printed shells, each
    wound with its own wire (series). windings[] carries every winding's layers and helix (winding = spool 1,
    winding-<i> = shell i)."""
    from materialsScience import solenoid_geometry as g
    from materialsScience import solenoid_multispool as M
    from materialsScience import solenoid_spool_fdm as sf
    c = M.compose(design, outer, gap_fill=gap_fill, shell_coat=shell_coat,
                  shell_coat_thickness_m=shell_coat_thickness_m)
    if not c.get('ok'):
        return {'ok': False, 'error': c.get('error'), 'checks': c.get('checks')}
    gen = c['gen']
    # compose's layouts include spool 1 (spool=1, the generator's own winding, part id 'winding')
    ws = [_winding(L, L['wire_od_m'], pts_per_turn, 'winding' if L['spool'] == 1 else 'winding-%d' % L['spool'],
                   L['spool']) for L in c['layouts']]
    extra = {'series': {'R_ohm_20C': c['R_ohm_20C'], 'turnsTotal': c['derived']['turnsTotal'],
                        'spools': c['derived']['spools']},
             'gapFill': gap_fill, 'shellCoat': shell_coat, 'thermalLayers': c['thermalLayers'],
             'composeChecks': c['checks']}
    return _assemble('concentric', gen, c['parts'], ws, design, extra, sources=(g.__file__, M.__file__, sf.__file__))


def write_bundle(design, out_dir, winding_model='pack', pts_per_turn=24):
    b = bundle(design, winding_model, pts_per_turn)
    if not b.get('ok'):
        return b
    os.makedirs(out_dir, exist_ok=True)
    name = (design if isinstance(design, str) else design.get('name', 'design'))
    path = os.path.join(out_dir, '%s.geometry.json' % name)
    with open(path, 'w') as f:
        json.dump(b, f, indent=1, default=str)
    return {'ok': True, 'path': os.path.abspath(path), 'sha256': _sha(path), 'schema': SCHEMA,
            'parts': len(b['parts']), 'helixPoints': len(b['helix']['points_m']), 'layers': len(b['layers'])}


def write_any(b, out_dir, name):
    if not b.get('ok'):
        return b
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, '%s.geometry.json' % name)
    with open(path, 'w') as f:
        json.dump(b, f, indent=1, default=str)
    return {'ok': True, 'path': os.path.abspath(path), 'sha256': _sha(path), 'schema': SCHEMA, 'family': b['family'],
            'parts': len(b['parts']), 'windings': len(b.get('windings') or [])}


def geometry_bundle_analysis(manager, design='', design_json='', out_dir='', pts_per_turn='24', family='',
                             point_json='', name=''):
    """AnalysisDefinition msci-solenoid-geometry-bundle: write the full generated definition of a design (parts +
    features + winding turns + helix + print sizing) for detailed rendering (Blender / browser).
    family '' / 'round': design (DESIGNS name) or design_json; 'dframe': point_json (a design-space point, e.g. a
    DesignSpacePoint.point_json of a D-frame run) -> solenoid_viability_dframe.design."""
    from materialsScience import solenoid_geometry as g
    from materialsScience.solenoid_study_rows import runs_dir
    if (family or '').strip() == 'dframe':
        from materialsScience import solenoid_viability_dframe as V
        from materialsScience.solenoid_viability import MATERIAL_SET_DEFAULT
        if not point_json:
            return {'ok': False, 'error': 'family dframe needs point_json'}
        p, _ = V.design(json.loads(point_json), dict(MATERIAL_SET_DEFAULT))
        nm = (name or '').strip() or 'dframe-design'
        return write_any(bundle_dframe(p, int(pts_per_turn or 32), nm), out_dir or os.path.join(runs_dir(), 'geometry'),
                         nm)
    if design_json:
        d = json.loads(design_json)
    elif design in g.DESIGNS:
        d = design
    else:
        return {'ok': False, 'error': 'design is one of %s, or give design_json' % sorted(g.DESIGNS)}
    return write_bundle(d, out_dir or os.path.join(runs_dir(), 'geometry'), pts_per_turn=int(pts_per_turn or 24))


# ---------------------------------------------------------------------------------------------------------------
# D-frame family (solenoid_dframe): laminated sheet-stack frame + printed rectangular bobbin, rounded-rectangle turns
# ---------------------------------------------------------------------------------------------------------------
def _rrect_point(u, hx, hz, s):
    """Point at arc length u (0 .. P) on the rounded rectangle: straight sides at x = +-(hx + s), z = +-(hz + s),
    corners radius s about (+-hx, +-hz). Starts mid +x side going +z (counter-clockwise seen from +y)."""
    P = 4 * (hx + hz) + 2 * math.pi * s
    u = u % P
    segs = [('line', (hx + s, 0.0), (0.0, 1.0), hz), ('arc', (hx, hz), 0.0, math.pi / 2),
            ('line', (hx, hz + s), (-1.0, 0.0), 2 * hx), ('arc', (-hx, hz), math.pi / 2, math.pi / 2),
            ('line', (-hx - s, hz), (0.0, -1.0), 2 * hz), ('arc', (-hx, -hz), math.pi, math.pi / 2),
            ('line', (-hx, -hz - s), (1.0, 0.0), 2 * hx), ('arc', (hx, -hz), 1.5 * math.pi, math.pi / 2),
            ('line', (hx + s, -hz), (0.0, 1.0), hz)]
    for kind, a, b, c in segs:
        L = c if kind == 'line' else s * c
        if u <= L + 1e-15:
            if kind == 'line':
                return a[0] + b[0] * u, a[1] + b[1] * u
            ph = b + (u / s if s > 0 else 0.0)
            return a[0] + s * math.cos(ph), a[1] + s * math.sin(ph)
        u -= L
    return hx + s, 0.0


def dframe_turn_layout(L):
    """The generator's layers placed in y like winding_layout: up, down, ...; a partial DOWN layer holds the top turns.
    -> [{'index', 'n', 'offset_m', 'y_first_m' (lowest turn), 'direction'}]"""
    od, per = L['wire_od_m'], L['per_layer']
    out = []
    for k, lay in enumerate(L['layers']):
        if lay['n'] <= 0:
            continue
        y_lo = L['y_first_m'] + ((per - lay['n']) * od if k % 2 == 1 else 0.0)
        out.append({'index': k, 'n': int(lay['n']), 'offset_m': lay['offset_m'], 'y_first_m': y_lo,
                    'direction': 'up' if k % 2 == 0 else 'down'})
    return out


def dframe_centreline(L, layers, pts_per_turn=32, crossover=None):
    """Crossover winding on the rounded-rectangle path (as helix_centreline, on a path of perimeter P_k per layer):
    each turn at constant y one OD from the next, stepping over the last `crossover` of the path; the last turn of a
    layer moves out to the next layer's offset over its crossover zone; the wire ends at the final crossover zone.
    Region frame: x across (centred on xoff), y along the stroke, z across the stack (0 = mid-depth)."""
    from materialsScience.solenoid_geometry import CROSSOVER_FRACTION, crossover_z, _ramp
    cf = CROSSOVER_FRACTION if crossover is None else crossover
    od, hx, hz, xo = L['wire_od_m'], L['core_a_m'] / 2, L['core_b_m'] / 2, L['xoff_m']
    out, starts = [], []
    for j, lay in enumerate(layers):
        n = lay['n']
        lo, hi = lay['y_first_m'], lay['y_first_m'] + (n - 1) * od
        y_start, y_end = (lo, hi) if lay['direction'] == 'up' else (hi, lo)
        step = od if lay['direction'] == 'up' else -od
        last = j + 1 == len(layers)
        s0 = lay['offset_m']
        if not last:
            nx = layers[j + 1]
            s1 = nx['offset_m']
            y_next = nx['y_first_m'] if nx['direction'] == 'up' else nx['y_first_m'] + (nx['n'] - 1) * od
        stop = n - cf if last else n
        starts.append(max(len(out) - (1 if j else 0), 0))
        fr = [i / pts_per_turn for i in range(n * pts_per_turn + 1) if i / pts_per_turn <= stop + 1e-12]
        if fr[-1] < stop - 1e-12:
            fr.append(stop)
        for i, f in enumerate(fr):
            if j > 0 and i == 0:
                continue
            y = crossover_z(f, y_start, step, n, cf)
            s = s0
            if not last and f > n - cf:
                w = _ramp((f - (n - cf)) / cf)
                s = s0 + (s1 - s0) * w
                y = y_end + (y_next - y_end) * w
            P = 4 * (hx + hz) + 2 * math.pi * s
            x, z = _rrect_point((f - math.floor(f)) * P, hx, hz, s)
            out.append((xo + x, y, z))
    return out, {'layerStarts': starts, 'transitionMinClearance_m': od / math.sqrt(2.0), 'crossoverFraction': cf,
                 'wireEnd': {'index': len(out) - 1, 'layer': len(layers) - 1, 'turnFraction': layers[-1]['n'] - cf,
                             'point_m': list(out[-1])}}


def bundle_dframe(p, pts_per_turn=32, name='dframe-design'):
    """D-frame family: p = a solenoid_dframe.generate input (e.g. solenoid_viability_dframe.design(point)[0])."""
    from materialsScience import solenoid_dframe as F
    from materialsScience import solenoid_spool_fdm as sf
    from materialsScience.solenoid_study_rows import part_type
    g = F.generate(p)
    if not g.get('ok') or 'layout' not in g:
        return {'ok': False, 'error': g.get('error') or 'generate failed', 'checks': g.get('checks')}
    L = g['layout']
    od, d, xo = L['wire_od_m'], L['depth_m'], L['xoff_m']
    ref = 'gen:solenoid-dframe/%s' % name
    lam = {'kind': 'lamination', 'sheet_m': L['sheet_m'], 'epoxy_m': L['epoxy_m'], 'pitch_m': L['stack_pitch_m'],
           'sheets': L['n_sheets'], 'stackingFactor': L['stacking_factor'], 'stackAxis': '+z',
           'note': 'one epoxy-coated sheet stack; flux runs along the sheets (x-y plane)'}
    parts = [{'id': 'assembly', 'partRef': ref, 'parent': None, 'role': 'assembly', 'kind': 'group',
              'displayName': 'D-frame solenoid', 'rect': None, 'features': []},
             {'id': 'stator', 'partRef': ref + '/stator', 'parent': 'assembly', 'role': 'stator', 'kind': 'group',
              'displayName': 'laminated D-frame', 'rect': None, 'features': [lam]}]
    for nm, r in zip(g['names'], g['regions']):
        mv = nm == 'plunger'
        parts.append({'id': nm, 'partRef': '%s/%s' % (ref, nm), 'parent': 'assembly' if mv else 'stator',
                      'role': 'armature' if mv else 'frame', 'kind': 'laminated-box', 'moving': mv, 'magnetic': True,
                      'displayName': nm.replace('-', ' ') + (' (moving)' if mv else ''),
                      'box': {'x0': r['x0'], 'x1': r['x1'], 'y0': r['y0'], 'y1': r['y1'], 'z0': -d / 2, 'z1': d / 2},
                      'rect': None, 'features': [lam]})
    gr = L['groove']
    c, wall, tf = L['clearance_m'], L['wall_m'], L['flange_m']
    hx_in, hz_in = L['x_in_m'], d / 2 + c
    parts.append({'id': 'bobbin', 'partRef': ref + '/bobbin', 'parent': 'assembly', 'role': 'spool',
                  'kind': 'rect-bobbin', 'moving': False, 'magnetic': False,
                  'displayName': 'printed rectangular bobbin (%s)' % (p['spool'].get('material') or 'pla'),
                  'rect': None, 'bobbin': {
                      'centre_x_m': xo, 'y0_m': L['y_b0_m'], 'y1_m': L['y_b1_m'], 'bore_half_x_m': hx_in,
                      'bore_half_z_m': hz_in, 'wall_m': wall, 'core_half_x_m': L['core_a_m'] / 2,
                      'core_half_z_m': L['core_b_m'] / 2, 'flange_m': tf, 'flange_half_x_m': L['x_w1_m'],
                      'flange_half_z_m': L['core_b_m'] / 2 + L['window_m']},
                  'features': [{'kind': 'pitch-groove', 'printable': gr['printable'],
                                'depth_m': gr['depth_m'] if gr['printable'] else None, 'radius_m': gr.get('radius_m'),
                                'pitch_m': od, 'path': 'crossover-rounded-rect', 'turns': L['per_layer'],
                                'y_first_m': L['y_first_m'], 'note': gr.get('why', '')}]})
    layers = dframe_turn_layout(L)
    pk = g['coils'][0]
    parts.append({'id': 'winding', 'partRef': ref + '/winding', 'parent': 'assembly', 'role': 'coil',
                  'kind': 'winding-rrect', 'moving': False, 'magnetic': False,
                  'displayName': 'winding: %g mm wire, %d turns' % (L['wire_d_m'] * 1e3, g['turns']),
                  'rect': None, 'coilRects': g['coils'], 'features': []})
    for q in parts:
        q['partType'] = part_type(q['id'], q.get('role', ''))
        q.setdefault('magnetic', False)
        q.setdefault('moving', False)
        q.setdefault('note', '')
    line, info = dframe_centreline(L, layers, pts_per_turn)
    hx, hz = L['core_a_m'] / 2, L['core_b_m'] / 2
    length = sum(lay['n'] * (4 * (hx + hz) + 2 * math.pi * lay['offset_m']) for lay in layers)
    centres = [[xo + sgn * (hx + lay['offset_m']), lay['y_first_m'] + i * od]
               for lay in layers for i in range(lay['n']) for sgn in (1, -1)]
    sec = {'winding': {'partRef': ref + '/winding', 'partType': 'SolenoidMagnetWire', 'kind': 'wire-turns',
                       'fillRule': 'evenodd', 'anchor_m': [xo, (pk['y0'] + pk['y1']) / 2],
                       'rings': [_circle(x, y, od / 2) for x, y in centres], 'wireCentres_m': centres,
                       'enamelOuterRadius_m': od / 2, 'copperRadius_m': L['wire_d_m'] / 2, 'turns': len(centres) // 2}}
    for q in parts:
        if q['kind'] == 'laminated-box':
            bx = q['box']
            sec[q['id']] = {'partRef': q['partRef'], 'partType': q['partType'], 'kind': 'solid', 'fillRule': 'evenodd',
                            'anchor_m': [(bx['x0'] + bx['x1']) / 2, (bx['y0'] + bx['y1']) / 2],
                            'rings': [[[bx['x0'], bx['y0']], [bx['x1'], bx['y0']], [bx['x1'], bx['y1']],
                                       [bx['x0'], bx['y1']]]]}
    return {'ok': True, 'schema': SCHEMA, 'family': 'dframe', 'design': name, 'ref': ref, 'title': name,
            'frame': {'axis': '+y (stroke)', 'x': 'across the frame', 'z': 'across the sheet stack (0 = mid-depth)',
                      'unit': 'm', 'origin': 'the solver region frame (xoff/yoff applied)'},
            'parts': parts,
            'windings': [{'partId': 'winding', 'index': 1, 'layers': layers, 'summary': {
                'turns': g['turns'], 'turnsFit': g['turnsFit'], 'perLayer': L['per_layer'], 'nLayers': len(layers),
                'wire_d_m': L['wire_d_m'], 'wire_od_m': od, 'R_ohm_20C': g['R_ohm_20C'],
                'length_m': g['wireLengthM'], 'lengthFromTurns_m': length, 'path': 'crossover-rounded-rect',
                'coreHalfX_m': hx, 'coreHalfZ_m': hz, 'centreX_m': xo},
                'helix': dict(info, pointsPerTurn=pts_per_turn, points_m=[list(map(float, q)) for q in line])}],
            'wire': {'d_m': L['wire_d_m'], 'od_m': od, 'turns': g['turns']},
            'plunger': {'w_m': p['w_p_m'], 'depth_m': d, 'len_m': L['plunger_len_m'], 'stroke_m': g['stroke_m'],
                        'mass_kg': g['plungerMassKg']},
            'sections': {'plane': {'z_m': 0.0, 'coords': 'absolute region-frame (x, y) m',
                                   'note': 'the 2-D field plane (mid-stack); both coil sides drawn as wire circles'},
                         'parts': sec},
            'checks': g['checks'], 'labels': g['labels'], 'size': g['size'],
            'provenance': {'design': {k: v for k, v in p.items() if k != 'spool'}, 'spool': p.get('spool'),
                           'modules': {os.path.basename(m.__file__): _sha(m.__file__) for m in (F, sf)},
                           'written_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}}
