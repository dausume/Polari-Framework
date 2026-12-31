"""
@module assembly_orchestrator.custom.ao_kit

IS THE KIT ALL HERE, before anything is assembled (Dustin 2026-12-30: "engravings and/or standardized 3D printed text on
designated locations that our cameras for the assembly orchestrator can read to perform accountability before executing
assembly", and "a designated location for a kit to be "loaded into" before the assembler is able to run").

  label(text)        the text for a printed label: the code with a check character, so that one misread character is never
                     taken for another part. No letters I and O: they read as 1 and 0.
  slot(...)          one designated place of the kit: which label belongs there, which part, how many.
  account(...)       what the cameras read and what was counted, against the kit: ok, or every problem in words.
  gate(...)          the same as a check ao_job.run_job asks before the first step (its stated choice 'kit').
  char_pixels(...)   how large a printed character is in a camera's picture.

A LABEL SAYS WHAT SHOULD BE IN A BIN, NOT WHAT IS IN IT. So a bin's contents need a count of their own (by weight, by
camera, by hand: the caller says how), while a label printed on the part itself shows that this part is here.

Whatever is not known is a problem, never a pass: a slot nobody looked at, a label not read, a reading too old, a dock
that does not say it is latched. Pure: readings in, dicts out. Nothing has a default.
"""
import math

import numpy as np

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
CONFUSED = 'IO'                         # read as 1 and 0
LABEL_ON = ('part', 'bin')


def check_character(code):
    """ISO/IEC 7064 MOD 37,36 over the letters and digits of `code` (dashes left out). Catches every single wrong character."""
    p = 36
    for c in code.replace('-', ''):
        p = (p + ALPHABET.index(c)) % 36 or 36
        p = p * 2 % 37
    return ALPHABET[(37 - p) % 36]


def _code(code):
    if not isinstance(code, str) or not code.replace('-', '') or any(c not in ALPHABET + '-' for c in code):
        raise ValueError('a label code is capital letters, digits and dashes (got %r)' % (code,))
    if any(c in CONFUSED for c in code):
        raise ValueError("label code '%s': no I or O, they read as 1 and 0" % code)
    return code


def label(code):
    """The text to print. A code whose check character would itself be I or O is refused: choose another number."""
    c = check_character(_code(code))
    if c in CONFUSED:
        raise ValueError("label code '%s': its check character would be '%s', which reads as a digit; take the next number" % (code, c))
    return '%s-%s' % (code, c)


def read_label(text):
    """What a camera read -> (code or None, why not)."""
    if text is None:
        return None, 'nothing readable'
    t = str(text).strip().upper().replace(' ', '')
    if '-' not in t or any(c not in ALPHABET + '-' for c in t):
        return None, "'%s' is not a label" % t
    code, c = t.rsplit('-', 1)
    if not code.replace('-', '') or c != check_character(code):
        return None, "'%s' does not agree with its check character: misread, or not one of ours" % t
    return code, ''


def slot(code, part, need, label_on):
    """One designated place. need: how many of the part the plan takes from it. label_on: 'part' | 'bin'."""
    if label_on not in LABEL_ON:
        raise ValueError("slot: the label is on the 'part' or on its 'bin' (got %r)" % (label_on,))
    if isinstance(need, bool) or not isinstance(need, int) or need < 1:
        raise ValueError('slot: need is a whole number, 1 or more (got %r)' % (need,))
    if label_on == 'part' and need != 1:
        raise ValueError('slot: a part that carries its own label has a slot of its own (need 1, got %d)' % need)
    label(code)
    return dict(code=code, part=part, need=need, label_on=label_on)


def _fresh(at_s, now_s, max_age_s):
    return isinstance(at_s, (int, float)) and not isinstance(at_s, bool) and math.isfinite(at_s) and 0 <= now_s - at_s <= max_age_s


