"""Fixed-policy refusals, snapshot integrity and generic run creation."""
import contextlib
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mech.custom.belt_search import belt_search_policy, prepare_belt_search, _prepare, execute_belt_search, _digest, _evaluate_candidate, _execution_policy
from mech.mech_belt_basis import MechBeltSearchRun
from mech import mech_belt_selftest as belt_tests
from mech.mech_belt_seed import SEED_BELT_SOLUTIONS
from polariNoCode import graph_builder as gb
from scoring.objects.scoring.ScoreTerm import ScoreTerm
from scoring.objects.score_concept.ScoreConcept import ScoreConcept


class SearchPreparationTests(unittest.TestCase):
    def setUp(self):
        fixture = belt_tests.EndlessBeltTests()
        fixture.setUp()
        self.manager = fixture.manager
        self.term = ScoreTerm(name='test-ratio', unit='1', normalization_json='{"method":"min-max","min":1,"max":2}',
                              provenance_id='synthetic-policy-only')
        self.concept = ScoreConcept(name='test-policy', levelize=False,
                                    term_weights_json='[{"term":"test-ratio","weight":1}]')
        self.spec = SimpleNamespace(name='test-search', revision='v1', definition_ref='test-drive',
            score_concept_ref='test-policy', score_revision='test-policy-v1', policy_provenance='test-only',
            candidate_domains_json=json.dumps({'driver':[fixture.params['driver']],
                'driven':[fixture.params['driver'],fixture.params['driven']], 'belt':[fixture.endless['belt']]}),
            duty_cases_json='[]', required_checks_json='[]', budget=1)
        self.manager.objectTables.update({
            'MechBeltDriveDefinition': {'drive':SimpleNamespace(name='test-drive',revision='v1',**fixture.endless)},
            'MechBeltSearchSpec': {'spec':self.spec},
            'ScoreTerm': {'term':self.term}, 'ScoreConcept': {'concept':self.concept}})

    def audit(self):
        return belt_search_policy(self.manager, specification='test-search')

    def test_fixed_policy_and_refusals(self):
        self.assertTrue(self.audit()['ok'])
        for row, field, bad in (
            (self.concept,'levelize',True), (self.concept,'levelize','false'),
            (self.concept,'aggregation','sum'),
            (self.concept,'subject_names_json','["other"]'),
            (self.concept,'term_weights_json','[]'),
            (self.concept,'term_weights_json','[{"concept":"child","weight":1}]'),
            (self.concept,'term_weights_json','[{"term":"test-ratio","weight":true}]'),
            (self.concept,'term_weights_json','[{"term":"test-ratio","weight":-1}]'),
            (self.concept,'term_weights_json','[{"term":"test-ratio","weight":1},{"term":"test-ratio","weight":1}]'),
            (self.term,'normalization_json','{"method":"min-max-auto"}'),
            (self.term,'normalization_json','{"method":"min-max","min":1,"max":1}'),
            (self.term,'normalization_json','{"method":"min-max","min":0,"max":NaN}'),
            (self.term,'provenance_id',''), (self.spec,'policy_provenance',''),
        ):
            before = getattr(row,field)
            with self.subTest(field=field,bad=bad):
                setattr(row,field,bad)
                self.assertFalse(self.audit()['ok'])
                setattr(row,field,before)

    def test_context_closure_and_cycles(self):
        self.concept.required_context_names_json='["child"]'
        self.manager.objectTables['ScoreContext'] = {
            'child':SimpleNamespace(name='child',parent_name='root',value_json='{}'),
            'root':SimpleNamespace(name='root',parent_name='',value_json='{}')}
        self.assertEqual(len(self.audit()['policy_snapshot']['contexts']),2)
        self.manager.objectTables['ScoreContext']['root'].parent_name='child'
        self.assertFalse(self.audit()['ok'])

    def test_domain_coverage_and_snapshot(self):
        frozen = _prepare(self.manager,'test-search')
        self.assertEqual(frozen['domain_size'],2)
        self.assertEqual(frozen['budget'],1) # budget never truncates domain size
        self.term.normalization_json='{"method":"min-max","min":1,"max":3}'
        self.assertNotEqual(frozen,_prepare(self.manager,'test-search'))
        self.assertIn('"max":2', frozen['policy']['terms'][0]['normalization_json'])
        for bad in ('{}','{"driver":[],"driven":[],"belt":[]}',
                    '{"driver":["missing"],"driven":["missing"],"belt":["missing"]}'):
            self.spec.candidate_domains_json=bad
            result=prepare_belt_search(self.manager,specification='test-search',run='new')
            self.assertFalse(result['ok'])
        self.assertNotIn('MechBeltSearchRun',self.manager.objectTables)

    def test_tree_run_dispatch_idempotence_and_edit_detection(self):
        from objectTreeManagerDecorators import managerObject
        with contextlib.redirect_stdout(io.StringIO()), patch('polariApiServer.persist_debounce.schedule_persist') as persist:
            manager=managerObject(hasServer=False,hasDB=False)
            manager.objectTables.update(self.manager.objectTables)
            solution=next(s for s in SEED_BELT_SOLUTIONS if s['name']=='mech-run-prepare-belt-search')
            self.spec.metric_bindings_json = '{"test-ratio":{"metric":"ratio","transform":"identity"}}'
            params={'specification':'test-search','run':'test-run'}
            result=gb.execute(json.loads(solution['definition']),manager=manager,params=params).final_return_value
            self.assertTrue(result['ok'],result)
            self.assertTrue(result['created'])
            persist.assert_called_once()
            row=next(iter(manager.objectTables['MechBeltSearchRun'].values()))
            self.assertIsInstance(row,MechBeltSearchRun)
            self.assertEqual(row.evaluated_count,0)
            self.assertEqual(row.state,'prepared')
            frozen=row.snapshot_json
            payload=manager.getJSONdictForClass(passedInstances=[row])[0]['data'][0]
            restored=MechBeltSearchRun(name=payload['name'],snapshot_json=payload['snapshot_json'],
                                       input_revision=payload['input_revision'])
            self.assertEqual(restored.snapshot_json,frozen)
            self.assertFalse(prepare_belt_search(manager,**params)['created'])
            execution = execute_belt_search(manager, run='test-run')
            self.assertTrue(execution['ok'], execution)
            payload = manager.getJSONdictForClass(passedInstances=[row])[0]['data'][0]
            self.assertEqual(payload['evaluated_count'], 1)
            self.assertEqual(_digest(json.loads(payload['results_json'])), payload['results_revision'])
            self.assertIn('ContextualizedValue', json.loads(payload['results_json'])[0]['scoring_rows'])
            self.term.normalization_json='{"method":"min-max","min":0,"max":4}'
            self.assertFalse(prepare_belt_search(manager,**params)['ok'])
            self.assertEqual(row.snapshot_json,frozen)
            self.term.normalization_json='{"method":"min-max","min":1,"max":2}'
            row.snapshot_json='{}'
            self.assertFalse(prepare_belt_search(manager,**params)['ok'])


