"""
@cross-cutting
@module topology.topology_analysis

Pure topology logic (top-1): validation (evidence-bearing findings,
each NAMING the knob/action that fixes it — aqp-1 idiom), dependency-
edge resolution, the graph payload the Topology tab renders, and the
desired-vs-observed drift report.

NO framework imports — every function takes `manager` duck-typed as
anything with an `objectTables` dict, so selftests run stdlib-only
with SimpleNamespace rows.

Findings/drift rows are SUGGESTIONS: they carry the exact `pol`
command or row edit that fixes them and are never auto-applied
(knobs-and-suggestions).

@consumers
  - topology.topology_api / topology.selftest_topology
  - polari-cli scripts/topology.sh (top-2/3 validate/diff)
"""

import json

from topology.topology_constants import (
    ACCESSIBILITY_SCOPES, BLOB_BACKENDS, CACHE_BACKENDS,
    DB_BACKEND_IMPLIED_CACHE,
    DB_BACKENDS, ENGINE_CAPABILITY_MODULES, ENGINE_HOST_KINDS,
    ENV_TIERS, INFRA_KINDS, INTEGRATED_APP_KINDS, INTERCONNECT_KEYS,
    KNOWN_SERVICE_KINDS, NETWORK_KINDS, ORCHESTRATION_TARGETS,
    POLARI_RECEPTIVE_KINDS, SERVICE_LABEL_ALIASES,
)
from topology.topology_constants import AUTH_KINDS


def _rows(manager, class_name):
    """All rows of a class as a list (objectTables holds id->row)."""
    table = (getattr(manager, 'objectTables', None) or {}).get(
        class_name, {})
    return list(table.values()) if isinstance(table, dict) else list(table)


def _loads(row, attr, default):
    try:
        text = getattr(row, attr, '') or ''
        return json.loads(text) if text else default
    except Exception:
        return default


def _scoped(manager, class_name, topology_name):
    """Rows of a class belonging to one topology."""
    return [r for r in _rows(manager, class_name)
            if getattr(r, 'topology_name', '') == topology_name]


def active_topology_name(manager):
    """The active TopologyDefinition's name, or '' when none is."""
    for row in _rows(manager, 'TopologyDefinition'):
        if getattr(row, 'is_active', False):
            return getattr(row, 'name', '')
    return ''


def modules_env_for_instance(manager, instance, topology_name=''):
    """mod-env-1: derive the POLARI_MODULES env for one instance
    from its enabled ModuleAssignment rows — module enablement is
    ROWS, not a hand-maintained env string (the env var stays as an
    explicit, warned OVERRIDE at deploy time only).

    - dotted assignments count as their top-level package (matching
      module_gating's behavior);
    - the requires closure from the registry is added, each addition
      naming which assigned module pulled it in — a row for
      'composition' must not silently boot without 'mathshapes';
    - ZERO rows REFUSES rather than returning '' — an empty
      POLARI_MODULES means the monolithic ALL-modules default at
      boot, which is never what a rows-driven deploy intends.
    """
    topology_name = topology_name or active_topology_name(manager)
    direct = set()
    for row in _scoped(manager, 'ModuleAssignment', topology_name):
        if (getattr(row, 'instance_name', '') == instance
                and getattr(row, 'state', '') == 'enabled'):
            module = getattr(row, 'module_name', '')
            if module:
                direct.add(module.split('.')[0])
    if not direct:
        return {
            'ok': False, 'topology': topology_name,
            'instance': instance,
            'refusal': f'no enabled ModuleAssignment rows for '
                       f'"{instance}" on "{topology_name}" — an '
                       f'empty POLARI_MODULES boots the monolithic '
                       f'ALL-modules default, never what a '
                       f'rows-driven deploy intends',
            'suggestion': {
                'knob': 'ModuleAssignment',
                'action': f'pol topology assign <module> {instance}'},
        }
    added_by = {}
    requires_readable = True
    try:
        from moduleService.module_boot_records import (
            load_module_requires,
        )
        requires = {m: sorted(reqs) for m, reqs
                    in load_module_requires().items()}
    except Exception:
        requires = {}
        requires_readable = False
    enabled = set(direct)
    frontier = sorted(direct)
    while frontier:
        module = frontier.pop(0)
        for req in requires.get(module, ()):
            base = req.split('.')[0]
            if base not in enabled:
                enabled.add(base)
                added_by.setdefault(base, []).append(module)
                frontier.append(base)
    return {
        'ok': True, 'topology': topology_name, 'instance': instance,
        'assigned': sorted(direct),
        'addedByRequires': added_by,
        'requiresReadable': requires_readable,
        'count': len(enabled),
        'env': ','.join(sorted(enabled)),
        'note': 'assignments are the truth; addedByRequires names '
                'every module the registry closure pulled in so a '
                'dependency never silently fails to boot',
    }


def _finding(severity, check, subject, evidence, knob, action):
    return {'severity': severity, 'check': check, 'subject': subject,
            'evidence': evidence, 'knob': knob, 'action': action}


