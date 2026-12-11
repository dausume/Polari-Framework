"""
@module materialsScience.material_relations_seed

First MaterialRelation rows (mfr-2): the relations named in this week's notes and rulings. Every row says where it came
from; figures not yet cited say "to cite" rather than carrying an invented number.
"""
import json

from materialsScience.material_relations import relation_name

PROV = 'mfr-2'
TEMPER = 'D-mfr-3'


def _rel(kind, fr, to, via='', cond=None, fk='material', tk='material', basis='estimate', source='', decision='',
         warning='', notes=''):
    return dict(name=relation_name(kind, fr, to), kind=kind, from_ref=fr, from_kind=fk, to_ref=to, to_kind=tk,
                via_process=via, conditions_json=json.dumps(cond or {}), warning=warning, basis=basis, source=source,
                decision_ref=decision, is_prior=True, provenance_id=PROV, notes=notes)


SEED_MATERIAL_RELATIONS = [
    # D-mfr-3: tempers are lineage children AND carry a refines-to naming the same process
    _rel('refines-to', 'aluminium-6061', 'aluminium-6061-t6', via='T6: solution heat treat + artificial age',
         basis='ruling', decision=TEMPER, source='Dustin 2026-12-10 (D-mfr-3)'),
    _rel('refines-to', 'aluminium-6105', 'aluminium-6105-t5', via='T5: cooled from shaping + artificial age',
         basis='ruling', decision=TEMPER, source='Dustin 2026-12-10 (D-mfr-3)'),
    # chemistry-changing refines: relations only, never parent links (D-mfr-3)
    _rel('refines-to', 'alumina-ceramic', 'aluminium', via='carbothermic-reduction:alumina->aluminium',
         cond={'status': 'target primary route, not demonstrated here', 'paired_with': 'CO off-gas -> CNT growth'},
         decision='D-orl-27', source='open-routes plan §2.9; energy and yield to cite',
         notes='Hall-Heroult (molten-salt electrolysis) is the commercial fallback: buy the metal. Local fluoride-salt '
               'making is excluded (D-orl-27).'),
    _rel('refines-to', 'silicon-oxide', 'silicon', via='carbothermic-reduction:quartz->mg-si',
         cond={'output_grade': 'mg-si', 'feed': 'low-B quartz + carbon'},
         basis='cited', source='sifet RefinementStep carbothermic-reduction ([CEC12], [SAF12])',
         notes='silicon-oxide is the oxide family row; quartz is not a core material yet.'),
    # recycling streams
    _rel('recycles-to', 'aluminium@scrap', 'aluminium-cast-alloy', fk='feedstock', via='remelting:aluminium-scrap->aluminium-cast-alloy',
         cond={'why': 'mixed wrought scrap picks up Si and Fe on remelt, which casting alloys tolerate',
               'near_term': True},
         decision='D-orl-27', source='open-routes plan (near-term aluminium = scrap remelt); tolerances to cite'),
    _rel('recycles-to', 'stainless-steel@scrap', 'stainless-steel', fk='feedstock', via='remelting (sorted scrap)',
         cond={'requires': 'grade sorting; unsorted scrap lands in the family, not a named grade'},
         source='feedstock row stainless-steel@scrap; sorting yields to cite'),
    _rel('recycles-to', 'carbon-steel@scrap', 'carbon-steel', fk='feedstock', via='remelting (sorted scrap)',
         cond={'limits': ['Cu and Sn tramp elements accumulate and cannot be removed by remelting']},
         source='feedstock row carbon-steel@scrap; tramp-element limits to cite'),
    # processing limits
    _rel('downgrades-to', 'stainless-316l', 'stainless-316', via='remelting',
         cond={'why': 'carbon pickup on remelt exceeds the 316L window (C <= 0.03 %) but stays inside 316 (C <= 0.08 %)'},
         basis='cited', source='UNS S31603 / S31600 composition windows (lineage rule of stainless-316l)',
         notes='Plan §1.3 example; avoiding pickup needs decarburisation (AOD/VOD), not a local route yet.'),
    # substitutions
    _rel('substitutes-for', 'stainless-304', 'stainless-316',
         cond={'role': 'general and food-zone stainless where chloride exposure is low',
               'limits': ['no Mo: lower pitting resistance in chloride / salt service'],
               'why': '316 needs Mo, which fails localizable-anywhere (D-orl-30); 304 does not'},
         basis='ruling', decision='D-orl-30', source='Dustin 2026-12-10 (D-orl-30)'),
    # by-products (D-orl-31): the source qualifies by its abundant outputs; Mo stays out of the core materials
    _rel('by-product-of', 'molybdenite', 'copper-porphyry', fk='source', tk='source',
         cond={'main_products': ['copper'], 'by_products': ['molybdenite (MoS2)'],
               'why': 'a multi-metal source qualifies when its abundant outputs go to the local economy'},
         basis='ruling', decision='D-orl-31', source='Dustin 2026-12-10 (D-orl-31)',
         notes='Molybdenum is never a core material (D-orl-31); both ends are sources.'),
]


def relation_seed_pairs():
    from materialsScience.material_relations import MaterialRelation
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from materialsScience.material_families_analyses import SEED_RELATION_ANALYSES, SEED_RELATION_SOLUTIONS
    return [('MaterialRelation', MaterialRelation, SEED_MATERIAL_RELATIONS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_RELATION_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_RELATION_SOLUTIONS)]
