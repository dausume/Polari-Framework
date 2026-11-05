"""@module mech.custom.freecad.mathshapes_comparison
Assemble handoff F's two-probe report with verified measured-artifact hashes.
Run with system Python; optional output directory is the sole argument.
"""
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path


def build(output=None):
    root=Path(__file__).resolve().parents[1]/'reference'
    out=Path(output) if output else root/'mathshapes';out.mkdir(parents=True,exist_ok=True)
    dependencies={};versions=[]
    def read(folder,name):
        path=root/folder/name;data=path.read_bytes()
        dependencies[folder+'/'+name]=hashlib.sha256(data).hexdigest()
        return json.loads(data)
    def measured(folder):
        cmp=read(folder,'COMPARE.json');ref=read(folder,'REFERENCE.json')
        assert ref['files']['COMPARE.json']['sha256']==dependencies[folder+'/COMPARE.json']
        versions.append(ref['engine_version'])
        return cmp
    pad=measured('mathshapes-pad');rect=measured('mathshapes-thread');metric=measured('mathshapes-iso-thread')
    pad_input=read('mathshapes-pad','INPUT.json');thread_input=read('mathshapes-thread','INPUT.json')
    metric_ref=read('mathshapes-iso-thread','REFERENCE.json')
    assert metric_ref['input_sha256']==dependencies['mathshapes-thread/INPUT.json']
    assert all(v==versions[0] for v in versions)
    gui=read('mathshapes-gui','GUI_REFERENCE.json')
    regenerated=read('mathshapes-gui','HEADLESS_REFERENCE.json')
    gui_comparison=read('mathshapes-gui','COMPARE.json')
    gui_index=read('mathshapes-gui','REFERENCE.json')
    assert gui['gui_up']==1 and regenerated['gui_up']==0
    assert gui['engine_version']==regenerated['engine_version']==versions[0]
    for measured_gui in [gui,regenerated]:
        for folder,h in measured_gui['baseline_sha256'].items():
            assert dependencies[folder+'/COMPARE.json']==h
        for name,meta in measured_gui['files'].items():
            artifact=root/'mathshapes-gui'/name
            assert hashlib.sha256(artifact.read_bytes()).hexdigest()==meta['sha256']
        for meta in measured_gui['screenshots'].values():
            assert hashlib.sha256(Path(meta['path']).read_bytes()).hexdigest()==meta['sha256']
    for name,meta in gui_index['files'].items():
        assert hashlib.sha256((root/'mathshapes-gui'/name).read_bytes()).hexdigest()==meta['sha256']
    assert gui_comparison['reference_sha256']==[dependencies['mathshapes-gui/'+name] for name in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']]
    observations={}
    for name,g in gui['cases'].items():
        h=regenerated['cases'][name]
        counterpart=next(case for case in gui_comparison['cases'] if case['probe']==name)
        folder,filename=('mathshapes-pad','mathshapes-pad.step') if name=='pad' else ('mathshapes-iso-thread','metric-thread.step')
        assert counterpart['fresh_reference_sha256']==dependencies[folder+'/REFERENCE.json']
        assert counterpart['raw_step_equal'] and h['raw_step_equal']
        assert counterpart['fresh_step_sha256']==hashlib.sha256((root/folder/filename).read_bytes()).hexdigest()==g['step_export']['sha256']==h['step_export']['sha256']
        assert g['model_sha256']==h['model_sha256'] and g['visible']
        assert g['valid'] and h['valid'] and abs(g['volume_mm3']-h['volume_mm3'])<1e-7
        observations[name]={'gui_volume_mm3':g['volume_mm3'],'regenerated_headless_volume_mm3':h['volume_mm3'],
                            'tolerance_mm3':1e-7,'geometry_verdict':'match',
                            'raw_step_equal':h['raw_step_equal'],'fresh_build_step_sha256':counterpart['fresh_step_sha256'],
                            'timestamp_normalized_step_equal':h['timestamp_normalized_step_equal']}
    gui_evidence={'native_commands_verified':True,'headless_regeneration_verified':True,
                  'method':gui['method'],'observations':observations,
                  'raw_step_byte_gate_passed':all(r['raw_step_equal'] for r in observations.values()),
                  'scope':'Fresh counterpart builds, native commands and saved-feature regeneration have identical raw STEP; thread field divergence is retained.'}
    dimensions={}
    for key in ('minor_diameter_mm','major_diameter_mm'):
        values=metric[key];tolerance=rect[key]['tolerance']
        dimensions[key]=dict(values,tolerance=tolerance,verdict='pass' if abs(values['freecad']-values['polari'])<=tolerance else 'diverges')
    pitch=metric['pitch_mm'];tolerance=rect['pitch_mm']['tolerance']
    dimensions['pitch_mm']=dict(pitch,tolerance=tolerance,verdict='pass' if max(abs(pitch[k]-pitch['polari']) for k in ('freecad_min','freecad_max'))<=tolerance else 'diverges')
    report={'engine_version':versions[0],'units':'mm and mm^3; source MathShapes units are cm (scale 10)',
            'internal_thread':{'offset':thread_input['row']['name'],'actual_seed_field':rect,
                               'workbench_metric_counterpart':metric,
                               'dimensional_comparisons':dimensions,
                               'verdict':'profile-and-sampling-divergence',
                               'reason':metric['profile_reason']},
            'planar_pad':{'comparison':pad,'override_basis':pad_input['override_basis'],
                          'extent':json.loads(pad_input['probe_row']['extent_json']),'thickness_cm':pad_input['probe_row']['t']},
            'corrected_seed_rows':[],'gui_evidence':gui_evidence,
            'evidence_sha256':dependencies,'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    target=out/'COMPARE.json';target.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    ref={'date':datetime.now(timezone.utc).isoformat(),'engine_version':versions[0],
         'script_sha256':report['generator_sha256'],'evidence_sha256':dependencies,
         'files':{'COMPARE.json':{'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'bytes':target.stat().st_size}},'gui_evidence':gui_evidence}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n')
    return report


if __name__=='__main__':
    result=build(sys.argv[1] if len(sys.argv)>1 else None)
    print('MATHSHAPES_COMPARISON_PASS',result['internal_thread']['verdict'])