def validate_topology(manager, topology_name):
    """Evidence-bearing findings over one topology's rows.

    Structural checks only (references + vocabulary); the exporter
    adds render-level checks (port collisions, volume state) in top-3
    where the registry/manifests are on disk.
    """
    defs = [r for r in _rows(manager, 'TopologyDefinition')
            if getattr(r, 'name', '') == topology_name]
    if not defs:
        return {'ok': False,
                'error': f'no TopologyDefinition named "{topology_name}"'}
    findings = []
    machines = {getattr(m, 'name', ''): m
                for m in _rows(manager, 'PolariNodeMachine')}
    targets = {getattr(t, 'name', ''): t
               for t in _rows(manager, 'OrchestrationTarget')}
    instances = _scoped(manager, 'InstanceDefinition', topology_name)
    inst_by_name = {}
    for inst in instances:
        iname = getattr(inst, 'name', '')
        if iname in inst_by_name:
            findings.append(_finding(
                'error', 'duplicate-instance', iname,
                f'two InstanceDefinition rows named "{iname}" in '
                f'topology "{topology_name}"',
                'InstanceDefinition.name',
                'rename or delete one of the duplicate rows'))
        inst_by_name[iname] = inst

    for inst in instances:
        iname = getattr(inst, 'name', '')
        machine = getattr(inst, 'machine_name', '')
        target = (getattr(inst, 'orchestration_target', '')
                  or getattr(defs[0], 'default_target', 'compose'))
        if machine and machine not in machines:
            findings.append(_finding(
                'error', 'unknown-machine', iname,
                f'instance "{iname}" is pinned to machine "{machine}" '
                'but no PolariNodeMachine row has that name',
                'InstanceDefinition.machine_name',
                'add the machine to nodes.yml and `pol topology push`, '
                'or repoint machine_name at an existing machine'))
        if target not in ORCHESTRATION_TARGETS:
            findings.append(_finding(
                'error', 'unknown-target', iname,
                f'orchestration_target "{target}" is not one of '
                f'{ORCHESTRATION_TARGETS}',
                'InstanceDefinition.orchestration_target',
                'pick a known target'))
        elif target in targets and not getattr(
                targets[target], 'available', True):
            findings.append(_finding(
                'error', 'target-unavailable', iname,
                f'instance "{iname}" targets "{target}" which is '
                'marked unavailable '
                f'({getattr(targets[target], "description", "")})',
                'OrchestrationTarget.available',
                'use compose or swarm until that target lands'))
        if (target == 'swarm' and machine in machines
                and getattr(machines[machine], 'swarm_role',
                            'none') == 'none'):
            findings.append(_finding(
                'error', 'machine-not-in-swarm', iname,
                f'instance "{iname}" targets swarm pinned to '
                f'"{machine}" whose swarm_role is "none"',
                'PolariNodeMachine.swarm_role',
                f'`pol swarm join {machine}` (top-4), then re-validate'))
        db = getattr(inst, 'db_backend', '')
        if db not in DB_BACKENDS:
            findings.append(_finding(
                'error', 'unknown-db-backend', iname,
                f'db_backend "{db}" is not one of {DB_BACKENDS}',
                'InstanceDefinition.db_backend',
                'pick a `pol db` backend'))
        # The relational tier is the ONLY storage an instance must
        # declare — everything it owns lands there. Cache and blob are
        # optional, so '' is a legal answer and is NOT a finding; only
        # a value outside the vocabulary is.
        cache = getattr(inst, 'cache_backend', '') or ''
        if cache not in CACHE_BACKENDS:
            findings.append(_finding(
                'error', 'unknown-cache-backend', iname,
                f'cache_backend "{cache}" is not one of '
                f'{CACHE_BACKENDS}',
                'InstanceDefinition.cache_backend',
                "the cache is always keydb; '' means not assigned"))
        blob = getattr(inst, 'blob_backend', '') or ''
        if blob not in BLOB_BACKENDS:
            findings.append(_finding(
                'error', 'unknown-blob-backend', iname,
                f'blob_backend "{blob}" is not one of {BLOB_BACKENDS}',
                'InstanceDefinition.blob_backend',
                "the blob store is always minio; '' means not "
                'assigned'))
        # `mariadb+keydb` already binds a cache inside the relational
        # choice. Declaring cache_backend as well gives the same fact
        # two homes that can drift apart, so the combo owns it and a
        # second declaration is refused rather than merged.
        implied = DB_BACKEND_IMPLIED_CACHE.get(db, '')
        if implied and cache:
            findings.append(_finding(
                'error', 'double-declared-cache', iname,
                f'db_backend "{db}" already binds the "{implied}" '
                f'cache, but cache_backend is also set to "{cache}"',
                'InstanceDefinition.cache_backend',
                f'clear cache_backend — "{db}" owns that binding'))
        # App-shell reachability: 'mesh' is in the vocabulary but not
        # yet buildable — refused the same way an unavailable
        # OrchestrationTarget is, so the word exists without the lie.
        scope = getattr(inst, 'accessibility_scope', 'local') or 'local'
        if scope not in ACCESSIBILITY_SCOPES:
            findings.append(_finding(
                'error', 'unknown-accessibility-scope', iname,
                f'accessibility_scope "{scope}" is not one of '
                f'{ACCESSIBILITY_SCOPES}',
                'InstanceDefinition.accessibility_scope',
                "declare 'local' or 'web'"))
        elif scope == 'mesh':
            findings.append(_finding(
                'error', 'scope-unavailable', iname,
                f'instance "{iname}" declares accessibility_scope '
                '"mesh", which is named but not yet available',
                'InstanceDefinition.accessibility_scope',
                "use 'local' or 'web' until mesh access lands"))
        nkind = getattr(inst, 'network_kind', '') or ''
        if nkind not in NETWORK_KINDS:
            findings.append(_finding(
                'error', 'unknown-network-kind', iname,
                f'network_kind "{nkind}" is not one of '
                f'{NETWORK_KINDS}',
                'InstanceDefinition.network_kind',
                "home, business, other — or '' for a web instance"))
        env = getattr(inst, 'env_tier', '')
        if env not in ENV_TIERS:
            findings.append(_finding(
                'warn', 'unknown-env-tier', iname,
                f'env_tier "{env}" is not one of {ENV_TIERS}',
                'InstanceDefinition.env_tier',
                'pick a render-pipeline env tier'))
        for kind in _loads(inst, 'service_kinds_json', []):
            if kind not in KNOWN_SERVICE_KINDS:
                findings.append(_finding(
                    'warn', 'unknown-service-kind', iname,
                    f'service kind "{kind}" is not in the embedded '
                    'registry mirror',
                    'topology_constants.KNOWN_SERVICE_KINDS',
                    'add the kind to pol-build/registry/services.yml '
                    'and refresh the mirror (`pol topology push`)'))

    for asg in _scoped(manager, 'ModuleAssignment', topology_name):
        aname = getattr(asg, 'name', '')
        iname = getattr(asg, 'instance_name', '')
        if iname not in inst_by_name:
            findings.append(_finding(
                'error', 'assignment-unknown-instance', aname,
                f'assignment "{aname}" targets instance "{iname}" '
                'which does not exist in this topology',
                'ModuleAssignment.instance_name',
                'repoint the assignment or add the instance'))

    enabled = {}
    for asg in _scoped(manager, 'ModuleAssignment', topology_name):
        if getattr(asg, 'state', '') == 'enabled':
            enabled.setdefault(
                getattr(asg, 'module_name', ''), []).append(
                getattr(asg, 'instance_name', ''))
    for edge in _scoped(manager, 'ModuleDependencyEdge', topology_name):
        ename = getattr(edge, 'name', '')
        dep = getattr(edge, 'depends_on_module', '')
        provider = getattr(edge, 'provider_instance_name', '')
        if not provider or provider not in inst_by_name:
            candidates = enabled.get(dep, [])
            findings.append(_finding(
                'error', 'edge-without-provider', ename,
                f'"{getattr(edge, "module_name", "")}@'
                f'{getattr(edge, "consumer_instance_name", "")}" '
                f'depends on "{dep}" but '
                + (f'its provider "{provider}" does not exist'
                   if provider else
                   f'no enabled assignment of "{dep}" exists '
                   f'(candidates: {candidates or "none"})'),
                'ModuleAssignment (module placement)',
                f'`pol allocate {dep} <instance>` or drag the '
                f'"{dep}" chip onto an instance in the Topology tab'))

    for conn in _scoped(manager, 'ServiceConnection', topology_name):
        cname = getattr(conn, 'name', '')
        key = getattr(conn, 'interconnect_key', '')
        if key not in INTERCONNECT_KEYS:
            findings.append(_finding(
                'error', 'unknown-interconnect', cname,
                f'interconnect_key "{key}" is not in the registry '
                f'mirror {INTERCONNECT_KEYS}',
                'ServiceConnection.interconnect_key',
                'use a registry interconnect, or add one to '
                'pol-build/registry/services.yml first'))
        for side in ('from_instance_name', 'to_instance_name'):
            iname = getattr(conn, side, '')
            if iname and iname not in inst_by_name:
                findings.append(_finding(
                    'error', 'connection-unknown-instance', cname,
                    f'{side} "{iname}" does not exist in this '
                    'topology',
                    f'ServiceConnection.{side}',
                    'repoint the connection or add the instance'))

    errors = [f for f in findings if f['severity'] == 'error']
    return {'ok': True, 'topology': topology_name,
            'valid': not errors, 'findings': findings,
            'errorCount': len(errors),
            'warnCount': len(findings) - len(errors)}


