"""Assembly workflow tree + dependency DAG over canonical part references.

Tree containment groups work, not BOM ownership. Cross-branch prerequisites stay
in the checklist DAG. Completion is derived from steps, never a mutable checkbox
on a parent; prepared and installed are distinct milestones in each evidence lane.
"""
import copy
from .checklist import Session, LANES, digest
from .process import require

SCHEMA = 'polari.assembly-workflow-tree.v1'


def validate(tree, plan):
    require(tree['schema'] == SCHEMA, 'unsupported assembly tree')
    require(tree['plan_sha256'] == digest(plan), 'tree plan pin mismatch')
    session = Session(plan)
    nodes = {n['id']: n for n in tree['nodes']}
    require(len(nodes) == len(tree['nodes']), 'duplicate tree node')
    require(tree['root_ref'] in nodes, 'missing tree root')
    visited, owned_steps = set(), set()
    ancestors = {}
    for ref, step in session.steps.items():
        ancestors[ref] = {ref}.union(*(ancestors[dep] for dep in step['requires']))

    def walk(ref):
        require(ref in nodes and ref not in visited, 'unknown, cyclic or shared tree child')
        visited.add(ref)
        node = nodes[ref]
        local = node['step_refs']
        require(len(local) == len(set(local)), 'duplicate local step')
        require(set(local) <= set(session.steps), 'unknown tree step')
        require(not owned_steps.intersection(local), 'step belongs to multiple tree nodes')
        owned_steps.update(local)
        subtree = set(local)
        for child in node['children']:
            subtree.update(walk(child))
        require(bool(subtree), 'empty workflow node')
        prepared = node.get('prepared_step_ref')
        installed = node.get('installed_step_refs', [])
        require(len(installed) == len(set(installed)), 'duplicate installation step')
        if prepared:
            require(prepared in subtree, 'preparation gate outside node subtree')
        require(set(installed) <= set(session.steps), 'unknown installation step')
        for target in installed:
            require(prepared and target != prepared and prepared in ancestors[target],
                    'installation must depend on preparation')
        return subtree

    walk(tree['root_ref'])
    require(visited == set(nodes), 'unreachable tree nodes')
    require(owned_steps == set(session.steps), 'tree does not cover every plan step exactly once')
    return tree


class AssemblyRun:
    def __init__(self, tree, plan, *, run_id, evidence_resolver=None):
        require(isinstance(run_id, str) and bool(run_id.strip()), 'build run identity required')
        validate(tree, plan)
        self.tree = copy.deepcopy(tree)
        self.run_id = run_id
        self.session = Session(plan, evidence_resolver)
        self.nodes = {n['id']: n for n in self.tree['nodes']}

    def complete(self, *args, **kwargs):
        return self.session.complete(*args, **kwargs)

    def reopen(self, *args, **kwargs):
        return self.session.reopen(*args, **kwargs)

    def progress(self, lane='review'):
        require(lane in LANES, 'unknown progress lane')
        statuses = self.session.status(lane)
        done = self.session.done[lane]
        result = {}

        def walk(ref):
            node = self.nodes[ref]
            steps = set(node['step_refs'])
            for child in node['children']:
                steps.update(walk(child))
            completed = steps & done
            ready = sorted(s for s in steps if statuses[s] == 'ready')
            state = ('complete' if completed == steps else 'in_progress' if completed else
                     'ready' if ready else 'unsupported' if lane == 'simulation' and
                     all(statuses[s] == 'unsupported' for s in steps) else 'blocked')
            prepared = node.get('prepared_step_ref')
            installed = node.get('installed_step_refs', [])
            result[ref] = {'state': state, 'completed_steps': len(completed),
                           'total_steps': len(steps), 'next_step_refs': ready,
                           'prepared': (prepared in done) if prepared else None,
                           'installed': all(s in done for s in installed) if installed else None,
                           'blocking_dependencies': sorted({d for s in steps if s not in done
                                                           for d in self.session.steps[s]['requires'] if d not in done}),
                           'physical_completion_verified': False}
            return steps
        walk(self.tree['root_ref'])
        return result

    def snapshot(self):
        return {'schema': SCHEMA, 'run_id': self.run_id, 'tree_sha256': digest(self.tree),
                'session': self.session.snapshot(),
                'progress': {lane: self.progress(lane) for lane in LANES},
                'physical_completion_verified': False}

    @classmethod
    def restore(cls, tree, plan, snapshot, evidence_resolver=None):
        require(snapshot['schema'] == SCHEMA, 'unsupported build snapshot')
        require(snapshot['tree_sha256'] == digest(tree), 'tree changed; explicit migration required')
        run = cls(tree, plan, run_id=snapshot['run_id'], evidence_resolver=evidence_resolver)
        run.session = Session.restore(plan, snapshot['session'], evidence_resolver)
        return run
