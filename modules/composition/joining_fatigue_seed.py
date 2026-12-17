"""
@module composition.joining_fatigue_seed

join-3 seeds: the seven fatigue classes of IS 1024:1999 with their stress tables, its weld details (clause 5.4), and the
two criteria that use them. The standard is written for metal-arc welds in steel bridges and dynamically loaded
structures; it says nothing about friction welds or aluminium, so neither gets a life from it.

@consumers composition.joining_seed, composition.composition_seed
"""
import json

from composition.custom import is1024_data as T

PROV, SRC = 'join-3', 'src-is-1024'
ARC = ['stick-weld', 'mig-mag-weld', 'tig-weld']
_TEE = ['fillet-t', 'lap', 'corner']
_L, _X, _E = 'longitudinal', 'transverse', ''


def _d(key, clause, text, forms, direction, needs, procs=ARC, at='member', also=()):
    return dict(key='is1024:' + key, clause=clause, text=text, joint_forms=forms, direction=direction,
                process_refs=list(procs), stress_at=at, also=['is1024:' + a for a in also], needs=list(needs))


_FULL, _NOUNDER = 'full penetration', 'no undercutting'
DETAILS = {
    'A': [_d('a', '5.4 a', 'continuous full penetration longitudinal or transverse butt welds with the reinforcement '
             'dressed flush with the plate surface and the weld proved free from defects by non-destructive examination',
             ['butt'], _E, [_FULL, 'ground or machined flush, along the stress', 'proved free of defects by '
                            'non-destructive examination', 'no exposed gas cut edges'])],
    'B': [_d('b1', '5.4 b 1', 'continuous longitudinal butt welds with full penetration made with either submerged or gas '
             'shielded metal arc automatic process but with no intermediate start-stop positions', ['butt'], _L,
             [_FULL, 'automatic welding', 'no start or stop within the weld'], ['mig-mag-weld']),
          _d('b2', '5.4 b 2', 'continuous longitudinal fillet weld made with either submerged or gas shielded metal arc '
             'automatic process but with no intermediate start-stop positions', _TEE, _L,
             ['automatic welding', 'continuous', 'no start or stop within the weld'], ['mig-mag-weld'])],
    'C': [_d('c', '5.4 c', 'continuous longitudinal butt welds ... with start-stop position within the length of the weld',
             ['butt'], _L, [_FULL, 'continuous'])],
    'D': [_d('d1', '5.4 d 1', 'full penetration transverse butt welds made in the shop by manual welding with electrodes '
             'other than deep penetration electrodes, provided that all runs are made in the down hand position and that '
             'there is no undercutting', ['butt'], _X,
             [_FULL, 'made in the shop, every run down hand', _NOUNDER, 'no backing strip left in place'],
             ['stick-weld']),
          _d('d2', '5.4 d 2', 'full penetration transverse butt welds ... having the weld reinforcement dressed flush and '
             'with no undercutting', ['butt'], _X, [_FULL, 'ground or machined flush', _NOUNDER]),
          _d('d3', '5.4 d 3', 'continuous longitudinal fillet welds with start-stop position within the length of the '
             'weld', _TEE, _L, ['continuous'])],
    'E': [_d('e1', '5.4 e 1', 'transverse butt welds, other than those mentioned in 5.4(d), or with transverse butt welds '
             'made on a backing strip', ['butt'], _X, []),
          _d('e2', '5.4 e 2', 'full penetration cruciform butt welds (see Fig. 1)', ['cruciform'], _X, [_FULL])],
    'F': [_d('f1', '5.4 f 1', 'T type full penetration butt welds (see Fig. 2)', ['fillet-t'], _X, [_FULL]),
          _d('f2', '5.4 f 2', 'intermittent longitudinal or transverse non-load carrying fillet or butt welds', _TEE, _E,
             ['the weld does not carry a major part of the load', 'not on or near the edge of the stressed plate']),
          _d('f3', '5.4 f 3', 'connected by transverse load carrying fillet welds, except as shown in Fig. 3', _TEE, _X,
             [], also=['throat']),
          _d('f4', '5.4 f 4', 'Members with stud connectors', ['stud'], _E, [])],
    'G': [_d('g1', '5.4 g 1', 'connected by longitudinal load carrying fillet welds (see Fig. 3A)', _TEE, _L, [],
             also=['throat']),
          _d('g2', '5.4 g 2', 'connected by load carrying cruciform fillet welds (see Fig. 3B)', ['cruciform'], _E, [],
             also=['throat']),
          _d('g3', '5.4 g 3', 'intermittent non-load carrying fillet or butt welded attachments on or adjacent to their '
             'edges (see Fig. 3C)', _TEE, _E, ['the weld does not carry a major part of the load']),
          _d('throat', '5.5', 'the stress on the total effective area of fillet welds does not exceed the relevant figures '
             'given in Table 7 for Class G welds', _TEE + ['cruciform'], _E, [], at='throat')],
}


