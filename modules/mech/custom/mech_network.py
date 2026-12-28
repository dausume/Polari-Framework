"""
@module mech.custom.mech_network

arc mns engine: MECHANICAL NETWORKS (the circuit-diagram equivalent for mechanical systems).

  build_network(manager, drivetrain)   generate the network rows from a MechAxisDriveTrain + its gantry layout:
                                       per gantry type a different topology and 3-D schematic layout (single axis,
                                       CoreXY coupler, bridge with two screws into one beam)
  state_space(manager, network)        derive x' = A x + B u from the network (bond-graph roles):
                                         every node's velocity is a linear map of the independent coordinates q
                                         (transformers and rigid links propagate; a compliance with a known k makes
                                         its far node a new coordinate); then
                                         M = sum_I m J^T J,  K = sum_C k d^T d,  C = sum_R c d^T d  (d = J_a - J_b)
                                         A = [[0, I], [-M^-1 K, -M^-1 C]],  B = [[0], [M^-1 G]]
                                       natural frequencies from M^-1 K; rigid-body modes counted
  render_views(manager, network)       one SVG per reference level, each SEEN FROM ABOVE (+z toward the viewer):
                                       an element or axis that leaves the plane is drawn foreshortened (dashed) and
                                       labelled with its z-angle and true length; one seen end-on is a dot-in-circle
                                       (toward the viewer, +z) or cross-in-circle (away, -z) with its angle; an
                                       element between levels becomes an off-level connector on both views
Every value carries a basis; an undetermined one (-1) is a gap and never made up (a belt with no stiffness is
treated as rigid and says so).
"""
import json
import math

from mech.mech_physics_equations_seed import mech_eq

from mech.custom.mech_gantry import _j, _named, _rows, gantry_check
from mech.objects.mech_gantry._shared import GRAVITY_M_S2
from mech.objects.mech_network._shared import (MECH_SCHEMATIC_ANGLE_LABEL_MIN_DEG, MECH_SCHEMATIC_END_ON_FRACTION,
                                               MECH_SCHEMATIC_VIEW_KINDS, PROV)

GROUND = 'ground'


# ----------------------------------------------------------------------------------------------------------------
# generation
class _Net:
    def __init__(self, name, manager=None):
        self.name, self.nodes, self.elements, self.levels, self.gaps = name, [], [], [], []
        self.manager = manager   # so the part math models (EquationDefinition rows) are read live

    def node(self, key, label, domain, pos, axis):
        n = dict(name='%s/n:%s' % (self.name, key), network_ref=self.name, label=label, domain=domain,
                 position_json=json.dumps([round(float(v), 3) for v in pos]),
                 axis_json=json.dumps([round(float(v), 6) for v in axis]), is_prior=False, provenance_id=PROV)
        self.nodes.append(n)
        return n['name']

    def el(self, key, kind, label, a, b, params=None, basis=None):
        self.elements.append(dict(name='%s/e:%s' % (self.name, key), network_ref=self.name, kind_ref='mech-el:' + kind,
                                  label=label, node_a=a, node_b=b, params_json=json.dumps(params or {}),
                                  basis_json=json.dumps(basis or {}), is_prior=False, provenance_id=PROV))

    def level(self, key, label, z0, z1):
        self.levels.append(dict(name='%s/l:%s' % (self.name, key), network_ref=self.name, label=label,
                                order=len(self.levels), z_min_mm=z0, z_max_mm=z1, is_prior=False, provenance_id=PROV))


def _steel_e_pa(manager):
    row = _named(manager, 'MechMaterialOption', 'steel_carbon')
    try:
        v = json.loads(row.properties_json)['youngs_modulus_gpa']
        return float(v['value']) * 1e9, 'MechMaterialOption steel_carbon youngs_modulus_gpa %s (%s)' % (
            v['value'], v.get('provenance', ''))
    except (AttributeError, KeyError, TypeError, ValueError):
        return None, 'no steel_carbon youngs_modulus_gpa row'


def _screw_k(manager, drive, dims, length_mm):
    """axial stiffness E A / L of the screw between its driven end and the nut at full travel (the softest point)."""
    e, esrc = _steel_e_pa(manager)
    if e is None or length_mm <= 0:
        return -1.0, {'basis': 'undetermined', 'source': esrc}
    if drive == 'mech-drive:lead-screw' and 'pitch' in dims:
        ac = 0.25 if 1.5 < float(dims['pitch']) <= 5 else (0.15 if float(dims['pitch']) <= 1.5 else 0.5)
        d3 = mech_eq('eq-mech-trapezoidal-root-diameter', manager, d=float(dims['d']), P=float(dims['pitch']), a=ac)
        dsrc = 'root d3 = d - (P + 2 a_c) = %.2f mm (ISO 2904 form; a_c %.2f mm as recalled, not checked against ' \
               'the standard text)' % (d3, ac)
        basis = 'derived'
    else:
        d3 = float(dims.get('d', -1))
        dsrc = 'NOMINAL d %.1f mm (root diameter not held): an UPPER bound on the stiffness' % d3
        basis = 'estimate'
    if d3 <= 0:
        return -1.0, {'basis': 'undetermined', 'source': 'no screw diameter'}
    k = mech_eq('eq-mech-axial-stiffness-round-bar', manager, E=e, d=d3 / 1000.0, L=length_mm / 1000.0)
    return k, {'basis': basis, 'equation': 'eq-mech-axial-stiffness-round-bar', 'source': 'E A / L: %s; %s; L = full travel %.0f mm (nut at the far end)' % (
        esrc, dsrc, length_mm)}


def _motor_chain(net, key, label, motor, stages, pos, shaft_axis, lay, spacing=70.0):
    """motor -> rotor inertia -> reducer stages, laid out along `lay` from `pos`; returns the last shaft node."""
    rotor = net.node(key + ':rotor', '%s rotor' % label, 'mech-rotary', pos, shaft_axis)
    jr = float(getattr(motor, 'rotor_inertia_g_cm2', -1))
    net.el(key + ':motor', 'stepper-motor', '%s (%s)' % (label, motor.name), rotor, GROUND,
           {'torque': 'input', 'motor_ref': motor.name},
           {'torque': {'basis': 'cited', 'source': 'pull-out curve of %s' % motor.name}})
    net.el(key + ':J', 'rotor-inertia', 'J rotor', rotor, GROUND,
           {'J_kg_m2': jr * 1e-7 if jr > 0 else -1.0},
           {'J_kg_m2': {'basis': 'cited' if jr > 0 else 'undetermined',
                        'source': '%s rotor inertia %s g cm2' % (motor.name, jr)}})
    if jr <= 0:
        net.gaps.append('%s: rotor inertia not stated' % motor.name)
    cur, p = rotor, list(pos)
    for i, st in enumerate(stages):
        p = [p[k] + lay[k] * spacing for k in range(3)]
        out = net.node('%s:stage%d' % (key, i), '%s output' % st['drive_ref'].split(':')[-1], 'mech-rotary', p,
                       shaft_axis)
        net.el('%s:stage%d' % (key, i), st['drive_ref'].split(':')[-1], '%s %g:1' % (
            st['drive_ref'].split(':')[-1], st['ratio']), cur, out,
               {'terms': [[cur, 1.0 / float(st['ratio'])]], 'ratio': st['ratio'], 'efficiency': st['efficiency']},
               {'ratio': {'basis': st.get('basis', ''), 'source': st.get('source', '')},
                'efficiency': {'basis': st.get('basis', ''), 'source': st.get('source', '')}})
        cur = out
    return cur, p


