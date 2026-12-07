"""
@module mech.custom.animation.timeline

Motion script -> timeline. Pure Python; the Blender renderer and the HTML viewer both play THIS output, so they
cannot disagree.

Layout in time: title card, then per step [appear | move | hold], with a chapter card whenever the chapter changes
(one chapter per sub-assembly build, then the main assembly), then a summary card.
  appear  APPEAR_S: the step's bodies are shown at their start pose, highlighted
  move    max(MIN_MOVE_S, duration_hint_s) at constant rate (the recorded path, not eased)
  hold    HOLD_S: the step's end state with its proof on screen
A repeated identical step (same chapter kind, title, variants moved and motion sizes) plays at `repeat_speed`; if the
total still exceeds `max_duration_s`, all step phases are scaled by one factor; each caption states its speed.

Motion paths (exact for the three contract kinds):
  linear  position lerped, orientation fixed (a change of orientation is reported as a script error and slerped)
  rotate  q(u) = R(axis, u*angle) q0; position about a pivot c on the axis line solved from the two poses
  screw   rotation u * turns * 360 deg (sign: right-hand about the direction of advance; left-hand if only that fits
          the end orientation), coupled with an advance of u * |turns| * pitch along the axis
  pos(u) = c + R(u*theta)(p0 - c) + u * residual, residual = p1 - (c + R(theta)(p0 - c)) (the axial advance), so the
  end pose is reached exactly. With whole turns the pivot is not determined by the poses: the axis is taken through
  the body origin (the contract has no axis point; see report).
Keys are emitted so that keyframes.sample() reproduces the exact path within keyframes.POSITION_TOL_MM.

Display states of a step: proven (grade valid), provisional (animated, "unverified path" marker), failed (grade
invalid: the bodies flash at their start pose and never reach the final pose; the blocking reason is shown),
not-reached (proof.coverage or proof.level says not reached: shown at the start pose, not animated).
"""
import hashlib
import json
import math

from mech.custom.animation import keyframes as kf

APPEAR_S, MIN_MOVE_S, DEFAULT_MOVE_S, HOLD_S = 0.6, 1.2, 2.0, 1.0
MIN_PHASE_S = 0.15
POSE_TOL_MM, ROT_TOL_RAD = 0.01, 1e-3
DEFAULTS = dict(max_duration_s=240.0, repeat_speed=4.0)


def fmt(v):
    """A number exactly as the script holds it (JSON repr, never rounded)."""
    return json.dumps(v)


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _add(a, b):
    return [x + y for x, y in zip(a, b)]


def _scale(a, s):
    return [x * s for x in a]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a):
    n = _norm(a)
    return [x / n for x in a]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def pose_q(p):
    return list(p['pos']), kf.mat_to_quat(p['rot'])


def same_pose(a, b):
    (pa, qa), (pb, qb) = pose_q(a), pose_q(b)
    return _norm(_sub(pa, pb)) <= POSE_TOL_MM and kf.qangle(qa, qb) <= ROT_TOL_RAD


class Path:
    """The exact path of one motion; at(u) for u in [0, 1]; key_us() the parameters to emit as keys."""

    def __init__(self, mo, errors, where):
        self.p0, self.q0 = pose_q(mo['start_pose'])
        self.p1, self.q1 = pose_q(mo['end_pose'])
        self.kind, self.theta, self.c, self.axis = mo['kind'], 0.0, list(self.p0), [0.0, 0.0, 1.0]
        self.notes = []
        if self.kind == 'linear':
            if kf.qangle(self.q0, self.q1) > ROT_TOL_RAD:
                errors.append(dict(where, code='linear-rotates', detail='a linear motion changes orientation by %.3f deg'
                                   % math.degrees(kf.qangle(self.q0, self.q1))))
            self.residual = _sub(self.p1, self.p0)
            self.qc1 = None
            return
        a = self.axis = _unit(mo['axis'])
        d = _sub(self.p1, self.p0)
        axial = _dot(d, a)
        if self.kind == 'rotate':
            cands = [math.radians(mo['angle_deg'])]
        else:
            mag = abs(mo['turns']) * 2 * math.pi
            sgn = 1.0 if (axial > 1e-9 or (abs(axial) <= 1e-9 and mo['turns'] >= 0)) else -1.0
            cands = [sgn * mag, -sgn * mag]
            want = abs(mo['turns']) * mo['pitch_mm']
            if abs(abs(axial) - abs(want)) > POSE_TOL_MM:
                errors.append(dict(where, code='screw-advance', detail='poses advance %s mm along the axis, turns x pitch '
                                   'is %s mm' % (fmt(round(axial, 6)), fmt(round(want, 6)))))
        self.theta = None
        for th in cands:
            if kf.qangle(kf.qmul(kf.axis_angle_quat(a, th), self.q0), self.q1) <= ROT_TOL_RAD:
                self.theta = th
                break
        if self.theta is None:
            self.theta = cands[0]
            off = math.degrees(kf.qangle(kf.qmul(kf.axis_angle_quat(a, self.theta), self.q0), self.q1))
            errors.append(dict(where, code='rotation-mismatch', detail='end orientation is %.1f deg away from the start turned '
                               '%s deg about the axis; shown ending at the script\'s end pose' % (off, fmt(round(math.degrees(abs(self.theta)), 3)))))
            self.qc1 = kf.qmul(kf.axis_angle_quat(a, -self.theta), self.q1)
        else:
            self.qc1 = None
            if self.kind == 'screw' and self.theta != cands[0]:
                self.notes.append('left-hand rotation')
        # pivot c on the axis line, in the plane perpendicular to the axis
        e1 = _unit(_cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0]))
        e2 = _cross(a, e1)
        th = self.theta
        if abs(math.remainder(th, 2 * math.pi)) < 1e-6:
            self.c = list(self.p0)
            self.notes.append('axis through the body origin (whole turns: pivot not fixed by the poses)')
        else:
            R = kf.axis_angle_quat(a, th)
            rhs = _sub(self.p1, kf.qrotate(R, self.p0))
            bx, by = _dot(rhs, e1), _dot(rhs, e2)
            # (I - R) restricted to span(e1, e2): [[1-cos, sin], [-sin, 1-cos]]
            co, si = math.cos(th), math.sin(th)
            det = (1 - co) ** 2 + si * si
            cx = ((1 - co) * bx - si * by) / det
            cy = (si * bx + (1 - co) * by) / det
            self.c = _add(_add(_scale(e1, cx), _scale(e2, cy)), _scale(a, _dot(self.p0, a)))
        end = _add(self.c, kf.qrotate(kf.axis_angle_quat(a, th), _sub(self.p0, self.c)))
        self.residual = _sub(self.p1, end)
        perp = _sub(self.residual, _scale(a, _dot(self.residual, a)))
        if _norm(perp) > POSE_TOL_MM:
            errors.append(dict(where, code='off-axis-translation', detail='%.4f mm of the motion is not explained by the '
                               'rotation about the axis' % _norm(perp)))

    def at(self, u):
        if self.kind == 'linear':
            return _add(self.p0, _scale(self.residual, u)), kf.slerp(self.q0, self.q1, u)
        R = kf.axis_angle_quat(self.axis, self.theta * u)
        pos = _add(_add(self.c, kf.qrotate(R, _sub(self.p0, self.c))), _scale(self.residual, u))
        base = self.q0 if self.qc1 is None else kf.slerp(self.q0, self.qc1, u)
        return pos, kf.qnorm(kf.qmul(R, base))

    def key_us(self):
        if self.kind == 'linear':
            return [0.0, 1.0]
        a = self.axis
        rv = _sub(self.p0, self.c)
        r = _norm(_sub(rv, _scale(a, _dot(rv, a))))
        tol = kf.POSITION_TOL_MM
        dmax = math.radians(kf.MAX_KEY_ANGLE_DEG)
        if r > tol:
            dmax = min(dmax, 2 * math.acos(1 - tol / r))
        n = max(1, int(math.ceil(abs(self.theta) / dmax - 1e-9)))
        return [k / n for k in range(n + 1)]


