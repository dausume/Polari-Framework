"""Static source/exploded inspection; no keyframes or assembly motion."""
import json,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab';SRC=ROOT/'voron-20261117/cad-extract';OUT=ROOT/'chassis-20261118/econ-idler-review'
MANUAL=ROOT/'makerbeam-20261118/econ-task-inputs/VORON_V0.2_Assembly_Manual.pdf'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
def main():
 OUT.mkdir(exist_ok=True);occ=read(SRC/'OCCURRENCES.json');assert occ['length_unit']=='mm'
 assert sha(SRC/'A_Idler_source.step')==occ['source_sha256']
 assert sha(MANUAL)=='69f989092ea63b60a15407ce1c4b4f9e260702330ae00416a059eb705d5170fe'
 measurements=read(OUT/'NATIVE-MEASUREMENTS.json');assert measurements['passed']
 for path,h in measurements['inputs'].items():assert sha(Path(path))==h
 rings={r['occurrence']:r for r in read(SRC/'BEARING_GEOMETRY.json')['bearings']}
 offsets={'Part__Feature005':-15,'Part__Feature003':-5,'Part__Feature004':-5,'Part__Feature006':5,'Part__Feature007':5,'Part__Feature008':15}
 step_keys=dict(zip([r['name'] for r in occ['occurrences']],[20620,20621,20622,20623,20623,20624,20625,20625,20626,20628,20629,20630,20631]));records=[]
 for r in occ['occurrences']:
  verified(SRC,r['mesh']['path'],r['mesh']['sha256']);assert r['mesh']['units']=='mm'
  assert r['mesh']['coordinates']=='common source A Idler frame; object global placement already applied'
  b=r['bounds_optimal_global_mm'];role=rings.get(r['name'],{}).get('inferred_role','source washer / shim candidate' if 'Washer' in r['label'] else 'support or fastening hardware')
  records.append({'occurrence_key':r['name'],'source_step_usage_entity':step_keys[r['name']],'source_label':r['label'],'parent_names':r['parents'],'parent_labels':r['parent_labels'],'mesh':r['mesh'],'role':role,'bearing_geometry_reference':rings.get(r['name']),'axial_y_interval_mm':[b[1],b[4]],'true_mesh_pose':{'origin_mm':[0,0,0],'quaternion_wxyz':[1,0,0,0]},'source_occurrence_matrix_reference_only':r['matrix_global_rowmajor'],'display_offset_mm':[0,offsets.get(r['name'],0),0]})
 stack=sorted([r for r in records if r['occurrence_key'] in offsets],key=lambda r:r['axial_y_interval_mm'])
 report={'schema':'blender.idler-inspection.v1','coordinate_frame':'legacy reduced A Idler source common frame; whole-printer datum mapping UNREVIEWED','units':'mm; Blender vertices converted once to metres','inputs':{str(p):sha(p) for p in [SRC/'OCCURRENCES.json',SRC/'BEARING_GEOMETRY.json',SRC/'EXTRACTION.json',SRC/'A_Idler_source.step',MANUAL,OUT/'NATIVE-MEASUREMENTS.json',ROOT/'chassis-20261118/precision-shim/BASIS.json']},'source_records':records,'stack_axial_order': [r['occurrence_key'] for r in stack],'bearing_groups':[['Part__Feature003','Part__Feature004'],['Part__Feature006','Part__Feature007']],'count_review':{'manual_pdf_page':84,'manual_visual_shims_per_stack':3,'source_washer_occurrences':2,'source_washer_solids_each':1,'source_separate_center_spacer_count':0,'flange_orientation':'Outward: Feature003 radius5.85 spansY133.008916..134.008916; Feature006 radius5.85 spansY140.008916..141.008916. Ring bodies radius5 face inward.','washer_role':'End spacing/shim-like source geometry only; nominal equivalence to manual shim is false.','center_shim_source_occurrence':None,'status':'UNRESOLVED: manual center shim has no separate source occurrence; no shim added','source_stack_total_axial_span_mm':9.0,'manual_candidate_stack_span_if_two_4mm_bearings_and_three_half_mm_shims':9.5,'hypothetical_span_is_not_installed_geometry':True},'comparison':measurements,'scope':'Static inspection only. Offsets are display layout, not removal paths. No collision/contact/load claim, no whole-chassis merge. Source bearings contain rings, not validated rolling elements.','objects':[]}
 for mode in ['source','exploded']:
  scale=.095 if mode=='source' else .068
  target=(.2664,.146,.257) if mode=='source' else (.2664,.137,.26436)
  scene=setup('Idler '+mode,scale,target,(target[0]+.12,target[1]-.045,target[2]+.065));scene.cycles.samples=16
  steel=material(mode+' ring silver',(.48,.55,.62),.8,.29);inner=material(mode+' inner ring',(.25,.3,.36),.7,.35);shim=material(mode+' source washer amber',(.75,.38,.07),.65,.3);plastic=material(mode+' printed support',(.08,.2,.28),0,.6)
  for row in records:
   key=row['occurrence_key']
   if mode=='exploded' and key not in offsets:continue
   bpy.ops.import_mesh.stl(filepath=str(SRC/row['mesh']['path']));o=bpy.context.object;o.name=mode+' '+key
   for v in o.data.vertices:v.co*=.001
   o.data.update();o.rotation_mode='QUATERNION';o.rotation_quaternion=(1,0,0,0)
   off=row['display_offset_mm'] if mode=='exploded' else [0,0,0];o.location=[x*.001 for x in off]
   o.data.materials.append(shim if 'Washer' in row['source_label'] else inner if row['role']=='inner ring' else steel if key in offsets or key[-3:].isdigit() and int(key[-3:])>=9 else plastic)
   o['source_occurrence_key']=key;o['true_pose_origin_mm']=[0.,0.,0.];o['display_offset_mm']=off;o['source_units']='mm';o['conversion_count']=1;o['scope']='Static display offset only; no motion'
   report['objects'].append({'name':o.name,'scene':scene.name,'occurrence_key':key,'digest':digest(o),'offset_mm':off})
  body=('SOURCE POSES | 13 leaf solids, 11 physical occurrences\nLegacy A-idler frame: datum mapping to whole printer unreviewed' if mode=='source' else 'EXPLODED INSPECTION | display offsets only; no assembly motion\nAmber: source washers 3.2 x 7 x 0.5 mm; candidate: 3 x 6 x 0.5 mm\nManual p84: 3 shims / source: 2 washers. Center-shim discrepancy UNRESOLVED')
  label(scene,body,scale);scene['inspection_scope']=report['scope'];scene.frame_start=scene.frame_end=1
 bpy.context.window.scene=bpy.data.scenes['Idler exploded'];bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'idler-stack-inspection.blend'))
 report['blend_sha256']=sha(OUT/'idler-stack-inspection.blend');(OUT/'STACK-INVENTORY.json').write_text(json.dumps(report,indent=2)+'\n');print('IDLER_BUILD_PASS')
if __name__=='__main__':main()
