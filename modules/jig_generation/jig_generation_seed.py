"""
@module jig_generation.jig_generation_seed

Seed rows of the jig_generation module (arc jgn, jgn-1). Design: suite AI-Notes/plans/MODULAR_SHEET_JOINING_SURVEY.md
§4b. Rulings: D-plw-12 (hand + machine route per jig), D-plw-14 (own jigs on the existing math-defined generators),
D-msj-6 (module split), D-msj-7 (open seam / clinch tooling), D-msr-4 (thread-making tooling).

Migration (keep-old-code rule), step 1 of 4: the existing strategies and knob dicts of mech.custom.assembly_jigs are
seeded FROM the code (REGISTRY + JIG / FENCE / PIN / SADDLE / PEG), so the rows equal the code by construction; the
selftest proves the design hashes made from the rows equal the code's. assembly_jigs.py is not changed yet. Next steps:
(2) assembly_jigs reads the rows with its in-code values as fallback, (3) prove identical hashes on the shelf
assembly video build, (4) only then move the code here.
"""
import json

from polariNoCode import graph_builder as gb

from jig_generation.objects.jig._shared import PROV

CHECKED = '2026-12-10'


def _j(x):
    return json.dumps(x)


SEED_JIG_FAMILIES = [
    dict(name='jig-family:' + n, display_name=d, stage=st, purpose=p, default_material=m, consumer_module=cm,
         is_prior=True, provenance_id=PROV, notes='')
    for n, d, st, p, m, cm in (
        ('nut-load', 'Load slide-in nuts', 'load', 'locate slide-in T-nuts at their stations before the member goes '
         'in (nut jig rule, 2026-11-29)', 'pla', 'mech'),
        ('nut-fasten', 'Hold nuts while fastening', 'fasten', 'hold each nut on its screw axis until its screw '
         'engages', 'pla', 'mech'),
        ('fold', 'Fold a sheet line', 'fold', 'clamp the fixed side and turn the flange about the fold line to its '
         'angle, by hand or by machine (D-plw-12)', 'birch_plywood', 'material_origami'),
        ('seam-close', 'Close a seam', 'join', 'form and close Pittsburgh / grooved seams (D-msj-7)', '', 'material_origami'),
        ('clinch', 'Clinch', 'join', 'press a round clinch with punch and die (D-msj-7)', '', 'material_origami'),
        ('tab-locate', 'Locate tabs', 'join', 'hold tab-and-slot units in register while they are locked', '',
         'material_origami'),
        ('merge-compression', 'Press a merge stack', 'merge', 'press self-registered sheets while they bond '
         '(D-plw-14: the tabs locate, the jig only presses)', '', 'material_origami'),
        ('unit-placement', 'Place a unit', 'place', 'register a folded unit on its neighbour or a grid datum (D-msj-4)',
         '', 'material_origami'),
        ('thread-making', 'Make or fit a thread', 'thread', 'thread cutting, whirling and own-nut assembly (D-msr-4)',
         '', 'mech_screw'),
        ('work-support', 'Work supports', 'support', 'benches, sawhorses and stands that hold jigs and parts during '
         'assembly and folding; every jig declares how it mounts to one (Dustin 2026-12-10)', '', 'jig_generation'))]


# ---- step 1: the existing strategies, seeded from the code ---------------------------------------------------------
def _registry_rows():
    from mech.custom import assembly_jigs as aj
    built = {'jig_bodies': 'mech.custom.assembly_jigs:jig_bodies', 'pin_bodies': 'mech.custom.assembly_jigs:pin_bodies'}
    knob = {'beam-jig-go-no-go': 'knobs:JIG@' + aj.VERSION, 'through-hole-pin': 'knobs:PIN@' + aj.VERSION,
            'beam-saddle-pin-plate': 'knobs:SADDLE@' + aj.VERSION, 'snap-fit-clamp': 'knobs:SADDLE@' + aj.VERSION}
    rows = []
    for i, r in enumerate(aj.REGISTRY):
        gen = r.get('generator') or ''
        status = ('no-jig' if r['id'] == 'friction' else 'built' if gen in built else 'designed' if gen else 'not-built')
        rows.append(dict(
            name='jig:' + r['id'], strategy_id=r['id'],
            family_ref='jig-family:nut-load' if r['stage'] == 'load' else 'jig-family:nut-fasten', order=i,
            stage=r['stage'], what=r['what'], datums=r['datums'], applies=r['applies'], proof_json=_j(r['proof']),
            physics_json=_j(r['physics']), generator=built.get(gen, gen), build_status=status,
            default_enabled=not r['id'] == 'snap-fit-clamp' or bool(aj.JIG_CLAMPS),
            flex_contract_json=_j(r.get('flex_contract', {})), knob_set_ref=knob.get(r['id'], ''),
            hand_route='by hand on the bench (the assembly steps)' if status != 'not-built' else '',
            machine_route='', basis='own design (mech assembly jigs, 2026-11-29 nut jig rule)',
            registry_json=_j(r), is_prior=True, provenance_id=PROV,
            notes='seeded from mech.custom.assembly_jigs.REGISTRY (%s)' % aj.VERSION))
    return rows


