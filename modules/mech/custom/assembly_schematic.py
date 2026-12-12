"""
@module mech.custom.assembly_schematic

arc msc, slices msc-1 + msc-2 (MECH_ASSEMBLY_SCHEMATICS_PLAN, Dustin 2026-12-09): the ASSEMBLY SCHEMATIC of a composition
tree and its componentization. One AnalysisCall entry point each (`fn(manager, **params) -> dict`), seeded in
mech_assembly_schematic_seed and run through /executeSolutionStepped:

  build(manager, node, write='yes')   one root CompositionNode -> AssemblySchematic + one AssemblySchematicComponent per
                                      node + its ports (every feature of every member instance: joined / fastener / free)
                                      + its checks + the structure drawing (AssemblySchematicView)
  build_all(manager, write='yes')     every root CompositionNode

Nothing is re-implemented: the checks are the existing engines' answers, one row per decision -
  interface-realised   each InterfaceDefinition of the node has a valid MechJoint (MechJoint.valid / invalid_reason)
  retention-basis      a fastened joint states how its clamp was worked out (MechJoint.preload_json 'basis')
  fit                  mech.custom.fit_checks.check_assembly (error -> refuse, warning -> warn)
  dof                  mech.custom.dof_solver.solve_dof (under / over constrained bodies, invalid joints)
  assembly-step        a RoutingOperation consumes or fuses the interface (else: needed - no step makes this join yet)
A node with no MechAssembly is drawn from its members and interfaces; the checks that need the assembly say undetermined.
The composition rows hold no nesting yet (members are components), so every node is its own root today; `parent_ref`
is filled when a member is itself a node (kind 'node').
"""
import hashlib
import json

from mech.objects.assembly_schematic._shared import PROV

_STATE_COLOUR = {'solved': '#2e7d32', 'unsolved': '#b26a00', 'blocked': '#c62828', 'stale': '#6d6d6d'}
_BAD = ('refuse',)
_OPEN = ('needed', 'undetermined')


def _rows(manager, cls):
    return list((getattr(manager, 'objectTables', {}) or {}).get(cls, {}).values())


def _g(row, key, default=''):
    v = getattr(row, key, default)
    return default if v is None else v


