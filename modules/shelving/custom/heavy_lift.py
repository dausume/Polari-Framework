"""
@module shelving.custom.heavy_lift

PIECES TOO HEAVY FOR AN ARM, carried until they are BOLTED TO THE JIG that will bear them (Dustin 2026-12-23 and 2026-12-31): pulley hoists on the plate at the top of the work space, with as many falls of rope as the load
asks for, and hydraulic lifts (or the like) in the jigs at its bottom. THE ARMS WORK THEM: an arm carries each hook to its lug and closes it, puts the lift's clamp on, guides and bolts; it never bears the piece. So a
small arm moves what is many times its own load: `amplifies` says how many times. It must be able to carry hook and clamp, and to get at every place where it hooks on, clamps or bolts: hands_mm, which arm_mounts takes
as the working points of a jig.

  tackle(...)    what a pull on the rope gives at the hook over so many falls, friction taken off, and what the rope then bears
  build(order)   for each piece the ways it can be done, from above, from below, or handed from one to the other; the fewest falls that do it; the steps in order, each with who bears the piece and what must be true before
                 the next one may start
      order dict(hoists [{name, pull_n (of the drive unit on the rope, rated with one motor failed: microfactory_tool_press.drive_unit), falls_most, sheave (what is left of the pull after each sheave), sheave_basis,
        rope_breaks_n, block_kg, hand_kg (what an arm has in its hand while it hooks on: the lower block and the rope it drags), hook_mm [lowest, highest] over the bench, holds (True only if it holds the load with the power off)}],
        lifts {jig: dict(capacity_n (microfactory_jig_lift.payload_capacity_n, its factor in it), low_mm, high_mm (its platform, over the bench), holds, hand_kg (the clamp an arm puts on))},
        arm dict(name, holds_kg),
        pieces [{name, kg, jig, bolt_mm (its underside when bolted, over the bench), lug_mm (where the hook takes it, over its underside), arrives_mm (its underside when it comes), over_mm (it must be carried clear over this),
        on_lift (True if it comes in lying on the jig's lift already), jig_bears_n (what the jig and its bolts bear; None = not known),
        lugs_mm [[x, y, z], ...] (as it comes in; one for each hoist that may take it), clamps_mm [..], bolts_mm [..] (where hands work on the lift and at the jig)}])

Factors: shelving's ruled ones (microfactory_rating, EU 2006/42 Annex I): 1.25 static on every carrier, 5 on the rope. Several hoists on one piece share it evenly only if it hangs level from all of them: that is asked for
as a condition, not proven. An arm and an O-ring lift never share a load (MICROFACTORY_CONFIG_PLAN, finding C). mm, N, kg; pure. Nothing built.
"""
import itertools
import json

from polariNoCode.analysis_calls import read_only
from shelving.custom import microfactory_rating as MR

STATIC = MR.FACTORS[MR.GOVERNING]['static_test_powered'][0]
ROPE = MR.FACTORS[MR.GOVERNING]['rope'][0]
G = MR.G_N
NOT_CHECKED = ('whether an arm can close the hook or clamp: grip, angle, the force the rope drags with', 'swing while the plate moves, and a jerk', 'the plate, its beams and posts under the load: arm_mounts takes plate_lift_kg for that', 'slings, lugs and the hook', 'rope wear, its bending over small sheaves, creep',
               'whether several hoists share evenly', 'leaking of a hydraulic lift over time (no cited rate): bolt soon, or have a stop under it', 'the piece tipping on a lift')


def tackle(pull_n, falls, sheave):
    """the rope comes from its drum straight to the hook as the first fall; every sheave it passes leaves `sheave` of the pull -> (hook_n while raising, share of the hook's load that the rope at the drum bears)"""
    s = sum(sheave ** i for i in range(falls))
    return pull_n * s, 1.0 / s


def _hoist(h, share_kg):
    """the fewest falls with which one hoist raises its share -> dict or the reason why not"""
    hangs = (share_kg + h['block_kg']) * G
    why = ''
    for n in range(1, h['falls_most'] + 1):
        gives, part = tackle(h['pull_n'], n, h['sheave'])
        rope = hangs * part
        if gives < STATIC * hangs:
            why = '%s pulls %.0f N with %d falls, %.0f asked' % (h['name'], gives, n, STATIC * hangs)
        elif rope * ROPE > h['rope_breaks_n']:
            why = 'the rope of %s bears %.0f N; five times that is more than the %.0f it breaks at' % (h['name'], rope, h['rope_breaks_n'])
        else:
            return dict(hoist=h['name'], falls=n, hook_n=gives, asked_n=STATIC * hangs, rope_n=rope, slower=n, use=STATIC * hangs / gives), ''
    return None, why