def _linear_drive(net, key, ax, shaft, at, motion_axis, s_mm):
    """the axis's own rotary -> linear transformer; returns the drive-point node."""
    drive = ax['mech_drive']
    kind = {'mech-drive:belt-linear': 'belt-pulley', 'mech-drive:lead-screw': 'lead-screw',
            'mech-drive:ball-screw': 'ball-screw'}.get(drive)
    if kind is None:
        raise ValueError('no network element for %s yet' % drive)
    pt = net.node(key + ':drive', '%s drive point' % kind, 'mech-translational', at, motion_axis)
    g = s_mm / 1000.0 / (2 * math.pi)
    from mech.custom.mech_drivetrain import _lin_efficiency
    eta, eb = _lin_efficiency(drive, ax, net.manager)
    net.el(key + ':tf', kind, '%s %g mm/rev' % (kind, s_mm), shaft, pt,
           {'terms': [[shaft, g]], 'travel_per_rev_mm': s_mm, 'efficiency': eta if eta is not None else -1.0},
           {'terms': {'basis': 'derived', 'source': ax.get('travel_basis', '')},
            'efficiency': {'basis': eb.get('basis', ''), 'source': eb.get('source', '')}})
    return pt, kind


def _compliance(manager, net, key, ax, kind, a, b, travel):
    if kind == 'belt-pulley':
        net.el(key + ':C', 'belt-stretch', 'belt stretch', a, b, {'k_n_m': -1.0},
               {'k_n_m': {'basis': 'undetermined', 'source': 'no openly licensed GT2 belt stiffness (EA) held: '
                                                             'treated as RIGID, so no belt resonance is reported'}})
        net.gaps.append('%s: belt stiffness undetermined (treated as rigid)' % key)
    else:
        k, basis = _screw_k(manager, ax['mech_drive'], ax.get('drive_dims') or {}, travel)
        net.el(key + ':C', 'screw-stretch', 'screw stretch', a, b, {'k_n_m': k}, {'k_n_m': basis})
        if k < 0:
            net.gaps.append('%s: screw stiffness undetermined' % key)


def _load(net, key, node, mass, vertical, guide_ref, label='carriage'):
    net.el(key + ':m', 'mass', '%s %.3g kg' % (label, mass), node, GROUND, {'m_kg': mass},
           {'m_kg': {'basis': 'stated', 'source': 'the drivetrain row\'s stated sample load'}})
    net.el(key + ':guide', 'linear-guide', guide_ref.split(':')[-1], node, GROUND, {'guide_ref': guide_ref})
    net.el(key + ':friction', 'guide-friction', 'guide friction', node, GROUND, {'c_n_s_m': -1.0},
           {'c_n_s_m': {'basis': 'undetermined', 'source': 'no guide friction / damping figure held: 0 used, so the '
                                                           'modes below are undamped'}})
    if vertical:
        net.el(key + ':g', 'gravity', 'gravity %.3g N' % (mass * GRAVITY_M_S2), node, GROUND,
               {'force_n': -mass * GRAVITY_M_S2}, {'force_n': {'basis': 'derived', 'source': 'm g'}})


def build_network(manager, drivetrain='', write='yes', **_):
    """mech-network-build: generate the MechNetwork (+ levels, nodes, elements) of a MechAxisDriveTrain."""
    tr = _named(manager, 'MechAxisDriveTrain', drivetrain)
    if tr is None:
        return {'ok': False, 'error': 'no MechAxisDriveTrain %r' % drivetrain}
    g = gantry_check(manager, tr.gantry_ref)
    if not g.get('ok'):
        return {'ok': False, 'error': g.get('error')}
    ax = next((a for a in g['axes'] if a.get('axis') == tr.axis), None)
    motor = _named(manager, tr.motor_class or 'MotorCatalogEntry', tr.motor_ref)
    if ax is None or motor is None or not ax.get('mech_travel_per_motor_rev_mm'):
        return {'ok': False, 'error': 'axis, motor or travel per rev missing for %s' % drivetrain}
    layout = _named(manager, 'MechGantryLayoutKind', g['mech_layout'])
    stages = _j(tr, 'mech_stages_json', [])
    if any(st.get('gearbox_ref') for st in stages):
        # a stage that names a gearbox row holds no ratio of its own: the drivetrain check computes it
        from mech.custom.mech_drivetrain import drivetrain_check
        d = drivetrain_check(manager, drivetrain)
        if len(d.get('mech_stages') or []) != len(stages):
            return {'ok': False, 'error': 'a gearbox stage of %s cannot be resolved: %s' % (
                drivetrain, d.get('error') or d.get('errors'))}
        stages = d['mech_stages']
    s_mm = float(ax['mech_travel_per_motor_rev_mm'])
    travel = float(ax.get('travel_mm') or 0)
    m = float(tr.moving_mass_kg)
    name = 'mech-net:' + tr.name.split(':', 1)[-1]
    net = _Net(name, manager)
    coupled = layout is not None and layout.mech_coupling == 'mech-coupled-belt'
    if coupled:
        # CoreXY: two motors, shafts vertical below the belt plane, belts into a coupler, toolhead x and y
        net.level('motors', 'L0 motor plane (below the belts)', -200, -25)
        net.level('belts', 'L1 belt and toolhead plane', -25, 200)
        belts = []
        for side, x in (('a', -150.0), ('b', 150.0)):
            shaft, p = _motor_chain(net, 'motor-' + side, 'motor ' + side.upper(), motor, stages, [x, -40, -60],
                                    [0, 0, 1], [0, 0, -1], spacing=40)
            pt, kind = _linear_drive(net, 'belt-' + side, ax, shaft, [x, -40, 0], [0, 1, 0], s_mm)
            belts.append(pt)
        hx = net.node('toolhead-x', 'toolhead X', 'mech-translational', [0, 150, 0], [1, 0, 0])
        hy = net.node('toolhead-y', 'toolhead Y (and the X beam)', 'mech-translational', [0, 110, 0], [0, 1, 0])
        net.el('coupler-x', 'corexy-coupler', 'x = (a + b) / 2', belts[0], hx,
               {'terms': [[belts[0], 0.5], [belts[1], 0.5]], 'efficiency': 1.0},
               {'terms': {'basis': 'derived', 'source': 'CoreXY belt paths: x = (a + b) / 2'},
                'efficiency': {'basis': 'derived', 'source': 'belt losses counted at the pulleys'}})
        net.el('coupler-y', 'corexy-coupler', 'y = (a - b) / 2', belts[1], hy,
               {'terms': [[belts[0], 0.5], [belts[1], -0.5]], 'efficiency': 1.0},
               {'terms': {'basis': 'derived', 'source': 'CoreXY belt paths: y = (a - b) / 2'},
                'efficiency': {'basis': 'derived', 'source': 'belt losses counted at the pulleys'}})
        net.gaps.append('belts: stiffness undetermined (treated as rigid)')
        _load(net, 'x', hx, m, False, ax['mech_guide'], 'toolhead')
        _load(net, 'y', hy, m, False, ax['mech_guide'], 'toolhead + X beam')
        net.gaps.append('one stated mass used for both X and Y (the X beam moves only in Y): split it when known')
    elif int(ax.get('motor_count') or 1) >= 2 and g['mech_layout'] == 'mech-layout:bridge-dual-y':
        # bridge: two motors and screws along Y, both nuts carry one beam that sits above the screws
        net.level('screws', 'L0 screw plane', -100, 40)
        net.level('beam', 'L1 X-beam plane (above the screws)', 40, 400)
        beam = net.node('beam', 'X beam (carriage of Y)', 'mech-translational', [0, travel / 2, 90], [0, 1, 0])
        for side, x in (('l', -200.0), ('r', 200.0)):
            shaft, p = _motor_chain(net, 'motor-' + side, 'motor ' + side.upper(), motor, stages, [x, -60, 0],
                                    [0, 1, 0], [0, -1, 0])
            pt, kind = _linear_drive(net, 'screw-' + side, ax, shaft, [x, 0, 0], [0, 1, 0], s_mm)
            _compliance(manager, net, 'screw-' + side, ax, kind, pt, beam, travel)
        _load(net, 'beam', beam, m, False, ax['mech_guide'], 'beam')
        net.gaps.append('beam drawn 90 mm above the screws (schematic height, not a measured one)')
    else:
        vertical = bool(tr.vertical)
        mot_axis = [0, 0, 1] if (vertical and ax['mech_drive'] != 'mech-drive:belt-linear') else [0, 1, 0]
        motion = [0, 0, 1] if vertical else [1, 0, 0]
        top = travel if vertical else 0.0
        net.level('drive', 'L0 drive plane (motor, reducers, drive point)', -400, 40)
        net.level('carriage', 'L1 carriage plane' + (' (%.0f mm up the axis)' % top if vertical else ''), 40,
                  top + 200)
        if mot_axis == [0, 0, 1]:
            shaft, p = _motor_chain(net, 'motor', 'motor', motor, stages, [0, 0, -60 - 60 * len(stages)], mot_axis,
                                    [0, 0, 1], spacing=60)
            at = [0, 0, 0]
        else:
            shaft, p = _motor_chain(net, 'motor', 'motor', motor, stages, [0, -60 - 70 * len(stages), 0], mot_axis,
                                    [0, 1, 0])
            at = [0, 0, 0]
        pt, kind = _linear_drive(net, 'axis', ax, shaft, at, motion, s_mm)
        car = net.node('carriage', 'carriage', 'mech-translational',
                       [0, 0, top] if vertical else [travel / 2 if travel else 150, 0, 60], motion)
        _compliance(manager, net, 'axis', ax, kind, pt, car, travel)
        _load(net, 'carriage', car, m, vertical, ax['mech_guide'])
    net.nodes.append(dict(name=GROUND, network_ref=name, label='frame', domain='ground', position_json='[0, 0, 0]',
                          axis_json='[0, 0, 0]', is_prior=False, provenance_id=PROV))
    network = dict(name=name, display_name='Network of ' + (tr.display_name or tr.name), source_class='MechAxisDriveTrain',
                   source_ref=tr.name, mech_layout_ref=g['mech_layout'], gaps_json=json.dumps(net.gaps),
                   summary_json=json.dumps({'nodes': [n['name'] for n in net.nodes if n['name'] != GROUND],
                                            'elements': [e['name'] for e in net.elements],
                                            'levels': [lv['name'] for lv in net.levels]}),
                   is_prior=False, provenance_id=PROV)
    out = {'ok': True, 'network': network, 'levels': net.levels, 'nodes': [n for n in net.nodes if n['name'] != GROUND],
           'elements': net.elements, 'gaps': net.gaps}
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = _write(manager, out)
    return out


