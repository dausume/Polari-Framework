"""
@module composition.joining_seed

join-1 seeds: sources, processes, criteria and tool needs for steel arc welds, rotary friction and friction stir. Every
number is printed in its quote. NASA's inch limits are stored as the metric value it prints, except one misprint.

@consumers composition.composition_seed
"""
import json

from composition.joining_fatigue_seed import FATIGUE_CRITERIA, FATIGUE_FAILURE_MODES, FATIGUE_SOURCE
from composition.objects.joining._shared import MATERIAL_GROUPS as _G

PROV = 'join-1'
_BIS = 'Indian Standard on archive.org (Public.Resource.Org collection); read and cited, not redistributed'


def _j(x):
    return json.dumps(x)


def _r(**k):
    return dict(k, is_prior=True, provenance_id=PROV)


SEED_JOIN_SOURCES = [
    _r(name='src-is-15728', display_name='IS 15728:2006 friction welding', designation='IS 15728:2006',
       title='Welding - Friction welding of metallic materials', identical_with='ISO 15620:2000',
       publisher='Bureau of Indian Standards', scope_note='friction welding of metals in general',
       url='https://archive.org/details/gov.in.is.15728.2006', sha256='8f227f65b88c8141f083e5b3e35d95f867d2fa7797b4a5f462e04c5f1d06e153', fetched='2026-12-17',
       access_note=_BIS),
    _r(name='src-is-9595', display_name='IS 9595:1996 arc welding of steels', designation='IS 9595:1996',
       title='Metal arc welding of carbon and carbon manganese steels - Recommendations',
       publisher='Bureau of Indian Standards', scope_note='arc welding of C and C-Mn steels, general work',
       url='https://archive.org/details/gov.in.is.9595.1996', sha256='89d0587e6b77b675bc3a5de4de85deab8c696ddad88238c48dda7b41ca06e18e', fetched='2026-12-17',
       access_note=_BIS),
    _r(name='src-msfc-spec-3679', display_name='MSFC-SPEC-3679 Rev A (NASA)', designation='MSFC-SPEC-3679 Rev A',
       title='Process Specification - Welding Aerospace Hardware', publisher='NASA Marshall Space Flight Center',
       scope_note='aerospace hardware: stricter than general fabrication',
       url='https://standards.nasa.gov/sites/default/files/standards/MSFC/A/0/msfc-spec-3679.pdf',
       sha256='2a5f0c629a491dace098abd699d8bb4d766da110524b59be8b4fd42b93825b85', fetched='2026-12-17',
       access_note='"Approved for Public Release; Distribution is Unlimited"'),
    _r(name='src-waterloo-fsw', display_name='University of Waterloo FSW milling machine',
       designation='equipment page', title='Friction stir welder (Jafo Manual Milling machine)',
       publisher='University of Waterloo', scope_note='one laboratory machine, not a minimum',
       url='https://uwaterloo.ca/centre-advanced-materials-joining/equipment/production-equipment/'
           'friction-stir-welder-jafo-manual-milling-machine',
       fetched='2026-12-17', access_note='public web page (read through a search result)'),
    FATIGUE_SOURCE,
]

