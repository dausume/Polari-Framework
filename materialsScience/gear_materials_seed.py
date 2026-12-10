"""
@cross-cutting
@module materialsScience.gear_materials_seed

orl-gear (Dustin 2026-12-10, "record these as more materials we could potentially use and try to find ways we could
refine them from commercial and/or local feedstocks"): the rust-resistant gear shortlist for food equipment.

  420 / 440C / 430 / 316 stainless, iron-aluminium (iron-aluminide), aluminium-silicon (aluminium-a390),
  dense alumina (alumina-ceramic), food-contact-grade acetal (a pom feedstock in a stated condition)

What this file holds:
- MaterialFeedstock rows: the forms each route takes in or puts out. A commercial form is bought stock; scrap is the
  recycled origin; a food-contact pom grade is a condition, not a new material.
- MaterialNote rows, per material: (a) the shortlist's ratings, which came from another AI chat and are UNVERIFIED
  candidate ratings, never property values; (b) the refining routes, with raw, recycled and commercial-feedstock origins
  kept apart (orl ruling 2026-12-04); (c) warnings found while sourcing those routes.

The core rows for the six new materials are mech.custom.material_gears. Route rows come with D-orl-17; until then the
routes are notes, and OPEN_ROUTES_LOCALIZABILITY_PLAN §3.6 has the full table and sources.
"""

import json

PROV = 'orl-gear'
PLAN = 'OPEN_ROUTES_LOCALIZABILITY_PLAN.md'
WHEN = '2026-12-10'
SHORTLIST = ('Dustin %s: shortlist table "Potential rust-resistant gear materials" forwarded from another AI chat '
             '(columns: gear suitability, corrosion resistance, local production potential)' % WHEN)
ROUTES = '%s §3.6 (gear materials for food equipment)' % PLAN

# sources found while writing the routes (2026-12-10)
ORNL_EXO = ('ORNL Exo-Melt process (ornl.gov/news/exo-melt-process-could-put-amiable-alloy-auto-steel-plants); '
            'ORNL/DOE reports on air induction melting of Fe3Al from steel scrap + commercial aluminium (osti.gov/biblio/78422)')
NSF51 = ('NSF/ANSI 51 Food Equipment Materials: 200/300/400-series stainless permitted; food-zone stainless needs >= 16 % Cr, '
         'lower-Cr stainless allowed for cutlery/blades (standards.nsf.org 51i10r1.pdf, 2009 tracking draft; confirm in the '
         '2025 edition)')
CFR_POM = ('21 CFR 177.2470 (POM copolymer) and 177.2480 (POM homopolymer): chloroform-soluble extractives <= 0.5 mg/in2; '
           'copolymer articles cleansed before first use, use temperature <= 250 F (law.cornell.edu/cfr/text/21/177.2470, '
           '/177.2480)')
ALUMINATE = ('Sodium aluminate route: aluminium-bearing waste dissolved in NaOH, Al(OH)3 precipitated with CO2 '
             '(doi 10.2495/WM140031); trihydrate calcined ~1100 C (US4797270)')
ALUMINA_SINTER = ('conventional alumina sintering generally 1600-1900 C, MgO a grain-growth inhibitor that lowers it (US4045234); '
                  'dense alumina from machining scrap by spark plasma sintering at 1450 C / 50 MPa (Open Ceramics 2021, '
                  'doaj 754fab86ec6f4b5e804dae72e09439b0)')
SS_REMELT = ('stainless remelting: induction melting of stainless / low-carbon scrap with low-carbon ferrochrome additions '
             '(US3615348); scrap remelting tends to raise carbon, suiting higher-carbon grades (US1825463); AOD is the dominant '
             'decarburising route and oxygen blowing oxidises Cr (US5047081)')
A390 = ('A390: wear resistance from primary Si; primary Si size must be controlled; higher Si raises the liquidus and '
        'casting temperature and hurts machinability (SAE 1999-01-0350; US10190535)')


def _f(material, form, source, display, condition='', notes='', spec='', basis='ruling'):
    return dict(name='%s@%s%s' % (material, form, '-' + spec if spec else ''), display_name=display, material_name=material,
                form=form, form_params_json='{}', condition=condition, aliases_json='[]', basis=basis, source=source,
                is_prior=True, provenance_id=PROV, notes=notes)