def _upsert(manager, cls_name, cls, rows):
    table = manager.objectTables.get(cls_name, {})
    done = {'created': 0, 'updated': 0}
    for r in rows:
        row = next((x for x in table.values() if getattr(x, 'name', '') == r['name']), None)
        if row is None:
            cls(manager=manager, **r)
            done['created'] += 1
        else:
            for k, v in r.items():
                setattr(row, k, v)
            done['updated'] += 1
    return done


def _write(manager, out):
    from mech.objects.mech_network.MechNetwork import MechNetwork
    from mech.objects.mech_network.MechNetworkElement import MechNetworkElement
    from mech.objects.mech_network.MechNetworkLevel import MechNetworkLevel
    from mech.objects.mech_network.MechNetworkNode import MechNetworkNode
    return {'MechNetwork': _upsert(manager, 'MechNetwork', MechNetwork, [out['network']]),
            'MechNetworkLevel': _upsert(manager, 'MechNetworkLevel', MechNetworkLevel, out['levels']),
            'MechNetworkNode': _upsert(manager, 'MechNetworkNode', MechNetworkNode, out['nodes']),
            'MechNetworkElement': _upsert(manager, 'MechNetworkElement', MechNetworkElement, out['elements'])}


# ----------------------------------------------------------------------------------------------------------------
# reading a network back (rows, or the dicts build_network returned)
def _get(x, k, d=None):
    return x.get(k, d) if isinstance(x, dict) else getattr(x, k, d)


def _load_network(manager, network, built=None):
    if built is not None:
        return built['network'], built['levels'], built['nodes'], built['elements']
    net = _named(manager, 'MechNetwork', network)
    if net is None:
        return None, None, None, None
    summ = json.loads(net.summary_json or '{}')
    keep = lambda cls, key: [r for r in _rows(manager, cls) if getattr(r, 'network_ref', '') == net.name and
                             (not summ.get(key) or r.name in summ[key])]
    return net, keep('MechNetworkLevel', 'levels'), keep('MechNetworkNode', 'nodes'), keep('MechNetworkElement',
                                                                                          'elements')


# ----------------------------------------------------------------------------------------------------------------
# state space
def _node_maps(nodes, elements, role, prm, rigid_all=False):
    """every node's velocity as a linear map of the independent coordinates (roots). Transformers propagate; a
    compliance with an undetermined k (or every compliance, rigid_all) is a rigid link; a known k starts a new
    coordinate at its far node."""
    names = [_get(n, 'name') for n in nodes]
    defined, rigid_notes = {}, []
    for e in elements:
        r, p = role(e), prm(e)
        if r == 'TF':
            defined[_get(e, 'node_b')] = [(a, float(gn)) for a, gn in p['terms']]
        elif r == 'C' and (rigid_all or float(p.get('k_n_m', -1)) <= 0):
            if _get(e, 'node_b') not in defined:
                defined[_get(e, 'node_b')] = [(_get(e, 'node_a'), 1.0)]
            if not rigid_all:
                rigid_notes.append('%s: stiffness undetermined, treated as rigid' % _get(e, 'label'))
    roots = [n for n in names if n not in defined]
    expr = {r: {r: 1.0} for r in roots}
    expr[GROUND] = {}
    for _ in range(len(names) + 1):
        for n, terms in defined.items():
            if n in expr or not all(a in expr for a, _g in terms):
                continue
            acc = {}
            for a, gn in terms:
                for q, v in expr[a].items():
                    acc[q] = acc.get(q, 0.0) + gn * v
            expr[n] = acc
    missing = [n for n in names if n not in expr]
    if missing:
        return {'error': 'network not resolvable (a loop of transformers?): %s' % missing}
    return {'roots': roots, 'expr': expr, 'rigid_notes': rigid_notes}


