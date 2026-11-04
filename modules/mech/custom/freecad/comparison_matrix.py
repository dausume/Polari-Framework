"""@module mech.custom.freecad.comparison_matrix
Build six-row fixture matrices from measured artifacts and current named analyses.
Run from framework: PYTHONPATH=.:modules python3 -m mech.custom.freecad.comparison_matrix [output-directory]
This aggregates evidence; it does not manufacture missing solver or GUI results.
"""
import hashlib,json,sys
from pathlib import Path
from mech.custom.freecad.export_fixture_rows import export


def build(output=None):
    root=Path(__file__).resolve().parent.parent/'reference'
    output=Path(output) if output else root/'comparison'
    dependencies={}
    def read(relative):
        p=root/relative;data=p.read_bytes();dependencies[relative]=hashlib.sha256(data).hexdigest()
        return json.loads(data)
    def row(freecad,polari,tolerance,verdict,reason,evidence):
        return dict(freecad=freecad,polari=polari,tolerance=tolerance,verdict=verdict,reason=reason,evidence=evidence)
    current=export();fixtures={f['assembly']['name']:f for f in current['fixtures']}
    catalogue={name:value for f in current['fixtures'] for name,value in f['variants'].items()}
    audit=root/'motion-grammar/SOURCE_AUDIT.md';dependencies[str(audit.relative_to(root))]=hashlib.sha256(audit.read_bytes()).hexdigest()
    measured={name:read(name+'/COMPARE.json') for name in ['mfx-1','mfx-2','mfx-3']}
    inputs={name:read(name+'/INPUT.json') for name in measured}
    # Check measurement provenance before deriving any matrix verdict.
    for name in measured:
        reference=read(name+'/REFERENCE.json')
        assert reference['files']['COMPARE.json']['sha256']==dependencies[name+'/COMPARE.json'], name+' comparison hash differs'
    wb=read('fasteners/COMPARE.json');gf=read('gridfinity/COMPARE.json')
    motion=read('mfx-3/POLARI_COMPARE.json')
    bracket_fit=read('bracket-slot-fit/COMPARE.json')
    drawer_fit=read('mfx-3/fit/COMPARE.json')
    drawer_fit_ref=read('mfx-3/fit/REFERENCE.json')
    assert drawer_fit_ref['files']['COMPARE.json']['sha256']==dependencies['mfx-3/fit/COMPARE.json']
    model_sha=hashlib.sha256((root/'mfx-3/mfx-3.FCStd').read_bytes()).hexdigest()
    assert drawer_fit['model_sha256']==drawer_fit_ref['model_sha256']==model_sha
    for i,item in enumerate(motion['position']):
        p=root/f'mfx-3/motion-{i}.csv';sha=hashlib.sha256(p.read_bytes()).hexdigest()
        assert sha==item['comparison']['csv_sha256'];dependencies[str(p.relative_to(root))]=sha
    geometries=[]
    for variant,native,workbench,notes in [
        ('iso4762-M4x10',measured['mfx-1']['geometry']['screw-1'],wb['records']['M4x10Unthreaded'],
         'Smooth screw detail only; modeled threads are a different comparison.'),
        ('gridfinity-bin-2x2x6',measured['mfx-2']['geometry']['bin'],gf['records']['CatalogueBin2x2x6'],
         'Volume passes independently of profile equivalence: native lip rises 4.4 mm, WB 4 mm; native finishing fillet is missing.')]:
        error=abs(native['volume_mm3']-workbench['volume_mm3'])/workbench['volume_mm3']
        geometries.append({'variant':variant,'polari_dims_model':native,'workbench':workbench,
                           'relative_volume_error':error,'volume_tolerance':0.01,
                           'volume_verdict':'match' if error<=0.01 else 'diverges','note':notes})
    extrusion_wb=read('extrusion-workbench/COMPARE.json')
    extrusion_ref=read('extrusion-workbench/REFERENCE.json')
    assert extrusion_ref['files']['COMPARE.json']['sha256']==dependencies['extrusion-workbench/COMPARE.json']
    assert extrusion_ref['native_compare_sha256']==dependencies['mfx-1/COMPARE.json']
    extrusion=next(r for r in extrusion_wb['comparisons'] if r['case']=='CatalogueParameters')
    geometries.append({'variant':'extrusion-2020-L300','polari_dims_model':extrusion['polari_native'],
                       'workbench':extrusion['workbench'],'relative_volume_error':extrusion['relative_volume_error'],
                       'volume_tolerance':extrusion['tolerance'],'volume_verdict':extrusion['volume_verdict'],
                       'corner_rounding_delta':extrusion_wb['corner_rounding_delta'],
                       'note':'Independent bundled BIM TSLOT generator with mapped catalogue parameters passes the 1% volume gate; its omitted corner fillets account for the entire delta. Default BIM preset is a different profile.'})
    reports={}
    for short,assembly in [('mfx-1','mfx-1'),('mfx-2','mfx-2'),('mfx-3','mfx-3-drawer-cassette')]:
        f=fixtures[assembly];m=measured[short];rows={}
        same_variants=inputs[short]['variants']==f['variants']
        same_geometry_inputs=set(inputs[short]['variants'])==set(f['variants']) and all(
            old['variant']['dims_json']==f['variants'][name]['variant']['dims_json'] and old['features']==f['variants'][name]['features']
            for name,old in inputs[short]['variants'].items())
        metadata_changes={name:sorted(k for k in set(old['variant'])|set(f['variants'][name]['variant'])
                                     if old['variant'].get(k)!=f['variants'][name]['variant'].get(k))
                          for name,old in inputs[short]['variants'].items() if name in f['variants']}
        metadata_changes={name:keys for name,keys in metadata_changes.items() if keys}
        rows['dof']=row(m['freecad_remaining_dof'],f['polari_dof']['assembly_mobility'],0,'unverified',
                        'FreeCAD solved-rank DOF evidence is unavailable. solve_return is not a remaining-DOF count; Polari is a count, not a rank test.',[short+'/COMPARE.json','motion-grammar/SOURCE_AUDIT.md'])
        physical={'invalid_solid_count':sum(not g['valid'] for g in m['geometry'].values())}
        if short=='mfx-2':
            physical.update(overlap_mm3=m['overlap_mm3'],gap_mm=m['gap_mm'])
            fit_reason='Zero Polari row conflicts do not prove seating: the native bin and plate remain separated under the row joint frames.'
            fit_verdict='diverges' if m['gap_mm']>1e-7 else 'unverified'
        else:
            pairs=m['pair_geometry'];physical.update(overlapping_pair_count=sum(p['overlap_mm3']>1e-7 for p in pairs),
                max_overlap_mm3=max((p['overlap_mm3'] for p in pairs),default=0),pair_checks=pairs)
            fit_reason=('Legacy cap-screw/T-nut stacks and E2020 profiles violate the corrected bracket requirements (integrated grub screws and source E2020t); nominal-thread overlaps and unresolved placements require physical interpretation.' if short=='mfx-1' else
                        'Slide envelopes and row placements are not resolved raceway/mounting geometry. Overlap counts alone cannot establish physical fit.')
            fit_verdict='diverges' if f['polari_fit']['conflict_count'] else 'unverified'
        rows['fit']=row(physical,f['polari_fit'],{'overlap_mm3':1e-7,'gap_mm':1e-7,'expected_conflicts':0},fit_verdict,fit_reason,[short+'/COMPARE.json'])
        if short=='mfx-3':
            rows['fit']['freecad']['sampled_travel']=drawer_fit
            rows['fit']['evidence'].append('mfx-3/fit/COMPARE.json')
            if drawer_fit['native_overlapping_pairs']:
                rows['fit']['verdict']='diverges'
                rows['fit']['reason']='Native cabinet, drawer and baseplate solids overlap under the saved seed placements, independently of slide-envelope collisions; Polari reports no row conflicts. Empty mate features and drawer dimensional/frame knobs leave this fixture physically unresolved. Travel evidence is sampled, not continuous.'
            fc=[];po=[];errors=[]
            for item in motion['position']:
                c=item['comparison'];samples=c['samples']
                fc.append({'formula':item['formula'],'positions_mm':[s['freecad_mm'] for s in samples]})
                po.append({'formula':item['formula'],'positions_mm':[s['polari_mm'] for s in samples]})
                errors.append({'formula':item['formula'],'max_abs_err_mm':c['max_abs_err_mm'],'compared_frames':c['compared']})
            passed=all(e['max_abs_err_mm']<=1e-9 and e['compared_frames']==16 for e in errors)
            rows['motion']=row(fc,po,{'position_mm':1e-9,'frames_per_formula':16},'match' if passed else 'diverges',
                                'Three prescribed-position formulas; pre-motion frame reported separately in source evidence.', ['mfx-3/POLARI_COMPARE.json'])
            rows['motion']['errors']=errors
            rows['motion']['force_cases']=[{'case':v['case'],'verdict':'no-freecad-form','reason':v['reason']} for v in motion['force']]
            mass=m['mass']
            rows['mass']=row({'shell_kg':mass['derived_shell_kg'],'volume_mm3':mass['shell_volume_mm3'],
                             'density_kg_m3':mass['density_kg_m3'],'material_row':mass['material_row'],'basis':'derived'},
                            {'loaded_total_kg':motion['loaded_resultant']['total_mass_kg'],'aggregate_box_knob_kg':mass['polari_box_load_kg']},None,'different-scope',
                            'FreeCAD measures the 3-mm PLA shell only. Polari load includes box/front/baseplate aggregate and eight loaded bins; do not replace its 1.2-kg aggregate with shell mass.',
                            ['mfx-3/COMPARE.json','mfx-3/POLARI_COMPARE.json'])
            shell=read('mfx-3/shell-load/COMPARE.json')
            shell_ref=read('mfx-3/shell-load/REFERENCE.json')
            shell_input=read('mfx-3/shell-load/INPUT.json')
            from mech.mech_motion_seed import SEED_MECH_LOAD_CASES
            assert shell_input==next(c for c in SEED_MECH_LOAD_CASES if c['name']=='mfx-3-shell-derived')
            assert shell_ref['files']['COMPARE.json']['sha256']==dependencies['mfx-3/shell-load/COMPARE.json']
            assert shell_ref['input_sha256']==dependencies['mfx-3/shell-load/INPUT.json']
            assert shell_ref['model_sha256']==model_sha
            rows['mass']['shell_only_load_case']=shell
            rows['mass']['evidence'].append('mfx-3/shell-load/COMPARE.json')
        else:
            rows['motion']=row(None,None,None,'no-freecad-form','This fixed fixture has no motion case; required prescribed/force cases belong to mfx-3.',[])
            rows['mass']=row(None,None,None,'no-freecad-form','No load-case mass counterpart is declared for this static fixture. The specified shell/load comparison belongs to mfx-3.',[])
        counts=m['bom_comparison'];expected={v['ref'].removeprefix('pc-mech-'):v['quantity'] for v in json.loads(f['composition_node']['members_json'])}
        rows['bom']=row(counts['freecad'],expected,0,'match' if counts['freecad']==expected else 'diverges',
                        'Native Assembly BOM quantities compared with current composition-node members; BOM equality does not certify physical fit.',[short+'/COMPARE.json'])
        rows['geometry']=row({'selected_variants':geometries},
                             {g['variant']:{'dims':catalogue[g['variant']]['variant']['dims_json'],'analysis':catalogue[g['variant']]['_analysis']} for g in geometries},
                             {'relative_volume':0.01},'match' if all(g['volume_verdict']=='match' for g in geometries) else 'diverges',
                             'All three selected variants pass the independent workbench 1% volume gate. This is a volume verdict; bin lip and extrusion corner detail differences remain explicit, and GUI equivalence is unverified.',
                             ['mfx-1/COMPARE.json','mfx-2/COMPARE.json','fasteners/COMPARE.json','gridfinity/COMPARE.json','extrusion-workbench/COMPARE.json'])
        assert set(rows)=={'dof','fit','motion','mass','bom','geometry'}
        reports[short]={'assembly':assembly,'acceptance_complete':False,'current_variant_snapshot_matches_measured_input':same_variants,
                        'current_geometry_dims_and_features_match_measured_input':same_geometry_inputs,'variant_changed_fields':metadata_changes,
                        'rows':rows,'source':'Recorded FreeCAD/motion comparisons plus current offline static rows through named AnalysisDefinition calls',
                        'current_seed_sha256':current['source_sha256'],'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        if short=='mfx-1':
            reports[short]['clearance_coupon_control']=read('mfx-1/negative/COMBINED.json')
            reports[short]['negative_control']=read('threaded-bracket-negative/COMPARE.json')
            negative_ref=read('threaded-bracket-negative/REFERENCE.json')
            assert negative_ref['files']['COMPARE.json']['sha256']==dependencies['threaded-bracket-negative/COMPARE.json']
            reports[short]['source_corner_profile_controls']=bracket_fit
    for name,report in reports.items():
        report['evidence_sha256']=dependencies
        target=output/name;target.mkdir(parents=True,exist_ok=True)
        (target/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return reports


if __name__=='__main__':
    reports=build(sys.argv[1] if len(sys.argv)>1 else None)
    print(json.dumps({n:{k:r['verdict'] for k,r in v['rows'].items()} for n,v in reports.items()},indent=2))