def _named(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _j(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _upsert(manager, cls_name, cls, rows):
    table = (getattr(manager, 'objectTables', {}) or {}).get(cls_name, {})
    done = {'created': 0, 'updated': 0}
    by_name = {_g(x, 'name'): x for x in table.values()}
    for r in rows:
        row = by_name.get(r['name'])
        if row is None:
            cls(manager=manager, **r)
            done['created'] += 1
        else:
            for k, v in r.items():
                if getattr(row, k, None) != v:
                    setattr(row, k, v)
            done['updated'] += 1
    return done


# ---------------------------------------------------------------------------------------------------------- inputs
def _inputs(manager, node):
    asm = next((a for a in _rows(manager, 'MechAssembly') if _g(a, 'node_ref') == _g(node, 'name')), None)
    a_name = _g(asm, 'name') if asm is not None else ''
    instances = [p for p in _rows(manager, 'MechPartInstance') if a_name and _g(p, 'assembly_ref') == a_name]
    joints = [j for j in _rows(manager, 'MechJoint') if a_name and _g(j, 'assembly_ref') == a_name]
    interfaces = [i for i in _rows(manager, 'InterfaceDefinition') if _g(i, 'node_ref') == _g(node, 'name')]
    variants = {_g(p, 'variant_ref') for p in instances}
    features = [f for f in _rows(manager, 'MechFeature') if _g(f, 'variant_ref') in variants]
    ops = _rows(manager, 'RoutingOperation')
    return asm, instances, joints, interfaces, features, ops


def _hash(node, asm, instances, joints, interfaces, features):
    def pick(rows, keys):
        return sorted(([str(_g(r, k)) for k in keys] for r in rows))
    blob = json.dumps([_g(node, 'members_json'), _g(asm, 'name') if asm is not None else '',
                       pick(instances, ('name', 'variant_ref', 'quantity')),
                       pick(joints, ('name', 'kind', 'feature_a', 'feature_b', 'fastener_refs_json', 'valid',
                                     'preload_json')),
                       pick(interfaces, ('name', 'member_a', 'member_b', 'retention_scheme')),
                       pick(features, ('name', 'kind', 'key', 'role'))])
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------------------------------------- checks
def _checks(manager, comp, schem, asm, joints, interfaces, ops):
    out = []

    def add(rule, subject, status, detail, cite=''):
        out.append({'name': 'asm-chk:%s:%s:%s' % (comp, rule, subject), 'component_ref': comp, 'schematic_ref': schem,
                    'rule': rule,
                    'subject': subject, 'status': status, 'detail': detail, 'cite': cite, 'order': len(out),
                    'is_prior': True, 'provenance_id': PROV})

    by_iface = {_g(j, 'interface_ref'): j for j in joints}
    for i in interfaces:
        j = by_iface.get(_g(i, 'name'))
        if asm is None:
            add('interface-realised', _g(i, 'name'), 'undetermined', 'No MechAssembly realises this node, so no joint '
                'can be checked.')
        elif j is None:
            add('interface-realised', _g(i, 'name'), 'needed', 'No MechJoint realises this interface.')
        elif not _g(j, 'valid', True):
            add('interface-realised', _g(i, 'name'), 'refuse', _g(j, 'invalid_reason') or 'The joint is marked invalid.')
        else:
            add('interface-realised', _g(i, 'name'), 'ok', 'Realised by joint %s (%s).' % (_g(j, 'name'), _g(j, 'kind')))
    for j in joints:
        fasteners = _j(_g(j, 'fastener_refs_json'), [])
        if not fasteners:
            continue
        basis = _j(_g(j, 'preload_json'), {}).get('basis', '')
        if basis:
            add('retention-basis', _g(j, 'name'), 'ok', 'Clamp basis: %s' % basis, cite=basis)
        else:
            add('retention-basis', _g(j, 'name'), 'undetermined', 'Fastened by %s but no preload basis is stated.'
                % ', '.join(fasteners))
    consumed = set()
    for op in ops:
        consumed.update(_j(_g(op, 'consumes_interface_refs_json'), []))
        consumed.update(_j(_g(op, 'fused_interface_refs_json'), []))
    for i in interfaces:
        if _g(i, 'name') in consumed:
            add('assembly-step', _g(i, 'name'), 'ok', 'A routing operation makes this join.')
        else:
            add('assembly-step', _g(i, 'name'), 'needed', 'No assembly step makes this join yet (no RoutingOperation '
                'consumes or fuses it).')
    if asm is None:
        add('fit', 'assembly', 'undetermined', 'No MechAssembly: the fit checks need placed instances.')
        add('dof', 'assembly', 'undetermined', 'No MechAssembly: the DOF count needs placed instances.')
        return out
    try:
        from mech.custom.fit_checks import check_assembly
        conflicts = check_assembly(asm, manager)
    except Exception as exc:                               # noqa: BLE001 - reported, never swallowed
        conflicts = None
        add('fit', 'assembly', 'undetermined', 'The fit checks could not run: %s' % exc)
    if conflicts is not None:
        if not conflicts:
            add('fit', 'assembly', 'ok', 'Every fit check passes.')
        for c in conflicts:
            d = _j(c.get('detail_json'), {})
            sev = c.get('severity', '')
            add('fit', c.get('name', ''), 'refuse' if sev == 'error' else 'warn',
                '%s: %s' % (c.get('kind', ''), d.get('why') or d.get('reason') or c.get('notes') or sev),
                cite=d.get('basis', ''))
    try:
        from mech.custom.dof_solver import solve_dof
        dof = solve_dof(asm, manager)
    except Exception as exc:                               # noqa: BLE001
        dof = None
        add('dof', 'assembly', 'undetermined', 'The DOF count could not run: %s' % exc)
    if isinstance(dof, dict):
        under, over = dof.get('under_constrained') or [], dof.get('over_constrained') or []
        bad = dof.get('invalid_joints') or []
        if bad:
            add('dof', 'invalid-joints', 'refuse', 'Joints the DOF count cannot use: %s' % ', '.join(map(str, bad)))
        if under:
            add('dof', 'under-constrained', 'warn', 'Free to move beyond the design: %s' % ', '.join(map(str, under)))
        if over:
            add('dof', 'over-constrained', 'warn', 'Over-constrained (redundant joints): %s' % ', '.join(map(str, over)))
        if not (bad or under or over):
            add('dof', 'assembly', 'ok', 'Mobility %s; no under- or over-constrained body (a Grubler count).'
                % dof.get('assembly_mobility', 0))
    return out


def _state(checks):
    statuses = {c['status'] for c in checks}
    if statuses & set(_BAD):
        return 'blocked'
    if statuses & set(_OPEN):
        return 'unsolved'
    return 'solved'


def _counts(checks):
    out = {}
    for c in checks:
        out[c['status']] = out.get(c['status'], 0) + 1
    return out


# ---------------------------------------------------------------------------------------------------------- ports
def _ports(comp, schem, instances, joints, features):
    named, fastener_instances = {}, set()
    for j in joints:
        for side in ('a', 'b'):            # keyed by (instance, feature): two beams share feature names
            named.setdefault((_g(j, 'instance_' + side), _g(j, 'feature_' + side)), _g(j, 'name'))
        fastener_instances.update(_j(_g(j, 'fastener_refs_json'), []))
    by_variant = {}
    for f in features:
        by_variant.setdefault(_g(f, 'variant_ref'), []).append(f)
    out = []
    for inst in instances:
        for f in sorted(by_variant.get(_g(inst, 'variant_ref'), []), key=lambda r: _g(r, 'name')):
            fname = _g(f, 'name')
            if _g(inst, 'name') in fastener_instances:
                state, by = 'fastener', ''
            elif (_g(inst, 'name'), fname) in named:
                state, by = 'joined', named[(_g(inst, 'name'), fname)]
            else:
                state, by = 'free', ''
            out.append({'name': 'asm-port:%s:%s:%s' % (comp, _g(inst, 'name'), fname), 'component_ref': comp,
                        'schematic_ref': schem,
                        'instance_ref': _g(inst, 'name'), 'feature_ref': fname, 'kind': _g(f, 'kind'),
                        'key': _g(f, 'key'), 'role': _g(f, 'role'), 'state': state, 'joined_by': by,
                        'order': len(out), 'is_prior': True, 'provenance_id': PROV})
    return out


# ---------------------------------------------------------------------------------------------------------- drawing
def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def _svg(title, state, members, joints, ports, checks):
    """Members as boxes on a grid, joins as lines between them (red when a check refuses that joint), fasteners named on
    the join, the free ports grouped by kind on the right, the check counts underneath."""
    bodies = [m for m in members if not m['fastener']]
    cols = max(1, min(3, len(bodies)))
    bw, bh, gx, gy, x0, y0 = 170, 54, 70, 60, 30, 70
    pos = {}
    for i, m in enumerate(bodies):
        r, c = divmod(i, cols)
        pos[m['instance']] = (x0 + c * (bw + gx), y0 + r * (bh + gy))
    rows_n = (len(bodies) + cols - 1) // cols if bodies else 1
    free = {}
    for p in ports:
        if p['state'] == 'free':
            k = '%s %s %s' % (p['kind'], p['key'], p['role'])
            free[k] = free.get(k, 0) + 1
    panel_x = x0 + cols * (bw + gx) + 10
    width = panel_x + 300
    height = max(y0 + rows_n * (bh + gy) + 40, y0 + 22 * (len(free) + 2)) + 90
    bad_joints = {c['subject'] for c in checks if c['status'] in _BAD}
    colour = _STATE_COLOUR.get(state, '#6d6d6d')
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="sans-serif" '
           'font-size="12">' % (width, height, width, height),
           '<rect x="4" y="4" width="%d" height="%d" rx="10" fill="none" stroke="%s" stroke-width="3"/>'
           % (width - 8, height - 8, colour),
           '<text x="20" y="30" font-size="16" font-weight="bold">%s</text>' % _esc(title),
           '<text x="20" y="50" fill="%s">%s</text>' % (colour, _esc(state.upper()))]
    for j in joints:
        a, b = pos.get(j['instance_a']), pos.get(j['instance_b'])
        if not a or not b:
            continue
        red = any((':%s:' % key) in (':%s:' % s) for s in bad_joints for key in (j['name'], j['interface']) if key)  # J1 never reddens J10
        ax, ay, bx, by = a[0] + bw / 2, a[1] + bh / 2, b[0] + bw / 2, b[1] + bh / 2
        stroke = '#c62828' if red else '#37474f'
        out.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="2"%s/>'
                   % (ax, ay, bx, by, stroke, ' stroke-dasharray="6 4"' if red else ''))
        label = '%s · %s' % (j['name'].split(':')[-1], j['kind'])
        if j['fasteners']:
            label += ' · ' + '+'.join(j['fasteners'])
        out.append('<text x="%.0f" y="%.0f" text-anchor="middle" fill="%s" font-size="11" '
                   'paint-order="stroke" stroke="#fff" stroke-width="3">%s</text>'
                   % ((ax + bx) / 2, (ay + by) / 2 - 4, stroke, _esc(label)))
    for m in bodies:
        x, y = pos[m['instance']]
        out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="6" fill="#eceff1" stroke="#37474f"/>' % (x, y, bw, bh))
        out.append('<text x="%d" y="%d" font-weight="bold">%s</text>' % (x + 8, y + 20, _esc(m['instance'])))
        out.append('<text x="%d" y="%d" fill="#455a64" font-size="11">%s</text>' % (x + 8, y + 38, _esc(m['variant'][:26])))
    out.append('<text x="%d" y="%d" font-weight="bold">Free ports (%d)</text>' % (panel_x, y0 - 8, sum(free.values())))
    for i, (k, n) in enumerate(sorted(free.items())):
        yy = y0 + 14 + 20 * i
        out.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#1565c0" stroke-width="2"/>'
                   % (panel_x, yy - 4, panel_x + 14, yy - 4))
        out.append('<text x="%d" y="%d">%s ×%d</text>' % (panel_x + 20, yy, _esc(k), n))
    counts = _counts(checks)
    out.append('<text x="20" y="%d">Checks: %s</text>' % (height - 40, _esc(', '.join('%s %d' % kv for kv in sorted(counts.items())) or 'none')))
    fast = [m['instance'] for m in members if m['fastener']]
    if fast:
        out.append('<text x="20" y="%d" fill="#455a64">Fasteners: %s</text>' % (height - 20, _esc(', '.join(fast))))
    out.append('</svg>')
    return '\n'.join(out)


