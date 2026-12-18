"""@module mech.custom.freecad.export_fixture_rows
Export the real seeded fixture rows and named-analysis results for FreeCAD.
Run from framework: PYTHONPATH=.:modules python3 -m
mech.custom.freecad.export_fixture_rows /path/to/fixture_rows.json
This is an offline seed snapshot, not a claim to have read a live manager.
"""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace


def export():
    from mech.mech_motion_seed import mech_seed_pairs
    from mech.mech_analysis_seed import mech_analysis_seed_pairs
    from polariNoCode.analysis_calls import call_analysis
    tables = {name: {r['name']: SimpleNamespace(**r) for r in rows}
              for name, cls, rows in list(mech_seed_pairs()) + mech_analysis_seed_pairs()}
    tables['SimulationRun'] = {}
    manager = SimpleNamespace(idList=[], objectTables=tables)
    fixtures = []
    for assembly in tables['MechAssembly'].values():
        instances = [vars(i) for i in tables['MechPartInstance'].values() if i.assembly_ref == assembly.name]
        joints = [vars(j) for j in tables['MechJoint'].values() if j.assembly_ref == assembly.name]
        variants = {i['variant_ref']: call_analysis(manager, 'mech-catalogue-variant', {'variant': i['variant_ref']})
                    for i in instances if i['variant_ref']}
        node = tables['CompositionNode'].get(assembly.node_ref)
        fixtures.append({'assembly': vars(assembly), 'instances': instances, 'joints': joints,
                         'variants': variants, 'composition_node': vars(node) if node else None,
                         'gaps': ([f'CompositionNode {assembly.node_ref} is not in mech composition seeds'] if node is None else [])
                                 + [f"{i['name']}: no variant or geometry generator" for i in instances if not i['variant_ref']],
                         'polari_dof': call_analysis(manager, 'mech-assembly-dof', {'assembly': assembly.name}),
                         'polari_fit': call_analysis(manager, 'mech-assembly-check', {'assembly': assembly.name})})
    sources = {}
    for module in ['mech_catalog_seed.py', 'mech_assembly_seed.py', 'mech_motion_seed.py', 'mech_material_seed.py']:
        p = Path(__file__).resolve().parents[2]/module
        sources[module] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {'source': 'offline real seed rows through named AnalysisDefinition calls',
            'source_sha256': sources, 'fixtures': fixtures,
            'materials': [vars(r) for r in tables['MechMaterialOption'].values()],
            'preferences': [vars(r) for r in tables['MechMaterialPreference'].values()]}


def export_inner_brackets():
    """Named-analysis snapshot for the source-derived bracket geometry probe."""
    from mech.mech_motion_seed import mech_seed_pairs
    from mech.mech_analysis_seed import mech_analysis_seed_pairs
    from polariNoCode.analysis_calls import call_analysis
    snapshot = export()
    fixture = next(f for f in snapshot['fixtures'] if f['assembly']['name'] == 'mfx-1')
    manager = SimpleNamespace(idList=[], objectTables={
        name: {r['name']: SimpleNamespace(**r) for r in rows}
        for name, cls, rows in list(mech_seed_pairs()) + mech_analysis_seed_pairs()})
    return {'source': snapshot['source'], 'source_sha256': snapshot['source_sha256'],
            'legacy_fixture_fit': fixture['polari_fit'],
            'variants': {str(series): call_analysis(manager, 'mech-catalogue-variant',
                         {'variant': f'bracket-inner-{series}'}) for series in (20, 40)}}


def export_extrusion_profiles():
    """Keep source-distinct profiles explicit for subsequent native generators."""
    from mech.mech_motion_seed import mech_seed_pairs
    from mech.mech_analysis_seed import mech_analysis_seed_pairs
    from polariNoCode.analysis_calls import call_analysis
    manager = SimpleNamespace(idList=[], objectTables={
        name: {r['name']: SimpleNamespace(**r) for r in rows}
        for name, cls, rows in list(mech_seed_pairs()) + mech_analysis_seed_pairs()})
    names = ['extrusion-2020-L300', 'extrusion-2020t-L300', 'extrusion-2020t-L500']
    return {'source': 'offline real seed rows through named AnalysisDefinition calls',
            'source_sha256': export()['source_sha256'],
            'variants': {name: call_analysis(manager, 'mech-catalogue-variant', {'variant': name}) for name in names},
            'note': 'Distinct E2020/E2020t source profiles. The coarse slot key is not geometric fit certification; no fixture or desk selection is substituted.'}


def export_corner_hardware():
    from mech.mech_motion_seed import mech_seed_pairs
    from mech.mech_analysis_seed import mech_analysis_seed_pairs
    from polariNoCode.analysis_calls import call_analysis
    manager = SimpleNamespace(idList=[], objectTables={
        name: {r['name']: SimpleNamespace(**r) for r in rows}
        for name, cls, rows in list(mech_seed_pairs()) + mech_analysis_seed_pairs()})
    names = ['bracket-corner-20', 'bracket-corner-40', 'tnut-hammer-slot6-M4',
             'iso4762-M4x8', 'iso7089-M4']
    return {'source': 'offline real seed rows through named AnalysisDefinition calls',
            'source_sha256': export()['source_sha256'],
            'variants': {name: call_analysis(manager, 'mech-catalogue-variant', {'variant': name}) for name in names},
            'note': 'Source angle-bracket hardware; washer bore machining is a separate prototype operation, not a catalogue substitution.'}


if __name__ == '__main__':
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    result = export_corner_hardware() if '--corner-hardware' in sys.argv[2:] else export_extrusion_profiles() if '--extrusion-profiles' in sys.argv[2:] else export_inner_brackets() if '--inner-brackets' in sys.argv[2:] else export()
    output.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
