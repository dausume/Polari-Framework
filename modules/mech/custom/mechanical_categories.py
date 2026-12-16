"""Purely mechanical category registry and optional source/math catalog.

The registry is always available. Inventory and actual downloadable definitions
come from an administrator-selected, hash-pinned package; no runtime row writes.
"""
import copy
import json
from pathlib import Path
from .implementation_groups import _id
from .chassis.representation_bindings import _file

DATA=[
 ('fasteners','Fasteners, nuts and inserts','fasteners-nuts-inserts',
  ['Screws','Nuts','Threaded inserts','Fastener washers'],['annular-spacer'],
  ['Bind source-sized fasteners to pinned existing workbench tables.','Preserve thread-only and simplified-profile coverage.']),
 ('extrusions','Extrusions and machining','extrusions-machining',
  ['Source-specific profiles','Cut lengths','Drilled and tapped features'],['rectangular-tube','angle-section'],
  ['Keep actual Voron profiles distinct from Nop MakerBeamXL.','Establish source-backed machining positions.']),
 ('linear-guides','Linear rails and carriages','linear-rails-carriages',
  ['Rails','Carriages','Mounting patterns'],['voron-mgn7-rail'],
  ['Recover source rail section and mounting-hole pattern.','Retain multi-solid carriage internals until modeled.']),
 ('rotating-drive','Pulleys, idlers, bearings and shafts','pulleys-idlers-bearings-shafts',
  ['Pulleys','Idlers','Bearings','Shafts','Mechanical spacers'],['solid-round-rod','annular-spacer'],
  ['Pin tooth/flange/bore geometry to the actual source.','Bearing envelopes do not reproduce bearing internals.']),
 ('mounts-brackets','Mounts, brackets and tensioners','mounts-brackets-tensioners',
  ['Structural mounts','Brackets','Mechanical tensioners','Mounting interfaces'],[],
  ['Derive repeated bores, slots and insert pockets.','Retain complex printed source bodies until feature recipes are established.']),
 ('plates-panels','Structural plates and panels','structural-plates-panels',
  ['Structural bed substrate','Deck panel','Enclosure panels'],['drilled-plate', 'voron-deck-panel'],
  ['Reproduce actual perimeter and hole/counterbore patterns.','Functional bed layers remain outside configurable mechanical scope.']),
 ('compliant-articulated','Springs, preload and chain links','springs-preload-chain',
  ['Mechanical springs','Mechanical preload hardware','Cable-chain links'],[],
  ['Establish spring path, section and end conditions.','Separate shape from stiffness, fatigue and articulation qualification.']),
]
EXCLUDED=['Motors','Switches','Fans','Heaters','Electronics','Functional hotend components','Functional magnetic/flex/heater bed layers']
STATUSES={'needs-definition','math-defined','partial-field','envelope-only','source-qualified'}


