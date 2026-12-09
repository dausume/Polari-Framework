"""
@module resources.custom.installed_tools

Installed tools per device (iwd-7a, ISLE_WIDE_DEPLOY_PLAN section 9): which programs the manifests name, the rows
that say where each one is on a device, and the lookup code uses to find one.

A backend in a container cannot see the device's own programs. So the LOOK happens on the device (the `pol` CLI
runs there) and this module only keeps what was read: it never searches a disk and never starts a program.

  tools_wanted(manager, module='')              the programs manifests name (requires.engines, kind 'system')
  record_tools(manager, node, readings, ...)    a reading taken on a device -> NodeInstalledTool rows
  tools_recorded(manager, node='')              the rows as they stand, for one device or for all
  installed_tool(manager, tool, node='')        the row of a tool that is there now, or None

Code that needs a program asks custom/tool_lookup.program_for (row, then knob, then PATH), never this table itself.

The first three are analyses (AnalysisDefinition rows in tools_seed) run through the generic solution door.
"""
from datetime import datetime, timezone
import os
from types import SimpleNamespace

from resources.objects.inventory.NodeInstalledTool import NodeInstalledTool

FOUND_BY = ('path', 'knob', 'stated')
STATES = ('found', 'missing')
#: what a reading may carry; anything else in it is refused, so a typing mistake is not silently dropped
READING_KEYS = ('tool', 'probe', 'program_path', 'version', 'found_by', 'notes')
_VERSION_MAX = 160


def knob_name(tool):
    """The environment knob that names a tool's program on a device: POLARI_<TOOL> (POLARI_BLENDER, POLARI_FREECAD,
    POLARI_AVR_GCC). The CLI reads it when it looks; a person sets it, nothing sets it for them."""
    return 'POLARI_' + ''.join(c if c.isalnum() else '_' for c in str(tool)).upper()


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _table(manager, cls_name):
    tables = getattr(manager, 'objectTables', None)
    if tables is None:
        tables = {}
        manager.objectTables = tables
    return tables.setdefault(cls_name, {})


def _save(manager, fields):
    """Create or update one row the Polari way (constructed with manager=, or set through its attributes). A
    SimpleNamespace stub manager (selftests) keeps plain dicts."""
    table = _table(manager, NodeInstalledTool.__name__)
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):
            row = dict(fields)
            table[fields['name']] = row
        else:
            row = NodeInstalledTool(manager=manager, **fields)
    else:
        for k, v in fields.items():
            if isinstance(row, dict):
                row[k] = v
            else:
                setattr(row, k, v)
    return row


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _now():
    return datetime.now(timezone.utc).isoformat()


def _manifests():
    from moduleService import manifests
    return manifests.all_manifests()


def tools_wanted(manager, module='', manifests=None):
    """The programs the manifests name: every requires.engines entry of kind 'system' that has a probe, once per
    tool, with the modules that name it. `module` narrows it to one module. `probes` is every name the program
    goes by, in order: the probe, then the entry's optional `probe_also` list (FreeCAD's snap calls freecadcmd
    `freecad.cmd`). A tool named with two different probes is reported under `conflicts` and left out, so nobody
    looks for the wrong program."""
    module = str(module or '').strip()
    found = _manifests() if manifests is None else manifests
    if module and module not in found:
        return {'ok': False, 'error': 'no module named "%s" has a manifest' % module}
    by_tool, conflicts = {}, {}
    for pkg in sorted(found):
        if module and pkg != module:
            continue
        for engine in ((found[pkg] or {}).get('requires') or {}).get('engines') or []:
            if not isinstance(engine, dict) or engine.get('kind') != 'system':
                continue
            tool, probe = str(engine.get('name') or '').strip(), str(engine.get('probe') or '').strip()
            if not tool or not probe:
                continue
            entry = by_tool.setdefault(tool, {'tool': tool, 'probe': probe, 'probes': [probe],
                                              'knob': knob_name(tool), 'modules': []})
            also = engine.get('probe_also')
            for other in (also if isinstance(also, list) else []):
                if isinstance(other, str) and other.strip() and other.strip() not in entry['probes']:
                    entry['probes'].append(other.strip())
            if entry['probe'] != probe:
                conflicts.setdefault(tool, sorted({entry['probe']}))
                conflicts[tool] = sorted(set(conflicts[tool]) | {probe})
            if pkg not in entry['modules']:
                entry['modules'].append(pkg)
    tools = [by_tool[t] for t in sorted(by_tool) if t not in conflicts]
    return {'ok': True, 'module': module, 'tools': tools, 'count': len(tools),
            'conflicts': [{'tool': t, 'probes': p} for t, p in sorted(conflicts.items())]}


def _node_known(manager, node):
    rows = (getattr(manager, 'objectTables', None) or {}).get('PolariNodeMachine') or {}
    return any(_g(r, 'name') == node for r in rows.values())