def _knob_rows():
    from mech.custom import assembly_jigs as aj
    return [dict(name='knobs:%s@%s' % (n, aj.VERSION), set_name=n, version=aj.VERSION, knobs_json=_j(getattr(aj, n)),
                 basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True, provenance_id=PROV,
                 notes='seeded from mech.custom.assembly_jigs.%s' % n)
            for n in ('JIG', 'FENCE', 'PIN', 'SADDLE', 'PEG')]


#: the fold-clamp-leaf knobs (own design, D-plw-14). Every value is a stated knob; the jig's own stiffness is NOT
#: checked yet (a named gap), so the material is a knob too.
#: jgn-fold-2 (Dustin 2026-12-10: "the jig should be built in a way to be able to be clamped to a table or to a
#: stand"): the base plate runs past the leaf at both ends as clamp lands (outside the leaf's swing), each with a bolt
#: hole for a stand. mount_lands = clamps per end x 2 ends.
FOLD_LEAF = dict(base_t_mm=12.0, base_w_mm=80.0, clamp_w_mm=40.0, clamp_h_mm=12.0, nose_r_min_mm=0.5, leaf_t_mm=12.0,
                 leaf_w_mm=60.0, end_margin_mm=15.0, lever_w_mm=30.0, flange_clear_mm=5.0, material='birch_plywood',
                 hinge='two bolts on the fold axis through end cheeks (bought)',
                 land_len_mm=60.0, clamps_per_end=1, bolt_hole_d_mm=8.5)
FOLD_LEAF_VERSION = 'jgn-fold-2'
SEED_OWN_KNOB_SETS = [
    dict(name='knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION, set_name='FOLD-LEAF', version=FOLD_LEAF_VERSION,
         knobs_json=_j(FOLD_LEAF), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='own design, D-plw-14')]


def _planned(sid, family, order, stage, what, datums, applies, hand, machine, basis, generator='', status='not-built',
             knob='', physics=None, proof=None):
    return dict(name='jig:' + sid, strategy_id=sid, family_ref='jig-family:' + family, order=order, stage=stage,
                what=what, datums=datums, applies=applies, proof_json=_j(proof or []), physics_json=_j(physics or {}),
                generator=generator, build_status=status, default_enabled=True, flex_contract_json='{}',
                knob_set_ref=knob, hand_route=hand, machine_route=machine, basis=basis, registry_json='{}',
                is_prior=True, provenance_id=PROV, notes='')


