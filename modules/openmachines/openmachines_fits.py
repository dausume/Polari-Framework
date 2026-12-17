"""
@module openmachines.openmachines_fits

mpm-11 (arc mpm, using arc gdt's `tolerancing` classes): how the Bobcat-standard Quick Attach V3 goes together, as
TolSizeTolerance / TolFit / TolStack rows. Every nominal is a dimension of the two CAD files the wiki links (stored
shapes; male sha1 d8f088d2b8, female sha1 1c3da765c4). Neither file states a tolerance, a class or an intended fit, so
the rows carry none: tolerancing answers 'unknown' for them until someone declares one (its rule: a tolerance is a
declaration, never inferred). Seeded only when the tolerancing module is enabled.
"""
import json

PROV = 'mpm-11'
MALE = 'https://wiki.opensourceecology.org/wiki/File:Bobcat_QA_v3.fcstd'
FEMALE = 'https://wiki.opensourceecology.org/wiki/File:Bobcat-QA-female.FCStd'
NO_TOL = 'Nominal as drawn; the CAD states no tolerance.'
#: name -> (hole label, hole mm, where, shaft label, shaft mm, where, note)
FITS = {
    'wedge-pin-in-housing': ('pin housing tube bore', 31.75, 'Pocket001', 'wedge pin', 28.575, 'Pocket011', ''),
    'lever-on-plate-boss': ('hand lever pivot hole', 22.225, 'Pocket003', 'attach plate pivot boss', 22.225, 'Pocket014',
                            'Same nominal on both: whether the lever turns depends wholly on the tolerances.'),
    'pivot-1-in-lever': ('hand lever link hole', 25.4, 'Pocket003', 'Pivot 1 round end', 22.225, 'Pocket013', ''),
    'shoulder-bolt-in-boss': ('attach plate boss bore', 15.875, 'Pocket014', 'shoulder bolt shank', 15.875, 'Fusion002',
                              'Same nominal on both; a threaded joint would explain it, but no thread is stated.'),
    'spring-pin-in-wedge-pin': ('wedge pin cross hole', 9.525, 'Pocket011', 'spring pin', 9.525, 'Cylinder004',
                                'Same nominal on both, as drawn for a spring pin.'),
    'spring-bolt-in-pivot-1': ('Pivot 1 cross bore', 12.7, 'Pocket013', 'spring bolt shank', 12.7, 'Fusion',
                               'Same nominal on both.'),
}
#: name -> (title, links (label, sign, nominal mm, file), note). Closing dimension = signed sum; it must stay >= 0.
STACKS = {
    'male-in-female:height': ('Quick Attach: play along the wall between the female\'s top lip and foot', (
        ('female: top-lip underside to foot upper face, along the wall', 1, 409.3916, FEMALE),
        ('male attach plate: wall height (Sketch distance)', -1, 403.225, MALE)),
        'Angles (45 degree lip, 60 degree foot, the same in both files) are taken as exact.'),
    'male-in-female:pin-to-slot-side': ('Quick Attach: side clearance of each wedge pin in its slot', (
        ('female: half the slot width (55.626)', 1, 27.813, FEMALE),
        ('male: half the wedge pin diameter (28.575)', -1, 14.2875, MALE),
        ('female: half the slot pitch (548.386)', -1, 274.193, FEMALE),
        ('male: half the module spacing (533.4, as placed in the model)', 1, 266.7, MALE)),
        'Male centred in the female. The pins sit toward the inner edge of the slots: the two pitches differ by '
        '14.986 mm.'),
}


def fit_rows():
    """-> (TolSizeTolerance rows, TolFit rows, TolStack rows)"""
    sizes, fits, stacks = [], [], []
    for n, (hl, hd, ho, sl, sd, so, note) in FITS.items():
        refs = {}
        for kind, label, d, obj in (('hole', hl, hd, ho), ('shaft', sl, sd, so)):
            refs[kind] = 'ose-qa-v3:%s:%s' % (n, kind)
            sizes.append(dict(name=refs[kind], display_name='Quick Attach V3: ' + label, feature_ref='', kind=kind,
                              nominal_mm=d, source_ref='%s#%s' % (MALE, obj), is_prior=True, provenance_id=PROV,
                              notes=NO_TOL))
        fits.append(dict(name='ose-qa-v3:' + n, display_name='Quick Attach V3: %s in %s' % (sl, hl),
                         hole_ref=refs['hole'], shaft_ref=refs['shaft'], intent='', is_prior=True, provenance_id=PROV,
                         notes=' '.join(x for x in ('Nominal clearance %g mm.' % round(hd - sd, 6), note,
                                                    'No intended fit is stated.') if x)))
    for n, (title, links, note) in STACKS.items():
        stacks.append(dict(name='ose-qa-v3:' + n, display_name=title, method='worst-case', requirement_min_mm='0',
                           links_json=json.dumps([dict(ref=r, sign=s, nominal_mm=v, source=src) for r, s, v, src in links]),
                           is_prior=True, provenance_id=PROV,
                           notes='Nominal closing %g mm; the requirement is only that the parts go together (>= 0). %s %s'
                                 % (nominal_closing(n), note, 'No link has a tolerance in the CAD.')))
    return sizes, fits, stacks


def nominal_closing(stack):
    return round(sum(s * v for _r, s, v, _f in STACKS[stack][1]), 6)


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
    return [('TolSizeTolerance', by('TolSizeTolerance'), sizes), ('TolFit', by('TolFit'), fits),
            ('TolStack', by('TolStack'), stacks)]