def state_space(manager, network='', built=None, write='yes', **_):
    """mech-network-state-space: derive the linear state-space model of a mechanical network."""
    import numpy as np
    net, levels, nodes, elements = _load_network(manager, network, built)
    if net is None:
        return {'ok': False, 'error': 'no MechNetwork %r' % network}
    kinds = {k.name: k for k in _rows(manager, 'MechNetworkElementKind')}
    role = lambda e: _get(kinds.get(_get(e, 'kind_ref')), 'bond_role', '')
    prm = lambda e: json.loads(_get(e, 'params_json') or '{}')
    names = [_get(n, 'name') for n in nodes]
    mp = _node_maps(nodes, elements, role, prm)
    if 'error' in mp:
        return {'ok': False, 'error': mp['error']}
    roots, expr, rigid_notes, gaps = mp['roots'], mp['expr'], mp['rigid_notes'], []
    nq = len(roots)
    vec = lambda n: np.array([expr[n].get(q, 0.0) for q in roots])
    M, K, Cm = np.zeros((nq, nq)), np.zeros((nq, nq)), np.zeros((nq, nq))
    inputs, disturb = [], np.zeros(nq)
    for e in elements:
        r, p, a, b = role(e), prm(e), _get(e, 'node_a'), _get(e, 'node_b')
        if r == 'I':
            val = float(p.get('m_kg', p.get('J_kg_m2', -1)))
            if val < 0:
                gaps.append('%s: value undetermined (left out of M)' % _get(e, 'label'))
                continue
            M += val * np.outer(vec(a), vec(a))
        elif r in ('C', 'R'):
            val = float(p.get('k_n_m', p.get('c_n_s_m', -1)))
            if val <= 0:
                if r == 'R':
                    gaps.append('%s: undetermined, 0 used (undamped)' % _get(e, 'label'))
                continue
            d = vec(a) - vec(b)
            (K if r == 'C' else Cm)[:] += val * np.outer(d, d)
        elif r == 'GY':
            inputs.append({'name': _get(e, 'label'), 'node': a, 'column': vec(a)})
        elif r == 'Se':
            node = next((n for n in nodes if _get(n, 'name') == a), None)
            axz = json.loads(_get(node, 'axis_json') or '[0,0,0]')[2] if node is not None else 0.0
            disturb += float(p.get('force_n', 0)) * axz * vec(a)
    if np.linalg.matrix_rank(M) < nq:
        return {'ok': False, 'error': 'mass matrix singular: a coordinate carries no inertia', 'roots': roots}
    Minv = np.linalg.inv(M)
    A = np.block([[np.zeros((nq, nq)), np.eye(nq)], [-Minv @ K, -Minv @ Cm]])
    G = np.array([i['column'] for i in inputs]).T if inputs else np.zeros((nq, 0))
    B = np.vstack([np.zeros((nq, G.shape[1])), Minv @ G])
    w2all, vecs = np.linalg.eig(Minv @ K)
    order = np.argsort(np.real(w2all))
    w2 = np.real(w2all)[order]
    vecs = np.real(vecs)[:, order]
    tol = 1e-9 * max(1.0, float(np.max(np.abs(w2))) if len(w2) else 1.0)
    modes_hz = [float(math.sqrt(v) / (2 * math.pi)) for v in w2 if v > tol]
    rigid = int(sum(1 for v in w2 if abs(v) <= tol))
    mode_shapes = [{'hz': float(math.sqrt(w2[i]) / (2 * math.pi)),
                    'shape': {roots[j]: float(vecs[j, i]) for j in range(nq)}}
                   for i in range(len(w2)) if w2[i] > tol]
    # per-root equivalent inertia, and the carriage's equivalent mass when a coordinate is a carriage
    res = {'ok': True, 'network': _get(net, 'name'), 'coordinates': roots, 'dof': nq,
           'state': ['q:' + r for r in roots] + ['dq:' + r for r in roots],
           'inputs': [i['name'] for i in inputs],
           'M': M.tolist(), 'K': K.tolist(), 'C': Cm.tolist(), 'A': A.tolist(), 'B': B.tolist(),
           'gravity_generalized_force': disturb.tolist(),
           'natural_frequencies_hz': modes_hz, 'rigid_body_modes': rigid, 'mode_shapes': mode_shapes,
           'node_maps': {n: expr[n] for n in names},
           'notes': rigid_notes + (['no compliance with a known stiffness: rigid body only, no resonance'] if not modes_hz
                                   else []),
           'gaps': gaps,
           'scope': 'linear, lossless transformers (efficiencies shown on the elements, not in A), small motion'}
    if str(write).lower() in ('yes', 'true', '1') and not isinstance(net, dict):
        s = json.loads(net.summary_json or '{}')
        s['state_space'] = {k: res[k] for k in ('dof', 'coordinates', 'natural_frequencies_hz', 'rigid_body_modes',
                                                 'inputs')}
        net.summary_json = json.dumps(s)
    return res


# ----------------------------------------------------------------------------------------------------------------
# drawing: one SVG per level, seen from above
_W, _H, _PAD = 960.0, 640.0, 70.0
_INK, _MUTED, _ACCENT, _WARN = '#1f2933', '#6b7785', '#1565c0', '#b26a00'


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _vec_angle(v):
    """(plan length, true length, z-angle deg, plan heading deg) of a 3-D vector."""
    plan = math.hypot(v[0], v[1])
    true = math.sqrt(plan * plan + v[2] * v[2])
    return plan, true, math.degrees(math.atan2(v[2], plan)) if true else 0.0, math.degrees(math.atan2(v[1], v[0]))


def _end_on(plan, true):
    return true > 0 and plan < MECH_SCHEMATIC_END_ON_FRACTION * true


def _sym(key, x, y, rot, label):
    """the symbol for an element kind, centred at (x, y), rotated to the element's plan heading (svg degrees)."""
    t = 'translate(%.1f %.1f) rotate(%.1f)' % (x, y, rot)
    s = {
        'motor': '<circle r="16" fill="#fff" stroke="%s" stroke-width="2"/><text y="5" text-anchor="middle" '
                 'font-size="15" font-weight="bold">M</text>' % _INK,
        'rotor': '<circle r="7" fill="%s"/>' % _INK,
        'reducer-planetary': '<circle r="15" fill="#fff" stroke="%s" stroke-width="2"/><circle r="4" fill="none" '
                             'stroke="%s"/>' % (_INK, _INK) + ''.join(
            '<circle cx="%.1f" cy="%.1f" r="4" fill="none" stroke="%s"/>' % (9 * math.cos(a), 9 * math.sin(a), _INK)
            for a in (0, 2.094, 4.189)),
        'reducer-cycloidal': '<circle r="15" fill="#fff" stroke="%s" stroke-width="2"/><path d="%s" fill="none" '
                             'stroke="%s"/>' % (_INK, 'M' + ' L'.join(
            '%.1f %.1f' % ((10 + 2 * math.cos(10 * a)) * math.cos(a), (10 + 2 * math.cos(10 * a)) * math.sin(a))
            for a in [i * math.pi / 40 for i in range(81)]), _INK),
        'reducer-strain-wave': '<circle r="15" fill="#fff" stroke="%s" stroke-width="2"/><ellipse rx="11" ry="7" '
                               'fill="none" stroke="%s"/>' % (_INK, _INK),
        'reducer-spur': '<circle cx="-7" r="8" fill="#fff" stroke="%s" stroke-width="2"/><circle cx="9" r="10" '
                        'fill="#fff" stroke="%s" stroke-width="2"/>' % (_INK, _INK),
        'reducer-worm': '<rect x="-14" y="-5" width="28" height="10" fill="#fff" stroke="%s" stroke-width="2"/>'
                        '<circle cy="-14" r="9" fill="#fff" stroke="%s" stroke-width="2"/>' % (_INK, _INK),
        'reducer-belt': '<circle cx="-9" r="6" fill="#fff" stroke="%s" stroke-width="2"/><circle cx="9" r="11" '
                        'fill="#fff" stroke="%s" stroke-width="2"/><path d="M-9 -6 L9 -11 M-9 6 L9 11" stroke="%s"/>'
                        % (_INK, _INK, _INK),
        'reducer-capstan': '<circle cx="-9" r="5" fill="#fff" stroke="%s" stroke-width="2"/><circle cx="9" r="12" '
                           'fill="#fff" stroke="%s" stroke-width="2"/><path d="M-9 -5 L9 -12 M-9 5 L9 12" stroke="%s" '
                           'stroke-dasharray="2 2"/>' % (_INK, _INK, _INK),
        'pulley-belt': '<circle r="11" fill="#fff" stroke="%s" stroke-width="2"/><path d="M0 -11 L26 -11 M0 11 L26 11" '
                       'stroke="%s" stroke-width="2"/>' % (_INK, _ACCENT),
        'screw-lead': '<rect x="-18" y="-6" width="36" height="12" fill="#fff" stroke="%s" stroke-width="2"/><path '
                      'd="M-14 6 L-10 -6 M-6 6 L-2 -6 M2 6 L6 -6 M10 6 L14 -6" stroke="%s"/>' % (_INK, _INK),
        'screw-ball': '<rect x="-18" y="-6" width="36" height="12" fill="#fff" stroke="%s" stroke-width="2"/><path '
                      'd="M-14 6 L-10 -6 M-6 6 L-2 -6 M2 6 L6 -6 M10 6 L14 -6" stroke="%s"/>' % (_INK, _INK)
                      + ''.join('<circle cx="%d" r="1.8" fill="%s"/>' % (c, _INK) for c in (-12, -4, 4, 12)),
        'coupler-corexy': '<rect x="-16" y="-16" width="32" height="32" fill="#fff" stroke="%s" stroke-width="2"/>'
                          '<path d="M-16 -16 L16 16 M16 -16 L-16 16" stroke="%s"/>' % (_ACCENT, _ACCENT),
        'spring': '<path d="M-20 0 L-14 0 L-11 -7 L-5 7 L1 -7 L7 7 L11 0 L20 0" fill="none" stroke="%s" '
                  'stroke-width="2"/>' % _INK,
        'damper': '<path d="M-14 0 L-4 0 M-4 -7 L-4 7 M-8 -8 L8 -8 L8 8 L-8 8 M8 0 L14 0" fill="none" stroke="%s" '
                  'stroke-width="2"/>' % _INK,
        'mass': '<rect x="-20" y="-13" width="40" height="26" fill="#eef3f8" stroke="%s" stroke-width="2"/><text '
                'y="5" text-anchor="middle" font-size="13">m</text>' % _INK,
        'guide': '<path d="M-34 -18 L34 -18 M-34 18 L34 18" stroke="%s" stroke-width="3"/>' % _MUTED + ''.join(
            '<circle cx="%d" cy="%d" r="3" fill="none" stroke="%s"/>' % (cx, cy, _MUTED) for cx in (-12, 12)
            for cy in (-14, 14)),
        'gravity': '<circle r="10" fill="#fff" stroke="%s" stroke-width="2"/><path d="M-6 -6 L6 6 M6 -6 L-6 6" '
                   'stroke="%s" stroke-width="2"/><text x="13" y="-8" font-size="11" fill="%s">g</text>' % (
                       _WARN, _WARN, _WARN),
    }.get(key, '<rect x="-10" y="-10" width="20" height="20" fill="#fff" stroke="%s"/>' % _INK)
    lab = '<text x="%.1f" y="%.1f" font-size="11" fill="%s" text-anchor="middle">%s</text>' % (
        x, y + 30, _MUTED, _esc(label)) if label else ''
    return '<g transform="%s">%s</g>%s' % (t, s, lab)


