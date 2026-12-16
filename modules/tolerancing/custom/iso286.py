"""
@module tolerancing.custom.iso286

Limits of size from an ISO tolerance class (H7, g6, js6, K7 ...), metric, from the published IS 919-1:1993 tables
(iso286_data) and the hole rule of its Annex A.4.2. The Annex A formulae are here too, as the cross-check the selftest
runs against the tables - never as a silent substitute for a table value.

  standard_tolerance(nominal_mm, grade)   -> IT in micrometres (IT1..IT18, up to 3 150 mm)
  limits(nominal_mm, tolerance_class)     -> {ok, upper_dev_um, lower_dev_um, max_mm, min_mm, basis} or {ok False, why}
  it_formula / shaft_formula              -> Annex A formula values (rounded per Tables 8 / 10)

Supported letters (up to 500 mm): shafts c d e f g h js k m n p r s, holes C D E F G H JS K M N P R S.
j / J have no formula and their table is not restated here; other letters are refused with the reason.
"""
import math
import re

from tolerancing.custom import iso286_data as T

_CLASS = re.compile(r'^([A-Za-z]{1,2})(\d{1,2})$')


def _step(nominal, edges):
    """index of the step 'above previous, up to and including edge' holding nominal; None when out of range."""
    if not isinstance(nominal, (int, float)) or isinstance(nominal, bool) or not math.isfinite(nominal) or nominal <= 0:
        return None
    for i, top in enumerate(edges):
        if nominal <= top:
            return i
    return None


def standard_tolerance(nominal_mm, grade):
    """IT value in micrometres from IS 919-1 Table 1; None outside it (grades 1..18, 0 < size <= 3 150 mm)."""
    i = _step(nominal_mm, T.MAIN_STEPS)
    if i is None or not isinstance(grade, int) or not 1 <= grade <= 18:
        return None
    if grade >= 14 and nominal_mm <= 1:
        return None                                  # Table 1 note 3: IT14..IT18 not used up to 1 mm
    return T.IT_TABLE[T.MAIN_STEPS[i]][grade - 1]


def parse_class(text):
    """'H7' -> ('H', 7, 'hole'); 'js6' -> ('js', 6, 'shaft'); bad -> None."""
    m = _CLASS.match((text or '').strip())
    if not m:
        return None
    letter, grade = m.group(1), int(m.group(2))
    if letter.isupper():
        return letter, grade, 'hole'
    if letter.islower():
        return letter, grade, 'shaft'
    return None


def _shaft_fd(letter, grade, nominal):
    """(fundamental deviation um, 'es'|'ei') from Table 2, or (None, reason)."""
    if letter in T.SHAFT_FINE:
        i = _step(nominal, T.FINE_STEPS)
        return (None, 'above 500 mm') if i is None else (T.SHAFT_FINE[letter][i], 'es' if letter in T.UPPER_LETTERS else 'ei')
    if letter in T.SHAFT_MAIN:
        i = _step(nominal, T.MAIN_STEPS[:13])
        if i is None:
            return None, 'above 500 mm'
        v = T.SHAFT_MAIN[letter][i]
        if letter == 'k' and not 4 <= grade <= 7:
            v = 0                                    # Table 2 / Table 9 note 3: k = 0 outside grades 4..7
        return v, 'es' if letter in T.UPPER_LETTERS else 'ei'
    return None, 'letter %r not restated here (supported: c d e f g h js k m n p r s)' % letter


def _shaft(letter, grade, nominal, it):
    if letter == 'js':
        return it / 2.0, -it / 2.0, T.CITE['shaft'] + ' js = +/- IT/2'
    fd, side = _shaft_fd(letter, grade, nominal)
    if fd is None:
        return None, None, side
    return (fd, fd - it, T.CITE['shaft']) if side == 'es' else (fd + it, fd, T.CITE['shaft'])


def _hole(letter, grade, nominal, it):
    """Annex A.4.2: a hole's limit is the mirror of the same-letter shaft's, except N9..N16 (zero) and the delta rule
    for K, M, N up to IT8 and P..ZC up to IT7 above 3 mm (ES = -ei + IT(n) - IT(n-1))."""
    low = letter.lower()
    cite = T.CITE['hole_rule'] + ' from ' + T.CITE['shaft']
    if letter == 'JS':
        return it / 2.0, -it / 2.0, cite
    fd, side = _shaft_fd(low, grade if low != 'k' else 6, nominal)   # K uses the shaft k of grades 4..7
    if fd is None:
        return None, None, side
    if side == 'es':                                 # A..H: EI = -es
        ei = -fd
        return ei + it, ei, cite
    above3 = nominal > 3
    delta = 0.0
    if above3 and ((low in ('k', 'm', 'n') and grade <= 8) or (low not in ('k', 'm', 'n') and grade <= 7)):
        prev = standard_tolerance(nominal, grade - 1) if grade > 1 else None
        if prev is None:
            return None, None, 'IT%d not tabulated for the delta rule' % (grade - 1)
        delta = it - prev
    if low == 'k' and grade > 8:
        es = 0.0                                     # Table 9 note 5: K = 0 above IT8
    elif low == 'n' and grade >= 9 and above3:
        es = 0.0                                     # A.4.2 a): N9..N16 above 3 mm = 0
    else:
        es = -fd + delta
    return es, es - it, cite + ('' if not delta else ' (delta %g um)' % delta)


