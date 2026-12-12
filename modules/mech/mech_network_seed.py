"""
@module mech.mech_network_seed

arc mns: mechanical network element kinds (bond-graph roles + drawn symbols) and the network analyses (+ solutions).
Appended to mech_seed_pairs. Networks, levels, nodes, elements and schematic views are DERIVED rows (written by the
analyses from the MechAxisDriveTrain rows), so none are seeded.
"""
import json

from mech.mech_analysis_seed import _solution
from mech.objects.mech_network._shared import (PROV, SEED_MECH_NETWORK_ELEMENT_KINDS, SEED_MECH_PART_GROUPS,
                                               SEED_MECH_SCHEMATIC_VIEW_KINDS)

_A = (
    ('mech-network-from-drivetrain', 'network_from_drivetrain', {'drivetrain': 'MechAxisDriveTrain name'},
     'Generate the mechanical network (bond-graph typed) of a motor-to-axis drivetrain, derive its state-space model '
     '(A, B, natural frequencies) and draw one top-down schematic per reference level.'),
    ('mech-network-all', 'all_networks', {}, 'Networks, state space and schematic views for every drivetrain.'),
    ('mech-network-state-space', 'state_space', {'network': 'MechNetwork name'},
     'The linear state-space model x\' = A x + B u of a mechanical network.'),
    ('mech-network-render', 'render_views', {'network': 'MechNetwork name', 'view': 'view kind key, empty = all'},
     'Draw a mechanical network: one SVG per reference level x behaviour view, seen from above, z-angles labelled; '
     'every element classed by part group and kind for the page\'s part filter.'),
)
_S = (
    ('mech-network-simulate', 'simulate', {'network': 'MechNetwork name', 'distance_mm': 'move of the load (50)',
                                           'speed_mm_s': 'max speed (-1 = 80 % of the drivetrain usable speed)',
                                           'accel_m_s2': 'acceleration (-1 = the drivetrain target)',
                                           'target_node': 'node to move (empty = the first load)'},
     'Simulate one commanded move of a mechanical network in time: stepper torque-angle law limited by the pull-out '
     'curve, the network state space, RK4. Following error, lost steps, settle, ringing, joules per move.'),
    ('mech-network-simulate-all', 'simulate_all', {'distance_mm': 'move of each load (50)'},
     'The default move simulated on every mechanical network.'),
)
SEED_MNS_ANALYSES = [dict(name=n, domain='mech', callable_ref='mech.custom.mech_network:' + fn, description=d,
                          params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='Dustin 2026-12-08: mechanical schematic / state-space view')
                     for n, fn, p, d in _A]
SEED_MNS_ANALYSES += [dict(name=n, domain='mech', callable_ref='mech.custom.mech_network_sim:' + fn, description=d,
                           params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id='mns-3',
                           notes='Dustin 2026-12-08: the simulation itself') for n, fn, p, d in _S]
SEED_MNS_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A + _S]
# arc msc (msc-5, Dustin 2026-12-09): a mechanical schematic cut into components (motor / reducer / linear drive /
# carriage) with ports, parts by role and checks - mech.custom.mech_schematic_components
_C = (
    ('mech-schematic-components', 'components', {'network': 'MechNetwork name', 'write': 'yes | no'},
     'Cut a mechanical network into its components (motor, reducer stages, linear drive, carriage) with their ports '
     '(shaft torque / speed, carriage force / velocity, frame), parts by role and checks (value basis, simulated move).'),
    ('mech-schematic-components-all', 'components_all', {'write': 'yes | no'},
     'The components of every mechanical network.'),
)
SEED_MNS_ANALYSES += [dict(name=n, domain='mech', callable_ref='mech.custom.mech_schematic_components:' + fn,
                           description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id='msc-5',
                           notes='Dustin 2026-12-09: componentization of mechanical schematics (arc msc)')
                      for n, fn, p, d in _C]
SEED_MNS_SOLUTIONS += [_solution(n, p, d) for n, fn, p, d in _C]


def network_seed_pairs():
    from mech.objects.mech_network.MechNetwork import MechNetwork
    from mech.objects.mech_network.MechNetworkElement import MechNetworkElement
    from mech.objects.mech_network.MechNetworkElementKind import MechNetworkElementKind
    from mech.objects.mech_network.MechNetworkLevel import MechNetworkLevel
    from mech.objects.mech_network.MechNetworkNode import MechNetworkNode
    from mech.objects.mech_network.MechNetworkPartGroup import MechNetworkPartGroup
    from mech.objects.mech_network.MechNetworkSimRun import MechNetworkSimRun
    from mech.objects.mech_network.MechSchematicView import MechSchematicView
    from mech.objects.mech_network.MechSchematicViewKind import MechSchematicViewKind
    from mech.objects.mech_network.MechSchematicCheck import MechSchematicCheck
    from mech.objects.mech_network.MechSchematicComponent import MechSchematicComponent
    from mech.objects.mech_network.MechSchematicComponentPart import MechSchematicComponentPart
    from mech.objects.mech_network.MechSchematicPort import MechSchematicPort
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_network_page import SEED_MECH_NETWORK_PAGE_DISPLAYS
    return [('MechNetworkElementKind', MechNetworkElementKind, SEED_MECH_NETWORK_ELEMENT_KINDS),
            ('MechNetworkPartGroup', MechNetworkPartGroup, SEED_MECH_PART_GROUPS),
            ('MechSchematicViewKind', MechSchematicViewKind, SEED_MECH_SCHEMATIC_VIEW_KINDS),
            ('MechNetwork', MechNetwork, []), ('MechNetworkLevel', MechNetworkLevel, []),
            ('MechNetworkNode', MechNetworkNode, []), ('MechNetworkElement', MechNetworkElement, []),
            ('MechSchematicView', MechSchematicView, []), ('MechNetworkSimRun', MechNetworkSimRun, []),
            ('MechSchematicComponent', MechSchematicComponent, []),
            ('MechSchematicComponentPart', MechSchematicComponentPart, []),
            ('MechSchematicPort', MechSchematicPort, []), ('MechSchematicCheck', MechSchematicCheck, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MNS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MNS_SOLUTIONS),
            # the page is seeded on boot too (manifest pages are only read on live admission); code-owned definition
            ('DisplayDefinition', DisplayDefinition, SEED_MECH_NETWORK_PAGE_DISPLAYS)]