ARC = ['stick-weld', 'mig-mag-weld', 'tig-weld']
_GENERAL = 'general knowledge of the process; not a cited number'
SEED_JOIN_PROCESSES = [
    _r(name='stick-weld', display_name='Stick (manual metal arc)', family='arc-weld', retention_scheme='weld',
       melts='yes', adds_material='yes', state_basis=_GENERAL, source_refs_json=_j(['src-is-9595']),
       summary='An arc from a coated electrode melts the edges and adds filler.'),
    _r(name='mig-mag-weld', display_name='MIG / MAG (gas-shielded wire)', family='arc-weld', retention_scheme='weld',
       melts='yes', adds_material='yes', state_basis=_GENERAL, source_refs_json=_j(['src-is-9595']),
       summary='A fed wire is electrode and filler, under shielding gas.'),
    _r(name='tig-weld', display_name='TIG (tungsten arc)', family='arc-weld', retention_scheme='weld',
       melts='yes', adds_material='optional', state_basis=_GENERAL, source_refs_json=_j(['src-msfc-spec-3679']),
       summary='An arc from a tungsten electrode under inert gas; filler is added by hand or not at all.'),
    _r(name='rotary-friction-weld', display_name='Rotary friction weld', family='friction-weld',
       retention_scheme='friction-weld', melts='no', adds_material='no', state_basis='IS 15728 clauses 3 and 4',
       source_refs_json=_j(['src-is-15728']),
       summary='One part spins against the other under axial force, then a forge force completes the joint.'),
    _r(name='friction-stir-weld', display_name='Friction stir weld', family='friction-weld',
       retention_scheme='friction-weld', melts='no', adds_material='no', state_basis='IS 15728 Annex B.6',
       source_refs_json=_j(['src-is-15728', 'src-msfc-spec-3679']),
       summary='A hard tool that is not consumed spins and travels along the seam of two clamped parts (conventional: '
               'backed by an anvil).'),
    _r(name='friction-stir-weld-self-reacting', display_name='Friction stir weld, self-reacting',
       family='friction-weld', retention_scheme='friction-weld', melts='no', adds_material='no',
       state_basis='MSFC-SPEC-3679 Appendix I.2.2', source_refs_json=_j(['src-msfc-spec-3679']),
       summary='Friction stir welding in which the tool itself carries the load and no anvil is used.'),
]

_al = _G[0]
_dots = {  # IS 15728 Annex C, read from the page image at 170 dpi, row -> columns marked weldable
    _G[0]: [19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 7, 5, 4, 3, 2, 1, 0],
    _G[1]: [13, 12, 11, 10, 1], _G[2]: [15, 14, 13, 12, 11, 10, 2], _G[3]: [13, 12, 11, 10, 3],
    _G[4]: [19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 4], _G[5]: [10, 5], _G[6]: [6],
    _G[7]: [17, 13, 12, 11, 10, 8, 7], _G[8]: [17, 11, 10, 8], _G[9]: [17, 13, 12, 9],
    _G[10]: [18, 17, 16, 15, 14, 13, 12, 11, 10], _G[11]: [18, 17, 16, 15, 14, 13, 12, 11],
    _G[12]: [16, 15, 14, 13, 12], _G[13]: [18, 17, 16, 15, 14, 13], _G[14]: [16, 15, 14], _G[15]: [16, 15],
    _G[16]: [16], _G[17]: [17], _G[18]: [19, 18], _G[19]: [19]}
FRICTION_PAIRS = sorted(sorted((a, _G[i])) for a, cols in _dots.items() for i in cols)

_STEEL = ['steel, unalloyed', 'steel, low-alloyed']
_STEEL_NASA = _STEEL + ['steel, high-alloyed (ferritic)', 'steel, high-alloyed (austenitic)']
_T10 = 'MSFC-SPEC-3679 Rev A, Appendix B, Table X (preweld)'
_T11 = 'MSFC-SPEC-3679 Rev A, Appendix B, Table XI (postweld)'


def _c(name, display, src, clause, procs, quantity, terms, unit, quote, applies=None, stage='before-welding', note='',
       **k):
    return _r(name=name, display_name=display, source_ref=src, clause=clause, process_refs_json=_j(procs),
              check_kind='limit', quantity=quantity, sense='max', rule_json=_j({'terms': terms, 'combine': 'min'}),
              unit=unit, applies_json=_j(applies or {}), stage=stage, quote=quote, reading_note=note, **k)


def _t(low, high, low_open=False, high_open=False):
    return {'of': 't_thin_mm', 'low': low, 'high': high, 'low_open': low_open, 'high_open': high_open}


