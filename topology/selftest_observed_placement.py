"""
Selftest: an instance whose row names no machine is placed on the device that reports running it
(topology.observed_placement), in the graph and in the drift check; a declared machine always wins; two devices
reporting it place it nowhere. The rows are stand-ins shaped like the live topology of 2026-12-10 and the container
names are the ones the three devices ran that day.

Run from polari-framework/:   PYTHONPATH=.:modules python3 topology/selftest_observed_placement.py
"""
import json
import sys
from types import SimpleNamespace as R

from topology import observed_placement as op
from topology.topology_analysis import _observed_machines, drift_report

RES = []
T = 'polari'


def check(label, cond, extra=''):
    RES.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', label, ('  ' + str(extra)) if extra and not cond else ''))


def inst(name, machine, kinds):
    return R(name=name, machine_name=machine, topology_name=T, service_kinds_json=json.dumps(kinds))


def obs(node, containers, at='2026-12-10T12:00:00+00:00'):
    return R(name='%s@%s' % (node, at), node_name=node, topology_name=T, observed_at=at,
             services_json=json.dumps([{'name': n, 'state': 'running', 'image': 'x', 'service': s}
                                       for n, s in containers]))


INSTANCES = [inst('polari', 'isle-core', ['prf-backend']), inst('electronics', '', ['prf-frontend']),
             inst('polari-pol', 'pol-core', ['prf-backend']), inst('board-engines', '', ['prf-engine-worker']),
             inst('esp-engines', '', ['prf-engine-worker'])]
ECON = obs('econ-core', [('isle-esp-engines-twin-door-1', 'twin-door'), ('isle-esp-engines-esp-engines-1', 'esp-engines'),
                         ('isle-board-engines-board-engines-1', 'board-engines'),
                         ('isle-twin-board-engines-twin-door-1', 'twin-door')])
ISLE = obs('isle-core', [('prf-isle-backend', 'backend'), ('prf-electronics-frontend', 'frontend'),
                         ('prf-isle-frontend', 'frontend')])
POL = obs('pol-core', [('polari-node_backend.1.abc', 'backend'), ('polari-node_frontend.1.def', 'frontend'),
                       ('prf-polari-pol-backend', 'backend')])
LATEST = {'econ-core': ECON, 'isle-core': ISLE, 'pol-core': POL}


def mgr(instances, observations):
    return R(objectTables={'InstanceDefinition': {i.name: i for i in instances},
                           'TopologyObservation': {o.name: o for o in observations}})


print('== 1. the matching rule ==')
check('the service label names the instance', op.holds(ECON and json.loads(ECON.services_json), 'esp-engines'))
check('a whole run of the container name\'s parts names it (prf-electronics-frontend)',
      op.holds(json.loads(ISLE.services_json), 'electronics') == 'prf-electronics-frontend')
check('a part of a part does not (\'engine\' is not in \'esp-engines\')', not op.holds(json.loads(ECON.services_json), 'engine'))
check('a different instance whose name shares a part does not (\'board\' alone)',
      op.holds([{'name': 'isle-board-engines-board-engines-1', 'service': 'board-engines'}], 'board-engines-twin') == '')

print('== 2. where each instance is placed ==')
p = op.placements(INSTANCES, LATEST, env={})
check('the two engines are placed on econ-core, from their containers',
      p.get('esp-engines', {}).get('machine') == 'econ-core' and p.get('board-engines', {}).get('machine') == 'econ-core', p)
check('the electronics frontend is placed on isle-core', p.get('electronics', {}).get('machine') == 'isle-core', p)
check('an instance with a declared machine is not looked at', 'polari' not in p and 'polari-pol' not in p)
two = op.placements([inst('electronics', '', ['prf-frontend'])],
                    {'isle-core': ISLE, 'pol-core': obs('pol-core', [('prf-electronics-frontend', 'frontend')])}, env={})
