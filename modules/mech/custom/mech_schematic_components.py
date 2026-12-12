"""
@module mech.custom.mech_schematic_components

arc msc, slice msc-5 (MECH_ASSEMBLY_SCHEMATICS_PLAN, Dustin 2026-12-09): the COMPONENTIZATION of a mechanical schematic.
A MechNetwork (arc mns) is cut into the segments a person thinks in - the motor, each reducer stage, the rotary-to-linear
drive, the carriage - each a MechSchematicComponent with its parts by role, its ports (the network nodes it shares with
the next component: shaft = torque / angular speed, carriage = force / velocity, frame = ground) and its checks.

  components(manager, network, write='yes')   one network -> its components, parts, ports, checks
  components_all(manager, write='yes')        every network

The cut follows the network's own element keys (mech_network: '<network>/e:<key>:<suffix>'):
  motor        :motor :J            supply + rotor inertia
  reducer      :stage<i>            one transformer stage
  linear-drive :tf :C               the belt / screw transformer + its stretch (compliance)
  carriage     :m :guide :friction :g   the moved mass, its guide, friction, gravity
Checks are the existing rows' own answers, never re-derived here:
  value-basis      every element parameter's basis (basis_json): undetermined = a gap named, never guessed
  simulated-move   the latest MechNetworkSimRun verdict (motor and carriage): loses steps -> refuse, rings / not settled
                   -> warn, follows -> ok; no run yet -> needed
  actuation-envelope (M1, msc-6) the drivetrain's force / speed check (mech_drivetrain.drivetrain_check) on the carriage:
                   the force and speed it can deliver against what the load needs; refused -> refuse, gaps -> warn
"""
import json

from mech.objects.assembly_schematic._shared import SOLVE_STATES  # noqa: F401  (the shared words)

PROV = 'msc-5'
GROUND = 'ground'
_SUFFIX_KIND = {'motor': 'motor', 'J': 'motor', 'tf': 'linear-drive', 'C': 'linear-drive', 'm': 'carriage',
                'guide': 'carriage', 'friction': 'carriage', 'g': 'carriage'}
_ROLE = {'stepper-motor': 'supply', 'rotor-inertia': 'inertia', 'belt-pulley': 'transform', 'lead-screw': 'transform',
         'ball-screw': 'transform', 'belt-stretch': 'compliance', 'screw-stretch': 'compliance', 'mass': 'load',
         'linear-guide': 'guide', 'guide-friction': 'loss', 'gravity': 'gravity'}
_PORT = {'mech-rotary': ('shaft', 'torque N*m', 'angular speed rad/s'),
         'mech-translational': ('carriage', 'force N', 'velocity m/s'),
         GROUND: ('frame', 'reaction', 'none (fixed)')}
_ORDER = {'motor': 0, 'reducer': 1, 'linear-drive': 2, 'carriage': 3}


def _rows(manager, cls):
    return list((getattr(manager, 'objectTables', {}) or {}).get(cls, {}).values())


def _g(row, key, default=''):
    v = getattr(row, key, default)
    return default if v is None else v


