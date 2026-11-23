"""Opt-in IUT-style engineering candidate; no seed, installation or source-PD binding.

Uses existing catalog constructors and at-nut for a female threaded fastener.
That archetype choice does not confer a nut bearing interface or installation
process. Component datum is the WB upper axis origin: body spans z=-4..0mm.
"""
import copy,json,shutil
from pathlib import Path
from .. import catalog_import as catalog
from ..threads.heat_insert_field import heat_insert_spec,PINS,COMMIT,DEFAULT
from .square_nut_catalog import sha,seed_rows,refuse_collisions,LICENSE_SHA256
from .representation_bindings import bind

FAMILY='engineering-iut-heat-insert'
VARIANT=FAMILY+'-M3x5x4-RH'
COMPONENT=VARIANT+'-component'
VERSION='iut-heat-insert-opt-in-1'
NATIVE_MANIFEST='ae76e8f693fa0a08cab7e781617062f224ee6954b3c24a97586e5482ec7fc616'
MATH_MANIFEST='20a1b6e90f4e6652a10bce91f04e6a9df6a71b447ca6e21c628c1f21c731bffb'
NOTE=('Engineering IUT-style M3x5x4 candidate: explicit Length=4mm and ExternalDiam=5mm overrides, '
      'not the WB table defaults or vendor/source insert. Nominal body-height thread extent4mm; effective engagement unknown. '
      'BOM says brass; alloy/density/strength unspecified. No press-fit, thermal installation, retention or load approval. '
      'Exact source PD2452904/2452933 measured OD5.56mm height3.8mm remains distinct.')


def catalog_rows(*,source_root,existing_rows=None):
    root=Path(source_root)
    spec=heat_insert_spec(source_root=root,length_mm=4,external_diameter_mm=5,units='mm',gender='internal',handedness='RH')
    if sha(root/'LICENSE')!=LICENSE_SHA256:raise ValueError('Pinned license hash mismatch')
    sources=[]
    for rel,digest in PINS.items():
        sources.append(dict(name='iut-candidate:'+rel,display_name='Pinned IUT candidate source '+rel,
            url=catalog.FS_URL+'/blob/'+COMMIT+'/'+rel,commit=COMMIT,path='',sha256=digest,bytes=(root/rel).stat().st_size,fetched='',
            license_spdx='GPL-2.0-only',license_url=catalog.FS_URL+'/blob/'+COMMIT+'/LICENSE',
            license_statement=catalog.FS_LICENCE['license_statement'],verification_method='license-file-read',
            rows_imported=1 if rel.endswith('.csv') else 0,rows_rejected_json='[]',is_prior=True,provenance_id=VERSION,
            notes='Verbatim source bundled externally at source/'+rel+'. FSmakeHeatInsert.py additionally carries an LGPL header. '+NOTE))
    profile_source=next(s for s in sources if s['name'].endswith('FSmakeHeatInsert.py'))
    profile_source.update(license_spdx='LGPL-2.0-or-later',license_url=profile_source['url'],
        license_statement='Pinned file header states GNU Lesser General Public License version2 or any later version; repository LICENSE is separately GPL-2.0.',
        verification_method='source-header-read')
    dims={'d':3,'P':.5,'body_height_mm':4,'outer_envelope_diameter_mm':5,'engagement_available_mm':-1}
    templates=[dict(kind='thread',key='{thread}x{P}',role='female',count=1,dims=['P','body_height_mm'],dof_free=['rz'],
                    origin_rule='WB body bottom axis at z=-4mm, +z axis; nominal height only; effective engagement unknown')]
    family=catalog._family(FAMILY,'IUT-style heat insert engineering candidate','fastener','at-nut','',
        ['thread','body_height_mm','outer_envelope_diameter_mm','handedness'],'<thread>x<outer_envelope_diameter_mm>x<body_height_mm>-<handedness>',
        {'M3x5x4-RH':dims},{'kind':'none'},templates,sources[0]['name'],'nut',notes=NOTE+' No registered generator. Raw WB default M3 table Length5.74/ExtDia4.55 is separate from this overridden candidate dimension row.')
    family.update(material_default_ids_json='[]',material_alternative_ids_json='[]',material_legacy_ids_json='[]',provenance_id=VERSION)
    thread=catalog._feature(VARIANT,'thread','thread','M3x0.5','female',(0,0,-4),(0,0,1),4,
        {'pitch':.5,'d':3,'nominal_body_height_mm':4,'engagement_available_mm':-1},('rz',),basis='derived',notes=NOTE+' Nominal interface only; rz does not encode a helical motion law or installed joint.')
    thread['provenance_id']=VERSION
    variant=catalog._variant(VARIANT,FAMILY,'M3x5x4-RH','M3x5x4 RH IUT-style candidate',
        {'thread':'M3','body_height_mm':4,'outer_envelope_diameter_mm':5,'handedness':'RH'},dims,-1,[thread],notes=NOTE)
    variant['provenance_id']=VERSION
    component=dict(name=COMPONENT,display_name='IUT-style M3x5x4 candidate geometry',material_ref='',material_condition='',shape_ref='',shape_units='mm',
        coating_ref='',coating_build_mm=0.,process_state_ref='',quantity=1,is_prior=True,provenance_id=VERSION,
        notes=NOTE+' Component quantity1 is a per-definition default, not BOM or installed quantity. Datum WB upper axis origin; z-4..0. Final composed Matrix is bound only by representation sidecar.')
    rows=dict(DimensionSource=sources,MechPartFamily=[family],MechPartVariant=[variant],MechFeature=[thread],PartComponentDefinition=[component])
    refuse_collisions(rows,seed_rows())
    if existing_rows is not None:refuse_collisions(rows,existing_rows)
    return dict(schema='polari.opt-in-catalog-bundle.v1',rows=rows,units='mm',raw_WB_M3_defaults=copy.deepcopy(DEFAULT),
        explicit_candidate_overrides={'Length_mm':4,'ExternalDiam_mm':5},source_profile_spec=spec,
        component_datum={'body_z_mm':[-4,0],'axis':[0,0,1],'math_to_component_translation_mm':[0,0,-4]},
        material_description='Brass per BOM descriptor; no alloy or material reference assigned',
        candidate_is_exact_source_insert=False,canonical_seed_changed=False,installed_instances=False,quantity_rows=False,
        geometry_generator_registered=False,fit_approved=False,limitations=NOTE)