def _key(t, pos, q):
    return [round(t, 4)] + [round(c, 4) for c in pos] + [round(c, 7) for c in q]


def step_state(st):
    pr = st['proof']
    cov = ' '.join(str(pr.get(k) or '') for k in ('coverage', 'level')).lower()
    if 'not reached' in cov or 'not-reached' in cov or 'unreached' in cov:
        return 'not-reached'
    if pr['grade'] == 'invalid':
        return 'failed'
    if 'approximately placed' in str(pr.get('level') or '').lower():
        return 'approximate'          # its own amber band, never PROVEN
    return {'valid': 'proven', 'provisional': 'provisional'}[pr['grade']]


GRADE_WORDS = {'proven': '✓ PROVEN (grade valid)', 'provisional': '~ PROVISIONAL: unverified path',
               'failed': '✗ FAILED: step not completed', 'approximate': '≈ APPROXIMATELY PLACED: free in the slot until held', 'not-reached': '- NOT REACHED: no proof yet'}
VERDICT_WORDS = {'pass': '✓ PASS', 'fail': '✗ FAIL', 'gap': '? GAP'}
PHYSICS = [('insertion_force_n', 'Insertion force', 'N'), ('torque_nm', 'Torque', 'N·m'),
           ('clamp_n', 'Clamp force', 'N'), ('turns', 'Turns', ''), ('stable_after', 'Stable after step', ''),
           ('support_margin_mm', 'Support margin', 'mm')]


def sig3(v):
    """A number to 3 significant figures for the on-screen card (the exact value stays in node.json)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if v == 0:
        return '0'
    d = 2 - int(math.floor(math.log10(abs(v))))
    r = round(v, d)
    t = ('%.*f' % (max(d, 0), r)) if d > 0 else ('%d' % int(round(r)))
    return t.rstrip('0').rstrip('.') if '.' in t else t


def clean_text(t):
    """Script text for the screen: literal \\uXXXX escapes decoded, runs of spaces collapsed."""
    import re
    t = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), str(t))
    return re.sub(r'\s+', ' ', t).strip()


def _v3(v, unit=''):
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
        s = '%s to %s' % (sig3(v[0]), sig3(v[1])) if v[0] != v[1] else sig3(v[0])
    else:
        s = sig3(v)
    return s + (' ' + unit if unit else '')


def note_finding(note):
    """The underlying finding inside a check's note, e.g. fit_checks' 'thread_engagement_short {"ok": false,
    "required": 5.0, "actual": 2.7, ...}' -> name 'thread engagement', actual 2.7, required 5.0, unit 'mm'.
    The note gives no unit: 'mm' is assumed for lengths (names with engagement / length / depth / gap / clearance)."""
    import re
    if not note:
        return None
    m = re.search(r'([a-z][a-z0-9_]*) \{[^{}]*?"required": (-?[0-9.]+), "actual": (-?[0-9.]+)', str(note))
    if not m:
        return None
    key = re.sub(r'_(short|low|high|long|exceeded|too_small|too_large)$', '', m.group(1))
    name = key.replace('_', ' ')
    unit = 'mm' if any(w in key for w in ('engagement', 'length', 'depth', 'gap', 'clearance')) else ''
    return dict(name=name, required=float(m.group(2)), actual=float(m.group(3)), unit=unit)


ORIENT_KEYS = ('bench_orientation', 'orientation')   # r10b: exact field name to be confirmed; both accepted
TURN_MOVE_S = 1.5        # shortest screen time of a bench turn (never fast-forwarded below this)
TURN_HOLD_S = 0.4
TURN_MIN_DEG = 45.0       # a rotate motion of a carried group by at least this much is a turn-over


def orientation_of(st):
    """The step's bench orientation as a short label, or None when the step does not state one."""
    for k in ORIENT_KEYS:
        v = st.get(k)
        if isinstance(v, dict):
            if v.get('down_in_assembly_frame') is not None and not (v.get('name') or v.get('label')):
                if v.get('turn_angle_deg') is None:
                    continue          # how the sub-assembly lies on the bench while built, not a turn
                # r10b: {down_in_assembly_frame, turned_by_step, turn_axis, turn_angle_deg}
                return 'turned %s deg about %s' % (sig3(abs(float(v.get('turn_angle_deg') or 0))), _axis_name(v.get('turn_axis')))
            v = v.get('name') or v.get('label') or v.get('id') or v.get('face_down') or v.get('up')
        if v not in (None, ''):
            return clean_text(str(v)).replace('_', ' ')
    return None


def _axis_name(a):
    try:
        a = [float(x) for x in a]
    except (TypeError, ValueError):
        return 'its axis'
    k = max(range(3), key=lambda i: abs(a[i]))
    return 'XYZ'[k] if abs(abs(a[k]) - 1) < 1e-6 else '(%s)' % ', '.join(sig3(x) for x in a)


HELD_WORDS = {'gravity': 'rests by gravity', 'turned': 'sub-assembly turned so it rests by gravity',
              'hand-held': 'held by hand', 'hand': 'held by hand', 'fence': 'held by its fence'}


def turn_over(st, prev_orient):
    """(is_turn, from, to): the step changes the bench orientation (stated field differs from the previous stated
    one) or rigidly turns a group of two or more bodies by >= TURN_MIN_DEG (the sub-assembly is turned over)."""
    o = orientation_of(st)
    if str(st.get('operation_kind') or '') == 'bench-turn':
        return True, prev_orient, o
    if o is not None and prev_orient is not None and o != prev_orient:
        return True, prev_orient, o
    return turn_motion(st), prev_orient, o


def turn_motion(st):
    """True when the step rigidly turns a group of two or more bodies by >= TURN_MIN_DEG."""
    rot = {}
    for mo in st.get('motions') or []:
        if mo.get('kind') == 'rotate':
            try:
                a = abs(float(mo.get('angle_deg') or 0.0))
            except (TypeError, ValueError):
                a = 0.0
            rot.setdefault(round(a, 3), set()).add(mo['body'])
    return any(a >= TURN_MIN_DEG and len(bs) >= 2 for a, bs in rot.items())


def checks_all(st):
    pr = st.get('proof') if isinstance(st.get('proof'), dict) else {}
    return [c for c in pr.get('checks') or [] if isinstance(c, dict)]