def _j(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def _split(element_name):
    """'<network>/e:<key>:<suffix>' -> (key, suffix, component kind)."""
    tail = element_name.split('/e:', 1)[-1]
    key, _, suffix = tail.rpartition(':')
    if suffix.startswith('stage'):
        return key, suffix, 'reducer'
    return key, suffix, _SUFFIX_KIND.get(suffix, 'other')


def _comp_name(network, key, kind, suffix):
    base = '%s/c:%s:%s' % (network, key, kind)
    return base + ':' + suffix if kind == 'reducer' else base


def _build(manager, net):
    nname = _g(net, 'name')
    elements = [e for e in _rows(manager, 'MechNetworkElement') if _g(e, 'network_ref') == nname]
    nodes = {_g(n, 'name'): n for n in _rows(manager, 'MechNetworkNode') if _g(n, 'network_ref') == nname}
    kinds = {_g(k, 'name'): k for k in _rows(manager, 'MechNetworkElementKind')}
    comps, parts, members = {}, [], {}
    for e in sorted(elements, key=lambda r: _g(r, 'name')):
        key, suffix, kind = _split(_g(e, 'name'))
        cname = _comp_name(nname, key, kind, suffix)
        kind_short = _g(e, 'kind_ref').split(':', 1)[-1]
        if cname not in comps:
            label = {'motor': 'Motor', 'reducer': 'Reducer %s' % suffix.replace('stage', ''),
                     'linear-drive': 'Linear drive', 'carriage': 'Carriage'}.get(kind, kind)
            comps[cname] = {'name': cname, 'display_name': '%s (%s)' % (label, key), 'network_ref': nname,
                            'kind': kind, 'composition_node_ref': '', 'parent_ref': '',
                            'order': _ORDER.get(kind, 9) * 100 + len(comps), 'is_prior': False, 'provenance_id': PROV}
        members.setdefault(cname, []).append(e)
        kr = kinds.get(_g(e, 'kind_ref'))
        parts.append({'name': '%s/p:%s' % (cname, _g(e, 'name').split('/e:', 1)[-1]), 'component_ref': cname,
                      'network_ref': nname, 'element_ref': _g(e, 'name'), 'bond_role': _g(kr, 'bond_role') if kr else '',
                      'role': 'transform' if kind == 'reducer' else _ROLE.get(kind_short, kind_short),
                      'order': len(parts), 'is_prior': False, 'provenance_id': PROV})
    # ports: a node a component shares with another component, or the ground
    touch = {}
    for cname, els in members.items():
        for e in els:
            for side in ('node_a', 'node_b'):
                touch.setdefault(_g(e, side), set()).add(cname)
    ports = []
    for cname, els in members.items():
        seen = set()
        for e in els:
            for side in ('node_a', 'node_b'):
                node = _g(e, side)
                if node in seen:
                    continue
                seen.add(node)
                others = sorted(touch.get(node, set()) - {cname})
                if node != GROUND and not others:
                    continue                          # an internal node of this component
                domain = GROUND if node == GROUND else _g(nodes.get(node), 'domain', '')
                pk, effort, flow = _PORT.get(domain, (domain or 'other', '', ''))
                ports.append({'name': '%s/port:%s' % (cname, node.split('/n:', 1)[-1]), 'component_ref': cname,
                              'network_ref': nname, 'node_ref': node, 'kind': pk, 'effort': effort, 'flow': flow,
                              'connects_to': ', '.join(others), 'order': len(ports), 'is_prior': False,
                              'provenance_id': PROV})
    # checks
    runs = sorted((r for r in _rows(manager, 'MechNetworkSimRun') if _g(r, 'network_ref') == nname),
                  key=lambda r: _g(r, 'name'))
    last = runs[-1] if runs else None
    checks = []

    def add(cname, rule, subject, status, detail, cite=''):
        checks.append({'name': '%s/chk:%s:%s' % (cname, rule, subject), 'component_ref': cname, 'network_ref': nname,
                       'rule': rule, 'subject': subject, 'status': status, 'detail': detail, 'cite': cite,
                       'order': len(checks), 'is_prior': False, 'provenance_id': PROV})

    for cname, els in members.items():
        gaps = []
        for e in els:
            for param, b in sorted(_j(_g(e, 'basis_json'), {}).items()):
                if isinstance(b, dict) and b.get('basis') == 'undetermined':
                    gaps.append(e)
                    add(cname, 'value-basis', '%s.%s' % (_g(e, 'name').split('/e:', 1)[-1], param), 'undetermined',
                        b.get('source') or 'no basis held', cite='')
        if not gaps:
            add(cname, 'value-basis', 'all', 'ok', 'Every parameter is cited, measured, derived or stated.')
        if comps[cname]['kind'] in ('motor', 'carriage'):
            if last is None:
                add(cname, 'simulated-move', 'last-run', 'needed', 'No simulated move yet (run mech-run-network-'
                    'simulate on this network).')
            else:
                v = _g(last, 'verdict')
                status = 'refuse' if 'loses steps' in v else ('ok' if v == 'follows' else 'warn')
                add(cname, 'simulated-move', 'last-run', status, '%s: %s' % (_g(last, 'label') or _g(last, 'name'), v),
                    cite=_g(last, 'name'))
    # M1 actuation envelope (msc-6): the drivetrain the network came from, through the existing force / speed check
    if _g(net, 'source_class') == 'MechAxisDriveTrain' and _g(net, 'source_ref'):
        try:
            from mech.custom.mech_drivetrain import drivetrain_check
            dt = drivetrain_check(manager, drivetrain=_g(net, 'source_ref'))
        except Exception as exc:                           # noqa: BLE001 - reported, never swallowed
            dt = {'ok': False, 'error': str(exc)}
        for cname, c in comps.items():
            if c['kind'] != 'carriage':
                continue
            if not dt.get('ok'):
                add(cname, 'actuation-envelope', 'drivetrain', 'undetermined', dt.get('error') or 'no answer',
                    cite='mech-axis-drivetrain-check')
                continue
            v = dt.get('verdict', '')
            env = ('low-speed force %.1f N (usable %.1f N), holding %s, needs %.1f N, max speed meeting the load '
                   '%.0f mm/s, max accel %.2f m/s2' % (
                       dt.get('low_speed_force_n') or 0, dt.get('low_speed_force_usable_n') or 0,
                       ('%.1f N' % dt['holding_force_n']) if dt.get('holding_force_n') else 'not stated',
                       (dt.get('load') or {}).get('force_needed_n') or 0, dt.get('max_speed_meeting_load_mm_s') or 0,
                       dt.get('max_accel_at_low_speed_m_s2') or 0))
            status = 'refuse' if v == 'refused' else ('warn' if dt.get('gaps') else 'ok')
            why = '; '.join((dt.get('errors') or []) + (dt.get('gaps') or []))
            add(cname, 'actuation-envelope', 'drivetrain', status, '%s: %s%s' % (v, env, ('. ' + why) if why else ''),
                cite='mech-axis-drivetrain-check ' + _g(net, 'source_ref'))
    for cname, c in comps.items():
        statuses = {k['status'] for k in checks if k['component_ref'] == cname}
        c['solve_state'] = 'blocked' if 'refuse' in statuses else (
            'unsolved' if statuses & {'needed', 'undetermined'} else 'solved')
        counts = {}
        for k in checks:
            if k['component_ref'] == cname:
                counts[k['status']] = counts.get(k['status'], 0) + 1
        c['checks_summary_json'] = json.dumps(counts, sort_keys=True)
    return {'components': sorted(comps.values(), key=lambda c: c['order']), 'parts': parts, 'ports': ports,
            'checks': checks}


def _upsert(manager, cls_name, cls, rows):
    by = {_g(x, 'name'): x for x in (getattr(manager, 'objectTables', {}) or {}).get(cls_name, {}).values()}
    done = {'created': 0, 'updated': 0}
    for r in rows:
        row = by.get(r['name'])
        if row is None:
            cls(manager=manager, **r)
            done['created'] += 1
        else:
            for k, v in r.items():
                if getattr(row, k, None) != v:
                    setattr(row, k, v)
            done['updated'] += 1
    return done


def _write(manager, built):
    from mech.objects.mech_network.MechSchematicCheck import MechSchematicCheck
    from mech.objects.mech_network.MechSchematicComponent import MechSchematicComponent
    from mech.objects.mech_network.MechSchematicComponentPart import MechSchematicComponentPart
    from mech.objects.mech_network.MechSchematicPort import MechSchematicPort
    out = {'MechSchematicComponent': _upsert(manager, 'MechSchematicComponent', MechSchematicComponent,
                                             built['components']),
           'MechSchematicComponentPart': _upsert(manager, 'MechSchematicComponentPart', MechSchematicComponentPart,
                                                 built['parts']),
           'MechSchematicPort': _upsert(manager, 'MechSchematicPort', MechSchematicPort, built['ports']),
           'MechSchematicCheck': _upsert(manager, 'MechSchematicCheck', MechSchematicCheck, built['checks'])}
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='mech-schematic-components')
    except Exception:                                      # noqa: BLE001
        pass
    return out


def components(manager, network='', write='yes', **_):
    """One MechNetwork -> its components, parts, ports and checks (see the module doc)."""
    net = next((n for n in _rows(manager, 'MechNetwork') if _g(n, 'name') == network), None)
    if net is None:
        return {'ok': False, 'error': 'No MechNetwork named %r.' % network,
                'known': sorted(_g(n, 'name') for n in _rows(manager, 'MechNetwork'))}
    built = _build(manager, net)
    out = {'ok': True, 'network': network,
           'components': [{k: c[k] for k in ('name', 'kind', 'solve_state', 'checks_summary_json')}
                          for c in built['components']],
           'ports': len(built['ports']), 'checks': len(built['checks'])}
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = _write(manager, built)
    return out


def components_all(manager, write='yes', **_):
    res = [components(manager, network=_g(n, 'name'), write=write) for n in _rows(manager, 'MechNetwork')]
    return {'ok': all(r.get('ok') for r in res), 'count': len(res),
            'networks': [{'network': r.get('network'), 'components': len(r.get('components') or [])} for r in res]}
