"""
@module mech.mech_extrusion_seed

Configurable extrusion profiles: the row classes (mech_extrusion_basis) and their operations as AnalysisDefinition +
one-call SolutionDefinition rows, run through /executeSolutionStepped (custom/extrusion_rows):

  mech-extrusion-refresh        -> mech-run-extrusion-refresh        choices + preset profiles -> rows
  mech-extrusion-copy           -> mech-run-extrusion-copy           (profile) -> new editable profile
  mech-extrusion-set-parameter  -> mech-run-extrusion-set-parameter  (profile, key, value)
  mech-extrusion-set-kind       -> mech-run-extrusion-set-kind       (profile, element, kind)
  mech-extrusion-evaluate       -> mech-run-extrusion-evaluate       (profile)
  mech-extrusion-definition     -> mech-run-extrusion-definition     (profile) -> math package JSON
  mech-extrusion-drawing        -> mech-run-extrusion-drawing        (profile) -> section SVG
"""
import json

from mech import mech_extrusion_basis as rows
from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-extrusion-refresh', 'extrusion_refresh', {},
     'List the extrusion systems, side kinds, support kinds and preset profiles as rows; every preset is evaluated.'),
    ('mech-extrusion-copy', 'extrusion_copy', {'profile': 'profile id'},
     'Copy a profile into a new editable profile (custom-N).'),
    ('mech-extrusion-set-parameter', 'extrusion_set_parameter',
     {'profile': 'editable profile id', 'key': 'nx | ny | length_mm', 'value': 'number'},
     'Change the grid size or length of an editable profile; new cells, sides and boundaries get default kinds.'),
    ('mech-extrusion-set-kind', 'extrusion_set_kind',
     {'profile': 'editable profile id', 'element': 'cell:i,j | side:i,j,S | boundary:i,j,E', 'kind': 'kind id'},
     'Set one cell support, side kind or boundary kind; requirements are re-checked and failures listed.'),
    ('mech-extrusion-evaluate', 'extrusion_evaluate', {'profile': 'profile id'},
     'Re-check requirements and recompute section properties, slots and bores from the math definition.'),
    ('mech-extrusion-definition', 'extrusion_definition', {'profile': 'profile id'},
     'The profile\'s math package (MathShape CSG + Matrix equation rows) as JSON text.'),
    ('mech-extrusion-drawing', 'extrusion_drawing', {'profile': 'profile id'},
     'The profile\'s section drawn from the same math definition, as SVG text.'),
    ('mech-extrusion-beam-new', 'beam_new', {'profile': 'profile id'},
     'A new beam of one segment of the profile.'),
    ('mech-extrusion-beam-append', 'beam_append', {'beam': 'beam id', 'profile': 'profile id'},
     'Add a profile segment (100 mm) at the end of the beam; transitions are re-checked.'),
    ('mech-extrusion-beam-machine', 'beam_machine', {'beam': 'beam id', 'segment': 'stock segment (row name or number)'},
     'Add a machined copy of a profile segment at the end; then machine cells away on it.'),
    ('mech-extrusion-beam-toggle-cell', 'beam_toggle_cell', {'beam': 'beam id', 'segment': 'machined segment', 'cell': 'i,j'},
     'Machine a cell (sub-beam) away over a machined segment, or restore it.'),
    ('mech-extrusion-beam-set-length', 'beam_set_length', {'beam': 'beam id', 'segment': 'segment', 'value': 'mm'},
     'Change one segment\'s length.'),
    ('mech-extrusion-beam-remove-segment', 'beam_remove_segment', {'beam': 'beam id', 'segment': 'segment'},
     'Remove a segment (not a stock that machined segments use).'),
    ('mech-extrusion-beam-set-process', 'beam_set_process', {'beam': 'beam id', 'process': 'printed | machined-from-stock'},
     'Choose how the beam is made; machined-from-stock adds the stock rule.'),
    ('mech-extrusion-beam-evaluate', 'beam_evaluate', {'beam': 'beam id'},
     'Re-check segments, transitions and the process rule; recompute mass, stiffness, slot runs and end taps.'),
    ('mech-extrusion-fitting-evaluate', 'fitting_evaluate', {'fitting': 'fitting id'},
     'Rebuild one joining plate, end cap or slot cover and refresh its results.'),
    ('mech-extrusion-fitting-copy', 'fitting_copy', {'fitting': 'fitting id'}, 'Copy a fitting into a new editable one.'),
    ('mech-extrusion-fitting-set-parameter', 'fitting_set_parameter', {'fitting': 'editable fitting', 'key': 'parameter', 'value': 'number'},
     'Change pads, arm width, corner radius, thickness or length of an editable fitting.'),
    ('mech-extrusion-fitting-set-choice', 'fitting_set_choice', {'fitting': 'editable plate', 'choice': 'plate-<key>-<value>'},
     'Set a plate\'s shape, material, hole fit, head or hull fill.'),
    ('mech-extrusion-fitting-definition', 'fitting_definition', {'fitting': 'fitting id'},
     'The fitting\'s math package (MathShape + Matrix rows) as JSON text.'),
    ('mech-extrusion-beam-fittings', 'beam_fittings', {'beam': 'beam id'},
     'Make an end cap for each end face and a flush cover for every slot run of the beam.'),
    ('mech-extrusion-set-material', 'extrusion_set_material', {'profile': 'editable profile', 'material': 'core material name or alias'},
     'Make a profile in any core material: mass and E*I come from its sections; process route is reported.'),
    ('mech-extrusion-set-process', 'extrusion_set_process', {'profile': 'editable profile', 'process': 'extrusion | pultrusion | fdm-print | casting | machining'},
     'How the profile is made (checked against the material\'s process sections).'),
    ('mech-extrusion-beam-set-material', 'beam_set_material', {'beam': 'beam id', 'material': 'core material'},
     'Make a beam in any core material.'),
    ('mech-extrusion-fitting-set-material', 'fitting_set_material', {'fitting': 'editable fitting', 'material': 'core material'},
     'Make a fitting in any core material.'),
    ('mech-extrusion-beam-definition', 'beam_definition', {'beam': 'beam id'},
     'The beam\'s math package (every segment\'s MathShape prism, unioned, + Matrix rows) as JSON text.'),
)
SEED_EXTRUSION_ANALYSES = [dict(
    name=n, domain='mech', callable_ref='mech.custom.extrusion_rows:' + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='mech-extrusion-rows-v1',
    notes='Configurable N x M extrusion profiles on rows; geometry from custom/families/extrusion_lattice.')
    for n, fn, p, d in _OPS]
