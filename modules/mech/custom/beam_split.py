"""
@module mech.custom.beam_split

agg-0 (PART_AGGREGATION_PLAN §3.1, EMBEDDED_PLAN_SET_REVIEW_R1 R-13, §4): a straight beam too long for a tool becomes
ONE logical part made of printable pieces joined by splices.

THE AGGREGATE IS A CompositionNode (R-13, following D-mxc-8: mech nests things with composition). Rows written:
  MechExtrusionBeam        one per piece, the source beam's segments cut at the joints (the existing beam row path:
                           extrusion_rows._beam_evaluate_row evaluates each, mass included)
  MechPartVariant (+ MechFeature)   one per piece, through mech-part-from-source (part_source.part_from_source)
  PartComponentDefinition  one per piece, `pc-mech-<piece variant>` (the name mech's assembly splice uses for an
                           instance's component), material and the printed condition from feasibility
  CompositionNode          `node-<beam>@r<rev>`, members = the pieces (kind 'component', quantity 1), in order
                           along the beam; declared_level '' so composition DERIVES it from the splices
                           (derive_level: all separable -> 'assembly'; a bonded splice, agg-1, would make it 'part')
  InterfaceDefinition      one per joint, `if-<beam>@r<rev>-s<k>`, owned by the node, member_a = piece k,
                           member_b = piece k + 1: the splice. Its kind is left UNSPECIFIED (retention_scheme '',
                           realization theoretical): the splice joint models are agg-1. dof_removed = all six (a
                           splice is meant to make the pieces act as one part; its stiffness is agg-1's model);
                           designed_separable True (studs and splice plates come apart, D-agg-3 hardware).
  MechPartInstance         the logical part: variant_ref = the unsplit beam's variant (one identity in the parent
                           assembly), component_ref = the node. A named `instance` is re-pointed at the node; with
                           none, `<beam>@r<rev>` is written (assembly_ref = `assembly`, '' allowed).
No new row class: the chain order is the node's members order plus each splice's member pair, the piece lengths are
on the piece variants, and the joint position on each splice's display name and notes. Nothing is deleted; a changed
input (beam identity, capability, material, maximum, forbidden zones, the limits that set the maximum) gives a new
revision `r<sha256[:12]>` and new names, so earlier rows are never edited. The same inputs rewrite the same rows with
the same values (idempotent).

THE MAXIMUM PIECE LENGTH M is the smallest of what is stated:
  max_piece_length_mm   the parameter (> 0)
  dimension:max_piece_length   the capability's limit row, when it states one
  the envelope          the maximum piece length of the orientation mech-part-feasibility CHOOSES (print-orientation
                        slice): the best orientation that passes both the envelope and the print rules
                        (mech-lattice-print-rules). For the seeded slotted lattices lying flat is refused, so it is
                        standing: build_z, printed-Z. With orientation_mode='envelope-only' (labelled, v1): the
                        longest piece that passes the envelope test in any orientation (standing build_z; lying along
                        X / Y; lying on the bed diagonal, width counted), print rules not applied
Each piece's PartComponentDefinition.material_condition is the printed condition of the chosen orientation
(part_route.printed_condition: standing -> printed-Z, lying -> printed-XY), from mech-part-feasibility on the piece.
A beam whose whole length already fits (mech-part-feasibility envelope passes) and is <= the parameter returns ONE
piece and writes no node.

THE SPLIT (pure: split_positions). Forbidden zones are open intervals (a, b) along the beam from its start: a joint
may sit on a zone's edge, not inside.
  1. n0 = ceil(L / M) equal pieces: joints at k L / n0. If none is inside a zone, done (the fewest pieces, equal).
  2. Otherwise: allowed = [0, L] minus the zones. Forward greedy: z_0 = 0, z_k = the largest allowed point
     <= z_(k-1) + M. It reaches L in the fewest pieces n (>= n0; the standard interval-cover argument); if it stalls
     (no allowed point in (z, z + M]) NO PLACEMENT EXISTS and the analysis refuses, naming the zone.
     Backward: y_n = L, y_k = the smallest allowed point >= y_(k+1) - M (the earliest joint k that still lets the
     rest finish in n - k pieces).
  3. For k = 1 .. n - 1: x_k = the allowed point nearest the equal position k L / n inside
     [max(y_k, x_(k-1)), min(x_(k-1) + M, z_k)]; inside a zone the two zone edges are the candidates, the nearer wins
     (ties: the lower). The window is never empty (y_k <= x_(k-1) + M because y_(k-1) <= x_(k-1)), so every piece is
     <= M and the pieces sum to L. Equal positions are kept wherever they are allowed and reachable; only the joints
     a zone forces move (and a neighbour when the maximum requires it). Lengths are rounded to 1e-6 mm.
Each piece is then re-checked with mech-part-feasibility (part_feasibility.part_feasibility on the piece variant).

AnalysisCall entry point (seeded in mech_beam_split_seed as `mech-beam-split`):
  beam_split(manager, beam, capability, material='', max_piece_length_mm=0, forbidden_json='[]', assembly='',
             instance='', wall_nozzle_multiple=2.0, orientation_mode='combined')
"""
import hashlib
import json
import math

