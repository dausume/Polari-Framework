"""Two distinct sharp spacer candidates; reuses annular_spacer field emitter.

Source native profiles remain comparison evidence, never candidate equivalents.
The native candidates reuse the existing editable annular shim document template.
"""
import json
from pathlib import Path
from ..profiles.annular_spacer import shape_rows
from .corner_rows import _sha,_require
from .representation_bindings import bind,_rigid

DATA={2452888:dict(bore_mm=3.4,center=[-84,16.5,-1.5],sign=1,source_sha256='ceb6a631031b697e8ab4ea6fd7f971769ec842682002614f3b1d54b380e83d77'),
      2452915:dict(bore_mm=3.6,center=[23,16.5,-1.5],sign=-1,source_sha256='d35050ea1ebb9cf5d6e17d49e8f9c68cc67d41deac687ecf11b8e11837d79d44')}
NOTE='Sharp annulus candidate omits four0.4mm45degree source end chamfers. Printed material, density, mass, contact, compression and retention unknown. No source geometry/volume/mass/contact equivalence.'
TEMPLATE_SHA='00b90105304c3acc2928706851647c415a940780d256a929178a71f3bbac3fbf'


def candidate(pd,*,source_step):
    _require(type(pd) is int and pd in DATA,'unknown exact spacer source PD')
    d=DATA[pd];_require(_sha(Path(source_step))==d['source_sha256'],'exact source spacer hash mismatch')
    field=shape_rows(name='spacer-pd'+str(pd)+'-sharp-candidate',inner_diameter_mm=d['bore_mm'],outer_diameter_mm=7,thickness_mm=9,units='mm')
    x,y,z=d['center'];sign=d['sign'];matrix=[[1,0,0,x],[0,0,sign,y],[0,-sign,0,z],[0,0,0,1]];_rigid(matrix)
    return dict(source_pd=pd,candidate_id='engineering-sharp-spacer-pd'+str(pd),family_ref='',field=field,
        source_comparison=dict(sha256=d['source_sha256'],source_geometry_equivalent=False,candidate_to_source_definition=matrix,
            datum_basis='Source native cylindrical axes and two planar endfaces; independent radial line sections confirm chamfer shape',
            source_end_chamfers={'axial_mm':.4,'radial_mm':.4,'angle_degrees':45,'count':4},source_straight_cylinder_span_mm=8.2),
        native_template_sha256=TEMPLATE_SHA,material=None,mass=None,fit_approved=False,limitations=NOTE)


def export_bundle(package_dir):
    root=Path(package_dir);comparison=json.loads((root/'NATIVE-COMPARISON.json').read_text())
    _require(comparison['template_sha256']==TEMPLATE_SHA,'native annular template identity mismatch')
    records={r['pd']:r for r in comparison['variants']};_require(set(records)==set(DATA),'native candidate variants changed')
    results=[]
    for pd,d in DATA.items():
        c=candidate(pd,source_step=root/('source-pd'+str(pd)+'.step'));field=c['field'];name='candidate-pd'+str(pd);variant=c['candidate_id'];component=variant+'-component'
        rec=records[pd]
        _require(rec['inner_diameter_mm']==d['bore_mm'] and rec['outer_diameter_mm']==7 and rec['thickness_mm']==9,'native dimensions disagree with distinct candidate')
        _require(rec['candidate_to_source_definition']==c['source_comparison']['candidate_to_source_definition'],'native/source datum mismatch')
        _require(abs(rec['candidate_volume_mm3']-field['spec']['volume_mm3'])<1e-7,'ideal field/native volume disagreement')
        _require(rec['source_sha256']==d['source_sha256'] and rec['excess_ideal_volume_mm3']>0,'source comparison missing or equivalence falsely assumed')
        fieldpath=root/(name+'-math.json');fieldpath.write_text(json.dumps(field,indent=2,allow_nan=False)+'\n')
        rows={'MechPartVariant':[dict(name=variant,family_ref='',size_key=str(pd),designation='Ideal annular candidate derived from source '+str(pd),dims_json=json.dumps({'bore_mm':d['bore_mm'],'outer_mm':7,'length_mm':9}),interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',notes=NOTE)],
              'PartComponentDefinition':[dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes=NOTE)]}
        reps=[]
        for suffix,kind,fmt,units in [('.FCStd','native-cad','FreeCAD','mm'),('.step','native-cad','STEP','mm'),('.stl','mesh','STL','mm'),('-math.json','composed-field','JSON','cm')]:
            p=root/(name+suffix);_require(p.is_file(),'candidate asset missing')
            rep=dict(id=variant+suffix,variant_ref=variant,component_ref=component,kind=kind,units=units,asset={'path':p.name,'sha256':_sha(p),'format':fmt},
                frame={'coordinates':'component-local','transform_policy':'scale-then-rigid','to_component':[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],'basis':'Candidate axis+Z, bottom0 top9mm. Source datum is a separate explicit transform, never applied here.'},
                qualification={'geometry_model':'Ideal sharp annular candidate','status':'candidate-only; source difference witnessed','coverage':'whole-part','limits':[NOTE,'Source STEP comparison remains separate from these candidate bindings.'],
                    'evidence':[{'path':'NATIVE-COMPARISON.json','sha256':_sha(root/'NATIVE-COMPARISON.json')},{'path':'SOURCE-PROFILE-AUDIT.json','sha256':_sha(root/'SOURCE-PROFILE-AUDIT.json')}]})
            if fmt=='FreeCAD':rep['object_ref']='Shim'
            if kind=='composed-field':rep.update(offset_ref=field['offset_ref'],final_field_ref=field['field_ref'])
            reps.append(rep)
        binding=bind(rows,variant_ref=variant,component_ref=component,representations=reps,package_dir=root)
        c.pop('field');c.update(rows=rows,representations=binding,source_comparison_asset={'path':'source-pd'+str(pd)+'.step','sha256':d['source_sha256'],'format':'STEP','units':'mm','coordinates':'original source definition-local','not_a_candidate_representation':True})
        results.append(c)
    bundle=dict(schema='polari.printed-spacer-candidates.v1',variants=results,source_variants_preserved=True,installed_instances=False,catalog_family_binding=False,automatic_substitution_allowed=False,limits=NOTE)
    (root/'REPRESENTATIONS.json').write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n');return bundle
