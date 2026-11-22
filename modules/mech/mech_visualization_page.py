"""Native Polari page: /display/mech-rendering; all actions use engine solutions."""
from polariApiServer.module_pages_seed import _page, _row, _table, _tab

SESSION='{scope:render_session}'
PART='{scope:render_part}'


def action(solution, label, params):
    return dict(label=label,method='POST',path='/executeSolutionStepped',body_template=dict(solutionName='mech-run-'+solution,inputParams=params,targetRuntime='python_backend'))


def controls(kind):
    # Each control is a scalar Polari object bound to its actual session/camera/
    # budget field. The generic table editor never exposes JSON configuration.
    return _table('render-controls-'+kind,0,12,'Adjust '+kind,'RenderControl',columns='label,target_ref,value,unit',filter_field='view_ref',filter_value=SESSION+':'+kind,edit_fields='value',edit_signed_field='signed',edit_action=action('render-edit-control','Save',dict(control='{name}',value='{value}')),description='One numeric control per row. Controls name their target session, camera, or resource budget. Negative resource values mean unknown.')

SEED_MECH_RENDER_PAGE_DISPLAYS=[_page(
 'mech-rendering','mech-rendering',
 'Choose a session, display fidelity and aggregation independently of the authoritative full simulation model. Real-time work must meet measured frame deadlines. Offline recording captures preset camera angles one state at a time. Playback reads finished recordings.',
 'RenderSession',[
 _row(0,[_table('render-sessions',0,12,'Rendering sessions','RenderSession',columns='name,model_ref,motion_source,mode,level_ref,aggregation,fps,width,height',select_field='name',select_scope='render_session',selected_value=SESSION,row_action=action('render-assess','Assess resources',dict(session='{name}')),description='Select a session to configure it. Prescribed motion is an animation, not a physics simulation. Assess uses benchmarks for this exact configuration and device.')]),
 _row(1,[_table('render-assessments',0,12,'Feasibility and advice','RenderAssessment',columns='session_ref,mode,status,reason,advice,estimated_hours,estimated_disk_mib,evidence,created_at',filter_field='session_ref',filter_value=SESSION,description='Unknown measurements stay unassessed. A measured-device pass does not guarantee every computer or certify the physical assembly. Reassess after changes.')])
 ], title='Simulation display and recording',scope_query=['render_session','render_part'],tabs=[
 _tab('sources','Full source models',[
 _row(0,[_table('render-sources',0,12,'Authoritative source references','RenderSourceModel',columns='name,geometry_ref,source_sha256',row_action=action('render-create-session','Create rendering session',dict(model='{name}')),description='Source geometry and physical definitions remain authoritative. A new source revision gets a new identity; rendering settings never overwrite it.')])]),
 _tab('mode','Mode and quality',[
 _row(0,[_table('render-modes',0,12,'Execution mode','RenderModeDefinition',columns='label,description',row_action=action('render-configure','Use mode',dict(session=SESSION,mode='{name}')))]),
 _row(1,[_table('render-levels',0,12,'Default part detail','RenderFidelityLevel',columns='label,target_ratio,description',row_action=action('render-configure','Use level',dict(session=SESSION,level='{name}')),description='Ratios describe derivation targets. Missing assets must be built from the full source; choosing a level does not fabricate geometry.')]),
 _row(2,[_table('render-aggregation',0,12,'Display shape aggregation','RenderAggregationPolicy',columns='label,description',row_action=action('render-configure','Use aggregation',dict(session=SESSION,aggregation='{name}')))]),
 _row(3,[controls('session')]),
 _row(4,[_table('render-build',0,12,'Build selected detail','RenderSession',columns='name,model_ref,level_ref',filter_field='name',filter_value=SESSION,row_action=action('render-build-level','Build on worker',dict(session='{name}')),description='The worker derives every requested mesh directly from the full source. This does not replace simulation geometry.')])]),
 _tab('parts','Part detail',[
 _row(0,[_table('render-parts',0,12,'Registered display assets','RenderPartAsset',columns='model_ref,part_ref,level_ref,triangles,transform_group,visibility_group,grouping_certified',select_field='part_ref',select_scope='render_part',selected_value=PART,max_height=360,description='Select an occurrence to override its detail level. Aggregation preserves source IDs and independent movement.')]),
 _row(1,[_table('render-part-levels',0,12,'Detail for selected part','RenderFidelityLevel',columns='label,description',row_action=action('render-configure-part','Apply to part',dict(session=SESSION,part=PART,level='{name}')))]),
 _row(2,[_table('render-overrides',0,12,'Part overrides','RenderPartOverride',columns='part_ref,level_ref',filter_field='session_ref',filter_value=SESSION)])]),
 _tab('record','Cameras and recording',[
 _row(0,[_table('render-cameras',0,12,'Preset cameras','RenderCamera',columns='name,session_ref,x_m,y_m,z_m,target_x_m,target_y_m,target_z_m,lens_mm',filter_field='session_ref',filter_value=SESSION)]),
 _row(1,[controls('camera')]),
 _row(2,[_table('render-prepare',0,12,'Freeze recording plan','RenderSession',columns='name,mode,frame_start,frame_end,frame_step,samples',filter_field='name',filter_value=SESSION,row_action=action('render-prepare','Prepare recording',dict(session='{name}')),description='Select offline recording first. Camera poses are frozen in the job. One full state is transient while all cameras capture it; only images and provenance remain.')]),
 _row(3,[_table('render-jobs',0,12,'Recording jobs','RenderRecordingJob',columns='name,status,completed_images,error',filter_field='session_ref',filter_value=SESSION,row_action=action('render-execute','Run on worker',dict(job='{name}')),description='Requires an attached recording worker and a passing resource assessment. This button reports a missing worker explicitly; it does not silently simulate completion.')])]),
 _tab('playback','Recorded playback',[
 _row(0,[_table('render-playback',0,12,'Finished recordings','RenderRecordingJob',columns='name,status,completed_images',filter_field='status',filter_value='complete',row_action=action('render-playback','Use recording',dict(session=SESSION,job='{name}')),description='Select finished media. Playback feasibility concerns decoding and display, not simulation meshes.')])]),
 _tab('resources','Resources and evidence',[
 _row(0,[_table('render-budgets',0,12,'Available resource budgets','RenderResourceBudget',columns='name,ram_available_mib,gpu_available_mib,disk_available_mib,max_triangles,max_draw_calls,max_pixels,max_hours,headroom,evidence',description='Initial policy: 250k triangles, 200 draws, 1M pixels, 16 MiB download, 30 FPS and 20% headroom. Available memory is entered or measured; no universal average-computer guarantee.')]),
 _row(1,[controls('budget')]),
 _row(2,[_table('render-measure',0,12,'Measure this configuration','RenderSession',columns='name,mode,resource_ref',row_action=action('render-benchmark','Benchmark on worker',dict(session='{name}')),description='Runs through the Python engine on an attached benchmark worker. Missing workers leave feasibility unassessed.')]),
 _row(3,[_table('render-benchmarks',0,12,'Measured runs','RenderBenchmark',columns='name,session_ref,resource_ref,observed_at,frame_count,realtime_p95_ms,render_seconds_per_frame,simulation_seconds_per_step,peak_ram_mib,peak_gpu_mib,bytes_per_image,context_losses',filter_field='session_ref',filter_value=SESSION,description='At least 30 representative frames, including heavy stages and camera views. End-to-end timing includes the full solver for real-time simulation. Offline time and disk estimates scale with all selected camera frames.')])])
 ])]

# Refresh native CRUDE tables when an engine solution changes persisted objects.
import json as _json
for _display in SEED_MECH_RENDER_PAGE_DISPLAYS:
    _definition=_json.loads(_display['definition'])
    for _r in _definition['rows']+[r for t in _definition['tabs'] for r in t['rows']]:
        for _item in _r['items']:
            _item['componentProps']['inputs']['refreshKey']='{scope:rev}'
    _display['definition']=_json.dumps(_definition)