from mech.custom.library_rows import _all, _g, _persist, _put

PROV = 'agg-0'
_EPS = 1e-9
ALL_DOF = ['tx', 'ty', 'tz', 'rx', 'ry', 'rz']


# ---- the split (pure) --------------------------------------------------------------------------------------------

def _zones(L, forbidden):
    """Normalised open intervals inside (0, L), merged and sorted."""
    out = []
    for z in forbidden or []:
        a, b = (float(z[0]), float(z[1])) if not isinstance(z, dict) else (float(z['from_mm']), float(z['to_mm']))
        a, b = max(0.0, min(a, b)), min(L, max(a, b))
        if b - a > _EPS:
            out.append([a, b])
    out.sort()
    merged = []
    for a, b in out:
        if merged and a < merged[-1][1] - _EPS:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def _inside(x, zones):
    return next(((a, b) for a, b in zones if a + _EPS < x < b - _EPS), None)


def _largest_allowed_le(x, zones):
    z = _inside(x, zones)
    return z[0] if z else x


def _smallest_allowed_ge(x, zones):
    z = _inside(x, zones)
    return z[1] if z else x


def split_positions(L, M, forbidden=()):
    """Piece lengths for a straight beam of length L with maximum piece M and forbidden open intervals (see the
    module doc). -> dict(ok, n, joints_mm, lengths_mm, rule, moved) or dict(ok=False, error, zone)."""
    L, M = float(L), float(M)
    if not (L > 0 and M > 0):
        return dict(ok=False, error='length %g and maximum piece %g must both be > 0' % (L, M))
    zones = _zones(L, forbidden)
    n0 = max(1, int(math.ceil(L / M - 1e-12)))
    equal = [k * L / n0 for k in range(1, n0)]
    hit = [(x, _inside(x, zones)) for x in equal if _inside(x, zones)]
    if not hit:
        lengths = [L / n0] * n0
        return dict(ok=True, n=n0, joints_mm=[round(x, 6) for x in equal], lengths_mm=[round(v, 6) for v in lengths],
                    zones=zones, moved=[], equal=True,
                    rule='ceil(%g / %g) = %d equal pieces of %g mm%s' % (
                        L, M, n0, round(L / n0, 6), '; no joint in a forbidden zone' if zones else ''))
    # 2. forward greedy reach (fewest pieces) and backward earliest positions
    z = [0.0]
    while z[-1] < L - _EPS:
        reach = min(z[-1] + M, L)
        nxt = reach if reach >= L - _EPS else _largest_allowed_le(reach, zones)
        if nxt <= z[-1] + _EPS:
            zone = _inside(reach, zones)
            return dict(ok=False, zone=list(zone), error=(
                'no placement exists: from a joint at %g mm the next allowed position within the %g mm maximum would '
                'be inside the forbidden zone %g..%g mm (%g mm long; a joint may sit only on its edges)' % (
                    z[-1], M, zone[0], zone[1], zone[1] - zone[0])))
        z.append(nxt)
    n = len(z) - 1
    y = [0.0] * (n + 1)
    y[n] = L
    for k in range(n - 1, 0, -1):
        y[k] = _smallest_allowed_ge(max(0.0, y[k + 1] - M), zones)
    x = [0.0]
    moved = []
    for k in range(1, n):
        lo, hi = max(y[k], x[-1]), min(x[-1] + M, z[k])
        target = k * L / n
        c = min(max(target, lo), hi)
        zone = _inside(c, zones)
        if zone:
            cands = [e for e in zone if lo - _EPS <= e <= hi + _EPS]
            c = min(cands, key=lambda e: (abs(e - target), e))
        if abs(c - target) > 1e-6:
            tz = _inside(target, zones)
            why = ('the equal position is inside forbidden zone %g..%g mm' % tz) if tz else \
                'window [%g, %g] mm keeps every piece <= %g mm' % (round(lo, 6), round(hi, 6), M)
            moved.append(dict(joint=k, equal_mm=round(target, 6), placed_mm=round(c, 6), why=why))
        x.append(c)
    x.append(L)
    lengths = [round(x[k + 1] - x[k], 6) for k in range(n)]
    return dict(ok=True, n=n, joints_mm=[round(v, 6) for v in x[1:-1]], lengths_mm=lengths, zones=zones, moved=moved,
                equal=False, forward_reach_mm=[round(v, 6) for v in z], earliest_mm=[round(v, 6) for v in y],
                rule=('%d equal joints (ceil(%g / %g) = %d) hit forbidden zones %s; fewest pieces with allowed joints '
                      '%d; joints nearest the equal positions k L / %d within the reach windows' % (
                          n0 - 1, L, M, n0, ', '.join('%g..%g' % (a, b) for a, b in zones), n, n)))


