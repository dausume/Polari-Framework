"""Resumable planning checklist; never a second BOM or completion certificate.

The plan owns references only. Simulation evidence is accepted only through a
caller-supplied trusted resolver; persistence is an audit journal, not a signature.
Review replay uses the existing process state machine. Physical observations are
human attestations and do not imply verified fit, torque, safety or commissioning.
"""
import copy
import hashlib
import json
from . import process

SCHEMA = 'polari.assembly-checklist.v1'
LANES = ('review', 'simulation', 'observation')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                   allow_nan=False).encode()).hexdigest()


def recipe(plan):
    process.require(plan['schema'] == SCHEMA, 'unsupported checklist schema')
    process.require(bool(plan['source_pins']) and bool(plan['variant']), 'source and variant pins required')
    for step in plan['steps']:
        process.require(bool(step['label']) and bool(step['source_refs']), 'step provenance required')
        gates = step.get('simulation_evidence')
        process.require(gates is None or (isinstance(gates, list) and bool(gates)
                        and all(isinstance(g, str) and g for g in gates)
                        and len(gates) == len(set(gates))), 'invalid simulation evidence requirements')
    # These operations mean reviewing instructions, never performing the assembly.
    result = {'schema': process.SCHEMA, 'assembly_ref': plan['assembly_ref'],
              'part_refs': [], 'initial_facts': {}, 'operations': [
                  {'id': s['id'], 'kind': 'inspect', 'requires': s['requires'],
                   'part_refs': [], 'preconditions': {},
                   'effects': {s['id'] + '.reviewed': True}, 'evidence': s['source_refs']}
                  for s in plan['steps']]}
    return process.validate(result)


class Session:
    def __init__(self, plan, evidence_resolver=None):
        self.plan = copy.deepcopy(plan)
        self.recipe = recipe(self.plan)
        self.plan_sha256 = digest(self.plan)
        self.steps = {s['id']: s for s in self.plan['steps']}
        self.events = []
        self.done = {lane: set() for lane in LANES}
        self.evidence_resolver = evidence_resolver

    def _lane(self, lane):
        process.require(lane in LANES, 'unknown checklist lane')

    def status(self, lane='review'):
        self._lane(lane)
        return {name: ('complete' if name in self.done[lane] else
                       'unsupported' if lane == 'simulation' and not s.get('simulation_evidence') else
                       'ready' if set(s['requires']) <= self.done[lane] else 'blocked')
                for name, s in self.steps.items()}

    def complete(self, step_id, lane='review', *, actor, note='', evidence_refs=()):
        self._lane(lane)
        process.require(bool(actor.strip()), 'actor required')
        process.require(self.status(lane).get(step_id) == 'ready', 'step is not ready')
        refs = list(evidence_refs)
        process.require(len(refs) == len(set(refs)), 'duplicate evidence references')
        if lane == 'observation':
            process.require(bool(note.strip()), 'physical observation note required')
        if lane == 'simulation':
            process.require(callable(self.evidence_resolver), 'trusted evidence resolver required')
            required = set(self.steps[step_id]['simulation_evidence'])
            process.require(required <= set(refs), 'required simulation reports missing')
            # Resolver checks actual report content, applicability and model/input
            # hashes, not simply a client-provided verified flag or report filename.
            for ref in refs:
                process.require(self.evidence_resolver(ref, self.plan_sha256, step_id) is True,
                                'evidence rejected or stale')
        self.done[lane].add(step_id)
        self.events.append({'action': 'complete', 'step_id': step_id, 'lane': lane,
                            'actor': actor, 'note': note, 'evidence_refs': refs})

    def reopen(self, step_id, lane='review', *, actor, note):
        self._lane(lane)
        process.require(step_id in self.done[lane], 'step has not been completed')
        process.require(bool(actor.strip()) and bool(note.strip()), 'rework actor and reason required')
        affected = {step_id}
        for name, s in self.steps.items():
            if affected.intersection(s['requires']):
                affected.add(name)
        # Physical rework invalidates all dependent evidence/review assumptions.
        # A review edit alone does not claim that hardware was disassembled.
        lanes = LANES if lane == 'observation' else (lane,)
        for target in lanes:
            self.done[target].difference_update(affected)
        self.events.append({'action': 'reopen', 'step_id': step_id, 'lane': lane,
                            'actor': actor, 'note': note})
        return sorted(affected)

    def snapshot(self):
        selected = [name for name in self.steps if name in self.done['review']]
        return {'schema': SCHEMA, 'plan_sha256': self.plan_sha256,
                'events': copy.deepcopy(self.events),
                'status': {lane: self.status(lane) for lane in LANES},
                'review_replay': process.replay(self.recipe, selected),
                'physical_completion_verified': False}

    @classmethod
    def restore(cls, plan, snapshot, evidence_resolver=None):
        session = cls(plan, evidence_resolver)
        process.require(snapshot['schema'] == SCHEMA, 'unsupported session schema')
        process.require(snapshot['plan_sha256'] == session.plan_sha256, 'plan changed; explicit migration required')
        for event in snapshot['events']:
            event = copy.deepcopy(event)
            action = event.pop('action')
            process.require(action in ('complete', 'reopen'), 'unknown journal action')
            getattr(session, action)(**event)
        # Derived saved status is ignored: recompute from journal and revalidate.
        return session
