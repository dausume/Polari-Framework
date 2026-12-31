"""
@module controlspace.custom.control_timing

THE TIMING PROFILE OF ONE IMPLEMENTATION OF A LOOP (cs-13): how long the real microcontroller setup takes to do what
the control systems ask of it, kept as SIMPLIFIED TIMING in the control systems model.

Why (Dustin, 2026-12-29): the microcontroller's profiled behaviour (interpreted against compiled control, swapping a
controller in and out) "should be saved as simplified timing for actions and movements into the control systems model
in respect to the specific arm with specific implementation", so that the control systems carried into the simplified
(MuJoCo) side "are still simplified but can be constrained in terms of poses and timing in the way the real arm is".

A profile is one ControlTimingProfile row: which arm and joint (None until it is bound to one), which board and build,
and a list of timings. One timing = one ACTION, how many seconds it took, and where that number comes from:

    step           one control period's computation, per design and FORM (compiled | interpreted)
    part           one program part: from the first byte sent to the last byte of its answer
    load           a whole program over the link, parts sent one after the other, each when the last was answered
    select         running a program out of the kept library
    use-core       putting the loop on the compiled core (it holds from then)
    use-program    putting the loop on the program
    restart-hold   from a restart to the first report (a build that holds at restart is holding by then)
    restart-drive  from a restart to the holding loop's first drive (a build that holds at restart; before restart-hold)
    keep           storing a program in the kept library

A timing whose seconds is None was NOT MEASURED; asking for it is refused, it is never read as 0.

THE RANGE OF A TIMING, AND SAMPLES OF IT (cs-13b). A timing may also state a shortest and a longest time with where
they come from: measured (a step's best and worst period), or ESTIMATED FROM BYTE COUNTS for an action on the link
(wire_range: the request's and the answer's bytes at the baud rate plus a stated processing time; at most one frame
that was already leaving is waited for), widened to hold what was measured. samples() draws n times from it for a
simulation: the shortest and the longest are always among them, the rest are plain random between the two, and every
simulation draws again with its own seed. Dustin, 2026-12-29: the purpose "is not to be a perfect simulation but to
across training runs ensure that in a chaotic reality our model can come to the correct solution". So the shape of the
draw is not a model of the chip; only its two ends are tied to it.

What the simplified side takes from a profile is simplified(): for each design and form, the computation's share of the
period it must fit; for each design, how long a swap takes and how long of that the core holds; and the name of the
pose set that limits the arm's poses. No waveform, no register, no byte: only seconds.

@consumers controlspace selftests; the simplified simulation side (a swap there takes swap()['total_s'], during which
the joint is held by its core controller)
"""
import json

ACTIONS = ('step', 'part', 'load', 'select', 'use-core', 'use-program', 'restart-hold', 'restart-drive', 'keep')
FORMS = ('compiled', 'interpreted')
VIAS = ('load', 'select')
CLASS = 'ControlTimingProfile'
#: (field, type, meaning): the fields of the ControlTimingProfile class, exactly
FIELDS = [
    ('name', 'str', 'the profile'),
    ('arm', 'str', 'the specific arm it is of (empty = not bound to an arm yet)'),
    ('joint', 'str', 'the joint of that arm (empty = not bound)'),
    ('binding_name', 'str', 'the ControlBinding it profiles (empty = none)'),
    ('board', 'str', 'the board or chip'),
    ('implementation_json', 'str', 'the build: clock, tick, baud, capacities, core design, what it does at restart, the hash of its files'),
    ('timings_json', 'str', 'the list of timings: action, design, form, seconds (null = not measured), cycles, basis, and its range '
                            '(min_seconds, max_seconds, range_basis; null = none stated)'),
    ('pose_set', 'str', 'the arm sample set that limits the poses (empty = none stated)'),
    ('measured_on', 'str', 'what the timings were measured on (a simulated chip is not the real one)'),
    ('notes', 'str', ''),
    ('is_prior', 'bool', ''),
    ('provenance_id', 'str', ''),
]