SEED_GEAR_FEEDSTOCKS = [
    # commercial-feedstock origin: bought stock
    _f('stainless-420', 'bar', SHORTLIST, 'AISI 420 bar (annealed, for machining then hardening)', condition='annealed'),
    _f('stainless-440c', 'bar', SHORTLIST, 'AISI 440C bar (annealed, for machining then hardening)', condition='annealed'),
    _f('stainless-430', 'bar', SHORTLIST, 'AISI 430 bar', condition='annealed'),
    _f('stainless-316', 'bar', SHORTLIST, 'AISI 316 bar', condition='annealed'),
    _f('aluminium-a390', 'ingot', SHORTLIST, 'A390 casting ingot'),
    _f('alumina-ceramic', 'powder', SHORTLIST + '; ' + ALUMINA_SINTER, 'Calcined alpha-alumina powder (for press + sinter)',
       condition='calcined alpha-alumina, sintering grade'),
    _f('pom', 'rod', SHORTLIST + '; ' + CFR_POM, 'Food-contact acetal rod', spec='food-contact',
       condition='food-contact grade: 21 CFR 177.2470 (copolymer) or 177.2480 (homopolymer), supplier declaration required'),
    _f('pom', 'pellet', SHORTLIST + '; ' + CFR_POM, 'Food-contact acetal pellets (for moulding)', spec='food-contact',
       condition='food-contact grade: 21 CFR 177.2470 / 177.2480, supplier declaration required'),
    # recycled origin: scrap, sorted by grade before it is melted
    _f('stainless-steel', 'scrap', SHORTLIST + '; ' + SS_REMELT, 'Stainless scrap, sorted by grade',
       condition='sorted by grade family (magnet: 400-series magnetic, 300-series not) and checked by spark test or XRF'),
    _f('carbon-steel', 'scrap', SHORTLIST + '; ' + ORNL_EXO, 'Low-carbon steel scrap (iron-aluminide melt stock)',
       condition='known low-carbon grade; dry'),
    _f('aluminium', 'scrap', SHORTLIST + '; ' + ORNL_EXO + '; ' + ALUMINATE,
       'Aluminium scrap (iron-aluminide, Al-Si casting, or alumina via sodium aluminate)',
       condition='sorted wrought vs cast; Al-Si castings kept apart for A390-type melts'),
    _f('silicon', 'granule', SHORTLIST + '; ' + A390, 'Metallurgical-grade silicon lump (Al-Si alloying)',
       condition='metallurgical grade; purity per supplier'),
]


def _note(material, n, kind, title, body, basis, source, refs=(), author='claude'):
    return {'name': '%s:note:gear-%d' % (material, n), 'material_name': material, 'kind': kind, 'title': title, 'body': body,
            'author': author, 'created': WHEN, 'basis': basis, 'source': source,
            'related_refs_json': json.dumps(['plan:%s#3.6' % PLAN] + list(refs)), 'status': 'open', 'provenance_id': PROV}


def _candidate(material, line, suitability, corrosion, local):
    return _note(material, 1, 'usage', 'Gear candidate (food equipment): gear %s, corrosion %s, local production %s'
                 % (suitability, corrosion, local),
                 'Shortlisted as a rust-resistant gear material for food equipment ("%s" on the list). The ratings came from '
                 'another AI chat and are UNVERIFIED: gear suitability %s, corrosion resistance %s, local production potential '
                 '%s. They are not property values; nothing here qualifies the material for a gear or for food contact.'
                 % (line, suitability, corrosion, local), 'undetermined', SHORTLIST, author='dustin')


def _routes(material, body, source, refs=()):
    return _note(material, 2, 'sourcing', 'Refining routes: raw / recycled / commercial-feedstock', body, 'derived',
                 source + '; ' + ROUTES, refs)


