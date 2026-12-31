"""
@module shelving.custom.scale_transfer

What tests made for bridges and buildings can say about a shelf, and what not (from the document Dustin brought 2026-12-30, "Cross-Scale Material and Structural Model Transfer"; checked against the papers).
A strength is never scaled down by itself: a test is compared with our part first, and each way in which they differ is named.

  SOURCES                      published tests, with sizes, results and how far they were read
  transfer(source, part)       -> dict(carries [words], differs [words], strength_usable): what may be taken over
  least_thickness(grain_mm)    a slab at least three times as thick as its largest grain (US Army training manual EN5466, public domain; the same in ACI 318-19, 26.4.2.1)
  beam(...)                    a plain shelf on two supports: stress, sag, own weight (the document's formulas)
  size_fit(bars)               our OWN bars of three thicknesses or more -> strength of a thick one and how it changes with thickness

SMALLER IS NOT SIMPLY STRONGER. The same mix in Le Chi and Louda 2019: a prism 40 thick on a 100 span broke at 11.08 MPa, a plate 20 thick and 180 wide on a 300 span at 5.77. The thinner one bore half. The law
sigma = B ft / sqrt(1 + D/D0) is for parts of one shape that hold a large crack or notch when they fail. For uncracked beams Bazant and Li (1995) have another: what a beam bears beyond the plain
pulling strength falls as one over its depth. size_fit uses that one, on our own bars only. mm, MPa, kg, N; pure.
"""
G = 9.80665

#: read: 'whole' | 'part' | 'abstract'. first_crack / most in MPa of bending as if uncracked; scatter = the range or deviation the paper shows. None = not stated or not read
SOURCES = (
    dict(name='source-le-chi-2019-prism', label='Plain geopolymer mortar, prism 40 x 40', cite='Le Chi and Louda 2019, Int. J. Eng. Technol. 11(1), 10.7763/IJET.2019.V11.1115', read='whole', material='geopolymer mortar, metakaolin', reinforcement='',
         thick=40.0, wide=40.0, span=100.0, loading='three points', grain=1.25, notched=False, first_crack=11.08, most=11.08, scatter='+- 0.48, 5 bars at 28 days', teaches='the usual small test bar; do not take its figure for a thin wide plate'),
    dict(name='source-le-chi-2019-plate', label='Plain geopolymer mortar, plate 20 thick', cite='Le Chi and Louda 2019, Int. J. Eng. Technol. 11(1), 10.7763/IJET.2019.V11.1115', read='whole', material='geopolymer mortar, metakaolin', reinforcement='',
         thick=20.0, wide=180.0, span=300.0, loading='four points', grain=1.25, notched=False, first_crack=5.77, most=5.77, scatter='3 plates, bar in the figure about 4.4 to 7.2', teaches='the same mix as a thin wide plate bears half of what the small bar does'),
    dict(name='source-le-chi-2019-basalt', label='The plate with two layers of basalt mesh 12 x 16', cite='Le Chi and Louda 2019, Int. J. Eng. Technol. 11(1), 10.7763/IJET.2019.V11.1115', read='whole', material='geopolymer mortar, metakaolin', reinforcement='basalt mesh, 2 layers',
         thick=20.0, wide=180.0, span=300.0, loading='four points', grain=1.25, notched=False, first_crack=None, most=7.31, scatter='3 plates', teaches='so little basalt does not make it much stronger; it holds the pieces together after the crack, one crack that opens wide'),
    dict(name='source-le-chi-2019-carbon', label='The plate with two layers of carbon mesh 12 x 16', cite='Le Chi and Louda 2019, Int. J. Eng. Technol. 11(1), 10.7763/IJET.2019.V11.1115', read='whole', material='geopolymer mortar, metakaolin', reinforcement='carbon mesh, 2 layers',
         thick=20.0, wide=180.0, span=300.0, loading='four points', grain=1.25, notched=False, first_crack=8.59, most=38.87, scatter='3 plates', teaches='enough strong mesh gives many fine cracks and several times the load, but the first crack comes early all the same'),
    dict(name='source-salento-2025-beams', label='Steel-reinforced geopolymer beams against cement beams', cite='Eng. Struct. 330 (2025) 119859, S0141029625002494', read='abstract', material='geopolymer concrete', reinforcement='steel bars', thick=None, wide=None, span=None, loading='four points', grain=None,
         notched=False, first_crack=None, most=None, scatter='2 beams and 1 of cement', teaches='9 to 14 % more load in the end than cement, yet cracks at moments up to 34 % lower: strongest is not first to stay whole'),
    dict(name='source-size-effect-2026', label='Size effect on geopolymer concrete', cite='Cem. Concr. Res. 2026, S0008884626002255', read='abstract', material='geopolymer concrete', reinforcement='', thick=None, wide=None, span=None, loading='', grain=None, notched=None, first_crack=None,
         most=None, scatter='', teaches='strength changes with size, more so with more slag, more aggregate and deeper notches; pores from casting matter'),
)