# ---------------------------------------------------------------------------------------------------------- build
def _one(manager, node):
    nname = _g(node, 'name')
    asm, instances, joints, interfaces, features, ops = _inputs(manager, node)
    comp = 'asm-comp:%s' % nname
    schem = 'asm-sch:%s' % nname
    fasteners = set()
    for j in joints:
        fasteners.update(_j(_g(j, 'fastener_refs_json'), []))
    if instances:
        members = [{'instance': _g(p, 'name'), 'part': _g(p, 'component_ref'), 'variant': _g(p, 'variant_ref'),
                    'quantity': _g(p, 'quantity', 1), 'fastener': _g(p, 'name') in fasteners} for p in instances]
    else:
        members = [{'instance': m.get('ref', ''), 'part': m.get('ref', ''), 'variant': m.get('ref', ''),
                    'quantity': m.get('quantity', 1), 'fastener': False}
                   for m in _j(_g(node, 'members_json'), [])]
    checks = _checks(manager, comp, schem, asm, joints, interfaces, ops)
    ports = _ports(comp, schem, instances, joints, features)
    state = _state(checks)
    jdraw = [{'name': _g(j, 'name'), 'interface': _g(j, 'interface_ref'), 'assembly': _g(j, 'assembly_ref'), 'kind': _g(j, 'kind'),
              'instance_a': _g(j, 'instance_a'), 'instance_b': _g(j, 'instance_b'),
              'fasteners': _j(_g(j, 'fastener_refs_json'), [])} for j in joints]
    title = _g(node, 'display_name') or nname
    summary = {'components': 1, 'members': len(members), 'joins': len(joints), 'interfaces': len(interfaces),
               'ports': len(ports), 'free_ports': sum(p['state'] == 'free' for p in ports), 'checks': _counts(checks)}
    return {
        'schematic': {'name': schem, 'display_name': title, 'root_node_ref': nname,
                      'assembly_ref': _g(asm, 'name') if asm is not None else '', 'solve_state': state,
                      'summary_json': json.dumps(summary, sort_keys=True),
                      'inputs_hash': _hash(node, asm, instances, joints, interfaces, features),
                      'is_prior': True, 'provenance_id': PROV},
        'components': [{'name': comp, 'display_name': title, 'schematic_ref': schem, 'composition_node_ref': nname,
                        'parent_ref': '', 'level': _g(node, 'declared_level'),
                        'assembly_ref': _g(asm, 'name') if asm is not None else '',
                        'members_json': json.dumps(members), 'solve_state': state,
                        'checks_summary_json': json.dumps(_counts(checks), sort_keys=True), 'is_prior': True,
                        'provenance_id': PROV}],
        'ports': ports, 'checks': checks,
        'views': [{'name': 'asm-view:%s:structure' % nname, 'schematic_ref': schem, 'view_kind': 'structure',
                   'pick_key': '%s|structure' % schem, 'label': '%s - structure' % title,
                   'svg_text': _svg(title, state, members, jdraw, ports, checks),
                   'legend_json': json.dumps([{'colour': c, 'means': s} for s, c in _STATE_COLOUR.items()]),
                   'is_prior': True, 'provenance_id': PROV}],
    }


