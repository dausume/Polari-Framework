"""
@module materialsScience.material_notes_seed

orl-0: the first MaterialNote rows. Seeded only for core materials that exist today; notes waiting for a material
that is not yet a core row are kept in PENDING_MATERIAL_NOTES (not seeded) so they are not lost.
Upserted by name like every seed.
"""

import json

PROV = 'orl-0'
PLAN = 'OPEN_ROUTES_LOCALIZABILITY_PLAN.md'

SEED_MATERIAL_NOTES = [
    {
        'name': 'electrical-steel:note:1', 'material_name': 'electrical-steel', 'kind': 'ruling',
        'title': 'Modelled for comparison; bought online if truly needed; our open route is mild steel',
        'body': 'Silicon (electrical) steel is kept as a material so swapping it against mild steel shows the '
                'difference (eddy and hysteresis loss, saturation, cost). The open route for laminations is plain '
                'low-carbon (mild) steel and its limits are accepted. If silicon steel is really needed, it is '
                'bought through an online route. An open route may be developed later.',
        'author': 'dustin', 'created': '2026-12-04', 'basis': 'ruling',
        'source': 'Dustin, conversation 2026-12-04; %s D-orl-14' % PLAN,
        'related_refs_json': json.dumps(['D-orl-14', 'plan:%s#3.4' % PLAN]),
        'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'electrical-steel:note:2', 'material_name': 'electrical-steel', 'kind': 'open-question',
        'title': 'No open route yet; three candidates catalogued as concept',
        'body': 'Candidates: (1) scrap plus ferrosilicon in an induction furnace, blocked by decarburising to very low '
                'carbon and by cold-rolling brittle high-silicon steel below 0.5 mm; (2) siliconizing finished '
                'mild-steel sheet by high-temperature diffusion, research-grade with hazardous chemistry; '
                '(3) not silicon steel, but the realistic near-term step: anneal laser-cut mild-steel laminations.',
        'author': 'claude', 'created': '2026-12-04', 'basis': 'derived',
        'source': '%s §3.4 (process outline; values to cite when seeded)' % PLAN,
        'related_refs_json': json.dumps(['D-orl-14']), 'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'electrical-steel:note:3', 'material_name': 'electrical-steel', 'kind': 'warning',
        'title': 'Data gap: no resistivity, no core loss, no grades; form listed as sintered-part',
        'body': 'The magnetics option row opt-electrical-steel holds literature-class mechanical values, mu_r, Bsat '
                'and Hc only. Eddy-loss comparisons need resistivity and per-grade core loss at a stated flux and '
                'frequency (cite from a datasheet or IEC 60404-8-4 / ASTM A677). Its forms_json says sintered-part, '
                'which is wrong for rolled sheet. Until fixed, swap comparisons must refuse the eddy-loss line.',
        'author': 'claude', 'created': '2026-12-04', 'basis': 'derived',
        'source': 'modules/magnetics/magnet_seed.py opt-electrical-steel (read 2026-12-04)',
        'related_refs_json': json.dumps(['MagneticMaterialOption:opt-electrical-steel']),
        'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'iron:note:1', 'material_name': 'iron', 'kind': 'sourcing',
        'title': 'Commercially pure iron sheet is hard to source; mild steel sheet is the cheaper stand-in',
        'body': 'Pure iron is much harder to source despite being an abundant material. Commercially pure soft iron '
                'sheet costs more than uncoated low-carbon mild steel sheet, which is the preferred lamination stock.',
        'author': 'dustin', 'created': '2026-12-04', 'basis': 'notebook',
        'source': 'Dustin notebook, "Raw Iron sheet Costs" page (photographed 2026-12-04; %s Appendix A p4)' % PLAN,
        'related_refs_json': json.dumps(['plan:%s#appendix-a' % PLAN]), 'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'silicon:note:1', 'material_name': 'silicon', 'kind': 'ruling',
        'title': 'Solid-source diffusion doping is a REQUIRED process (not achieved yet)',
        'body': 'Solid-source semiconductor doping must become an achievable process: it is how the solid-source '
                'semiconductor materials (p-type, n-type and p/n silicon wafers) are produced. Short term: bought '
                'undoped wafers sandwiched between solid dopant sheets (p: aluminium foil, borosilicate glass; '
                'n: phosphate glass) under compression in a controlled high-temperature environment. Later: PVD '
                'doping with laser-ablation nanoparticles. Very long term: our own silicon. Process temperatures, '
                'times and atmosphere are to be cited, not assumed.',
        'author': 'dustin', 'created': '2026-12-08', 'basis': 'ruling',
        'source': 'Dustin, conversation 2026-12-08: "solid-source semiconductor doping as a process is something we '
                  'need to record as something we need achievable as a process to produce the '
                  'solid-source-semiconductor materials"; %s §3.5' % PLAN,
        'related_refs_json': json.dumps(['techtree:electronics/silicon-solid-source-doping', 'plan:%s#3.5' % PLAN,
                                         'MaterialFeedstock:silicon@wafer-pn']),
        'status': 'open', 'provenance_id': 'orl-feed',
    },
]

# Notes for materials that are not core rows yet. Seeded once the material exists (orl-9 adds low-carbon-steel).
PENDING_MATERIAL_NOTES = [
    {
        'name': 'low-carbon-steel:note:1', 'material_name': 'low-carbon-steel', 'kind': 'usage',
        'title': 'Fine for DC or slowly pulsed solenoids; eddy loss grows with thickness² × frequency²',
        'body': 'Mild steel has roughly a third of silicon steel\'s resistivity, so at the same thickness its eddy '
                'loss is roughly three times higher. That matters little for a DC-held or slowly pulsed solenoid. '
                'For fast or PWM drive, use thinner laminations (0.5 mm instead of 1 mm is about a quarter of the '
                'eddy loss) or bought silicon steel.',
        'author': 'claude', 'created': '2026-12-04', 'basis': 'derived',
        'source': 'classical thin-sheet eddy-loss formula; resistivity ratio to cite at seed time',
        'related_refs_json': json.dumps(['D-orl-14']), 'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'low-carbon-steel:note:2', 'material_name': 'low-carbon-steel', 'kind': 'process',
        'title': 'Anneal after laser cutting to recover edge damage',
        'body': 'Cutting damages magnetic properties near the cut edge. A stress-relief (ideally decarburising) anneal '
                'in an inert or controlled atmosphere recovers it and lowers coercivity. Effect values are priors '
                'until measured on our sheets.',
        'author': 'claude', 'created': '2026-12-04', 'basis': 'undetermined', 'source': '',
        'related_refs_json': json.dumps(['D-orl-14']), 'status': 'open', 'provenance_id': PROV,
    },
    {
        'name': 'peo-ceramic-composite:note:1', 'material_name': 'peo-ceramic-composite', 'kind': 'warning',
        'title': 'Only works at room temperature',
        'body': 'Polymer-ceramic composite electrolyte (polyethylene oxide with lithium salts and ceramic particles): '
                'WARN, only work at room temperature. To check: published PEO electrolytes are usually said to need '
                'warming (often around 60 °C) for useful conductivity, so the limit may be the other way round '
                '(too slow at room temperature). Cite before this note leaves pending.',
        'author': 'dustin', 'created': '2026-12-04', 'basis': 'notebook',
        'source': 'Dustin notebook, "Solid-State Batteries" page (%s Appendix A p7)' % PLAN,
        'related_refs_json': '[]', 'status': 'open', 'provenance_id': PROV,
    },
]
