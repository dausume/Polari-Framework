"""
@module composition.custom.joining_fatigue

join-3: how long a weld detail lasts. Pure functions over JoinDetailClass rows.

One stress cycle runs between two stresses. Its ratio is the smaller (in size) over the larger, with sign; the larger
one's sign picks the tension or compression side. The class table then gives the cycles N it may be repeated. A duty of
several stresses uses up the sum of n / N; at 1 the life is spent (IS 1024 5.3.2).

Between printed ratios 1/f is interpolated (the tables run straight in 1/f, and it is never above a straight line in
f); between printed cycles log f against log N. Above the first column the life is only known to be SHORTER than it.

@consumers composition.custom.joining
"""
import json
import math


def curve(cls, side, ratio):
    """-> [f or None per cycle column] at this ratio"""
    rows = sorted(cls['table'][side])
    if not rows[0][0] <= ratio <= rows[-1][0]:
        raise ValueError('stress ratio %g is outside %g .. %g' % (ratio, rows[0][0], rows[-1][0]))
    for a, b in zip(rows, rows[1:]):
        if a[0] <= ratio <= b[0]:
            w = (ratio - a[0]) / (b[0] - a[0])
            if w < 1e-9:
                return a[1:]
            if w > 1 - 1e-9:
                return b[1:]
            return [None if x is None or y is None else 1 / ((1 - w) / x + w / y) for x, y in zip(a[1:], b[1:])]


def life(cls, side, ratio, s):
    """cycles a stress of size s may be repeated -> (kind, N): 'at' N | 'under' N | 'over' N | 'endless' | 'no-value'"""
    pts = [(n, f) for n, f in zip(cls['cycles'], curve(cls, side, ratio)) if f is not None]
    if not pts:
        return 'no-value', None
    if s > pts[0][1]:
        return 'under', pts[0][0]
    for (n1, f1), (n2, f2) in zip(reversed(pts[:-1]), reversed(pts[1:])):
        if s == f2:
            return 'at', n2
        if f2 < s <= f1:
            return 'at', 10 ** (math.log10(n1) + (math.log10(n2) - math.log10(n1)) * math.log10(f1 / s)
                                / math.log10(f1 / f2))
    if s == pts[-1][1]:
        return 'at', pts[-1][0]
    if len(pts) < 2:
        return 'over', pts[-1][0]
    (n7, f7), (n8, f8) = pts[-2:]
    if f7 == f8:                                  # class G: the curve is flat, so below it nothing is used up
        return 'endless', None
    # the printed formula (5.3.2 note), for the last two columns; past 1e300 a float ends
    e = math.log10(n8) + math.log10(f8 / s) * (math.log10(n8) - math.log10(n7)) / math.log10(f7 / f8)
    return ('at', 10 ** e) if e < 300 else ('endless', None)


def load_class(row, get):
    return dict(name=get(row, 'name'), letter=get(row, 'letter'), source=get(row, 'source_ref'),
                cycles=json.loads(get(row, 'cycles_json') or '[]'), table=json.loads(get(row, 'table_json') or '{}'),
                details=json.loads(get(row, 'details_json') or '[]'), floor=get(row, 'floor_class_ref'))


def damage(classes, cls, blocks):
    """one pass of the duty -> {'damage', 'cycles', 'bound': is the true damage larger?, 'why', 'rows'}"""
    total, count, bound, why, out = 0.0, 0.0, False, [], []
    floor = classes.get(cls['floor'])
    for b in blocks:
        n, a, c = float(b['n']), float(b['max_mpa']), float(b['min_mpa'])
        if not (math.isfinite(n) and math.isfinite(a) and math.isfinite(c)) or n < 0:
            raise ValueError('a duty block needs finite stresses and a count of 0 or more')
        count += n
        big, small = (a, c) if abs(a) >= abs(c) else (c, a)
        row = dict(n=n, stress_mpa=abs(big), side='tension' if big >= 0 else 'compression')
        out.append(row)
        if big == 0:
            row.update(ratio=None, life='endless', damage=0.0)
            continue
        ratio = round(small / big, 9)
        row['ratio'] = ratio
        low = curve(floor, row['side'], ratio)[-1] if floor else None
        if low is not None and abs(big) <= low:
            row.update(life='ignored: at or below the class %s value for the last column' % floor['letter'], damage=0.0)
            continue
        kind, N = life(cls, row['side'], ratio, abs(big))
        if kind == 'no-value':
            row.update(life=kind, damage=None)
            why.append('the class %s table prints no value for %s at ratio %g' % (cls['letter'], row['side'], ratio))
            continue
        d = 0.0 if kind == 'endless' else n / N
        total += d
        if kind == 'under' and n > 0:
            bound = True
            why.append('%g MPa is above the first column (%g cycles)' % (abs(big), N))
        row.update(life=kind, cycles_allowed=N, damage=d, past_table=bool(N and N > cls['cycles'][-1]))
    return dict(damage=total, cycles=count, bound=bound, why='; '.join(dict.fromkeys(why)), rows=out,
                gap=any(r['damage'] is None for r in out))


