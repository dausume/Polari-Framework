"""
Selftest for resources.custom.installed_tools (iwd-7a).

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.tools_selftest

Stdlib only: a SimpleNamespace manager with plain-dict rows, hand-written manifests, and the two seeded solutions
through the real solution engine. No DB, no falcon, no program is started and no disk is searched.
"""
import json
import os
import types
from unittest.mock import patch

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis

from resources.custom import installed_tools as it
from resources.tools_basis import NodeInstalledTool
from resources.tools_seed import SEED_RESOURCES_TOOL_ANALYSES, SEED_RESOURCES_TOOL_SOLUTIONS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


def _mgr(*nodes):
    return types.SimpleNamespace(objectTables={
        'PolariNodeMachine': {n: types.SimpleNamespace(name=n) for n in nodes},
        'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_RESOURCES_TOOL_ANALYSES},
        'SolutionDefinition': {s['name']: types.SimpleNamespace(**s) for s in SEED_RESOURCES_TOOL_SOLUTIONS}},
        idList=[])


def _rows(mgr):
    return mgr.objectTables.get('NodeInstalledTool') or {}


MANIFESTS = {
    'mechanical': {'requires': {'engines': [
        {'name': 'cad', 'kind': 'worker', 'tile': 'cad-engines'},
        {'name': 'freecad', 'kind': 'system', 'probe': 'freecadcmd'},
        {'name': 'blender', 'kind': 'system', 'probe': 'blender'}]}},
    'hwdigital': {'requires': {'engines': [
        {'name': 'ngspice', 'kind': 'system', 'probe': 'ngspice'},
        {'name': 'numpy', 'kind': 'python', 'probe': 'numpy'},
        {'name': 'noprobe', 'kind': 'system'}]}},
    'computelod': {'requires': {'engines': [{'name': 'ngspice', 'kind': 'system', 'probe': 'ngspice'}]}},
    'plain': {'requires': {}},
    'bare': {},
}

# ---------------------------------------------------------------- the row class and the knob name
check('the row class carries the fields the plan names (tool, device, path, version, how found, last seen)',
      all(f in NodeInstalledTool.__init__.__code__.co_varnames or f in getattr(
          getattr(NodeInstalledTool.__init__, '__wrapped__', NodeInstalledTool.__init__), '__code__').co_varnames
          for f in ('tool', 'node_name', 'program_path', 'version', 'found_by', 'last_seen_at')))
check('knob names: POLARI_BLENDER, POLARI_FREECAD, POLARI_AVR_GCC',
      [it.knob_name(t) for t in ('blender', 'freecad', 'avr-gcc')]
      == ['POLARI_BLENDER', 'POLARI_FREECAD', 'POLARI_AVR_GCC'])

# ---------------------------------------------------------------- which tools the manifests name
wanted = it.tools_wanted(None, manifests=MANIFESTS)
check('wanted: only kind system with a probe, once per tool, sorted',
      wanted['ok'] and [t['tool'] for t in wanted['tools']] == ['blender', 'freecad', 'ngspice']
      and wanted['count'] == 3, str(wanted))
check('wanted: a tool two modules name lists both modules',
      next(t for t in wanted['tools'] if t['tool'] == 'ngspice')['modules'] == ['computelod', 'hwdigital'])
check('wanted: each tool carries its probe, every program name it goes by, and its knob',
      next(t for t in wanted['tools'] if t['tool'] == 'freecad')
      == {'tool': 'freecad', 'probe': 'freecadcmd', 'probes': ['freecadcmd'], 'knob': 'POLARI_FREECAD',
          'modules': ['mechanical']})
one = it.tools_wanted(None, module='mechanical', manifests=MANIFESTS)
check('wanted: one module narrows it', [t['tool'] for t in one['tools']] == ['blender', 'freecad'])
check('wanted: a module without engines gives an empty list, not an error',
      it.tools_wanted(None, module='bare', manifests=MANIFESTS)['tools'] == [])
check('wanted: an unknown module is refused', it.tools_wanted(None, module='nope', manifests=MANIFESTS)['ok'] is False)
clash = it.tools_wanted(None, manifests=dict(MANIFESTS, other={'requires': {'engines': [
    {'name': 'blender', 'kind': 'system', 'probe': 'blender-3.6'}]}}))
check('wanted: one tool with two different probes is a conflict and is left out',
      clash['conflicts'] == [{'tool': 'blender', 'probes': ['blender', 'blender-3.6']}]
      and 'blender' not in [t['tool'] for t in clash['tools']], str(clash))
real = it.tools_wanted(None)
check('wanted: the real manifests on disk name freecad and blender for mechanical, with no conflict',
      real['ok'] and not real['conflicts']
      and {'freecad', 'blender'} <= {t['tool'] for t in real['tools'] if 'mechanical' in t['modules']}, str(real)[:300])

