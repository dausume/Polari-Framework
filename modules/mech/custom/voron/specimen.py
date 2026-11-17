"""Build an opt-in Voron V0.2 specimen using existing Polari row contracts.

The CAD inventory is geometry evidence, not a material measurement. The 13 CAD
solids represent 11 purchased/printed occurrences: two bearings each contain
an inner and outer ring. The separate rotary assembly is an ideal single
outer-ring reduction, not a bearing-contact or whole-printer simulation.
Assembly procedure specifications live in the assembly's generator parameters;
they are editable data, not a new API or an asserted executable robot program.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

REV = 'a4d02db92a7dd71e8f2c72d6f74f6bc3b9d020c8'
PROV = 'voron-v0.2:' + REV
ASSEMBLY = 'voron-v02-a-idler-source'
ROTOR = 'voron-v02-a-idler-ring-reduction'


def j(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def tool_binding(evidence, inventory):
    """Validate this fixed-source geometric probe, not independently rerun CAD.

    The hash binds canonical JSON evidence to the draft procedure. It is not a
    signature, an execution authorization, or a proof of tightening physics.
    """
    def require(condition, reason):
        if not condition:
            raise ValueError('Tool evidence: ' + reason)

    def number(value, name, minimum=0.0):
        require(type(value) in (int, float) and math.isfinite(value)
                and value >= minimum, name + ' must be finite and nonnegative')
        return float(value)

    require(isinstance(evidence, dict), 'expected JSON object')
    require(evidence.get('kind') == 'geometric swept-volume probe, no tightening or contact dynamics',
            'unsupported evidence kind')
    require(evidence.get('source_step_sha256') == inventory['source_sha256'],
            'source STEP hash mismatch')
    target = evidence.get('target', {})
    require(isinstance(target, dict), 'target must be an object')
    require(target.get('occurrence') == 'Part__Feature010', 'wrong pivot target')
    require(target.get('axis_direction') == [0, 1, 0], 'expected source Y axis')
    pivot = next(o for o in inventory['occurrences'] if o['name'] == target['occurrence'])
    source_origin = pivot['placement_global']['translation_mm']
    xz = target.get('axis_xz_mm', [])
    require(isinstance(xz, list) and len(xz) == 2, 'axis point missing')
    require(all(type(v) in (int, float) and math.isfinite(v) for v in xz), 'invalid axis point')
    require(abs(xz[0]-source_origin[0]) < 1e-8 and abs(xz[1]-source_origin[2]) < 1e-8,
            'target axis differs from source placement')
    socket = number(target.get('socket_across_flats_mm'), 'socket width')
    require(abs(socket-2.0) < 1e-8, 'pinned socket must measure 2mm across flats')
    floor = number(target.get('socket_floor_y_mm'), 'socket floor')
    mouth = number(target.get('socket_mouth_y_mm'), 'socket mouth')
    depth = number(target.get('socket_depth_mm'), 'socket depth')
    require(depth > 0 and abs(mouth-floor-depth) < 1e-8, 'inconsistent socket depth')
    tool = evidence.get('tool', {})
    require(isinstance(tool, dict), 'tool must be an object')
    require(tool.get('kind') == 'straight regular hexagonal prism', 'unsupported tool envelope')
    require(abs(number(tool.get('across_flats_mm'), 'driver width')-socket) < 1e-8,
            'driver width differs from source socket')
    require(abs(number(tool.get('circumradius_mm'), 'driver radius')-socket/math.sqrt(3)) < 1e-8,
            'driver radius inconsistent with hex width')
    shaft = number(tool.get('shaft_length_mm'), 'shaft length')
    require(shaft > 0 and isinstance(tool.get('basis'), str) and bool(tool['basis'].strip()),
            'tool dimensions need a basis')
    approach = evidence.get('approach', {})
    require(isinstance(approach, dict), 'approach must be an object')
    tolerance = number(approach.get('collision_tolerance_volume_mm3'), 'intersection tolerance')
    require(0 < tolerance <= 1e-6, 'intersection tolerance would conceal obstructions')
    stand_off = number(approach.get('stand_off_from_socket_mouth_mm'), 'stand-off')
    require(stand_off > 0, 'probe must stop before unverified engagement')
    names = {o['name'] for o in inventory['occurrences']} - {target['occurrence']}

    def contacts(rows, expected_names):
        require(isinstance(rows, list) and len(rows) == len(expected_names), 'incomplete collision inventory')
        require(all(isinstance(r, dict) for r in rows), 'invalid collision row')
        require({r.get('occurrence') for r in rows} == expected_names, 'wrong collision targets')
        for row in rows:
            volume = number(row.get('intersection_volume_mm3'), 'intersection volume')
            number(row.get('minimum_distance_mm'), 'minimum separation')
            require(type(row.get('interferes')) is bool and row['interferes'] == (volume > tolerance),
                    'collision flag disagrees with intersection volume')
        return {r['occurrence'] for r in rows if r['interferes']}

    results = evidence.get('results', [])
    require(isinstance(results, list) and len(results) == 2
            and all(isinstance(r, dict) for r in results), 'expected clear-candidate and blocked-control results')
    by_name = {r.get('name'): r for r in results}
    require(set(by_name) == {'coaxial_from_positive_Y', 'blocked_offset_X_4mm'}, 'wrong approach scenarios')
    for case in results:
        hits = contacts(case.get('swept_intersections'), names)
        require(type(case.get('clear')) is bool and case['clear'] == (not hits),
                'clear flag disagrees with swept intersections')
    coax = by_name['coaxial_from_positive_Y']
    require(contacts(coax['swept_intersections'], names) == {'Part__Feature002'},
            'coaxial installed-cam path must be blocked by cam only')
    require(coax.get('x_offset_mm') == 0 and coax.get('approach_direction') == [0, -1, 0],
            'wrong coaxial approach frame')
    expected_end = [xz[0], mouth+stand_off, xz[1]]
    require(coax.get('end_tip_mm') == expected_end, 'approach does not stop at the declared stand-off')
    start_y = number(approach.get('start_tip_y_mm'), 'start position')
    require(start_y > expected_end[1]
            and coax.get('start_tip_mm') == [xz[0], start_y, xz[1]], 'wrong outside start point')
    require(abs(number(coax.get('path_length_mm'), 'path length')-(start_y-expected_end[1])) < 1e-8,
            'path length differs from start/end frames')
    removed = coax.get('cam_removed', {})
    require(isinstance(removed, dict), 'cam-absent result must be an object')
    require(removed.get('excluded_occurrence') == 'Part__Feature002', 'wrong absent-part precondition')
    require(not contacts(removed.get('swept_intersections'), names-{'Part__Feature002'})
            and removed.get('clear') is True, 'cam-absent approach is blocked')
    require('Part__Feature001' in contacts(by_name['blocked_offset_X_4mm']['swept_intersections'], names),
            'negative control must intersect upper housing')
    require(by_name['blocked_offset_X_4mm'].get('x_offset_mm') == 4.0,
            'wrong negative-control offset')
    return {'sha256': hashlib.sha256(j(evidence).encode()).hexdigest(),
            'hash_basis': 'UTF-8 canonical JSON: sorted keys, default separators, no NaN',
            'validation': 'source/target/schema/result consistency; original BRep probe not rerun here',
            'target': target, 'tool': tool, 'approach': approach,
            'coaxial_result': coax, 'blocked_control': by_name['blocked_offset_X_4mm'],
            'limitations': evidence.get('limitations', [])}


def build(inventory, density_kg_m3=7850.0, tool_evidence=None):
    from mech.custom.joint_interface import interface_spec
    if inventory['source_sha256'] != '1caa6b1a538531fecbb3a6553be0cfeec248d04a3d4f3e9bdbec132e5b417871':
        raise ValueError('Expected pinned extracted A-idler STEP hash')
    if inventory['length_unit'] != 'mm':
        raise ValueError('CAD inventory must declare mm')
    if not 0 < density_kg_m3 < 30000:
        raise ValueError('density knob outside plausible solid-material range')
    leaves = inventory['occurrences']
    if len(leaves) != 13 or len({o['name'] for o in leaves}) != 13:
        raise ValueError('Pinned specimen requires thirteen distinct CAD solids')
    ring = next(o for o in leaves if o['name'] == 'Part__Feature003')
    # OCCT reports geometric inertia in mm^5. Density kg/m^3 times 1e-15
    # converts to kg*m^2. Rotation is around the source global Y axis.
    geometric_iyy = ring['geometric_inertia_about_com_mm5'][5]
    inertia = geometric_iyy * density_kg_m3 * 1e-15
    dynamics = dict(inertia_kg_m2=inertia,
        inertia_basis='derived: source outer-ring CAD Iyy times homogeneous density knob; not measured bearing inertia',
        static_friction_nm=0.0, kinetic_friction_nm=0.0,
        viscous_nm_s_per_rad=0.0,
        loss_basis='knob: ideal lossless verification; real seal, rolling and belt losses unresolved',
        density_kg_m3=density_kg_m3, density_basis='knob: homogeneous steel approximation, not source material specification',
        mass_kg=ring['volume_mm3'] * density_kg_m3 * 1e-9,
        source_geometric_iyy_mm5=geometric_iyy,
        source_component=ring['name'], source_step_sha256=inventory['source_sha256'],
        axis_global=[0,1,0], center_global_mm=ring['center_of_mass_global_mm'])
    steps = [
        dict(name='inspect', targets=[o['name'] for o in leaves], requires=[],
             tool={'kind':'visual inspection','basis':'manual pages84-89'},
             action='Check source part identities, printed geometry and bearing orientation',
             completion={'all_parts_present':True,'geometry_check':'required'}, status='planned'),
        dict(name='insert-pivot',targets=['Part__Feature','Part__Feature010'],requires=['inspect'],
             tool={'kind':'hand placement','basis':'draft screw insertion; separate driver approach is not engagement'},
             action='Insert M3x35 BHCS through lower housing along source bearing axis',
             motion={'axis_global':[0,1,0],'path':'straight candidate, clearance unverified'},
             completion={'seated':'required'},status='planned'),
        dict(name='stack-bearing',targets=['Part__Feature005','Part__Feature003','Part__Feature004',
                'Part__Feature006','Part__Feature007','Part__Feature008'],requires=['insert-pivot'],
             tool={'kind':'hand placement','basis':'manual page84 exploded stack'},
             action='Lower shim, opposed F623 pair, upper shim; preserve CAD flange orientation',
             motion={'axis_global':[0,1,0],'path':'straight candidate, clearance unverified'},
             completion={'stack_matches_source':'required'},status='planned'),
        dict(name='close-housing',targets=['Part__Feature001','Part__Feature011'],requires=['stack-bearing'],
             tool={'kind':'hex driver','across_flats_mm':2.0,'basis':'knob: verify actual socket'},
             action='Fit upper housing and second M3x35 screw; frame retention requires surrounding frame',
             completion={'torque_nm':None,'torque_basis':'undetermined','frame_support':'not included'},status='blocked'),
        dict(name='cam-and-check',targets=['Part__Feature002','Part__Feature009','Part__Feature012'],requires=['close-housing'],
             tool={'kind':'hex driver','across_flats_mm':2.0,'basis':'knob: verify actual socket'},
             action='Locate cam hardware from CAD, verify right A-side orientation and free bearing rotation',
             completion={'torque_nm':None,'torque_basis':'undetermined','source_step':'manual later cam installation; sequence provisional'},status='blocked'),
    ]
    specs = {k:[] for k in ['MechAssembly','MechPartInstance','PartComponentDefinition',
                           'CompositionNode','MechJoint','InterfaceDefinition','MechLoadCase','MechMotionCase']}
    metadata = {'source_revision':REV,'source_step_sha256':inventory['source_sha256'],
                'source_inventory_sha256':hashlib.sha256(j(inventory).encode()).hexdigest(),
                'cad_solids':13,'physical_occurrences':11,'geometry':leaves,'assembly_steps':steps,
                'representation':'source geometry inventory; joint reconstruction not certified',
                'unresolved':['frame mates','thread preload','tool swept-volume clearance',
                              'bearing rolling elements and seals','belt forces','printed material/infill']}
    if tool_evidence is not None:
        binding = tool_binding(tool_evidence, inventory)
        metadata['tool_evidence'] = binding
        metadata['source_tool_evidence_sha256'] = binding['sha256']
        metadata['unresolved'].remove('tool swept-volume clearance')
        metadata['unresolved'].extend(['other tool paths', 'driver socket engagement',
                                       'driver handle/hand clearance', 'cam removal/reinstallation action'])
        steps.insert(-1, dict(name='pivot-driver-approach', targets=['Part__Feature010'],
            requires=['close-housing'], tool=binding['tool'],
            action='Approach pivot screw from +Y with cam absent; stop before socket engagement',
            preconditions={'absent_occurrences':['Part__Feature002'],
                           'basis':'derived: installed cam obstructs the measured BRep sweep'},
            motion={'axis_global':[0,-1,0],
                    'start_tip_mm':binding['coaxial_result']['start_tip_mm'],
                    'end_tip_mm':binding['coaxial_result']['end_tip_mm'],
                    'basis':'geometric sweep evidence; source common-frame millimetres'},
            evidence={'sha256':binding['sha256'], 'cam_absent_geometric_clearance':True,
                      'cam_installed_blocked':True, 'misaligned_path_blocked':True},
            completion={'approach_clearance':'verified for stated envelope and cam-absent scene',
                        'socket_engagement':'unverified', 'torque_nm':None,
                        'torque_basis':'undetermined', 'frame_support':'not included'},
            limitations=['No handle/hand geometry, manufacturing tolerance or compliant contact',
                         'No tightening, preload, force control, or automatic execution'],
            status='blocked'))
        steps[-1]['requires'] = ['pivot-driver-approach']
    specs['MechAssembly'].append(dict(name=ASSEMBLY,display_name='Voron V0.2 A-idler — source geometry',
        kind='printer',node_ref='node-'+ASSEMBLY,ground_instance='source-Part__Feature',
        parameters_json=j(metadata),generator='voron.source_inventory',generator_version='1',
        provenance=PROV,is_prior=True))
    members=[]
    for o in leaves:
        comp='cad-component-'+o['name']; inst='source-'+o['name']
        specs['PartComponentDefinition'].append(dict(name=comp,display_name=o['label'],shape_ref='',
            shape_units='mm',material_ref='',is_prior=True,provenance_id=PROV,
            notes='Geometry artifact in MechAssembly.parameters_json; no fabricated MathShapeDefinition'))
        xyzw=o['placement_global']['quaternion_xyzw']
        specs['MechPartInstance'].append(dict(name=inst,assembly_ref=ASSEMBLY,component_ref=comp,
            variant_ref='',placement_json=j({'origin':o['placement_global']['translation_mm'],
            'rotation':[xyzw[3],*xyzw[:3]],'placement_basis':'given','basis':o['placement_basis']}),
            quantity_role='body',quantity=1,is_prior=True,provenance_id=PROV))
        members.append({'ref':comp,'quantity':1})
    specs['CompositionNode'].append(dict(name='node-'+ASSEMBLY,display_name='A-idler CAD solid composition',
        members_json=j(members),notes='13 CAD solids, not a 13-item purchasing BOM',is_prior=True,provenance_id=PROV))
    reduced=dict(name=ROTOR,display_name='A-idler outer-ring reduced dynamics',kind='generic',
        node_ref='node-'+ROTOR,ground_instance='ring-support',parameters_json=j({'dynamics':dynamics}),
        generator='voron.single_ring_reduction',generator_version='1',provenance=PROV,is_prior=True)
    specs['MechAssembly'].append(reduced)
    for name in ['ring-support','ring-rotor']:
        specs['PartComponentDefinition'].append(dict(name=name,display_name=name,shape_units='mm',
            material_ref='',shape_ref='',is_prior=True,provenance_id=PROV,
            notes='Mathematical support' if name=='ring-support' else 'Source outer ring with explicit density knob'))
        specs['MechPartInstance'].append(dict(name=name,assembly_ref=ROTOR,component_ref=name,
            variant_ref='',placement_json=j({'origin':[0,0,0],'rotation':[1,0,0,0],
            'placement_basis':'given','basis':'derived: reduced joint frame z aligned to source Y'}),
            quantity_role='body',quantity=1,is_prior=True,provenance_id=PROV))
    specs['CompositionNode'].append(dict(name='node-'+ROTOR,members_json=j([
        {'ref':'ring-support','quantity':1},{'ref':'ring-rotor','quantity':1}]),is_prior=True,provenance_id=PROV))
    joint=dict(name='voron-ring-axis',assembly_ref=ROTOR,kind='revolute',instance_a='ring-support',
        instance_b='ring-rotor',feature_a='',feature_b='',interface_ref='if-voron-ring-axis',
        dof_json='["rz"]',limits_json='{}',fastener_refs_json='[]',preload_json='{}',
        notes='Ideal axis fixture; not inferred bearing contact or preload',is_prior=True,provenance_id=PROV)
    specs['MechJoint'].append(joint)
    instances={r['name']:r for r in specs['MechPartInstance']}
    specs['InterfaceDefinition'].append(interface_spec(joint,reduced,instances))
    specs['MechLoadCase'].append(dict(name='voron-ring-lossless',assembly_ref=ROTOR,loads_json='[]',
        resultant_json='{}',rotary_dynamics_json=j(dynamics),notes='Geometric ring inertia, steel density knob'))
    specs['MechMotionCase'].append(dict(name='voron-ring-torque',assembly_ref=ROTOR,joint_ref=joint['name'],
        drive='force',formula='',force_n=-1.0,torque_nm=1e-7,duration_s=1.0,step_s=0.01,
        checks_json='[]',contact_ref='',running_gear='slide',
        notes='knob: constant 0.1 microN*m verification drive, not an operating specification'))
    return {'schema':'polari.voron.reference/1','provenance':PROV,'rows':specs,
            'dynamics':dynamics,'procedure_status':'planned/blocked, not simulated or executed',
            'coupling_ports':{'input':{'joint_torque':'N*m'},
                'output':{'q':'rad','q_dot':'rad/s','q_ddot':'rad/s^2'},
                'future_binding':'SimulationCouplingDefinition; no live coupling registered'}}


def run(specimen):
    from mech.mech_analysis_seed import SEED_MECH_ANALYSES
    from polariNoCode.analysis_calls import call_analysis
    tables={name:{r['name']:SimpleNamespace(**r) for r in rows} for name,rows in specimen['rows'].items()}
    tables['AnalysisDefinition']={r['name']:SimpleNamespace(**r) for r in SEED_MECH_ANALYSES}
    manager=SimpleNamespace(idList=[],objectTables=tables)
    out=call_analysis(manager,'mech-motion-run',{'motion_case':'voron-ring-torque','load_case':'voron-ring-lossless'})
    if not out.get('ok'):raise RuntimeError(out)
    dof=call_analysis(manager,'mech-assembly-dof',{'assembly':ROTOR})
    states=sorted([vars(s) for s in tables['MechMotionSimState'].values()],key=lambda x:x['time'])
    return {'source_binding':{'step_sha256':specimen['dynamics']['source_step_sha256'], 'component':specimen['dynamics']['source_component'], 'q_units':'rad'},
            'named_analysis':out,'reduced_dof':dof,'states':states,
            'scope':'offline reference manager; no live database write'}


def main():
    p=argparse.ArgumentParser();p.add_argument('inventory');p.add_argument('output')
    p.add_argument('--tool-evidence', help='Optional source-matched TOOL_APPROACH.json geometric probe')
    a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    evidence=json.loads(Path(a.tool_evidence).read_text()) if a.tool_evidence else None
    specimen=build(json.loads(Path(a.inventory).read_text()), tool_evidence=evidence)
    (out/'polari-rows.json').write_text(json.dumps(specimen,indent=2)+'\n')
    result=run(specimen)
    (out/'polari-run.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
    (out/'physics-input.json').write_text(json.dumps({'rotary_dynamics_json':specimen['dynamics'], 'torque_nm':1e-7, 'duration_s':1.0, 'time_steps_s':[0.004,0.002,0.001]},indent=2)+'\n')
    print('Rows:',sum(map(len,specimen['rows'].values())),'states:',len(result['states']),
          'inertia:',specimen['dynamics']['inertia_kg_m2'],'final q:',result['states'][-1]['q'])

if __name__=='__main__':main()