def _above(o, p, high):
    """the fewest hoists that carry the piece with its underside up to `high` -> (rows, why)"""
    fit, why = [], []
    for h in o['hoists']:
        low, top = h['hook_mm']
        ask = max(high, p['over_mm']) + p['lug_mm']
        if ask > top:
            why.append('%s: the hook goes to %.0f, %.0f asked to carry it clear' % (h['name'], top, ask))
        elif min(high, p['arrives_mm']) + p['lug_mm'] < low:
            why.append('%s: the hook comes down to %.0f only, the piece is taken at %.0f' % (h['name'], low, min(high, p['arrives_mm']) + p['lug_mm']))
        elif h['hand_kg'] > o['arm']['holds_kg']:
            why.append('%s: its hook is %.1f kg to carry over, %s holds %.1f' % (h['name'], h['hand_kg'], o['arm']['name'], o['arm']['holds_kg']))
        elif h['holds'] is not True:
            why.append('%s: %s that it holds with the power off' % (h['name'], 'not known' if h['holds'] is None else 'it is not so'))
        else:
            fit.append(h)
    if fit and not p['lugs_mm']:
        return None, why + ['it has no lug to hook on to']
    most = min(len(fit), len(p['lugs_mm']))
    for n in range(1, most + 1):
        best = []
        for pick in itertools.combinations(fit, n):
            got = [_hoist(h, p['kg'] / n) for h in pick]
            if all(g for g, _ in got):
                best.append([g for g, _ in got])
            elif n == most:
                why += [w for _, w in got if w]
        if best:
            return min(best, key=lambda b: (max(g['falls'] for g in b), max(g['use'] for g in b))), []
    return None, why or ['there is no hoist']


def _below(o, p):
    lift = o['lifts'].get(p['jig'])
    if not lift:
        return None, ['the jig has no lift']
    why = [w for w, bad in (('the lift gives %.0f N, %.0f asked' % (lift['capacity_n'], STATIC * p['kg'] * G), lift['capacity_n'] < STATIC * p['kg'] * G),
                            ('it goes from %.0f to %.0f, the piece is bolted at %.0f' % (lift['low_mm'], lift['high_mm'], p['bolt_mm']), not lift['low_mm'] <= p['bolt_mm'] <= lift['high_mm']),
                            ('its clamp is %.1f kg to put on, %s holds %.1f' % (lift['hand_kg'], o['arm']['name'], o['arm']['holds_kg']), lift['hand_kg'] > o['arm']['holds_kg']),
                            ('%s that the lift holds with the power off' % ('not known' if lift['holds'] is None else 'it is not so'), lift['holds'] is not True)) if bad]
    return (None, why) if why else (dict(jig=p['jig'], use=STATIC * p['kg'] * G / lift['capacity_n']), [])


def _steps(way, names, p):
    hoist = ' and '.join(names)
    one = lambda do, bears, before: dict(do=do, bears=bears, only_when=before)
    up = [one('an arm hooks %s on' % hoist, 'where it came in', 'the plate is locked'), one('take up the slack, raise a little, stop', hoist, 'every hook is closed and seen so; all hoists pull alike'),
          one('raise it clear', hoist, 'it hangs level and still; no person and no arm under it'), one('the plate moves it over the jig, then locks', hoist, 'it is clear of everything on its way')]
    bolt = [one('arms or a person bolt it to the jig', way, 'it is held with the power off; nothing moves')]
    end = one('let go: arms take off hooks and clamps', 'the jig', 'every bolt is in and tight; the load is taken off slowly and the piece does not follow')
    if way == 'above':
        return up + [one('lower it onto the jig, arms guide it', hoist, 'the plate is locked; the arms only push sideways')] + bolt + [end]
    if way == 'below':
        return [one('an arm clamps it to the platform', 'the lift', 'the lift stands low and locked; it lies flat'), one('the lift raises it to its place', 'the lift', 'every clamp is closed; no arm leans on it')] + bolt + [end]
    return up + [one('lower it onto the lift', hoist, 'the lift stands low and locked; the plate is locked'), one('an arm clamps it to the platform', hoist, 'it lies flat; the ropes still hold it'), one('an arm unhooks it', 'the lift', 'every clamp is closed; the ropes are slack'),
                 one('the lift raises it to its place', 'the lift', 'the hooks are out of the way; no arm leans on it')] + [dict(b, bears='the lift') for b in bolt] + [end]


