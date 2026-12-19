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
    'iso4017': dict(grade='A', source='tolsrc:is-1364-2-2002', keys=('L',),
                    basis='IS 1364 (Part 2):2002 (= ISO 4017:1999) clause 1 (scope: product grade A for threads to '
                          'M24 and lengths to 10 d or 150 mm) and Table 1 (l min / max)'),
    'iso7046-1': dict(grade='A', source='tolsrc:is-7485-1-2005', keys=('L',),
                      basis='IS 7485 (Part 1):2005 (= ISO 7046-1:1994) clause 1 (scope: product grade A) and '
                            'Table 1 (l min / max)'),
    'iso4026': dict(grade='A', source='tolsrc:is-6094-1-2006', keys=('L',),
                    same_as={'thread_length': 'L'},  # threaded end to end: one dimension under two names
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


# ---- thread length of a socket head cap screw: IS 2269:2006 (= ISO 4762:2004) Table 1 and its footnote g ----
#: thread -> (pitch P, thread length b ref, the first nominal length the table gives l_s / l_g for). Shorter lengths
#: lie in the shaded area: "threaded to the head within 3 P". Below it l_g max = l nom - b and l_s min = l_g max - 5 P
#: (footnote g); the printed cells agree with the formulae (self-test). M1,6 has no l_s / l_g cell in its range.
CAP_THREAD = {
    'iso4762': dict(cite='IS 2269:2006 (= ISO 4762:2004) Table 1, footnote g', source='tolsrc:is-2269-2006', table={
        'M1.6': (0.35, 15, None), 'M2': (0.4, 16, 20), 'M2.5': (0.45, 17, 25), 'M3': (0.5, 18, 25),
        'M4': (0.7, 20, 30), 'M5': (0.8, 22, 30), 'M6': (1.0, 24, 35), 'M8': (1.25, 28, 40), 'M10': (1.5, 32, 45),
        'M12': (1.75, 36, 55)}),
}


def cap_thread_length(family, size, length, drawn=None):
    """limits of the threaded length of a cap screw of nominal length `length`, measured from the end of the screw.
    Shaded lengths: the unthreaded part under the head is at most 3 P, so the thread is L min - 3 P .. L max. Lengths
    with a shank: full thread at least L min - l_g max, thread with its run-out at most L max - l_s min. Clause
    3.1.4.5 of ISO 4759-1 gives b +2P/0 only where the product standard gives no l_s and l_g, so it is not used.
    `drawn` is the value the mech row carries; `inside` says whether it lies within the limits."""
    g = CAP_THREAD.get(family)
    if g is None:
        return dict(ok=False, verdict='unknown', why='no thread-length table read for family %r' % family)
    m = _M.match(str(size or ''))
    row = g['table'].get('M%g' % float(m.group(1))) if m else None
    if row is None:
        return dict(ok=False, verdict='unknown', why='%s is not a thread entered from %s' % (size, g['cite']))
    pitch, b, first = row
    ll = limits(family, 'L', float(length), size)
    if not ll['ok']:
        return ll
    if first is None or length < first:
        lo, hi, shank = ll['min_mm'] - 3 * pitch, ll['max_mm'], None
        how = 'threaded to the head within 3 P (P = %g mm): L min - 3 P .. L max' % pitch
    else:
        lg = float(length) - b
        ls = lg - 5 * pitch
        lo, hi, shank = ll['min_mm'] - lg, ll['max_mm'] - ls, dict(l_s_min_mm=round(ls, 6), l_g_max_mm=round(lg, 6))
        how = ('b ref %g mm, l_g max = %g mm, l_s min = %g mm: full thread at least L min - l_g max, thread with its '
               'run-out at most L max - l_s min' % (b, lg, ls))
    lo, hi = round(lo, 6), round(hi, 6)
    inside = None if drawn is None else bool(lo <= float(drawn) <= hi)
    return dict(ok=True, tolerance_class='l_s / l_g' if shank else '3 P', min_mm=lo, max_mm=hi, shank=shank,
                inside=inside, source=g['source'],
                basis='%s, %s; L is %s (%s .. %s mm)' % (g['cite'], how, ll['tolerance_class'], ll['min_mm'],
                                                         ll['max_mm']))


# ---- limits a product standard prints itself, per thread size ----
#: family -> drawn key -> (column holding the minimum, column holding the maximum) of that standard's Table 1, as
#: mech's variant row carries them (entered from the same table and cited there). None = the standard gives no such
#: limit: one-sided. 'thread' says how the threaded length is bounded: a = distance from the head to the first
#: full thread (a_min .. a_max, or only a_max), and whether L includes the head (then b = L - (k + a)).
PRINTED = {
    'iso4017': dict(source='tolsrc:is-1364-2-2002', cite='IS 1364 (Part 2):2002 (= ISO 4017:1999) Table 1, product '
                    'grade A', keys={'k': ('k_min', 'k_max'), 's': ('s_min', 's'), 'dw': ('dw', None)},
                    thread=dict(a_min='a_min', a_max='a_max', head_in_length=False)),
    'iso7046-1': dict(source='tolsrc:is-7485-1-2005', cite='IS 7485 (Part 1):2005 (= ISO 7046-1:1994) Table 1',
                      keys={'dk': ('dk_min', 'dk'), 'k': (None, 'k')},
                      thread=dict(a_min=None, a_max='a_max', head_in_length=True)),
}


def printed_limits(family, key, nominal, row):
    """limits of one drawn dimension that the product standard prints per thread size. `row` is the variant's own
    dims (the standard's Table 1 row). The drawn value must be the printed nominal it is compared with."""
    g = PRINTED.get(family)
    if g is None or key not in g['keys']:
        return dict(ok=False, verdict='unknown', why='%r of family %r has no printed limit entered' % (key, family))
    lo_k, hi_k = g['keys'][key]
    lo, hi = (row or {}).get(lo_k) if lo_k else None, (row or {}).get(hi_k) if hi_k else None
    if (lo_k and lo is None) or (hi_k and hi is None):
        return dict(ok=False, verdict='unknown', why='the row does not carry %s' % ' / '.join(filter(None, (lo_k, hi_k))))
    inside = (lo is None or lo <= nominal) and (hi is None or nominal <= hi)
    cls = 'min' if hi is None else ('max' if lo is None else 'min / max')
    return dict(ok=True, tolerance_class=cls, min_mm=lo, max_mm=hi, inside=inside, source=g['source'],
                basis='%s prints %s%s%s for this thread%s' % (
                    g['cite'], key, '' if lo is None else ' min %g mm' % lo, '' if hi is None else ' max %g mm' % hi,
                    '' if lo is not None and hi is not None else ' (one-sided: the standard gives no other limit)'))


def printed_thread_length(family, size, length, row, drawn=None):
    """limits of the threaded length of a screw threaded up to the head, from the standard's own distance a between
    the head and the first full thread. Without a minimum for a the answer is one-sided (a least thread only)."""
    g = PRINTED.get(family)
    if g is None:
        return dict(ok=False, verdict='unknown', why='no printed thread rule for family %r' % family)
    t, row = g['thread'], row or {}
    ll = limits(family, 'L', float(length), size)
    if not ll['ok']:
        return ll
    a_max, a_min = row.get(t['a_max']), row.get(t['a_min']) if t['a_min'] else None
    head = row.get('k') if t['head_in_length'] else 0
    if a_max is None or head is None:
        return dict(ok=False, verdict='unknown', why='the row does not carry a (and k) of %s' % g['cite'])
    lo = round(ll['min_mm'] - head - a_max, 6)
    hi = None if a_min is None else round(ll['max_mm'] - head - a_min, 6)
    inside = None if drawn is None else bool(lo <= float(drawn) and (hi is None or float(drawn) <= hi))
    return dict(ok=True, tolerance_class='a', min_mm=lo, max_mm=hi, inside=inside, source=g['source'],
                basis='%s: threaded up to the head, the first full thread at most a = %g mm from it%s%s; L is %s '
                      '(%s .. %s mm)' % (g['cite'], a_max, '' if a_min is None else ' and at least %g mm' % a_min,
                                         '; L includes the head (k %g mm), so b = L - (k + a)' % head if head else '',
                                         ll['tolerance_class'], ll['min_mm'], ll['max_mm']))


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


# ---- hexagon nuts: minimum bearing-face diameter d_w, read from each product standard's Table 1 (preferred threads) ----
_NUT_SIZES = ('M1.6', 'M2', 'M2.5', 'M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12', 'M16', 'M20', 'M24', 'M30', 'M36',
              'M42', 'M48', 'M56', 'M64')
_DW_4032 = (2.4, 3.1, 4.1, 4.6, 5.9, 6.9, 8.9, 11.6, 14.6, 16.6, 22.5, 27.7, 33.3, 42.8, 51.1, 60, 69.5, 78.7, 88.2)
#: as printed: ISO 4035 gives 33.2 at M24 where ISO 4032 gives 33.3
_DW_4035 = (2.4, 3.1, 4.1, 4.6, 5.9, 6.9, 8.9, 11.6, 14.6, 16.6, 22.5, 27.7, 33.2, 42.8, 51.1, 60, 69.5, 78.7, 88.2)
#: Table 2, non-preferred threads. As printed: M3.5 is 5 in ISO 4032 and 5.1 in ISO 4035
_NUT_SIZES_2 = ('M3.5', 'M14', 'M18', 'M22', 'M27', 'M33', 'M39', 'M45', 'M52', 'M60')
_DW2_4032 = (5, 19.6, 24.9, 31.4, 38, 46.6, 55.9, 64.7, 74.2, 83.4)
_DW2_4035 = (5.1, 19.6, 24.9, 31.4, 38, 46.6, 55.9, 64.7, 74.2, 83.4)
NUT_DW_MIN = {
    'iso4032': dict(source='tolsrc:is-1364-3-2002', cite='IS 1364 (Part 3):2002 (= ISO 4032:1999) Tables 1 and 2',
                    table=dict(list(zip(_NUT_SIZES, _DW_4032)) + list(zip(_NUT_SIZES_2, _DW2_4032)))),
    'iso4035': dict(source='tolsrc:is-1364-4-2003', cite='IS 1364 (Part 4):2003 (= ISO 4035:1999) Tables 1 and 2',
                    table=dict(list(zip(_NUT_SIZES, _DW_4035)) + list(zip(_NUT_SIZES_2, _DW2_4035)))),
}


def nut_bearing_face(family, size, held=None):
    """the standard's minimum bearing-face diameter d_w of a hexagon nut: a one-sided limit (no maximum is given).
    Preferred (Table 1) and non-preferred (Table 2) threads are entered. `held` is the value the mech row
    carries (a drawing size from the FreeCAD fasteners table): where it is above the minimum, a bearing-pressure check
    that uses it is optimistic, and the answer says by how much."""
    g = NUT_DW_MIN.get(family)
    if g is None:
        return dict(ok=False, verdict='unknown', why='no bearing-face table read for nut family %r' % family)
    lo = g['table'].get(size)
    if lo is None:
        return dict(ok=False, verdict='unknown', why='%s is not a thread of %s' % (size, g['cite']))
    over = None if held is None else round(float(held) - lo, 6)
    note = '' if not over or over <= 0 else ('; the held drawing value %g mm is %g mm above this minimum, so use the '
                                             'minimum for bearing pressure' % (held, over))
    return dict(ok=True, tolerance_class='min', min_mm=lo, max_mm=None, held_over_min_mm=over, source=g['source'],
                basis='d_w min %g mm for %s, %s (one-sided: no maximum)%s' % (lo, size, g['cite'], note))


def washer_least_material(family, d1_min, d2_max, h):
    """the least bearing ring a grade A plain washer may have: the largest hole (d1 H13 to 4 mm thick, H14 above:
    Table 1 clause 3.1) and the smallest outside diameter (clause 3.2). -> dict(ok, d1_max_mm, d2_min_mm, basis)."""
    if family not in GRADED_WASHERS:
        return dict(ok=False, verdict='unknown', why='no product grade read for washer family %r' % family)
    if not (d1_min and d2_max and h):
        return dict(ok=False, verdict='unknown', why='the washer hole, outside diameter or thickness is not read')
    hole_cls = 'H13' if h <= 4 else 'H14'
    hole, outer = iso286.limits(float(d1_min), hole_cls), washer_limits(family, 'd2', float(d2_max), float(h))
    if not (hole.get('ok') and outer.get('ok')):
        return dict(ok=False, verdict='unknown', why=hole.get('why') or outer.get('why', ''))
    return dict(ok=True, d1_max_mm=hole['max_mm'], d2_min_mm=outer['min_mm'], source=WASHER_SOURCE,
                basis='grade A washer at least material: hole %s -> %g mm, outside diameter %s -> %g mm (%s)'
                % (hole_cls, hole['max_mm'], outer['tolerance_class'], outer['min_mm'], WASHER_CITE))
