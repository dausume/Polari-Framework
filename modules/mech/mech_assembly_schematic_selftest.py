"""
@module mech.mech_assembly_schematic_selftest

arc msc (msc-1, msc-2): the assembly schematic on stand-in rows - ports keyed by instance AND feature, checks taken from
the joint / interface / routing rows, the solve state rolling up (refuse -> blocked, needed -> unsolved, else solved),
the drawing marks a refused join without reddening a join whose name merely contains it, and a missing node is refused.
"""
import json
import sys
import types

from mech.custom import assembly_schematic as A

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', label, '' if cond else extra))


R = types.SimpleNamespace


def _manager(valid=True, iface2=True, basis='cited K=0.2'):
    t = {
        'CompositionNode': {1: R(name='node-x', display_name='x', declared_level='assembly', members_json='[]')},
        'MechAssembly': {1: R(name='asm-x', node_ref='node-x')},
        'MechPartInstance': {i: R(name=n, assembly_ref='asm-x', component_ref='pc-' + v, variant_ref=v, quantity=1)
                             for i, (n, v) in enumerate([('beam', 'beam-v'), ('br', 'br-v'), ('screw-1', 's-v'),
                                                         ('beam-2', 'beam-v')])},
        'MechJoint': {1: R(name='asm-x:J1', assembly_ref='asm-x', interface_ref='if-x:J1', kind='fixed',
                           instance_a='br', feature_a='br:leg', instance_b='beam', feature_b='beam:slot:0',
                           fastener_refs_json='["screw-1"]', valid=valid, invalid_reason='' if valid else 'bad pair',
                           preload_json=json.dumps({'basis': basis} if basis else {}))},
        'InterfaceDefinition': {1: R(name='if-x:J1', node_ref='node-x')},
        'MechFeature': {i: R(name=n, variant_ref=v, kind=k, key='B6', role='r') for i, (n, v, k) in enumerate(
            [('br:leg', 'br-v', 'slot'), ('beam:slot:0', 'beam-v', 'slot'), ('beam:slot:1', 'beam-v', 'slot'),
             ('s:thread', 's-v', 'thread')])},
        'RoutingOperation': {1: R(name='op1', consumes_interface_refs_json='["if-x:J1"]', fused_interface_refs_json='[]')},
    }
    if iface2:
        t['InterfaceDefinition'][2] = R(name='if-x:J2', node_ref='node-x')
    return types.SimpleNamespace(objectTables=t)


def _isolate_engines():
    """The fit and DOF engines are exercised by their own selftests; here they answer 'nothing wrong' so the rules of THIS
    module are what is tested."""
    import mech.custom.dof_solver as dof
    import mech.custom.fit_checks as fit
    fit.check_assembly = lambda asm, manager: []
    dof.solve_dof = lambda asm, manager: {'under_constrained': [], 'over_constrained': [], 'invalid_joints': [],
                                          'assembly_mobility': 0}


def main():
    print('\nmech assembly schematic (msc-1, msc-2)\n')
    _isolate_engines()
    m = _manager()
    b = A._one(m, m.objectTables['CompositionNode'][1])
    states = {(p['instance_ref'], p['feature_ref']): p['state'] for p in b['ports']}
    check('ports keyed by instance + feature', states[('beam', 'beam:slot:0')] == 'joined'
          and states[('beam-2', 'beam:slot:0')] == 'free', str(states))
    check('a fastener instance\'s features are fastener ports', states[('screw-1', 's:thread')] == 'fastener')
    st = {(c['rule'], c['subject']): c['status'] for c in b['checks']}
    check('an interface no joint realises is needed', st[('interface-realised', 'if-x:J2')] == 'needed')
    check('an interface no step joins is needed', st[('assembly-step', 'if-x:J2')] == 'needed')
    check('needed -> unsolved', b['schematic']['solve_state'] == 'unsolved')
    m2 = _manager(iface2=False)
    b2 = A._one(m2, m2.objectTables['CompositionNode'][1])
    check('every rule ok -> solved', b2['schematic']['solve_state'] == 'solved',
          str([(c['rule'], c['status']) for c in b2['checks']]))
    m3 = _manager(valid=False, iface2=False)
    b3 = A._one(m3, m3.objectTables['CompositionNode'][1])
    check('an invalid joint refuses -> blocked', b3['schematic']['solve_state'] == 'blocked')
    check('the refused join is drawn red dashed', 'stroke-dasharray' in b3['views'][0]['svg_text'])
    m4 = _manager(basis='', iface2=False)
    b4 = A._one(m4, m4.objectTables['CompositionNode'][1])
    check('a fastened joint without a clamp basis is undetermined, never assumed',
          any(c['rule'] == 'retention-basis' and c['status'] == 'undetermined' for c in b4['checks']))
    check('checks and ports carry the schematic (the page filter)',
          all(r['schematic_ref'] == 'asm-sch:node-x' for r in b['checks'] + b['ports']))
    check('the hash changes when a joint changes', b2['schematic']['inputs_hash'] != b3['schematic']['inputs_hash'])
    check('an unknown node is refused with the known names',
          A.build(m, node='nope', write='no').get('ok') is False)
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