def entry(action, seconds, basis, design='', form='', cycles=None, min_seconds=None, max_seconds=None, range_basis=''):
    """One timing, checked. seconds None = not measured (the basis says why). min_seconds / max_seconds: its range, both or
    neither, with range_basis saying where the two come from; a measured seconds lies inside it."""
    if action not in ACTIONS:
        raise ValueError('timing action %r: one of %s' % (action, ', '.join(ACTIONS)))
    if (action == 'step') != (form in FORMS) or (action != 'step' and form):
        raise ValueError('timing %r: a step states its form (%s); no other action has one' % (action, ' | '.join(FORMS)))
    if action in ('step', 'load') and not design:
        raise ValueError('timing %r: state the design' % action)
    if seconds is not None and (isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not seconds > 0):
        raise ValueError('timing %r: seconds %r must be a positive number, or None for not measured (never 0)' % (action, seconds))
    if cycles is not None and (isinstance(cycles, bool) or not isinstance(cycles, int) or cycles <= 0):
        raise ValueError('timing %r: cycles %r must be a positive whole number or None' % (action, cycles))
    if not basis or not str(basis).strip():
        raise ValueError('timing %r: state its basis (where the number comes from, or why there is none)' % action)
    if (min_seconds is None) != (max_seconds is None):
        raise ValueError('timing %r: state both ends of its range, or neither' % action)
    if min_seconds is not None:
        for v in (min_seconds, max_seconds):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0:
                raise ValueError('timing %r: a range end %r must be a positive number (never 0)' % (action, v))
        if min_seconds > max_seconds or (seconds is not None and not min_seconds - 1e-12 <= seconds <= max_seconds + 1e-12):
            raise ValueError('timing %r: its range %g..%g s must be in order and hold its measured %r s' % (action, min_seconds, max_seconds, seconds))
        if not range_basis or not str(range_basis).strip():
            raise ValueError('timing %r: state where its range comes from' % action)
    elif range_basis:
        raise ValueError('timing %r: a range basis with no range' % action)
    return dict(action=action, design=design, form=form, seconds=None if seconds is None else float(seconds), cycles=cycles, basis=str(basis),
                min_seconds=None if min_seconds is None else float(min_seconds), max_seconds=None if max_seconds is None else float(max_seconds),
                range_basis=str(range_basis or ''))


def wire_range(request_bytes, answer_bytes, baud, processing_s, blocking_bytes, bits_per_byte=10):
    """The shortest and longest plausible time of one request-and-answer on a serial link, FROM BYTE COUNTS -> (min s, max s).
        min = (request + answer bytes) * bits per byte / baud + processing_s
        max = min + blocking_bytes * bits per byte / baud      (the answer waits for one frame that was already leaving)
    processing_s is the caller's, with its source (e.g. measured on the simplest action). bits_per_byte 10 = 8 data bits,
    one start and one stop bit (8N1). It is an estimate: more than one frame in the way, a slow check or a write to kept
    storage are not in it."""
    for k, v in (('request_bytes', request_bytes), ('answer_bytes', answer_bytes), ('baud', baud), ('blocking_bytes', blocking_bytes)):
        if isinstance(v, bool) or not isinstance(v, int) or v < (0 if k == 'blocking_bytes' else 1):
            raise ValueError('wire_range: %s %r must be a whole number' % (k, v))
    if processing_s is None or processing_s < 0:
        raise ValueError('wire_range: state processing_s (the time that is not bytes on the wire)')
    byte_s = bits_per_byte / float(baud)
    lo = (request_bytes + answer_bytes) * byte_s + processing_s
    return lo, lo + blocking_bytes * byte_s


def widened(lo, hi, measured):
    """An estimated range made to hold what was measured -> (min, max, how many of the measurements lay outside it)."""
    out = sum(1 for m in measured if m < lo - 1e-12 or m > hi + 1e-12)
    return min([lo] + list(measured)), max([hi] + list(measured)), out