def instance_app_kind(instance):
    """tt-14 category for one instance: 'polari' (adaptive — can
    receive modules), 'integrated-app' (PSC/Odoo-style: non-adaptive,
    integrates at fixed points), 'auth' (Keycloak-style), or
    'infrastructure' (pure DB/storage/proxy containers)."""
    kind = getattr(instance, 'kind', '')
    if kind in POLARI_RECEPTIVE_KINDS:
        return 'polari'
    if kind in AUTH_KINDS:
        return 'auth'
    if kind in INTEGRATED_APP_KINDS:
        return 'integrated-app'
    if kind in INFRA_KINDS:
        return 'infrastructure'
    return 'unknown'


def instance_storage(instance):
    """Where this instance's OBJECT ROWS live — named, so unknown
    sqlite stashes become visible. sqlite = a local file this
    instance OWNS (it alone answers for those objects); combo/
    mariadb = the shared server everyone can see."""
    kind = getattr(instance, 'kind', '')
    if instance_app_kind(instance) != 'polari':
        return None  # not an object-tree holder
    backend = getattr(instance, 'db_backend', '')
    name = getattr(instance, 'name', '')
    if backend in ('combo', 'mariadb', 'dbcombo'):
        return {'kind': 'mariadb', 'name': 'pol-mariadb (shared)',
                'shared': True,
                'note': 'objects live on the shared MariaDB — '
                        'visible to every sharing instance'}
    if backend in ('sqlite', ''):
        return {'kind': 'sqlite', 'name': f'sqlite-{name}',
                'shared': False,
                'note': f'local sqlite file owned by "{name}" — '
                        'this instance alone answers for these '
                        'objects'}
    return {'kind': backend, 'name': f'{backend}-{name}',
            'shared': False, 'note': ''}


