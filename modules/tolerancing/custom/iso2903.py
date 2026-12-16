"""
@module tolerancing.custom.iso2903

ISO metric trapezoidal threads (Tr) by IS 7008-4 (= ISO 2903) and the basic profile of IS 7008-1 (= ISO 2901):
  d2 = D2 = d - 0.5 P,  D1 = d - P,  d3 = d - 2 (0.5 P + a_c),  D4 = d + 2 a_c.
Bolt: major d .. d - T_d; pitch and minor take the position's es (Table 1, also for d3). Nut: D2, D1 from H (EI 0),
D4 min only. Multi-start threads enlarge T_D2 / T_d2 by Table 10 only.

  parse('Tr8x8(P2)-7e' | 'Tr8x2')      -> d, lead, pitch, starts, class
  limits(designation, internal, starts, engagement_mm, quality)
A designation with no class takes the class clause 11 recommends for general use - medium, group N when the
engagement is unknown (7H / 7e) - and the answer says that this is the standard's recommendation, assumed.
"""
import re

from tolerancing.custom import iso2903_data as T

_TR = re.compile(r'^Tr(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)(?:\(P(\d+(?:\.\d+)?)\))?(?:-(\d)([HceCE]))?$')


def parse(designation, starts=None):
    m = _TR.match(str(designation or '').replace(' ', ''))
    if not m:
        return None
    d, lead = float(m.group(1)), float(m.group(2))
    pitch = float(m.group(3)) if m.group(3) else None
    if pitch is None:
        n = int(starts or 1)
        pitch = lead / n
    else:
        n = int(round(lead / pitch))
    cls = (m.group(4) + m.group(5)) if m.group(4) else ''
    return dict(d=d, lead=lead, pitch=pitch, starts=n, tolerance_class=cls)


def _range(d):
    return next((i for i, (lo, hi) in enumerate(T.RANGES) if lo < d <= hi), None)


def _factor(n):
    return T.STARTS_FACTOR.get(n, T.STARTS_FACTOR_5_UP if n >= 5 else 1.0)


def limits(designation, internal=None, starts=None, engagement_mm=None, quality='medium'):
    p = parse(designation, starts)
    if p is None:
        return dict(ok=False, verdict='refused', why='not an ISO trapezoidal designation: %r' % designation)
    d, P, n, cls = p['d'], p['pitch'], p['starts'], p['tolerance_class']
    if cls:
        internal = cls[-1].isupper() if internal is None else internal
    if internal is None:
        return dict(ok=False, verdict='refused', why='say whether the thread is internal (nut) or external (bolt)')
    i = _range(d)
    if i is None or P not in T.FUNDAMENTAL or P not in T.TD2[i]:
        return dict(ok=False, verdict='refused', why='Tr%g x P%g is outside the restated tables (5.6 < d <= 45, '
                                                     'the pitches each range lists)' % (d, P))
    n_lo, n_hi = T.ENGAGEMENT[i][P]
    group = 'N' if engagement_mm is None else ('L' if engagement_mm > n_hi else 'N')
    assumed = ''
    if not cls:
        nut, bolt = T.RECOMMENDED[(quality, group)]
        cls = nut if internal else bolt
        assumed = ('no class stated: %s, the %s / group %s class IS 7008-4 clause 11 recommends (Tables 8-9)%s'
                   % (cls, quality, group, '; engagement unknown, so N as clause 11 says' if engagement_mm is None
                      else ''))
    grade, pos = int(cls[0]), cls[1]
    if internal != pos.isupper():
        return dict(ok=False, verdict='refused', why='%s is a %s class' % (cls, 'nut' if pos.isupper() else 'bolt'))
    ac = T.AC[P]
    basic = dict(d2=round(d - 0.5 * P, 4), D1=round(d - P, 4), d3=round(d - 2 * (0.5 * P + ac), 4),
                 D4=round(d + 2 * ac, 4))
    f, um = _factor(n), 0.001
    if internal:
        if grade not in (7, 8, 9):
            return dict(ok=False, verdict='refused', why='nut pitch diameter grades are 7, 8, 9 (Table 6)')
        td2 = T.TD2[i][P][grade - 7] * f
        lim = dict(D4_min=basic['D4'], D2_min=basic['d2'], D2_max=round(basic['d2'] + td2 * um, 4),
                   D1_min=basic['D1'], D1_max=round(basic['D1'] + T.TD1[P] * um, 4))
        dev = dict(EI=0, TD2=round(td2, 1), TD1=T.TD1[P])
    else:
        if pos not in 'ce' or grade not in (7, 8, 9):
            return dict(ok=False, verdict='refused',
                        why='bolt classes are c / e with grades 7, 8, 9 (Table 5 has no grade 6 for d3)')
        es = T.FUNDAMENTAL[P][0 if pos == 'c' else 1]
        td2 = T.TD2_BOLT[i][P][grade - 6] * f
        td3 = T.TD3[i][P][(0 if pos == 'c' else 3) + grade - 7]
        lim = dict(d_max=d, d_min=round(d - T.TD[P] * um, 4), d2_max=round(basic['d2'] + es * um, 4),
                   d2_min=round(basic['d2'] + (es - td2) * um, 4), d3_max=round(basic['d3'] + es * um, 4),
                   d3_min=round(basic['d3'] + (es - td3) * um, 4))
        dev = dict(es=es, Td=T.TD[P], Td2=round(td2, 1), Td3=td3)
    return dict(ok=True, kind='internal' if internal else 'external', d=d, pitch=P, lead=p['lead'], starts=n,
                tolerance_class=cls, class_designated=not assumed, group=group, basic_mm=basic, limits_mm=lim,
                deviations_um=dev, starts_factor=f, assumed=assumed, units='mm',
                basis=T.CITE + ('; Table 10 multiple-start factor %g on T_D2 / T_d2' % f if n > 1 else ''),
                source=T.SOURCE_4)


def formula_es(P, pos):
    """IS 7008-4 clause 13.1, the cross-check (the tables are what is used)."""
    if pos == 'c':
        return -(125 + 11 * P) if P <= 2 else -(5 + 94.12 * P ** 0.5)
    return -(50 + 11 * P) if P <= 3 else -47.49 * P ** 0.5