def _end_on_mark(x, y, up, text, color=_ACCENT):
    """`text` is already SVG-safe (callers escape labels; the angle entities stay entities)."""
    inner = '<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (x, y, color) if up else \
        '<path d="M%.1f %.1f L%.1f %.1f M%.1f %.1f L%.1f %.1f" stroke="%s" stroke-width="2"/>' % (
            x - 5, y - 5, x + 5, y + 5, x + 5, y - 5, x - 5, y + 5, color)
    return ('<circle cx="%.1f" cy="%.1f" r="9" fill="#fff" stroke="%s" stroke-width="2"/>%s<text x="%.1f" y="%.1f" '
            'font-size="11" fill="%s">%s</text>' % (x, y, color, inner, x + 12, y - 10, color, text))


_BASIS_RANK = ['cited', 'measured', 'derived', 'stated', 'knob', 'estimate', 'undetermined']
_BASIS_COLOR = {'cited': '#2e7d32', 'measured': '#00897b', 'derived': '#1565c0', 'stated': '#546e7a',
                'knob': '#ef6c00', 'estimate': '#6a1b9a', 'undetermined': '#c62828'}


def _fmt(v, unit):
    return ('%.3g %s' % (v, unit)) if v is not None else '? %s' % unit


def _motor_t0(manager, motor_ref):
    from mech.custom.mech_drivetrain import _curve
    m = _named(manager, 'MotorCatalogEntry', motor_ref)
    c = _curve(m) if m is not None else []
    return (c[0][1], c[0][0]) if c else (None, None)


