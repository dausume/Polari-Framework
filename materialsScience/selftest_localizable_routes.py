import json
import unittest
from types import SimpleNamespace
from materialsScience.localizable_routes import browse,evaluate,batch_cost,COST_KEYS,GATES
from materialsScience.localizable_routes_seed import PAGE,ANALYSES,SOLUTIONS,localizable_seed_pairs

class RoutesTest(unittest.TestCase):
    def test_all_routes_and_nodes(self):
        data=browse();self.assertEqual(len(data['candidates']),8)
        count=0
        for c in data['candidates']:
            d=browse(candidate=c['id']);count+=len(d['routes'])
            self.assertFalse(any(n['status']=='missing' for n in d['technology']))
            self.assertTrue(d['tests'])
            for r in d['routes']:self.assertEqual(evaluate(route_id=r['id'])['feasibility'],'unknown')
        self.assertEqual(count,24)
    def test_cross_route_evidence_not_accepted(self):
        r='aluminium-stock-and-conductor:raw'
        e={g:{'status':'pass','source_ref':'lab-report','condition_ref':'batch-1','route_id':r} for g in GATES}
        self.assertEqual(evaluate(route_id=r,evidence=e)['feasibility'],'pass')
        self.assertEqual(evaluate(route_id=r.replace('raw','recycled'),evidence=e)['feasibility'],'unknown')
        e[GATES[0]]['status']='fail'
        self.assertEqual(evaluate(route_id=r,evidence=e)['feasibility'],'fail')
    def test_cost_missing_and_invalid(self):
        self.assertEqual(batch_cost({})['status'],'unknown')
        c={k:1 for k in COST_KEYS};c.update(recovery_credit=0,accepted_parts=2,currency='USD',evidence_ref='scenario-1')
        self.assertEqual(batch_cost(c)['per_accepted_part'],4)
        for bad in [0,-1,1.5,float('nan'),True]:
            with self.assertRaises(ValueError):batch_cost(dict(c,accepted_parts=bad))
        with self.assertRaises(ValueError):batch_cost(dict(c,energy=-1))
    def test_refuse_unknown(self):
        self.assertFalse(browse(candidate='invented')['ok']);self.assertFalse(evaluate(route_id='invented')['ok'])
    def test_live_dependency_cycle(self):
        key='materials-science/aluminum'
        m=SimpleNamespace(objectTables={'TechNode':{key:SimpleNamespace(name=key,title='Changed locally',depends_on_json=json.dumps([key]))}})
        d=browse(m,candidate='aluminium-stock-and-conductor')
        self.assertTrue(any(x['title']=='Changed locally' for x in d['technology']))
        self.assertTrue(any('blocked' in x['status'] for x in d['technology']))
    def test_real_solution_execution(self):
        from polariNoCode import graph_builder as gb
        # 2026-12-10 (Claude): the page analyses now read rows (material_routes / solenoid_material_results), so the
        # manager carries the seeded candidate, route and design-space rows the live instance holds
        from materialsScience.material_routes_seed import material_routes_seed_pairs
        from materialsScience.solenoid_material_results_seed import SEED_SOLENOID_STUDIES
        tables={'AnalysisDefinition':{a['name']:SimpleNamespace(**a) for a in ANALYSES}}
        for cname,_,rows in material_routes_seed_pairs():tables[cname]={r['name']:SimpleNamespace(**r) for r in rows}
        for cname,rows in SEED_SOLENOID_STUDIES.items():tables[cname]={r['name']:SimpleNamespace(**r) for r in rows}
        mgr=SimpleNamespace(idList=[],objectTables=tables)
        for sol,params in [(SOLUTIONS[0],{'candidate':'aluminium-stock-and-conductor'}),
                           (SOLUTIONS[1],{'route_id':'aluminium-stock-and-conductor:raw','evidence':{},'costs':None}),
                           (SOLUTIONS[2],{})]:
            trace=gb.execute(json.loads(sol['definition']),manager=mgr,params=params)
            ret=trace.final_return_value
            self.assertTrue(ret['ok'],ret)
            if 'feasibility' in ret:self.assertEqual(ret['feasibility'],'unknown')
            elif 'routes' in ret:self.assertEqual(len(ret['routes']),3)
            else:self.assertEqual(len(ret['thermal_alternatives']),6)

    def test_configured_page_and_registration(self):
        self.assertEqual(PAGE['pageRoute'],'localizable-materials')
        self.assertEqual(len(ANALYSES),3);self.assertEqual(len(SOLUTIONS),3)
        self.assertEqual(len(localizable_seed_pairs()),3)
        self.assertIn('solution:materials-run-routes-browse',PAGE['definition'])

if __name__=='__main__':unittest.main()
