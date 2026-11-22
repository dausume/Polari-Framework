"""Trusted local exporter: verify existing Voron assets before Polari registration.

CLI: python3 -m mech.custom.visualization.package_import DELIVERY OUTPUT.json
Output is input for mech-render-register-source, never a physical model copy.
"""
import hashlib
import json
import struct
from pathlib import Path


def checked(root, relative, expected):
    root=Path(root).resolve();p=(root/relative).resolve()
    if not p.is_relative_to(root):raise ValueError('Asset escapes package root')
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise ValueError('Asset hash mismatch: '+str(p))
    return p


def metadata(delivery):
    d=Path(delivery).resolve();index=json.loads((d/'index.json').read_text())
    package=(d/index['source_package_ref']).resolve()
    source_file=checked(package,'model.json',index['source_model_sha256'])
    bindings=json.loads((d/'bindings/occurrences.json').read_text())
    binding_sha=hashlib.sha256((d/'bindings/occurrences.json').read_bytes()).hexdigest()
    model='voron-full:'+index['source_model_sha256'][:16]
    source=dict(name=model,geometry_ref=str(source_file),source_sha256=index['source_model_sha256'],part_refs_json=json.dumps(sorted(bindings)))
    appearances=json.loads((d/'appearance/materials.json').read_text())['assignments']
    assets=[]
    def add(part,level,path,sha,triangles):
        assets.append(dict(name=model+':'+level+':'+part,model_ref=model,source_sha256=source['source_sha256'],part_ref=part,level_ref=level,asset_ref=str(path)+'#sha256='+sha,triangles=triangles,geometry_bytes=triangles*3*32,download_bytes=path.stat().st_size,material_ref=appearances[part]['appearance_ref'],transform_group='',visibility_group='',grouping_certified=False,physical_geometry_usable=False))
    for part,b in bindings.items():
        a=b['asset'];p=checked(package,a['path'],a['sha256'])
        with p.open('rb') as f:header=f.read(84)
        triangles=struct.unpack('<I',header[80:84])[0]
        if p.stat().st_size!=84+50*triangles:raise ValueError('Expected binary STL: '+str(p))
        add(part,'full',p,a['sha256'],triangles)
    for level in ('low','balanced'):
        b=json.loads((d/f'visualization/{level}-bindings.json').read_text())
        if b['source_bindings_sha256']!=binding_sha or set(b['instances'])!=set(bindings):raise ValueError('Stale or incomplete display binding')
        for part,item in b['instances'].items():
            a=item['asset'];p=checked(d,a['path'],a['sha256'])
            add(part,level,p,a['sha256'],item['triangles'])
    return dict(source=source,assets=assets)


if __name__=='__main__':
    import sys
    result=metadata(sys.argv[1]);Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+'\n')
    print(f"Verified {len(result['assets'])} display assets for {len(json.loads(result['source']['part_refs_json']))} source occurrences")
