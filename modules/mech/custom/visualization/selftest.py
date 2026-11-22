"""Run: PYTHONPATH=.:modules python3 -m mech.custom.visualization.selftest"""
import copy
import json
import unittest
from types import SimpleNamespace
from mech.mech_visualization_seed import visualization_seed_pairs, SEED_RENDER_SOLUTIONS
from mech.custom.visualization.engine import get_defaults, save, plan, assess_session, prepare_recording, execute_recording, configure_session
from mech import mech_visualization_basis as rows
from mech.custom.visualization.modes import assess
from polariNoCode.analysis_calls import call_analysis
from polariNoCode import graph_builder as gb


def fixture():
    manager=SimpleNamespace(objectTables={})
    for name,cls,seeds in visualization_seed_pairs():
        manager.objectTables.setdefault(name,{}).update({x['name']:SimpleNamespace(**x) for x in seeds})
    source=dict(name='full-model',geometry_ref='cad:full-model',source_sha256='a'*64,part_refs_json='["a","b","c"]')
    save(manager,rows.RenderSourceModel,source)
    session=dict(get_defaults(rows.RenderSession),name='assembly-preview',model_ref='full-model',source_sha256='a'*64,motion_source='simulation',simulation_ref='fixture-solver',simulation_revision='fixture-inputs-v1',renderer_revision='fixture-renderer-v1',rendering_materials_revision='fixture-materials-v1')
    save(manager,rows.RenderSession,session)
    for part in ('a','b','c'):
        save(manager,rows.RenderPartAsset,dict(get_defaults(rows.RenderPartAsset),name=part,model_ref='full-model',source_sha256='a'*64,part_ref=part,level_ref='balanced',asset_ref='mesh:'+part,triangles=100,geometry_bytes=3600,download_bytes=5084,material_ref='metal',transform_group='frame' if part!='c' else 'carriage',visibility_group='all',grouping_certified=True))
    b=manager.objectTables['RenderResourceBudget']['conservative-desktop']
    b.ram_available_mib=4096;b.gpu_available_mib=1024;b.disk_available_mib=4096
    return manager


def benchmark(manager,**kwargs):
    p=plan(manager,'assembly-preview')
    b=dict(get_defaults(rows.RenderBenchmark),name='measured',session_ref='assembly-preview',configuration_sha256=p['configuration_sha256'],resource_ref='conservative-desktop',observed_at='2026-11-22T00:00:00Z',frame_count=30,realtime_p95_ms=15,render_seconds_per_frame=2,simulation_seconds_per_step=.1,peak_ram_mib=500,peak_gpu_mib=200,bytes_per_image=100000,playback_p95_ms=10,playback_peak_ram_mib=100,playback_peak_gpu_mib=50)
    b.update(kwargs);save(manager,rows.RenderBenchmark,b)


