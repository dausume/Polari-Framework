"""
@module mech.mech_gantry_seed

arc mgt: mechanical drive kinds, mechanical linear guide kinds, mechanical gantry layouts, example gantries, the
SFU ball-screw part family, and the mech-gantry-check analyses (+ solutions). Appended to mech_seed_pairs.
"""
from mech.mech_analysis_seed import _solution
from mech.objects.mech_gantry._shared import (PROV, SEED_BALLSCREW_FAMILY, SEED_MECH_DRIVE_KINDS, SEED_MECH_GANTRIES,
                                              SEED_MECH_AXIS_DRIVETRAINS, SEED_MECH_GUIDE_KINDS,
                                              SEED_MECH_LAYOUT_KINDS)
import json

_A = (
    ('mech-gantry-check', 'gantry_check', {'gantry': 'MechGantryDefinition name'},
     'Check a mechanical gantry: layout x per-axis mechanical guide x mechanical drive, catalogue parts and sizes, '
     'travel per motor revolution; kinematic / catalogue consistency only.'),
    ('mech-gantry-check-all', 'all_gantries', {}, 'Check every mechanical gantry definition.'),
)
_B = (
    ('mech-axis-drivetrain-check', 'drivetrain_check', {'drivetrain': 'MechAxisDriveTrain name'},
     'A catalogue motor joined to a gantry axis through optional mechanical reducers: carriage force (J per metre) '
     'and speed from the pull-out curve, holding force, reflected mass, usable speed under the stated load.'),
    ('mech-axis-drivetrain-check-all', 'all_drivetrains', {}, 'Every motor-to-axis drivetrain, with a comparison.'),
)
SEED_MGT_ANALYSES = [dict(name=n, domain='mech', callable_ref='mech.custom.mech_gantry:' + fn, description=d,
                          params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='Dustin 2026-12-08: guide x drive x layout, mech-prefixed')
                     for n, fn, p, d in _A]
SEED_MGT_ANALYSES += [dict(name=n, domain='mech', callable_ref='mech.custom.mech_drivetrain:' + fn, description=d,
                           params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id='mgt-2',
                           notes='Dustin 2026-12-08: gantry behaviour with a joined motor, direct and through reducers')
                      for n, fn, p, d in _B]
SEED_MGT_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A + _B]


def gantry_seed_pairs():
    from mech.objects.mech_gantry.MechAxisDriveTrain import MechAxisDriveTrain
    from mech.objects.mech_gantry.MechDriveKind import MechDriveKind
    from mech.objects.mech_gantry.MechGantryDefinition import MechGantryDefinition
    from mech.objects.mech_gantry.MechGantryLayoutKind import MechGantryLayoutKind
    from mech.objects.mech_gantry.MechLinearGuideKind import MechLinearGuideKind
    from mech.objects.catalog.MechPartFamily import MechPartFamily
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechDriveKind', MechDriveKind, SEED_MECH_DRIVE_KINDS),
            ('MechLinearGuideKind', MechLinearGuideKind, SEED_MECH_GUIDE_KINDS),
            ('MechGantryLayoutKind', MechGantryLayoutKind, SEED_MECH_LAYOUT_KINDS),
            ('MechGantryDefinition', MechGantryDefinition, SEED_MECH_GANTRIES),
            ('MechAxisDriveTrain', MechAxisDriveTrain, SEED_MECH_AXIS_DRIVETRAINS),
            ('MechPartFamily', MechPartFamily, [SEED_BALLSCREW_FAMILY]),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MGT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MGT_SOLUTIONS)]
