"""Rendering modes, levels and engine solutions as Polari rows. No fake benchmarks."""
import json
from mech import mech_visualization_basis as rows
from mech.custom.visualization.engine import get_defaults
from mech.mech_analysis_seed import _solution

LEVELS=[
 ('full','Full display',1.0,'Tessellation of the authoritative source, no display decimation. Physical validation still uses the source model.'),
 ('high','High',0.5,'Target 50% of source triangles per part, derived directly from source.'),
 ('medium','Medium',0.25,'Target 25% of source triangles per part, derived directly from source.'),
 ('balanced','Balanced',0.10,'Target 10%, with extra triangles for important visible features. Actual counts come from built assets.'),
 ('low','Low',0.02,'Target 2%; prioritize inexpensive overview rendering. No clearance requirements.'),
]
MODES=[
 ('realtime','Real-time simulation and view','Full simulation plus adjustable display; target 30 FPS, verified on the actual device.'),
 ('record','Offline recording','Position cameras first; compute one state, record every angle, release state. No real-time deadline.'),
 ('playback','Recorded playback','Play finished camera recordings. No simulation model or 3D rendering work during playback.'),
]
AGGREGATIONS=[
 ('none','Separate parts','Keep each occurrence as its own display shape.'),
 ('rigid-material','Rigid groups by material','Merge only certified shared transforms and visibility lifetimes; split when assembly stages differ.'),
 ('instances','Instance repeated meshes','Share identical display meshes/materials while retaining individual transforms and visibility.'),
 ('material-snapshot','Static material batches','Single-frame overview only. Cannot carry independent assembly motion.'),
]
SEED_RENDER_LEVELS=[dict(name=n,label=l,target_ratio=r,description=d,physical_geometry_usable=False) for n,l,r,d in LEVELS]
SEED_RENDER_MODES=[dict(name=n,label=l,description=d,enabled=True) for n,l,d in MODES]
SEED_RENDER_AGGREGATIONS=[dict(name=n,label=l,description=d,enabled=True) for n,l,d in AGGREGATIONS]
SEED_RENDER_BUDGETS=[dict(get_defaults(rows.RenderResourceBudget),name='conservative-desktop',evidence='Policy only; enter available RAM/GPU/disk and benchmark the actual device')]
# Unbound until a real source model and its display assets are registered.
SEED_RENDER_SESSIONS=[dict(get_defaults(rows.RenderSession),name='assembly-preview')]
SEED_RENDER_CAMERAS=[dict(get_defaults(rows.RenderCamera),name='assembly-preview:'+n,session_ref='assembly-preview',x_m=x,y_m=y,z_m=z) for n,x,y,z in [('front',.6,-.7,.5),('rear',-.6,.7,.5),('top',.01,0,1.0)]]
SEED_RENDER_CONTROLS=[]
for s in SEED_RENDER_SESSIONS:
 for key in ('fps','width','height','frame_start','frame_end','frame_step','samples'):
  SEED_RENDER_CONTROLS.append(dict(name=s['name']+':'+key,session_ref=s['name'],owner_kind='session',target_ref=s['name'],field=key,label=key.replace('_',' '),value=s[key],unit='',signed=False,enabled=True))
for c in SEED_RENDER_CAMERAS:
 for key in ('x_m','y_m','z_m','target_x_m','target_y_m','target_z_m','lens_mm'):
  SEED_RENDER_CONTROLS.append(dict(name=c['name']+':'+key,session_ref=c['session_ref'],owner_kind='camera',target_ref=c['name'],field=key,label=c['name'].split(':')[-1]+' '+key,value=c[key],unit='mm' if key=='lens_mm' else 'm',signed=True,enabled=True))
for b in SEED_RENDER_BUDGETS:
 for key in ('ram_available_mib','gpu_available_mib','disk_available_mib','max_triangles','max_draw_calls','max_pixels','max_download_mib','max_hours','headroom'):
  SEED_RENDER_CONTROLS.append(dict(name=b['name']+':'+key,session_ref='assembly-preview',owner_kind='budget',target_ref=b['name'],field=key,label=key.replace('_',' '),value=b[key],unit='',signed=False,enabled=True))

