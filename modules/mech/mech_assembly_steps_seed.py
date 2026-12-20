"""
@module mech.mech_assembly_steps_seed

The assembly-step engine (asi-0, asi-0a, asi-2, asi-2a, cft-5, cft-7; Dustin 2026-11-29: "we need the assembly engine
paired with animations being generated along with real physics evaluation ... simulation validation before wrapping
up") as analyses and no-code solutions. The step physics is WOVEN, not monolithic (Dustin 2026-11-29: "we have
already flushed out a lot of physics by making no-code bound to them and having polari act as the way to weave them
together"): one SolutionDefinition per step KIND chains small analyses by name, results flowing through the no-code
context (an AnalysisCall spreads its result's keys into the context):

  mech-run-step-base         stability -> compose -> record
  mech-run-step-slide        geometry -> mobility -> fit -> insertion run -> stability -> compose -> record
  mech-run-step-subassembly  geometry -> mobility -> insertion run (lift + set-down) -> stability -> compose -> record
  mech-run-step-fasten       geometry -> mobility -> fit -> tightening run (which calls mech-joint-fastening, existing)
                             -> stability -> compose -> record
Analyses (custom/assembly_steps, assembly_geometry, assembly_proof, assembly_motion):
  mech-assembly-steps, mech-assembly-geometry, mech-assembly-step-proof, mech-assembly-motion-script (drivers),
  mech-step-geometry, mech-step-mobility, mech-step-fit, mech-step-insertion-run, mech-step-tightening-run,
  mech-step-stability, mech-step-compose, mech-step-record (the woven primitives).
Pairs are appended in mech_motion_seed.mech_seed_pairs() to the existing AnalysisDefinition / SolutionDefinition /
MechAssemblyOperation class entries (no new class entry except the new row class MechAssemblyRun, seeded empty).

@consumers mech.mech_motion_seed (seed pairs), mech.mech_assembly_steps_selftest, mech.mech_step_proof_selftest
"""
import json

from mech.mech_analysis_seed import _solution
from polariNoCode import graph_builder as gb