def longest_piece(w, h, X, Y, Z):
    """(length, how) of the longest piece of a w x h cross-section that passes part_feasibility's envelope test."""
    from mech.custom.part_feasibility import envelope_orientations, longest_on_diagonal
    cands = [(Z, 'standing: build_z %g mm' % Z), (X, 'lying along X: build_x %g mm' % X),
             (Y, 'lying along Y: build_y %g mm' % Y)]
    for side in sorted({w, h}):
        if side <= min(X, Y) + _EPS:
            cands.append((longest_on_diagonal(side, X, Y), 'lying on the bed diagonal, %g mm wide' % side))
    ok = [c for c in cands if any(t['fits'] for t in envelope_orientations(dict(x=w, y=h, z=c[0] - 1e-6), X, Y, Z, 'z'))]
    return max(ok, key=lambda c: c[0]) if ok else (None, 'no orientation of the %g x %g cross-section fits' % (w, h))


# ---- rows --------------------------------------------------------------------------------------------------------

def _j(v):
    return json.dumps(v, sort_keys=True)


def _find(manager, cls, name):
    return next((r for r in _all(manager, cls) if _g(r, 'name') == name), None)


def cut_segments(segments, a, b):
    """The profile segments of [a, b] mm along a beam (lengths rounded to 1e-6)."""
    out, z = [], 0.0
    for seg in segments:
        L = float(seg['length_mm'])
        lo, hi = max(a, z), min(b, z + L)
        if hi - lo > 1e-6:
            out.append(dict(seg, length_mm=round(hi - lo, 6)))
        z += L
    return out


def _composition():
    from composition.component_basis import PartComponentDefinition
    from composition.interface_basis import InterfaceDefinition
    from composition.node_basis import CompositionNode
    return PartComponentDefinition, CompositionNode, InterfaceDefinition