# ---------------------------------------------------------------- keeping a reading
READING = [
    {'tool': 'blender', 'probe': 'blender', 'program_path': '/opt/blender/blender',
     'version': 'Blender 3.6.23\n  build date: x', 'found_by': 'knob'},
    {'tool': 'freecad', 'probe': 'freecadcmd', 'program_path': '', 'version': '', 'found_by': ''},
]
mgr = _mgr('bench-a', 'bench-b')
first = it.record_tools(mgr, node='bench-a', readings=READING, observed_at='2026-12-07T19:00:00+00:00')
check('record: one row per tool, named <tool>@<node>',
      first['ok'] and sorted(_rows(mgr)) == ['blender@bench-a', 'freecad@bench-a'], str(first))
check('record: counts found and missing', (first['found'], first['missing']) == (1, 1))
b = _rows(mgr)['blender@bench-a']
check('record: a found tool keeps path, version on one line, how found and when',
      (b['state'], b['program_path'], b['version'], b['found_by'], b['last_seen_at'], b['node_name'], b['tool'])
      == ('found', '/opt/blender/blender', 'Blender 3.6.23 build date: x', 'knob', '2026-12-07T19:00:00+00:00',
          'bench-a', 'blender'), str(b))
f = _rows(mgr)['freecad@bench-a']
check('record: a tool never seen is missing with no path and no last-seen time',
      (f['state'], f['program_path'], f['last_seen_at'], f['checked_at'])
      == ('missing', '', '', '2026-12-07T19:00:00+00:00'), str(f))
check('record: a reading is never a prior', b['is_prior'] is False and f['is_prior'] is False)

gone = it.record_tools(mgr, node='bench-a', observed_at='2026-12-08T08:00:00+00:00',
                       readings=[{'tool': 'blender', 'probe': 'blender', 'program_path': ''}])
b = _rows(mgr)['blender@bench-a']
check('record: found before and missing now keeps where and when it was last seen',
      gone['ok'] and (b['state'], b['program_path'], b['version'], b['last_seen_at'], b['checked_at'])
      == ('missing', '/opt/blender/blender', 'Blender 3.6.23 build date: x', '2026-12-07T19:00:00+00:00',
          '2026-12-08T08:00:00+00:00'), str(b))
check('record: a second reading updates the row, it does not add one', len(_rows(mgr)) == 2)
back = it.record_tools(mgr, node='bench-a', observed_at='2026-12-09T08:00:00+00:00',
                       readings=[{'tool': 'blender', 'probe': 'blender', 'program_path': '/usr/bin/blender',
                                  'version': 'Blender 4.2', 'found_by': 'path'}])
b = _rows(mgr)['blender@bench-a']
check('record: found again takes the new path, version and time',
      back['ok'] and (b['state'], b['program_path'], b['version'], b['found_by'], b['last_seen_at'])
      == ('found', '/usr/bin/blender', 'Blender 4.2', 'path', '2026-12-09T08:00:00+00:00'), str(b))
other = it.record_tools(mgr, node='bench-b', readings=[{'tool': 'blender', 'probe': 'blender',
                                                         'program_path': '/snap/bin/blender', 'found_by': 'stated'}])
check('record: the same tool on another device is its own row, with the time filled in',
      other['ok'] and len(_rows(mgr)) == 3 and _rows(mgr)['blender@bench-b']['program_path'] == '/snap/bin/blender'
      and _rows(mgr)['blender@bench-b']['last_seen_at'] != '')

# ---------------------------------------------------------------- refusals write nothing
before = json.dumps(_rows(mgr), sort_keys=True)


def refused(label, **kw):
    out = it.record_tools(mgr, **kw)
    check('refused: ' + label, out['ok'] is False and json.dumps(_rows(mgr), sort_keys=True) == before, str(out))
    return out


refused('no node named', readings=READING)
out = refused('a device with no PolariNodeMachine row', node='nowhere', readings=READING)
check('refused: the unknown device is named in the answer', 'nowhere' in out['error'])
refused('no readings', node='bench-a', readings=[])
refused('readings that are not a list', node='bench-a', readings='blender')
refused('a relative program path', node='bench-a',
        readings=[{'tool': 'blender', 'program_path': 'opt/blender', 'found_by': 'path'}])
refused('a path with no word on how it was found', node='bench-a',
        readings=[{'tool': 'blender', 'program_path': '/usr/bin/blender'}])
refused('an unknown way of finding', node='bench-a',
        readings=[{'tool': 'blender', 'program_path': '/usr/bin/blender', 'found_by': 'guess'}])
refused('a tool named twice', node='bench-a',
        readings=[{'tool': 'make', 'program_path': ''}, {'tool': 'make', 'program_path': ''}])
refused('a tool name with "@"', node='bench-a', readings=[{'tool': 'make@x', 'program_path': ''}])
out = refused('one bad reading among good ones stops the whole reading', node='bench-a',
              readings=[{'tool': 'make', 'program_path': '/usr/bin/make', 'found_by': 'path'},
                        {'tool': 'kicad-cli', 'program_path': '/usr/bin/kicad-cli', 'found_by': 'path', 'pth': 'x'}])