def _behaviours(manager, net, nodes, elements, kinds):
    """per view kind: element notes / colours / weights, node notes, mode arrows and header lines."""
    role = lambda e: _get(kinds.get(_get(e, 'kind_ref')), 'bond_role', '')
    prm = lambda e: json.loads(_get(e, 'params_json') or '{}')
    lab = lambda e: _get(e, 'label')
    dom = {_get(n, 'name'): _get(n, 'domain') for n in nodes}
    motors = [e for e in elements if role(e) == 'GY']
    motor_roots = [_get(e, 'node_a') for e in motors]
    rig = _node_maps(nodes, elements, role, prm, rigid_all=True)
    expr = rig.get('expr', {})
    out = {k: {'el_note': {}, 'el_color': {}, 'el_weight': {}, 'node_note': {}, 'node_amp': {}, 'header': []}
           for k, _d, _t in MECH_SCHEMATIC_VIEW_KINDS}
    # motion: displacement per motor revolution (all motors turning one rev each, compliances rigid)
    mo = out['motion']
    for n in expr:
        if n == GROUND or n not in dom:
            continue
        g = sum(abs(expr[n].get(r, 0.0)) for r in motor_roots)
        if dom[n] == 'mech-translational':
            mo['node_note'][n] = '%.4g mm per motor rev' % (g * 2 * math.pi * 1000)
        else:
            mo['node_note'][n] = '%.4g rev per motor rev' % g
    for e in elements:
        if role(e) == 'TF':
            p = prm(e)
            gains = ', '.join('%.4g' % float(gn) for _a, gn in p['terms'])
            mo['el_note'][_get(e, 'name')] = ('ratio %g:1' % p['ratio']) if 'ratio' in p else \
                ('%g mm/rev' % p['travel_per_rev_mm'] if 'travel_per_rev_mm' in p else 'gains ' + gains)
            mo['el_color'][_get(e, 'name')] = _ACCENT
    mo['header'].append('compliances taken as rigid; %d motor(s): every number is for one revolution of each' %
                        len(motors))
    # force flow: effort carried at the motors' lowest-speed pull-out torque
    ff = out['force-flow']
    effort, notes = {}, []
    for e in motors:
        t0, n0 = _motor_t0(manager, prm(e).get('motor_ref', ''))
        effort[_get(e, 'node_a')] = t0
        notes.append('%s: %s at %s rev/s (lowest point of its pull-out curve)' % (
            prm(e).get('motor_ref', ''), _fmt(t0, 'N m'), n0))
    feeds = {}
    for e in elements:
        if role(e) in ('TF', 'C') and _get(e, 'node_b') != GROUND:
            feeds.setdefault(_get(e, 'node_b'), []).append(e)
    for _ in range(len(elements) + 1):
        for b, es in feeds.items():
            if b in effort:
                continue
            srcs = []
            for e in es:
                srcs += [a for a, _g in prm(e)['terms']] if role(e) == 'TF' else [_get(e, 'node_a')]
            if not all(effort.get(a) is not None for a in srcs):
                continue
            tot = 0.0
            for e in es:
                p = prm(e)
                if role(e) == 'TF':
                    eta = float(p.get('efficiency', 1.0))
                    eta = eta if eta > 0 else 1.0
                    nterm = len(p['terms'])
                    tot += sum(eta * effort[a] / (abs(float(g)) * nterm) for a, g in p['terms'])
                else:
                    tot += effort[_get(e, 'node_a')]
            effort[b] = tot
    emax = {}
    for n, v in effort.items():
        if v:
            emax[dom.get(n)] = max(emax.get(dom.get(n), 0), v)
    for n, v in effort.items():
        if n in dom:
            ff['node_note'][n] = 'carries ' + (_fmt(v, 'N m') if dom[n] == 'mech-rotary' else _fmt(v, 'N'))
    for e in elements:
        b = _get(e, 'node_b') if _get(e, 'node_b') != GROUND else _get(e, 'node_a')
        v = effort.get(b)
        if v and emax.get(dom.get(b)):
            ff['el_weight'][_get(e, 'name')] = 1.5 + 6.0 * v / emax[dom[b]]
            ff['el_color'][_get(e, 'name')] = '#8e24aa'
        if role(e) == 'TF' and v:
            ff['el_note'][_get(e, 'name')] = 'eta %.2f' % float(prm(e).get('efficiency', 1.0))
    ff['header'] += notes + ['pull-out effort, before the 0.5 stepper margin (see the drivetrain check)']
    # inertia: every I reflected to its motor shaft
    iv = out['inertia']
    refl = {}
    for e in elements:
        if role(e) != 'I':
            continue
        p = prm(e)
        val = float(p.get('m_kg', p.get('J_kg_m2', -1)))
        node = _get(e, 'node_a')
        coeffs = [expr.get(node, {}).get(r, 0.0) for r in motor_roots]
        g = next((c for c in coeffs if c), 0.0)
        refl[_get(e, 'name')] = val * g * g if val >= 0 else None
    tot = sum(v for v in refl.values() if v)
    for e in elements:
        v = refl.get(_get(e, 'name'), 'x')
        if v == 'x':
            continue
        if v is None:
            iv['el_note'][_get(e, 'name')] = 'undetermined'
            iv['el_color'][_get(e, 'name')] = _BASIS_COLOR['undetermined']
            continue
        share = v / tot if tot else 0
        iv['el_note'][_get(e, 'name')] = '%.3g kg m2 at the motor = %.0f %%' % (v, 100 * share)
        iv['el_weight'][_get(e, 'name')] = 1.5 + 8 * share
        iv['el_color'][_get(e, 'name')] = '#00838f'
    iv['header'].append('total seen by the motor shaft(s): %.3g kg m2 (each mass x (its speed per motor rad)^2)' % tot)
    # modes
    md = out['modes']
    ss = state_space(manager, '', {'network': net, 'levels': [], 'nodes': nodes, 'elements': elements}, 'no') \
        if isinstance(net, dict) else state_space(manager, _get(net, 'name'), None, 'no')
    for e in elements:
        if role(e) == 'C':
            k = float(prm(e).get('k_n_m', -1))
            md['el_note'][_get(e, 'name')] = ('k %.3g N/m' % k) if k > 0 else 'k undetermined: rigid'
            md['el_color'][_get(e, 'name')] = '#2e7d32' if k > 0 else _BASIS_COLOR['undetermined']
            md['el_weight'][_get(e, 'name')] = 3.5
    if ss.get('ok') and ss.get('mode_shapes'):
        md['header'].append('natural frequencies: ' + ', '.join('%.0f Hz' % f for f in ss['natural_frequencies_hz'])
                            + '; %d rigid-body mode(s); arrows: the lowest mode' % ss['rigid_body_modes'])
        shape = ss['mode_shapes'][0]['shape']
        amp = {}
        for r, phi in shape.items():
            lin = 1000.0 if dom.get(r) == 'mech-translational' else max(
                [abs(expr[n].get(r, 0.0)) * 1000.0 for n in expr if dom.get(n) == 'mech-translational'] or [0.0])
            amp[r] = phi * lin
        big = max(abs(v) for v in amp.values()) or 1.0
        for r, v in amp.items():
            md['node_amp'][r] = v / big
            md['node_note'][r] = 'mode %.0f Hz: %+.2f' % (ss['mode_shapes'][0]['hz'], v / big)
    else:
        md['header'].append('no resonance: no compliance with a known stiffness (%s)' % (
            '; '.join(ss.get('notes', [])) or ss.get('error', '')))
    # losses and loads
    ll = out['losses-loads']
    chain = 1.0
    for e in elements:
        r, p = role(e), prm(e)
        nm = _get(e, 'name')
        if r == 'TF' and 'efficiency' in p:
            eta = float(p['efficiency'])
            ll['el_note'][nm] = 'eta %s' % ('%.2f' % eta if eta > 0 else '?')
            ll['el_color'][nm] = '#ef6c00'
            if 0 < eta < 1:
                chain *= eta
        elif r == 'R':
            c = float(p.get('c_n_s_m', -1))
            ll['el_note'][nm] = ('c %.3g N s/m' % c) if c > 0 else 'friction undetermined (0 used)'
            ll['el_color'][nm] = _BASIS_COLOR['undetermined'] if c <= 0 else '#ef6c00'
        elif r == 'Se':
            ll['el_note'][nm] = '%.3g N along z' % float(p.get('force_n', 0))
            ll['el_color'][nm] = _WARN
        elif kinds.get(_get(e, 'kind_ref')) is not None and _get(kinds[_get(e, 'kind_ref')], 'symbol_key') == 'mass':
            ll['el_note'][nm] = '%.3g kg moved' % float(p.get('m_kg', -1))
    ll['header'].append('efficiency product along one motor\'s chain: %.3f (power out / in at the load)' % chain)
    # basis
    bv = out['basis']
    for e in elements:
        b = json.loads(_get(e, 'basis_json') or '{}')
        ranks = [_BASIS_RANK.index(v.get('basis')) for v in b.values()
                 if isinstance(v, dict) and v.get('basis') in _BASIS_RANK]
        if ranks:
            worst = _BASIS_RANK[max(ranks)]
            bv['el_color'][_get(e, 'name')] = _BASIS_COLOR[worst]
            bv['el_note'][_get(e, 'name')] = worst
            bv['el_weight'][_get(e, 'name')] = 3.5
    bv['header'].append('colour = the weakest basis among the element\'s values: ' + ', '.join(
        '%s' % k for k in _BASIS_RANK))
    return out