def placement_check(module, instance):
    """tt-14 coherence: may `module` be placed on `instance`?
    Returns (ok, why-not)."""
    kind = getattr(instance, 'kind', '')
    name = getattr(instance, 'name', '')
    category = instance_app_kind(instance)
    if category != 'polari':
        return False, (
            f'"{name}" is {"an auth container" if category == "auth" else "a non-adaptive " + category} '
            f'(kind "{kind}") — not a Polari instance; it integrates '
            'with Polari at fixed points and cannot receive modules')
    if (module in ENGINE_CAPABILITY_MODULES
            and kind not in ENGINE_HOST_KINDS):
        return False, (
            f'"{module}" is an engine capability — it only lives on '
            f'engine/worker instances (a Polari wrapped the engine '
            f'from the beginning); "{name}" is kind "{kind}"')
    return True, ''


def is_real_machine(machine):
    """Synthetic rows (sim seeds) are not deploy targets."""
    name = getattr(machine, 'name', '')
    source = str(getattr(machine, 'source', ''))
    if name.startswith('sim-') or source.startswith('sim'):
        return False
    return True


def plan_move(manager, topology_name, module, to_instance='',
              to_machine=''):
    """tt-13: PLAN a dynamic re-placement — pure, executes nothing.

    Moving a MODULE targets a Polari container (to_instance): the
    enabled assignments elsewhere become 'transient' ghosts and the
    target gains/enables one. Moving an ENGINE targets a device
    (to_machine): engines are single-purpose provider instances, so
    the whole instance relocates (machine pin + placement
    constraint) and the stack redeploy stays a human pol command.
    The two are different on purpose — the planner picks by target
    kind and refuses honestly when the shape doesn't fit."""
    if bool(to_instance) == bool(to_machine):
        return {'ok': False,
                'error': 'name exactly one target: to_instance '
                         '(container) or to_machine (device)'}
    placements = [a for a in _scoped(manager, 'ModuleAssignment',
                                     topology_name)
                  if getattr(a, 'module_name', '') == module
                  and getattr(a, 'state', '') == 'enabled']
    if to_instance:
        instances = {getattr(i, 'name', ''): i for i in _scoped(
            manager, 'InstanceDefinition', topology_name)}
        if to_instance not in instances:
            return {'ok': False,
                    'error': f'no InstanceDefinition named '
                             f'"{to_instance}" in this topology'}
        allowed, why = placement_check(module,
                                       instances[to_instance])
        if not allowed:
            return {'ok': False, 'error': why}
        return {
            'ok': True, 'moveKind': 'module-reassignment',
            'module': module, 'toInstance': to_instance,
            'fromInstances': sorted(
                getattr(a, 'instance_name', '') for a in placements
                if getattr(a, 'instance_name', '') != to_instance),
            'note': 'former locations become TRANSIENT ghosts — '
                    'visible, inert, one click to move back',
        }
    machines = {getattr(m, 'name', ''): m
                for m in _rows(manager, 'PolariNodeMachine')}
    if to_machine not in machines:
        return {'ok': False,
                'error': f'no PolariNodeMachine named '
                         f'"{to_machine}"'}
    if not is_real_machine(machines[to_machine]):
        return {'ok': False,
                'error': f'"{to_machine}" is a synthetic (sim) '
                         'machine row — not a deploy target'}
    inst_by_name = {getattr(i, 'name', ''): i for i in _scoped(
        manager, 'InstanceDefinition', topology_name)}
    provider_instances = sorted(
        getattr(a, 'instance_name', '') for a in placements
        if getattr(inst_by_name.get(
            getattr(a, 'instance_name', '')), 'kind', '')
        in ('worker', 'engines'))
    if len(provider_instances) != 1:
        candidates = sorted(
            name for name, i in inst_by_name.items()
            if getattr(i, 'machine_name', '') == to_machine)
        return {
            'ok': False,
            'error': (f'"{module}" is not carried by exactly one '
                      'single-purpose engine instance '
                      f'(found: {provider_instances or "none"}) — '
                      'a device move relocates a whole engine; for '
                      'a module, name a container on that device'
                      + (f' (containers on "{to_machine}": '
                         f'{candidates})' if candidates else '')),
            'candidates': candidates}
    instance = provider_instances[0]
    row = inst_by_name[instance]
    return {
        'ok': True, 'moveKind': 'engine-relocation',
        'module': module, 'instance': instance,
        'fromMachine': getattr(row, 'machine_name', ''),
        'toMachine': to_machine,
        'placementConstraint':
            f'node.labels.polari.machine == {to_machine}',
        'suggestedCommands': [
            f'pol allocate {instance} {to_machine} --graceful',
            f'pol topology render {topology_name}',
            f'pol allocate {instance} {to_machine}'],
        'note': 'relocating pins the ENGINE INSTANCE to the device; '
                'the deploy stays the human-run pol command. '
                '--graceful (gm-1) is the blue-green path: image '
                'ship if needed, start-first constraint swap (the '
                'mesh keeps :9500 answering), /capability readiness '
                'gate, probe-cache invalidation — every step '
                'receipted as a MoveOperation row with expected '
                'durations from prior moves',
    }