SEED_JOIN_CRITERIA = [
    _c('is9595-butt-mismatch-thin', 'Butt misalignment, up to 12 mm (IS 9595)', 'src-is-9595', '16 (alignment of butt joints)',
       ARC, 'mismatch_mm', [{'frac': 0.25, 'of': 't_thin_mm'}], 'mm',
       'shall not be out of alignment by more than 25 percent of the thickness of the thinner material for material up '
       'to and including 12 mm thick',
       {'joint_forms': ['butt'], 'material_groups': _STEEL, 't_mm': _t(0, 12)}),
    _c('is9595-butt-mismatch-thick', 'Butt misalignment, over 12 mm (IS 9595)', 'src-is-9595', '16 (alignment of butt joints)',
       ARC, 'mismatch_mm', [{'const': 3.0}], 'mm',
       'up to and including 12 mm thick, or by more than 3 mm for thicker material',
       {'joint_forms': ['butt'], 'material_groups': _STEEL, 't_mm': _t(12, None, low_open=True)}),
    _c('is9595-fillet-gap', 'Fillet weld gap (IS 9595)', 'src-is-9595', '17.1', ARC, 'gap_mm', [{'const': 1.5}], 'mm',
       'any gap increases the risk of cracking. In no case should the gap exceed 1.5 mm',
       {'joint_forms': ['fillet-t', 'lap', 'corner', 'cruciform'], 'material_groups': _STEEL}),
    _c('is9595-carbon-equivalent', 'Carbon equivalent (IS 9595)', 'src-is-9595', '5 (parent metal)', ARC,
       'carbon_equivalent', [{'const': 0.53}], '%',
       'refer to steels up to a maximum carbon equivalent of 0.53 when calculated using the following formula',
       {'material_groups': _STEEL}, stage='design',
       note='C + Mn/6 + (Cr+Mo+V)/5 + (Ni+Cu)/15. The formula is garbled in the text layer; IS 1024 4.1 prints the same '
            'limit. Above it the standard does not apply: not proof that the steel cannot be welded.'),
    _c('nasa-fusion-steel-mismatch', 'Arc weld mismatch, steel (NASA)', 'src-msfc-spec-3679', _T11, ARC, 'mismatch_mm',
       [{'const': 1.5}, {'frac': 0.2, 'of': 't_thin_mm'}], 'mm',
       '0.06 [1.5] or 20% of the thinnest member, whichever is less', {'material_groups': _STEEL_NASA,
                                                                     'joint_forms': ['butt']}, stage='after-welding'),
    _c('nasa-fusion-steel-peaking', 'Arc weld peaking, steel (NASA)', 'src-msfc-spec-3679', _T11, ARC, 'peaking_deg',
       [{'const': 5.0}], 'deg', '5 deg maximum unless at a weld intersection, then 2 deg for 6 [15.2] adjacent to '
       'intersection', {'material_groups': _STEEL_NASA, 'joint_forms': ['butt']}, stage='after-welding',
       note='the 2 deg rule at weld intersections is not applied here'),
    _c('nasa-fusion-al-mismatch-thin', 'Arc weld mismatch, aluminium up to 5.08 mm (NASA)', 'src-msfc-spec-3679', _T11,
       ['mig-mag-weld', 'tig-weld'], 'mismatch_mm', [{'const': 0.508}], 'mm',
       '0.02 [0.508] for thickness of 0.2 [5.08] or less',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(0, 5.08)}, stage='after-welding'),
    _c('nasa-fusion-al-mismatch-thick', 'Arc weld mismatch, aluminium over 5.08 mm (NASA)', 'src-msfc-spec-3679', _T11,
       ['mig-mag-weld', 'tig-weld'], 'mismatch_mm', [{'const': 1.016}, {'frac': 0.1, 'of': 't_thin_mm'}], 'mm',
       'For thickness greater than 0.2 [5.08], maximum 0.04 [10.16] or 10% of thinnest member, whichever is less',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(5.08, None, low_open=True)},
       stage='after-welding', note='misprint: 0.04 in is 1.016 mm, not the printed 10.16; the inch value is used'),
    _c('nasa-cfsw-mismatch', 'Friction stir mismatch (NASA)', 'src-msfc-spec-3679', _T10, ['friction-stir-weld'],
       'mismatch_mm', [{'const': 0.508}], 'mm', 'C-FSW 0.250< t <0.650 [6.36<t<16.5] | mismatch 0.020 [0.508]',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(6.36, 16.5, True, True)}),
    _c('nasa-cfsw-gap', 'Friction stir gap (NASA)', 'src-msfc-spec-3679', _T10, ['friction-stir-weld'], 'gap_mm',
       [{'const': 1.0}], 'mm', 'C-FSW 0.250< t <0.650 [6.36<t<16.5] | joint gap 0.040 [1]',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(6.36, 16.5, True, True)}),
    _c('nasa-cfsw-peaking', 'Friction stir peaking (NASA)', 'src-msfc-spec-3679', _T10, ['friction-stir-weld'],
       'peaking_deg', [{'const': 3.0}], 'deg', 'C-FSW 0.250< t <0.650 [6.36<t<16.5] | peaking, degrees 3',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(6.36, 16.5, True, True)}),
    _c('nasa-srfsw-mismatch', 'Self-reacting friction stir mismatch (NASA)', 'src-msfc-spec-3679', _T10,
       ['friction-stir-weld-self-reacting'], 'mismatch_mm', [{'const': 1.0}], 'mm',
       'SR-FSW 0.200< t <0.327 [5.0< t <8.3] | mismatch 0.040 [1]',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(5.0, 8.3, True, True)}),
    _c('nasa-srfsw-gap', 'Self-reacting friction stir gap (NASA)', 'src-msfc-spec-3679', _T10,
       ['friction-stir-weld-self-reacting'], 'gap_mm', [{'const': 0.76}], 'mm',
       'SR-FSW 0.200< t <0.327 [5.0< t <8.3] | joint gap 0.030 [0.76]',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(5.0, 8.3, True, True)}),
    _c('nasa-srfsw-peaking', 'Self-reacting friction stir peaking (NASA)', 'src-msfc-spec-3679', _T10,
       ['friction-stir-weld-self-reacting'], 'peaking_deg', [{'const': 2.0}], 'deg',
       'SR-FSW 0.200< t <0.327 [5.0< t <8.3] | peaking, degrees 2',
       {'material_groups': [_al], 'joint_forms': ['butt'], 't_mm': _t(5.0, 8.3, True, True)}),
    _r(name='is15728-material-pair', display_name='Material pair weldable by friction (IS 15728)',
       source_ref='src-is-15728', clause='Annex C (informative)', process_refs_json=_j(['rotary-friction-weld']),
       check_kind='pair-listed', quantity='material_pair', sense='', rule_json='{}', unit='', applies_json='{}',
       pairs_json=_j(FRICTION_PAIRS), stage='design',
       quote='[dot] weldable; [ ] little or no experience. NOTE: This schematic diagram gives no information regarding '
             'weld quality which is application dependant.',
       reading_note='read from the page image (the text layer loses the columns). A blank is unknown, not a failure. '
                    'Applied to rotary friction welding only.'),
] + FATIGUE_CRITERIA