def _check_reading(reading):
    """One reading, checked. Returns (fields, '') or (None, why it is refused)."""
    if not isinstance(reading, dict):
        return None, 'a reading must be an object'
    extra = sorted(set(reading) - set(READING_KEYS))
    if extra:
        return None, 'unknown key(s): %s' % ', '.join(extra)
    tool = str(reading.get('tool') or '').strip()
    if not tool or '@' in tool or any(c.isspace() for c in tool):
        return None, 'a reading needs a tool name without spaces or "@"'
    path = str(reading.get('program_path') or '').strip()
    found_by = str(reading.get('found_by') or '').strip()
    if path:
        if not os.path.isabs(path):
            return None, '%s: the program path must be absolute, got "%s"' % (tool, path)
        if found_by not in FOUND_BY:
            return None, '%s: found_by must be one of %s' % (tool, ', '.join(FOUND_BY))
    version = ' '.join(str(reading.get('version') or '').split())[:_VERSION_MAX]
    return {'tool': tool, 'probe': str(reading.get('probe') or '').strip(), 'program_path': path,
            'version': version, 'found_by': found_by if path else '',
            'notes': str(reading.get('notes') or '').strip()}, ''


def record_tools(manager, node='', readings=None, observed_at=''):
    """Keep a reading that was taken ON a device. `readings` is a list of {tool, probe, program_path, version,
    found_by}; an empty program_path says the tool was looked for and is not there. Nothing is written unless
    every reading is good and the node has a PolariNodeMachine row. A tool that was found before and is missing
    now keeps where and when it was last seen."""
    node = str(node or '').strip()
    if not node:
        return {'ok': False, 'error': 'which device the reading is from must be named (node)'}
    if not _node_known(manager, node):
        return {'ok': False, 'node': node, 'error': 'no PolariNodeMachine row named "%s"' % node}
    if not isinstance(readings, (list, tuple)) or not readings:
        return {'ok': False, 'node': node, 'error': 'readings must be a list with at least one reading'}
    checked, refused, seen = [], [], set()
    for reading in readings:
        fields, why = _check_reading(reading)
        if fields is not None and fields['tool'] in seen:
            fields, why = None, '%s: named twice in one reading' % fields['tool']
        if fields is None:
            refused.append(why)
            continue
        seen.add(fields['tool'])
        checked.append(fields)
    if refused:
        return {'ok': False, 'node': node, 'error': 'the reading was refused, nothing was written', 'refused': refused}
    when = str(observed_at or '').strip() or _now()
    table = _table(manager, NodeInstalledTool.__name__)
    out = []
    for fields in checked:
        name = '%s@%s' % (fields['tool'], node)
        if fields['program_path']:
            row = dict(fields, name=name, node_name=node, state='found', last_seen_at=when, checked_at=when,
                       is_prior=False)
        else:
            before = next((r for r in table.values() if _g(r, 'name') == name), None)
            row = dict(name=name, tool=fields['tool'], node_name=node, probe=fields['probe'], state='missing',
                       program_path=_g(before, 'program_path', '') if before is not None else '',
                       version=_g(before, 'version', '') if before is not None else '',
                       found_by=_g(before, 'found_by', '') if before is not None else '',
                       last_seen_at=_g(before, 'last_seen_at', '') if before is not None else '',
                       checked_at=when, is_prior=False, notes=fields['notes'])
        _save(manager, row)
        out.append({k: row[k] for k in ('name', 'tool', 'state', 'program_path', 'version', 'found_by',
                                        'last_seen_at')})
    _persist(manager, 'resources-tools-record')
    return {'ok': True, 'node': node, 'checked_at': when, 'rows': out,
            'found': sum(1 for r in out if r['state'] == 'found'),
            'missing': sum(1 for r in out if r['state'] == 'missing')}


ROW_KEYS = ('name', 'tool', 'node_name', 'state', 'program_path', 'version', 'found_by', 'probe', 'last_seen_at',
            'checked_at', 'notes')


def tools_recorded(manager, node=''):
    """The NodeInstalledTool rows as they stand, by device then tool. `node` narrows it to one device; a device
    with no reading yet gives an empty list (that is an answer, not an error)."""
    node = str(node or '').strip()
    rows = [{k: _g(r, k, '') for k in ROW_KEYS} for r in _table(manager, NodeInstalledTool.__name__).values()
            if not node or _g(r, 'node_name') == node]
    rows.sort(key=lambda r: (r['node_name'], r['tool']))
    return {'ok': True, 'node': node, 'rows': rows, 'count': len(rows),
            'found': sum(1 for r in rows if r['state'] == 'found')}


def this_node():
    """The device this instance runs on, as the instance was told (POLARI_MACHINE_NAME / ISLE_HOSTNAME); '' when
    it was not told. Never guessed from the container's own hostname."""
    from topology.topology_self import machine_name
    return machine_name()


def installed_tool(manager, tool, node=''):
    """The row of a tool that is on a device NOW (state 'found'), as a plain dict, or None. `node` '' means the
    device this instance runs on. Code that needs a program asks here first, then a knob, then the PATH (iwd-7b)."""
    node = str(node or '').strip() or this_node()
    if not node:
        return None
    name = '%s@%s' % (str(tool or '').strip(), node)
    for row in _table(manager, NodeInstalledTool.__name__).values():
        if _g(row, 'name') == name and _g(row, 'state') == 'found' and _g(row, 'program_path'):
            keys = ('name', 'tool', 'node_name', 'program_path', 'version', 'found_by', 'last_seen_at')
            return {k: _g(row, k, '') for k in keys}
    return None
