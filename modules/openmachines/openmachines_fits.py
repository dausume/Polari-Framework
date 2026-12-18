"""
@module openmachines.openmachines_fits

mpm-11 (arc mpm, using arc gdt's `tolerancing` classes): how the Bobcat-standard Quick Attach V3 goes together, as
TolSizeTolerance / TolFit / TolStack rows. Every nominal is a dimension of the two CAD files the wiki links (stored
shapes; male sha1 d8f088d2b8, female sha1 1c3da765c4). Neither file states a tolerance, a class or an intended fit.

mpm-13: Dustin declared ISO 2768-c as the general tolerance of this design (2026-12-17; OSE declares none). It is one
TolGeneralTolerance row, and every +/- taken from it names that row. It reaches only dimensions of parts that are MADE:
bought bolts and pins keep their maker's tolerance, which is not stated, and the spacing of the two modules is a place in
the assembly, not a dimension of a part (ISO 2768-1 clause 1). Those stay without one, so their checks stay unknown.

mpm-14: the hand lever turns on its pivot boss in a free-turning fit, H11/c11, the boss made smaller (Dustin 2026-12-17).
Seeded only when the tolerancing module is enabled.
"""
import json

PROV = 'mpm-11'
MALE = 'https://wiki.opensourceecology.org/wiki/File:Bobcat_QA_v3.fcstd'
FEMALE = 'https://wiki.opensourceecology.org/wiki/File:Bobcat-QA-female.FCStd'
NO_TOL = 'Nominal as drawn; the CAD states no tolerance.'
GENERAL_CLASS = 'c'
GENERAL = dict(
    name='ose:quick-attach-plate:general', display_name='Quick Attach: ISO 2768-c unless stated otherwise',
    scope='machine-project', scope_ref='ose:quick-attach-plate', iso2768=GENERAL_CLASS, capability_ref='',
    source_ref='design decision, Dustin 2026-12-17', basis='declared', is_prior=True, provenance_id='mpm-13',
    notes='Declared for our build; OSE\'s files state no tolerance. Holds for dimensions of made parts, as finished: stock '
          'used at its supplied size must also come within it. Not for bought hardware or welded assembly distances.')
#: the CAD bodies that are bought, not made (MachinePart kind 'purchased')
BOUGHT = ('Fusion002', 'Fusion', 'Cylinder004')
#: name -> (hole label, hole mm, where, shaft label, shaft mm, where, note)
FITS = {
    'wedge-pin-in-housing': ('pin housing tube bore', 31.75, 'Pocket001', 'wedge pin', 28.575, 'Pocket011', ''),
    'lever-on-plate-boss': ('hand lever pivot hole', 22.225, 'Pocket003', 'attach plate pivot boss', 22.225, 'Pocket014',
                            'Same nominal on both in the CAD.'),
    'pivot-1-in-lever': ('hand lever link hole', 25.4, 'Pocket003', 'Pivot 1 round end', 22.225, 'Pocket013', ''),
    'shoulder-bolt-in-boss': ('attach plate boss bore', 15.875, 'Pocket014', 'shoulder bolt shank', 15.875, 'Fusion002',
                              'Same nominal on both; a threaded joint would explain it, but no thread is stated.'),
    'spring-pin-in-wedge-pin': ('wedge pin cross hole', 9.525, 'Pocket011', 'spring pin', 9.525, 'Cylinder004',
                                'Same nominal on both, as drawn for a spring pin.'),
    'spring-bolt-in-pivot-1': ('Pivot 1 cross bore', 12.7, 'Pocket013', 'spring bolt shank', 12.7, 'Fusion',
                               'Same nominal on both.'),
}
#: fits somebody has decided: name -> classes, intent, who, why. They replace the general tolerance on those two sizes.
DECLARED_FITS = {
    'lever-on-plate-boss': dict(
        hole='H11', shaft='c11', intent='clearance', by='free-turning fit, pivot made smaller: Dustin 2026-12-17',
        why='H11/c11 is our choice, the loosest of H8/f7, H9/d9 and H11/c11: a loader works in dirt, and a seized lever is '
            'worse than a little play. Paint on the boss or in the hole uses up the play.'),
}
#: sizes somebody has decided to change from the CAD: the drawn value is kept beside the new one
DECLARED_SIZES = {
    'boss-step-length': dict(
        drawn_mm=12.7, mm=14.0, by='Dustin 2026-12-17',
        why='Drawn the same length as the lever is thick (12.7 mm), so at ISO 2768-c the lever could be 1 mm too thick '
            'and be clamped by the shoulder bolt. At 14 mm the bolt tightens on the step and the lever stays free. '
            'The CAD file is not changed. The shoulder bolt must reach 1.3 mm further: its length is not checked.'),
}
#: name -> (title, links (label, sign, nominal mm, file, full drawn dimension or None), note). Closing dimension = signed sum; it must stay >= 0.
STACKS = {
    'male-in-female:height': ('Quick Attach: play along the wall between the female\'s top lip and foot', (
        ('female: top-lip underside to foot upper face, along the wall', 1, 409.3916, FEMALE, 409.3916),
        ('male attach plate: wall height (Sketch distance)', -1, 403.225, MALE, 403.225)),
        'Angles (45 degree lip, 60 degree foot, the same in both files) are taken as exact, though class c lets them vary '
        'too: their share of the play is not worked out.'),
    'male-in-female:pin-to-slot-side': ('Quick Attach: side clearance of each wedge pin in its slot', (
        ('female: half the slot width (55.626)', 1, 27.813, FEMALE, 55.626),
        ('male: half the wedge pin diameter (28.575)', -1, 14.2875, MALE, 28.575),
        ('female: half the slot pitch (548.386)', -1, 274.193, FEMALE, 548.386),
        ('male: half the module spacing (533.4, as placed in the model)', 1, 266.7, MALE, None)),
        'Male centred in the female. The pins sit toward the inner edge of the slots: the two pitches differ by '
        '14.986 mm. The module spacing has no tolerance: nothing in the CAD says how the two modules are held apart.'),
    'lever-on-plate-boss:side-play': ('Quick Attach: room for the hand lever between the boss shoulder and the bolt head', (
        ('attach plate boss: length of the 22.225 mm step (drawn 12.7, made 14: %s)' % DECLARED_SIZES['boss-step-length']['by'],
         1, DECLARED_SIZES['boss-step-length']['mm'], MALE, DECLARED_SIZES['boss-step-length']['mm']),
        ('hand lever: plate thickness', -1, 12.7, MALE, 12.7)),
        'Drawn with no room at all (step 12.7, lever 12.7). A lever thicker than the step is clamped when the shoulder '
        'bolt is tightened (its 25.4 mm head overlaps the lever), so the step is made 14 mm. '
        + DECLARED_SIZES['boss-step-length']['why']),
}


