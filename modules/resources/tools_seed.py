"""
@module resources.tools_seed

Installed tools per device (iwd-7a): the three analyses as AnalysisDefinition rows, each with a one-call
SolutionDefinition (DirectInvocation -> AnalysisCall -> ReturnValue), so the CLI runs them through the generic
/executeSolutionStepped door and no route is written by hand.

  resources-tools-wanted  -> solution resources-run-tools-wanted  (custom/installed_tools.tools_wanted)
  resources-tools-record  -> solution resources-run-tools-record  (custom/installed_tools.record_tools)
  resources-tools-list    -> solution resources-run-tools-list    (custom/installed_tools.tools_recorded)

No NodeInstalledTool row is seeded: a row is a reading from a device, never an assumption.
"""
import json

from polariNoCode import graph_builder as gb

_ANALYSES = (
    ('resources-tools-wanted', 'tools_wanted', {'module': 'One module id; empty = every module with a manifest'},
     'The programs the manifests name (requires.engines of kind system, with a probe), once per tool, with the '
     'modules that name each one and the knob that can point at it.'),
    ('resources-tools-record', 'record_tools',
     {'node': 'PolariNodeMachine name of the device the reading is from',
      'readings': 'List of {tool, probe, program_path, version, found_by}; empty program_path = not there',
      'observed_at': 'ISO time of the look; empty = now'},
     'Keep a reading of installed programs taken on a device as NodeInstalledTool rows. Refuses an unknown '
     'device and writes nothing unless every reading is good.'),
    ('resources-tools-list', 'tools_recorded', {'node': 'One PolariNodeMachine name; empty = every device'},
     'The NodeInstalledTool rows as they stand, by device then tool. Reads only.'),
)


def _analysis(name, fn, params, description):
    return dict(name=name, domain='resources', callable_ref='resources.custom.installed_tools:' + fn,
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-installed-tools-v1',
                notes='Reads manifests and writes NodeInstalledTool rows only; never searches a disk or starts a '
                      'program (the look is the CLI\'s, on the device).')


def _solution(analysis_name, params, description):
    name = analysis_name.replace('resources-', 'resources-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall',
                {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                 'resultVariable': 'result'},
                outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': meaning} for p, meaning in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis dict (ok, ..., _analysis provenance)'}],
                'executionRights': 'invoker'}),
            'category': ''}


SEED_RESOURCES_TOOL_ANALYSES = [_analysis(n, fn, p, d) for n, fn, p, d in _ANALYSES]
SEED_RESOURCES_TOOL_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]