SEED_GEAR_NOTES = [
    # ---- 420 ----
    _candidate('stainless-420', '420 stainless steel', 'high', 'moderate-good', 'moderate'),
    _routes('stainless-420',
            'COMMERCIAL: stainless-420@bar, annealed; machine, then harden (quench) and temper. RECYCLED: sorted 400-series '
            'scrap (magnetic), remelted in an induction furnace under an argon cover. Chromium is trimmed with low-carbon '
            'ferrochrome and carbon with graphite. Remelting tends to raise carbon, which a high-carbon grade tolerates. Cast '
            'or forge the blanks, then anneal, machine and harden. RAW: chromium only comes from chromite via ferrochrome, '
            'smelted carbothermically in a submerged-arc furnace. Chromium is LOCALIZABLE (D-orl-24): abundant enough, and '
            'refining complexity is to be overcome, so that ferrochrome route is a gap to close. Iron could use '
            'the low-carbon-steel raw route.',
            SS_REMELT, ['D-orl-24']),
    _note('stainless-420', 3, 'warning', 'Below the 16 % Cr food-zone floor: cutlery/blade use only under NSF/ANSI 51',
          '420 has 12-14 % Cr. NSF/ANSI 51 asks for >= 16 % Cr in a food zone and allows lower-Cr stainless only for '
          'cutlery, blades and similar. A 420 gear in a food zone would need 440C, 430 or 316 instead, or would have to '
          'sit outside the food zone. Confirm against the 2025 edition.', 'cited', NSF51),
    # ---- 440C ----
    _candidate('stainless-440c', '440C stainless steel', 'very high', 'good', 'moderate'),
    _routes('stainless-440c',
            'COMMERCIAL: stainless-440c@bar, annealed; machine, then harden and temper. This is the most realistic route: '
            'the high carbon (0.95-1.20 %) and Cr (16-18 %) have to be hit together, so a remelt needs an assay. RECYCLED: '
            'grade-pure 440C scrap (bearing races, knife stock), remelted in an induction furnace under argon, with Cr and C '
            'trimmed to the assay. Mixed 400-series scrap only reaches it with ferrochrome and graphite and a checked chemistry. '
            'RAW: chromium as 420 (localizable, D-orl-24). Mo is too rare to be localizable anywhere (D-orl-24, D-orl-30): '
            '440C\'s Mo is optional (<= 0.75 %), so a localizable-anywhere design needs a Mo-free heat (buy to a Mo-free '
            'cert, keep Mo-bearing scrap out of remelts). Otherwise a Mo-bearing heat is usable from commercial or recycled '
            'sources.',
            SS_REMELT, ['D-orl-24', 'D-orl-30']),
    # ---- 430 ----
    _candidate('stainless-430', '430 stainless steel', 'low-moderate', 'good', 'moderate'),
    _routes('stainless-430',
            'COMMERCIAL: stainless-430@bar or sheet; it is nickel-free and cheap. It is not hardenable by quenching, which is '
            'why its gear rating is low. RECYCLED: 430 is the most common magnetic stainless scrap (appliance trim, sinks), '
            'so direct reuse of known-grade stock beats remelting. Remelting picks up carbon, and 430 needs <= 0.12 % C; '
            'lowering carbon needs AOD-style decarburising, and no local route exists for that. RAW: no open chromium route '
            '(chromium is localizable, D-orl-24: the ferrochrome route is a gap to close).',
            SS_REMELT, ['D-orl-24']),
    # ---- 316 ----
    _candidate('stainless-316', '316 stainless steel', 'moderate', 'excellent', 'lower'),
    _routes('stainless-316',
            'COMMERCIAL: stainless-316@bar. RECYCLED: grade-pure 316 scrap (non-magnetic; Mo confirmed by XRF), remelted only '
            'with other 316, because Ni and Mo cannot be removed once mixed in. Remelting raises carbon, so the result is 316 '
            'and not 316L. RAW: nickel and chromium are localizable (D-orl-24), so their missing local routes are gaps to close. '
            'Molybdenum (2-3 %) is too rare to be localizable anywhere (D-orl-24), so 316 fails the localizable-anywhere '
            'criterion (material_standards polari-element-policy, context localizable-anywhere). It is still usable, '
            'commercially, recycled, or from a local Mo deposit (D-orl-30): a partly localized choice.',
            SS_REMELT, ['D-orl-24', 'D-orl-30']),
    # ---- 316L (existing row) ----
    _note('stainless-316l', 1, 'usage', 'Gear shortlist: 316 is the gear candidate; 316L is the low-carbon sibling',
          'The food-equipment gear shortlist names "316 stainless steel". It is a separate core row (stainless-316) because '
          '316L limits carbon to <= 0.03 %, and a local remelt cannot reach that (remelting raises carbon). 316L stock '
          'works wherever 316 is specified. Both hold 2-3 % molybdenum, which is too rare to be localizable anywhere '
          '(D-orl-24): neither qualifies for a localizable-anywhere design, where 304 (no Mo) is the austenitic fallback. '
          'Both stay usable as partly commercial or recycled choices (D-orl-30).', 'derived',
          SHORTLIST + '; ' + SS_REMELT + '; Dustin 2026-12-10 (D-orl-24, D-orl-30)'),
    # ---- iron-aluminide ----
    _candidate('iron-aluminide', 'Iron-aluminum alloys', 'experimental', 'environment-dependent', 'potentially high'),
    _routes('iron-aluminide',
            'This candidate is the most local of the list: both elements are abundant and both come as scrap. RECYCLED: '
            'carbon-steel@scrap plus aluminium@scrap, melted in an air induction furnace. ORNL\'s Exo-Melt charge order uses '
            'the Fe-Al reaction heat; ORNL reported melting Fe3Al from steel scrap and commercial aluminium. Use a dry charge '
            'and an argon cover against gas porosity and oxidation, then cast. COMMERCIAL: no common bar stock. Buy steel '
            'and aluminium feedstock and run the same melt. RAW: iron by the low-carbon-steel raw route; aluminium has no '
            'local smelting route (Hall-Heroult), so scrap aluminium is the realistic input. A surface variant is to aluminise '
            'a finished steel gear (pack cementation). That is a coating, with the same wear-through concern raised for '
            'Al-Si-coated steel.',
            ORNL_EXO),
    _note('iron-aluminide', 3, 'warning', 'Melt and service risks to check before any gear trial',
          'High-aluminium charges can seep into crucible cracks and reach the induction coil; ORNL notes vendors refused '
          'such melts for this reason, and Exo-Melt charge order is the mitigation. Gas porosity needs a dry charge, a '
          'vacuum or a gas purge. Fe3Al alloys are known to lose room-temperature ductility in moist air (environmental '
          'embrittlement), so wet food-plant service has to be tested, not assumed. Wear and tooth fatigue are unqualified.',
          'derived', ORNL_EXO),
    # ---- A390 ----
    _candidate('aluminium-a390', 'Aluminum-silicon alloys', 'low-moderate', 'environment-dependent', 'high'),
    _routes('aluminium-a390',
            'RECYCLED: sorted Al-Si cast scrap (hypereutectic pistons, cylinder bodies) kept apart from wrought scrap. Melt, '
            'then trim Si with metallurgical silicon (silicon@granule) and Cu with copper scrap to the A390 window. Refine '
            'primary Si with a phosphorus addition, then sand or permanent-mould cast and machine. Fe picked up from scrap '
            'degrades wear behaviour, so the scrap must be assayed. COMMERCIAL: aluminium-a390@ingot, same casting route. RAW: '
            'no local aluminium smelting; silicon could come from the sifet route. Food plants clean with caustic and acid, '
            'and aluminium is attacked by both (environment-dependent on the list).',
            A390),
    # ---- alumina (existing row) ----
    _candidate('alumina-ceramic', 'Dense alumina ceramic', 'hard but brittle', 'excellent', 'potentially high'),
    _routes('alumina-ceramic',
            'COMMERCIAL: alumina-ceramic@powder (calcined alpha-alumina) with a binder and about 0.25 % MgO. Press near '
            'net shape, sinter at about 1600 C, then grind the teeth (it is too hard to cut after sintering). RECYCLED / LOCAL: '
            'aluminium@scrap or dross dissolved in NaOH to sodium aluminate, Al(OH)3 precipitated with CO2, calcined at '
            'about 1100 C and then to alpha-alumina. Alumina machining scrap has been re-densified by spark plasma sintering '
            'at 1450 C. RAW: kaolin clay acid-leach routes exist in the literature, but they are research grade. The gate for '
            'every route is a kiln that holds about 1600 C with clean atmosphere and refractories.',
            ALUMINATE + '; ' + ALUMINA_SINTER),
    _note('alumina-ceramic', 3, 'warning', 'Brittle gear: low impact, preloaded mesh only; no machining after sintering',
          'Dense alumina is hard but brittle, so a tooth chip under shock is the failure mode. It suits low-load, constant-'
          'torque meshes with a ductile mating gear. Tooth form is set before sintering (shrinkage allowance) or ground '
          'after it. Food zone: a brittle fracture can put ceramic fragments into the food, which is a foreign-body '
          'hazard, so a food-zone alumina gear needs a guard or catch design and inspection. Better suited to '
          'low-speed, predictable-load mechanisms with oversized teeth.', 'derived', SHORTLIST),
    # ---- carbon steel (existing row): the sealed-gearbox option ----
    _note('carbon-steel', 1, 'usage', 'Sealed-gearbox option: ordinary carbon-steel gears where nothing reaches food or washdown',
          'Carbon-steel gears can be isolated inside sealed gearboxes, which substantially reduces the stainless steel '
          'needed. Only parts exposed to food and washdown need the corrosion-resistant shortlist materials. The seals '
          'become the qualified part: food-contact elastomer, washdown ingress rating, and lubricant (food-grade, e.g. NSF '
          'H1, where incidental contact is possible).', 'undetermined', SHORTLIST, author='dustin'),
    # ---- POM (existing row) ----
    _candidate('pom', 'Food-contact-grade acetal', 'moderate at low loads', 'excellent', 'lower'),
    _routes('pom',
            'COMMERCIAL ONLY for food contact: pom@rod-food-contact or pom@pellet-food-contact, with a supplier declaration '
            'against 21 CFR 177.2470 (copolymer) or 177.2480 (homopolymer). Machine from rod, or injection-mould from '
            'pellets. Copolymer use is capped at 250 F and the parts are cleaned before first use. RECYCLED: regrind is fine '
            'for non-food parts, but nothing found makes recycled POM food-contact, so keep it out of food zones unless a '
            'specific clearance is found. RAW: methanol to formaldehyde to trioxane to polymer is industrial chemistry; no '
            'local or open route is known.',
            CFR_POM),
]