_S = {'assembly': 'MechAssembly name', 'step': 'the step id (unit/seq) of the current proof session'}
_OPS = (
    ('mech-voron-build', 'mech.custom.voron.build_rows:record_build', {},
     'Validate the configured Voron mechanical package, bind source occurrences and native geometry to a revisioned '
     'printer assembly and record its checklist and detailed operations in the shared assembly routing tables.'),
    ('mech-assembly-steps', 'mech.custom.assembly_steps:assembly_steps',
     {'assembly': 'MechAssembly name', 'down_json': 'JSON gravity direction (default [0,0,-1])',
      'write': "'yes' (default) writes the RoutingDefinition / RoutingOperation / MechAssemblyOperation rows"},
     'The hierarchical assembly order of a generated assembly from its joint graph by assembly-by-disassembly (joint '
     'oracle, no geometry): sub-assemblies (planar frames, rungs) where the joints allow, a part before the fasteners '
     'that hold it, a captured panel before the member that closes its capture; written as routing rows (R-1). '
     'Grade: order proposed, paths unverified.'),
    ('mech-assembly-geometry', 'mech.custom.assembly_geometry:assembly_geometry',
     {'assembly': 'MechAssembly name', 'out_dir': 'output folder outside the repo (default: the scratchpad)'},
     'The B-rep solid of every part variant through headless FreeCAD from the family / recipe parameters the rows '
     'hold, cached by revision; volume, mass and centre of mass per part from the B-rep against the rows\' mass; one '
     'STL (display only) and one BREP per variant.'),
    ('mech-assembly-step-proof', 'mech.custom.assembly_proof:assembly_step_proof',
     {'assembly': 'MechAssembly name', 'out_dir': 'output folder', 'down_json': 'JSON gravity direction',
      'geometry_order': "'yes' (default): order by geometric disassembly (asi-2a); 'no': the joint-oracle order"},
     'Every step proven on the B-rep solids and its physics woven from Polari\'s engines through the step-kind '
     'solutions: final pose interference and contact area, the exact swept insertion path (alternatives when '
     'blocked), mobility, fit, insertion / tightening time histories, stability under gravity; a MechAssemblyRun per '
     'step by input hash (re-run does not recompute; identical steps reuse); the motion script written.'),
    ('mech-assembly-motion-script', 'mech.custom.assembly_motion:motion_script',
     {'assembly': 'MechAssembly name', 'out_dir': 'output folder', 'down_json': 'JSON gravity direction',
      'prove': "'yes' (default) proves the steps first; 'no' writes the path-unverified script"},
     'The assembly-motion/1 script (bodies, sub-assemblies, steps with motions, proofs, physics, simulated time '
     'histories, final checks) beside its meshes; returns its path and a summary.'),
    ('mech-fastener-variants', 'mech.custom.fastener_variants:fastener_variants',
     {'assembly': 'MechAssembly name', 'slot_depths': 'design-change slot depths to try, mm (space separated)',
      'make': "'yes' makes each passing candidate's T-nut through mech-part-from-source"},
     'Equivalent fastener specifications for captive-nut joints that fail a fit check (thread engagement): every held '
     'nut row (single and two stacked) and screw length at the same stations, the T-nut pocket decided by the existing '
     'generator (flat_slot.nut_design), the thread size bounded below by the tool x material junction limit '
     'min_thread_d_mm; passing candidates made with an equivalent_of link; design changes tried and reported.'),
    ('mech-fastener-generate', 'mech.custom.fastener_generator:fastener_generate',
     {'kind': "'nut' or 'screw'", 'template': 'the held catalogue part to copy (thread, pitch, head form, features)',
      'height': 'nut height m, mm', 'across_flats': 'nut across-flats s, mm', 'length': 'screw length L, mm'},
     'A non-catalogue nut or screw generated from a held template: same thread and pitch (a pitch not held is a data '
     'gap), the generated dimension changed, marked generated / provisional with equivalent_of, fastener_spec, '
     'how_obtained (custom-made, or cut from the next longer held screw) and the thread math (fastening.py).'),
    ('mech-step-geometry', 'mech.custom.assembly_proof:step_geometry', _S,
     'One step on the B-rep: final-pose common() volume against every part there (thread engagement compared with '
     'its formula), planar contacts and their area, the exact swept volume of the insertion path and the '
     'alternatives tried.'),
    ('mech-step-mobility', 'mech.custom.assembly_proof:step_mobility', _S,
     'dof_solver on the partial assembly after the step (a read-only view of the rows).'),
    ('mech-step-fit', 'mech.custom.assembly_proof:step_fit', _S,
     'fit_checks (fastened joints, feature pairing) on the joints the step makes.'),
    ('mech-step-insertion-run', 'mech.custom.assembly_proof:step_insertion_run',
     dict(_S, path_json='the proven path (from mech-step-geometry)', contacts_json='the contacts (from mech-step-geometry)'),
     'The 1-DOF ghost-driven insertion along the proven path (motion_engine.ghost_drive): friction from the resting '
     'normal (contact_forces.sliding_insertion), seating on a compliant stop (k = E A / L), the required push force vs '
     'time as a MechMotionRun with MechMotionSimState rows.'),
    ('mech-step-tightening-run', 'mech.custom.assembly_proof:step_tightening_run', _S,
     'mech-joint-fastening on the step\'s joint, then fastening.tightening_run at a prescribed driver speed: angle, '
     'torque and clamp vs time as a MechMotionRun with rows.'),
    ('mech-step-stability', 'mech.custom.assembly_proof:step_stability',
     dict(_S, contacts_json='the contacts (from mech-step-geometry)'),
     'Support polygon of the partial assembly (its real bottom faces on the ground) against the combined B-rep '
     'centre of mass; whether the newly placed part stays put before it is fastened.'),
    ('mech-step-compose', 'mech.custom.assembly_proof:compose_step',
     dict(_S, geometry='', mobility='', fit='', insertion='', fastening='', stability=''),
     'The step\'s checks, physics, simulated block and structured gaps from the woven results (pure).'),
    ('mech-step-record', 'mech.custom.assembly_proof:step_record',
     dict(_S, inputs_sha='the step input hash', checks_json='', physics_json='', simulated_json='', path_json='',
          gaps_json='', runs_json='', solution=''),
     'The MechAssemblyRun proof record of the step, keyed by its input hash (no recompute on unchanged inputs).'),
)

