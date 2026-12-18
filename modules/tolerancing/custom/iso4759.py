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
heads (k is a maximum only, clause 3.1.4.2 Figure 15), nuts, washers, grades B and C.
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
