"""Polari AnalysisCall entry points; configuration and results are persisted rows."""
import datetime
import json
from types import SimpleNamespace
from mech import mech_visualization_basis as rows
from mech.custom.analyses import _rows, _row, _g
from mech.custom.visualization.modes import plan_session, assess, recording_steps, MODES, AGGREGATIONS


def public(row):
    return dict(row) if isinstance(row, dict) else {k:v for k,v in vars(row).items() if not k.startswith('_') and k not in ('manager','branch','inTree','polServer')}


def save(manager, cls, fields):
    table = manager.objectTables.setdefault(cls.__name__, {})
    row = _row(manager, cls.__name__, fields['name'])
    if row is None:
        row = SimpleNamespace(**fields) if isinstance(manager,SimpleNamespace) else cls(manager=manager, **fields)
        table[fields['name']] = row
    else:
        for k,v in fields.items():
            if isinstance(row,dict):row[k]=v
            else:setattr(row,k,v)
    db = getattr(manager,'db',None)
    if db is not None and hasattr(db,'saveInstanceInDB'):db.saveInstanceInDB(row)
    return row


def get(manager, cls, name):
    row = _row(manager, cls, name)
    if row is None:raise ValueError(f'{cls} {name!r} is not registered')
    # Only declared row fields enter fingerprints, never manager/internal fields.
    import inspect
    fields = inspect.signature(getattr(rows,cls).__init__).parameters
    return {k:_g(row,k,p.default) for k,p in fields.items() if k not in ('self','manager')}


def all_rows(manager, cls):
    return [get(manager,cls,_g(r,'name')) for r in _rows(manager,cls)]


def plan(manager, session):
    s=get(manager,'RenderSession',session)
    if s['mode']=='playback':
        return plan_session(s,[],[],[],[],{},get(manager,'RenderRecordingJob',s['recording_ref']))
    return plan_session(s,all_rows(manager,'RenderFidelityLevel'),all_rows(manager,'RenderPartAsset'),all_rows(manager,'RenderPartOverride'),all_rows(manager,'RenderCamera'),get(manager,'RenderSourceModel',s['model_ref']))