def categories(package_dir=None):
    out=[]
    for priority,(id,title,inventory_id,scope,generators,next_work) in enumerate(DATA,1):
        out.append(dict(id=id,title=title,priority=priority,description='Purely mechanical and assembly parts.',
            in_scope=scope,excluded=EXCLUDED,generator_ids=generators,next_work=next_work,
            part_count=0,source_definition_count=0,definition_status='inventory-not-configured',parts=[],math_definitions=[]))
    result=dict(ok=True,configured=bool(package_dir),categories=out)
    if not package_dir:return result
    root=Path(package_dir).resolve();manifest=json.loads((root/'catalog.json').read_text())
    if not isinstance(manifest,dict):raise ValueError('Catalog object required')
    if manifest.get('schema')!='polari.mechanical-definition-catalog.v1':raise ValueError('Unsupported mechanical catalog')
    inventory=json.loads(_file(root,manifest.get('inventory',{})).read_text())
    if not isinstance(inventory,dict):raise ValueError('Inventory object required')
    if inventory.get('schema')!='polari.mechanical-source-inventory.v1':raise ValueError('Unsupported mechanical inventory')
    mapping={entry[2]:entry[0] for entry in DATA};by_id={c['id']:c for c in out};included={}
    records=inventory.get('parts')
    if not isinstance(records,list) or len(records)>10000:raise ValueError('Inventory size invalid')
    seen=set()
    for part in records:
        if not isinstance(part,dict):raise ValueError('Part object required')
        pd=part.get('source_pd')
        if isinstance(pd,bool) or not isinstance(pd,int) or pd in seen:raise ValueError('Invalid or duplicate source PD')
        seen.add(pd);classification=part.get('classification',{})
        if not isinstance(classification,dict):raise ValueError('Classification object required')
        if classification.get('status')!='included':continue
        category_id=mapping.get(classification.get('category_id'))
        if not category_id:raise ValueError('Included source category is unsupported')
        count=part.get('occurrence_count')
        if isinstance(count,bool) or not isinstance(count,int) or count<1:raise ValueError('Invalid occurrence count')
        # Source paths are provenance references only; this endpoint never serves
        # whole multi-part FCStd scenes (which can contain excluded devices).
        refs=[dict(format=a.get('format','STEP'),path=a['path'],sha256=a['sha256'],coordinates=a.get('coordinates','')) for a in part.get('source_assets',[])]
        refs += [dict(format='FreeCAD',path=a['path'],sha256=a['sha256'],object_ref=a['object_ref'],coordinates=a.get('coordinates','')) for a in part.get('native_representatives',[])[:1]]
        row=dict(id='pd-'+str(pd),name=part['label'],source_pd=pd,occurrence_count=count,
                 status='needs-definition',source_refs=refs,limits=part.get('pending_gaps',[]),definition_refs=[])
        by_id[category_id]['parts'].append(row);included[pd]=(category_id,row)
    descriptors=manifest.get('definitions',[])
    if not isinstance(descriptors,list) or len(descriptors)>2048:raise ValueError('Definition count invalid')
    seen=set()
    for raw in descriptors:
        if not isinstance(raw,dict):raise ValueError('Definition object required')
        d=copy.deepcopy(raw);key=_id(d.get('id'));category_id=d.get('category_id')
        if key in seen or category_id not in by_id:raise ValueError('Invalid or duplicate definition')
        seen.add(key)
        if d.get('status') not in STATUSES-{'needs-definition'}:raise ValueError('Unsupported definition status')
        if not isinstance(d.get('name'),str) or not d['name']:raise ValueError('Definition name required')
        if not isinstance(d.get('coverage'),str) or not d['coverage']:raise ValueError('Coverage required')
        if not isinstance(d.get('limits'),list) or not all(isinstance(x,str) for x in d['limits']):raise ValueError('Explicit limits required')
        asset=_file(root,d.get('asset',{}));bundle=json.loads(asset.read_text())
        if not isinstance(bundle,dict) or not bundle:raise ValueError('Actual math definition object required')
        if d['status']=='source-qualified':
            evidence=json.loads(_file(root,d.get('evidence',{})).read_text())
            if not isinstance(evidence,dict):raise ValueError('Evidence object required')
            if evidence.get('source_equivalent') is not True or not d.get('source_pds'):raise ValueError('Qualified source comparison required')
            if evidence.get('definition_sha256')!=d['asset']['sha256']:raise ValueError('Evidence definition hash mismatch')
            for pd in d['source_pds']:
                sources=included.get(pd,(None,{}))[1].get('source_refs',[])
                if not any(s['sha256']==evidence.get('source_sha256') for s in sources):raise ValueError('Evidence source hash mismatch')
        public={k:d[k] for k in ['id','name','status','coverage','limits']}
        public.update(definition_ref=key,download_url='solution:mech-run-library-definition?category='+category_id+'&definition='+key)
        by_id[category_id]['math_definitions'].append(public)
        for pd in d.get('source_pds',[]):
            if pd not in included or included[pd][0]!=category_id:raise ValueError('Definition cannot bind excluded or different-category parts')
            row=included[pd][1];row['definition_refs'].append(key)
            rank={'needs-definition':0,'envelope-only':1,'partial-field':2,'math-defined':3,'source-qualified':4}
            if rank[d['status']]>rank[row['status']]:row['status']=d['status'];row['definition_ref']=key
    for category in out:
        category['source_definition_count']=len(category['parts'])
        category['part_count']=sum(p['occurrence_count'] for p in category['parts'])
        category['definition_status']='definitions-available' if category['math_definitions'] else 'source-inventory-only'
    result['scope']='Source-first mechanical inventory; definition availability does not certify fit, physics or equivalence.'
    return result


def definition_asset(package_dir,category_id,definition_id):
    _id(category_id);_id(definition_id)
    # Validate the whole index, including strict category/source scope, before
    # serving any artifact. No browser-provided filename is used.
    view=categories(package_dir)
    if not any(c['id']==category_id and any(d['id']==definition_id for d in c['math_definitions']) for c in view['categories']):
        raise KeyError('Definition not found')
    root=Path(package_dir).resolve();index=json.loads((root/'catalog.json').read_text())
    record=next(d for d in index['definitions'] if d['id']==definition_id and d['category_id']==category_id)
    return _file(root,record['asset'])
