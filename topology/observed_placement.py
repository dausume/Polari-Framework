"""
@module topology.observed_placement

Where an instance runs, when its row does not say: read from what the devices report (TopologyObservation rows, posted
by each device's isle topology report after an update and on every change). An instance row made from a binding
(tpl-1) or copied from a peer (tpl-2) has no machine_name, so the Topology page drew it under "unplaced" although it
runs on a known device.

The rule (nothing is written, a declared machine always wins):
  - only an instance whose machine_name is empty
  - a device's latest observation holds it when one of its containers has the instance's name as its compose/swarm
    service label, or as a whole run of the container name's parts ('esp-engines' in
    'isle-esp-engines-esp-engines-1', 'electronics' in 'prf-electronics-frontend'; parts split on - _ .)
  - exactly one device holds it: that device, labelled 'observed'. Several devices: none, and the candidates are named
    (an observation never picks between two)

Knob: TOPOLOGY_OBSERVED_PLACEMENT=off (environment) turns the rule off; every empty machine stays unplaced.

@consumers topology.topology_analysis (graph_payload, drift_report), topology.selftest_observed_placement
"""
import json
import os
import re


def _parts(text):
    return [p for p in re.split(r'[-_.]+', str(text or '').lower()) if p]


def _has_run(parts, run):
    n = len(run)
    return bool(n) and any(parts[i:i + n] == run for i in range(len(parts) - n + 1))


def holds(services, instance_name):
    """Does one observation's service list hold this instance? -> the container that does, or ''."""
    run = _parts(instance_name)
    pairs = [(s.get('name', ''), s.get('service', '')) if isinstance(s, dict) else (str(s), '') for s in services or []]
    for name, label in pairs:                      # the service label names it exactly: the best evidence
        if label and label == instance_name:
            return name or label
    for name, _label in pairs:
        if _has_run(_parts(name), run):
            return name
    return ''


def _services(obs):
    try:
        return json.loads(getattr(obs, 'services_json', '') or '[]')
    except ValueError:
        return []


def enabled(env=None):
    env = os.environ if env is None else env
    return (env.get('TOPOLOGY_OBSERVED_PLACEMENT') or 'on').strip() != 'off'


def placements(instances, latest, env=None):
    """{instance name: {machine, container, observedAt} | {candidates: [...]}} for the instances whose row names no
    machine. `latest` is {node: its latest TopologyObservation}."""
    out = {}
    if not enabled(env):
        return out
    for inst in instances:
        if getattr(inst, 'machine_name', ''):
            continue
        name = getattr(inst, 'name', '')
        found = {}
        for node, obs in (latest or {}).items():
            container = holds(_services(obs), name)
            if container:
                found[node] = (container, getattr(obs, 'observed_at', ''))
        if len(found) == 1:
            node, (container, at) = next(iter(found.items()))
            out[name] = {'machine': node, 'container': container, 'observedAt': at}
        elif found:
            out[name] = {'candidates': sorted(found)}
    return out
