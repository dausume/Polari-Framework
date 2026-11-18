"""Explicit opt-in geometric alternatives for two pinned source131 occurrences.

No canonical rows, original poses or quantities are changed. These are qualified
geometric candidates, never approved collision/fit assets. Selection is an
explicit return value for a caller, not an installation or scene mutation.
"""
import copy,json,shutil
from pathlib import Path
from .corner_rows import _sha,_j,_require

SCHEMA='polari.source-mesh-candidate-overlay.v1'
PARENTS={'frame-hardware-rows/MANIFEST.json':'b633ef0d34d39b540dd7d92ecff599edb628b25658e427b6f174138a6d6aa458',
         'open-mesh-diagnostics/MANIFEST.json':'1926bd393dac6f7d065c5e4e0eabb8ceddb0cde532a974b991d0f007e68ce250'}
CASES={2452887:'ZERO-AREA-CANDIDATE.json',2452939:'CONE-PATCH-CANDIDATE.json'}
IDENTITY={'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}


def _file(root,relative,expected):
    _require(isinstance(relative,str) and relative and not Path(relative).is_absolute() and '..' not in Path(relative).parts,'asset path must be confined package-relative')
    path=(root/relative).resolve();_require(path.is_relative_to(root),'asset path escapes package')
    _require(path.is_file() and _sha(path)==expected,'asset hash mismatch: '+relative)
    return path


def _inputs(package_root):
    root=Path(package_root).resolve();manifests={};used=[]
    for relative,pin in PARENTS.items():
        path=_file(root,relative,pin);manifests[str(Path(relative).parent)]=json.loads(path.read_text())['files'];used.append({'path':relative,'sha256':pin})
    def pinned(package,relative):
        files=manifests[package];_require(relative in files,'asset absent from pinned parent manifest')
        value=files[relative];digest=value['sha256'] if isinstance(value,dict) else value
        rec={'path':package+'/'+relative,'sha256':digest};path=_file(root,rec['path'],digest)
        if rec not in used:used.append(rec)
        return path,rec
    path,rowrec=pinned('frame-hardware-rows','ROWS.json');source=json.loads(path.read_text())
    _require(source['counts']['unique_source_occurrences']==131 and source['counts']['variant_definitions']==52,'source131 identity/count mismatch')
    return root,pinned,used,source,rowrec


def build(package_root):
    root,pinned,used,source,rowrec=_inputs(package_root)
    instances={i['name']:i for i in source['rows']['MechPartInstance']};_require(len(instances)==131,'duplicate source instance identity')
    alternatives=[]
    for pd,filename in CASES.items():
        matches=[b for b in source['geometry_bindings'] if b['source_pd']==pd];_require(len(matches)==1,'ambiguous source PD occurrence')
        b=matches[0];inst=instances[b['instance_ref']];pose=json.loads(inst['placement_json'])
        _require(_j(pose)==_j(IDENTITY) and b['placement_policy']=='world-mesh-identity','world mesh requires unchanged identity pose')
        _require(inst['variant_ref']==b['variant_ref'] and inst['component_ref']==b['component_ref'],'source binding identity mismatch')
        original=b['world_mesh'];_require(original['units']=='mm' and original['placement_baked'] is True and original['closed'] is False,'original mesh qualification changed')
        _,original_rec=pinned('frame-hardware-rows',original['path']);_require(original_rec['sha256']==original['sha256'],'source mesh binding hash mismatch')
        report_path,report_rec=pinned('open-mesh-diagnostics',filename);report=json.loads(report_path.read_text())
        _require(report['source_pd']==pd and report['input']['sha256']==original['sha256'],'candidate provenance source identity mismatch')
        _require(report['collision_approved'] is False and report['fit_approved'] is False,'candidate must not assert collision/fit approval')
        _require(report['manifold']['watertight'] is True and report['manifold']['winding_consistent'] is True,'candidate topology qualification missing')
        if pd==2452887:
            _require(report['geometric_triangle_set_Hausdorff_distance_mm']==0 and report['retained_records_byte_identical'] is True,'zeroarea geometry evidence missing')
        else:
            _require(report['vertices_added']==0 and report['faces_removed']==0 and report['original_faces_byte_identical'] is True,'cone candidate changed original geometry')
            _require(report['native_face_deviation_validation']['status']=='passed bounded samples','cone nativeface qualification missing')
        _,candidate_rec=pinned('open-mesh-diagnostics',report['output']['path']);_require(candidate_rec['sha256']==report['output']['sha256'],'candidate output binding mismatch')
        alternatives.append({'instance_ref':inst['name'],'component_ref':inst['component_ref'],'variant_ref':inst['variant_ref'],'source_pd':pd,
            'source_occurrence_key':b['source_occurrence_key'],'instance_placement':copy.deepcopy(pose),'source_matrix_metadata_only':copy.deepcopy(b['source_matrix_rowmajor']),
            'original':dict(original_rec,format='STL',units='mm',coordinates='world',placement_policy='world-mesh-identity',qualification=original['qualification'],closed=False),
            'candidate':dict(candidate_rec,format='STL',units='mm',coordinates='world',placement_policy='world-mesh-identity',qualification=report['qualification'],closed=True,evidence=report_rec,collision_approved=False,fit_approved=False),
            'default_representation':'original','automatic_substitution_allowed':False,'source_instance_quantity_change':0})
    return {'schema':SCHEMA,'source_rows':rowrec,'parent_manifest_pins':copy.deepcopy(PARENTS),'source_occurrence_count':131,'source_product_definition_count':52,
        'alternatives':alternatives,'input_files':copy.deepcopy(used),'canonical_rows_mutated':False,'source_pose_mutated':False,'new_instances':0,
        'selection_policy':'Original by default. Caller must explicitly request candidate for a specific immutable instance_ref; no automatic substitution or canonical write.',
        'collision_approved':False,'fit_approved':False,'limits':['Candidate mesh topology and bounded geometric evidence only, not source-wide/native equivalence or physical contact certification.','World vertices already contain source transforms; do not apply source_matrix_metadata_only again.','Parent manifests pin original packages; only the listed consumed assets are required for this portable sidecar.']}


def validate(overlay,*,source_bundle,package_root):
    expected=build(package_root)
    _require(_j(overlay)==_j(expected),'stale or modified overlay identity/pose/hash/qualification')
    root=Path(package_root).resolve();source_path=_file(root,expected['source_rows']['path'],expected['source_rows']['sha256'])
    _require(_j(source_bundle)==_j(json.loads(source_path.read_text())),'stale or modified source131 bundle')
    return True


def select(overlay,*,source_bundle,package_root,instance_ref,representation='original'):
    validate(overlay,source_bundle=source_bundle,package_root=package_root)
    _require(type(representation) is str and representation in ('original','candidate'),'explicit original or candidate selector required')
    selected=[x for x in overlay['alternatives'] if x['instance_ref']==instance_ref];_require(len(selected)==1,'unknown candidate-overlay instance_ref')
    entry=selected[0]
    return {'instance_ref':instance_ref,'component_ref':entry['component_ref'],'variant_ref':entry['variant_ref'],'source_pd':entry['source_pd'],
        'representation':representation,'mesh':copy.deepcopy(entry[representation]),'instance_placement':copy.deepcopy(entry['instance_placement']),
        'canonical_rows_mutated':False,'source_count':131,'collision_approved':False,'fit_approved':False,
        'explicit_candidate_requested':representation=='candidate'}


def export_bundle(package_root,out_dir):
    overlay=build(package_root);root=Path(package_root).resolve();out=Path(out_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    for record in overlay['input_files']:
        source=_file(root,record['path'],record['sha256']);dest=(out/record['path']).resolve();_require(dest.is_relative_to(out),'export path escapes package');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
    _require(_j(build(out))==_j(overlay),'portable overlay changed')
    (out/'OVERLAY.json').write_text(json.dumps(overlay,indent=2,allow_nan=False)+'\n')
    return overlay