def least_thickness(grain_mm):
    if grain_mm <= 0:
        raise ValueError('least_thickness: a grain above 0')
    return 3.0 * grain_mm


def transfer(source, part):
    """part: dict(thick, wide, span, grain, reinforcement, notched). Within a fifth counts as alike."""
    differs = []
    for key, word in (('thick', 'thickness'), ('wide', 'width'), ('span', 'span'), ('grain', 'largest grain')):
        a, b = source[key], part[key]
        if a is None:
            differs.append('%s not known for the test' % word)
        elif abs(a - b) > 0.2 * max(a, b):
            differs.append('%s: tested %g mm, ours %g mm' % (word, a, b))
    if source['thick'] and source['span']:
        a, b = source['span'] / source['thick'], part['span'] / part['thick']
        if abs(a - b) > 0.2 * max(a, b):
            differs.append('span to thickness: tested %.1f, ours %.1f' % (a, b))
    if bool(source['reinforcement']) != bool(part['reinforcement']) or (source['reinforcement'] and source['reinforcement'] != part['reinforcement']):
        differs.append('reinforcement: tested %s, ours %s' % (source['reinforcement'] or 'none', part['reinforcement'] or 'none'))
    if source['notched'] != part['notched']:
        differs.append('a notch in one and not in the other, or not known')
    if source['read'] != 'whole':
        differs.append('only read in %s' % source['read'])
    carries = ['how it fails: %s' % source['teaches']]
    usable = not differs and source['first_crack'] is not None
    if usable:
        carries.append('first crack at %.2f MPa, for a first design; our own bars decide' % source['first_crack'])
    return dict(carries=carries, differs=differs, strength_usable=usable)


def beam(load_kg, span, wide, thick, e_mpa, kg_m3):
    own = wide * thick * span * kg_m3 * 1e-9
    w = (load_kg + own) * G
    return dict(own_kg=own, stress_mpa=3.0 * w * span / (4.0 * wide * thick ** 2), sag_mm=5.0 * w * span ** 3 / (384.0 * e_mpa * wide * thick ** 3 / 12.0))


def size_fit(bars):
    """bars: [(thickness, bending strength)] of ONE mix, shape and way of testing, uncracked. Least squares of strength on 1/thickness -> dict(thick_mpa, layer_mm, at: a function of the thickness, only inside
    the range tested)"""
    ts = sorted({t for t, _ in bars})
    if len(ts) < 3 or min(ts) <= 0:
        raise ValueError('size_fit: bars of three thicknesses or more')
    xs, ys = [1.0 / t for t, _ in bars], [s for _, s in bars]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    base = my - slope * mx

    def at(t):
        if not ts[0] <= t <= ts[-1]:
            raise ValueError('size_fit: %g mm lies outside the bars tested, %g to %g mm' % (t, ts[0], ts[-1]))
        return base + slope / t
    return dict(thick_mpa=base, layer_mm=slope / base if base else None, smaller_is_stronger=slope > 0, at=at)
