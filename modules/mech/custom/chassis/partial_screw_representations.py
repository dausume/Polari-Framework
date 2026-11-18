"""Existing M3x30 standard and M3x35 engineering identities, explicit alternatives.

Native rounded button geometry remains primary. Wholebody basic math has a
cylindrical head and flat socket; nominal dimension agreement is not geometry,
material, collision or source-occurrence equivalence. No catalog/live writes.
"""
import copy,json,shutil
from pathlib import Path
from .corner_rows import _j,_require,_sha
from .representation_bindings import bind,_file
from .catalog_assets import match

PINS={'fasteners/m3x30/PACKAGE.json':'1d1a3b66687c897229319d57c0db8c4b03bed1546b6e83959b417fd20b1be441',
      'long-fastener-candidates/MANIFEST.json':'5d6e86250b6896953fc02227ebeef8bef5cdde5d644e15a1d10f67e34f01a0a1',
      'long-fastener-native/MANIFEST.json':'893f19d2d842b9392737aa9e37f3e24011394fbb9a4aebad2fa1b0a7fd0262ce',
      'partial-screw-math/MANIFEST.json':'c534b487ab94fe3da6ed4395c3741573f9ea921f5d546497204167cfc04acde3'}
IDS={30:'iso7380-1-M3x30',35:'study-button-M3x35-b18'}
NOTE='Native primary; math cylindrical head/flat-bottom hex socket/basic RH thread differ from rounded button, tapered/chamfered socket and native thread. Thread phase unregistered; no geometry equivalence, wholemodel conservative collision, fit, mass or material certification.'


