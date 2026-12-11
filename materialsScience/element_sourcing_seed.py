"""
@module materialsScience.element_sourcing_seed

The ruled element tiers (Dustin 2026-12-10, D-orl-24; OPEN_ROUTES_LOCALIZABILITY_PLAN §6). Each abundance note quotes
the cited continental-crust value (CRC Handbook 97th ed., 2016-2017; the ElementAvailabilityMetric rows hold it). Every
ruling agrees with the 30 ppm cutoff ruled later (D-orl-25), except Mo, which is ruled stricter: too rare to use.
"""
from materialsScience.element_sourcing import PROV

WHEN = '2026-12-10'
SRC = 'Dustin, conversation %s (D-orl-24)' % WHEN
CRC = ' crustal (CRC Handbook 97th ed., 2016-2017)'
R_MO = '"let\'s try to treat molybdenum as too rare to use"'
R_PSEUDO = ('"Lithium and Cobalt we can find other ways to refine and source but if they are not abundant to that extent '
            'everywhere we should categorize them as pseudo-abundant and focus on recycling capabilities and commercial routes"')
R_LOCAL = ('"Copper Nickel and Chromium seem abundant enough to treat as localizable, complexity of refinement is not '
           'something I am concerned about it we can overcome those"')


def _t(symbol, tier, ruling, note, decision='D-orl-24', notes=''):
    return dict(name='tier:%s' % symbol, symbol=symbol, tier=tier, ruling=ruling, ruled=WHEN, decision_ref=decision,
                abundance_note=note, basis='ruling', source=SRC if decision == 'D-orl-24' else
                'Dustin 2026-12-08 (D-orl-22), folded into the pseudo-abundant tier by D-orl-24', is_prior=True,
                provenance_id=PROV, notes=notes)


SEED_ELEMENT_TIERS = [
    _t('Mo', 'too-rare-to-use', R_MO, '1.2 ppm' + CRC,
       notes='316 / 316L (Mo 2-3 %) fall out; 440C only from Mo-free heats (its Mo is optional, <= 0.75 %)'),
    _t('Li', 'pseudo-abundant', R_PSEUDO, '20 ppm' + CRC),
    _t('Co', 'pseudo-abundant', R_PSEUDO, '25 ppm' + CRC),
    _t('Ga', 'pseudo-abundant', 'rare materials get commercial + recycled origins only (D-orl-22)', '19 ppm' + CRC,
       decision='D-orl-22', notes='D-orl-22 named Li, Co, Ga; D-orl-24 renamed that treatment pseudo-abundant'),
    _t('Cu', 'localizable', R_LOCAL, '60 ppm' + CRC),
    _t('Ni', 'localizable', R_LOCAL, '84 ppm' + CRC),
    _t('Cr', 'localizable', R_LOCAL, '102 ppm' + CRC,
       notes='supersedes D-orl-23\'s lithium-like handling of chromium; the chromite -> ferrochrome route is a gap to close'),
]