SEED_ASSEMBLY_STEPS_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='asi-2',
    notes='Dustin 2026-11-29: the assembly engine paired with animations and real physics; simulation validation '
          'replaces the physical build (ASSEMBLY_STEP_PROOF_R1).')
    for n, ref, p, d in _OPS]
_DRIVERS = ('mech-voron-build', 'mech-assembly-steps', 'mech-assembly-geometry', 'mech-assembly-step-proof', 'mech-assembly-motion-script',
            'mech-fastener-variants', 'mech-fastener-generate')
SEED_ASSEMBLY_STEPS_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS if n in _DRIVERS]


# ---- the step-kind solutions (the weave) ----------------------------------------------------------------------------

def _call(name, analysis, params, var, nxt):
    return gb.node(name, 'AnalysisCall', {'analysis': analysis, 'params': params, 'resultVariable': var},
                   outs=[[nxt]])


def _base():
    return {'assembly': gb.var_src('assembly'), 'step': gb.var_src('step')}


def _step_graph(name, chain):
    """chain: [(state, analysis, extra params, result var)] then compose + record; returns the record result."""
    states = [gb.node('Start', 'DirectInvocation', {}, outs=[[chain[0][0] if chain else 'Compose']])]
    for i, (sname, analysis, extra, var) in enumerate(chain):
        nxt = chain[i + 1][0] if i + 1 < len(chain) else 'Compose'
        states.append(_call(sname, analysis, dict(_base(), **extra), var, nxt))
    comp = dict(_base(), **{k: gb.var_src(v) for k, v in (
        ('geometry', 'r_geometry'), ('mobility', 'r_mobility'), ('fit', 'r_fit'), ('insertion', 'r_insertion'),
        ('fastening', 'r_fastening'), ('stability', 'r_stability'))})
    states.append(_call('Compose', 'mech-step-compose', comp, 'r_composed', 'Record'))
    rec = dict(_base(), inputs_sha=gb.var_src('inputs_sha'), checks_json=gb.var_src('step_checks'),
               physics_json=gb.var_src('step_physics'), simulated_json=gb.var_src('step_simulated'),
               path_json=gb.var_src('path'), gaps_json=gb.var_src('step_gaps'), runs_json=gb.var_src('step_runs'),
               solution=gb.lit_src(name))
    states.append(_call('Record', 'mech-step-record', rec, 'r_recorded', 'Return'))
    states.append(gb.ret('Return', 'r_recorded'))
    return gb.solution(name, *states)


_GEO = ('Geometry', 'mech-step-geometry', {}, 'r_geometry')
_MOB = ('Mobility', 'mech-step-mobility', {}, 'r_mobility')
_FIT = ('Fit', 'mech-step-fit', {}, 'r_fit')
_INS = ('Insertion', 'mech-step-insertion-run', {'path_json': gb.var_src('path'), 'contacts_json': gb.var_src('contacts')},
        'r_insertion')
_TIG = ('Tightening', 'mech-step-tightening-run', {}, 'r_fastening')
_STA = ('Stability', 'mech-step-stability', {'contacts_json': gb.var_src('contacts')}, 'r_stability')

