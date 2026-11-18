"""Opt-in pinned DIN562 M3 candidate rows; no seed/live installation.

Reuses catalogue row helpers and at-nut. The standard field identifies the
upstream nominal table, not certification. No registered geometry generator,
material, mass, installed instance, quantity or mechanical fit is inferred.
"""
from pathlib import Path
import hashlib
import json
from .. import catalog_import as catalog

COMMIT='fddd07af422b7d3a69098b32333711c5eeae184c'
TABLE_SHA256='63712fad1fbca4b58d77ab3b470a949342ab9c2e18e751a6bf8c642bbae914ef'
LICENSE_SHA256='c03cea027b4b40e4402fabd08557736727ec3d5bc54ad64ab6472de432198cad'
SOURCE='fasteners-wb:square_nut_def.csv'
FAMILY='din562'
VARIANT='din562-M3'
VERSION='din562-m3-opt-in-1'
NOTE=('Pinned upstream nominal DIN562 dimensions, not standard certification. '
      'Material, manufacturing tolerance, actual fit and loads unknown. '
      'Square versus hex slot nut is a choice, not an additional installed quantity.')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seed_rows():
    from mech.mech_catalog_seed import SEED_DIMENSION_SOURCES,SEED_PART_FAMILIES,SEED_PART_VARIANTS,SEED_FEATURES
    return dict(DimensionSource=SEED_DIMENSION_SOURCES,MechPartFamily=SEED_PART_FAMILIES,
                MechPartVariant=SEED_PART_VARIANTS,MechFeature=SEED_FEATURES)


def refuse_collisions(rows,existing):
    """Refuse even identical identities; installing/upserting is outside scope."""
    for cls,records in rows.items():
        known={x['name'] for x in existing.get(cls,[])}
        names=[x['name'] for x in records]
        if len(names)!=len(set(names)):raise ValueError('Duplicate emitted identity: '+cls)
        overlap=known.intersection(names)
        if overlap:raise ValueError('Existing catalog identity collision: '+cls+' '+repr(sorted(overlap)))


