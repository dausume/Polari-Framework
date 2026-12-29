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
    keep           storing a program in the kept library

A timing whose seconds is None was NOT MEASURED; asking for it is refused, it is never read as 0.

What the simplified side takes from a profile is simplified(): for each design and form, the computation's share of the
period it must fit; for each design, how long a swap takes and how long of that the core holds; and the name of the
pose set that limits the arm's poses. No waveform, no register, no byte: only seconds.

@consumers controlspace selftests; the simplified simulation side (a swap there takes swap()['total_s'], during which
the joint is held by its core controller)
"""
import json

ACTIONS = ('step', 'part', 'load', 'select', 'use-core', 'use-program', 'restart-hold', 'keep')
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
    ('timings_json', 'str', 'the list of timings: action, design, form, seconds (null = not measured), cycles, basis'),
    ('pose_set', 'str', 'the arm sample set that limits the poses (empty = none stated)'),
    ('measured_on', 'str', 'what the timings were measured on (a simulated chip is not the real one)'),
    ('notes', 'str', ''),
    ('is_prior', 'bool', ''),
    ('provenance_id', 'str', ''),
]


def entry(action, seconds, basis, design='', form='', cycles=None):
    """One timing, checked. seconds None = not measured (the basis says why)."""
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
    return dict(action=action, design=design, form=form, seconds=None if seconds is None else float(seconds), cycles=cycles, basis=str(basis))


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
        e = entry(t['action'], t['seconds'], t['basis'], t.get('design', ''), t.get('form', ''), t.get('cycles'))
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
               step={}, swap={}, restart_hold_s=None, not_measured=[])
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
    return out