def jig_lines(st):
    """Two short card lines for a jig-fit step: what its seat check proves, and how it is clamped."""
    import re
    out = []
    pr = st.get('proof') or {}
    checks = [c for c in pr.get('checks') or [] if isinstance(c, dict)]
    seat = [c for c in checks if re.match(r'(go|no-go|missing nut)', str(c.get('name') or '').strip().lower())]
    sel = st.get('jig_selection') if isinstance(st.get('jig_selection'), dict) else {}
    if seat:
        bad = [c for c in seat if c.get('verdict') == 'fail']
        if bad:
            out.append('Seat check FAILED: ' + clean_text(bad[0].get('name') or ''))
        else:
            n = sel.get('nuts')
            who = 'both nuts are' if n == 2 else ('every nut is' if not isinstance(n, int) else 'all %d nuts are' % n)
            if n == 1:
                who = 'the nut is'
            thr = None
            for c in seat:
                m = re.search(r'threshold = [^0-9]*([0-9.]+) ?mm', str(c.get('note') or ''))
                if m:
                    thr = m.group(1)
            mchk = [c for c in seat if 'missing nut' in str(c.get('name') or '').lower()]
            miss = any(c.get('verdict') == 'pass' for c in mchk)
            miss_gap = any(c.get('verdict') == 'gap' for c in mchk)
            catches = ', '.join(filter(None, ['%s mm off' % sig3(float(thr)) if thr else '', 'a missing nut' if miss else '']))
            out.append('Seats only if %s on station%s%s' % (who, (' (catches %s)' % catches.replace(', a missing', ', and a missing')) if catches else '',
                                                           '; a missing nut is NOT detected' if miss_gap else ''))
    hb = st.get('held_by') or sel.get('held_by')
    if hb:
        hb = clean_text(str(hb)).replace('_', '-')
        out.append(HELD_WORDS.get(hb.lower(), 'held: ' + hb).capitalize())
        return out          # held_by states how the jig is held; the script's clamp text is not repeated
    cl = str(sel.get('clamp') or '')
    if cl:
        low = cl.lower()
        if low.startswith('hand'):
            out.append('Clamp: HELD BY HAND')
        elif low.startswith('none'):
            out.append('Clamp: none (%s)' % clean_text(cl.split(':', 1)[-1].split(';')[0].split('(')[0]).strip())
        else:
            out.append('Clamp: ' + clean_text(cl.split(';')[0].split(' (')[0]))
    return out


def short_check(c):
    """'thread engagement 2.7 mm, 5 mm required' from a failing check."""
    name = clean_text(c.get('name') or 'check')
    u = c.get('unit') or ''
    v, lim = c.get('value'), c.get('limit')
    if isinstance(v, (int, float, list)) and not isinstance(v, bool) and isinstance(lim, (int, float)) and not isinstance(lim, bool):
        return '%s %s, limit %s' % (name, _v3(v, u), _v3(lim, u))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return '%s %s' % (name, _v3(v, u))
    return name


def key_physics(ph, sim):
    """Up to 3 key physics numbers for the card, 3 significant figures with units."""
    out = []
    for k, label, unit in PHYSICS:
        v = ph.get(k)
        if v is None or isinstance(v, bool) or k == 'turns':
            continue
        if isinstance(v, (int, float)) or (isinstance(v, list) and len(v) == 2):
            out.append('%s %s' % (label, _v3(v, unit)))
    if isinstance(sim, dict) and isinstance(sim.get('peak'), dict):
        for k, v in sim['peak'].items():
            if isinstance(v, (int, float)) and not isinstance(v, bool) and not k.endswith('_t_s') and v:
                lab, _ = unit_label(k, v)
                unit = unit_label(k, 1)[1].split(' ', 1)[1] if ' ' in unit_label(k, 1)[1] else ''
                out.append('Peak %s %s' % (lab, _v3(v, unit)))
    if ph.get('stable_after') is not None:
        out.append('Stable after step: %s' % ('yes' if ph['stable_after'] else 'no'))
    return out[:3]


UNIT_SUFFIX = (('_nm', 'N\u00b7m'), ('_n', 'N'), ('_mm', 'mm'), ('_s', 's'), ('_deg', 'deg'), ('_g', 'g'))


def unit_label(k, v):
    """('label', 'value unit') from a key like 'seating_force_n' -> ('seating force', '126.2 N')."""
    for suf, unit in UNIT_SUFFIX:
        if k.endswith(suf):
            return k[:-len(suf)].replace('_', ' '), '%s %s' % (fmt(v), unit)
    return k.replace('_', ' '), fmt(v)


def gap_text(g):
    """A gap as plain words: strings as they are; a structured gap as 'key: value' pairs in the script's order,
    led by its id (G1..G9) when it has one."""
    if isinstance(g, dict):
        gid = g.get('id')
        body = '; '.join('%s: %s' % (str(k).replace('_', ' '), clean_text(_val(v))) for k, v in g.items()
                         if k != 'id' and v not in (None, '', [], {}))
        return ('%s: %s' % (gid, body)) if gid else body
    return str(g)


# Ranking of physics inputs, strongest first. The script's own words are used: 'credibility' (a grade: valid >
# provisional > invalid), then 'basis' (how the value was made). Unknown words rank weakest. Nothing is graded here.
CRED_ORDER = ('valid', 'provisional', 'invalid')
BASIS_ORDER = ('measured', 'vendor', 'cited', 'derived', 'estimated', 'knob', 'prior', 'stand-in', 'undetermined')


def _level(i):
    cred = i.get('credibility') or i.get('level')
    basis = i.get('basis')
    if cred and basis:
        return '%s (%s)' % (cred, basis)
    return str(cred or basis or 'not stated')


def _rank(i):
    for k in ('rank', 'level_rank', 'credibility_rank'):
        if isinstance(i.get(k), (int, float)) and not isinstance(i.get(k), bool):
            return (float(i[k]), 0.0, 0.0)
    cred = str(i.get('credibility') or i.get('level') or '').lower()
    basis = str(i.get('basis') or '').lower()
    c = -float(CRED_ORDER.index(cred)) if cred in CRED_ORDER else (0.0 if not cred else -99.0)
    b = -float(BASIS_ORDER.index(basis)) if basis in BASIS_ORDER else (0.0 if not basis else -99.0)
    return (0.0, c, b)


def input_label(i):
    mats = i.get('materials') or i.get('material') or ''
    mats = ' on '.join(map(str, mats)) if isinstance(mats, list) else str(mats)
    cond = (', ' + str(i['condition'])) if i.get('condition') else ''
    if mats.startswith('(') and mats.endswith(')'):
        mats = mats[1:-1]
    return '%s%s%s' % (i.get('property') or 'input', (' (%s)' % mats) if mats else '', cond)


def step_inputs(st):
    """Physics inputs attached by the step engine to checks, the simulated block or the proof (tolerated absent)."""
    out = []
    pr = st.get('proof') or {}
    for c in pr.get('checks') or []:
        out += [i for i in (c.get('inputs') or []) if isinstance(i, dict)]
    sim = st.get('simulated')
    if isinstance(sim, dict):
        out += [i for i in (sim.get('inputs') or []) if isinstance(i, dict)]
    out += [i for i in (pr.get('inputs') or []) if isinstance(i, dict)]
    return out


def weakest(inputs):
    """The weakest input by rank (lowest numeric rank, else the fallback order)."""
    return min(inputs, key=_rank) if inputs else None