for _control in SEED_RENDER_CONTROLS:
 _control['view_ref']=_control['session_ref']+':'+_control['owner_kind']

FUNCTIONS=[
 ('render-configure-part','configure_part',{'session':'RenderSession name','part':'Required source occurrence','level':'Required fidelity level'},'Set a per-part display override without changing the session default.'),
 ('render-register-source','register_source',{'source':'RenderSourceModel fields from a trusted exporter','assets':'RenderPartAsset rows with verified source hashes'},'Register references to the authoritative full source and derived display assets.'),
 ('render-create-session','create_session',{'model':'RenderSourceModel name','session':'Optional new session name'},'Create a rendering session and its camera/control objects.'),
 ('render-build-level','build_session_level',{'session':'RenderSession name'},'Build the selected fidelity directly from the full source through an attached asset worker.'),
 ('render-benchmark','benchmark_session',{'session':'RenderSession name'},'Measure at least 30 representative frames using an attached worker.'),
 ('render-playback','select_recording',{'session':'RenderSession name','job':'Completed recording job'},'Select finished media for playback without loading simulation geometry.'),
 ('render-assess','assess_session',{'session':'RenderSession name'},'Assess real-time, recording or playback resources independently of physical validation.'),
 ('render-configure','configure_session',{'session':'RenderSession name','mode':'realtime, record or playback','level':'RenderFidelityLevel name','aggregation':'RenderAggregationPolicy name','part':'Optional occurrence for per-part level override','field':'Optional numeric session field','value':'Numeric value'},'Choose display mode, fidelity, aggregation, or part override.'),
 ('render-edit-control','edit_control',{'control':'RenderControl name','value':'Numeric value'},'Edit the Polari object behind a page control.'),
 ('render-prepare','prepare_recording',{'session':'RenderSession name'},'Freeze camera positions and display controls into a recording job.'),
 ('render-execute','execute_recording',{'job':'RenderRecordingJob name'},'Execute a prepared job on an attached recording worker, streaming frames.'),
]
SEED_RENDER_ANALYSES=[dict(name='mech-'+n,domain='mech',callable_ref='mech.custom.visualization.engine:'+fn,description=d,params_json=json.dumps(p),enabled=True,is_prior=False,provenance_id='render-modes-v1',notes='Display-only; never changes solver fidelity') for n,fn,p,d in FUNCTIONS]
SEED_RENDER_SOLUTIONS=[_solution('mech-'+n,p,d) for n,fn,p,d in FUNCTIONS]


def visualization_seed_pairs():
 from polariNoCode.analysis_calls import AnalysisDefinition
 from polariApiServer.solutionDefinition import SolutionDefinition
 seeded={'RenderFidelityLevel':SEED_RENDER_LEVELS,'RenderModeDefinition':SEED_RENDER_MODES,'RenderAggregationPolicy':SEED_RENDER_AGGREGATIONS,'RenderResourceBudget':SEED_RENDER_BUDGETS,'RenderSession':SEED_RENDER_SESSIONS,'RenderCamera':SEED_RENDER_CAMERAS,'RenderControl':SEED_RENDER_CONTROLS}
 names=['RenderSourceModel','RenderFidelityLevel','RenderPartAsset','RenderSession','RenderPartOverride','RenderCamera','RenderResourceBudget','RenderBenchmark','RenderAssessment','RenderRecordingJob','RenderModeDefinition','RenderAggregationPolicy','RenderControl']
 return [(n,getattr(rows,n),seeded.get(n,[])) for n in names]+[('AnalysisDefinition',AnalysisDefinition,SEED_RENDER_ANALYSES),('SolutionDefinition',SolutionDefinition,SEED_RENDER_SOLUTIONS)]
