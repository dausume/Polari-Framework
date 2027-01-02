"""
@module assembly_orchestrator.custom.ao_bench_study

WHICH ARMS, GRIPPERS, HOIST AND HELPERS DOES AN ASSEMBLY NEED? (Dustin 2027-01-01: a study of arm and gripper combinations as well as hoist combinations needed to manipulate the parts of an assembly.) Every bench is asked every job of every step; the answer
is who does it, or what is lacking. Then the benches with nothing lacking, smallest first, and what each of their devices is there for.

  jobs(steps, turns)        what has to be done: grip each part, screw it, set the step's sub-assembly in, turn the whole over, lift it out at the end
  judge(bench, jobs, rows)  one bench -> dict(lacks [(step, job, why)], changes (of fingers or hands), by {job: {who: count}})
  grow(**lists)             benches over every combination of the lists
  study(benches, jobs, rows) -> dict(ok [benches that lack nothing, fewest devices first], best_short (those that lack least), all)
  why_each(bench, jobs, rows)  leave one device out at a time: what is lacking then. A device that changes nothing is not needed

steps: [dict(name, parts [as robot_grippers.gripper_fingers.hold takes them, with count], screws (how many), kg (all of it))], in order; the first step is the base the others are set into. turns: [dict(before (step), kg)].
bench: dict(arms (our gripper on plan A, its fingers changed as needed), carries_kg (each arm), suction (arms given to suction), racks (wide plates stand on edge, and so does any other part that nothing takes lying flat), shaped (fingers or nests made for SMALL parts, up to SHAPED_MOST mm, that nothing else holds: TO BE DESIGNED), driver 'gantry' | 'arm' (one MORE arm, given to the screwdriver: an arm whose gripper is fixed cannot take one) | '',
       hoist_kg (0: none), cradle True | False). Our screwdriver weighs driver_kg: an arm takes it only if it carries that.
A PART TOO HEAVY FOR AN ARM, or one of HOOK_LEAST or more that no finger holds, hangs on the hoist; an arm only hooks it on and guides it (shelving heavy_lift: that is the way meant). Whether it has a place to hook on is not asked here.
One holds the part in its place, another drives the screw: so the screwdriver is always a device of its own.
NOT here: reach, room, collisions, time, accuracy, cables and belts to thread, screws from the side on a gantry driver (the cradle turns the work), feeding screws. So 'lacks nothing' means NOT YET SHOWN IMPOSSIBLE, no more. kg, mm; pure.
"""
import itertools
import json
from types import SimpleNamespace as N

from robot_grippers.custom import gripper_checks as C

KEYS = ('arms', 'carries_kg', 'suction', 'racks', 'shaped', 'driver', 'hoist_kg', 'cradle')
HOOK_LEAST = 0.5                                                     # kg, ASSUMED: below this a part is not worth a sling, so a part no finger holds is then a lack
SHAPED_MOST = 60.0
#: a plate this wide and this thin is stood on edge in a rack, when there are racks
RACK_WIDE, RACK_THIN = 60.0, 15.0


def jobs(steps, turns):
    out, built = [], 0.0
    for i, s in enumerate(steps):
        out += [dict(step=s['name'], job='turn', kg=t['kg']) for t in turns if t['before'] == s['name']]
        out.append(dict(step=s['name'], job='grip', parts=s['parts']))
        if s['screws']:
            out.append(dict(step=s['name'], job='screw', count=s['screws']))
        if i:
            out.append(dict(step=s['name'], job='set in', kg=s['kg']))
        built += s['kg']
    return out + [dict(step='finished', job='lift out', kg=built)]


def _manager(rows, carries_kg):
    seats = {i: N(**dict(vars(s), carries_kg=carries_kg)) for i, s in enumerate(rows['ArmHandSeat'])}
    return N(objectTables=dict(GripperHand=dict(enumerate(rows['GripperHand'])), GripperFinger=dict(enumerate(rows['GripperFinger'])), ArmHandSeat=seats))


def _grip(b, parts, rows, safety, kept):
    """the grippers' own answer for these parts; kept: answers already worked out"""
    seats = ['plan-a-gripper'] * b['arms'] + ['plan-a-suction'] * b['suction']
    key = (tuple(seats), b['carries_kg'], b['racks'], safety, id(parts))
    if key not in kept:
        v = [dict(p, lies='edge') if b['racks'] and p['shape'] == 'box' and sorted(p['size_mm'])[1] > RACK_WIDE and min(p['size_mm']) <= RACK_THIN else p for p in parts]
        m = _manager(rows, b['carries_kg'])
        kept[key] = C.bench(m, v, seats, safety)
        if b['racks'] and kept[key]['ok'] and kept[key]['nobody']:
            v = [dict(p, lies='edge') if p['name'] in kept[key]['nobody'] and p['shape'] == 'box' else p for p in v]
            kept[key] = C.bench(m, v, seats, safety)
        if not kept[key]['ok']:
            raise ValueError('ao_bench_study: %s' % kept[key]['error'])
    return kept[key]