def account(kit_code, slots, seen, now_s, max_age_s, views_needed):
    """kit_code: the code on the kit itself. slots: {place: slot()}. seen: dict(
      dock=dict(seated, latched, at_s)      what the dock's own switches say (True | False | None)
      kit=[dict(text, camera, at_s)]        readings of the kit's own label
      reads=[dict(place, text, camera, at_s)]   readings at the designated places (text None: looked, nothing readable)
      counts={place: dict(at_least, at_most, how, at_s)}   what was counted in the bins
    ). views_needed: how many different cameras must agree on each label.
    -> dict(ok, problems [dict(place, kind, words)], places {place: 'ok' | kind})"""
    codes = [s['code'] for s in slots.values()] + [kit_code]
    twice = sorted({c for c in codes if codes.count(c) > 1})
    if not slots or twice:
        raise ValueError('account: a kit has slots, each with a code of its own (twice: %s)' % (', '.join(twice) or '-'))
    if not (isinstance(views_needed, int) and not isinstance(views_needed, bool) and views_needed >= 1 and max_age_s > 0 and math.isfinite(now_s)):
        raise ValueError('account: state views_needed (1 or more), max_age_s (above 0) and the time')
    if set(seen) != {'dock', 'kit', 'reads', 'counts'}:
        raise ValueError('account: seen holds dock, kit, reads and counts, empty or not (got %s)' % ', '.join(sorted(seen)))
    problems = []

    def bad(place, kind, words):
        problems.append(dict(place=place, kind=kind, words=words))
    home = {s['code']: p for p, s in slots.items()}

    def labels(place, readings, want):
        fresh = [r for r in readings if _fresh(r['at_s'], now_s, max_age_s)]
        if not fresh:
            return bad(place, 'not looked at', 'no reading younger than %g s' % max_age_s)
        agree, other, why = set(), {}, []
        for r in fresh:
            code, no = read_label(r['text'])
            if code == want:
                agree.add(r['camera'])
            elif code is None:
                why.append('%s: %s' % (r['camera'], no))
            else:
                other[code] = r['camera']
        if other:
            c = sorted(other)[0]
            return bad(place, 'wrong part', "%s reads '%s'%s, '%s' belongs here" % (
                other[c], c, ", which belongs in '%s'" % home[c] if c in home else ', which is not of this kit', want))
        if len(agree) < views_needed:
            bad(place, 'not read', "'%s' read by %d of %d cameras%s" % (want, len(agree), views_needed, '; ' + '; '.join(why) if why else ''))

    dock = seen['dock']
    if not _fresh(dock.get('at_s'), now_s, max_age_s):
        bad('dock', 'not looked at', 'the dock has not reported for %g s' % max_age_s)
    else:
        for k in ('seated', 'latched'):
            if dock.get(k) is not True:
                bad('dock', 'not loaded', 'the kit is not %s (%s)' % (k, 'not stated' if dock.get(k) is None else 'no'))
    labels('kit', seen['kit'], kit_code)
    for r in seen['reads']:
        if r['place'] not in slots and read_label(r['text'])[0] is not None:
            bad(r['place'], 'not a place', "'%s' lies where this kit has no place" % r['text'])
    for place, s in slots.items():
        labels(place, [r for r in seen['reads'] if r['place'] == place], s['code'])
        if s['label_on'] == 'bin':
            c = seen['counts'].get(place)
            if c is None or not _fresh(c.get('at_s'), now_s, max_age_s):
                bad(place, 'not counted', "a bin's label does not show that %d x %s are in it" % (s['need'], s['part']))
            elif not c['at_least'] <= c['at_most']:
                bad(place, 'not counted', 'the count by %s says at least %s and at most %s' % (c['how'], c['at_least'], c['at_most']))
            elif c['at_most'] < s['need']:
                bad(place, 'too few', 'at most %d of %d x %s (%s)' % (c['at_most'], s['need'], s['part'], c['how']))
            elif c['at_least'] < s['need']:
                bad(place, 'too few or not sure', 'between %d and %d of %d x %s (%s)' % (c['at_least'], c['at_most'], s['need'], s['part'], c['how']))
    by = {}
    for p in problems:
        by.setdefault(p['place'], p['kind'])
    return dict(ok=not problems, problems=problems, places={p: by.get(p, 'ok') for p in ['dock', 'kit', *slots]})


def left_to_take(slots, uses, done):
    """What the steps still to run need. uses: {step: {place: how many it takes}}. A slot nothing is needed from any more is
    left out. A step that was cut off counts as not done: if its part is already out of its place, a person must look."""
    out = {}
    for place, s in slots.items():
        n = s['need'] - sum(uses.get(d, {}).get(place, 0) for d in done)
        if n > 0:
            out[place] = dict(s, need=n)
    return out


def gate(kit_code, slots, uses, look, now, max_age_s, views_needed):
    """The stated choice 'kit' of ao_job.run_job. look() -> `seen` of account(), read afresh. uses: which step takes what;
    together the steps must take exactly what the slots hold ready, or kit and plan do not belong together."""
    took = {}
    for step, u in uses.items():
        for place, n in u.items():
            if place not in slots or isinstance(n, bool) or not isinstance(n, int) or n < 1:
                raise ValueError("gate: step '%s' takes %r from '%s', which this kit cannot give" % (step, n, place))
            took[place] = took.get(place, 0) + n
    off = {p: (took.get(p, 0), s['need']) for p, s in slots.items() if took.get(p, 0) != s['need']}
    if off:
        raise ValueError('gate: the steps take something else than the kit holds {place: (taken, held)}: %s' % off)

    def kit_accounted_for(steps, done):
        unknown = sorted(set(uses) - set(steps))
        if unknown:
            raise ValueError('gate: the plan has no step %s' % ', '.join(unknown))
        rest = left_to_take(slots, uses, done)
        if not rest:
            return dict(ok=True, problems=[], places={})
        seen = look()
        # an empty place whose part is already built in is no fault, and what is read there says nothing
        seen = dict(seen, reads=[r for r in seen['reads'] if r['place'] in rest or r['place'] not in slots])
        return account(kit_code, rest, seen, now(), max_age_s, views_needed)
    return kit_accounted_for


def char_pixels(cam, at_mm, normal, char_mm):
    """Pixels over the height of a character char_mm high at at_mm, on a face looking along `normal`. None: the camera's
    pose or pixel count is unknown. 0: the face looks away. Whether that many is enough depends on the reader: state it there."""
    v = cam['real']
    if v is None or cam['pixels_across'] is None:
        return None
    to = np.asarray(v['position_mm'], float) - np.asarray(at_mm, float)
    d = float(np.linalg.norm(to))
    n = np.asarray(normal, float)
    if d <= 0 or not float(np.linalg.norm(n)) > 0 or not char_mm > 0:
        raise ValueError('char_pixels: a face direction, a height above 0 and a camera away from the label')
    tilt = max(0.0, float(to @ n) / (d * float(np.linalg.norm(n))))
    along = float(-to @ np.asarray(v['axis'], float))
    if along <= 0:
        return 0.0
    return cam['pixels_across'] * char_mm * tilt / (2 * along * math.tan(math.radians(cam['half_angle_deg'])))