def _tool(process, kind, need, src, quote, value=0.0, low=0.0, high=0.0, unit='', context='', by=()):
    return _r(name='%s:%s:%s' % (process, kind, need.split(',')[0].lower().replace(' ', '-')[:40]), process_ref=process,
              kind=kind, need=need, value=value, low=low, high=high, unit=unit, context=context,
              provided_by_json=_j(list(by)), source_ref=src, quote=quote)


SEED_JOIN_TOOLS = [
    _tool('rotary-friction-weld', 'machine', 'friction welding machine, with a rotating chuck and a fixed clamp',
          'src-is-15728', 'Chuck - for rotating component; Clamp - for fixed component; Force actuator (Figure 6)'),
    _tool('rotary-friction-weld', 'force', 'axial friction force and forge force', 'src-is-15728',
          'The required axial force is determined by the geometry and material of the components to be welded.',
          context='no number: depends on the part'),
    _tool('rotary-friction-weld', 'tooling', 'automatic cycle control', 'src-is-15728',
          'The machine should be equipped with an automatic control system'),
    _tool('rotary-friction-weld', 'record', 'friction pressure, forge pressure, burn-off length, total length loss and '
          'time', 'src-is-15728', 'At least monitoring of friction pressure, forge pressure, burn-off length, total '
          'length loss and time.'),
    _tool('rotary-friction-weld', 'inspection', 'destructive samples, because ultrasonics miss stuck bonds',
          'src-is-15728', 'it cannot detect imperfections which weaken the weld such as fine oxide films, stuck '
          '(kissing) bonds.'),
    _tool('friction-stir-weld', 'machine', 'milling machine, rigid', 'src-waterloo-fsw',
          'Friction stir welder (Jafo Manual Milling machine)', context='Al and Mg alloys, 1 to 12 mm'),
    _tool('friction-stir-weld', 'power', 'spindle power', 'src-waterloo-fsw', '7.5 HP spindle', value=5.59, unit='kW',
          context='7.5 hp x 0.7457; one laboratory machine, not a minimum'),
    _tool('friction-stir-weld', 'speed', 'spindle speed', 'src-waterloo-fsw', 'tool rotation speeds of 56-1800 RPM',
          low=56.0, high=1800.0, unit='rpm', context='one laboratory machine'),
    _tool('friction-stir-weld', 'tooling', 'anvil, under the seam', 'src-msfc-spec-3679',
          'Conventional-Friction Stir Welding (C-FSW): FSW in which the load is reacted by an anvil'),
    _tool('mig-mag-weld', 'machine', 'welding machine, wire feed', 'src-is-9595', '7.4 Gas-Shielded Processes',
          by=['ose:welder'], context='OSE\'s Welder page describes wire feed, spooler and transformer; it is in its '
                                     'research phase'),
]