def resolve_edges(manager, topology_name):
    """Recompute every edge's provider from enabled assignments.

    Deterministic: keeps a still-valid existing provider, otherwise
    picks the alphabetically-first candidate. Mutates edge rows and
    returns what changed; the caller persists (API) or not (selftest).
    """
    enabled = {}
    for asg in _scoped(manager, 'ModuleAssignment', topology_name):
        if getattr(asg, 'state', '') == 'enabled':
            enabled.setdefault(
                getattr(asg, 'module_name', ''), []).append(
                getattr(asg, 'instance_name', ''))
    changed, edges = [], _scoped(
        manager, 'ModuleDependencyEdge', topology_name)
    for edge in edges:
        dep = getattr(edge, 'depends_on_module', '')
        candidates = sorted(enabled.get(dep, []))
        old = (getattr(edge, 'provider_instance_name', ''),
               getattr(edge, 'status', ''))
        if candidates:
            provider = (old[0] if old[0] in candidates
                        else candidates[0])
            status = 'resolved'
            evidence = [{'candidates': candidates,
                         'picked': provider,
                         'reason': ('kept existing provider'
                                    if provider == old[0]
                                    else 'alphabetically first among '
                                         'enabled assignments')}]
        else:
            provider, status = '', 'unresolved'
            evidence = [{'candidates': [],
                         'reason': f'no enabled assignment of "{dep}"',
                         'knob': 'ModuleAssignment',
                         'action': f'`pol allocate {dep} <instance>`'}]
        edge.provider_instance_name = provider
        edge.status = status
        edge.evidence_json = json.dumps(evidence)
        if (provider, status) != old:
            changed.append({'edge': getattr(edge, 'name', ''),
                            'from': {'provider': old[0],
                                     'status': old[1]},
                            'to': {'provider': provider,
                                   'status': status}})
    return {'ok': True, 'topology': topology_name,
            'edges': len(edges), 'changed': changed}


def graph_payload(manager, topology_name):
    """The graph, each row labelled with where it came from (tpl-2/tpl-6 provenance: self / link / peer (+ peer, at) /
    example / example-edited / other), so the page can mark peer copies and the 2026-07-09 example rows."""
    out = _graph_payload(manager, topology_name)
    if not out.get('ok'):
        return out
    try:
        from topology.topology_example_retire import provenance
        prov = provenance(manager)
    except Exception as exc:  # noqa: BLE001 - labels are a courtesy; the graph never fails for them
        out['provenanceError'] = '%s: %s' % (type(exc).__name__, exc)
        return out
    _observed_machines(manager, topology_name, out)
    for key, cls in (('machines', 'PolariNodeMachine'), ('instances', 'InstanceDefinition'), ('assignments', 'ModuleAssignment'),
                     ('edges', 'ModuleDependencyEdge'), ('connections', 'ServiceConnection')):
        for row in out.get(key) or []:
            if isinstance(row, dict):
                row['provenance'] = (prov.get(cls) or {}).get(row.get('name', ''), {'kind': 'other', 'words': ''})
    return out