def _val(v, unit=''):
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    if isinstance(v, list) and len(v) == 2:
        s = '%s to %s' % (fmt(v[0]), fmt(v[1]))
    elif isinstance(v, (int, float)):
        s = fmt(v)
    else:
        s = str(v)
    return s + (' ' + unit if unit else '')


def caption(st, index, n, chapter, state, bodies, speed_note, errors, sub_titles):
    pr, ph = st['proof'], st.get('physics') or {}
    counts = {}
    for b in st.get('moved') or sorted({m['body'] for m in st.get('motions') or []}):
        counts[bodies[b]['variant']] = counts.get(bodies[b]['variant'], 0) + 1
    checks = []
    for c in pr.get('checks') or []:
        line = '%s %s' % (VERDICT_WORDS[c['verdict']], c.get('name', ''))
        if c.get('value') is not None:
            line += ': ' + _val(c['value'], c.get('unit') or '')
        if c.get('limit') is not None:
            line += ' (limit ' + _val(c['limit'], c.get('unit') or '') + ')'
        if c.get('note'):
            line += ' — ' + str(c['note'])
        checks.append(dict(verdict=c['verdict'], text=line))
    physics = ['%s: %s' % (label, _val(ph[k], unit)) for k, label, unit in PHYSICS if ph.get(k) is not None]
    sim = st.get('simulated')
    sim_gaps = []
    if isinstance(sim, dict):
        # a Polari-computed time history: show its label, grade, peaks and settle verdict; arrays drive the timing
        if sim.get('label'):
            physics.append(str(sim['label']))
        if sim.get('grade'):
            physics.append('Simulation grade: %s' % sim['grade'])
        for k, v in (sim.get('peak') or {}).items() if isinstance(sim.get('peak'), dict) else []:
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                physics.append('Simulated peak %s: %s' % unit_label(k, v))
        for k in ('force_n', 'torque_nm', 'clamp_n'):
            v = sim.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                physics.append('Simulated %s: %s' % unit_label(k, v))
        if isinstance(sim.get('settle'), dict) and sim['settle'].get('verdict'):
            physics.append('Settles: %s' % sim['settle']['verdict'])
        if isinstance(sim.get('provisional_inputs'), list) and sim['provisional_inputs']:
            physics.append('Provisional inputs: %s' % '; '.join(map(str, sim['provisional_inputs'])))
        if isinstance(sim.get('gaps'), list):
            sim_gaps += [gap_text(g) for g in sim['gaps']]
    gaps = ['? GAP: %s' % gap_text(g) for g in list(st.get('gaps') or []) + sim_gaps]
    blocked = ''
    if state == 'failed':
        why = [('%s%s' % (c.get('name', ''), (': ' + str(c['note'])) if c.get('note') else ''))
               for c in pr.get('checks') or [] if c['verdict'] == 'fail'] or [gap_text(g) for g in st.get('gaps') or []]
        blocked = 'Blocked: ' + ('; '.join(why) if why else 'no reason given in the script')
    notes = []
    if st.get('moved_subassemblies'):
        notes.append('Moves finished sub-assembly %s as one piece' % ', '.join(sub_titles.get(m, m) for m in st['moved_subassemblies']))
    if speed_note:
        notes.append(speed_note)
    # script-contract errors stay in node.json / timeline.json (script_errors), never on screen
    ins = step_inputs(st)
    w = weakest(ins)
    fails = [c for c in pr.get('checks') or [] if c['verdict'] == 'fail']
    reason, fail_key = '', None
    fail_num = None
    if fails:
        c = fails[0]
        reason = short_check(c)
        fail_key = clean_text(c.get('name') or 'check')
        if isinstance(c.get('value'), (int, float)) and not isinstance(c.get('value'), bool):
            fail_num = [c['value'], c.get('limit'), c.get('unit') or '']
        nf = note_finding(c.get('note'))
        if nf:
            fail_key, fail_num = nf['name'], [nf['actual'], nf['required'], nf['unit'], 'required']
            reason = '%s %s, %s required' % (nf['name'], _v3(nf['actual'], nf['unit']), _v3(nf['required'], nf['unit']))
    elif state == 'not-reached':
        reason = clean_text(str(pr.get('level') or 'not reached'))
        fail_key = reason
    elif state == 'failed':
        reason = clean_text(blocked.replace('Blocked: ', '')) if blocked else 'no reason given in the script'
        fail_key = reason
    elif w:
        reason = 'Weakest input: %s, %s' % (input_label(w), _level(w))
    key = key_physics(ph, sim)
    weak = ('Weakest input: %s, %s' % (input_label(w), _level(w))) if w else ''
    bench_line = ''
    for c in checks_all(st):
        if str(c.get('name') or '').strip().lower() == 'the work rests on the bench plane' and c.get('verdict') != 'pass':
            note = str(c.get('note') or '')
            who = note.split(' reaches')[0].strip() if ' reaches' in note else 'a body'
            why = note.split(':', 1)[1].split('(')[0].split(';')[0].strip() if ':' in note else ''
            bench_line = 'BELOW THE BENCH: %s reaches %s mm under the bench plane%s (named gap, shown as recorded)' % (
                who, sig3(c.get('value')) if isinstance(c.get('value'), (int, float)) else '?', (': ' + why) if why else '')
    support_line = ''
    bs = st.get('bench_support') if isinstance(st.get('bench_support'), dict) else {}
    on = str(bs.get('on') or '').lower()
    if on.startswith('riser'):
        lm = bs.get('lifted_mm')
        support_line = 'On risers' + ((' (%s mm)' % sig3(lm)) if isinstance(lm, (int, float)) else '')
    elif on.startswith('hand'):
        support_line = 'Supported by hand' + (' (named)' if 'named' in on else '')
    elif on:
        support_line = 'Supported: ' + clean_text(on)
    hands_line, held_line = '', ''
    ex = st.get('executor') if isinstance(st.get('executor'), dict) else None
    if ex:
        n_h = (ex.get('hands') or {}).get('total')
        if isinstance(n_h, (int, float)):
            hands_line = 'Hands needed: %d' % int(n_h)
            if (ex.get('hands') or {}).get('feasible_one_person') is False:
                hands_line += ' (NOT feasible for one person)'
        byh = [str(h.get('body') or h.get('group') or '?') for h in ex.get('holds') or [] if isinstance(h, dict) and str(h.get('by')) == 'hand']
        if byh:
            held_line = 'Held by hand: ' + ', '.join(byh[:3]) + (' +%d more' % (len(byh) - 3) if len(byh) > 3 else '')
        if ex.get('needs_fixture'):
            held_line = (held_line + '; ' if held_line else '') + 'needs a fixture: ' + ', '.join(map(str, ex['needs_fixture']))[:80]
    carry_line = ''
    if any('carry from the bench' in str(g.get('physics') or '') for g in st.get('gaps') or [] if isinstance(g, dict)):
        carry_line = 'Carry from the bench: a straight carry, its path NOT proven (named gap)'
    return dict(head='Step %d of %d' % (index, n), chapter=chapter, title=str(st.get('title') or ''), weakest=weak,
                bench_line=bench_line, carry_line=carry_line, support_line=support_line,
                hands_line=hands_line, held_line=held_line,
                reason=reason, fail_key=fail_key, fail_num=fail_num, key_physics=key, gap_count=len(gaps),
                optional=bool(st.get('optional')) or 'jig' in str(st.get('operation') or '').lower(),
                jig_lines=jig_lines(st) if str(st.get('operation_kind') or '') == 'jig-fit' else [],
                speed=speed_note,
                inputs=sorted({(input_label(i), _level(i)) for i in ins}),
                text=str(st.get('text') or ''), tool='Tool: %s' % (st.get('tool') or 'hand'),
                parts=['%d x %s' % (k, v) for v, k in sorted(counts.items())],
                level='Proof level: %s' % (pr.get('level') if pr.get('level') is not None else 'not stated'),
                grade=GRADE_WORDS[state], state=state, checks=checks, physics=physics, gaps=gaps,
                blocked=blocked, notes=notes)