def _class_row(letter):
    return dict(name='is1024-class-' + letter.lower(), display_name='IS 1024 class %s' % letter, source_ref=SRC,
                letter=letter, clause='Table %d (p. %d)' % ('ABCDEFG'.index(letter) + 1, T.PAGES[letter]),
                cycles_json=json.dumps(T.CYCLES), table_json=json.dumps(T.table(letter)),
                details_json=json.dumps(DETAILS[letter]),
                corrections_json=json.dumps([
                    dict(side=s, ratio=r, cycles=n, printed=was, used=use, why=why)
                    for (c, s, r, n), (was, use, why) in T.MISPRINTS.items() if c == letter]),
                floor_class_ref='is1024-class-g', is_prior=True, provenance_id=PROV,
                notes='Read from the page image. "maximum working stresses for all steels" (table note 2).')


SEED_JOIN_DETAIL_CLASSES = [_class_row(c) for c in 'ABCDEFG']

FATIGUE_SOURCE = dict(
    name=SRC, display_name='IS 1024:1999 welds under dynamic loading', designation='IS 1024:1999',
    title='Use of welding in bridges and structures subject to dynamic loading - Code of practice (second revision)',
    publisher='Bureau of Indian Standards',
    scope_note='metal-arc welds in steel bridges and dynamically loaded structures; not friction welds, not aluminium',
    url='https://archive.org/details/gov.in.is.1024.1999',
    sha256='d9f0ffa66acd0fb6cd89d87fdf356d7a01affee11926387bcd41636ddaa85a5c', fetched='2026-12-17',
    access_note='Indian Standard on archive.org (Public.Resource.Org collection); read and cited, not redistributed',
    is_prior=True, provenance_id=PROV)
_STEEL = ['steel, unalloyed', 'steel, low-alloyed']
FATIGUE_CRITERIA = [
    dict(name='is1024-fatigue', display_name='Fatigue life of the weld detail (IS 1024)', source_ref=SRC,
         clause='5.3 with Tables 1 to 7', process_refs_json=json.dumps(ARC), check_kind='fatigue-damage',
         quantity='fatigue_damage', sense='max', rule_json=json.dumps({'terms': [{'const': 1.0}], 'combine': 'min'}),
         unit='', applies_json=json.dumps({'material_groups': _STEEL}), pairs_json='[]', stage='design',
         quote='the element shall be designed so that: n1/N1 + n2/N2 + ... nn/Nn > 1',
         reading_note='The scan shows "> 1"; a sum of used-up life must NOT exceed 1, so it is read as "not greater than '
                      '1" (the stroke through the sign is lost). 5.3.1 waives fatigue for one constant stress below the '
                      '10 million cycle value; the table is applied anyway, which is never less safe.',
         is_prior=True, provenance_id=PROV),
    dict(name='is1024-fillet-throat-stress', display_name='Fillet weld throat stress, static (IS 1024)', source_ref=SRC,
         clause='6.4', process_refs_json=json.dumps(ARC), check_kind='limit', quantity='throat_stress_mpa', sense='max',
         rule_json=json.dumps({'terms': [{'const': 100.0}], 'combine': 'min'}), unit='MPa',
         applies_json=json.dumps({'joint_forms': _TEE + ['cruciform'], 'material_groups': _STEEL}), pairs_json='[]',
         stage='design', quote='The basic permissible stress in fillet welds based on a thickness equal to the throat '
                               'thickness shall be 100 N/mm2.',
         reading_note='6.6 and 6.7 cut it to 80 % for field welds and again for overhead welds: not applied here.',
         is_prior=True, provenance_id=PROV),
]
FATIGUE_FAILURE_MODES = [
    dict(name='fm-weld-toe-fatigue', display_name='Fatigue crack beside the weld', domain='mechanical', locus='interface',
         summary='Repeated load opens a crack at the edge of the weld, where shape and finish concentrate the stress.',
         evidence_note='IS 1024 5.4 classes; stronger steel does not help (5.4.1)', is_prior=True, provenance_id=PROV),
    dict(name='fm-weld-throat-fatigue', display_name='Fatigue crack through the weld throat', domain='mechanical',
         locus='interface', summary='A load carrying fillet weld too small for its duty cracks through its own throat.',
         evidence_note='IS 1024 5.5', is_prior=True, provenance_id=PROV),
]