SEED_EXTRUSION_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def _choice_rows():
    from mech.custom.families import extrusion_lattice as lattice
    systems = [dict(name=k, **v) for k, v in lattice.SYSTEMS.items()]
    sides = [dict(name=k, label=v['label'], slotted='yes' if v['slotted'] else 'no', channel='yes' if v['channel'] else 'no',
                  requires=v['requires']) for k, v in lattice.SIDE_KINDS.items()]
    from mech.custom.extrusion_rows import choice_rows, support_kind_rows
    from mech.custom.families import extrusion_fittings as ef
    supports = support_kind_rows() + choice_rows()
    fittings = [dict(name=k, label=v['label'], listed='yes', listed_under='catalogue', editable='no', kind=v['cfg']['kind'],
                     reference=v['reference'], config_json=json.dumps(v['cfg'], sort_keys=True), status='not evaluated')
                for k, v in ef.presets().items()]
    profiles = [dict(name=k, label=v['label'], like=v['like'], listed='yes', editable='no', system_ref=v['spec']['system'],
                     nx=v['spec']['nx'], ny=v['spec']['ny'], length_mm=v['spec']['length_mm'],
                     spec_json=json.dumps(v['spec'], sort_keys=True), status='not evaluated')
                for k, v in lattice.presets().items()]
    return dict(MechExtrusionSystem=systems, MechExtrusionSideKind=sides, MechExtrusionSupportKind=supports,
                MechExtrusionProfile=profiles, MechExtrusionFitting=fittings)
EXTRUSION_CLASSES = ('MechExtrusionSystem', 'MechExtrusionSideKind', 'MechExtrusionSupportKind', 'MechExtrusionProfile',
                     'MechExtrusionElement', 'MechExtrusionParameter', 'MechExtrusionSlot', 'MechExtrusionBeam',
                     'MechExtrusionSegment', 'MechExtrusionTransition', 'MechExtrusionSlotRun', 'MechExtrusionSegmentCell',
                     'MechExtrusionFitting')


def extrusion_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    seeded = _choice_rows()
    return [(c, getattr(rows, c), seeded.get(c, [])) for c in EXTRUSION_CLASSES] + [
        ('AnalysisDefinition', AnalysisDefinition, SEED_EXTRUSION_ANALYSES),
        ('SolutionDefinition', SolutionDefinition, SEED_EXTRUSION_SOLUTIONS)]
