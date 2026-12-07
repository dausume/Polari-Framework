# SPDX-License-Identifier: GPL-3.0-or-later
"""Editable NopSCADlib MakerbeamXL abstraction, native exports and evidence.
Run FreeCADCmd with MAKERBEAM_OUT. Canonical model is mm, beam +z from end0.
Not exact Voron/vendor stock; see independent source-profile comparison.
"""
import os,sys,json,hashlib,math
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parents[2]))
import FreeCAD as App
import Part,MeshPart
from native_extrusions import build
from mech.custom.profiles.makerbeam_xl import profile_spec,opt_in_rows,volume_and_mass

def main():
 out=Path(os.environ['MAKERBEAM_OUT']);out.mkdir(parents=True,exist_ok=True)
 spec=profile_spec(200);dims=spec['dimensions_mm']
 doc=App.newDocument('MakerbeamXL_NopSCADlib')
 sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
 for i,(key,val) in enumerate(dims.items(),1):
  alias='Length' if key=='L' else 'Profile_'+key
  sheet.set('A'+str(i),alias);sheet.set('B'+str(i),str(val));sheet.setAlias('B'+str(i),alias)
 doc.recompute()
 group=doc.addObject('App::Part','Beam')
 group.addProperty('App::PropertyString','PolariRow','Polari');group.PolariRow='MechPartInstance:makerbeam-xl-reference'
 for key,val in [('ProfileKey',spec['profile_key']),('SourceSHA256',spec['source']['sha256']),('GeometrySourceSHA256',spec['geometry_source']['sha256']),('Scope','NopSCADlib mathematical abstraction; not exact Voron/vendor stock'),('Adjustability','Edit Parameters.Length in mm; profile-dimension edits create a custom design outside pinned profile identity')]:
  group.addProperty('App::PropertyString',key,'Polari');setattr(group,key,val)
 p={k:'Parameters.'+('Length' if k=='L' else 'Profile_'+k) for k in dims}
 shape=build(doc,group,p)
 shape.Label='MakerbeamXL source-defined profile'
 sys.path.append(str(Path(App.getResourceDir())/'Mod/Assembly'))
 from native_gui import save_document
 entries=[];area=None
 for length in [80,100,200]:
  sheet.set(sheet.getCellFromAlias('Length'),str(length));doc.recompute()
  s=shape.Shape
  assert s.isValid() and len(s.Solids)==1
  bounds=[s.BoundBox.XLength,s.BoundBox.YLength,s.BoundBox.ZLength]
  assert max(abs(a-b) for a,b in zip(bounds,[15,15,length]))<1e-7
  measured_area=s.Volume/length
  if area is None:area=measured_area
  assert abs(measured_area-area)<1e-8
  faces=[f for f in s.Faces if f.BoundBox.ZLength<1e-7 and abs(f.CenterOfMass.z)<1e-7]
  assert len(faces)==1 and abs(faces[0].Area-area)<1e-7
  section=faces[0];mi=section.MatrixOfInertia
  assert abs(mi.A11-mi.A22)<1e-6 and abs(mi.A12)<1e-6
  stem='makerbeam-xl-L'+str(length)
  group.addProperty('App::PropertyString','VariantRef','Polari') if 'VariantRef' not in group.PropertiesList else None
  rows=opt_in_rows(length);group.VariantRef=rows['MechPartVariant'][0]['name']
  (out/(stem+'.profile.json')).write_text(json.dumps(profile_spec(length),indent=2)+'\n')
  (out/(stem+'.rows.json')).write_text(json.dumps(rows,indent=2)+'\n')
  save_document(doc,out/(stem+'.FCStd'))
  Part.export([shape],str(out/(stem+'.step')))
  imported=Part.Shape();imported.read(str(out/(stem+'.step')))
  assert imported.isValid() and len(imported.Solids)==1 and abs(imported.Volume-s.Volume)<1e-5
  mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.02,AngularDeflection=.1,Relative=False)
  mesh.write(str(out/(stem+'.stl')))
  assert mesh.isSolid()
  assert abs(abs(mesh.Volume)-s.Volume)/s.Volume<.002
  entry={'name':stem,'profile_key':spec['profile_key'],'length_mm':length,'section_area_mm2':area,'volume_mm3':s.Volume,'section_Ixx_mm4':mi.A11,'section_Iyy_mm4':mi.A22,'section_Ixy_mm4':mi.A12,'bounds_mm':bounds,'valid_solids':1,'mesh_closed':True,'mesh_volume_error_fraction':abs(abs(mesh.Volume)-s.Volume)/s.Volume,'frame':'mm, section center at end0, +z','math':volume_and_mass(length,area_mm2=area,area_basis='measured native FreeCAD BRep section, source-defined NopSCADlib profile'),'files':{ext:stem+'.'+ext for ext in ['FCStd','step','stl','profile.json','rows.json']}}
  entries.append(entry)
 # Verify saved native parameter dependencies survive reopening, not just static shape export.
 App.closeDocument(doc.Name)
 restored=App.openDocument(str(out/'makerbeam-xl-L200.FCStd'))
 restored.Parameters.set(restored.Parameters.getCellFromAlias('Length'),'137.5');restored.recompute()
 final=next(o for o in restored.Objects if o.Label=='MakerbeamXL source-defined profile')
 assert final.Shape.isValid() and abs(final.Shape.Volume-area*137.5)<1e-6
 assert abs(final.Shape.BoundBox.ZLength-137.5)<1e-7
 App.closeDocument(restored.Name)
 for e in entries:
  e['sha256']={k:hashlib.sha256((out/v).read_bytes()).hexdigest() for k,v in e['files'].items()}
 report={'schema':'polari.beam-assets/1','profile_spec':spec,'assets':entries,'reopen_length_edit_mm':137.5,'reopen_recompute_pass':True,'section_measurement_basis':'FreeCAD BRep, not independent physical measurement','freecad_version':App.Version(),'source_helper_sha256':hashlib.sha256((HERE/'native_extrusions.py').read_bytes()).hexdigest(),'limitations':['No threads, tap depth, cross drilling, slot nut fit, alloy, load rating or material assigned.','Profile differs from Voron master STEP; corner centers5.175mm vs5mm and contour differences.','Shape dimensions are editable native spreadsheet expressions; editing profile values changes source identity.'],'blender_contract':{'mesh_coordinates':'mm','convert_to_metres_once':True,'apply_placement_again':False,'canonical_axis':'+z','origin':'section center at end0','preview_offsets':'display transforms only; keep canonical mesh coordinates'}}
 (out/'ASSETS.json').write_text(json.dumps(report,indent=2)+'\n')
 print('MAKERBEAM_ASSETS_PASS',json.dumps({'lengths':[80,100,200],'section_area_mm2':area,'reopen_edit_mm':137.5}),flush=True)
main()