def _members(subs, sid, out=None):
    out = set() if out is None else out
    for m in subs[sid].get('members') or []:
        if m in subs:
            _members(subs, m, out)
        else:
            out.add(m)
    return out


def _signature(st, bodies):
    mos = tuple(sorted((m['kind'], round(m.get('distance_mm') or 0, 3), round(m.get('angle_deg') or 0, 3),
                        round(m.get('turns') or 0, 3)) for m in st.get('motions') or []))
    return (bool(st.get('subassembly')), str(st.get('title')), tuple(sorted(bodies[b]['variant'] for b in st.get('moved') or [])), mos)


JIG_KINDS = ('jig-fit', 'jig-hold', 'jig-remove')


def step_phases(st):
    """[{kind, name, optional}] in play order, or [] when the step has no phases. Accepts a 'phases' list of dicts
    (kind / name / optional) or strings, and motions carrying an integer 'phase'."""
    raw = st.get('phases')
    out = []
    if isinstance(raw, list) and raw:
        for k, ph in enumerate(raw):
            ph = ph if isinstance(ph, dict) else {'kind': str(ph)}
            kind = str(ph.get('kind') or 'phase %d' % (k + 1))
            out.append(dict(kind=kind, name=str(ph.get('name') or kind.replace('-', ' ')),
                            optional=bool(ph.get('optional')) or kind in JIG_KINDS, index=ph.get('phase', ph.get('index', k))))
        return out
    idx = sorted({mo['phase'] for mo in st.get('motions') or [] if isinstance(mo.get('phase'), int) and not isinstance(mo.get('phase'), bool)})
    return [dict(kind='phase %d' % (i + 1), name='phase %d' % (i + 1), optional=False, index=p) for i, p in enumerate(idx)]


def phase_index(mo, phase_defs):
    """Position in phase_defs of a motion's 'phase' (matched by the phase's index, else by position); 0 if absent."""
    p = mo.get('phase')
    if not isinstance(p, int) or isinstance(p, bool):
        return 0
    for k, ph in enumerate(phase_defs):
        if ph['index'] == p:
            return k
    return min(max(p, 0), len(phase_defs) - 1)


