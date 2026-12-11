"""Configured localizable-materials page and composable analyses. No custom API.
2026-12-10 (Claude, Dustin's go): browse/evaluate now call materialsScience.material_routes, which reads
LocalizableMaterialCandidate / MaterialRoute rows and ElementAvailabilityMetric abundance (parity:
selftest_material_routes). The solenoid tables read DesignSpace rows through solenoid_material_results (parity:
selftest_solenoid_material_results). localizable_routes.py and the data/*.json readers stay until retired."""
import json
from polariNoCode import graph_builder as gb
from polariApiServer.module_pages_seed import _page, _row, _table

ANALYSES=[]
SOLUTIONS=[]
for suffix,fn,params in [('browse','browse',{'candidate':'optional candidate id'}),
                         ('evaluate','evaluate',{'route_id':'exact route id','evidence':'gate evidence by name','costs':'batch cost scenario'}),
                         ('solenoid','saved_comparison',{})]:
    name='materials-routes-'+suffix;sol='materials-run-routes-'+suffix
    description='Localizable Anywhere: research routes, dependencies and evidence gaps' if suffix=='browse' else 'Evaluate explicit route evidence and batch costs; missing inputs stay unknown'
    ANALYSES.append(dict(name=name,domain='materialsScience',callable_ref=('materialsScience.solenoid_material_results:' if suffix=='solenoid' else 'materialsScience.material_routes:')+fn,
                        params_json=json.dumps(params),description=description,enabled=True,is_prior=True,
                        provenance_id='codex-localizable-routes-v1',notes='No measured material properties inferred.'))
    if suffix=='solenoid':
        description='Saved fixed-geometry solenoid material screening; not an assembled-hardware qualification'
        ANALYSES[-1]['description']=description
    graph=gb.solution(sol,gb.node('Start','DirectInvocation',{},outs=[['Call']]),
        gb.node('Call','AnalysisCall',{'analysis':name,'params':{p:gb.var_src(p) for p in params},'resultVariable':'result'},outs=[['Return']]),gb.ret('Return','result'))
    SOLUTIONS.append(dict(name=sol,function_name=sol.replace('-','_'),target_runtime='python_backend',definition=json.dumps(graph),
        contract_json=json.dumps({'description':description,'inputs':[{'name':p,'required':False,'description':v} for p,v in params.items()],
                                  'returns':[{'name':'result','description':'Evidence-limited route report'}],'executionRights':'invoker'}),category=''))
BASE='solution:materials-run-routes-browse'
DETAIL=BASE+'?candidate={scope:material}'
PAGE=_page('localizable-materials','localizable-materials',
    'Material routes for Localizable Anywhere. Crust abundance, processing capability, openness, cost and part qualification are separate. Research candidates are not certified materials.',
    '',[
    _row(0,[_table('local-materials',0,12,'Material families — select one','',columns='id,roles,elements,status,cost_status',
          data_path=BASE+'#candidates',select_field='id',select_scope='material',selected_value='{scope:material}',searchable=True,
          description='One row is a candidate family, not a fixed recipe. Elements include alternatives; exact composition still needs binding.',max_height=320)]),
    _row(1,[_table('local-routes',0,12,'Raw, recycled and purchased-feedstock routes','',columns='origin,outline,feasibility,openness,cost_status',data_path=DETAIL+'#routes',empty_text='Select a material family.')]),
    _row(2,[_table('local-gates',0,6,'What must be established','',columns='requirement,status',data_path=DETAIL+'#gates'),
            _table('local-tests',1,6,'Tests before using it in a part','',columns='test,status',data_path=DETAIL+'#tests')]),
    _row(3,[_table('local-tech',0,12,'Tech-tree prerequisites','',columns='node,title,status',data_path=DETAIL+'#technology',
                  description='Current dependency closure, including bootstrap cycles. A node existing is not proof that its equipment works.')]),
    _row(4,[_table('local-abundance',0,12,'Crust abundance reference — not ore grade','',columns='element,ppm,mass_percent,tier,basis,source_url',data_path=DETAIL+'#abundance',description='Mass percent in the crust. Blank values are unsourced here, not zero; family ingredients are not a fixed recipe.')]),
    _row(5,[_table('local-tools',0,12,'Open Source Ecology tool references','',columns='url,readiness',data_path=DETAIL+'#tools')]),
    _row(6,[_table('local-solenoid',0,12,'Solenoid comparison — fixed geometry and drive','',
                  columns='core,case_gap_fill,hotspot_C,hot_current_A,average_copper_power_W,force_min_N,status,qualification',
                  data_path='solution:materials-run-routes-solenoid#comparisons',
                  description='Hotspot in C, current in A, average copper heat in W, minimum sampled static force in N. Low-carbon B-H is assumed; neither row certifies a working actuator.')]),
    _row(7,[_table('local-solenoid-gaps',0,12,'Material alternatives requiring more evidence','',columns='material,reason',
                  data_path='solution:materials-run-routes-solenoid#blocked_candidates')]),
    _row(8,[_table('local-solenoid-thermal',0,12,'Thermal material redesign — sensitivity, not qualification','',
                  columns='id,hotspot_at_original_duty_C,screening_target_C,duty_at_target,hot_current_at_target_A,shell_property_basis,qualification',
                  data_path='solution:materials-run-routes-solenoid#thermal_alternatives',
                  description='Same geometry, 12 V and original 20% duty. Duty at target is a fraction (0.03 = 3%). 40 C is a screening knob, not a certified material limit. Dense alumina is a literature benchmark, not local clay.')]),
    _row(9,[_table('local-solenoid-cooler',0,12,'Cooler candidate — static force potential','',
                  columns='core,screening_target_C,duty_at_target,pulse_ms,static_force_min_N,solver_ok,qualification',
                  data_path='solution:materials-run-routes-solenoid#cooler_candidate',
                  description='Geopolymer shells at the lower literature conductivity bound, epoxy in all gaps. Pulse in ms at a one-second period. Static force is NOT proof of pull-in within this pulse; transient current and load remain unresolved.')]),
    _row(10,[_table('local-solenoid-limits',0,12,'Limits of this comparison','',columns='value',
                  data_path='solution:materials-run-routes-solenoid#limitations')]),
    ],title='Localizable Anywhere — material routes')

for row in ANALYSES:
    row['_converge']=('params_json','callable_ref','description')
for row in SOLUTIONS:
    row['_converge']=('definition','contract_json')
PAGE['_converge']=('definition','description','linkedSolutions')

def localizable_seed_pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariApiServer.displayDefinition import DisplayDefinition
    return [('AnalysisDefinition',AnalysisDefinition,ANALYSES),('SolutionDefinition',SolutionDefinition,SOLUTIONS),('DisplayDefinition',DisplayDefinition,[PAGE])]