def _observed_machines(manager, topology_name, out):
    """An instance whose row names no machine is drawn on the device that reports running it
    (topology.observed_placement): machineName filled, machineSource 'observed'; a declared machine is 'declared'.
    Never raises: the graph is drawn without it."""
    try:
        from topology.observed_placement import placements
        found = placements(_scoped(manager, 'InstanceDefinition', topology_name),
                           _latest_observations(manager, topology_name))
    except Exception as exc:  # noqa: BLE001
        out['observedPlacementError'] = '%s: %s' % (type(exc).__name__, exc)
        return
    for row in out.get('instances') or []:
        if not isinstance(row, dict):
            continue
        if row.get('machineName'):
            row['machineSource'] = 'declared'
            continue
        p = found.get(row.get('name', ''), {})
        if p.get('machine'):
            row.update(machineName=p['machine'], machineSource='observed',
                       observedContainer=p['container'], observedAt=p['observedAt'])
        else:
            row['machineSource'] = ''
            if p.get('candidates'):
                row['observedCandidates'] = p['candidates']


def _graph_payload(manager, topology_name):
    """Everything the Topology tab renders, JSON fields decoded."""
    defs = [r for r in _rows(manager, 'TopologyDefinition')
            if getattr(r, 'name', '') == topology_name]
    if not defs:
        return {'ok': False,
                'error': f'no TopologyDefinition named "{topology_name}"'}
    d = defs[0]

    def machine_dict(m):
        return {'name': getattr(m, 'name', ''),
                'isReal': is_real_machine(m),
                'sshAlias': getattr(m, 'ssh_alias', ''),
                'arch': getattr(m, 'arch', ''),
                'memGb': getattr(m, 'mem_gb', 0.0),
                'roles': _loads(m, 'roles_json', []),
                'swarmRole': getattr(m, 'swarm_role', 'none'),
                'source': getattr(m, 'source', ''),
                'notes': getattr(m, 'notes', ''),
                # res-1: observed device resources (0 = not observed)
                'logicalCpus': getattr(m, 'logical_cpus', 0),
                'physicalCpus': getattr(m, 'physical_cpus', 0),
                'totalRamMb': getattr(m, 'total_ram_mb', 0.0),
                'availableRamMb': getattr(m, 'available_ram_mb', 0.0),
                'totalDiskMb': getattr(m, 'total_disk_mb', 0.0),
                'freeDiskMb': getattr(m, 'free_disk_mb', 0.0),
                'cgroupRamLimitMb':
                    getattr(m, 'cgroup_ram_limit_mb', 0.0),
                'load': _loads(m, 'load_snapshot_json', {}),
                'resourceSource':
                    getattr(m, 'resource_source', 'unknown'),
                'resourceObservedAt':
                    getattr(m, 'resource_observed_at', '')}

    def instance_dict(i):
        return {'name': getattr(i, 'name', ''),
                # tt-14: category + storage identity for the graph
                # (colors, move-target filtering, sqlite visibility).
                'appKind': instance_app_kind(i),
                'isPolari': instance_app_kind(i) == 'polari',
                'storage': instance_storage(i),
                'kind': getattr(i, 'kind', ''),
                'serviceKinds': _loads(i, 'service_kinds_json', []),
                'replicas': getattr(i, 'replicas', 1),
                'envTier': getattr(i, 'env_tier', ''),
                'machineName': getattr(i, 'machine_name', ''),
                'placementConstraint':
                    getattr(i, 'placement_constraint', ''),
                'dbBackend': getattr(i, 'db_backend', ''),
                'cacheBackend': getattr(i, 'cache_backend', ''),
                'blobBackend': getattr(i, 'blob_backend', ''),
                'imageTag': getattr(i, 'image_tag', ''),
                'orchestrationTarget':
                    getattr(i, 'orchestration_target', ''),
                'notes': getattr(i, 'notes', '')}

    # res-4: capacity vs allocated floors per machine (lazy import —
    # absent profiles simply omit the block, never guessed).
    allocations = {}
    try:
        from resources.custom.admission_advisor import node_allocation
        allocations = {name: view.get('allocation', {})
                       for name, view in node_allocation(
                           manager, topology_name).items()}
    except Exception:
        pass

    def machine_with_allocation(m):
        d = machine_dict(m)
        alloc = allocations.get(d['name'])
        if alloc:
            d['allocation'] = alloc
        return d

    return {
        'ok': True,
        'topology': {
            'name': getattr(d, 'name', ''),
            'description': getattr(d, 'description', ''),
            'defaultTarget': getattr(d, 'default_target', ''),
            'status': getattr(d, 'status', ''),
            'isActive': getattr(d, 'is_active', False),
            'validatedAt': getattr(d, 'validated_at', ''),
            'findings': _loads(d, 'validation_findings_json', []),
            'schemaVersion': getattr(d, 'schema_version', '1'),
        },
        'machines': [machine_with_allocation(m) for m in
                     _rows(manager, 'PolariNodeMachine')],
        'instances': [instance_dict(i) for i in
                      _scoped(manager, 'InstanceDefinition',
                              topology_name)],
        'assignments': [
            {'name': getattr(a, 'name', ''),
             'moduleName': getattr(a, 'module_name', ''),
             'instanceName': getattr(a, 'instance_name', ''),
             'state': getattr(a, 'state', ''),
             'notes': getattr(a, 'notes', '')}
            for a in _scoped(manager, 'ModuleAssignment',
                             topology_name)],
        'edges': [
            {'name': getattr(e, 'name', ''),
             'moduleName': getattr(e, 'module_name', ''),
             'consumerInstanceName':
                 getattr(e, 'consumer_instance_name', ''),
             'dependsOnModule': getattr(e, 'depends_on_module', ''),
             'providerInstanceName':
                 getattr(e, 'provider_instance_name', ''),
             'status': getattr(e, 'status', ''),
             # tt-1 designation (topology_module_graph) — dashed
             # transient copies in the revamped renderer.
             'isPrimary': getattr(e, 'is_primary', False),
             'isTransient': getattr(e, 'is_transient', False),
             'evidence': _loads(e, 'evidence_json', [])}
            for e in _scoped(manager, 'ModuleDependencyEdge',
                             topology_name)],
        'connections': [
            {'name': getattr(c, 'name', ''),
             'interconnectKey': getattr(c, 'interconnect_key', ''),
             'fromKind': getattr(c, 'from_kind', ''),
             'toKind': getattr(c, 'to_kind', ''),
             'fromInstanceName':
                 getattr(c, 'from_instance_name', ''),
             'toInstanceName': getattr(c, 'to_instance_name', ''),
             'artifact': getattr(c, 'artifact', ''),
             'notes': getattr(c, 'notes', '')}
            for c in _scoped(manager, 'ServiceConnection',
                             topology_name)],
    }