STEP_SOLUTION_GRAPHS = {
    'mech-run-step-base': _step_graph('mech-run-step-base', [_STA]),
    'mech-run-step-slide': _step_graph('mech-run-step-slide', [_GEO, _MOB, _FIT, _INS, _STA]),
    'mech-run-step-subassembly': _step_graph('mech-run-step-subassembly', [_GEO, _MOB, _INS, _STA]),
    'mech-run-step-fasten': _step_graph('mech-run-step-fasten', [_GEO, _MOB, _FIT, _TIG, _STA]),
}
_STEP_WORDS = {
    'mech-run-step-base': 'Base step: stability of the base as it sits.',
    'mech-run-step-slide': 'Slide one part in: B-rep fit and swept path, mobility, fit numbers, ghost-driven insertion '
                           'with friction and a compliant seating stop, stability, the proof record.',
    'mech-run-step-subassembly': 'Move a finished sub-assembly in as one rigid body: B-rep fit and swept path, '
                                 'mobility, lift and set-down run, stability, the proof record.',
    'mech-run-step-fasten': 'Fit the screws of one join: B-rep fit and swept path per screw, mobility, fit numbers, '
                            'mech-joint-fastening and the tightening run, stability, the proof record.',
}
SEED_STEP_KIND_SOLUTIONS = [
    {'name': n, 'function_name': n.replace('-', '_'), 'target_runtime': 'python_backend', 'definition': json.dumps(g),
     'contract_json': json.dumps({'description': _STEP_WORDS[n],
                                  'inputs': [{'name': 'assembly', 'required': True, 'description': 'MechAssembly name'},
                                             {'name': 'step', 'required': True, 'description': 'step id'},
                                             {'name': 'inputs_sha', 'required': True,
                                              'description': 'the step input hash (the proof record key)'}],
                                  'returns': [{'name': 'recorded', 'description': 'record, level, grade, checks, '
                                                                                 'physics, simulated, gaps, path'}],
                                  'executionRights': 'invoker'}),
     'category': ''}
    for n, g in STEP_SOLUTION_GRAPHS.items()]


#: The human side of a hand-built step (Dustin 2026-11-29: human-side inputs that are not material properties belong
#: to capability / limit rows, under the same credibility rule). No cited ergonomic source is held, so the two rates
#: the time histories need are STATED KNOBS (basis 'knob', no source: capability_coverage grades them provisional),
#: and the push and lift limits are NOT seeded (named gaps: no number without a source).
SEED_HAND_CAPABILITY = [dict(
    name='hand-assembly', label='Assembly by hand (a person with a hex key, no torque tool)', operation_kind='join',
    process='hand-assembly', tool_ref='', is_prior=True, provenance_id='asi-2',
    notes='asi-2 / cft-7: the hand-assembly capability the step proofs read. G14 (2026-12-20): the push limits are '
          'cited from MIL-STD-1472H Figure 23 for anyone (the weakest value, two-thirds for the female population); '
          'the lifting limit is still absent (a named gap). An automated capability carries its own limit rows under '
          'the same keys, so the same step checks and jigs apply to it.',
    _converge=('notes',))]

#: G14 (JIG_STRATEGIES_R1; Dustin 2026-12-20: "Anyone can assemble is the ideal assumption"). MIL-STD-1472H,
#: Department of Defense Design Criteria Standard: Human Engineering, 15 September 2020, Distribution A (public
#: release), Figure 23 "Arm, hand, and thumb-finger strength (5th percentile male data)", page 104, arm strength in
#: newtons by shoulder flexion/extension, left and right hand. Read from the text layer of the file saved
#: 2026-12-20 (~/mech-app/incoming/ergonomics/MIL-STD-1472H.pdf, sha1 10f27aa5386fda78c51540fe4363597d59225631).
MIL_1472H = ('MIL-STD-1472H (15 Sep 2020, Distribution A), Figure 23 "Arm, hand, and thumb-finger strength (5th '
             'percentile male data)", p. 104, and 5.1.4.3.3; file sha1 10f27aa5386fda78c51540fe4363597d59225631')