def _write(manager, built):
    from mech.objects.assembly_schematic.AssemblySchematic import AssemblySchematic
    from mech.objects.assembly_schematic.AssemblySchematicCheck import AssemblySchematicCheck
    from mech.objects.assembly_schematic.AssemblySchematicComponent import AssemblySchematicComponent
    from mech.objects.assembly_schematic.AssemblySchematicPort import AssemblySchematicPort
    from mech.objects.assembly_schematic.AssemblySchematicView import AssemblySchematicView
    old = next((s for s in _rows(manager, 'AssemblySchematic') if _g(s, 'name') == built['schematic']['name']), None)
    stale_from = _g(old, 'inputs_hash') if old is not None else ''
    done = {'AssemblySchematic': _upsert(manager, 'AssemblySchematic', AssemblySchematic, [built['schematic']]),
            'AssemblySchematicComponent': _upsert(manager, 'AssemblySchematicComponent', AssemblySchematicComponent,
                                                  built['components']),
            'AssemblySchematicPort': _upsert(manager, 'AssemblySchematicPort', AssemblySchematicPort, built['ports']),
            'AssemblySchematicCheck': _upsert(manager, 'AssemblySchematicCheck', AssemblySchematicCheck, built['checks']),
            'AssemblySchematicView': _upsert(manager, 'AssemblySchematicView', AssemblySchematicView, built['views'])}
    if stale_from and stale_from != built['schematic']['inputs_hash']:
        done['rebuilt_after_change'] = True
    return done


