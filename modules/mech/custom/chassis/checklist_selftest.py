"""Behavioral tests: joins, persistence, evidence and rework isolation."""
import copy
import json
import unittest
from .checklist import SCHEMA, Session


def specimen():
    return {'schema': SCHEMA, 'assembly_ref': 'synthetic-only', 'variant': 'test',
            'source_pins': {'fixture': 'synthetic-v1'}, 'steps': [
                {'id': name, 'label': name, 'requires': deps,
                 'source_refs': ['synthetic fixture'], 'simulation_evidence': ['report:' + name]}
                for name, deps in [('parts', []), ('left', ['parts']), ('right', ['parts']),
                                   ('join', ['left', 'right']), ('inspect', ['join'])]]}


class ChecklistTests(unittest.TestCase):
    def test_branches_join_and_resume(self):
        s = Session(specimen())
        s.complete('parts', actor='tester')
        s.complete('left', actor='tester')
        with self.assertRaises(ValueError):
            s.complete('join', actor='tester')
        s = Session.restore(specimen(), json.loads(json.dumps(s.snapshot())))
        s.complete('right', actor='tester')
        s.complete('join', actor='tester')
        self.assertEqual(s.status()['inspect'], 'ready')
        self.assertFalse(s.snapshot()['physical_completion_verified'])
        self.assertEqual(s.status('observation')['parts'], 'ready')

    def test_review_does_not_qualify_simulation(self):
        p = specimen(); p['steps'][0]['simulation_evidence'] = None
        s = Session(p); s.complete('parts', actor='tester')
        with self.assertRaises(ValueError):
            s.complete('parts', 'simulation', actor='tester', evidence_refs=['movie.mp4'])

    def test_evidence_fail_closed_and_revalidated_on_restore(self):
        s = Session(specimen())
        with self.assertRaises(ValueError):
            s.complete('parts', 'simulation', actor='tester', evidence_refs=['report:parts'])
        s = Session(specimen(), lambda ref, pin, step: ref == 'report:' + step and pin == s.plan_sha256)
        with self.assertRaises(ValueError):
            s.complete('parts', 'simulation', actor='tester', evidence_refs=['arbitrary'])
        s.complete('parts', 'simulation', actor='tester', evidence_refs=['report:parts'])
        with self.assertRaisesRegex(ValueError, 'stale'):
            Session.restore(specimen(), s.snapshot(), lambda *args: False)

    def test_physical_rework_invalidates_downstream_all_lanes(self):
        s = Session(specimen(), lambda *args: True)
        for lane in ('review', 'simulation', 'observation'):
            for name in s.steps:
                s.complete(name, lane, actor='tester', note='synthetic observation',
                           evidence_refs=['report:' + name] if lane == 'simulation' else [])
        self.assertEqual(s.reopen('left', 'observation', actor='tester', note='remove test module'),
                         ['inspect', 'join', 'left'])
        for lane in ('review', 'simulation', 'observation'):
            self.assertEqual(s.status(lane)['right'], 'complete')
            self.assertEqual(s.status(lane)['join'], 'blocked')
        r = Session.restore(specimen(), s.snapshot(), lambda *args: True)
        self.assertEqual(r.snapshot(), s.snapshot())

    def test_variant_source_change_and_tampered_status(self):
        s = Session(specimen()); p = specimen(); p['variant'] = 'other'
        with self.assertRaisesRegex(ValueError, 'migration'):
            Session.restore(p, s.snapshot())
        p = specimen(); p['source_pins']['fixture'] = 'v2'
        with self.assertRaises(ValueError):
            Session.restore(p, s.snapshot())
        snap = s.snapshot(); snap['status']['review']['join'] = 'complete'
        self.assertEqual(Session.restore(specimen(), snap).status()['join'], 'blocked')

    def test_invalid_graph_and_duplicate_completion(self):
        p = specimen(); p['steps'][0]['requires'] = ['join']
        with self.assertRaises(ValueError):
            Session(p)
        p = specimen(); p['steps'].append(copy.deepcopy(p['steps'][0]))
        with self.assertRaises(ValueError):
            Session(p)
        s = Session(specimen()); s.complete('parts', actor='tester')
        with self.assertRaises(ValueError):
            s.complete('parts', actor='tester')
        with self.assertRaises(ValueError):
            s.complete('parts', 'observation', actor='tester')

    def test_review_rework_keeps_other_lane_records(self):
        s = Session(specimen())
        s.complete('parts', actor='tester')
        s.complete('parts', 'observation', actor='tester', note='test observation')
        s.reopen('parts', actor='tester', note='review again')
        self.assertEqual(s.status('observation')['parts'], 'complete')


if __name__ == '__main__':
    unittest.main()
