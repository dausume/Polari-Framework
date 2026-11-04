"""@module mech.custom.freecad.compare_fixture_motion
CX-035: compare raw mfx-3 CSVs through the real named Polari analyses.
PYTHONPATH=.:modules python3 -m mech.custom.freecad.compare_fixture_motion DIR
The manager is an offline seeded fixture manager; no live rows are changed.
"""
import json,sys,hashlib
from pathlib import Path
from types import SimpleNamespace


def main(root):
    from mech.mech_motion_seed import mech_seed_pairs
    from polariNoCode.analysis_calls import call_analysis
    tables={name:{r['name']:SimpleNamespace(**r) for r in rows} for name,cls,rows in mech_seed_pairs()}
    tables['SimulationRun']={};manager=SimpleNamespace(idList=[],objectTables=tables)
    base=vars(tables['MechMotionCase']['open-position-100t'])
    comparisons=[]
    report=json.loads((root/'COMPARE.json').read_text())
    for i,entry in enumerate(report['motion_files']):
        name='cx035-position-'+str(i)
        tables['MechMotionCase'][name]=SimpleNamespace(**dict(base,name=name,formula=entry['formula']))
        run=call_analysis(manager,'mech-motion-run',{'motion_case':name,'load_case':'mfx-3-empty'})
        if not run['ok']:raise RuntimeError(run)
        comparison=call_analysis(manager,'mech-freecad-compare',{'run':run['run']['name'],'csv':str(root/entry['csv']),'tol_mm':1e-9})
        comparisons.append({'formula':entry['formula'],'inputs_sha256':run['inputs_sha256'],'comparison':comparison})
    forces=[]
    for case,load in [('open-pull-5n','mfx-3-empty'),('open-pull-loaded','mfx-3-8-bins'),('legacy-wooden-runner','mfx-3-8-bins')]:
        run=call_analysis(manager,'mech-motion-run',{'motion_case':case,'load_case':load})
        forces.append({'case':case,'verdict':'no-freecad-form','reason':'FreeCAD Assembly Motion prescribes position; it has no matching friction/force dynamics model',
                       'polari':run,'freecad':None})
    original=tables['MechPartInstance']['screw-1'].variant_ref
    tables['MechPartInstance']['screw-1'].variant_ref='iso4762-M5x10'
    negative=call_analysis(manager,'mech-assembly-check',{'assembly':'mfx-1'})
    tables['MechPartInstance']['screw-1'].variant_ref=original
    result={'source':'offline seed manager through AnalysisDefinition calls','position':comparisons,'force':forces,
            'negative_fit':{'change':'screw-1 variant M4x10 -> M5x10; bracket and T-nut remain M4','polari':negative},
            'loaded_resultant':json.loads(tables['MechLoadCase']['mfx-3-8-bins'].resultant_json),
            'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'freecad_reference_sha256':hashlib.sha256((root/'REFERENCE.json').read_bytes()).hexdigest()}
    (root/'POLARI_COMPARE.json').write_text(json.dumps(result,indent=2)+'\n')
    for entry in comparisons: print(entry['formula'],entry['comparison']['ok'],entry['comparison']['max_abs_err_mm'])

if __name__=='__main__':main(Path(sys.argv[1]))
