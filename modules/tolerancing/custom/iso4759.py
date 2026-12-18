"""
@module tolerancing.custom.iso4759

Tolerances of bolts and screws by product grade: IS 1367 (Part 2):2002 (= ISO 4759-1:2000). gdt-13.

Only what was read from the open copy is here, and only product grade A, for the features mech's screw rows draw:
  head diameter d_k    h13   clause 3.1.4.1, Figure 12 (plain heads; knurled heads are +/- IT13 and are not applied:
                             the catalogue's d_k is the plain-head maximum)
  head height k        h13 up to M5, h14 above M5        clause 3.1.4.2, Figure 14
  length l             js15                              clause 3.1.4.4, Figure 20
The classes are turned into limits by iso286 (IS 919). A family is graded only when its own product standard was read
and says so: GRADED. Not here: thread length (b +2P / 0 holds only where l_s and l_g are not specified), countersunk
heads (k is a maximum only, clause 3.1.4.2 Figure 15), nuts, grades B and C.
Plain washers of grade A are at the end of this file (IS 15274 = ISO 4759-3).
One cell to know: IS 6094-1 Table 1 prints l = 2 as 1.8 .. 2.3, where js15 gives 1.8 .. 2.2; every other length of
that table (2.5 to 35) is js15 exactly. mech holds no 2 mm set screw; a 2 mm length here follows the class.
"""
import re

from tolerancing.custom import iso286

CITE = 'IS 1367 (Part 2):2002 (= ISO 4759-1:2000)'
SOURCE = 'tolsrc:is-1367-2-2002'
#: family -> the product standard that assigns its grade (read, with the place it says so)
GRADED = {
    'iso4762': dict(grade='A', source='tolsrc:is-2269-2006',
                    basis='IS 2269:2006 (= ISO 4762:2004) clause 1 (scope: product grade A) and Table 2 '
                          '(tolerances: product grade A, ISO 4759-1)'),
    'iso4026': dict(grade='A', source='tolsrc:is-6094-1-2006', keys=('L',),
                    basis='IS 6094 (Part 1):2006 (= ISO 4026:2003) clause 1 (scope: product grade A)'),
}
_M = re.compile(r'^M(\d+(?:\.\d+)?)')


def thread_d(text):
    m = _M.match(str(text or ''))
    return float(m.group(1)) if m else None


def tolerance_class(key, d):
    """(ISO 286 class, clause) of one drawn dimension of a grade A screw, or (None, why)"""
    if key == 'dk':
        return 'h13', 'clause 3.1.4.1 (head diameter, plain head)'
    if key == 'k':
        if d is None:
            return None, 'head height needs the thread size (h13 up to M5, h14 above): not read from this row'
        return ('h13' if d <= 5 else 'h14'), 'clause 3.1.4.2 (head height: h13 up to M5, h14 above M5)'
    if key == 'L':
        return 'js15', 'clause 3.1.4.4 (length)'
    return None, 'product grade A gives no tolerance here for %r (not read, or it applies only conditionally)' % key


def limits(family, key, nominal, thread):
    """limits of one drawn dimension of a graded family: dict ok / min_mm / max_mm / tolerance_class / basis"""
    g = GRADED.get(family)
    if g is None:
        return dict(ok=False, verdict='unknown', why='no product grade read for family %r' % family)
    if key not in g.get('keys', ('dk', 'k', 'L')):
        return dict(ok=False, verdict='unknown', why='%r is not a toleranced dimension of family %r here' % (key, family))
    cls, where = tolerance_class(key, thread_d(thread))
    if cls is None:
        return dict(ok=False, verdict='unknown', why=where)
    lim = iso286.limits(nominal, cls)
    if not lim.get('ok'):
        return dict(ok=False, verdict='unknown', why='%s %s: %s' % (cls, where, lim.get('why', '')))
    return dict(ok=True, tolerance_class=cls, min_mm=lim['min_mm'], max_mm=lim['max_mm'], grade=g['grade'],
                basis='product grade %s by %s; %s %s of %s (%s)' % (g['grade'], g['basis'], cls, where, CITE,
                                                                   lim['basis']),
                source=SOURCE, product_source=g['source'])


# ---- plain washers: IS 15274:2003 (= ISO 4759-3:2000) Table 1, product grade A ----
WASHER_CITE = 'IS 15274:2003 (= ISO 4759-3:2000) Table 1'
WASHER_SOURCE = 'tolsrc:is-15274-2003'
#: thickness h: (h upper bound mm, +/- mm), clause 3.3, product grade A
WASHER_THICKNESS_A = ((0.5, 0.05), (1.0, 0.1), (2.5, 0.2), (4.0, 0.3), (6.0, 0.6), (10.0, 1.0), (20.0, 1.2))
#: family -> where its grade was read. The washer product standards themselves are not held: the grade is in their
#: titles as the ISO catalogue records them, and mech's held h_max agrees with grade A for every size (self-test).
GRADED_WASHERS = {
    'iso7089': dict(grade='A', basis='ISO 7089:2000 is titled "Plain washers - Normal series - Product grade A" '
                                     '(ISO catalogue record; the standard itself is not held)'),
    'iso7093': dict(grade='A', basis='ISO 7093-1:2000 is titled "Plain washers - Large series - Part 1: Product '
                                     'grade A" (ISO catalogue record; the standard itself is not held)'),
}


def washer_limits(family, key, nominal, h):
    """limits of a grade A plain washer's outside diameter d2 (h14 to 4 mm thick, h15 above: clause 3.2) or thickness
    h (+/- by Table 1 clause 3.3). The hole d1 is left to the size rules that already own it."""
    g = GRADED_WASHERS.get(family)
    if g is None:
        return dict(ok=False, verdict='unknown', why='no product grade read for washer family %r' % family)
    if h is None or h <= 0:
        return dict(ok=False, verdict='unknown', why='the washer thickness is not read from this row')
    if key == 'd2':
        cls = 'h14' if h <= 4 else 'h15'
        lim = iso286.limits(nominal, cls)
        if not lim.get('ok'):
            return dict(ok=False, verdict='unknown', why='%s: %s' % (cls, lim.get('why', '')))
        return dict(ok=True, tolerance_class=cls, min_mm=lim['min_mm'], max_mm=lim['max_mm'], grade='A',
                    source=WASHER_SOURCE, basis='product grade A (%s); outside diameter %s for a %g mm thick washer, '
                    'clause 3.2 of %s (%s)' % (g['basis'], cls, h, WASHER_CITE, lim['basis']))
    if key == 'h':
        t = next((pm for top, pm in WASHER_THICKNESS_A if nominal <= top), None)
        if t is None:
            return dict(ok=False, verdict='unknown', why='thickness %g mm is beyond Table 1 (20 mm)' % nominal)
        return dict(ok=True, tolerance_class='+/- %g' % t, plus_minus_mm=t, min_mm=round(nominal - t, 6),
                    max_mm=round(nominal + t, 6), grade='A', source=WASHER_SOURCE,
                    basis='product grade A (%s); thickness +/- %g mm, clause 3.3 of %s' % (g['basis'], t, WASHER_CITE))
    return dict(ok=False, verdict='unknown', why='%r is not a washer dimension toleranced here' % key)