def _verified(root,expected):
    root=Path(root)
    if sha(root/'MANIFEST.json')!=expected:raise ValueError('Frozen evidence manifest hash mismatch')
    data=json.loads((root/'MANIFEST.json').read_text())
    for rel,rec in data['files'].items():
        if sha(root/rel)!=rec['sha256']:raise ValueError('Frozen evidence asset hash mismatch: '+rel)
    return data


def _record(root,rel,fmt=None):
    out={'path':rel,'sha256':sha(root/rel)}
    if fmt:out['format']=fmt
    return out


def _representations(root):
    for prefix,expected in [('native',NATIVE_MANIFEST),('math',MATH_MANIFEST)]:
        manifest=root/'evidence'/(prefix+'-MANIFEST.json')
        if sha(manifest)!=expected:raise ValueError('Frozen representation manifest mismatch')
        records=json.loads(manifest.read_text())['files']
        report=root/'evidence'/(prefix+'-REPORT.json')
        if sha(report)!=records['REPORT.json']['sha256']:raise ValueError('Evidence report hash mismatch')
        names=['M3x5x4-FIELD.json'] if prefix=='math' else ['M3x5x4-IUT-style-candidate.'+ext for ext in ['FCStd','step','stl']]
        for name in names:
            if sha(root/'assets'/name)!=records[name]['sha256']:raise ValueError('Frozen representation asset hash mismatch')
    field=json.loads((root/'assets/M3x5x4-FIELD.json').read_text())
    result=[]
    cases=[('native','native-cad','M3x5x4-IUT-style-candidate.FCStd','FreeCAD','mm','Pinned WB true-threaded opposed-knurl IUT candidate'),
           ('step','native-cad','M3x5x4-IUT-style-candidate.step','STEP','mm','STEP export of pinned WB IUT candidate'),
           ('mesh','mesh','M3x5x4-IUT-style-candidate.stl','STL','mm','Finite tessellation of pinned WB IUT candidate'),
           ('math','composed-field','M3x5x4-FIELD.json','JSON','cm','Unknurled piecewise revolved envelope with basic RH internal thread')]
    for label,kind,name,fmt,units,model in cases:
        matrix=[[1,0,0,0],[0,1,0,0],[0,0,1,-4 if label=='math' else 0],[0,0,0,1]]
        rep=dict(id=VARIANT+'-'+label,variant_ref=VARIANT,component_ref=COMPONENT,kind=kind,units=units,
            asset=_record(root,'assets/'+name,fmt),frame=dict(coordinates='component-local',transform_policy='scale-then-rigid',to_component=matrix,
            basis='WB body z-4..0mm; math z0..4mm requires -4mm translation after cm-to-mm scaling; no reflection'),
            qualification=dict(geometry_model=model,status='qualified engineering representation; no substitution approval',coverage='whole-part',
            limits=[NOTE,'No automatic geometric equivalence; alternative representations require explicit selection.',
                'Knurl grooves omitted and thread phase unregistered in math; basic sharp thread differs from actual WB. Matrix field is not a distance field.',
                'Native thread coverage has recorded angular-seam classifier inconsistency; no full circumferential contact-kernel certification.'],
            evidence=[_record(root,'evidence/native-REPORT.json'),_record(root,'evidence/math-REPORT.json')]))
        if label=='native':rep['object_ref']='HeatInsert'
        if label=='math':rep.update(offset_ref=field['offset_ref'],final_field_ref=field['field_ref'])
        result.append(rep)
    return result