def catalog_rows(*,source_table_path,license_path,existing_rows=None):
    table_path=Path(source_table_path);license_path=Path(license_path)
    if sha(table_path)!=TABLE_SHA256:raise ValueError('Pinned DIN562 source table hash mismatch')
    if sha(license_path)!=LICENSE_SHA256:raise ValueError('Pinned upstream license hash mismatch')
    sections=catalog.parse_fs_csv(str(table_path))
    table=catalog._table_by_size(sections['DIN562def'])
    other=catalog._table_by_size(sections['DIN557def'])
    if 'M3' in other:raise ValueError('Unexpected DIN557 M3; do not conflate square-nut series')
    values=dict(table['M3'])
    if (values['s'],values['m'],values['dw'],values['P'])!=(5.5,1.8,2.5,.5):raise ValueError('Pinned M3 dimension disagreement')
    source={'name':SOURCE,'display_name':'FastenersWB DIN562 square-nut dimension section','url':catalog.FS_URL+'/blob/'+COMMIT+'/FsData/square_nut_def.csv',
            'commit':COMMIT,'path':'','sha256':TABLE_SHA256,'bytes':table_path.stat().st_size,'fetched':'',
            'license_spdx':'GPL-2.0-only','license_url':catalog.FS_URL+'/blob/'+COMMIT+'/LICENSE',
            'license_statement':catalog.FS_LICENCE['license_statement'],'verification_method':'license-file-read',
            'rows_imported':len(table),'rows_rejected_json':catalog._j([{'row':'DIN557def','why':'Separate series excluded; it has no M3 row'}]),
            'is_prior':True,'provenance_id':VERSION,
            'notes':'Verbatim source is bundled externally at source/square_nut_def.csv; no nonexistent module-relative path is claimed. Fetch date was not recorded in upstream snapshot manifest. DIN562 table retained; only M3 emitted. '+NOTE}
    templates=[{'kind':'thread','key':'{thread}x{P}','role':'female','count':1,'dims':['P','m'],'dof_free':['rz'],'origin_rule':'bottom face centre z=0; axis+z; nominal extent=m; effective engagement unknown'},
               {'kind':'face','key':'plane','role':'plane','count':2,'dims':['s','m'],'dof_free':['tx','ty','rz'],'origin_rule':'bottom z=0 normal−z andtop z=m normal+z; nominal planes only'},
               {'kind':'face','key':'plane','role':'plane','count':4,'dims':['s','m'],'dof_free':['tx','ty','rz'],'origin_rule':'square side centres x/y=±s/2,z=m/2; outward normals; no anti-spin or contact-area guarantee'}]
    family=catalog._family(FAMILY,'DIN562 thin square nut — upstream nominal table','fastener','at-nut','DIN 562',
        ['standard','thread','flange','handedness'],'<thread>',table,{'kind':'none'},templates,SOURCE,'nut',
        notes=NOTE+' Raw table dw=2.5 atM3 is unpacked as di in upstream DIN562 implementation, not a bearing-face diameter. No registered generator assigned.')
    family.update(material_default_ids_json='[]',material_alternative_ids_json='[]',material_legacy_ids_json='[]',provenance_id=VERSION)
    s,m,p=values['s'],values['m'],values['P']
    features=[catalog._feature(VARIANT,'thread','thread',catalog.thread_key('M3',p),'female',(0,0,0),(0,0,1),m,
                    {'pitch':p,'d':3,'nominal_height_mm':m,'engagement_available_mm':-1},('rz',),
                    notes='RH nominal female axis; extent=body height, not verified full-thread engagement. Helical motion requires an explicit joint; fit/strength unknown.'),
              catalog._plane(VARIANT,'face-bottom',(0,0,0),(0,0,-1),{'s':s,'m':m,'normal_z':-1},notes='Nominal bottom plane; actual bearing area and contact pressure unknown.'),
              catalog._plane(VARIANT,'face-top',(0,0,m),(0,0,1),{'s':s,'m':m,'normal_z':1},notes='Nominal top plane; actual bearing area and contact pressure unknown.')]
    for tag,origin,normal in [('flat+x',(s/2,0,m/2),(1,0,0)),('flat-x',(-s/2,0,m/2),(-1,0,0)),('flat+y',(0,s/2,m/2),(0,1,0)),('flat-y',(0,-s/2,m/2),(0,-1,0))]:
        features.append(catalog._plane(VARIANT,tag,origin,normal,{'s':s,'m':m},notes='Nominal square envelope plane only; no slot compatibility, anti-spin restraint or load rating.'))
    for feature in features:feature['provenance_id']=VERSION
    dims=dict(values);dims.pop('preferred');dims['d']=3
    variant=catalog._variant(VARIANT,FAMILY,'M3','DIN562 M3 nominal square nut candidate',
        {'standard':'DIN 562','thread':'M3','flange':0,'handedness':'RH'},dims,-1,features,notes=NOTE+' Body datum bottom centre; unknown effective engagement; no item/material/mass assigned.')
    variant['provenance_id']=VERSION
    rows={'DimensionSource':[source],'MechPartFamily':[family],'MechPartVariant':[variant],'MechFeature':features}
    refuse_collisions(rows,seed_rows())
    if existing_rows is not None:refuse_collisions(rows,existing_rows)
    return {'schema':'polari.opt-in-catalog-bundle.v1','rows':rows,'source_files':{'table':{'artifact_path':'source/square_nut_def.csv','sha256':TABLE_SHA256},'license':{'artifact_path':'source/LICENSE','sha256':LICENSE_SHA256}},
            'scope':{'dimension_section':'DIN562def','table_sizes':list(table),'emitted_variants':['M3'],'not_emitted_sizes':[x for x in table if x!='M3'],'DIN557_M3_present':False,'existing_archetype_ref':'at-nut'},
            'units':'mm','geometry_generator_registered':False,'standard_certified':False,'fit_approved':False,
            'installed_instances':False,'quantity_rows':False,'canonical_seed_changed':False,'limitations':NOTE}


def export_bundle(*,source_table_path,license_path,out_dir,existing_rows=None):
    bundle=catalog_rows(source_table_path=source_table_path,license_path=license_path,existing_rows=existing_rows)
    out=Path(out_dir);(out/'source').mkdir(parents=True,exist_ok=True)
    (out/'source/square_nut_def.csv').write_bytes(Path(source_table_path).read_bytes())
    (out/'source/LICENSE').write_bytes(Path(license_path).read_bytes())
    (out/'ROWS.json').write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n')
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':{str(p.relative_to(out)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in [out/'ROWS.json',out/'source/square_nut_def.csv',out/'source/LICENSE']}},indent=2)+'\n')
    return bundle