check('refused: the answer says which key was not understood', any('pth' in r for r in out.get('refused', [])))

# ---------------------------------------------------------------- the lookup
check('lookup: a tool that is there now, by device',
      (it.installed_tool(mgr, 'blender', node='bench-a') or {}).get('program_path') == '/usr/bin/blender')
check('lookup: a missing tool gives None even though its row exists',
      it.installed_tool(mgr, 'freecad', node='bench-a') is None)
check('lookup: an unknown tool gives None', it.installed_tool(mgr, 'ngspice', node='bench-a') is None)
with patch.dict(os.environ, {'POLARI_MACHINE_NAME': 'bench-b', 'ISLE_HOSTNAME': ''}):
    check('lookup: no device named means the device this instance was told it runs on',
          (it.installed_tool(mgr, 'blender') or {}).get('program_path') == '/snap/bin/blender')
with patch.dict(os.environ, {'POLARI_MACHINE_NAME': '', 'ISLE_HOSTNAME': ''}):
    check('lookup: an instance that was not told its device gives None, never a guess',
          it.installed_tool(mgr, 'blender') is None)

# ---------------------------------------------------------------- the analyses as rows, through the engine
listed = it.tools_recorded(mgr)
check('recorded: every row, by device then tool',
      listed['ok'] and [r['name'] for r in listed['rows']] == ['blender@bench-a', 'freecad@bench-a', 'blender@bench-b']
      and (listed['count'], listed['found']) == (3, 2), str(listed)[:300])
check('recorded: one device narrows it', [r['name'] for r in it.tools_recorded(mgr, node='bench-b')['rows']]
      == ['blender@bench-b'])
check('recorded: a device with no reading yet is an empty list, not an error',
      it.tools_recorded(mgr, node='bench-c') == {'ok': True, 'node': 'bench-c', 'rows': [], 'count': 0, 'found': 0})

check('seed: three analyses, each pointing at a function that exists',
      [a['name'] for a in SEED_RESOURCES_TOOL_ANALYSES]
      == ['resources-tools-wanted', 'resources-tools-record', 'resources-tools-list']
      and all(callable(getattr(it, a['callable_ref'].split(':')[1])) for a in SEED_RESOURCES_TOOL_ANALYSES))
check('seed: three one-call solutions named resources-run-*',
      [s['name'] for s in SEED_RESOURCES_TOOL_SOLUTIONS]
      == ['resources-run-tools-wanted', 'resources-run-tools-record', 'resources-run-tools-list'])
by_name = call_analysis(mgr, 'resources-tools-wanted', {'module': 'mechanical'})
check('analysis by row name: wanted for mechanical names freecad and blender',
      by_name['ok'] and {t['tool'] for t in by_name['tools']} >= {'freecad', 'blender'}
      and by_name['_analysis']['name'] == 'resources-tools-wanted', str(by_name)[:300])


def run(solution, params):
    sol = next(s for s in SEED_RESOURCES_TOOL_SOLUTIONS if s['name'] == solution)
    trace = gb.execute(json.loads(sol['definition']), manager=mgr, params=params)
    return getattr(trace, 'final_return_value', None)


ret = run('resources-run-tools-wanted', {})
check('solution resources-run-tools-wanted with no input returns every tool',
      isinstance(ret, dict) and ret.get('ok') and ret['count'] == real['count'], str(ret)[:300])
ret = run('resources-run-tools-record',
          {'node': 'bench-b', 'readings': [{'tool': 'freecad', 'probe': 'freecadcmd',
                                            'program_path': '/opt/freecad/usr/bin/freecadcmd',
                                            'version': 'FreeCAD 1.1.4', 'found_by': 'stated'}]})
check('solution resources-run-tools-record writes the row and says so',
      isinstance(ret, dict) and ret.get('ok') and ret['found'] == 1
      and _rows(mgr).get('freecad@bench-b', {}).get('version') == 'FreeCAD 1.1.4', str(ret)[:300])
ret = run('resources-run-tools-record', {'node': 'nowhere', 'readings': READING})
check('solution resources-run-tools-record hands a refusal back as ok false',
      isinstance(ret, dict) and ret.get('ok') is False and 'nowhere' in ret.get('error', ''), str(ret)[:300])

ret = run('resources-run-tools-list', {'node': 'bench-b'})
check('solution resources-run-tools-list returns the device\'s rows',
      isinstance(ret, dict) and ret.get('ok') and [r['name'] for r in ret['rows']]
      == ['blender@bench-b', 'freecad@bench-b'], str(ret)[:300])

failed = _results.count(False)
print(f'\n{len(_results) - failed}/{len(_results)} checks passed')
raise SystemExit(1 if failed else 0)