#: {column: {shoulder angle: (left N, right N)}}, the three columns a push along an assembly path uses.
FIG23_ARM_N = {
    'push': {'90 flexion': (187, 222), '60 flexion': (133, 187), '30 flexion': (116, 160), '0 neutral': (98, 160),
             '30 extension': (98, 151)},
    'up': {'90 flexion': (40, 62), '60 flexion': (67, 80), '30 flexion': (76, 107), '0 neutral': (76, 89),
           '30 extension': (67, 89)},
    'down': {'90 flexion': (58, 76), '60 flexion': (80, 89), '30 flexion': (93, 116), '0 neutral': (93, 116),
             '30 extension': (80, 89)},
}
#: 5.1.4.3.3: "the maximum force requirements shall not exceed those specified on figure 23, and shall be corrected,
#: where applicable, for females. Two thirds of each value shown is considered to be a reasonable adjustment."
FEMALE_FACTOR = 2.0 / 3.0
PUSH_KEYS = {'push': 'push_force_n', 'down': 'push_down_force_n', 'up': 'push_up_force_n'}
PUSH_WHERE = {'push': 'a push along a path within 45 degrees of horizontal (the person faces the work)',
              'down': 'a push along a path within 45 degrees of straight down',
              'up': 'a push along a path within 45 degrees of straight up'}


def _weakest(col):
    return min(min(v) for v in FIG23_ARM_N[col].values())


SEED_HAND_LIMITS = [
    dict(name='hand-assembly:force-torque:%s' % PUSH_KEYS[c], capability_ref='hand-assembly', group='force-torque',
         key=PUSH_KEYS[c], kind='value', value=round(_weakest(c) * FEMALE_FACTOR, 4), unit='N', basis='cited',
         source=MIL_1472H, is_prior=False, provenance_id='g14',
         notes='%s: the weakest Figure 23 "%s" value over every shoulder angle and both hands, %d N, times two-thirds '
               '(5.1.4.3.3, the female population) = %.4g N, so anyone can do the step.' % (
                   PUSH_WHERE[c], c.capitalize(), _weakest(c), _weakest(c) * FEMALE_FACTOR))
    for c in ('push', 'down', 'up')] + [

    dict(name='hand-assembly:rate:hand_speed_mm_s', capability_ref='hand-assembly', group='rate',
         key='hand_speed_mm_s', kind='value', value=100.0, unit='mm/s', basis='knob', source='', is_prior=True,
         provenance_id='asi-2', notes='stated knob: a steady hand insertion speed for the prescribed (ghost) motion; '
                                      'no cited source; provisional'),
    dict(name='hand-assembly:rate:driver_speed_rev_s', capability_ref='hand-assembly', group='rate',
         key='driver_speed_rev_s', kind='value', value=1.0, unit='rev/s', basis='knob', source='', is_prior=True,
         provenance_id='asi-2', notes='stated knob: hex key turning speed for the tightening time history; no cited '
                                      'source; provisional'),
]


#: Tool x material junction limits (2026-11-30, Dustin: the minimum feasible thread is "a manufacturing tool and
#: material junction based property"). The FDM process CLASS as a capability row (no tool: a specific printer's row
#: overrides it per material), and its PLA minimum thread: the owner's stated estimate, a knob, provisional.
SEED_PROCESS_CAPABILITY = [dict(
    name='process:fdm-print', label='FDM printing (process class; any printer without its own row)',
    operation_kind='shape', process='fdm-print', tool_ref='', is_prior=True, provenance_id='asi-8',
    notes='A process class row: junction limits (tool x material) a specific printer does not hold fall back here.'),
    # arc mfl / mrg-2 (2026-12-13, D-mfl-12): the printed levels a motor card is banded by
    dict(name='process:resin-print', label='UV resin printing (process class; any resin printer without its own row)',
         operation_kind='shape', process='resin-print', tool_ref='', is_prior=True, provenance_id='mrg-2',
         notes='Level P1 resin (D-mfl-12). A specific printer\'s measured row overrides it.'),
    dict(name='process:fdm-print-bladed', label='FDM print refined by a warm doctor blade (level P2, D-mfl-10)',
         operation_kind='shape', process='fdm-print-bladed', tool_ref='', is_prior=True, provenance_id='mrg-2',
         notes='Level P2: print near-net, warm, blade (arc mfl). Its limits stay undetermined until the coupon '
               'test measures them.')]