class RenderTests(unittest.TestCase):
    def setUp(self):self.m=fixture()
    def test_grouping_preserves_motion_and_source(self):
        before=copy.deepcopy(vars(self.m.objectTables['RenderSourceModel']['full-model']))
        p=plan(self.m,'assembly-preview')
        self.assertEqual(p['render_shapes'],2);self.assertEqual(p['triangles'],300)
        self.assertEqual(p['batches'][0]['part_refs'],['a','b'])
        self.assertEqual(vars(self.m.objectTables['RenderSourceModel']['full-model']),before)
    def test_unproven_groups_stay_separate(self):
        self.m.objectTables['RenderPartAsset']['a'].grouping_certified=False
        self.assertEqual(plan(self.m,'assembly-preview')['render_shapes'],3)
    def test_visibility_lifetime_keeps_parts_separate(self):
        self.m.objectTables['RenderPartAsset']['a'].visibility_group='only-stage-2'
        self.assertEqual(plan(self.m,'assembly-preview')['render_shapes'],3)
    def test_static_merge_refuses_animation(self):
        self.m.objectTables['RenderSession']['assembly-preview'].aggregation='material-snapshot'
        with self.assertRaisesRegex(ValueError,'single static'):plan(self.m,'assembly-preview')
    def test_missing_part_never_silently_omitted(self):
        del self.m.objectTables['RenderPartAsset']['b']
        with self.assertRaisesRegex(ValueError,'not been built'):plan(self.m,'assembly-preview')
    def test_unknown_assets_and_levels_do_not_become_estimated_geometry(self):
        r=configure_session(self.m,session='assembly-preview',level='high')
        self.assertFalse(r['ok']);self.assertIn('not been built',r['reason'])
    def test_per_part_override(self):
        a=copy.deepcopy(vars(self.m.objectTables['RenderPartAsset']['a']));a.update(name='a-high',level_ref='high',triangles=200)
        save(self.m,rows.RenderPartAsset,a)
        configure_session(self.m,session='assembly-preview',part='a',level='high')
        self.assertEqual(plan(self.m,'assembly-preview')['triangles'],400)
    def test_no_benchmark_no_pass(self):
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'unassessed')
    def test_matched_benchmark_and_headroom(self):
        benchmark(self.m)
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'feasible-on-measured-device')
        benchmark(self.m,realtime_p95_ms=30)
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'not-recommended')
    def test_config_change_invalidates_benchmark(self):
        benchmark(self.m)
        self.m.objectTables['RenderSession']['assembly-preview'].samples=64
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'unassessed')
    def test_record_no_realtime_deadline_but_memory_limits_remain(self):
        self.m.objectTables['RenderSession']['assembly-preview'].mode='record'
        benchmark(self.m,realtime_p95_ms=99999)
        a=assess_session(self.m,'assembly-preview')
        self.assertEqual(a['status'],'feasible-on-measured-device');self.assertEqual(a['output_frames'],900)
        self.assertAlmostEqual(a['estimated_hours'],(900*2+300*.1)/3600)
        benchmark(self.m,peak_ram_mib=4000)
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'not-recommended')
    def test_record_disk_limit(self):
        self.m.objectTables['RenderSession']['assembly-preview'].mode='record'
        benchmark(self.m,bytes_per_image=10**9)
        self.assertIn('disk',assess_session(self.m,'assembly-preview')['reason'])
    def test_playback_ignores_mesh_and_solver_cost(self):
        s=self.m.objectTables['RenderSession']['assembly-preview'];s.mode='playback';s.recording_ref='finished'
        save(self.m,rows.RenderRecordingJob,dict(get_defaults(rows.RenderRecordingJob),name='finished',status='complete',configuration_sha256='b'*64,artifact_manifest_json='[{"artifact_ref":"image:test"}]'))
        self.m.objectTables['RenderPartAsset']={}
        benchmark(self.m,realtime_p95_ms=10000,peak_ram_mib=99999,peak_gpu_mib=99999)
        self.assertEqual(assess_session(self.m,'assembly-preview')['status'],'feasible-on-measured-device')
    def test_engine_analysis_and_solution(self):
        benchmark(self.m)
        result=call_analysis(self.m,'mech-render-assess',{'session':'assembly-preview'})
        self.assertEqual(result['status'],'feasible-on-measured-device')
        solution=next(s for s in SEED_RENDER_SOLUTIONS if s['name']=='mech-run-render-assess')
        trace=gb.execute(json.loads(solution['definition']),manager=self.m,params={'session':'assembly-preview'})
        self.assertEqual(trace.final_return_value['status'],'feasible-on-measured-device')
    def test_record_requires_camera_and_worker(self):
        s=self.m.objectTables['RenderSession']['assembly-preview'];s.mode='record'
        j=prepare_recording(self.m,'assembly-preview');self.assertTrue(j['ok'])
        self.assertIn('worker',execute_recording(self.m,j['job'])['error'])
        self.m.objectTables['RenderCamera']={}
        self.assertFalse(prepare_recording(self.m,'assembly-preview')['ok'])
    def test_transient_recording_and_cleanup(self):
        s=self.m.objectTables['RenderSession']['assembly-preview'];s.mode='record';s.frame_end=2
        benchmark(self.m);j=prepare_recording(self.m,'assembly-preview')
        class Driver:
            active=False;images=0;released=0;finished=False
            def begin(self,p):pass
            def advance(self,t,f):
                assert not self.active
                self.active=True;return f
            def render(self,state,camera,frame):
                assert self.active
                self.images+=1;return f'image:{frame}:{camera["name"]}'
            def release(self,state):self.active=False;self.released+=1
            def finish(self):self.finished=True
        d=Driver();self.m.render_recording_driver=d
        result=execute_recording(self.m,j['job'])
        self.assertTrue(result['ok']);self.assertEqual(d.images,6);self.assertEqual(d.released,2);self.assertTrue(d.finished)
        self.assertFalse(execute_recording(self.m,j['job'])['ok'])
    def test_record_failure_releases_state_and_preserves_partial_output(self):
        s=self.m.objectTables['RenderSession']['assembly-preview'];s.mode='record';s.frame_end=2
        benchmark(self.m);j=prepare_recording(self.m,'assembly-preview')
        class Driver:
            released=False;finished=False;count=0
            def begin(self,p):pass
            def advance(self,t,f):return object()
            def render(self,state,camera,frame):
                self.count+=1
                if self.count==2:raise RuntimeError('out of disk')
                return 'image:first'
            def release(self,state):self.released=True
            def finish(self):self.finished=True
        d=Driver();self.m.render_recording_driver=d
        result=execute_recording(self.m,j['job'])
        self.assertFalse(result['ok']);self.assertEqual(result['completed_images'],1)
        self.assertTrue(d.released and d.finished)
    def test_asset_worker_missing_is_explicit(self):
        from mech.custom.visualization.engine import build_session_level
        result=build_session_level(self.m,'assembly-preview')
        self.assertFalse(result['ok']);self.assertIn('not built',result['error'])
    def test_source_revision_is_immutable(self):
        from mech.custom.visualization.engine import register_source
        source=vars(self.m.objectTables['RenderSourceModel']['full-model']).copy()
        source['source_sha256']='c'*64
        result=register_source(self.m,source,[])
        self.assertFalse(result['ok'])
        self.assertEqual(self.m.objectTables['RenderSourceModel']['full-model'].source_sha256,'a'*64)
    def test_source_import_validates_before_writing(self):
        from mech.custom.visualization.engine import register_source
        source=vars(self.m.objectTables['RenderSourceModel']['full-model']).copy();source['name']='new'
        a=vars(self.m.objectTables['RenderPartAsset']['a']).copy();a.update(name='new:a',model_ref='new',physical_geometry_usable=True)
        self.assertFalse(register_source(self.m,source,[a])['ok'])
        self.assertNotIn('new',self.m.objectTables['RenderSourceModel'])
    def test_benchmark_worker_result_uses_exact_configuration(self):
        from mech.custom.visualization.engine import benchmark_session
        self.assertFalse(benchmark_session(self.m,'assembly-preview')['ok'])
        class Worker:
            def measure(self,p,minimum_frames):
                return dict(frame_count=minimum_frames,realtime_p95_ms=10,peak_ram_mib=500,peak_gpu_mib=100)
        self.m.render_benchmark_driver=Worker()
        self.assertEqual(benchmark_session(self.m,'assembly-preview')['status'],'feasible-on-measured-device')
    def test_native_page_actions_use_engine_and_no_json_columns(self):
        from mech.mech_visualization_page import SEED_MECH_RENDER_PAGE_DISPLAYS
        data=json.loads(SEED_MECH_RENDER_PAGE_DISPLAYS[0]['definition'])
        items=[i for r in data['rows']+[r for t in data['tabs'] for r in t['rows']] for i in r['items']]
        for i in items:
            inputs=i['componentProps']['inputs']
            self.assertNotIn('_json',inputs.get('columns',''))
            for k in ('rowAction','editAction'):
                if k in inputs:self.assertEqual(inputs[k]['path'],'/executeSolutionStepped')

if __name__=='__main__':unittest.main()
