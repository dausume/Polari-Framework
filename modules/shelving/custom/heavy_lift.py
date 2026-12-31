"""
@module shelving.custom.heavy_lift

PIECES TOO HEAVY FOR AN ARM, carried until they are BOLTED TO THE JIG that will bear them (Dustin 2026-12-23 and 2026-12-31): pulley hoists on the plate at the top of the work space, with as many falls of rope as the load
asks for, and hydraulic lifts (or the like) in the jigs at its bottom. THE ARMS WORK THEM: an arm carries each hook to its lug and closes it, puts the lift's clamp on, guides and bolts; it never bears the piece. So a
small arm moves what is many times its own load: `amplifies` says how many times. It must be able to carry hook and clamp, and to get at every place where it hooks on, clamps or bolts: hands_mm, which arm_mounts takes
as the working points of a jig.

HOISTS AND LIFTS ARE FASTENED TO THE PIECE: that is the way meant. AN OPTION is a line fastened to the ARM's hand instead (way 'on the arm'): the hand grips the piece, the line bears hand and piece, the arm steers. For
that the hoist must keep a set PULL, not a set place (else it and the arm work against each other), the hand must bear the whole piece, and the arm must bear what friction leaves: over its sheaves the same pull on the
rope holds less while going up than while going down, and that difference grows with every fall.

WITH THE POWER OFF a hoist must hold by TWO FENCES that do not lean on one another, one of them on the load's side of the gears: a brake on the motor does nothing about a broken tooth or shaft behind it (econ 2026-12-31),
and a screw that locks by itself may creep when it shakes or is greased, so it wants a brake besides (mech_screw's survey, Q4: an axis that must hold needs a brake whatever the margin). Each fence must hold 1.25 times
what the rope bears (OSHA 1910.179 (f)(2); microfactory_rating).

  tackle(...)    what a pull on the rope gives at the hook over so many falls, friction taken off, and what the rope then bears
  build(order)   for each piece the ways it can be done, from above, from below, or handed from one to the other; the fewest falls that do it; the steps in order, each with who bears the piece and what must be true before
                 the next one may start
      order dict(hoists [{name, pull_n (of the drive unit on the rope, rated with one motor failed: microfactory_tool_press.drive_unit), falls_most, loss (the share of the load that every sheave adds as friction), loss_basis,
        rope_breaks_n, block_kg, hand_kg (what an arm has in its hand while it hooks on: the lower block and the rope it drags), hook_mm [lowest, highest] over the bench, fences [{what, side (motor or load), rope_n}] (what holds the rope with the power off, each by itself, and how hard: see held), optional even_pull (True if it can keep a set pull)}],
        lifts {jig: dict(capacity_n (microfactory_jig_lift.payload_capacity_n, its factor in it), low_mm, high_mm (its platform, over the bench), holds, hand_kg (the clamp an arm puts on))},
        arm dict(name, holds_kg, optional hand_bears_n (what its hand and grip bear, the line fastened to it)),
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
BRAKE = MR.FACTORS['osha']['holding_brake'][0]
ROPE = MR.FACTORS[MR.GOVERNING]['rope'][0]
G = MR.G_N
#: a rule for ordinary rigging blocks; the same figure stands in the US Navy's Steelworker manual. Read by econ 2026-12-31, confirmed here by a search only, the page itself refuses to be fetched
FM_55_501 = dict(loss=0.10, loss_basis='US Army FM 55-501, chapter 20: 10 percent of the load for each sheave in the tackle')
NOT_CHECKED = ('TURNING a piece or a half-made machine over: a hoist lifts, it does not turn; that wants a cradle or a jig that turns, not designed yet', 'whether an arm can close the hook or clamp: grip, angle, the force the rope drags with', 'swing while the plate moves, and a jerk', 'the plate, its beams and posts under the load: arm_mounts takes plate_lift_kg for that', 'slings, lugs and the hook', 'rope wear, its bending over small sheaves, creep', 'the fences themselves: none of our drive units has one yet (econ 2026-12-31), so no hoist of ours may bear a piece until they are designed',
               'whether several hoists share evenly', 'leaking of a hydraulic lift over time (no cited rate): bolt soon, or have a stop under it', 'the piece tipping on a lift')


def who_lifts(steps, arm_holds_kg, arms):
    """for the steps of an assembly, in order, who bears what is moved. steps [{name, piece_kg, moves (piece: only it is set in; whole: all built so far is lifted or TURNED OVER, the piece with it)}]; arm_holds_kg in its
    worst pose; arms: how many may share it. An assembly outgrows the arms long before any part does: a Voron 0.2's heaviest part weighs 0.5 kg, its bare frame 1.2, the whole 6.4 (econ 2026-12-31).
    -> [{name, kg (moved), built_kg (after it), by: 'one arm' | 'N arms' | 'hoist'}]"""
    if arm_holds_kg <= 0 or arms < 1 or any(set(s) != {'name', 'piece_kg', 'moves'} or s['moves'] not in ('piece', 'whole') or s['piece_kg'] < 0 for s in steps):
        raise ValueError('heavy_lift: a step states name, piece_kg, moves (piece or whole); an arm holds something')
    out, built = [], 0.0
    for s in steps:
        built += s['piece_kg']
        kg = s['piece_kg'] if s['moves'] == 'piece' else built
        n = next((i for i in range(1, arms + 1) if kg <= i * arm_holds_kg), None)
        out.append(dict(name=s['name'], kg=kg, built_kg=built, by='hoist' if n is None else 'one arm' if n == 1 else '%d arms' % n))
    return out


def tackle(pull_n, falls, loss):
    """the rope comes from its drum straight to the hook as the first fall; every further fall passes one more sheave, and each adds `loss` of the load as friction (FM_55_501) -> (hook_n while raising, share of the
    hook's load that the rope at the drum bears then)"""
    part = (1.0 + loss * (falls - 1)) / falls
    return pull_n / part, part


def held(h, rope_n):
    """does the hoist hold rope_n with the power off? -> '' or why not"""
    ask = BRAKE * rope_n
    good = [x for x in h['fences'] if x['rope_n'] is not None and x['rope_n'] >= ask]
    weak = ['%s %s' % (x['what'], 'holds an unknown force' if x['rope_n'] is None else 'holds %.0f N of %.0f' % (x['rope_n'], ask)) for x in h['fences'] if x not in good]
    if len({x['what'] for x in good}) >= 2 and any(x['side'] == 'load' for x in good):
        return ''
    return '%s: with the power off it must hold by two fences, one on the load\'s side; it has %s' % (h['name'], '; '.join(['%s (%s)' % (x['what'], x['side']) for x in good] + weak) or 'none')


def _hoist(h, share_kg):
    """the fewest falls with which one hoist raises its share -> dict or the reason why not"""
    hangs = (share_kg + h['block_kg']) * G
    why = ''
    for n in range(1, h['falls_most'] + 1):
        gives, part = tackle(h['pull_n'], n, h['loss'])
        rope = hangs * part
        if gives < STATIC * hangs:
            why = '%s pulls %.0f N with %d falls, %.0f asked' % (h['name'], gives, n, STATIC * hangs)
        elif rope * ROPE > h['rope_breaks_n']:
            why = 'the rope of %s bears %.0f N; five times that is more than the %.0f it breaks at' % (h['name'], rope, h['rope_breaks_n'])
        elif held(h, rope):
            why = held(h, rope)
        else:
            return dict(hoist=h['name'], falls=n, hook_n=gives, asked_n=STATIC * hangs, rope_n=rope, slower=n, use=STATIC * hangs / gives), ''
    return None, why


def felt(falls, loss):
    """what the arm has to bear, either way, of a load balanced by a set pull on the rope: a share of that load. Friction holds back while it goes up and holds on while it goes down, the same share each way"""
    return loss * (falls - 1)


def _on_arm(o, p):
    """one line fastened to the arm's hand -> (row, why)"""
    a, load, why = o['arm'], p['kg'] * G, []
    bears = a.get('hand_bears_n')
    if bears is None or bears < STATIC * load:
        return None, ['not known what the hand bears' if bears is None else 'the hand bears %.0f N, %.0f asked' % (bears, STATIC * load)]
    for h in o['hoists']:
        ask = max(p['bolt_mm'], p['over_mm'], p['arrives_mm']) + p['lug_mm']
        row, no = _hoist(h, p['kg'])
        if h.get('even_pull') is not True:
            why.append('%s: %s that it can keep a set pull' % (h['name'], 'not known' if h.get('even_pull') is None else 'it is not so'))
        elif not h['hook_mm'][0] <= min(p['arrives_mm'], p['bolt_mm']) + p['lug_mm'] <= ask <= h['hook_mm'][1]:
            why.append('%s: its hook does not go where the hand must' % h['name'])
        elif not row:
            why.append(no)
        else:
            left = felt(row['falls'], h['loss']) * (p['kg'] + h['block_kg'])
            if left <= a['holds_kg']:
                return dict(row, arm_bears_kg=left), []
            why.append('%s: with %d falls friction leaves the arm %.1f kg to bear, it holds %.1f' % (h['name'], row['falls'], left, a['holds_kg']))
    return None, why or ['there is no hoist']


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


def ON_ARM(hoist):
    row = lambda do, bears, before: dict(do=do, bears=bears, only_when=before)
    return [row('the line is fastened to the hand', 'where it came in', 'the arm is still; the hoist pulls no more than the hand weighs'), row('the hand grips the piece', 'where it came in', 'the line is fast and seen so'),
            row('%s takes the weight, slowly' % hoist, hoist, 'the grip is closed; no person under it'), row('the arm steers it to the jig, the plate follows so that the rope stays upright', hoist, 'the arm feels no more than it may bear'),
            row('hold it against the jig', hoist, 'the hoist stands still, then its brake shuts, then the arm holds'), row('another arm or a person bolts it to the jig', hoist, 'it is held with the power off; nothing moves'),
            row('let go: the line eases to the weight of the hand, then the grip opens', 'the jig', 'every bolt is in and tight')]


def _steps(way, names, p):
    hoist = ' and '.join(names)
    if way == 'on the arm':
        return ON_ARM(hoist)
    one = lambda do, bears, before: dict(do=do, bears=bears, only_when=before)
    up = [one('an arm hooks %s on' % hoist, 'where it came in', 'the plate is locked'), one('take up the slack, raise a little, stop', hoist, 'every hook is closed and seen so; all hoists pull alike'),
          one('raise it clear', hoist, 'it hangs level and still; no person and no arm under it'), one('the plate moves it over the jig, then locks', hoist, 'it is clear of everything on its way')]
    bolt = [one('arms or a person bolt it to the jig', way, 'it stood still before the brakes were shut; it is held with the power off; nothing moves')]
    end = one('let go: arms take off hooks and clamps', 'the jig', 'every bolt is in and tight; the load is taken off slowly and the piece does not follow')
    if way == 'above':
        return up + [one('lower it onto the jig, arms guide it', hoist, 'the plate is locked; the arms only push sideways')] + bolt + [end]
    if way == 'below':
        return [one('an arm clamps it to the platform', 'the lift', 'the lift stands low and locked; it lies flat'), one('the lift raises it to its place', 'the lift', 'every clamp is closed; no arm leans on it')] + bolt + [end]
    return up + [one('lower it onto the lift', hoist, 'the lift stands low and locked; the plate is locked'), one('an arm clamps it to the platform', hoist, 'it lies flat; the ropes still hold it'), one('an arm unhooks it', 'the lift', 'every clamp is closed; the ropes are slack'),
                 one('the lift raises it to its place', 'the lift', 'the hooks are out of the way; no arm leans on it')] + [dict(b, bears='the lift') for b in bolt] + [end]


def build(order):
    o = order
    hk, lk = {'name', 'pull_n', 'falls_most', 'loss', 'loss_basis', 'rope_breaks_n', 'block_kg', 'hook_mm', 'fences', 'hand_kg'}, {'capacity_n', 'low_mm', 'high_mm', 'holds', 'hand_kg'}
    pk = {'name', 'kg', 'jig', 'bolt_mm', 'lug_mm', 'arrives_mm', 'over_mm', 'on_lift', 'jig_bears_n', 'lugs_mm', 'clamps_mm', 'bolts_mm'}
    if set(o) != {'hoists', 'lifts', 'pieces', 'arm'} or set(o['arm']) - {'hand_bears_n'} != {'name', 'holds_kg'} or o['arm']['holds_kg'] <= 0 or not o['pieces'] or any(set(h) - {'even_pull'} != hk for h in o['hoists']) or any(set(x) != lk for x in o['lifts'].values()) or any(set(p) != pk for p in o['pieces']):
        raise ValueError('heavy_lift: an order states arm (name, holds_kg), hoists (%s), lifts {jig: %s}, pieces (%s)' % (', '.join(sorted(hk)), ', '.join(sorted(lk)), ', '.join(sorted(pk))))
    if any(not 0 <= h['loss'] < 1 or not h['loss_basis'] or h['falls_most'] < 1 or min(h['pull_n'], h['rope_breaks_n']) <= 0 or h['block_kg'] < 0 or h['hook_mm'][0] >= h['hook_mm'][1] for h in o['hoists']):
        raise ValueError('heavy_lift: a hoist states a pull and a rope above 0, one fall or more, what a sheave costs (0 to 1) with where that is from, and how far its hook goes')
    if any(set(x) != {'what', 'side', 'rope_n'} or x['side'] not in ('motor', 'load') for h in o['hoists'] for x in h['fences']):
        raise ValueError('heavy_lift: a fence states what it is, its side (motor or load) and rope_n (None = not known)')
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
        row, why4 = _on_arm(o, p)
        if row:
            ways.append(dict(way='on the arm', lift=None, hoists=[row], use=row['use']))
        else:
            no['on the arm'] = why4
        load = p['kg'] * G * STATIC
        jig = 'not known whether the jig bears it' if p['jig_bears_n'] is None else '' if p['jig_bears_n'] >= load else 'the jig bears %.0f N, %.0f asked' % (p['jig_bears_n'], load)
        for w in ways:
            w['hands_mm'] = [list(q) for q in (p['lugs_mm'][:len(w['hoists'])] if w['hoists'] else []) + (p['clamps_mm'] if w['lift'] else []) + p['bolts_mm']]
            w['steps'] = _steps(w['way'], [r['hoist'] for r in w['hoists']], p)
        blocks = {h['name']: h['block_kg'] for h in o['hoists']}
        worst = max([worst] + [p['kg'] + sum(blocks[r['hoist']] for r in w['hoists']) for w in ways if w['hoists']])
        out.append(dict(name=p['name'], kg=p['kg'], amplifies=p['kg'] / o['arm']['holds_kg'], fits=bool(ways) and not jig, jig_why=jig, ways=sorted(ways, key=lambda w: (w['way'] == 'on the arm', len(w['hoists']), w['use']))      # fastened to the piece comes first
                        , no=no))
    return dict(fits=all(p['fits'] for p in out), pieces=out, plate_lift_kg=worst, factors=dict(static=STATIC, rope=ROPE), not_checked=list(NOT_CHECKED))


@read_only
def lift_build(manager=None, order_json=''):
    """the analysis shelving-heavy-lift: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError, AttributeError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