def render_views(manager, network='', built=None, write='yes', view='', **_):
    """mech-network-render: per reference level x behaviour view kind, one SVG seen from above. Every element is a
    group classed by its part groups (p-<group>) and element kind (k-<kind>); the SVG's own style dims every other
    element when the panel's data-focus names one of them (the page's part filter)."""
    net, levels, nodes, elements = _load_network(manager, network, built)
    if net is None:
        return {'ok': False, 'error': 'no MechNetwork %r' % network}
    kinds = {k.name: k for k in _rows(manager, 'MechNetworkElementKind')}
    beh = _behaviours(manager, net, nodes, elements, kinds)
    vkinds = [(k, d, t) for k, d, t in MECH_SCHEMATIC_VIEW_KINDS if not view or view in (k, 'mech-view-kind:' + k)]
    pos = {_get(n, 'name'): json.loads(_get(n, 'position_json')) for n in nodes}
    axis = {_get(n, 'name'): json.loads(_get(n, 'axis_json')) for n in nodes}
    label = {_get(n, 'name'): _get(n, 'label') for n in nodes}
    dom = {_get(n, 'name'): _get(n, 'domain') for n in nodes}
    lv = sorted(levels, key=lambda l: _get(l, 'order'))

    def level_of(n):
        if n not in pos:
            return None
        z = pos[n][2]
        for l in lv:
            if _get(l, 'z_min_mm') <= z < _get(l, 'z_max_mm'):
                return _get(l, 'name')
        return _get(lv[-1], 'name') if z >= _get(lv[-1], 'z_max_mm') else _get(lv[0], 'name')

    xs = [p[0] for p in pos.values()] or [0]
    ys = [p[1] for p in pos.values()] or [0]
    sc = min((_W - 2 * _PAD) / max(max(xs) - min(xs), 1.0), (_H - 2 * _PAD - 150) / max(max(ys) - min(ys), 1.0), 2.5)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    P = lambda p: (_W / 2 + (p[0] - cx) * sc, (_H - 150) / 2 + 40 - (p[1] - cy) * sc)
    classes, focus_keys = {}, set()
    for e in elements:
        k = kinds.get(_get(e, 'kind_ref'))
        groups = json.loads(_get(k, 'part_groups_json', '[]') or '[]')
        kk = _get(e, 'kind_ref', '').split(':')[-1]
        classes[_get(e, 'name')] = ' '.join(['mel', 'k-' + kk] + ['p-' + g for g in groups])
        focus_keys.update(['k-' + kk] + ['p-' + g for g in groups])
    # the page's part pick is a MechNetworkPartGroup name (mech-part:<g>) or a MechNetworkElementKind name
    # (mech-el:<k>); 'mech-part:all' has no rule (nothing dimmed)
    style = '<style>.mel{transition:opacity .15s}%s</style>' % ''.join(
        '[data-focus="%s"] .mel:not(.%s){opacity:.12}' % (
            ('mech-part:' if f.startswith('p-') else 'mech-el:') + f[2:], f) for f in sorted(focus_keys))
    views = []
    for vk, vdisp, vdesc in vkinds:
        ann = beh[vk]
        for l in lv:
            lname = _get(l, 'name')
            body, used = [], set()
            here = {n for n in pos if level_of(n) == lname}
            offsets = {}

            def grp(e, inner):
                return '<g class="%s">%s</g>' % (classes[_get(e, 'name')], inner)

            def note(e, x, y):
                t = ann['el_note'].get(_get(e, 'name'))
                c = ann['el_color'].get(_get(e, 'name'), _WARN)
                return '<text x="%.1f" y="%.1f" font-size="11" font-weight="bold" fill="%s">%s</text>' % (
                    x, y, c, _esc(t)) if t else ''

            def stroke(e, default=_INK, w=2.0):
                return ann['el_color'].get(_get(e, 'name'), default), ann['el_weight'].get(_get(e, 'name'), w)

            for e in elements:
                k = kinds.get(_get(e, 'kind_ref'))
                sym = _get(k, 'symbol_key', '')
                a, b = _get(e, 'node_a'), _get(e, 'node_b')
                col, wid = stroke(e)
                if b == GROUND or b not in pos:
                    if a not in here:
                        continue
                    i = offsets.get(a, 0)
                    offsets[a] = i + 1
                    pa = P(pos[a])
                    if sym == 'guide':
                        pl, tr, el, hd = _vec_angle(axis[a])
                        g = _sym('guide', pa[0], pa[1], -hd, '') if not _end_on(pl, tr) else \
                            '<circle cx="%.1f" cy="%.1f" r="22" fill="none" stroke="%s" stroke-width="3" ' \
                            'stroke-dasharray="4 3"/>' % (pa[0], pa[1], _MUTED)
                        body.insert(0, grp(e, g + note(e, pa[0] - 30, pa[1] + 34)))
                        used.add('guide')
                        continue
                    ang = -35 - 40 * i
                    qx, qy = pa[0] + 75 * math.cos(math.radians(ang + 180)), pa[1] + 75 * math.sin(math.radians(ang + 180))
                    body.append(grp(e, '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.1f" '
                                       'stroke-dasharray="3 3"/>' % (pa[0], pa[1], qx, qy, col if col != _INK else _MUTED,
                                                                     wid * 0.6) +
                                    _sym(sym, qx, qy, 0, _get(e, 'label')) + note(e, qx - 20, qy - 20)))
                    used.add(sym)
                    continue
                la, lb = level_of(a), level_of(b)
                if lname not in (la, lb):
                    continue
                pa, pb = P(pos[a]), P(pos[b])
                v = [pos[b][i] - pos[a][i] for i in range(3)]
                plan, true, el, hd = _vec_angle(v)
                if la != lb:
                    mine, other = (a, b) if la == lname else (b, a)
                    pm = P(pos[mine])
                    other_l = next(_get(x, 'label') for x in lv if _get(x, 'name') == (lb if mine == a else la))
                    dirn = 1 if mine == a else -1
                    ux, uy = pb[0] - pa[0], pb[1] - pa[1]
                    n_ = math.hypot(ux, uy)
                    ux, uy = (ux / n_, uy / n_) if n_ > 1 else (0.0, -1.0 * dirn)
                    ex, ey = pm[0] + dirn * ux * 75, pm[1] + dirn * uy * 75
                    inner = ('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.1f"/>' % (
                        pm[0], pm[1], ex, ey, col, wid))
                    inner += _sym(sym, (pm[0] + ex) / 2, (pm[1] + ey) / 2,
                                  math.degrees(math.atan2(ey - pm[1], ex - pm[0])), _get(e, 'label'))
                    inner += ('<polygon points="%s" fill="#fff8e1" stroke="%s" stroke-width="1.5"/><text x="%.1f" '
                              'y="%.1f" font-size="10" fill="%s">%s %s</text>' % (
                                  ' '.join('%.1f,%.1f' % (ex + px, ey + py) for px, py in
                                           ((-9, -8), (5, -8), (12, 0), (5, 8), (-9, 8))), _WARN, ex + 15, ey + 4,
                                  _WARN, '&#8594;' if dirn == 1 else '&#8592;',
                                  _esc(other_l.split(' ')[0] + ': ' + label[other])))
                    inner += ('<text x="%.1f" y="%.1f" font-size="10" fill="%s">&#8736;z %+.0f&#176; &#183; true '
                              '%.0f mm</text>' % (ex + 15, ey + 17, _WARN, el * (1 if mine == a else -1), true))
                    inner += note(e, (pm[0] + ex) / 2 + 18, (pm[1] + ey) / 2 - 14)
                    body.append(grp(e, inner))
                    used.update([sym, 'off-level'])
                    continue
                used.add(sym)
                if _end_on(plan, true):
                    body.append(grp(e, _end_on_mark(pa[0], pa[1], v[2] > 0, '%s: &#8736;z %+.0f&#176; &#183; true '
                                                    '%.0f mm' % (_esc(_get(e, 'label')), el, true), col) +
                                    _sym(sym, pa[0] + 30, pa[1] + 26, 0, '') + note(e, pa[0] + 50, pa[1] + 30)))
                    used.add('end-on')
                    continue
                dashed = abs(el) >= MECH_SCHEMATIC_ANGLE_LABEL_MIN_DEG
                mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
                inner = '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.1f"%s/>' % (
                    pa[0], pa[1], pb[0], pb[1], col, wid, ' stroke-dasharray="7 4"' if dashed else '')
                inner += _sym(sym, mx, my, -hd, _get(e, 'label'))
                if dashed:
                    inner += ('<text x="%.1f" y="%.1f" font-size="10" fill="%s">&#8736;z %+.0f&#176; &#183; true '
                              '%.0f (plan %.0f) mm</text>' % (mx + 18, my - 16, _WARN, el, true, plan))
                    used.add('foreshortened')
                inner += note(e, mx + 18, my - 30 if dashed else my - 16)
                body.append(grp(e, inner))
            for n in sorted(here):
                p = P(pos[n])
                plan, true, el, hd = _vec_angle(axis[n])
                body.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (p[0], p[1], _ACCENT))
                body.append('<text x="%.1f" y="%.1f" font-size="11" fill="%s">%s</text>' % (
                    p[0] + 8, p[1] + 16, _INK, _esc(label[n])))
                if ann['node_note'].get(n):
                    body.append('<text x="%.1f" y="%.1f" font-size="11" font-weight="bold" fill="#8e24aa">%s</text>'
                                % (p[0] + 8, p[1] + 30, _esc(ann['node_note'][n])))
                word = 'turns about' if dom[n] == 'mech-rotary' else 'moves along'
                amp = ann['node_amp'].get(n)
                if true and _end_on(plan, true):
                    body.append(_end_on_mark(p[0] - 26, p[1] - 22, axis[n][2] > 0, '%s &#8736;z %+.0f&#176;' % (
                        word, el)))
                    used.add('end-on')
                elif true:
                    L = 38 if amp is None else 12 + 60 * abs(amp)
                    sgn = 1 if amp is None or amp >= 0 else -1
                    ex = p[0] + sgn * L * math.cos(math.radians(-hd))
                    ey = p[1] + sgn * L * math.sin(math.radians(-hd))
                    body.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.1f" '
                                'marker-end="url(#arr)"%s/>' % (p[0], p[1], ex, ey, _ACCENT if amp is None else '#2e7d32',
                                                                2.5 if amp is None else 4,
                                                                ' stroke-dasharray="5 3"' if abs(el) >= 1 else ''))
                    if abs(el) >= MECH_SCHEMATIC_ANGLE_LABEL_MIN_DEG:
                        body.append('<text x="%.1f" y="%.1f" font-size="10" fill="%s">%s &#8736;z %+.0f&#176;</text>'
                                    % (ex + 4, ey - 4, _WARN, word, el))
            if vk == 'basis':
                used.add('basis-colours')
            legend = _legend(used)
            hdr = ann['header'][:3]
            head = ('<text x="20" y="24" font-size="16" font-weight="bold" fill="%s">%s &#8212; %s view</text>'
                    '<text x="20" y="42" font-size="12" fill="%s">%s &#183; z %.0f to %.0f mm &#183; seen from above '
                    '(+z toward you) &#183; %.2f px/mm</text><text x="20" y="58" font-size="11" fill="%s">%s</text>'
                    % (_INK, _esc(_get(net, 'display_name') or _get(net, 'name')), _esc(vdisp), _MUTED,
                       _esc(_get(l, 'label')), _get(l, 'z_min_mm'), _get(l, 'z_max_mm'), sc, _MUTED, _esc(vdesc)))
            head += ''.join('<text x="20" y="%d" font-size="11" font-weight="bold" fill="#8e24aa">%s</text>' % (
                74 + 14 * i, _esc(h)) for i, h in enumerate(hdr))
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
                   'font-family="sans-serif">%s<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" '
                   'markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" '
                   'fill="%s"/></marker></defs><rect width="100%%" height="100%%" fill="#fff"/>%s%s%s</svg>' % (
                       _W, _H, _W, _H, style, _ACCENT, head, ''.join(body), legend))
            short = _get(net, 'name').split(':', 1)[-1]
            lkey = lname.split('/l:')[-1]
            views.append(dict(name='mech-schematic:%s:%s:%s' % (short, lkey, vk), network_ref=_get(net, 'name'),
                              level_ref=lname, view_kind='mech-view-kind:' + vk,
                              pick_key='%s|mech-view-kind:%s' % (_get(net, 'name'), vk),
                              label='%s - %s - %s' % (short, _get(l, 'label').split(' (')[0], vdisp),
                              svg_text=svg, legend_json=json.dumps(sorted(used)), is_prior=False,
                              provenance_id=PROV))
    out = {'ok': True, 'network': _get(net, 'name'),
           'views': [{k: v for k, v in x.items() if k != 'svg_text'} for x in views],
           'svgs': {x['name']: x['svg_text'] for x in views}}
    if str(write).lower() in ('yes', 'true', '1') and built is None:
        from mech.objects.mech_network.MechSchematicView import MechSchematicView
        out['written'] = _upsert(manager, 'MechSchematicView', MechSchematicView, views)
        out.pop('svgs')
    return out