def assess_session(manager, session=''):
    try:
        p=plan(manager,session);s=p['session']
        result=assess(p,get(manager,'RenderResourceBudget',s['resource_ref']),all_rows(manager,'RenderBenchmark'))
        result.update(name=session,session_ref=session,configuration_sha256=p['configuration_sha256'],created_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
        save(manager,rows.RenderAssessment,result)
        return {'ok':True,**result}
    except (ValueError,KeyError,TypeError) as exc:
        # Persist failed readiness as well, clearing stale successful assessments.
        result=dict(name=session,session_ref=session,status='unassessed',reason=str(exc),advice='Complete source inventory, build the selected display assets, and measure the target device.')
        defaults=get_defaults(rows.RenderAssessment);defaults.update(result)
        save(manager,rows.RenderAssessment,defaults)
        return {'ok':False,**result}


def get_defaults(cls):
    import inspect
    return {k:p.default for k,p in inspect.signature(cls.__init__).parameters.items() if k not in ('self','manager')}


def configure_session(manager, session='', mode='', level='', aggregation='', part='', field='', value=None):
    try:
        s=get(manager,'RenderSession',session)
        if mode:
            if mode not in MODES:raise ValueError('Unknown mode')
            s['mode']=mode
        if aggregation:
            if aggregation not in AGGREGATIONS:raise ValueError('Unknown aggregation')
            s['aggregation']=aggregation
        if level:
            get(manager,'RenderFidelityLevel',level)
            if part:
                source=get(manager,'RenderSourceModel',s['model_ref'])
                if part not in json.loads(source['part_refs_json']):raise ValueError('Unknown source occurrence')
                save(manager,rows.RenderPartOverride,dict(name=session+':'+part,session_ref=session,part_ref=part,level_ref=level))
            else:s['level_ref']=level
        if field:
            allowed={'fps','width','height','frame_start','frame_end','frame_step','samples'}
            if field not in allowed:raise ValueError('This session field is not editable here')
            from mech.custom.visualization.modes import number
            s[field]=int(number(value,field,0 if field.startswith('frame_') and field!='frame_step' else 1,True))
        if s['frame_end'] < s['frame_start']:raise ValueError('Frame end precedes start')
        save(manager,rows.RenderSession,s)
        return assess_session(manager,session)
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def edit_camera(manager, camera='', field='', value=None):
    try:
        c=get(manager,'RenderCamera',camera)
        if field not in ('x_m','y_m','z_m','target_x_m','target_y_m','target_z_m','lens_mm'):raise ValueError('Unknown camera control')
        from mech.custom.visualization.modes import number
        c[field]=number(value,field,1 if field=='lens_mm' else -1e9)
        save(manager,rows.RenderCamera,c)
        return assess_session(manager,c['session_ref'])
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def edit_budget(manager, budget='', field='', value=None):
    try:
        b=get(manager,'RenderResourceBudget',budget)
        if field not in ('ram_available_mib','gpu_available_mib','disk_available_mib','max_triangles','max_draw_calls','max_pixels','max_download_mib','max_hours','headroom'):raise ValueError('Unknown budget control')
        from mech.custom.visualization.modes import number
        b[field]=number(value,field,0)
        if field=='headroom' and value>=1:raise ValueError('Headroom must be less than one')
        save(manager,rows.RenderResourceBudget,b)
        return {'ok':True,'budget':budget,'note':'Reassess sessions after changing device budgets'}
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def prepare_recording(manager, session=''):
    try:
        p=plan(manager,session)
        if p['session']['mode']!='record':raise ValueError('Choose offline recording mode first')
        name=session+':'+p['configuration_sha256'][:16]
        existing=_row(manager,'RenderRecordingJob',name)
        if existing:return {'ok':True,'job':name,'status':_g(existing,'status')}
        save(manager,rows.RenderRecordingJob,dict(name=name,session_ref=session,configuration_sha256=p['configuration_sha256'],status='prepared',plan_json=json.dumps(p),completed_images=0,artifact_manifest_json='[]',error=''))
        return {'ok':True,'job':name,'status':'prepared','images':p['output_frames'],'note':'Camera poses and display settings are frozen in this job; preparation does not start rendering'}
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def execute_recording(manager, job=''):
    """A worker supplies render_recording_driver; no arbitrary imports/commands.

    Driver contract: begin(plan), advance(time_s, frame)->state (full physics or
    prescribed explicitly); render(state,camera,frame)->artifact ref; release(state),
    finish(). render must write/stream the image before returning. No image blobs
    or geometry arrays are persisted in Polari. Finished media belongs to the job.
    """
    try:
        j=get(manager,'RenderRecordingJob',job)
        if j['status']!='prepared':raise ValueError('Only prepared jobs can execute; create a new job for retry')
        driver=getattr(manager,'render_recording_driver',None)
        if driver is None:raise ValueError('No recording worker is attached; job remains prepared')
        p=json.loads(j['plan_json'])
        current=plan(manager,j['session_ref'])
        if current['configuration_sha256']!=j['configuration_sha256'] or p!=current:raise ValueError('Configuration changed; prepare a new job')
        a=assess_session(manager,j['session_ref'])
        if a.get('status')!='feasible-on-measured-device':raise ValueError('Run a representative benchmark and resolve resource assessment before recording')
        j['status']='running';save(manager,rows.RenderRecordingJob,j)
        artifacts=[]
        try:
            driver.begin(p)
            for step in recording_steps(p):
                state=driver.advance(step['time_s'],step['frame'])
                try:
                    for camera in step['cameras']:
                        artifact=driver.render(state,camera,step['frame'])
                        if not isinstance(artifact,str) or not artifact:raise ValueError('Worker must return a stored artifact reference')
                        artifacts.append({'frame':step['frame'],'time_s':step['time_s'],'camera_ref':camera['name'],'artifact_ref':artifact})
                        j['completed_images']+=1
                finally:driver.release(state)
            j['status']='complete'
        except Exception as exc:
            j['status']='failed';j['error']=str(exc)
        finally:
            try:driver.finish()
            except Exception as exc:j['status']='failed';j['error']=str(exc)
            j['artifact_manifest_json']=json.dumps(artifacts);save(manager,rows.RenderRecordingJob,j)
        return {'ok':j['status']=='complete','job':job,'status':j['status'],'completed_images':j['completed_images'],'error':j['error']}
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def edit_control(manager, control='', value=None):
    try:
        c=get(manager,'RenderControl',control)
        from mech.custom.visualization.modes import number
        number(value,'value',-1e9 if c['signed'] else 0)
        if c['owner_kind']=='session':result=configure_session(manager,session=c['target_ref'],field=c['field'],value=value)
        elif c['owner_kind']=='camera':result=edit_camera(manager,camera=c['target_ref'],field=c['field'],value=value)
        elif c['owner_kind']=='budget':result=edit_budget(manager,budget=c['target_ref'],field=c['field'],value=value)
        else:raise ValueError('Unknown control owner')
        # A saved configuration can legitimately remain unassessed. Re-read the
        # target so rejected edits never appear saved in the controls table.
        cls={'session':'RenderSession','camera':'RenderCamera','budget':'RenderResourceBudget'}[c['owner_kind']]
        c['value']=get(manager,cls,c['target_ref'])[c['field']]
        save(manager,rows.RenderControl,c)
        return result
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def benchmark_session(manager, session=''):
    try:
        p=plan(manager,session)
        driver=getattr(manager,'render_benchmark_driver',None)
        if driver is None:raise ValueError('No benchmark worker is attached; no measurements have been invented')
        readings=driver.measure(p,minimum_frames=30)
        defaults=get_defaults(rows.RenderBenchmark)
        if set(readings)-set(defaults):raise ValueError('Unknown benchmark metrics')
        from mech.custom.visualization.modes import number
        for key,value in readings.items():
            if isinstance(defaults[key],(int,float)):number(value,key,0)
        b=dict(defaults,**readings)
        if b['frame_count']<30:raise ValueError('Benchmark must measure at least 30 representative frames')
        b.update(name=session+':'+p['configuration_sha256'][:16],session_ref=session,configuration_sha256=p['configuration_sha256'],resource_ref=p['session']['resource_ref'],observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
        save(manager,rows.RenderBenchmark,b)
        return assess_session(manager,session)
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def select_recording(manager, session='', job=''):
    try:
        s=get(manager,'RenderSession',session);j=get(manager,'RenderRecordingJob',job)
        if j['status']!='complete':raise ValueError('Recording is not complete')
        s.update(mode='playback',recording_ref=job);save(manager,rows.RenderSession,s)
        return assess_session(manager,session)
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def register_source(manager, source=None, assets=None):
    """Import typed provenance from a trusted model/asset exporter, not geometry.

    This creates rendering references. It does not certify source fidelity or
    physical validation; exporters must verify the bytes against their hashes.
    """
    try:
        source=dict(source or {});assets=list(assets or [])
        if set(source)-set(get_defaults(rows.RenderSourceModel)):raise ValueError('Unknown source metadata fields')
        source=dict(get_defaults(rows.RenderSourceModel),**source)
        parts=json.loads(source['part_refs_json'])
        if not isinstance(parts,list) or not parts or any(not isinstance(x,str) or not x for x in parts) or len(set(parts))!=len(parts):raise ValueError('A complete unique occurrence inventory is required')
        if not source['name'] or not source['geometry_ref'] or len(source['source_sha256'])!=64:raise ValueError('Full source reference and SHA256 are required')
        int(source['source_sha256'],16)
        existing=_row(manager,'RenderSourceModel',source['name'])
        if existing and get(manager,'RenderSourceModel',source['name'])!=source:raise ValueError('Source reference is immutable; register a new model revision')
        validated=[];keys=set()
        for a in assets:
            if set(a)-set(get_defaults(rows.RenderPartAsset)):raise ValueError('Unknown render asset fields')
            a=dict(get_defaults(rows.RenderPartAsset),**a)
            if a['model_ref']!=source['name'] or a['source_sha256']!=source['source_sha256'] or a['part_ref'] not in parts or a['physical_geometry_usable']:raise ValueError('Asset must reference this source occurrence and remain display-only')
            get(manager,'RenderFidelityLevel',a['level_ref'])
            if not a['name'] or not a['asset_ref']:raise ValueError('Render asset identity is required')
            from mech.custom.visualization.modes import number
            for key in ('triangles','geometry_bytes','download_bytes'):number(a[key],key,1,True)
            old=_row(manager,'RenderPartAsset',a['name'])
            if old and any(_g(old,k)!=a[k] for k in ('model_ref','part_ref','level_ref')):raise ValueError('Asset name belongs to another source occurrence or level')
            key=(a['part_ref'],a['level_ref'])
            if key in keys:raise ValueError('Duplicate occurrence/level asset')
            keys.add(key);validated.append(a)
        save(manager,rows.RenderSourceModel,source)
        for a in validated:save(manager,rows.RenderPartAsset,a)
        return {'ok':True,'model':source['name'],'source_parts':len(parts),'display_assets':len(validated)}
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def create_session(manager, model='', session=''):
    try:
        source=get(manager,'RenderSourceModel',model)
        session=session or model+':render'
        if _row(manager,'RenderSession',session):raise ValueError('Session already exists; choose it from the session table')
        s=dict(get_defaults(rows.RenderSession),name=session,model_ref=model,source_sha256=source['source_sha256'])
        save(manager,rows.RenderSession,s)
        from mech.mech_visualization_seed import SEED_RENDER_CAMERAS, SEED_RENDER_CONTROLS
        for seed in SEED_RENDER_CAMERAS:
            c=dict(seed,name=session+':'+seed['name'].split(':')[-1],session_ref=session)
            save(manager,rows.RenderCamera,c)
        for seed in SEED_RENDER_CONTROLS:
            c=dict(seed,name=seed['name'].replace('assembly-preview',session),session_ref=session,target_ref=seed['target_ref'].replace('assembly-preview',session))
            c['view_ref']=session+':'+c['owner_kind']
            if c['owner_kind']=='budget':c['name']=session+':'+seed['name']
            save(manager,rows.RenderControl,c)
        return {'ok':True,'session':session}
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def build_level(manager, model='', level=''):
    """Dispatch source-derived mesh work to a worker owned by the engine host.

    The driver reads the authoritative source every time (never a previous LOD),
    writes derived files and returns RenderPartAsset fields. Actual counters are
    checked/registered; unavailable workers cannot masquerade as a built level.
    """
    try:
        source=get(manager,'RenderSourceModel',model);policy=get(manager,'RenderFidelityLevel',level)
        driver=getattr(manager,'render_asset_driver',None)
        if driver is None:raise ValueError('No display-asset worker is attached; the requested level is defined but not built')
        assets=list(driver.derive(source,policy))
        parts=json.loads(source['part_refs_json'])
        if len(assets)!=len(parts) or {a['part_ref'] for a in assets}!=set(parts) or any(a['level_ref']!=level for a in assets):raise ValueError('Worker must return this level for every source occurrence')
        return register_source(manager,source,assets)
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def build_session_level(manager, session=''):
    try:
        s=get(manager,'RenderSession',session)
        return build_level(manager,s['model_ref'],s['level_ref'])
    except (ValueError,KeyError,TypeError) as exc:return {'ok':False,'error':str(exc)}


def configure_part(manager, session='', part='', level=''):
    if not part or not level:return {'ok':False,'error':'Select a source occurrence and a detail level first'}
    return configure_session(manager,session=session,part=part,level=level)
