"""
@module mech.mech_assembly_schematic_seed

arc msc (msc-1, msc-2): the assembly-schematic analyses (custom/assembly_schematic.py) as AnalysisDefinition rows + one
runnable SolutionDefinition each (mech-run-assembly-schematic-*), the row tables, and /display/assembly-schematics.
"""
import json

from mech.mech_analysis_seed import _solution
from mech.objects.assembly_schematic._shared import PROV

_A = (
    ('mech-assembly-schematic-build', 'build', {'node': 'CompositionNode name', 'write': 'yes | no'},
     'Build the assembly schematic of one composition node: its component, every member feature as a port (joined / '
     'fastener / free), the checks the existing engines give (joint validity, fit, DOF, retention basis, assembly '
     'step) and the structure drawing.'),
    ('mech-assembly-schematic-all', 'build_all', {'write': 'yes | no'},
     'Build the assembly schematic of every composition node.'),
)
SEED_ASSEMBLY_SCHEMATIC_ANALYSES = [dict(
    name=n, domain='mech', callable_ref='mech.custom.assembly_schematic:' + fn, description=d,
    params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
    notes='Dustin 2026-12-09: assembly schematic definitions and their componentization (arc msc)',
    _converge=('params_json', 'callable_ref', 'description')) for n, fn, p, d in _A]
SEED_ASSEMBLY_SCHEMATIC_SOLUTIONS = [dict(_solution(n, p, d), _converge=('definition', 'contract_json'))
                                     for n, _, p, d in _A]


def assembly_schematic_seed_pairs():
    from mech.mech_assembly_schematic_page import SEED_ASSEMBLY_SCHEMATIC_PAGE_DISPLAYS
    from mech.objects.assembly_schematic.AssemblySchematic import AssemblySchematic
    from mech.objects.assembly_schematic.AssemblySchematicCheck import AssemblySchematicCheck
    from mech.objects.assembly_schematic.AssemblySchematicComponent import AssemblySchematicComponent
    from mech.objects.assembly_schematic.AssemblySchematicPort import AssemblySchematicPort
    from mech.objects.assembly_schematic.AssemblySchematicView import AssemblySchematicView
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AssemblySchematic', AssemblySchematic, []),
            ('AssemblySchematicComponent', AssemblySchematicComponent, []),
            ('AssemblySchematicPort', AssemblySchematicPort, []),
            ('AssemblySchematicCheck', AssemblySchematicCheck, []),
            ('AssemblySchematicView', AssemblySchematicView, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ASSEMBLY_SCHEMATIC_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ASSEMBLY_SCHEMATIC_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_ASSEMBLY_SCHEMATIC_PAGE_DISPLAYS)]