def build(package_root):
    from mech.mech_catalog_seed import SEED_PART_VARIANTS,SEED_FEATURES
    root=Path(package_root).resolve();parents={};inputs=[]
    for path,digest in PINS.items():
        rec={'path':path,'sha256':digest};parents[str(Path(path).parent)]=json.loads(_file(root,rec).read_text())['files'];inputs.append(rec)
    def asset(package,relative,fmt=None):
        files=parents[package];_require(relative in files,'consumed input absent from pinned manifest')
        value=files[relative];digest=value['sha256'] if isinstance(value,dict) else value
        record={'path':package+'/'+relative,'sha256':digest};_file(root,record)
        if record not in inputs:inputs.append(copy.deepcopy(record))
        if fmt:record['format']=fmt
        return record
    def read(package,relative):return json.loads(_file(root,asset(package,relative)).read_text())
    native30=read('fasteners/m3x30','REPORT.json');rows30=read('fasteners/m3x30','ROWS.json')['rows'];native35=read('long-fastener-native','REPORT.json');rows35=read('long-fastener-candidates','ROWS.json')['rows']
    variants=[]
    for length,identity in IDS.items():
        package='fasteners/m3x30' if length==30 else 'long-fastener-native';native=native30 if length==30 else native35
        srcrows=rows30 if length==30 else rows35;variant=next(x for x in srcrows['MechPartVariant'] if x['name']==identity);dims=json.loads(variant['dims_json'])
        _require(all(type(dims[k]) in (int,float) and dims[k]==v for k,v in {'d':3,'P':.5,'b':18,'L':length,'dk':5.7,'k':1.65,'s_mean':2.03,'t_min':1.04}.items()),'existing nominal specification mismatch')
        if length==30:
            canonical=next(x for x in SEED_PART_VARIANTS if x['name']==identity)
            _require(_j(variant)==_j(canonical),'existing canonical30 identity changed')
            match(native,[canonical]);features=[x for x in SEED_FEATURES if x['variant_ref']==identity]
        else:
            _require(variant['family_ref']=='study-button-m3-long' and native['candidate_variant']==identity and native['standard_conformant'] is False,'35engineering identity mismatch')
            _require(native['status']=='passed' and 'b18' in native['algorithm'],'35native qualification missing');features=[x for x in srcrows['MechFeature'] if x['variant_ref']==identity]
        fieldrec=asset('partial-screw-math','M3x'+str(length)+'-FIELD.json','JSON');field=json.loads(_file(root,fieldrec).read_text());s=field['screw_spec']
        expected={'length_mm':length,'nominal_thread_length_mm':18,'shaft_radius_mm':1.5,'head_radius_mm':2.85,'head_height_mm':1.65,'socket_af_mm':2.03,'socket_depth_mm':1.04}
        _require(all(type(s[k]) in (int,float) and s[k]==v for k,v in expected.items()),'math nominal specification mismatch')
        _require(s['candidate_identity']==identity and s['thread_region_mm']==[-length,-length+18] and s['shaft_region_mm']==[-length+18,0],'math identity/thread regions mismatch')
        _require(s['thread']['gender']=='external' and s['thread']['handedness']=='RH' and s['thread_phase_registered'] is False,'math thread qualification mismatch')
        component=identity+'-whole-study-component';rows={'MechPartVariant':[copy.deepcopy(variant)],'MechFeature':copy.deepcopy(features),
            'PartComponentDefinition':[dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes=NOTE+' Component default quantity is not an installed/procurement count.')]}
        representations=[]
        for label,kind,fmt,units in [('native','native-cad','FreeCAD','mm'),('step','native-cad','STEP','mm'),('mesh','mesh','STL','mm'),('math','composed-field','JSON','cm')]:
            rec=fieldrec if label=='math' else asset(package,identity+{'native':'.FCStd','step':'.step','mesh':'.stl'}[label],fmt)
            rep=dict(id=identity+'-'+label,variant_ref=identity,component_ref=component,kind=kind,units=units,asset=rec,
                frame={'coordinates':'component-local','transform_policy':'scale-then-rigid','to_component':[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],
                    'basis':'Head undersideZ0, tip−L, headtop1.65mm for both native andmath. Math coordinatescm scale10once thenidentity; internal w=z+L translation preserves RH, no reflection.'},
                qualification={'geometry_model':'Wholebody basic mathematical study' if label=='math' else 'Pinned WB rounded button-head partial-thread candidate',
                    'status':'nominal specification matched, qualified alternative only','coverage':'whole-part','limits':[NOTE,'Native30standard-range versus35engineeringlength exception remain separate identities.','Source30smooth screw underheadZ−1.65 differscandidate0: translation−1.65 would require separate source-instance binding; none applied here.'],
                    'evidence':[asset(package,'REPORT.json'),asset('partial-screw-math','REPORT.json')]})
            if label=='native':rep['object_ref']='Fastener'
            if label=='math':rep.update(offset_ref=field['offset_ref'],final_field_ref=field['field_ref'])
            representations.append(rep)
        binding=bind(rows,variant_ref=identity,component_ref=component,representations=representations,package_dir=root)
        variants.append({'variant_ref':identity,'length_mm':length,'standard_table_member':length==30,'rows':rows,'representations':binding,
            'native_primary':identity+'-native','thread_region_signed_Z_mm':[-length,-length+18],'thread_region_distance_from_underhead_mm':[length-18,length],
            'usable_engagement_mm':None,'canonical_feature_pose_geometry_verified':False,'math_thread_phase_registered':False,'no_source_PD_binding':True,'installed_quantity':None,
            'feature_extent_note':'Catalog thread extent18 is nominal. Existing30threadfeature origin0 doesnot locate its partialthread start−12; do not use that annotation as a contact-placement origin. Sidecar signedregions define the study, with no canonicalfeature rewrite or usableengagement claim.'})
    return {'schema':'polari.partial-screw-qualified-representations.v1','variants':variants,'input_files':inputs,'parent_manifest_pins':copy.deepcopy(PINS),
        'new_families_created':False,'canonical_rows_mutated':False,'source_occurrences_rebound':False,'installed_instances':False,
        'automatic_substitution_allowed':False,'collision_approved':False,'fit_approved':False,'limits':NOTE}


def validate(bundle,package_root):
    _require(_j(bundle)==_j(build(package_root)),'changed representation identity/specification/frame/qualification')
    return True


def export_bundle(package_root,out_dir):
    result=build(package_root);root=Path(package_root).resolve();out=Path(out_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    for record in result['input_files']:
        src=_file(root,record);dest=(out/record['path']).resolve();_require(dest.is_relative_to(out),'export path escapes package');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
    validate(result,out);(out/'BINDINGS.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');return result