def repeats_needed(required, cycles):
    """the machine's own life -> (times the duty is done or None, why not)"""
    if required.get('repeats') not in (None, ''):
        r = float(required['repeats'])
    elif required.get('cycles') not in (None, ''):
        if not cycles:
            return None, 'the duty has no cycles to count'
        r = float(required['cycles']) / cycles
    else:
        return None, 'no required life is stated'
    if not (math.isfinite(r) and r > 0):
        raise ValueError('the required life must be above 0')
    return r, ''


def find_detail(classes, key):
    for c in classes.values():
        for d in c['details']:
            if d['key'] == key:
                return c, d
    return None, None


def fits(detail, form, direction, process):
    """-> '' or why this detail is not this joint"""
    if form and form not in detail['joint_forms']:
        return 'for %s joints' % ' / '.join(detail['joint_forms'])
    if direction and detail['direction'] and direction != detail['direction']:
        return 'for load %s to the weld' % ('along' if detail['direction'] == 'longitudinal' else 'across')
    if process and process not in detail['process_refs']:
        return 'for %s' % ' / '.join(detail['process_refs'])
    return ''


def judge_detail(classes, key, duty, required, form, process):
    """one weld detail against the duty -> result fields (value = life used up, limit 1)"""
    cls, det = find_detail(classes, key)
    if det is None:
        raise ValueError('no fatigue detail %r' % key)
    out = dict(detail=key, detail_class=cls['letter'], clause=det['clause'], stress_at=det['stress_at'], value=None,
               margin=None, verdict='unknown', why='', needs=det['needs'], life_repeats=None, life_cycles=None,
               life_is='')
    wrong = fits(det, form, duty.get('direction') or '', process)
    if wrong:
        return dict(out, verdict='not-applicable', why=wrong)
    blocks = duty.get('throat_blocks' if det['stress_at'] == 'throat' else 'blocks')
    if not blocks:
        return dict(out, why='no duty stated for the %s' % (
            'weld throat' if det['stress_at'] == 'throat' else 'stress beside the weld'))
    if not duty.get('source'):
        return dict(out, why='the duty has no source')
    d = damage(classes, cls, blocks)
    out['duty_rows'] = d['rows']
    if d['damage'] > 0:
        out.update(life_repeats=float('%.6g' % (1 / d['damage'])), life_cycles=float('%.6g' % (d['cycles'] / d['damage'])),
                   life_is='less than' if d['bound'] or d['gap'] else
                   'about, by the formula past the last column' if any(r.get('past_table') for r in d['rows'])
                   else 'about')
    elif not d['gap']:
        out['life_is'] = 'not limited by fatigue in this table'
    need, no_need = repeats_needed(required, d['cycles'])
    if need is not None:
        used = d['damage'] * need
        out.update(value=float('%.6g' % used), margin=round(1 - used, 6))
        if used > 1:
            return dict(out, verdict='fails', why='; '.join(x for x in (
                'uses %s%.3g times its life' % ('more than ' if d['bound'] or d['gap'] else '', used), d['why']) if x))
        if not (d['bound'] or d['gap']):
            return dict(out, verdict='meets', why='uses %.3g of its life' % used)
        out.update(value=None, margin=None)       # only a lower bound: too little to call either way
    return dict(out, why='; '.join(x for x in (no_need, d['why']) if x))