SEED_PLANNED_STRATEGIES = [
    _planned('fold-clamp-leaf', 'fold', 0, 'fold',
             'a base plate and clamp bar hold the fixed side flat; a hinged leaf on the fold axis turns the flange; the '
             'clamp bar nose sets the inside radius; the base runs past the leaf as clamp lands with bolt holes, so it '
             'clamps to a bench edge or bolts to a stand', 'the fold line (clamp bar nose) + the sheet edge against an end '
             'stop', 'a straight fold line whose flange fits the leaf',
             'a lever on the leaf, length from the fold line row; force = fold torque / lever (<= 200 N, D-plw-12)',
             'a motor on the hinge axis supplying the fold torque through a reducer (drive not designed; torque given)',
             'own design (D-plw-14); folding-leaf brakes are long-standing practice',
             generator='jig_generation.custom.fold_jig:fold_clamp_leaf', status='designed',
             knob='knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION,
             physics=dict(dof='fixed side by clamp friction + end stop; flange by the leaf',
                          torque='fold torque from the origami plastic-hinge rows',
                          not_covered='jig stiffness / leaf deflection; springback (overbend is a fold-line field)'),
             proof=['clamp holds the fixed side (no slip): not checked', 'leaf turns to the target angle + overbend',
                    'hand force <= 200 N (origami fold check)', 'withdrawal: the folded part lifts out']),
    _planned('seam-roll-pass-set', 'seam-close', 0, 'join', 'a hand-cranked roll pass set forming the Pittsburgh '
             'pocket / grooved-seam hooks (D-msj-7)', 'the sheet edge against a guide', 'Pittsburgh or grooved seam',
             'hand crank', 'motor on the crank', 'own design on US2436383 (expired) / US Navy manual (public domain)'),
    _planned('clinch-screw-cframe', 'clinch', 0, 'join', 'a screw-driven C-frame pressing a round-clinch punch into '
             'its die (D-msj-7)', 'the punch axis on the clinch point', 'round clinch in an allowed material / temper',
             'hand screw (force from the joining-force range)', 'motor on the screw',
             'own design on US4459735 (expired)'),
    _planned('tab-locator', 'tab-locate', 0, 'join', 'holds tab-and-slot units in register while tabs are locked',
             'the slots', 'tab-and-slot or twist-tab joints', 'hand placement', 'pick-and-place (not designed)',
             'own design (tab-and-slot rules are prior art)'),
    _planned('merge-compression', 'merge-compression', 0, 'merge', 'presses a self-registered sheet stack while it '
             'bonds; it presses only, the tabs locate (D-plw-14)', 'the stack faces', 'a merge post-process',
             'hand screws / weights', 'screw press', 'own design (D-plw-14)'),
    _planned('unit-placement-datum', 'unit-placement', 0, 'place', 'registers a folded unit on its neighbour or a '
             'grid datum (D-msj-4)', 'grid datum / neighbour ports', 'joined folded units', 'hand placement',
             'gantry placement', 'own design'),
    _planned('anti-backlash-nut-preload', 'thread-making', 0, 'thread', 'assembly fixture that compresses the spring '
             'and aligns the two halves of the own spring split nut (D-msr-4)', 'the screw axis',
             'nut:own-anti-backlash-tr8', 'hand press on the fixture', 'not designed',
             'own design on US4131031 (expired)'),
    _planned('ball-nut-loading-arbor', 'thread-making', 1, 'thread', 'an arbor that holds the balls in the own ball '
             'nut while it is moved onto the screw (D-msr-4)', 'the nut bore', 'nut:own-ball-nut-sfu1610',
             'by hand', 'not designed', 'own design; return / preload from US3580098 / US2978920 (expired)'),
    _planned('els-single-point-threading', 'thread-making', 2, 'thread', 'single-point thread cutting on a lathe '
             'driven by an open electronic leadscrew (D-msr-4)', 'lathe centres', 'a screw thread on a lathe',
             'change gears and the 1914 method (Jones, public domain)', 'Clough42 / NanoELS electronic leadscrew (MIT)',
             'Jones 1914 (public domain); Clough42 / NanoELS (MIT)'),
    _planned('whirling-ring', 'thread-making', 3, 'thread', 'a lathe-mounted eccentric whirling ring with staged '
             'cutters for long lead screws (D-msr-4)', 'lathe spindle axis', 'long external threads',
             'hand-fed carriage (slow)', 'ELS-synchronised carriage', 'own design on US4278374 / US3209652 (expired)'),
]