def _latest_observations(manager, topology_name):
    """Latest TopologyObservation per node (ISO timestamps sort)."""
    latest = {}
    for obs in _rows(manager, 'TopologyObservation'):
        if getattr(obs, 'topology_name', '') != topology_name:
            continue
        node = getattr(obs, 'node_name', '')
        stamp = getattr(obs, 'observed_at', '')
        if node not in latest or stamp > getattr(
                latest[node], 'observed_at', ''):
            latest[node] = obs
    return latest


def _observed_entries(obs):
    """Normalize one observation's services to (name, kinds) pairs.

    Entries may be plain names or reporter dicts {name, service,
    state, image}. The compose/swarm service LABEL resolves to a
    registry kind (directly or via SERVICE_LABEL_ALIASES); the raw
    container name stays as a substring fallback."""
    entries = []
    for s in _loads(obs, 'services_json', []):
        if isinstance(s, dict):
            name = s.get('name', '')
            label = s.get('service', '')
        else:
            name, label = str(s), ''
        kinds = set()
        if label in KNOWN_SERVICE_KINDS:
            kinds.add(label)
        if label in SERVICE_LABEL_ALIASES:
            kinds.add(SERVICE_LABEL_ALIASES[label])
        entries.append((name, kinds))
    return entries


def _holder(obs, instance_name):
    """The container of this observation that is the instance (topology.observed_placement.holds), or ''."""
    try:
        from topology.observed_placement import holds
        return holds(_loads(obs, 'services_json', []), instance_name)
    except Exception:  # noqa: BLE001
        return ''


def _other_layer_prefixes(env=None):
    """Container-name prefixes of the layer below Polari (the isle's own containers: agents, apt, registry, sample
    apps). They are not Polari instances, so the drift check does not list them as unexpected. Knob
    TOPOLOGY_DRIFT_OTHER_LAYER_PREFIXES (comma list; empty = list everything)."""
    import os
    env = os.environ if env is None else env
    raw = env.get('TOPOLOGY_DRIFT_OTHER_LAYER_PREFIXES')
    raw = 'isle-' if raw is None else raw
    return tuple(p.strip() for p in raw.split(',') if p.strip())