_ABBASI_2025 = ('Abbasi, Vaz, Silva, Martins, "Head-to-Head Evaluation of FDM and SLA in Additive Manufacturing", '
                'Applied Sciences 15(4) 2245 (2025), doi:10.3390/app15042245, MDPI open access (CC BY 4.0 per the '
                'journal; licence line not seen verbatim), sec. 4.3 + Table 3')
SEED_LEVEL_LIMITS = [
    dict(name='process:fdm-print:tolerance:dimensional_tol_mm', capability_ref='process:fdm-print',
         group='tolerance', key='dimensional_tol_mm', kind='range', low=0.15, high=0.20, unit='mm',
         basis='cited', source=_ABBASI_2025, is_prior=True, provenance_id='mrg-2',
         notes='measured on 50 mm cubes, Ultimaker S3, PLA and ABS (mean deviation +0.14..+0.20 mm, n = 5); a '
               'general FDM value, not our printer: a printer row measured by the coupon test overrides it'),
    dict(name='process:resin-print:tolerance:dimensional_tol_mm', capability_ref='process:resin-print',
         group='tolerance', key='dimensional_tol_mm', kind='value', value=0.05, unit='mm',
         basis='cited', source=_ABBASI_2025, is_prior=True, provenance_id='mrg-2',
         notes='measured on 50 mm cubes on a Formlabs Form 3 (laser SLA, general-purpose resin); MSLA (LCD) printers '
               'may differ: an MSLA row measured by the coupon test overrides it'),
    dict(name='process:fdm-print-bladed:tolerance:dimensional_tol_mm', capability_ref='process:fdm-print-bladed',
         group='tolerance', key='dimensional_tol_mm', kind='value', value=0.0, unit='mm',
         basis='undetermined', source='', is_prior=True, provenance_id='mrg-2',
         notes='unknown until measured (D-mfl-2): the P2 coupon (pitch over 10 grooves, depth, layer thickness).'),
]
SEED_JUNCTION_LIMITS = [
    dict(name='process:fdm-print:tolerance:min_thread_d_mm@pla', capability_ref='process:fdm-print', group='tolerance',
         key='min_thread_d_mm', kind='value', value=5.0, unit='mm', material_scope='pla', condition_scope='',
         basis='knob', source="owner's stated estimate, Dustin 2026-11-30: \"I think 5mm is the minimum feasible for "
                               "PLA\"", is_prior=True, provenance_id='asi-8',
         notes='minimum feasible nominal thread diameter for a screw joint in FDM-printed PLA (the parts the screw '
               'passes and the nut bears in); provisional: an estimate, no measured or cited source'),
]


def assembly_steps_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
    from mech.mech_route_basis import MechAssemblyRun
    return [('AnalysisDefinition', AnalysisDefinition, SEED_ASSEMBLY_STEPS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ASSEMBLY_STEPS_SOLUTIONS + SEED_STEP_KIND_SOLUTIONS),
            ('ManufacturingCapability', ManufacturingCapability, SEED_HAND_CAPABILITY + SEED_PROCESS_CAPABILITY),
            ('ManufacturingLimit', ManufacturingLimit, SEED_HAND_LIMITS + SEED_JUNCTION_LIMITS + SEED_LEVEL_LIMITS),
            ('MechAssemblyRun', MechAssemblyRun, [])]