# ---- workholding: supports and mount interfaces (grouped with the jigs, Dustin 2026-12-10) ------------------------
SEED_MOUNT_INTERFACES = [
    dict(name='mount:clamp-edge', display_name='Clamp on a land at the support edge', kind='clamp-edge',
         params_json=_j({'note': 'jig carries flat lands clear of its moving parts; one C- / F-clamp per land'}),
         clamp_rating_N=0.0, clamp_rating_source='', basis='common workshop practice', is_prior=True,
         provenance_id=PROV, notes='clamp force rating: only from the clamp\'s own data (part-scoped), else unknown'),
    dict(name='mount:bolt-pattern', display_name='Bolts through the jig lands into a stand', kind='bolt-pattern',
         params_json=_j({'note': 'one hole per land; hole diameter is a FOLD-LEAF knob'}), clamp_rating_N=0.0,
         clamp_rating_source='', basis='common workshop practice', is_prior=True, provenance_id=PROV,
         notes='bolt preload / strength: mech fastening checks (custom/fastening.py) once a bolt is chosen'),
    dict(name='mount:dog-holes', display_name='Bench dog holes', kind='dog-holes', params_json=_j({}),
         clamp_rating_N=0.0, clamp_rating_source='', basis='', is_prior=True, provenance_id=PROV,
         notes='no hole size / grid held (no cited open standard yet): not used by any jig'),
    dict(name='mount:t-track', display_name='T-track', kind='t-track', params_json=_j({}), clamp_rating_N=0.0,
         clamp_rating_source='', basis='', is_prior=True, provenance_id=PROV,
         notes='no profile held: not used by any jig'),
]
SEED_WORK_SUPPORTS = [
    dict(name='support:bench-edge', display_name='Any flat bench or table edge', kind='bench', top_height_mm=0.0,
         top_size_json=_j({}), mount_refs_json=_j(['mount:clamp-edge']), load_rating_N=0.0, load_rating_source='',
         design_status='any', basis='the minimal workshop (D-plw-12)', strategy_ref='', is_prior=True,
         provenance_id=PROV, notes='the user states the top size and edge overhang; height and rating unknown'),
    dict(name='support:sawhorse-pair', display_name='Sawhorse pair', kind='sawhorse', top_height_mm=0.0,
         top_size_json=_j({}), mount_refs_json=_j(['mount:clamp-edge', 'mount:bolt-pattern']), load_rating_N=0.0,
         load_rating_source='', design_status='not-designed', basis='own design (not generated yet)',
         strategy_ref='jig:support-sawhorse', is_prior=True, provenance_id=PROV, notes=''),
    dict(name='support:assembly-stand', display_name='Assembly stand (jig bolts on)', kind='assembly-stand',
         top_height_mm=0.0, top_size_json=_j({}), mount_refs_json=_j(['mount:bolt-pattern', 'mount:clamp-edge']),
         load_rating_N=0.0, load_rating_source='', design_status='not-designed', basis='own design (not generated yet)',
         strategy_ref='jig:support-assembly-stand', is_prior=True, provenance_id=PROV,
         notes='the same stand carries the machine variant (motor on the jig) as the hand variant'),
    dict(name='support:roller-stand', display_name='Roller stand (outfeed for long sheets)', kind='roller-stand',
         top_height_mm=0.0, top_size_json=_j({}), mount_refs_json=_j([]), load_rating_N=0.0, load_rating_source='',
         design_status='not-designed', basis='own design (not generated yet)', strategy_ref='jig:support-roller-stand',
         is_prior=True, provenance_id=PROV, notes='holds the free end of a long sheet level with the jig'),
]
SEED_SUPPORT_STRATEGIES = [
    _planned('support-sawhorse', 'work-support', 0, 'support', 'a pair of sawhorses with flat clamping edges and a '
             'bolt pattern matching the jig lands', 'the floor', 'jigs and long parts',
             'set up by a person', 'the same stand under a machine-driven jig', 'own design'),
    _planned('support-assembly-stand', 'work-support', 1, 'support', 'a stand the jig bolts to, at working height, '
             'stiff against the jig reaction', 'the floor', 'jigs needing a rigid mount (machine variants)',
             'set up by a person', 'carries the motor-driven variant', 'own design'),
    _planned('support-roller-stand', 'work-support', 2, 'support', 'a roller stand holding a long sheet level with '
             'the jig', 'the floor', 'sheets longer than the jig base', 'set up by a person',
             'outfeed for a machine-driven jig', 'own design'),
]


# ---- read-only analyses -------------------------------------------------------------------------------------------
_A = (
    ('jgn-coverage', 'coverage', {'family': 'JigFamily name (blank = all)'},
     'Every jig family with its strategies, build status and whether each has a hand AND a machine route '
     '(D-plw-12); missing routes are named gaps.'),
    ('jgn-fold-clamp-leaf', 'fold_clamp_leaf',
     {'fold_line': 'OrigamiFoldLine name (or give the values below)', 'support': 'JigWorkSupport name (default '
      'support:bench-edge)', 'mount': 'JigMountInterface name (default mount:clamp-edge)', 'material_key': 'alloy family',
      'temper': 'temper', 'thickness_mm': 't', 'fold_width_mm': 'b', 'inside_radius_mm': 'r', 'flange_mm': 'flange '
      'length on the leaf side', 'lever_m': 'hand lever length', 'line_pattern': 'OrigamiLinePattern'},
     'The fold-clamp-leaf jig for one fold: MathShape spec + design hash, its hand and machine variants with the '
     'force / torque each must supply, and its mounting: the clamp / bolt force that holds it to its support.'),
    ('jgn-knob-parity', 'knob_parity', {},
     'Migration step 1 proof: the seeded knob sets and strategies equal mech.custom.assembly_jigs, and design hashes '
     'made from the rows equal the code\'s.'),
)
SEED_JGN_ANALYSES = [dict(name=n, domain='jig_generation', callable_ref='jig_generation.custom.jig_checks:' + fn
                          if fn != 'fold_clamp_leaf' else 'jig_generation.custom.fold_jig:fold_clamp_leaf',
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc jgn') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('jgn-', 'jgn-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_JGN_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def tables():
    return {'JigFamily': SEED_JIG_FAMILIES,
            'JigStrategy': _registry_rows() + SEED_PLANNED_STRATEGIES + SEED_SUPPORT_STRATEGIES,
            'JigKnobSet': _knob_rows() + SEED_OWN_KNOB_SETS, 'JigWorkSupport': SEED_WORK_SUPPORTS,
            'JigMountInterface': SEED_MOUNT_INTERFACES}


def _pairs():
    import jig_generation.jig_generation_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in tables().items()]
            + [('AnalysisDefinition', AnalysisDefinition, SEED_JGN_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_JGN_SOLUTIONS)])


JIG_GENERATION_SEED_PAIRS = _pairs()