def judge(b, todo, rows, driver_kg, safety=2.0, kept=None):
    if set(b) != set(KEYS) or b['driver'] not in ('gantry', 'arm', '') or b['arms'] + b['suction'] < 1:
        raise ValueError('ao_bench_study: a bench states %s, and has an arm' % ', '.join(KEYS))
    kept = {} if kept is None else kept
    lacks, by, changes, made = [], {}, 0, set()

    def done(job, who):
        by.setdefault(job, {})[who] = by.setdefault(job, {}).get(who, 0) + 1

    for j in todo:
        k = j['job']
        if k == 'grip':
            r = _grip(b, j['parts'], rows, safety, kept)
            changes += r['different_changes']
            size = {p['name']: max(p['size_mm']) for p in j['parts']}
            heavy = {p['name']: p['g'] / 1000.0 for p in j['parts']}
            for p in r['nobody']:
                if b['shaped'] and size[p] <= SHAPED_MOST and heavy[p] <= b['carries_kg']:
                    made.add(p)
                elif heavy[p] >= min(HOOK_LEAST, b['carries_kg']) and b['arms'] and b['hoist_kg'] >= heavy[p]:      # too heavy, or no finger holds it: a stronger arm is never worse off than a weak one
                    done('heavy part', 'hoist, an arm hooks it on')
                elif heavy[p] > b['carries_kg']:
                    lacks.append((j['step'], k, '%s, %.1f kg, is too heavy for the arms%s' % (p, heavy[p], '' if b['hoist_kg'] else ', no hoist')))
                else:
                    lacks.append((j['step'], k, 'nothing holds %s' % p))
            done(k, 'grippers')
        elif k == 'screw':
            if b['driver'] == 'gantry':
                done(k, 'gantry')
            elif b['driver'] == 'arm' and b['carries_kg'] < driver_kg:
                lacks.append((j['step'], k, 'an arm carries %g kg, the screwdriver weighs %g' % (b['carries_kg'], driver_kg)))
            elif b['driver'] == 'arm':
                done(k, 'arm')
            else:
                lacks.append((j['step'], k, 'no screwdriver'))
        elif k in ('set in', 'lift out'):
            n = next((i for i in range(1, b['arms'] + 1) if j['kg'] <= i * b['carries_kg']), None)
            if n:
                done(k, 'one arm' if n == 1 else '%d arms' % n)
            elif b['hoist_kg'] >= j['kg']:
                done(k, 'hoist')
            else:
                lacks.append((j['step'], k, '%.1f kg: the arms bear %.1f together, %s' % (j['kg'], b['arms'] * b['carries_kg'], 'no hoist' if not b['hoist_kg'] else 'the hoist %g' % b['hoist_kg'])))
        elif b['cradle']:
            done(k, 'cradle')
        elif b['arms'] >= 2 and 2 * b['carries_kg'] >= j['kg']:
            done(k, 'two arms')
        else:
            lacks.append((j['step'], k, '%.1f kg to turn over: no cradle, two arms bear %.1f' % (j['kg'], min(2, b['arms']) * b['carries_kg'])))
    return dict(bench=b, lacks=lacks, changes=changes, by=by, to_design=sorted(made), devices=devices(b))


def devices(b):
    return b['arms'] + b['suction'] + bool(b['racks']) + bool(b['shaped']) + bool(b['driver']) + bool(b['hoist_kg']) + bool(b['cradle'])


def grow(**lists):
    if set(lists) != set(KEYS):
        raise ValueError('ao_bench_study: lists for %s' % ', '.join(KEYS))
    return [b for b in (dict(zip(KEYS, v)) for v in itertools.product(*(lists[k] for k in KEYS))) if b['arms'] + b['suction'] > 0]


def study(benches, todo, rows, driver_kg, safety=2.0):
    kept = {}
    every = [judge(b, todo, rows, driver_kg, safety, kept) for b in benches]
    ok = sorted((r for r in every if not r['lacks']), key=lambda r: (r['devices'], r['changes'], r['bench']['carries_kg']))
    least = min(len(r['lacks']) for r in every)
    return dict(ok=ok, least=least, best_short=sorted((r for r in every if len(r['lacks']) == least), key=lambda r: r['devices']), all=every)


def why_each(b, todo, rows, driver_kg, safety=2.0):
    out = {}
    for k, less in (('one arm fewer', dict(arms=b['arms'] - 1)), ('no suction arm', dict(suction=0)), ('no racks', dict(racks=False)), ('no shaped fingers', dict(shaped=False)), ('no screwdriver', dict(driver='')), ('no hoist', dict(hoist_kg=0.0)), ('no cradle', dict(cradle=False))):
        c = dict(b, **less)
        if c == b or c['arms'] < 0 or c['arms'] + c['suction'] < 1:
            continue
        full, r = judge(b, todo, rows, driver_kg, safety), judge(c, todo, rows, driver_kg, safety)
        out[k] = dict(lacks=r['lacks'], more_changes=r['changes'] - full['changes'])
    return out


def rows_from_seed():
    """the module's own seeds as rows, for a study without a server"""
    from robot_grippers import robot_grippers_seed as R
    some = dict(finger_mount='', mass_kg=None), dict(force_n=None, opens_mm=None, holds_without_power='no', finger_mount='', fixed_finger_ref='', coupling='', mass_kg=None), dict(hand_ref='', coupling='', why_fixed='')
    return dict(GripperFinger=[N(**dict(some[0], **r)) for r in R.SEED_GRIPPER_FINGERS], GripperHand=[N(**dict(some[1], **r)) for r in R.SEED_GRIPPER_HANDS], ArmHandSeat=[N(**dict(some[2], **r)) for r in R.SEED_ARM_HAND_SEATS])


def steps_from_kit(kit, shapes, round_names, smooth, patch_mm, grooves=None):
    """a maker_kits parts list and its shapes -> (steps, turns)"""
    from robot_grippers.custom import kit_parts as K
    by = K.parts(kit['parts'], shapes, round_names, smooth, patch_mm, grooves)
    steps = []
    for s in kit['order']:
        own = [(p, p['sections'][s]) for p in kit['parts'] if s in p['sections']]
        steps.append(dict(name=s, parts=by[s], screws=sum(n for p, n in own if p.get('screw')), kg=sum(p['g'] * n for p, n in own) / 1000.0))
    return steps, [dict(before=t['before'], kg=t['kg']) for t in (kit.get('turning') or {}).get('turns', [])]
