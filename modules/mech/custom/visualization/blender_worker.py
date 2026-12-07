"""Local mesh worker installed by a trusted Polari worker host, never by page input."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


class BlenderAssetWorker:
    def __init__(self, blender_binary, source_root, output_root, material_refs):
        self.blender_binary=str(Path(blender_binary).resolve())
        self.source_root=Path(source_root).resolve();self.output_root=Path(output_root).resolve()
        if self.output_root==self.source_root or self.output_root.is_relative_to(self.source_root):
            raise ValueError('Derived display output must be outside the authoritative source package')
        self.material_refs=dict(material_refs)

    def derive(self, source, policy):
        source_file=Path(source['geometry_ref']).resolve()
        if source_file!=self.source_root/'model.json':raise ValueError('Worker is not configured for this source')
        if hashlib.sha256(source_file.read_bytes()).hexdigest()!=source['source_sha256']:raise ValueError('Source revision changed')
        from mech.custom.visualization.package_import import checked
        from mech.custom.visualization.modes import number
        ratio=number(policy['target_ratio'],'target_ratio',0)
        if not 0<ratio<=1 or policy['physical_geometry_usable']:raise ValueError('Invalid display derivation policy')
        requests=[]
        for part in json.loads(source['part_refs_json']):
            # Part names are identities; do not permit path traversal through them.
            if '/' in part or '\\' in part or part in ('.','..'):raise ValueError('Invalid part identity')
            b=json.loads((self.source_root/'bindings/occurrences'/f'{part}.json').read_text())
            mesh=next(r for r in b['representations'] if r['kind']=='mesh')
            a=mesh['asset'];p=checked(self.source_root,a['path'],a['sha256'])
            requests.append(dict(part_ref=part,input=str(p),input_sha256=a['sha256'],material_ref=self.material_refs[part]))
        policy_sha=hashlib.sha256(json.dumps(policy,sort_keys=True).encode()).hexdigest()
        output=self.output_root/source['source_sha256']/policy_sha
        output.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='polari-render-build-') as tmp:
            job=Path(tmp)/'request.json';result=Path(tmp)/'result.json'
            job.write_text(json.dumps(dict(source=source,policy=policy,parts=requests,output=str(output),result=str(result))))
            script=Path(__file__).parent.parent/'blender/derive_display_level.py'
            with (output/'build.log').open('w') as log:
                subprocess.run([self.blender_binary,'-b','-noaudio','-t','2','--python-exit-code','1','--python',str(script),'--',str(job)],check=True,stdout=log,stderr=subprocess.STDOUT)
            return json.loads(result.read_text())
