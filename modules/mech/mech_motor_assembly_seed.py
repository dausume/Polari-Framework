"""
@module mech.mech_motor_assembly_seed

Step 5 of the NEMA plan (Dustin 2026-12-08: "account for all sizes"; "restart and move on"): a motor placed as
assembly rows, one assembly per NEMA frame that has a surveyed motor. Each is built from catalogue rows only:

  plate     motor-plate-nema-<n>          (ground)
  motor     motor-body-stepper-<model>    face on the plate's motor face, pilot in the pilot bore
  screw-1-4 iso4762-<M>x<L>               the length the plate row chose (none when the plate states a gap)
  coupling  shaft-coupling-<a>x<b>-<form> only where a catalogued coupling takes the shaft

joints: <asm>:face  fixed     plate pilot-bore <-> motor pilot, fastened by the four screws
        <asm>:rotor revolute  motor shaft <-> coupling hub-1 (the rotor turning; the rotor is inside the motor row)

Which motor stands for a frame: one with a cited price first (the costing can price the assembly), then by name.
What the rows cannot say is carried on the assembly (the plate's gaps: engagement short, through-flange screw
length, no coupling for the shaft) - the fit checks and the DOF count run on them as on any assembly.
"""
import json

PROV = 'mma-0'


def _j(o):
    return json.dumps(o, sort_keys=True)


def _inst(name, asm, variant, origin, role='body', notes=''):
    return {'name': name, 'assembly_ref': asm, 'variant_ref': variant, 'component_ref': 'pc-mech-%s' % variant,
            'placement_json': _j({'origin': [round(float(c), 3) for c in origin], 'rotation': [1, 0, 0, 0],
                                  'placement_basis': 'derived from the catalogue features'}),
            'material_option_ref': '', 'quantity_role': role, 'quantity': 1, 'notes': notes, 'is_prior': True,
            'provenance_id': PROV}


def _joint(name, asm, kind, a, fa, b, fb, fasteners=(), origin=(0, 0, 0), notes=''):
    return {'name': name, 'assembly_ref': asm, 'kind': kind, 'instance_a': a, 'feature_a': fa, 'instance_b': b,
            'feature_b': fb, 'interface_ref': 'if-%s' % name, 'dof_json': '',
            'limits_json': _j({'origin': list(origin)}), 'ratio': 0.0, 'preload_json': _j({}),
            'fastener_refs_json': _j(list(fasteners)), 'valid': True, 'invalid_reason': '', 'notes': notes,
            'is_prior': True, 'provenance_id': PROV}