def _fact(name, procs, aspect, level, statement, src, clause, quote, forms=(), mode='', notes=''):
    return dict(name='fact-' + name, process_refs_json=_j(list(procs)), aspect=aspect, level=level, statement=statement,
                failure_mode_ref=mode, applies_json=_j({'joint_forms': list(forms)} if forms else {}), source_ref=src,
                clause=clause, quote=quote, notes=notes, is_prior=True, provenance_id='join-4')


#: join-4: what the sources say about finding a hidden flaw and about putting a bad joint right. Nothing else is ranked on.
SEED_JOIN_FACTS = [
    _fact('arc-butt-proved-sound', ARC, 'flaw-detection', 'non-destructive',
          'A butt weld can be proved free of defects without destroying it.', 'src-is-1024', '5.4 a',
          'the weld proved free from defects by non-destructive examination', forms=['butt'],
          notes='Said of full penetration butt welds. Nothing here says the same of fillet welds: they stay unknown.'),
    _fact('rotary-friction-kissing-bond', ['rotary-friction-weld'], 'flaw-detection', 'destructive-only',
          'The flaw that weakens a friction weld cannot be found by ultrasonics; only cut or broken samples show it.',
          'src-is-15728', 'E.1.7', 'it cannot detect imperfections which weaken the weld such as fine oxide films, stuck '
          '(kissing) bonds.', mode='fm-weld-kissing-bond',
          notes='5.1 of the same standard: "Emphasis should be placed on the avoidance of imperfections rather than on '
                'developing methods to find them."'),
    _fact('arc-cut-out-and-reweld', ARC, 'repair', 'in-place',
          'A bad weld is cut out, welded again and inspected again.', 'src-is-9595', '32.2',
          'the defective portions shall be removed. They shall then be rewelded and reinspected in accordance with this '
          'standard.'),
    _fact('nasa-repair-weld', ['tig-weld', 'friction-stir-weld', 'friction-stir-weld-self-reacting'], 'repair', 'in-place',
          'A defect may be welded again, inside the first weld zone and by a qualified repair procedure.',
          'src-msfc-spec-3679', 'Repair Welding (p. 34)',
          'Additional welding operations shall be permitted to correct any unacceptable defect',
          notes='More than five tries at one place (two in heat sensitive material) goes to a review board.'),
]