def beam_split(manager, beam='', capability='', material='', max_piece_length_mm=0.0, forbidden_json='[]',
               assembly='', instance='', wall_nozzle_multiple=2.0, orientation_mode='combined', **_):
    """mech-beam-split: a straight beam -> pieces + an aggregate CompositionNode (see the module doc)."""
    from mech.custom import extrusion_rows as er
    from mech.custom.part_feasibility import _Limits, part_feasibility
    from mech.custom.part_source import part_from_source
    from mech import mech_assembly_basis as asm
    from mech import mech_extrusion_basis as xrows
    beam, capability, material, assembly, instance = (str(x or '').strip() for x in
                                                      (beam, capability, material, assembly, instance))
    row = er._beam(manager, beam)
    if row is None:
        return dict(ok=False, status=404, error='no MechExtrusionBeam named %r' % beam,
                    suggestion=dict(knob='beam', evidence=sorted(_g(r, 'name') for r in _all(manager, 'MechExtrusionBeam'))[:20]))
    try:
        forbidden = json.loads(forbidden_json) if isinstance(forbidden_json, str) and forbidden_json.strip() else \
            (forbidden_json or [])
        if not isinstance(forbidden, list):
            raise ValueError
    except ValueError:
        return dict(ok=False, status=400, error='forbidden_json must be a JSON list of [from_mm, to_mm] pairs',
                    suggestion=dict(knob='forbidden_json'))
    try:
        M_param = float(max_piece_length_mm or 0.0)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, error='max_piece_length_mm must be a number', suggestion=dict(knob='max_piece_length_mm'))
    bj = json.loads(_g(row, 'beam_json') or '{}')
    if any('machined' in s for s in bj.get('segments') or []):
        return dict(ok=False, status='refused', knob='beam',
                    error='beam %s has machined segments; v1 splits straight beams of profile segments only' % beam)
    whole = part_from_source(manager, source='MechExtrusionBeam:' + beam)
    if not whole.get('ok'):
        return dict(whole, stage='the unsplit beam -> variant (mech-part-from-source)')
    v0 = whole['variant']
    material = material or _g(row, 'material_ref') or ''
    mode = str(orientation_mode or 'combined').strip() or 'combined'
    f0 = part_feasibility(manager, variant=v0, material=material, capability=capability,
                          wall_nozzle_multiple=wall_nozzle_multiple, orientation_mode=mode)
    if not f0.get('ok'):
        return dict(f0, stage='feasibility of the unsplit beam')
    blocking = [k for k in ('material', 'min_wall', 'print_rules') if f0['checks'].get(k, {}).get('status') == 'fail']
    if blocking:
        return dict(ok=False, status='refused', knob='capability / material', feasibility=f0,
                    error='splitting cannot help: %s fails on %s (%s)' % (', '.join(blocking), capability,
                                                                          '; '.join(f0['refusals'])))
    vrow = _find(manager, 'MechPartVariant', v0)
    dims = json.loads(_g(vrow, 'dims_json') or '{}')
    L, w, h = float(dims['L']), float(dims['width']), float(dims['height'])

    # -- the maximum piece length
    lim = _Limits(manager, capability, material)
    env = [lim.get('dimension:build_%s' % a, need=False) for a in 'xyz']
    cands = []
    if M_param > 0:
        cands.append((M_param, 'max_piece_length_mm parameter %g mm' % M_param))
    mp = lim.get('dimension:max_piece_length', need=False)
    if mp is not None:
        cands.append((float(mp['value']), '%s dimension:max_piece_length %g mm' % (capability, float(mp['value']))))
    applied = (f0['checks'].get('print_rules') or {}).get('applies')
    chosen = f0.get('chosen_orientation')
    if applied and chosen is None:
        return dict(ok=False, status='refused', knob='capability (its print limits) / beam (its profile)',
                    feasibility=f0, error='no orientation of %s can be judged printable on %s, so no piece length is '
                                          'derived: %s' % (beam, capability, f0['checks']['print_rules']['reason']))
    if None not in env:
        X, Y, Z = (float(e['value']) for e in env)
        if applied:
            Le, how = chosen['max_piece_length_mm'], '%s (%s, print rules pass; %s along the length): %s' % (
                chosen['orientation'], chosen['build_orientation'], chosen['material_condition'],
                chosen['max_piece_how'])
        else:
            Le, how = longest_piece(w, h, X, Y, Z)
        if Le is not None:
            cands.append((Le, 'envelope of %s: %s = %.3f mm' % (capability, how, Le)))
    if not cands:
        return dict(ok=False, status='refused', knob='max_piece_length_mm',
                    error='no maximum piece length: no parameter, %s states no dimension:max_piece_length and its '
                          'envelope limits are missing (%s)' % (capability, ', '.join(
                              'dimension:build_%s' % a for a, e in zip('xyz', env) if e is None)))
    M, M_basis = min(cands, key=lambda c: c[0])
    fits_whole = bool(chosen and chosen['fits']) if applied else f0['checks'].get('envelope', {}).get('status') == 'pass'
    base = dict(ok=True, beam=beam, capability=capability, material=material, length_mm=L, logical_variant=v0,
                logical_mass_g=_g(vrow, 'mass_g'), max_piece_mm=round(M, 6), max_piece_basis=M_basis,
                max_piece_candidates=[dict(mm=round(c[0], 6), basis=c[1]) for c in cands], unsplit_feasibility=dict(
                    verdict=f0['verdict'], grade=f0['grade'], gaps=f0['gaps']),
                mode=f0.get('mode'), orientation=chosen and chosen['orientation'],
                material_condition=(chosen or {}).get('material_condition', ''),
                orientations=[o['words'] for o in f0.get('orientations') or []])
    if fits_whole and (M_param <= 0 or L <= M_param + _EPS):
        return dict(base, verdict='one-piece', pieces=[dict(index=1, start_mm=0.0, length_mm=L, variant=v0,
                                                            verdict=f0['verdict'])],
                    lengths_mm=[L], joints_mm=[], node='', interfaces=[], instance='',
                    rule='the whole %g mm beam fits %s (%s): one piece, no node' % (
                        L, capability, f0['summary']))
    sp = split_positions(L, M, forbidden)
    if not sp['ok']:
        return dict(base, ok=False, status='refused', knob='forbidden_json / max_piece_length_mm', error=sp['error'],
                    zone=sp.get('zone'))
    if sp['n'] == 1:
        return dict(base, ok=False, status='refused', knob='capability',
                    error='the beam is shorter than the maximum piece %g mm yet does not fit %s: %s' % (
                        M, capability, '; '.join(f0['refusals'])))
    try:
        PartComponentDefinition, CompositionNode, InterfaceDefinition = _composition()
    except ImportError:
        return dict(base, ok=False, status='refused', knob='composition module',
                    error='composition is not importable, so the aggregate node cannot be written')

    # -- revision: every input that decides the rows
    identity = _g(row, 'identity') or ''
    key = dict(beam=beam, identity=identity, length_mm=L, capability=capability, material=material,
               max_piece_mm=round(M, 6), max_piece_basis=M_basis, zones=sp['zones'], lengths_mm=sp['lengths_mm'],
               assembly=assembly, instance=instance, orientation_mode=mode,
               orientation=(chosen or {}).get('orientation', ''))
    rev = hashlib.sha256(_j(key).encode()).hexdigest()[:12]
    tag = '%s@r%s' % (beam, rev)
    node_name = 'node-' + tag
    pieces, starts, created = [], [0.0], []
    for v in sp['lengths_mm'][:-1]:
        starts.append(round(starts[-1] + v, 6))
    for k, (a, ln) in enumerate(zip(starts, sp['lengths_mm']), 1):
        segs = cut_segments(bj['segments'], a, a + ln)
        if any(s['length_mm'] < 1.0 for s in segs):
            return dict(base, ok=False, status='refused', knob='forbidden_json',
                        error='piece %d (%g..%g mm) would hold a segment shorter than 1 mm (a joint within 1 mm of a '
                              'segment boundary); forbid that interval' % (k, a, a + ln))
        pname = '%s-p%d' % (tag, k)
        prow = er._beam(manager, pname)
        pj = dict(units='mm', process=bj.get('process', 'printed'), segments=segs)
        if prow is None:
            prow = _put(manager, xrows.MechExtrusionBeam, dict(
                name=pname, label='Piece %d of %d of %s (split r%s)' % (k, sp['n'], beam, rev), listed='yes',
                beam_json=_j(pj), material_ref=_g(row, 'material_ref') or 'aluminium-6060'))
            created.append('MechExtrusionBeam:' + pname)
        if _g(prow, 'status') != 'valid' or not _g(prow, 'evaluated_at'):
            er._beam_evaluate_row(manager, prow)
        made = part_from_source(manager, source='MechExtrusionBeam:' + pname)
        if not made.get('ok'):
            return dict(base, ok=False, stage='piece %d -> variant' % k, error=made.get('error'), detail=made)
        fz = part_feasibility(manager, variant=made['variant'], material=material, capability=capability,
                              wall_nozzle_multiple=wall_nozzle_multiple, orientation_mode=mode)
        cond = (fz.get('material_condition') or {}).get('condition', '')
        comp = 'pc-mech-' + made['variant']
        if _find(manager, 'PartComponentDefinition', comp) is None:
            created.append('PartComponentDefinition:' + comp)
        _put(manager, PartComponentDefinition, dict(
            name=comp, display_name=made['variant'], material_ref=material, material_condition=cond, shape_ref='',
            shape_units='mm', coating_ref='', coating_build_mm=0.0, process_state_ref='', quantity=1, is_prior=True,
            provenance_id=PROV, notes='piece %d of %d of %s: %g..%g mm along the beam (split r%s); geometry = '
                                     'MechPartVariant %s' % (k, sp['n'], beam, a, a + ln, rev, made['variant'])))
        pieces.append(dict(index=k, start_mm=a, length_mm=ln, beam=pname, variant=made['variant'], component=comp,
                           mass_g=made['mass_g'], mass_g_basis=made['mass_g_basis'], verdict=fz.get('verdict'),
                           grade=fz.get('grade'), material_condition=cond, refusals=fz.get('refusals', []),
                           orientation=(fz.get('chosen_orientation') or {}).get('orientation', ''),
                           gaps=fz.get('gaps', [])))
    if _find(manager, 'CompositionNode', node_name) is None:
        created.append('CompositionNode:' + node_name)
    _put(manager, CompositionNode, dict(
        name=node_name, display_name='%s as %d printed pieces (split r%s)' % (beam, sp['n'], rev),
        declared_level='',                                  # derived live from the splices (composition)
        members_json=_j([dict(ref=p['component'], kind='component', quantity=1) for p in pieces]),
        functional_ref='', genealogy_ref='', bulk_failure_mode_refs_json='[]', is_prior=True, provenance_id=PROV,
        notes='agg-0 aggregate part (R-13): members = the pieces in order from the beam start; interfaces = the '
              'splices. Inputs: %s' % _j(key)))
    interfaces = []
    for k, x in enumerate(sp['joints_mm'], 1):
        iname = 'if-%s-s%d' % (tag, k)
        if _find(manager, 'InterfaceDefinition', iname) is None:
            created.append('InterfaceDefinition:' + iname)
        _put(manager, InterfaceDefinition, dict(
            name=iname, display_name='splice %d at %g mm (kind unspecified)' % (k, x), node_ref=node_name,
            member_a=pieces[k - 1]['component'], member_b=pieces[k]['component'], designed_separable=True,
            dof_removed_json=_j(ALL_DOF), retention_scheme='', retention_material_requirements_json='{}',
            failure_mode_refs_json='[]', equation_refs_json='[]', realization_level='theoretical',
            qualifying_act='agg-1: choose the splice (core stud / splice plates) and check its joint model',
            is_prior=True, provenance_id=PROV,
            notes='agg-0 splice between piece %d and piece %d at %g mm from the beam start; splice kind unspecified '
                  '(retention_scheme empty until agg-1); dof_removed = all six by intent (one logical part), its '
                  'compliance is agg-1' % (k, k + 1, x)))
        interfaces.append(dict(name=iname, at_mm=x, member_a=pieces[k - 1]['component'], member_b=pieces[k]['component']))
    # -- the logical part
    inst_name = instance or tag
    inst = _find(manager, 'MechPartInstance', inst_name)
    previous = _g(inst, 'component_ref') if inst is not None else None
    if inst is None:
        created.append('MechPartInstance:' + inst_name)
        _put(manager, asm.MechPartInstance, dict(
            name=inst_name, assembly_ref=assembly, variant_ref=v0, component_ref=node_name,
            placement_json=_j({'origin': [0, 0, 0], 'rotation': [1, 0, 0, 0], 'placement_basis': 'given'}),
            material_option_ref='', quantity_role='body', quantity=1, is_prior=True, provenance_id=PROV,
            notes='logical part %s realised by %s (agg-0, R-13)' % (beam, node_name)))
    else:
        if isinstance(inst, dict):
            inst['component_ref'] = node_name
        else:
            inst.component_ref = node_name
    _persist(manager, 'mech-beam-split')
    masses = [p['mass_g'] for p in pieces]
    total = round(sum(masses), 3) if all(isinstance(x, (int, float)) and x >= 0 for x in masses) else -1.0
    feasible = all(str(p['verdict']) == 'feasible' for p in pieces)
    return dict(base, verdict='split' if feasible else 'split-pieces-not-all-feasible', revision=rev, n=sp['n'],
                lengths_mm=sp['lengths_mm'], joints_mm=sp['joints_mm'], sum_mm=round(sum(sp['lengths_mm']), 6),
                rule=sp['rule'], moved=sp['moved'], zones=sp['zones'], pieces=pieces, node=node_name,
                interfaces=interfaces, instance=inst_name, instance_previous_component_ref=previous,
                pieces_mass_g=total, all_pieces_feasible=feasible, created=created,
                summary='%s: %d pieces %s, %d splices, node %s' % (beam, sp['n'], sp['lengths_mm'],
                                                                   len(interfaces), node_name))