check('two devices report it: placed nowhere, both named', two['electronics'] == {'candidates': ['isle-core', 'pol-core']}, two)
check('no report holds it: not placed', op.placements([inst('scope-engines', '', [])], LATEST, env={}) == {})
check('knob TOPOLOGY_OBSERVED_PLACEMENT=off: nothing placed',
      op.placements(INSTANCES, LATEST, env={'TOPOLOGY_OBSERVED_PLACEMENT': 'off'}) == {})

print('== 3. the graph the Topology page draws ==')
m = mgr(INSTANCES, [ECON, ISLE, POL])
out = {'instances': [{'name': i.name, 'machineName': i.machine_name} for i in INSTANCES]}
_observed_machines(m, T, out)
by = {r['name']: r for r in out['instances']}
check('no instance is left unplaced', all(r['machineName'] for r in out['instances']), out)
check('an observed machine says so, with the container and the time',
      by['esp-engines']['machineSource'] == 'observed' and by['esp-engines']['observedContainer'].endswith('esp-engines-1')
      and by['esp-engines']['observedAt'])
check('a declared machine stays declared', by['polari']['machineName'] == 'isle-core' and by['polari']['machineSource'] == 'declared')
check('the rows themselves are not changed', all(getattr(i, 'machine_name') == ('' if i.name in ('electronics', 'board-engines', 'esp-engines') else i.machine_name) for i in INSTANCES)
      and INSTANCES[1].machine_name == '')

print('== 4. the drift check compares them against the device that runs them ==')
d = drift_report(m, T)
unobs = [r for r in d['rows'] if r['kind'] == 'unobserved']
check('with the three device reports, nothing is "unobserved"', d['ok'] and not unobs, unobs)
d0 = drift_report(mgr(INSTANCES, []), T)
words = {r['subject']: r['evidence'] for r in d0['rows'] if r['kind'] == 'unobserved'}
check('with no reports, an unplaced instance says it names no machine and no device reports it',
      'names no machine and no device reports running it' in words.get('esp-engines', ''), words)
check('... and a placed one still says its machine has no observation',
      words.get('polari', '').startswith('no TopologyObservation for machine "isle-core"'), words)

print('== 5. the drift check: the instance\'s own container is neither missing nor unexpected; the isle layer is not listed ==')
ECON2 = obs('econ-core', json.loads(ECON.services_json) and [('isle-esp-engines-esp-engines-1', 'esp-engines'),
                                                             ('isle-board-engines-board-engines-1', 'board-engines'),
                                                             ('isle-remote-agent', ''), ('stray-thing', '')])
d5 = drift_report(mgr(INSTANCES, [ECON2, ISLE, POL]), T)
kinds = [(r['kind'], r['subject']) for r in d5['rows']]
check('the engines are not "missing" although their kind (prf-engine-worker) is not the container label',
      not [k for k in kinds if k[0] == 'missing-service' and k[1] in ('esp-engines', 'board-engines')], kinds)
check('their containers are not "unexpected"', not [k for k in kinds if k[0] == 'unexpected-service' and 'engines' in k[1]], kinds)
check('an isle-layer container (isle-remote-agent) is not listed', ('unexpected-service', 'isle-remote-agent') not in kinds, kinds)
check('a container nothing names is still listed as unexpected', ('unexpected-service', 'stray-thing') in kinds, kinds)
from topology.topology_analysis import _other_layer_prefixes
check('knob TOPOLOGY_DRIFT_OTHER_LAYER_PREFIXES: empty lists everything, a list replaces the default',
      _other_layer_prefixes({'TOPOLOGY_DRIFT_OTHER_LAYER_PREFIXES': ''}) == ()
      and _other_layer_prefixes({'TOPOLOGY_DRIFT_OTHER_LAYER_PREFIXES': 'isle-, codex-'}) == ('isle-', 'codex-')
      and _other_layer_prefixes({}) == ('isle-',))

print('\n%d/%d checks passed' % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