def general_plus_minus(mm):
    """+/- mm of the declared general tolerance at a full drawn dimension; None when tolerancing is not installed"""
    try:
        from tolerancing.custom import iso2768
    except ImportError:
        return None
    r = iso2768.linear(mm, GENERAL_CLASS)
    return r['plus_minus_mm'] if r['ok'] else None


def _size_tol(mm, made):
    t = general_plus_minus(mm) if made else None
    if t is None:
        return dict(notes=NO_TOL if made else NO_TOL + ' Bought part: the general tolerance does not reach it.')
    um = '%g' % round(t * 1000, 3)
    return dict(upper_dev_um=um, lower_dev_um='-' + um, notes='Nominal as drawn. +/- %g mm is ISO 2768-%s at this size, '
                                                             'declared by %s.' % (t, GENERAL_CLASS, GENERAL['name']))


def _link_row(ref, sign, nominal, src, full):
    out = dict(ref=ref, sign=sign, nominal_mm=nominal, source=src)
    t = general_plus_minus(full) if full else None
    if t is not None:
        share = round(t * nominal / full, 6)          # half of a dimension moves by half of its tolerance
        out.update(plus_mm=share, minus_mm=share, tolerance_source=GENERAL['name'])
    return out


def fit_rows():
    """-> (TolSizeTolerance rows, TolFit rows, TolStack rows)"""
    sizes, fits, stacks = [], [], []
    for n, (hl, hd, ho, sl, sd, so, note) in FITS.items():
        refs, own = {}, DECLARED_FITS.get(n)
        for kind, label, d, obj in (('hole', hl, hd, ho), ('shaft', sl, sd, so)):
            refs[kind] = 'ose-qa-v3:%s:%s' % (n, kind)
            sizes.append(dict(name=refs[kind], display_name='Quick Attach V3: ' + label, feature_ref='', kind=kind,
                              nominal_mm=d, source_ref='%s#%s' % (MALE, obj), is_prior=True, provenance_id=PROV,
                              **(dict(tolerance_class=own[kind], notes='Nominal as drawn; %s declared: %s.' % (
                                  own[kind], own['by'])) if own else _size_tol(d, obj not in BOUGHT))))
        fits.append(dict(name='ose-qa-v3:' + n, display_name='Quick Attach V3: %s in %s' % (sl, hl),
                         hole_ref=refs['hole'], shaft_ref=refs['shaft'], intent=own['intent'] if own else '', is_prior=True, provenance_id=PROV,
                         notes=' '.join(x for x in ('Nominal clearance %g mm.' % round(hd - sd, 6), note,
                                                    '%s. %s' % (own['by'], own['why']) if own else
                                                    'No intended fit is stated.') if x)))
    for n, (title, links, note) in STACKS.items():
        stacks.append(dict(name='ose-qa-v3:' + n, display_name=title, method='worst-case', requirement_min_mm='0',
                           links_json=json.dumps([_link_row(*link) for link in links]),
                           is_prior=True, provenance_id=PROV,
                           notes='Nominal closing %g mm; the requirement is only that the parts go together (>= 0). %s %s'
                                 % (nominal_closing(n), note, 'The CAD states no tolerance; each +/- names the row '
                                                              'that declares it.')))
    return sizes, fits, stacks


def nominal_closing(stack):
    return round(sum(s * v for _r, s, v, _f, _full in STACKS[stack][1]), 6)


def fit_seed_pairs(by_name):
    """The pairs, or [] when tolerancing is not enabled on this instance (its classes would not exist)."""
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('tolerancing'):
            return []
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    sizes, fits, stacks = fit_rows()
    by = lambda c: by_name('tolerancing.tolerancing_basis:%s' % c)   # noqa: E731
    return [('TolGeneralTolerance', by('TolGeneralTolerance'), [GENERAL]),
            ('TolSizeTolerance', by('TolSizeTolerance'), sizes), ('TolFit', by('TolFit'), fits),
            ('TolStack', by('TolStack'), stacks)]