_LEGEND_TEXT = {
    'motor': 'M  electric motor (GY: electrical to rotary)', 'rotor': 'filled dot  rotor inertia (I)',
    'reducer-planetary': 'planet circles  planetary reducer (TF)', 'reducer-cycloidal': 'lobed disc  cycloidal reducer (TF)',
    'reducer-strain-wave': 'ellipse  strain-wave reducer (TF)', 'reducer-spur': 'two gears  spur train (TF)',
    'reducer-worm': 'bar + wheel  worm (TF)', 'reducer-belt': 'two pulleys  belt reduction (TF)',
    'reducer-capstan': 'drums + cable  capstan (TF)', 'pulley-belt': 'pulley + belt  belt drive, rotary to linear (TF)',
    'screw-lead': 'threaded bar  lead screw (TF)', 'screw-ball': 'threaded bar + balls  ball screw (TF)',
    'coupler-corexy': 'crossed box  CoreXY coupler: x=(a+b)/2, y=(a-b)/2 (TF)', 'spring': 'zigzag  compliance (C)',
    'damper': 'dashpot  friction / damping (R)', 'mass': 'm box  moving mass (I)', 'guide': 'twin rails  linear guide',
    'gravity': 'cross in circle, g  gravity, pointing away from you (Se)',
    'off-level': 'pentagon  connects to another level (its z-angle and true length beside it)',
    'end-on': 'dot in circle = points up at you (+z), cross in circle = points away (-z), seen end-on',
    'foreshortened': 'dashed  out of plane: drawn shortened; z-angle and true length labelled',
    'basis-colours': 'colour: green cited, teal measured, blue derived, grey stated, orange knob, purple estimate, '
                     'red undetermined',
}


def _legend(used):
    keys = [k for k in _LEGEND_TEXT if k in used]
    y0 = _H - 14 * ((len(keys) + 1) // 2) - 18
    out = ['<line x1="20" y1="%.0f" x2="%.0f" y2="%.0f" stroke="#d0d7de"/>' % (y0 - 12, _W - 20, y0 - 12)]
    for i, k in enumerate(keys):
        out.append('<text x="%.0f" y="%.0f" font-size="10.5" fill="%s">%s</text>' % (
            20 + (i % 2) * (_W / 2), y0 + 14 * (i // 2), _MUTED, _esc(_LEGEND_TEXT[k])))
    return ''.join(out)


# ----------------------------------------------------------------------------------------------------------------
def network_from_drivetrain(manager, drivetrain='', write='yes', **_):
    """mech-network-from-drivetrain: build the network, derive its state space, draw its levels (one call)."""
    b = build_network(manager, drivetrain, write)
    if not b.get('ok'):
        return b
    live = str(write).lower() in ('yes', 'true', '1')
    ss = state_space(manager, b['network']['name'], None if live else b, write)
    rv = render_views(manager, b['network']['name'], None if live else b, write)
    return {'ok': True, 'network': b['network']['name'], 'gaps': b['gaps'], 'state_space': ss,
            'views': rv.get('views'), 'svgs': rv.get('svgs'), 'written': b.get('written')}


def all_networks(manager, write='yes', **_):
    """mech-network-all: a network (+ state space + views) for every MechAxisDriveTrain."""
    out = []
    for r in _rows(manager, 'MechAxisDriveTrain'):
        res = network_from_drivetrain(manager, r.name, write)
        ss = res.get('state_space') or {}
        out.append({'drivetrain': r.name, 'network': res.get('network'), 'ok': res.get('ok'),
                    'error': res.get('error', ss.get('error')), 'dof': ss.get('dof'),
                    'natural_frequencies_hz': ss.get('natural_frequencies_hz'),
                    'rigid_body_modes': ss.get('rigid_body_modes'),
                    'views': [v['name'] for v in res.get('views') or []]})
    return {'ok': True, 'networks': out}