class SearchExecutionTests(unittest.TestCase):
    def setUp(self):
        SearchPreparationTests.setUp(self)
        self.spec.metric_bindings_json = '{"test-ratio":{"metric":"ratio","transform":"identity"}}'
        self.spec.budget = 2

    def saved_run(self):
        snapshot = _prepare(self.manager, 'test-search')
        row = MechBeltSearchRun(name='run', snapshot_json=json.dumps(snapshot),
                               input_revision=_digest(snapshot), domain_size=snapshot['domain_size'])
        self.manager.objectTables['MechBeltSearchRun'] = {'run': row}
        return row

    def execute(self, **kwargs):
        return execute_belt_search(self.manager, run='run', **kwargs)

    def test_resume_and_best_is_not_first(self):
        row = self.saved_run()
        first = self.execute()
        self.assertTrue(first['ok'], first)
        self.assertEqual(first['best_evaluated_candidate']['index'], 0)
        self.assertFalse(first['exhaustive'])
        self.assertEqual(first['stop_reason'], 'batch_complete')
        # Reload between batches using only persisted constructor fields.
        row = MechBeltSearchRun(name='run', snapshot_json=row.snapshot_json,
            input_revision=row.input_revision, results_json=row.results_json,
            results_revision=row.results_revision, evaluated_count=row.evaluated_count)
        self.manager.objectTables['MechBeltSearchRun']['run'] = row
        # Live catalogue and policy mutations cannot influence frozen execution.
        self.manager.objectTables['MechPartVariant'].clear()
        self.term.normalization_json = '{"method":"min-max","min":0,"max":100}'
        second = self.execute()
        self.assertTrue(second['ok'], second)
        self.assertEqual(second['provisional_ranking'], [1, 0])
        self.assertAlmostEqual(second['best_evaluated_candidate']['score'], .25)
        self.assertEqual(second['stop_reason'], 'domain_exhausted')
        self.assertEqual(second['qualified_candidates'], [])
        self.assertFalse(second['physical_completion_verified'])
        results = row.results_json
        self.assertEqual(self.execute()['evaluated_count'], 2)
        self.assertEqual(row.results_json, results)
        # Reconstruction models ordinary constructor-field reload, without DB I/O.
        restored = MechBeltSearchRun(name='run', snapshot_json=row.snapshot_json,
            input_revision=row.input_revision, results_json=row.results_json,
            results_revision=row.results_revision, evaluated_count=row.evaluated_count)
        self.manager.objectTables['MechBeltSearchRun']['run'] = restored
        self.assertEqual(self.execute()['provisional_ranking'], [1, 0])

    def test_budget_and_gate_failure_cannot_be_outscored(self):
        self.spec.budget = 1
        self.saved_run()
        result = self.execute(batch_size=100)
        self.assertEqual(result['evaluated_count'], 1)
        self.assertEqual(result['domain_size'], 2)
        self.assertEqual(result['stop_reason'], 'budget_exhausted')
        self.assertFalse(result['exhaustive'])
        self.spec.budget = 2
        self.spec.required_checks_json = json.dumps([
            {'name':'ratio-limit','metric':'ratio','unit':'1','max':1.1,'provenance':'test-only'},
            {'name':'capacity','metric':'belt_tension_capacity_n','unit':'N','min':10,'provenance':'test-only'}])
        row = self.saved_run()
        result = self.execute(batch_size=2)
        self.assertEqual(result['failed_candidates'], [1])
        self.assertEqual(result['provisional_ranking'], [0])
        candidates = json.loads(row.results_json)
        self.assertGreater(candidates[1]['score'], candidates[0]['score'])
        self.assertEqual(candidates[0]['checks'][2]['status'], 'unassessed')

    def test_target_error_and_order_independence(self):
        self.term.is_positive = False
        self.spec.metric_bindings_json = json.dumps({'test-ratio':
            {'metric':'ratio','transform':'absolute-error','target':1.25}})
        self.term.normalization_json = '{"method":"min-max","min":0,"max":1}'
        snapshot = _prepare(self.manager, 'test-search')
        bindings, checks = _execution_policy(snapshot)
        a = _evaluate_candidate(snapshot, 1, bindings, checks)
        b = _evaluate_candidate(snapshot, 0, bindings, checks)
        self.assertEqual(a['score'], 1)
        self.assertEqual(b['score'], .75)
        self.saved_run()
        result = self.execute(batch_size=2)
        self.assertEqual(result['best_evaluated_candidate']['score'], a['score'])
        domains = json.loads(self.spec.candidate_domains_json)
        domains['driven'].reverse()
        self.spec.candidate_domains_json = json.dumps(domains)
        self.saved_run()
        reversed_result = self.execute(batch_size=2)
        self.assertEqual(reversed_result['best_evaluated_candidate']['parts'], a['parts'])
        self.assertEqual(reversed_result['best_evaluated_candidate']['score'], a['score'])

    def test_refusals_leave_saved_state_untouched(self):
        row = self.saved_run()
        for size in (True, 0, -1, 1001):
            self.assertFalse(self.execute(batch_size=size)['ok'])
        self.assertEqual(row.evaluated_count, 0)
        snapshot = json.loads(row.snapshot_json)
        snapshot['execution_revision'] = 'stale-code'
        row.snapshot_json = json.dumps(snapshot)
        row.input_revision = _digest(snapshot)
        self.assertFalse(self.execute()['ok'])
        row = self.saved_run()
        self.assertTrue(self.execute()['ok'])
        row.results_json = '[{}]'
        self.assertFalse(self.execute()['ok'])
        for field, bad in (
            ('metric_bindings_json', '{}'),
            ('metric_bindings_json', '{"test-ratio":{"metric":"ratio","transform":"absolute-error","target":1}}'),
            ('duty_cases_json', '[{"name":"unimplemented-duty"}]'),
            ('required_checks_json', '[{"name":"missing-policy"}]'),
        ):
            before = getattr(self.spec, field)
            setattr(self.spec, field, bad)
            row = self.saved_run()
            result = self.execute()
            self.assertFalse(result['ok'], result)
            self.assertEqual(row.evaluated_count, 0)
            setattr(self.spec, field, before)

    def test_cut_length_and_generic_execution(self):
        domains = json.loads(self.spec.candidate_domains_json)
        domains['belt'] = ['belt-gt2-6-L1000']
        self.spec.candidate_domains_json = json.dumps(domains)
        self.saved_run()
        solution = next(s for s in SEED_BELT_SOLUTIONS if s['name']=='mech-run-execute-belt-search')
        report = gb.execute(json.loads(solution['definition']), manager=self.manager,
                            params={'run':'run','batch_size':2}).final_return_value
        self.assertTrue(report['ok'], report)
        self.assertEqual(report['failed_candidates'], [0, 1])
        self.assertIsNone(report['best_evaluated_candidate'])


if __name__=='__main__':
    unittest.main()