def build(order):
    o = order
    hk, lk = {'name', 'pull_n', 'falls_most', 'sheave', 'sheave_basis', 'rope_breaks_n', 'block_kg', 'hook_mm', 'holds', 'hand_kg'}, {'capacity_n', 'low_mm', 'high_mm', 'holds', 'hand_kg'}
    pk = {'name', 'kg', 'jig', 'bolt_mm', 'lug_mm', 'arrives_mm', 'over_mm', 'on_lift', 'jig_bears_n', 'lugs_mm', 'clamps_mm', 'bolts_mm'}
    if set(o) != {'hoists', 'lifts', 'pieces', 'arm'} or set(o['arm']) != {'name', 'holds_kg'} or o['arm']['holds_kg'] <= 0 or not o['pieces'] or any(set(h) != hk for h in o['hoists']) or any(set(x) != lk for x in o['lifts'].values()) or any(set(p) != pk for p in o['pieces']):
        raise ValueError('heavy_lift: an order states arm (name, holds_kg), hoists (%s), lifts {jig: %s}, pieces (%s)' % (', '.join(sorted(hk)), ', '.join(sorted(lk)), ', '.join(sorted(pk))))
    if any(not 0 < h['sheave'] <= 1 or not h['sheave_basis'] or h['falls_most'] < 1 or min(h['pull_n'], h['rope_breaks_n']) <= 0 or h['block_kg'] < 0 or h['hook_mm'][0] >= h['hook_mm'][1] for h in o['hoists']):
        raise ValueError('heavy_lift: a hoist states a pull and a rope above 0, one fall or more, what a sheave leaves (0 to 1) with where that is from, and how far its hook goes')
    if any(p['kg'] <= 0 for p in o['pieces']) or len({h['name'] for h in o['hoists']}) != len(o['hoists']):
        raise ValueError('heavy_lift: a piece weighs something; every hoist has a name of its own')
    out, worst = [], 0.0
    for p in o['pieces']:
        ways, no = [], {}
        below, why = _below(o, p)
        if below and p['on_lift']:
            ways.append(dict(way='below', lift=below, hoists=[], use=below['use']))
        else:
            no['below'] = why or ['it does not come in on the lift']
        rows, why2 = _above(o, p, p['bolt_mm'])
        if rows:
            ways.append(dict(way='above', lift=None, hoists=rows, use=max(r['use'] for r in rows)))
        else:
            no['above'] = why2
        if below and not p['on_lift']:
            rows, why3 = _above(o, p, o['lifts'][p['jig']]['low_mm'])
            if rows:
                ways.append(dict(way='handed over', lift=below, hoists=rows, use=max([below['use']] + [r['use'] for r in rows])))
            else:
                no['handed over'] = why3
        else:
            no.setdefault('handed over', why or ['it lies on the lift already'])
        load = p['kg'] * G * STATIC
        jig = 'not known whether the jig bears it' if p['jig_bears_n'] is None else '' if p['jig_bears_n'] >= load else 'the jig bears %.0f N, %.0f asked' % (p['jig_bears_n'], load)
        for w in ways:
            w['hands_mm'] = [list(q) for q in (p['lugs_mm'][:len(w['hoists'])] if w['hoists'] else []) + (p['clamps_mm'] if w['lift'] else []) + p['bolts_mm']]
            w['steps'] = _steps(w['way'], [r['hoist'] for r in w['hoists']], p)
        blocks = {h['name']: h['block_kg'] for h in o['hoists']}
        worst = max([worst] + [p['kg'] + sum(blocks[r['hoist']] for r in w['hoists']) for w in ways if w['hoists']])
        out.append(dict(name=p['name'], kg=p['kg'], amplifies=p['kg'] / o['arm']['holds_kg'], fits=bool(ways) and not jig, jig_why=jig, ways=sorted(ways, key=lambda w: (len(w['hoists']), w['use'])), no=no))
    return dict(fits=all(p['fits'] for p in out), pieces=out, plate_lift_kg=worst, factors=dict(static=STATIC, rope=ROPE), not_checked=list(NOT_CHECKED))


@read_only
def lift_build(manager=None, order_json=''):
    """the analysis shelving-heavy-lift: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError, AttributeError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