def limits(nominal_mm, tolerance_class):
    """the two limits of a toleranced size; metric (mm), deviations in micrometres."""
    p = parse_class(tolerance_class)
    if p is None:
        return dict(ok=False, why='not an ISO tolerance class: %r' % (tolerance_class,))
    letter, grade, kind = p
    it = standard_tolerance(nominal_mm, grade)
    if it is None:
        return dict(ok=False, why='IT%d not tabulated for %r mm (IS 919-1 Table 1: grades 1..18, up to 3 150 mm)'
                    % (grade, nominal_mm))
    if letter.lower() == 'j':
        return dict(ok=False, why='j / J have no formula; their table (ISO 286-2) is not restated here')
    upper, lower, basis = (_shaft if kind == 'shaft' else _hole)(letter, grade, nominal_mm, it)
    if upper is None:
        return dict(ok=False, why=basis)
    return dict(ok=True, nominal_mm=nominal_mm, tolerance_class=tolerance_class, kind=kind, it_um=it,
                upper_dev_um=upper, lower_dev_um=lower, max_mm=nominal_mm + upper / 1000.0,
                min_mm=nominal_mm + lower / 1000.0, basis=basis, source=T.SOURCE)


# ---- Annex A formulae: the cross-check, never the answer ---------------------------------------------------------

_IT_MULT = {5: 7, 6: 10, 7: 16, 8: 25, 9: 40, 10: 64, 11: 100}


def _geo_mean(i, edges=T.MAIN_STEPS):
    lo = 1.0 if i == 0 else edges[i - 1]            # Annex A.2: the first step's mean is taken between 1 and 3 mm
    return math.sqrt(lo * edges[i])


def _round_to(v, step):
    return math.floor(v / step + 0.5) * step


def _round_it(v):
    """Table 8, sizes up to 500 mm: multiples of 1 up to 100 um, 5 up to 200, 10 up to 500."""
    return _round_to(v, 1 if v <= 100 else 5 if v <= 200 else 10)


def it_formula(nominal_mm, grade):
    """Annex A.3.2 (sizes up to 500 mm, grades 5..18): i = 0.45 D^(1/3) + 0.001 D; ITn = k i; above IT11 x10 each
    fifth grade from the rounded IT7..IT11."""
    i = _step(nominal_mm, T.MAIN_STEPS[:13])
    if i is None or not 5 <= grade <= 18:
        return None
    D = _geo_mean(i)
    unit = 0.45 * D ** (1 / 3.0) + 0.001 * D
    if grade <= 11:
        return _round_it(_IT_MULT[grade] * unit)
    return it_formula(nominal_mm, grade - 5) * 10


def _round_fd(v, upper_letter):
    """Table 10, up to 500 mm: (a to g) and (k to zc) columns."""
    a = abs(v)
    rows = ((45, 1, 1), (60, 2, 1), (100, 5, 1), (200, 5, 2), (300, 10, 2), (500, 10, 5), (560, 10, 5), (600, 20, 5),
            (800, 20, 10), (1000, 20, 20), (2000, 50, 50), (5000, 50, 100))
    for top, ag, kz in rows:
        if a <= top:
            return math.copysign(_round_to(a, ag if upper_letter else kz), v)
    return v


def shaft_formula(letter, nominal_mm, grade=7):
    """Table 9 formula value (rounded per Table 10) for the shaft letters with a single formula; None otherwise."""
    i = _step(nominal_mm, T.MAIN_STEPS[:13])
    if i is None:
        return None
    D = _geo_mean(i)
    f = {'d': lambda: -16 * D ** 0.44, 'e': lambda: -11 * D ** 0.41, 'f': lambda: -5.5 * D ** 0.41,
         'g': lambda: -2.5 * D ** 0.34, 'h': lambda: 0.0, 'n': lambda: 5 * D ** 0.34,
         'k': lambda: 0.6 * D ** (1 / 3.0) if 4 <= grade <= 7 and nominal_mm > 3 else 0.0,
         'm': lambda: standard_tolerance(nominal_mm, 7) - standard_tolerance(nominal_mm, 6)}.get(letter)
    if f is None:
        return None
    return _round_fd(f(), letter in T.UPPER_LETTERS)