def sim_progress(sim, max_keys=48):
    """[(time fraction, path fraction)] from a simulated block's t_s and s columns (monotonic s), downsampled;
    None when absent or unusable."""
    if not isinstance(sim, dict):
        return None
    t, s = sim.get('t_s'), sim.get('s')
    if not (isinstance(t, list) and isinstance(s, list) and len(t) == len(s) >= 2):
        return None
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in t + s):
        return None
    if t[-1] <= t[0] or s[-1] == s[0] or any(b < a for a, b in zip(s, s[1:])):
        return None
    step = max(1, len(t) // max_keys)
    idx = sorted(set(list(range(0, len(t), step)) + [len(t) - 1]))
    return [((t[i] - t[0]) / (t[-1] - t[0]), (s[i] - s[0]) / (s[-1] - s[0])) for i in idx]


def inv_progress(prog, p):
    """Time fraction at which the recorded progress reaches path fraction p (linear between samples)."""
    for (ta, pa), (tb, pb) in zip(prog, prog[1:]):
        if pa <= p <= pb:
            return ta if pb == pa else ta + (p - pa) / (pb - pa) * (tb - ta)
    return 1.0 if p >= prog[-1][1] else 0.0


# kinds whose missing 'subassembly' is recovered from the bodies they move (r10b turns; r12 lift / lower / hand-support
# steps of a sub-assembly built on the bench)
HOME_BY_BODIES = ('bench-turn', 'riser-fit', 'riser-remove', 'hand-support', 'set-down')


def step_home(st, script, subs=None):
    """The node a step belongs to: its 'subassembly', else for a bench turn (r10b: 'bench-turn' steps carry no
    'subassembly') the deepest sub-assembly holding every non-tool body it turns, else 'main'."""
    if st.get('subassembly'):
        return st['subassembly']
    kind = str(st.get('operation_kind') or '')
    if kind not in HOME_BY_BODIES or st.get('moved_subassemblies'):
        return 'main'
    # the steps done in the turned frame name the turn (bench_orientation.turned_by_step): the turn and its
    # turn-back belong to their node
    key = st['id'][:-len('-back')] if st['id'].endswith('-back') else st['id']
    for x in script['steps']:
        bo = x.get('bench_orientation')
        if isinstance(bo, dict) and bo.get('turned_by_step') == key and x.get('subassembly'):
            return x['subassembly']
    subs = subs if subs is not None else {s['id']: s for s in script.get('subassemblies') or []}
    roles = {b['id']: b.get('role') for b in script['bodies']}
    moved = {mo['body'] for mo in st.get('motions') or []} | set(st.get('moved') or [])
    moved = {b for b in moved if roles.get(b) != 'tool'}
    best, size = 'main', None
    for k in subs:
        mem = _members(subs, k)
        if moved and moved <= mem and (size is None or len(mem) < size):
            best, size = k, len(mem)
    return best


def node_tree(script):
    """Assembly tree: root 'main' plus one node per sub-assembly; a sub-assembly's parent is the one listing it as a
    member (else the root). Returns {id: dict(id, title, parent, children, steps, members, copies, instances)}."""
    subs = {s['id']: s for s in script.get('subassemblies') or []}
    nodes = {'main': dict(id='main', title=str(script['assembly']), parent=None, children=[], copies=1, instances=[])}
    for k, v in subs.items():
        inst = [x for x in v.get('instances') or [] if x != k]
        nodes[k] = dict(id=k, title=str(v.get('title') or k), parent='main', children=[], copies=1 + len(inst), instances=inst)
    for k, v in subs.items():
        for m in v.get('members') or []:
            if m in subs:
                nodes[m]['parent'] = k
    for k in subs:
        nodes[nodes[k]['parent']]['children'].append(k)
    home = {st['id']: step_home(st, script, subs) for st in script['steps']}
    for k, nd in nodes.items():
        nd['steps'] = [st['id'] for st in sorted(script['steps'], key=lambda s: s['seq']) if home[st['id']] == k]
        nd['members'] = sorted(b['id'] for b in script['bodies']) if k == 'main' else sorted(_members(subs, k))
        nd['direct'] = [m for m in (subs[k].get('members') or []) if m not in subs] if k != 'main' else \
            [b['id'] for b in script['bodies'] if not any(b['id'] in (s.get('members') or []) for s in subs.values())]
        nd['same_as'] = None
    # identical sub-assemblies (same 'hash') are proven once: the first one built is rendered, the others point to it
    first = {}
    for k in sorted(subs, key=lambda k: min((st['seq'] for st in script['steps'] if st.get('subassembly') == k), default=1e18)):
        h = subs[k].get('hash')
        if h:
            if h in first:
                nodes[k]['same_as'] = first[h]
            else:
                first[h] = k
    for k, nd in nodes.items():
        if nd['same_as'] is None and k != 'main' and subs[k].get('hash'):
            nd['copies'] = 1 + sum(1 for x in nodes.values() if x['same_as'] == k)
    return nodes


def check_chain(script):
    """Pose chain over the whole script: each motion starts where the body's previous motion ended, and each body's
    last motion ends at its final_pose. Returns (errors, paths)."""
    bodies = {b['id']: b for b in script['bodies']}
    errors, last_end, paths = [], {}, {}
    for st in sorted(script['steps'], key=lambda s: s['seq']):
        state = step_state(st)
        for j, mo in enumerate(st.get('motions') or []):
            where = dict(step=st['id'], body=mo['body'], motion=j)
            prev = last_end.get(mo['body'])
            if prev is not None and not same_pose(prev, mo['start_pose']):
                errors.append(dict(where, code='chain-break', detail='start pose differs from the end of the body\'s previous motion'))
            paths[(st['id'], j)] = Path(mo, errors, where)
            if state not in ('failed', 'not-reached'):
                last_end[mo['body']] = mo['end_pose']
    for bid, end in last_end.items():
        if bodies[bid].get('removed_by_step'):
            continue          # a jig: its final_pose is its in-use pose, it is removed afterwards
        if not same_pose(end, bodies[bid]['final_pose']):
            errors.append(dict(step=None, body=bid, motion=None, code='end-not-final',
                               detail='the body\'s last motion does not end at its final_pose'))
    return errors, paths


FAILED_STOP = 0.8     # a failed fastening is shown moving 80% of its path, then stopped (never seated)


def keys_pose(k):
    return list(k[1:4]), tuple(k[4:8])


def staging_offset(subs, b):
    """The staging offset of the innermost sub-assembly that holds body b and states one, else None."""
    best = None
    for sid, sa in subs.items():
        off = sa.get('staging_offset_mm')
        if off and b in _members(subs, sid) and (best is None or len(_members(subs, sid)) < best[0]):
            best = (len(_members(subs, sid)), off)
    return best[1] if best else None


def known_pose(script, b, seq, bodies, subs, all_steps):
    """Pose of body b just before step `seq` from the script alone.
    Returns ((pos, quat), basis) with basis 'placement' / 'motion end' (recorded) or 'derived: ...', or
    (None, reason) when the script says nothing about where the body is."""
    last = None
    for st in all_steps:
        if st['seq'] > seq:
            break
        for pl in st.get('placements') or []:
            if isinstance(pl, dict) and pl.get('body') == b and isinstance(pl.get('pose'), dict):
                last = (pose_q(pl['pose']), 'placement (step %s)' % st['id'])
        if st['seq'] < seq and step_state(st) not in ('failed', 'not-reached'):
            for mo in st.get('motions') or []:
                if mo['body'] == b:
                    last = (pose_q(mo['end_pose']), 'motion end (step %s)' % st['id'])
    if last:
        return last
    off = staging_offset(subs, b)
    if off:
        p, q = pose_q(bodies[b]['final_pose'])
        return ([x + y for x, y in zip(p, off)], q), 'derived: final pose + staging offset (no placement in the script)'
    later = [mo for st in all_steps if st['seq'] >= seq for mo in st.get('motions') or [] if mo['body'] == b]
    if later:
        return pose_q(later[0]['start_pose']), 'derived: where its next motion starts (no placement in the script)'
    if not any(mo['body'] == b for st in all_steps for mo in st.get('motions') or []):
        return pose_q(bodies[b]['final_pose']), 'final pose (never moved)'
    return None, 'no placement, motion or staging offset gives its pose before step %s' % seq


def build(script, node=None, max_duration_s=None, repeat_speed=None, kind_speed=None):
    """Timeline of one node of the assembly tree (default: every step of the script as one sequence, node=None).
    Time 0 is the start of the node's first step; cards and the roll-call are separate segments (frames.py)."""
    max_duration_s = float(max_duration_s or DEFAULTS['max_duration_s'])
    repeat_speed = float(repeat_speed or DEFAULTS['repeat_speed'])
    bodies = {b['id']: b for b in script['bodies']}
    subs = {s['id']: s for s in script.get('subassemblies') or []}
    sub_titles = {k: str(v.get('title') or k) for k, v in subs.items()}
    all_steps = sorted(script['steps'], key=lambda s: s['seq'])
    errors, paths = check_chain(script)
    if node is None:
        steps, scope, title = all_steps, set(bodies), str(script['assembly'])
    else:
        nd = node_tree(script)[node]
        mine = set(nd['steps'])           # node_tree's assignment (bench turns go to the node they turn)
        steps = [s for s in all_steps if s['id'] in mine]
        scope, title = set(nd['members']), ('Main assembly: ' if node == 'main' else 'Sub-assembly: ') + nd['title']
    # -------- durations
    seen, plan = {}, []
    for st in steps:
        sig = _signature(st, bodies)
        rep = seen.get(sig)
        seen.setdefault(sig, st['seq'])
        move = max(MIN_MOVE_S, float(st.get('duration_hint_s') or DEFAULT_MOVE_S))
        sp = repeat_speed if rep is not None else 1.0
        # routine kinds (e.g. riser fit / remove) play fast-forwarded like repeats (kind_speed {operation_kind: x})
        ks = (kind_speed or {}).get(str(st.get('operation_kind') or ''))
        if ks:
            sp = max(sp, float(ks))
        plan.append([st, rep, sp, APPEAR_S / sp, move / sp, HOLD_S / sp])
    # a bench turn is never fast-forwarded below TURN_MOVE_S: the whole sub-assembly must be seen turning
    turn = [str(p[0].get('operation_kind') or '') == 'bench-turn' for p in plan]
    fixed = sum(TURN_MOVE_S + TURN_HOLD_S + MIN_PHASE_S for k in turn if k)
    var = sum(p[3] + p[4] + p[5] for p, k in zip(plan, turn) if not k)
    fit = 1.0
    if max_duration_s and max_duration_s > 0 and var + fixed > max_duration_s:
        fit = var / max(1e-6, max_duration_s - fixed) if max_duration_s > fixed else var / max_duration_s
        for p, k in zip(plan, turn):
            if k:
                continue
            p[2] *= fit
            p[3], p[4], p[5] = (max(MIN_PHASE_S, x / fit) for x in (p[3], p[4], p[5]))
    for p, k in zip(plan, turn):
        if k:
            move = max(MIN_MOVE_S, float(p[0].get('duration_hint_s') or DEFAULT_MOVE_S))
            p[4] = min(move, max(p[4] / fit, TURN_MOVE_S))
            if fit > 1.0 or p[1] is not None:
                p[3], p[5] = MIN_PHASE_S, TURN_HOLD_S
            p[2] = move / p[4]
    # -------- layout
    t = 0.0
    out_steps, tracks, styles, visible = [], {}, {}, {}
    pose_errors, derived = [], []
    failed_partial = set()
    n = len(steps)
    orient_of = {}       # bench orientation per sub-assembly (steps of different sub-assemblies interleave)
    for i, (st, rep, sp, ta, tm, th) in enumerate(plan, 1):
        state = step_state(st)
        t0, t1, t2, t3 = t, t + ta, t + ta + tm, t + ta + tm + th
        speed_note = ''
        if rep is not None:
            speed_note = 'x%s speed (repeat of step %d)' % (('%.1f' % sp).rstrip('0').rstrip('.'), rep)
        elif sp >= 1.05:
            speed_note = 'x%.1f speed' % sp
        moved = list(st.get('moved') or [])
        for mo in st.get('motions') or []:
            if mo['body'] not in moved:
                moved.append(mo['body'])
        scope.update(moved)
        by_body = {}
        for j, mo in enumerate(st.get('motions') or []):
            by_body.setdefault(mo['body'], []).append(paths[(st['id'], j)])
        samples = {}
        sim = st.get('simulated')
        if isinstance(sim, dict) and isinstance(sim.get('samples'), list):
            for smp in sim['samples']:
                try:
                    samples.setdefault(smp['body'], []).append((float(smp['t_s']), list(smp['pos']), kf.mat_to_quat(smp['rot'])))
                except (KeyError, TypeError, ValueError):
                    pass
        prog = sim_progress(sim)
        # ordered phases inside one step (r5 contract, provisional shape): per-motion 'phase' int and a per-step
        # 'phases' list [{kind, optional?, name?}]; phases play one after another in the move window
        phase_defs = step_phases(st)
        if phase_defs:
            prog = None
        phase_times = []
        if phase_defs:
            slot = tm / len(phase_defs)
            for k, ph in enumerate(phase_defs):
                phase_times.append([round(t1 + k * slot, 4), round(t1 + (k + 1) * slot, 4), ph['name'], ph['optional'], ph['kind']])
        for b in moved:
            keys = tracks.setdefault(b, [])
            ps = by_body.get(b, [])
            if b not in visible:
                visible[b] = round(t0, 4)
            if ps:
                start = ps[0].at(0.0)
            else:
                start, basis = known_pose(script, b, st['seq'], bodies, subs, all_steps)
                pl_here = [pl for pl in st.get('placements') or [] if isinstance(pl, dict) and pl.get('body') == b]
                if pl_here:
                    start, basis = pose_q(pl_here[-1]['pose']), 'placement (step %s)' % st['id']
                if start is None:
                    pose_errors.append(dict(step=st['id'], body=b, code='no-pose', detail=basis))
                    start = pose_q(bodies[b]['final_pose'])
                elif basis.startswith('derived'):
                    derived.append(dict(step=st['id'], body=b, basis=basis))
            keys.append(_key(t0, *start))
            if state == 'failed' and ps and bodies[b].get('role') == 'fastener':
                # a failed fastening: the screw is shown travelling FAILED_STOP of its recorded path (through the
                # jig hole, into its hole) and stopping there, flashing; it is never shown seated
                keys.append(_key(t1, *start))
                n_m = len(ps)
                share = tm / n_m
                stop = FAILED_STOP * n_m
                for k, pth in enumerate(ps):
                    for u in pth.key_us():
                        g = k + u
                        if g <= stop:
                            keys.append(_key(t1 + share * g, *pth.at(u)))
                    if k + 1 > stop:
                        ku = stop - k
                        keys.append(_key(t1 + share * stop, *pth.at(ku)))
                        break
                keys.append(_key(t3, *keys_pose(keys[-1])))
                failed_partial.add(st['id'])
            elif state in ('failed', 'not-reached'):
                keys.append(_key(t3, *start))
            elif b in samples and len(samples[b]) >= 2:
                smp = sorted(samples[b])
                ts0, ts1 = smp[0][0], smp[-1][0]
                keys.append(_key(t1, *start))
                for ts, pos, q in smp:
                    keys.append(_key(t1 + (ts - ts0) / ((ts1 - ts0) or 1) * tm, pos, q))
            elif prog:
                # Polari time history (t_s, s): the body follows its recorded progress along the path
                keys.append(_key(t1, *start))
                n_m = len(ps)
                pts = set(prog) | {(inv_progress(prog, (k + u) / n_m), (k + u) / n_m) for k, pth in enumerate(ps) for u in pth.key_us()}
                for tau, pu in sorted(pts):
                    k = min(int(pu * n_m), n_m - 1)
                    keys.append(_key(t1 + tau * tm, *ps[k].at(pu * n_m - k)))
            elif phase_defs:
                keys.append(_key(t1, *start))
                mos_b = [(j, mo) for j, mo in enumerate(st.get('motions') or []) if mo['body'] == b]
                cur = start
                for k, (pa, pb, _n, _o, _k) in enumerate(phase_times):
                    mine = [paths[(st['id'], j)] for j, mo in mos_b if phase_index(mo, phase_defs) == k]
                    if not mine:
                        continue
                    keys.append(_key(pa, *cur))          # hold until this body's phase starts
                    share = (pb - pa) / len(mine)
                    for m_i, pth in enumerate(mine):
                        for u in pth.key_us():
                            keys.append(_key(pa + share * (m_i + u), *pth.at(u)))
                        cur = pth.at(1.0)
            else:
                keys.append(_key(t1, *start))
                share = tm / max(1, len(ps))
                for k, pth in enumerate(ps):
                    for u in pth.key_us():
                        keys.append(_key(t1 + share * (k + u), *pth.at(u)))
            sty = styles.setdefault(b, [])
            if state == 'failed':
                sty += [[round(t0, 4), 'failed'], [round(t3, 4), 'removed']]     # shown only during its own step
            elif state == 'not-reached':
                sty += [[round(t0, 4), 'unreached'], [round(t3, 4), 'removed']]
            else:
                sty += [[round(t0, 4), 'moving'], [round(t3, 4), 'placed']]
        step_errors = [e for e in errors if e.get('step') == st['id']]
        if st['id'] in failed_partial:
            speed_note = (speed_note + '; ' if speed_note else '') + 'Screw stops at %d%%: the step fails' % int(FAILED_STOP * 100)
        home = st.get('subassembly') or 'main'
        turned, o_from, o_to = turn_over(st, orient_of.get(home))
        bench = str(st.get('operation_kind') or '') == 'bench-turn'
        orient = o_to if bench else (o_to or orient_of.get(home))
        orient_of[home] = orient
        cap = caption(st, i, n, title, state, bodies, speed_note, step_errors, sub_titles)
        if bench:
            ang = [abs(float(mo.get('angle_deg') or 0)) for mo in st.get('motions') or [] if mo.get('kind') == 'rotate']
            ax = next((mo.get('axis') for mo in st.get('motions') or [] if mo.get('kind') == 'rotate'), None)
            bt = st.get('bench_turn') if isinstance(st.get('bench_turn'), dict) else {}
            back = str(bt.get('direction') or '') == 'back' if bt else (bool(o_from) and not o_to) or st['id'].endswith('-back')
            if bt.get('turn_angle_deg') is not None:
                ang, ax = [abs(float(bt['turn_angle_deg']))], bt.get('turn_axis') or ax
            cap['orientation'] = ('TURN BACK' if back else 'TURN OVER') + \
                (': the whole sub-assembly, %s deg about %s' % (sig3(max(ang)), _axis_name(ax)) if ang else '')
            vb = bt.get('via_back') if isinstance(bt.get('via_back'), dict) else None
            if vb:
                cap['orientation'] += ', after turning back %s deg about %s' % (sig3(abs(float(vb.get('turn_angle_deg') or 0))),
                                                                              _axis_name(vb.get('turn_axis')))
            if bt.get('reason'):
                cap['orientation'] += ' (%s)' % clean_text(str(bt['reason']))
            if not turn_motion(st):
                cap['orientation'] += ' (the script gives no turn motion; shown as stated)'
                errors.append(dict(step=st['id'], code='turn-without-motion', detail='bench-turn step with no rotate motion of a group'))
        elif turned and cap.get('carry_line'):
            # a bring-in: the carried sub-assembly is turned and carried from its bench slot (carry_line says so)
            cap['orientation'] = 'Turned and carried in from its bench slot' + ((' (now %s)' % o_to) if o_to else '')
        elif turned:
            cap['orientation'] = 'TURN OVER' + ((': %s \u2192 %s' % (o_from, o_to)) if o_from and o_to else
                                                (': now %s' % o_to) if o_to else '')
            if not turn_motion(st):
                # stated orientation change with no turning motion in the script: say so, never animate a turn
                cap['orientation'] += ' (the script gives no turn motion; shown as stated)'
                errors.append(dict(step=st['id'], code='turn-without-motion',
                                   detail='bench orientation changes but no rotate motion turns the sub-assembly'))
        elif o_to:
            cap['orientation'] = 'Sub-assembly %s' % o_to if o_to.startswith('turned') else 'Bench orientation: %s' % o_to
        out_steps.append(dict(id=st['id'], seq=st['seq'], index=i, orientation=orient, turn_over=turned, t0=round(t0, 4), t_move0=round(t1, 4), t_move1=round(t2, 4),
                              t1=round(t3, 4), state=state, grade=st['proof']['grade'], speed=round(sp, 4), repeat_of=rep,
                              moved=moved, subassembly=st.get('subassembly'), moved_subassemblies=st.get('moved_subassemblies') or [],
                              tool=st.get('tool') or 'hand', phase_times=phase_times,
                              caption=cap))
        t = t3
    total = t
    # bodies in scope that no step of this node moves: standing where the script last left them before the node
    first_seq = steps[0]['seq'] if steps else float('inf')
    for b in sorted(scope):
        if b in tracks:
            continue
        if bodies[b].get('role') == 'tool' or bodies[b].get('temporary'):
            continue                                  # a jig is shown only in the steps of the node that uses it
        pose, basis = known_pose(script, b, first_seq, bodies, subs, all_steps)
        if basis.startswith('derived: where its next motion starts') and node in (None, 'main'):
            continue          # not placed yet and not moved by this node: hidden, not drawn hanging at its start pose
            # (in a sub-assembly node such a body is its base, waiting where the parent's carry starts: shown)
        if pose is None:
            pose_errors.append(dict(step=None, body=b, code='no-pose', detail=basis))
            continue
        if basis.startswith('derived'):
            derived.append(dict(step=None, body=b, basis=basis))
        tracks[b] = [_key(0.0, *pose)]
        visible[b] = 0.0
        styles[b] = [[0.0, 'placed']]
    for b, bd in bodies.items():
        rb = bd.get('removed_by_step')
        if rb is not None and b in styles:
            end = next((x['t1'] for x in out_steps if x['id'] == rb), None)
            if end is not None:
                styles[b].append([round(end, 4), 'removed'])
                styles[b].sort(key=lambda e: e[0])
    placed_by = {}
    for s in out_steps:
        for b in s['moved']:
            placed_by[b] = s['seq']
    # rigid groups (asi-3): each finished child sub-assembly is one rigid body in this node; the node itself merges
    # at its end only if it is a sub-assembly (moved later as one) or the script states mobility 0 for the root.
    groups = []
    for sid, sa in subs.items():
        mem = sorted(_members(subs, sid))
        if node not in (None, sid) and set(mem) <= scope:
            groups.append(dict(id=sid, members=mem, t_merged=0.0, source='finished child sub-assembly'))
    if node not in (None, 'main'):
        groups.append(dict(id=node, members=sorted(scope), t_merged=round(total, 4), source='sub-assembly complete'))
    elif script['final'].get('mobility') == 0:
        groups.append(dict(id='assembly', members=sorted(scope), t_merged=round(total, 4), source='final mobility 0'))
    motion = dict(tracks=tracks, visible=visible, styles=styles)
    fin = script['final']
    summary = dict(mobility=fin.get('mobility'), grade=fin.get('grade'), load_checks=[
        dict(verdict=c.get('verdict'), text=_check_text(c)) for c in fin.get('load_checks') or [] if isinstance(c, dict)],
        gaps=[gap_text(g) for g in fin.get('gaps') or []],
        counts={k: sum(1 for s in out_steps if s['state'] == k) for k in ('proven', 'provisional', 'approximate', 'failed', 'not-reached')})
    return dict(schema='assembly-timeline/1', assembly=script['assembly'], revision=script.get('revision'), node=node,
                title=title, duration_s=round(total, 4), steps=out_steps,
                bodies=[dict(id=b, variant=bodies[b]['variant'], material=bodies[b].get('material'), role=bodies[b].get('role'),
                             mass_g=bodies[b].get('mass_g'), placed_by_step=placed_by.get(b),
                             subassembly=next((s for s in subs if b in _members(subs, s)), None)) for b in sorted(tracks)],
                subassemblies=[dict(id=k, title=sub_titles[k], members=v.get('members') or [], instances=v.get('instances') or [])
                               for k, v in subs.items()],
                rigid_groups=groups, motion=motion, motion_sha256=motion_hash(motion), summary=summary,
                pose_errors=pose_errors, derived_poses=derived,
                script_errors=errors, fit_speed=round(fit, 4),
                tolerance=dict(position_mm=kf.POSITION_TOL_MM, orientation='exact (slerp about one axis, < 180 deg per key)'))


def _check_text(c):
    line = '%s %s' % (VERDICT_WORDS.get(c.get('verdict'), '? ' + str(c.get('verdict'))), c.get('name', ''))
    if c.get('value') is not None:
        line += ': ' + _val(c['value'], c.get('unit') or '')
    if c.get('limit') is not None:
        line += ' (limit ' + _val(c['limit'], c.get('unit') or '') + ')'
    if c.get('note'):
        line += ' — ' + str(c['note'])
    return line


def motion_hash(motion):
    return hashlib.sha256(json.dumps(motion, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def body_state(tl, bid, t, cutaway=()):
    """(visible, pos, quat, style) of one body at time t, from the emitted data only."""
    m = tl['motion']
    if t + 1e-9 < m['visible'][bid]:
        return False, None, None, None
    pos, q = kf.sample(m['tracks'][bid], t)
    style = kf.style_at(m['styles'][bid], t) or 'placed'
    if style == 'removed':
        return False, None, None, None
    if bid in cutaway and style in ('placed', 'failed-rest', 'unreached'):
        style = 'ghost'
    return True, pos, q, style