def validate_bindings(bundle,representations,*,source_root,package_dir):
    expected=catalog_rows(source_root=source_root)
    if json.dumps(bundle,sort_keys=True,allow_nan=False)!=json.dumps(expected,sort_keys=True,allow_nan=False):raise ValueError('Candidate catalog identity/datum/spec mismatch')
    root=Path(package_dir)
    wanted=_representations(root)
    if json.dumps(representations,sort_keys=True,allow_nan=False)!=json.dumps(wanted,sort_keys=True,allow_nan=False):raise ValueError('Candidate representation identity/datum/final-field mismatch')
    return bind(bundle['rows'],variant_ref=VARIANT,component_ref=COMPONENT,representations=representations,package_dir=root)


def export_bundle(*,source_root,native_dir,math_dir,catalog_dir,representations_dir):
    bundle=catalog_rows(source_root=source_root);source_root=Path(source_root)
    _verified(native_dir,NATIVE_MANIFEST);_verified(math_dir,MATH_MANIFEST)
    out=Path(catalog_dir);out.mkdir(parents=True,exist_ok=True)
    for rel in list(PINS)+['LICENSE']:
        target=out/'source'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source_root/rel,target)
    (out/'ROWS.json').write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n')
    reps=Path(representations_dir);(reps/'assets').mkdir(parents=True,exist_ok=True);(reps/'evidence').mkdir(exist_ok=True)
    for name in ['M3x5x4-IUT-style-candidate.FCStd','M3x5x4-IUT-style-candidate.step','M3x5x4-IUT-style-candidate.stl']:shutil.copy2(Path(native_dir)/name,reps/'assets'/name)
    shutil.copy2(Path(math_dir)/'M3x5x4-FIELD.json',reps/'assets/M3x5x4-FIELD.json')
    for prefix,directory in [('native',native_dir),('math',math_dir)]:
        for name in ['REPORT.json','MANIFEST.json']:shutil.copy2(Path(directory)/name,reps/'evidence'/(prefix+'-'+name))
    raw=_representations(reps);binding=validate_bindings(bundle,raw,source_root=source_root,package_dir=reps)
    for name,data in [('ROWS.json',bundle),('REPRESENTATION-INPUTS.json',raw),('BINDINGS.json',binding)]:
        (reps/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    for folder in [out,reps]:
        shutil.copy2(__file__,folder/Path(__file__).name)
        manifest={'generator_sha256':sha(__file__),'files':{str(p.relative_to(folder)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='MANIFEST.json'}}
        (folder/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return bundle,binding