def samples(p, action, design, form, n, seed):
    """n times for the action in ONE simulation: the range's shortest and longest are both among them (at random places),
    the others are uniform between the two. seed: this simulation's (a whole number; the same seed gives the same list, so
    a run can be replayed; a new simulation states a new one). A timing with no range gives its one measured time n times.
    Refused: a timing that was not measured and has no range."""
    import random
    if isinstance(n, bool) or not isinstance(n, int) or n < 2:
        raise ValueError('samples: n %r, at least 2 (the shortest and the longest)' % (n,))
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError('samples: state this simulation\'s seed (a whole number)')
    t = find(p, action, design, form)
    what = ' '.join(x for x in (action, design, form) if x)
    if t is None:
        raise ValueError("timing profile '%s' has no timing for %s" % (p['name'], what))
    if t['min_seconds'] is None:
        return [seconds(p, action, design, form)] * n
    rng = random.Random('%s|%s|%d' % (p['name'], what, seed))
    out = [rng.uniform(t['min_seconds'], t['max_seconds']) for _ in range(n)]
    i, j = rng.sample(range(n), 2)
    out[i], out[j] = t['min_seconds'], t['max_seconds']
    return out


def draw(p, n, seed):
    """Every timing of the profile sampled for one simulation -> {(action, design, form): [n seconds]}; what cannot be sampled
    (not measured, no range) is left out and listed under the key 'not_sampled'."""
    out, no = {}, []
    for t in p['timings']:
        key = (t['action'], t['design'], t['form'])
        if t['seconds'] is None and t['min_seconds'] is None:
            no.append(' '.join(x for x in key if x))
        else:
            out[key] = samples(p, t['action'], t['design'], t['form'], n, seed)
    out['not_sampled'] = no
    return out


def profile(name, arm, joint, binding_name, board, implementation, timings, pose_set, measured_on, notes):
    """A profile, checked -> dict. arm / joint / binding_name / pose_set None = not bound, stated as such by the caller.
    implementation: dict of the build's own facts (at least f_cpu_hz, tick_hz, baud)."""
    if not name or not board or not measured_on:
        raise ValueError('timing profile: state its name, its board and what it was measured on')
    for k in ('f_cpu_hz', 'tick_hz', 'baud'):
        if not isinstance((implementation or {}).get(k), int) or implementation[k] <= 0:
            raise ValueError('timing profile %r: the implementation states %s (a positive whole number)' % (name, k))
    seen, out = set(), []
    for t in timings:
        e = entry(t['action'], t['seconds'], t['basis'], t.get('design', ''), t.get('form', ''), t.get('cycles'),
                  t.get('min_seconds'), t.get('max_seconds'), t.get('range_basis', ''))
        key = (e['action'], e['design'], e['form'])
        if key in seen:
            raise ValueError('timing profile %r: %s stated twice' % (name, key))
        seen.add(key)
        out.append(e)
    return dict(name=name, arm=arm, joint=joint, binding_name=binding_name, board=board, implementation=dict(implementation),
                timings=out, pose_set=pose_set, measured_on=measured_on, notes=notes or '')


def row(p, is_prior=False, provenance_id=''):
    """The profile as the fields of a ControlTimingProfile row (None -> empty text: not bound)."""
    return dict(name=p['name'], arm=p['arm'] or '', joint=p['joint'] or '', binding_name=p['binding_name'] or '', board=p['board'],
                implementation_json=json.dumps(p['implementation'], sort_keys=True), timings_json=json.dumps(p['timings'], sort_keys=True),
                pose_set=p['pose_set'] or '', measured_on=p['measured_on'], notes=p['notes'], is_prior=is_prior, provenance_id=provenance_id)


def from_row(r):
    """A ControlTimingProfile row (object or dict) back to a checked profile."""
    g = (lambda k: r[k]) if isinstance(r, dict) else (lambda k: getattr(r, k))
    return profile(g('name'), g('arm') or None, g('joint') or None, g('binding_name') or None, g('board'), json.loads(g('implementation_json')),
                   json.loads(g('timings_json')), g('pose_set') or None, g('measured_on'), g('notes'))


def keep(manager, p, is_prior=False, provenance_id='controlspace-timing-profile'):
    """Keep the profile as a ControlTimingProfile row."""
    from controlspace.custom.control_analyses import _keep
    _keep(manager, CLASS, row(p, is_prior, provenance_id), 'controlspace timing profile')
    return p['name']


def load_file(path):
    with open(path) as f:
        d = json.load(f)
    return profile(d['name'], d['arm'], d['joint'], d['binding_name'], d['board'], d['implementation'], d['timings'], d['pose_set'],
                   d['measured_on'], d['notes'])