def motor_assembly_rows():
    from mech.mech_catalog_seed import SEED_PART_FAMILIES, SEED_PART_VARIANTS
    from mech.mech_motor_price_seed import motor_price_rows
    fam = {f['name']: json.loads(f['dimension_table_json']) for f in SEED_PART_FAMILIES}
    bodies, plates, cpl = fam['motor-body-stepper'], fam['motor-plate-nema'], fam['shaft-coupling']
    variants = {v['name'] for v in SEED_PART_VARIANTS}
    priced = {c['item_ref'] for c in motor_price_rows()[1]}
    asms, insts, joints = [], [], []
    for frame, plate in sorted(plates.items(), key=lambda kv: int(kv[0][4:])):
        n = frame[4:]
        mine = sorted((k for k, b in bodies.items() if b['frame_ref'] == 'motor-frame-nema-%s' % n),
                      key=lambda k: (bodies[k]['motor_ref'] not in priced, k))
        if not mine:
            continue                                   # NEMA 16: no square-face motor surveyed (stated on the plate)
        mv = mine[0]                                   # the body table is keyed by variant name
        body = bodies[mine[0]]
        a = 'mma-nema%s' % n
        gaps = list(plate['gaps'])
        insts.append(_inst('%s:plate' % a, a, 'motor-plate-nema-%s' % n, (0, 0, 0), notes='ground'))
        insts.append(_inst('%s:motor' % a, a, mv, (0, 0, 0), notes='face on the plate motor face (z=0), body -z'))
        screws = []
        p2 = float(plate['bolt_pitch']) / 2
        if plate['screw_length'] > 0:
            sv = 'iso4762-%sx%s' % (plate['screw'], ('%g' % plate['screw_length']))
            if sv not in variants:
                raise ValueError('%s: screw %s not in the catalogue' % (a, sv))
            # one fixed point joint per screw position (the dof_solver convention: 2+ positions fix rz)
            for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), 1):
                nm = '%s:screw-%d' % (a, i)
                screws.append(nm)
                insts.append(_inst(nm, a, sv, (sx * p2, sy * p2, plate['station_thickness']), role='fastener',
                                   notes='head on the plate top, into the motor tapped hole'))
                joints.append(_joint('%s:screw-%d' % (a, i), a, 'fixed', '%s:plate' % a,
                                     'motor-plate-nema-%s:motor-hole:%d' % (n, i - 1), '%s:motor' % a, '',
                                     fasteners=[nm], origin=(sx * p2, sy * p2, 0),
                                     notes='%s into the motor\'s blind tapped hole: %s' % (sv, plate['screw_note'])))
        joints.append(_joint('%s:pilot' % a, a, 'cylindrical', '%s:plate' % a, 'motor-plate-nema-%s:pilot-bore' % n,
                             '%s:motor' % a, '%s:pilot' % mv,
                             notes='the pilot centres the motor in the bore (the screws hold it)'))
        if not screws:
            joints[-1].update(valid=False, invalid_reason='nothing holds the motor: screws not chosen (%s)'
                              % plate['screw_note'])
        sd = float(body['shaft_dia'])
        fits = sorted(k for k, c in cpl.items() if float(c['bore_1']) == sd)
        if fits:
            cv = 'shaft-coupling-%s' % fits[0]
            L = float(cpl[fits[0]]['length'])
            insts.append(_inst('%s:coupling' % a, a, cv, (0, 0, float(body['shaft_length'])),
                               notes='hub 1 over the last %g mm of the shaft, grub-fixed' % (L / 2)))
            joints.append(_joint('%s:rotor' % a, a, 'revolute', '%s:motor' % a, '%s:shaft' % mv,
                                 '%s:coupling' % a, '%s:hub-1' % cv, origin=(0, 0, float(body['shaft_length'])),
                                 notes='the rotor turning (the rotor is inside the motor row); hub grub-fixed'))
        else:
            gaps.append('no catalogued coupling takes a %g mm shaft' % sd)
        asms.append({'name': a, 'display_name': '%s motor on its plate (%s)' % (frame, body['motor_ref']),
                     'kind': 'generic', 'system_ref': '', 'node_ref': 'node-%s' % a,
                     'ground_instance': '%s:plate' % a,
                     'parameters_json': _j({'frame': frame, 'motor': body['motor_ref'], 'plate':
                                            'motor-plate-nema-%s' % n, 'screws': len(screws),
                                            'coupling': bool(fits)}),
                     'generator': 'mech.mech_motor_assembly_seed', 'generator_version': PROV,
                     'notes': ('; '.join(gaps) or 'complete'), 'provenance': 'MECH_NETWORK_PLAN 2e step 5',
                     'is_prior': True, 'provenance_id': PROV})
    return asms, insts, joints


def motor_composition_rows(a, i, j):
    """the composition rows the mxc splice owns, by the same helpers as the mfx fixtures: a component per variant,
    a node per assembly (members = its BOM), an interface per joint."""
    from mech.custom.joint_interface import interface_spec
    from mech.mech_assembly_seed import _components, _nodes
    from mech.mech_catalog_seed import SEED_FEATURES
    by_inst = {x['name']: x for x in i}
    by_asm = {x['name']: x for x in a}
    feats = {f['name']: f for f in SEED_FEATURES}
    ifaces = [interface_spec(x, by_asm[x['assembly_ref']], by_inst, feats) for x in j]
    return _components(i), _nodes(a, i), ifaces


def motor_assembly_seed_pairs():
    from mech.objects.assembly.MechAssembly import MechAssembly
    from mech.objects.assembly.MechJoint import MechJoint
    from mech.objects.assembly.MechPartInstance import MechPartInstance
    a, i, j = motor_assembly_rows()
    pairs = [('MechAssembly', MechAssembly, a), ('MechPartInstance', MechPartInstance, i),
             ('MechJoint', MechJoint, j)]
    try:
        from composition.component_basis import PartComponentDefinition
        from composition.interface_basis import InterfaceDefinition
        from composition.node_basis import CompositionNode
    except ImportError:
        print('[MotorAssemblySeed] composition not importable - the splice rows are not written', flush=True)
        return pairs
    comps, nodes, ifaces = motor_composition_rows(a, i, j)
    return pairs + [('PartComponentDefinition', PartComponentDefinition, comps),
                    ('CompositionNode', CompositionNode, nodes),
                    ('InterfaceDefinition', InterfaceDefinition, ifaces)]