def drift_report(manager, topology_name):
    """Desired vs latest observations. Every row carries the
    suggested `pol` command (suggestion, never auto-run).

    Matching prefers the reporter's compose/swarm service labels
    (exact kind or alias); container-name substring is the fallback
    for label-less observations."""
    instances = _scoped(manager, 'InstanceDefinition', topology_name)
    if not instances:
        return {'ok': False,
                'error': f'no instances in topology "{topology_name}"'}
    latest = _latest_observations(manager, topology_name)
    try:
        from topology.observed_placement import placements
        observed_at = placements(instances, latest)
    except Exception:  # noqa: BLE001 - drift is reported without it
        observed_at = {}
    rows = []
    desired_kinds = set()
    claimed = set()                 # (machine, container) pairs an instance was found running as
    layer_prefixes = _other_layer_prefixes()
    for inst in instances:
        machine = getattr(inst, 'machine_name', '')
        iname = getattr(inst, 'name', '')
        kinds = _loads(inst, 'service_kinds_json', [])
        desired_kinds.update(kinds)
        placed = observed_at.get(iname, {})
        if not machine and placed.get('machine'):
            # the row names no machine; the device that reports running it is the one compared
            machine = placed['machine']
        obs = latest.get(machine)
        if obs is None:
            if not machine and placed.get('candidates'):
                why = ('the row names no machine and %d devices report running it (%s): an observation does not '
                       'pick between them' % (len(placed['candidates']), ', '.join(placed['candidates'])))
                cmd = 'name its machine on the Topology page (InstanceDefinition.machine_name)'
            elif not machine:
                why = ('the row names no machine and no device reports running it — desired state cannot be '
                       'compared')
                cmd = 'name its machine on the Topology page, or wait for the device topology reports'
            else:
                why = (f'no TopologyObservation for machine "{machine}" — desired state cannot be compared')
                cmd = 'pol topology report'
            rows.append({
                'kind': 'unobserved', 'subject': iname,
                'machine': machine, 'evidence': why,
                'suggestedCommand': cmd})
            continue
        observed = _observed_entries(obs)
        # a container named for this instance (topology.observed_placement.holds) is the instance running
        named = _holder(obs, iname)
        if named:
            claimed.add((machine, named))
        for kind in kinds:
            if not named and not any(kind in okinds or kind in name
                                     for name, okinds in observed):
                rows.append({
                    'kind': 'missing-service', 'subject': iname,
                    'machine': machine, 'serviceKind': kind,
                    'evidence': f'"{kind}" not among {len(observed)} '
                                f'observed services on "{machine}" at '
                                f'{getattr(obs, "observed_at", "")}',
                    'suggestedCommand': 'pol topology apply --plan'})
    for machine, obs in latest.items():
        for name, okinds in _observed_entries(obs):
            if (machine, name) in claimed or name.startswith(layer_prefixes):
                continue
            if not (okinds & desired_kinds) and not any(
                    kind in name for kind in desired_kinds):
                rows.append({
                    'kind': 'unexpected-service', 'subject': name,
                    'machine': machine,
                    'evidence': f'"{name}" runs on "{machine}" but no '
                                'instance in the topology desires it',
                    'suggestedCommand':
                        'add it to an InstanceDefinition (Topology '
                        'tab) or stop it on the node — your call'})
    rows.extend(suggest_reallocations(manager, topology_name))
    return {'ok': True, 'topology': topology_name,
            'observedNodes': sorted(latest.keys()),
            'inDrift': bool(rows), 'rows': rows}


def suggest_reallocations(manager, topology_name):
    """Evidence-bearing reallocation SUGGESTIONS (top-8) for degraded
    dependency edges — one-click via the named `pol allocate`
    command, never auto-applied.

    An edge goes 'degraded' when provider routing exhausted every
    live candidate (provider_registry stamps the tried-list as
    evidence). The suggestion offers the enabled alternatives, or
    starting the configured provider when it is the only one."""
    rows = []
    enabled = {}
    for asg in _scoped(manager, 'ModuleAssignment', topology_name):
        if getattr(asg, 'state', '') == 'enabled':
            enabled.setdefault(
                getattr(asg, 'module_name', ''), []).append(
                getattr(asg, 'instance_name', ''))
    for edge in _scoped(manager, 'ModuleDependencyEdge',
                        topology_name):
        if getattr(edge, 'status', '') != 'degraded':
            continue
        module = getattr(edge, 'depends_on_module', '')
        provider = getattr(edge, 'provider_instance_name', '')
        alternatives = sorted(i for i in enabled.get(module, [])
                              if i != provider)
        evidence = _loads(edge, 'evidence_json', [])
        if alternatives:
            command = f'pol allocate {module} {alternatives[0]}'
            why = (f'provider "{provider}" is unreachable; '
                   f'"{module}" is also enabled on '
                   f'{alternatives} — moving the edge there is '
                   'one command')
        else:
            command = 'pol topology apply --plan'
            why = (f'provider "{provider}" is unreachable and no '
                   f'alternative instance carries "{module}" — '
                   'bring the provider back up, or '
                   f'`pol allocate {module} <instance>` to place '
                   'it elsewhere first')
        rows.append({
            'kind': 'reallocation-suggested',
            'subject': getattr(edge, 'name', ''),
            'machine': '',
            'evidence': (f'{why}. Routing evidence: '
                         f'{json.dumps(evidence)[:400]}'),
            'suggestedCommand': command})
    # res-4: resource-efficiency signal beyond degraded-only — a
    # single-threaded module holding a big node while a scaling
    # module sits cramped. Lazy import; absent profiles → no rows.
    try:
        from resources.custom.admission_advisor import efficiency_suggestions
        rows.extend(efficiency_suggestions(manager, topology_name))
    except Exception:
        pass
    return rows