# ---------------------------------------------------------------- reading a profile
def find(p, action, design='', form=''):
    """The timing entry, or None when the profile has no such entry at all."""
    return next((t for t in p['timings'] if (t['action'], t['design'], t['form']) == (action, design, form)), None)


def seconds(p, action, design='', form=''):
    """How long the action takes. Refused when the profile has no such timing or it was not measured: never 0."""
    t = find(p, action, design, form)
    what = ' '.join(x for x in (action, design, form) if x)
    if t is None:
        raise ValueError("timing profile '%s' has no timing for %s" % (p['name'], what))
    if t['seconds'] is None:
        raise ValueError("timing profile '%s': %s was not measured (%s)" % (p['name'], what, t['basis']))
    return t['seconds']


def rate(p, design, form, period_s):
    """Does one period's computation fit the period? -> dict(step_s, period_s, fraction, fits, note).
    Only the controller's own step is counted: the sensor's conversion, the link and the tick's handler are not."""
    if not period_s or period_s <= 0:
        raise ValueError('rate: state the period in seconds')
    s = seconds(p, 'step', design, form)
    return dict(step_s=s, period_s=period_s, fraction=s / period_s, fits=s < period_s,
                note='the controller\'s step only; conversion, link and tick handler are not in it')


def swap(p, design, via):
    """Changing the running program with the loop on, through the core -> dict(total_s, hold_s, steps [(what, seconds)]).
    via 'load': the program comes over the link; 'select': it is run out of the kept library.
    hold_s is how long the CORE holds the joint: from the answer to use-core to the answer to use-program."""
    if via not in VIAS:
        raise ValueError('swap: via %r, one of %s' % (via, ', '.join(VIAS)))
    steps = [('use-core', seconds(p, 'use-core')),
             (via, seconds(p, 'load', design) if via == 'load' else seconds(p, 'select')),
             ('use-program', seconds(p, 'use-program'))]
    return dict(total_s=sum(s for _w, s in steps), hold_s=steps[1][1] + steps[2][1], steps=steps)


def plan(p, t_s, design, via):
    """A swap asked at t_s, as the simplified side plays it -> [(time s, what the loop does from then)]."""
    sw = swap(p, design, via)
    t1 = t_s + sw['steps'][0][1]
    return [(t_s, 'asked: the running program goes on'), (t1, 'on the core: holds where it stood'),
            (t_s + sw['total_s'], "on program '%s': starts from rest, holding" % design)]


def simplified(p, periods):
    """What the simplified simulation side takes from the profile -> dict.
    periods: {design: period_s} for the designs whose step is to be checked against their period.
    Everything that was not measured is LISTED under 'not_measured' and left out; nothing is filled in."""
    out = dict(name=p['name'], arm=p['arm'], joint=p['joint'], board=p['board'], measured_on=p['measured_on'], pose_set=p['pose_set'],
               step={}, swap={}, restart_hold_s=None, restart_drive_s=None, not_measured=[])
    for t in p['timings']:
        if t['seconds'] is None:
            out['not_measured'].append(' '.join(x for x in (t['action'], t['design'], t['form']) if x))
    for t in p['timings']:
        if t['action'] == 'step' and t['seconds'] is not None and t['design'] in periods:
            out['step'].setdefault(t['design'], {})[t['form']] = rate(p, t['design'], t['form'], periods[t['design']])
    for d in sorted({t['design'] for t in p['timings'] if t['action'] == 'load' and t['seconds'] is not None}):
        out['swap'].setdefault(d, {})['load'] = swap(p, d, 'load')
    sel = find(p, 'select')
    if sel is not None and sel['seconds'] is not None and find(p, 'use-core') and find(p, 'use-program'):
        out['swap']['(a kept program)'] = dict(select=swap(p, '', 'select'))
    rh = find(p, 'restart-hold')
    if rh is not None and rh['seconds'] is not None:
        out['restart_hold_s'] = rh['seconds']
    rd = find(p, 'restart-drive')
    if rd is not None and rd['seconds'] is not None:
        out['restart_drive_s'] = rd['seconds']
    return out