SEED_JOIN_FAILURE_MODES = [
    _r(name='fm-weld-root-flaw', display_name='Weld root flaw from poor fit-up', domain='mechanical', locus='interface',
       summary='A gap or step at the joint leaves the root unfused or stressed unevenly; a crack starts there.',
       evidence_note='section or bend test of the root'),
    _r(name='fm-weld-hydrogen-crack', display_name='Hydrogen cracking beside the weld', domain='mechanical',
       locus='interface', summary='A hardenable steel cools too fast with hydrogen present and cracks, often hours later.',
       evidence_note='IS 9595 25.2: hold the test weld before examining it for cracking'),
    _r(name='fm-weld-kissing-bond', display_name='Kissing bond', domain='mechanical', locus='interface',
       summary='Faces pressed together without bonding: looks joined, carries little. The hidden flaw of friction welds.',
       evidence_note='destructive test; IS 15728 E.1.7: ultrasonics cannot detect it'),
] + FATIGUE_FAILURE_MODES
_A = (('join-evaluate', 'joining:join_evaluate',
       {'requirement': 'JoinRequirement name', 'write': 'yes / no: keep the runs as JoinEvaluation rows'},
       'Every join process for one joint, judged by every criterion that applies, per standard, with signed margins. A '
       'failing design is a completed run.'),
      ('join-catalogue', 'joining:join_catalogue', {'process': 'JoinProcess name (empty = all)'},
       'Join processes with their criteria, tool needs and sources.'),
      ('join-life-options', 'joining:join_life_options', {'requirement': 'JoinRequirement name'},
       'Every weld detail that fits one joint, longest life first, with what each demands of the welder. Fatigue only: '
       'it is not a verdict on the joint. Processes with no fatigue table are listed as unknown.'),
      ('join-rank', 'joining_rank:join_rank',
       {'requirement': 'JoinRequirement name',
        'costs': 'optional JSON: {process: {value, unit, source}}; used last, and only with a source'},
       'Every way to make one joint, best first: life, then whether a hidden flaw can be found, then repair, then tools '
       'an OSE machine provides, cost last. Says which of these decided each place, and what change would help most.'))


def analysis_rows():
    return [dict(name=n, domain='composition', callable_ref='composition.custom.' + fn, description=d,
                 params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc join')
            for n, fn, p, d in _A]


def solution_rows():
    """one runnable solution per analysis, the same one-node graph the other modules use"""
    from polariNoCode import graph_builder as gb
    out = []
    for n, _fn, params, d in _A:
        name = n.replace('join-', 'join-run-', 1)
        graph = gb.solution(
            name,
            gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
            gb.node('Call', 'AnalysisCall', {'analysis': n, 'params': {p: gb.var_src(p) for p in params},
                                             'resultVariable': 'result'}, outs=[['Return']]),
            gb.ret('Return', 'result'))
        out.append({'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
                    'definition': _j(graph), 'category': '', 'contract_json': _j({
                        'description': d, 'executionRights': 'invoker',
                        'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                        'returns': [{'name': 'result', 'description': 'the analysis dict'}]})})
    return out
