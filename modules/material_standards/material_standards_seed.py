"""
@module material_standards.material_standards_seed

Seed rows of the material_standards module (arc msd; Dustin 2026-12-10: "a materials use standards dedicated module
... something we interrelate when designing our parts. We will need cited years for when the standards came from and a
source for those standards").

The first set comes from the food-equipment gear work (orl-gear): food-equipment materials, food-contact plastics,
lubricants with incidental contact, food machinery hygiene, and the material specifications that fix stainless grades.

Honesty rules this seed follows:
- Every edition has a year and a source URL that states it, and `status_checked` is the date it was looked up.
- `read_status` says how much of THAT edition was read. Requirement wording comes only from an edition that was read
  (often an older one); `confirm_in_ref` names the current edition to confirm it against.
- Standards whose text was not read have edition rows but NO requirements yet: the EU regulations, EN 1672-2,
  ISO 14159 and the Council of Europe metals resolution. Their requirements are added when their text is read.
- NOT LEGAL ADVICE: a "meets" verdict means the seeded rows agree, not that a part is certified.
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'msd-0'
CHECKED = '2026-12-10'


def _std(name, designation, title, issuer, kind, jurisdiction, domains, home_url, notes=''):
    return dict(name=name, designation=designation, title=title, issuer=issuer, kind=kind, jurisdiction=jurisdiction,
                domains_json=json.dumps(list(domains)), home_url=home_url, is_prior=True, provenance_id=PROV, notes=notes)


def _ed(standard, edition, printed, year, status, source_url, source_note, read_status='not-read', published='',
        supersedes='', notes=''):
    return dict(name='%s@%s' % (standard, edition), standard_ref=standard, edition=printed, year=year,
                published=published, status=status, status_checked=CHECKED,
                supersedes_ref='%s@%s' % (standard, supersedes) if supersedes else '', source_url=source_url,
                source_note=source_note, read_status=read_status, is_prior=True, provenance_id=PROV, notes=notes)


SEED_MSD_STANDARDS = [
    _std('nsf-ansi-51', 'NSF/ANSI 51', 'Food Equipment Materials', 'NSF International (ANSI-accredited)',
         'consensus-standard', 'US', ['food-equipment'], 'https://www.nsf.org/'),
    _std('nsf-ansi-2', 'NSF/ANSI 2', 'Food Equipment (Food Handling Equipment)', 'NSF International (ANSI-accredited)',
         'consensus-standard', 'US', ['food-equipment'], 'https://www.nsf.org/',
         notes='source of the food zone / splash zone / non-food zone terms; definitions not read yet'),
    _std('cfr-21-177-2470', '21 CFR 177.2470', 'Polyoxymethylene copolymer', 'US FDA', 'regulation', 'US',
         ['food-contact-plastics'], 'https://www.ecfr.gov/current/title-21/chapter-I/subchapter-B/part-177'),
    _std('cfr-21-177-2480', '21 CFR 177.2480', 'Polyoxymethylene homopolymer', 'US FDA', 'regulation', 'US',
         ['food-contact-plastics'], 'https://www.ecfr.gov/current/title-21/chapter-I/subchapter-B/part-177'),
    _std('fda-food-code', 'FDA Food Code', 'Food Code (model code for retail and food service)', 'US FDA', 'code', 'US',
         ['food-equipment'], 'https://www.fda.gov/food/retail-food-protection/fda-food-code',
         notes='a model code: binding only where a state or locality adopts it'),
    _std('eu-1935-2004', 'Regulation (EC) No 1935/2004', 'Materials and articles intended to come into contact with food',
         'European Parliament and Council', 'regulation', 'EU', ['food-contact'], 'https://eur-lex.europa.eu/eli/reg/2004/1935/oj'),
    _std('eu-10-2011', 'Commission Regulation (EU) No 10/2011', 'Plastic materials and articles intended to come into '
         'contact with food', 'European Commission', 'regulation', 'EU', ['food-contact-plastics'],
         'https://eur-lex.europa.eu/eli/reg/2011/10/oj'),
    _std('coe-metals-fcm', 'Council of Europe CM/Res(2020)9 + EDQM technical guide', 'Metals and alloys used in food '
         'contact materials and articles', 'Council of Europe / EDQM', 'guideline', 'Council of Europe',
         ['food-contact', 'metals'], 'https://edqm.eu/metals-and-alloys-used-in-food-contact-materials-and-articles',
         notes='specific release limits for metals; the 1st-edition guide (2013) went with CM/Res(2013)9'),
    _std('iso-21469', 'ISO 21469', 'Safety of machinery - Lubricants with incidental product contact - Hygiene '
         'requirements', 'ISO', 'consensus-standard', 'international', ['lubricants', 'food-equipment'],
         'https://www.iso.org/standard/35884.html'),
    _std('en-1672-2', 'EN 1672-2', 'Food processing machinery - Basic concepts - Part 2: Hygiene and cleanability '
         'requirements', 'CEN', 'consensus-standard', 'EU', ['food-machinery'],
         'https://knowledge.bsigroup.com/products/food-processing-machinery-basic-concepts-hygiene-and-cleanability-requirements'),
    _std('iso-14159', 'ISO 14159', 'Safety of machinery - Hygiene requirements for the design of machinery', 'ISO',
         'consensus-standard', 'international', ['food-machinery'], 'https://www.iso.org/standard/23748.html'),
    _std('polari-element-policy', 'Polari element sourcing policy', 'Element tiers: localizable / pseudo-abundant / '
         'too-rare-to-use', 'Polari (Dustin ruling)', 'internal-policy', 'Polari', ['sourcing'],
         'plan:OPEN_ROUTES_LOCALIZABILITY_PLAN.md#D-orl-24', notes='rows: materialsScience ElementSourcingTier'),
    _std('astm-a276', 'ASTM A276/A276M', 'Standard Specification for Stainless Steel Bars and Shapes', 'ASTM International',
         'material-specification', 'international', ['material-grades'], 'https://store.astm.org/a0276_a0276m-25.html'),
    _std('astm-a240', 'ASTM A240/A240M', 'Standard Specification for Chromium and Chromium-Nickel Stainless Steel Plate, '
         'Sheet, and Strip for Pressure Vessels and for General Applications', 'ASTM International',
         'material-specification', 'international', ['material-grades'], 'https://webstore.ansi.org/standards/astm/astma240a240m26'),
]

SEED_MSD_EDITIONS = [
    _ed('nsf-ansi-51', '2025', '2025', 2025, 'current', 'https://blog.ansi.org/ansi/nsf-ansi-51-2025-food-equipment-materials/',
        'ANSI blog: NSF/ANSI 51-2025 is the current edition and supersedes 2023', supersedes='2023'),
    _ed('nsf-ansi-51', '2023', '2023', 2023, 'superseded', 'https://blog.ansi.org/ansi/nsf-ansi-51-2025-food-equipment-materials/',
        'superseded by 51-2025 (same source)'),
    _ed('nsf-ansi-51', '2009-draft', 'issue 10 revision 1 tracking draft (2009)', 2009, 'superseded',
        'https://standards.nsf.org/higherlogic/ws/public/download/13787/51i10r1.pdf',
        'committee tracking draft; the stainless series list and the 16 % Cr food-zone floor were read from it',
        read_status='excerpt'),
    _ed('nsf-ansi-2', '2026', '2026', 2026, 'current', 'https://blog.ansi.org/ansi/nsf-ansi-2-2026-food-equipment-standard/',
        'ANSI blog: NSF/ANSI 2-2026 adds section 5.39.10 (sink splash guards)', supersedes='2025'),
    _ed('nsf-ansi-2', '2025', '2025', 2025, 'superseded', 'https://blog.ansi.org/ansi/nsf-ansi-2-2025-food-equipment-standard/',
        'designated an American National Standard 2025-06-03', published='2025-06-03'),
    _ed('cfr-21-177-2470', 'ecfr-2026', 'eCFR, Title 21 Part 177 (up to date as of 2026-06-08)', 2026, 'current',
        'https://www.law.cornell.edu/cfr/text/21/177.2470',
        'section text read (extractives limit, cleaning before first use, 250 F use limit); eCFR currency date from ecfr.gov',
        read_status='excerpt'),
    _ed('cfr-21-177-2480', 'ecfr-2026', 'eCFR, Title 21 Part 177 (up to date as of 2026-06-08)', 2026, 'current',
        'https://www.law.cornell.edu/cfr/text/21/177.2480',
        'section text read (extractives limit; identity incl. melting point 172-184 C)', read_status='excerpt'),
    _ed('fda-food-code', '2022', '2022 Food Code', 2022, 'current',
        'https://www.fda.gov/food/fda-food-code/summary-changes-2022-fda-food-code',
        'FDA: the 2022 Food Code is the most recent edition; FDA issues one about every 4 years', supersedes='2001'),
    _ed('fda-food-code', '2001', '2001 Food Code, chapter 4', 2001, 'superseded',
        'https://webarchive.library.unt.edu/eot2008/20090512081729/http:/www.cfsan.fda.gov/~dms/fc01-4.html',
        '§ 4-101.11 (materials) and the nonfood-contact surface rule read from this edition', read_status='excerpt'),
    _ed('eu-1935-2004', '2004', 'Regulation (EC) No 1935/2004 (as amended)', 2004, 'current',
        'https://eur-lex.europa.eu/eli/reg/2004/1935/oj', 'adopted 2004; consolidated text on EUR-Lex'),
    _ed('eu-10-2011', '2011', 'Commission Regulation (EU) No 10/2011 (as amended)', 2011, 'current',
        'https://eur-lex.europa.eu/eli/reg/2011/10/oj', 'adopted 2011; amended many times since (consolidated on EUR-Lex)'),
    _ed('coe-metals-fcm', '2020', 'CM/Res(2020)9 + technical guide, 2nd edition', 2020, 'current',
        'https://edqm.eu/metals-and-alloys-used-in-food-contact-materials-and-articles',
        'EDQM: the 2nd edition guide includes CM/Res(2020)9 (the guide\'s own publication year not established)',
        supersedes='2013'),
    _ed('coe-metals-fcm', '2013', 'CM/Res(2013)9 + technical guide, 1st edition (ISBN 978-92-871-7703-2)', 2013,
        'superseded', 'https://rm.coe.int/09000016805c8094', '1st edition guide published 01.2013 with CM/Res(2013)9; '
        'formal repeal of the 2013 resolution not established', published='2013-01'),
    _ed('iso-21469', '2006', 'ISO 21469:2006 (edition 1; reviewed and confirmed 2020)', 2006, 'current',
        'https://www.iso.org/standard/35884.html', 'ISO: last reviewed and confirmed in 2020', published='2006-02-09',
        read_status='summary-only'),
    _ed('en-1672-2', '2020', 'EN 1672-2:2020', 2020, 'current',
        'https://infostore.saiglobal.com/en-gb/standards/en-1672-2-2020-334405_saig_cen_cen_2910606/',
        'published 2020-12-23; replaces EN 1672-2:2005+A1:2009 (withdrawn 2021-01-11)', published='2020-12-23',
        supersedes='2005-a1-2009'),
    _ed('en-1672-2', '2005-a1-2009', 'EN 1672-2:2005+A1:2009', 2009, 'withdrawn',
        'https://knowledge.bsigroup.com/products/food-processing-machinery-basic-concepts-hygiene-requirements-1',
        'BSI: withdrawn 2021-01-11'),
    _ed('iso-14159', '2002', 'ISO 14159:2002 (reviewed and confirmed 2018; revision in progress)', 2002, 'current',
        'https://www.iso.org/standard/23748.html', 'ISO: confirmed 2018; a 2nd edition is at draft stage (iso.org/standard/88584)'),
    _ed('polari-element-policy', '2026-12-10', 'D-orl-24 (2026-12-10)', 2026, 'current',
        'plan:OPEN_ROUTES_LOCALIZABILITY_PLAN.md#D-orl-24', 'Dustin 2026-12-10: "let\'s try to treat molybdenum as too rare '
        'to use"', read_status='full-text', published='2026-12-10'),
    _ed('astm-a276', '25', 'A276/A276M-25', 2025, 'current', 'https://store.astm.org/a0276_a0276m-25.html',
        'ASTM store: active, last updated 2025-06-05', notes='the composition windows on the stainless rows are '
        'priors as remembered, to verify against its chemical requirements table'),
    _ed('astm-a240', '26', 'A240/A240M-26', 2026, 'current', 'https://webstore.ansi.org/standards/astm/astma240a240m26',
        'ANSI webstore: most recent; after 25a, 25, 24b'),
]


def _ctx(name, display, description, implies=(), term_source='', basis='cited', notes=''):
    return dict(name=name, display_name=display, description=description, implies_json=json.dumps(list(implies)),
                term_source=term_source, exposure_scenario_ref='', basis=basis, is_prior=True, provenance_id=PROV,
                notes=notes)


SEED_MSD_CONTEXTS = [
    _ctx('any-use', 'Any use', 'Wherever a material is used; every context implies it (internal policy).',
         basis='ruling', term_source='polari-element-policy@2026-12-10'),
    _ctx('food-contact', 'Food contact', 'The material touches food (the regulatory sense: 21 CFR Part 177, Regulation '
         '(EC) No 1935/2004).', term_source='cfr-21-177-2470@ecfr-2026'),
    _ctx('food-zone', 'Food zone', 'Surfaces food touches, or from which it can drain, drip or splash back (NSF/ANSI 2 '
         'term).', implies=('food-contact',), term_source='nsf-ansi-2@2026 (definition not read; description paraphrased)'),
    _ctx('splash-zone', 'Splash zone', 'Surfaces exposed to splash, spillage or food soiling that do not touch food.',
         term_source='nsf-ansi-2@2026 (definition not read); fda-food-code@2001 nonfood-contact surfaces exposed to splash'),
    _ctx('non-food-zone', 'Non-food zone', 'Surfaces with no food exposure.',
         term_source='nsf-ansi-2@2026 (definition not read)'),
    _ctx('incidental-food-contact', 'Incidental food contact', 'Lubricants and similar that may touch food or packaging '
         'only incidentally (ISO 21469 scope).', term_source='iso-21469@2006 (scope summary only)'),
    _ctx('localizable-anywhere', 'Localizable anywhere', 'The design must be makeable from feedstocks found almost '
         'everywhere: each element from a somewhat abundant source, or a set of sources abundant when grouped. A design '
         'without this context may still use other materials commercially, recycled, or from a local deposit (a partly '
         'localized business; locality exceptions).', basis='ruling',
         term_source='Dustin 2026-12-10 (D-orl-30): "for the localizable-anywhere criteria, we should try to have some '
                     'kind of somewhat abundant source, or collection/set of sources that are abundant when grouped together"'),
    _ctx('sealed-enclosure', 'Inside a sealed enclosure', 'Inside a sealed gearbox or housing, with no food or washdown '
         'exposure; the seals and lubricant carry the food-safety requirements (orl-gear sealed-gearbox option).',
         implies=('non-food-zone',), basis='ruling', term_source='Dustin 2026-12-10 (sealed-gearbox option)'),
]


def _req(name, edition, context, check, requirement, applies, target='', limit=0.0, unit='', clause='', exemption='',
         wording='paraphrased', source='', confirm_in='', notes=''):
    return dict(name=name, edition_ref=edition, context_ref=context, clause=clause, applies_json=json.dumps(applies),
                check_kind=check, target=target, limit=float(limit), unit=unit, list_json='[]', exemption=exemption,
                requirement=requirement, wording=wording, basis='cited', source=source or edition,
                confirm_in_ref=confirm_in, is_prior=True, provenance_id=PROV, notes=notes)


STAINLESS = {'tags': ['stainless'], 'materials': ['stainless-304', 'stainless-316l']}

SEED_MSD_REQUIREMENTS = [
    _req('polari-element-policy:no-molybdenum', 'polari-element-policy@2026-12-10', 'localizable-anywhere',
         'composition-max',
         'Molybdenum is too rare to be localizable anywhere (D-orl-24): for a localizable-anywhere design a material '
         'holding Mo fails; a grade whose Mo is optional (window starting at 0) is not-guaranteed and needs a Mo-free '
         'heat. Outside that context Mo stays usable commercially, recycled, or from a local deposit (D-orl-30).',
         {'all': True, 'holding': ['Mo']},
         target='Mo', limit=0.0, unit='%', wording='quoted', source='Dustin 2026-12-10 (D-orl-24, scoped by D-orl-30)'),
    _req('nsf-ansi-51:food-zone-stainless-cr', 'nsf-ansi-51@2009-draft', 'food-zone', 'composition-min',
         'Stainless steel in a food zone contains at least 16 % chromium (200, 300 and 400 series are the permitted '
         'stainless types).', STAINLESS, target='Cr', limit=16.0, unit='%',
         exemption='Lower-chromium stainless is allowed for cutlery, blades and similar items.',
         confirm_in='nsf-ansi-51@2025'),
    _req('cfr-21-177:pom-food-contact-declaration', 'cfr-21-177-2470@ecfr-2026', 'food-contact', 'declaration',
         'Acetal in food contact conforms to 21 CFR 177.2470 (copolymer) or 177.2480 (homopolymer): identity, and net '
         'chloroform-soluble extractives no more than 0.5 mg per square inch of food-contact surface. A supplier '
         'declaration naming the section is the evidence.', {'materials': ['pom']},
         notes='one requirement for both sections: a POM is either copolymer or homopolymer'),
    _req('cfr-21-177-2470:use-temperature', 'cfr-21-177-2470@ecfr-2026', 'food-contact', 'use-max',
         'POM copolymer articles are used at temperatures not exceeding 250 F (121 C).', {'materials': ['pom']},
         target='temperature_c', limit=121.1, unit='degC', wording='quoted',
         notes='copolymer section; whether 177.2480 (homopolymer) sets a use temperature was not read'),
    _req('cfr-21-177-2470:clean-before-first-use', 'cfr-21-177-2470@ecfr-2026', 'food-contact', 'process',
         'Finished articles of POM copolymer are thoroughly cleansed before their first use in contact with food.',
         {'materials': ['pom']}, wording='quoted'),
    _req('fda-food-code:4-101.11-food-contact', 'fda-food-code@2001', 'food-contact', 'qualitative',
         'Multiuse food-contact materials are (A) safe; (B) durable, corrosion-resistant and nonabsorbent; (C) sufficient '
         'in weight and thickness to withstand repeated warewashing; (D) finished to have a smooth, easily cleanable '
         'surface.', {'all': True}, clause='4-101.11', wording='quoted', confirm_in='fda-food-code@2022'),
    _req('fda-food-code:nonfood-contact-splash', 'fda-food-code@2001', 'splash-zone', 'qualitative',
         'Nonfood-contact surfaces exposed to splash, spillage or other food soiling, or that need frequent cleaning, '
         'are corrosion-resistant, nonabsorbent and smooth.', {'all': True}, wording='quoted',
         confirm_in='fda-food-code@2022'),
    _req('iso-21469:lubricant-hygiene', 'iso-21469@2006', 'incidental-food-contact', 'declaration',
         'A lubricant that may touch the product incidentally meets the hygiene requirements of ISO 21469 (its Annex B '
         'gives registration criteria). A registration or certificate is the evidence.', {'tags': ['lubricant']},
         notes='paraphrased from the scope summary; the requirements themselves were not read'),
]

_A = (
    ('msd-check-material', 'check_material',
     {'material': 'core material, alias or MaterialFeedstock name', 'context': 'MaterialUseContext name',
      'use_conditions': 'JSON, e.g. {"temperature_c": 90}'},
     'Every material-use requirement that applies to the material in the context (and the contexts it implies), each '
     'with a verdict, the edition and year it was read from, and the edition to confirm it against.'),
    ('msd-candidates', 'candidates',
     {'context': 'MaterialUseContext name', 'tag': 'only materials with this tag (e.g. gear-candidate)',
      'use_conditions': 'JSON, e.g. {"temperature_c": 90}'},
     'Materials for a part in a context, grouped by overall verdict (fails / not-guaranteed / unknown / needs-evidence / '
     'needs-review / meets / no-requirements).'),
    ('msd-check-assignment', 'check_assignment', {'assignment': 'MaterialUseAssignment name'},
     'A part\'s material-use assignment checked now: its material in its context under its stated use conditions.'),
)
SEED_MSD_ANALYSES = [dict(name=n, domain='material_standards', callable_ref='material_standards.custom.standards_check:' + fn,
                          description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc msd') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('msd-', 'msd-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis dict'}], 'executionRights': 'invoker'}),
            'category': ''}


SEED_MSD_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


# the analysis / solution rows are code-owned: their callable, params and graph converge on a node that already holds
# them (`_converge`, as the motors seeds), so a changed check reaches every node (review 2026-12-15)
def _pairs():
    from material_standards.material_standards_basis import (MaterialUseContext, MaterialUseRequirement,
                                                             MaterialUseStandard, MaterialUseStandardEdition)
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MaterialUseStandard', MaterialUseStandard, SEED_MSD_STANDARDS),
            ('MaterialUseStandardEdition', MaterialUseStandardEdition, SEED_MSD_EDITIONS),
            ('MaterialUseContext', MaterialUseContext, SEED_MSD_CONTEXTS),
            ('MaterialUseRequirement', MaterialUseRequirement, SEED_MSD_REQUIREMENTS),
            ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_MSD_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_MSD_SOLUTIONS])]


MATERIAL_STANDARDS_SEED_PAIRS = _pairs()