def build(manager, node='', write='yes', **_):
    """One root CompositionNode -> its assembly schematic rows (see the module doc)."""
    n = _named(manager, 'CompositionNode', node)
    if n is None:
        return {'ok': False, 'error': 'No CompositionNode named %r.' % node,
                'known': sorted(_g(x, 'name') for x in _rows(manager, 'CompositionNode'))}
    built = _one(manager, n)
    out = {'ok': True, 'schematic': built['schematic']['name'], 'solve_state': built['schematic']['solve_state'],
           'summary': json.loads(built['schematic']['summary_json']),
           'checks': [{k: c[k] for k in ('rule', 'subject', 'status', 'detail')} for c in built['checks']]}
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = _write(manager, built)
        _persist(manager, 'mech-assembly-schematic-build')
    return out


def build_all(manager, write='yes', **_):
    """Every CompositionNode (each is a root until the composition rows nest nodes)."""
    results = [build(manager, node=_g(n, 'name'), write=write) for n in _rows(manager, 'CompositionNode')]
    return {'ok': all(r.get('ok') for r in results), 'count': len(results),
            'by_state': {s: sum(r.get('solve_state') == s for r in results) for s in ('solved', 'unsolved', 'blocked')},
            'schematics': [{k: r.get(k) for k in ('schematic', 'solve_state')} for r in results]}
