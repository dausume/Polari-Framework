"""
@module robot_mounts.custom.tool_heads

Swapping the head of an arm (Dustin 2026-12-29): a compact screwdriver or drill taken in place of another head, used
docked into a jig. It builds on the rulings of the shelving plan "Tools at jigs": D-mfc-7 (carry by the arm, hold by
the jig's dock, press by a standard vice), D-mfc-8 (light locking heads, the arm lets go during the press, heads
swapped whole from a rack on a kinematic coupling), D-mfc-9 (what turns the vice).

Three rows: RoboticToolCoupling (the place on the arm), RoboticToolHead (what is taken), RoboticToolStation (a rack
pocket or a jig's dock). From them, with the drive unit's figures given by hand (a drive unit is a row of its own):

  carried     what rides on the arm with a head on it: each mass and where, in the coupling's frame and on the link
  spindle     what the head's engine gives at the bit, wherever the engine sits (in the head, or fixed to the dock)
  reaction    who takes the torque of the running spindle, and whether it can
  hazards     what is unsafe or not stated about a coupling, its heads and its stations, in words
  Changer     the state of one coupling and its stations, and the only order things may happen in: a head is at
              every moment held by the coupling or by a station, and the spindle runs only where its reaction and its
              feed are accounted for

Lengths in m, masses in kg, forces in N, torques in N m, speeds in rad/s. Unknown stays None with words; nothing is 0
by default. The factor on what a station or a coupling must hold is shelving's declared one (D-mfc-1 static, 1.25).
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from robot_mounts.custom.mount_map import _g, _rows, _answer, _opt, _number_or_words

HEAD_KINDS = ('driver', 'drill', 'gripper', 'other')
ENGINE_PLACES = ('in-head', 'at-station', 'none')
STATION_KINDS = ('rack-pocket', 'jig-dock')
#: what a head of a wire feed does to the wire, in the order the wire meets them (Dustin 2026-12-29: guide, strip, cut)
OPERATIONS = ('guide', 'strip', 'cut')
#: coupling lock kind -> what it cannot do, in words ('' = nothing to say)
COUPLING_LOCKS = {'spring-ball-lock': '', 'spring-latch': '', 'screw-lock': '',
                  'magnet': 'lets go above its pull-off force, whatever the controller wants',
                  'powered-latch': 'holds only while it is powered',
                  'none': 'nothing keeps a head on the arm'}
NOT_MODELLED = ('the coupling\'s and the dock\'s stiffness', 'wear of the seat', 'chips or dirt on the seat',
                'the time each step takes')


def _yes_no(what, v):
    if v not in ('yes', 'no'):
        raise ValueError("%s: state 'yes' or 'no'" % what)
    return v == 'yes'


def _vec(what, v, allow_empty=False):
    if isinstance(v, str):
        try:
            v = json.loads(v or '[]')
        except ValueError:
            raise ValueError('%s is not a JSON list' % what)
    if allow_empty and v in ([], None):
        return None
    if (not isinstance(v, (list, tuple)) or len(v) != 3
            or any(isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c) for c in v)):
        raise ValueError('%s: state [x, y, z]' % what)
    return [float(c) for c in v]


def _mass(what, v):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        raise ValueError('%s: a mass in kg, 0 or more, or left out (not stated)' % what)
    return float(v)


def _unit(what, v):
    n = math.sqrt(sum(c * c for c in v))
    if n < 1e-9:
        raise ValueError('%s: a direction, not [0, 0, 0]' % what)
    return [c / n for c in v]


def _passage(what, p):
    """{'bore_m', 'lip_radius_m'}: each a number above 0, or left out (not stated) -> dict with None for those."""
    out = {}
    for k in ('bore_m', 'lip_radius_m'):
        v = p.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0):
            raise ValueError('%s: %s is a number above 0, or left out (not stated)' % (what, k))
        out[k] = None if v is None else float(v)
    sw = p.get('swivel')
    if sw is not None and not isinstance(sw, bool):
        raise ValueError('%s: swivel is true or false (does the wire turn freely in it), or left out (not stated)' % what)
    out['swivel'] = sw
    return out


def _frame(what, face):
    """{'at_m', 'axis', 'x_axis'} -> (at, [x, y, z]) with z the axis; refused when not at right angles."""
    if not isinstance(face, dict) or not {'at_m', 'axis', 'x_axis'} <= set(face):
        raise ValueError('%s states at_m, axis and x_axis (a second direction, across the axis)' % what)
    z = _unit(what + ' axis', _vec(what + ' axis', face['axis']))
    x = _unit(what + ' x_axis', _vec(what + ' x_axis', face['x_axis']))
    if abs(sum(a * b for a, b in zip(x, z))) > 1e-6:
        raise ValueError('%s: x_axis is not at a right angle to axis' % what)
    return _vec(what + ' at_m', face['at_m']), [x, [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]], z]


def _find(manager, cls, name):
    r = next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)
    if r is None or not name:
        raise ValueError("no %s named '%s'" % (cls, name))
    return r


# ---------------------------------------------------------------- reading the rows
def read_coupling(manager, name):
    r = _find(manager, 'RoboticToolCoupling', name)
    w = "coupling '%s'" % name
    try:
        face = json.loads(_g(r, 'face_json') or '{}')
    except ValueError:
        raise ValueError('%s: face_json is not JSON' % w)
    if not isinstance(face, dict) or not {'at_m', 'axis', 'x_axis'} <= set(face):
        raise ValueError('%s: face_json states at_m, axis (out of the arm) and x_axis (a second direction, across '
                         'it), all in the link\'s frame' % w)
    z = _unit(w + ' axis', _vec(w + ' axis', face['axis']))
    x = _unit(w + ' x_axis', _vec(w + ' x_axis', face['x_axis']))
    if abs(sum(a * b for a, b in zip(x, z))) > 1e-6:
        raise ValueError('%s: x_axis is not at a right angle to axis' % w)
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    kind = _g(r, 'lock_kind')
    if kind not in COUPLING_LOCKS:
        raise ValueError('%s: lock_kind is one of %s' % (w, ', '.join(COUPLING_LOCKS)))
    try:
        lines = json.loads(_g(r, 'lines_json') or '[]')
    except ValueError:
        raise ValueError('%s: lines_json is not JSON' % w)
    if not isinstance(lines, list) or any(not isinstance(ln, dict) or ln.get('kind') not in ('power', 'signal', 'passage')
                                           for ln in lines):
        raise ValueError('%s: lines_json is a list of {"name", "kind": "power", "signal" or "passage", ...}' % w)
    for ln in lines:
        if ln['kind'] == 'passage':
            _passage(w + " passage '%s'" % ln.get('name'), ln)
    if not _g(r, 'on_link'):
        raise ValueError('%s: on_link is not stated' % w)
    return dict(name=name, arm=_g(r, 'arm_ref'), on_link=_g(r, 'on_link'), at_m=_vec(w + ' at_m', face['at_m']),
                frame=[x, y, z], arm_half_mass_kg=_mass(w + ' arm_half_mass_kg', _g(r, 'arm_half_mass_kg')),
                head_half_mass_kg=_mass(w + ' head_half_mass_kg', _g(r, 'head_half_mass_kg')), seat=_g(r, 'seat'),
                lock_kind=kind, holds_without_power=_yes_no(w + ' lock_holds_without_power', _g(r, 'lock_holds_without_power')),
                lock_torque_nm=_number_or_words(w + ' lock_torque_nm', _g(r, 'lock_torque_nm'), 'not stated'),
                lock_axial_n=_number_or_words(w + ' lock_axial_n', _g(r, 'lock_axial_n'), 'not stated'),
                lock_moment_nm=_number_or_words(w + ' lock_moment_nm', _g(r, 'lock_moment_nm'), 'not stated'),
                repeat_m=_number_or_words(w + ' repeat_m', _g(r, 'repeat_m'), 'not stated'),
                lines=lines, feeds_power=any(ln['kind'] == 'power' for ln in lines), source=_g(r, 'source'))


def read_head(manager, name):
    r = _find(manager, 'RoboticToolHead', name)
    w = "head '%s'" % name
    if _g(r, 'kind') not in HEAD_KINDS:
        raise ValueError('%s: kind is one of %s' % (w, ', '.join(HEAD_KINDS)))
    place = _g(r, 'engine_place')
    if place not in ENGINE_PLACES:
        raise ValueError('%s: engine_place is one of %s' % (w, ', '.join(ENGINE_PLACES)))
    axis = _vec(w + ' spindle_axis_json', _g(r, 'spindle_axis_json'), allow_empty=True)
    ratio = _g(r, 'spindle_ratio')
    if place != 'none':
        if axis is None:
            raise ValueError('%s: an engine turns a spindle, and spindle_axis_json is not stated' % w)
        if ratio is None or isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or ratio <= 0:
            raise ValueError('%s: spindle_ratio is not stated (drive unit turns per spindle turn, above 0)' % w)
    if place == 'in-head' and not _g(r, 'drive_unit_ref'):
        raise ValueError('%s: an engine in the head names its drive unit (drive_unit_ref)' % w)
    try:
        el = json.loads(_g(r, 'electrical_json') or '{}')
    except ValueError:
        raise ValueError('%s: electrical_json is not JSON' % w)
    if not isinstance(el, dict) or any(k in el and (isinstance(el[k], bool) or not isinstance(el[k], (int, float)) or el[k] < 0)
                                       for k in ('supply_v', 'continuous_w', 'peak_w', 'peak_s', 'duty')):
        raise ValueError('%s: electrical_json holds numbers, 0 or more (supply_v, continuous_w, peak_w, peak_s, duty)' % w)
    electrical = {k: (float(el[k]) if k in el else None) for k in ('supply_v', 'continuous_w', 'peak_w', 'peak_s', 'duty')}
    electrical['signals'] = el.get('signals')
    def js(key):
        try:
            v = json.loads(_g(r, key, None) or '{}')
        except ValueError:
            raise ValueError('%s: %s is not JSON' % (w, key))
        if not isinstance(v, dict):
            raise ValueError('%s: %s is a JSON object' % (w, key))
        return v
    sf, pj = js('stack_face_json'), js('passage_json')
    op = _g(r, 'operation', '') or ''
    if op and op not in OPERATIONS:
        raise ValueError('%s: operation is one of %s, or empty' % (w, ', '.join(OPERATIONS)))
    af = _g(r, 'always_fitted', '') or 'no'
    return dict(name=name, coupling=_g(r, 'coupling_ref'), kind=_g(r, 'kind'), electrical=electrical,
                stacks_on=_g(r, 'stacks_on_ref', '') or None, stack_face=_frame(w + ' stack_face_json', sf) if sf else None,
                always_fitted=_yes_no(w + ' always_fitted', af), operation=op or None,
                passage=_passage(w + ' passage_json', pj) if pj else None, mass_kg=_mass(w + ' mass_kg', _g(r, 'mass_kg')),
                com_m=_vec(w + ' com_json', _g(r, 'com_json'), allow_empty=True),
                tool_point_m=_vec(w + ' tool_point_json', _g(r, 'tool_point_json'), allow_empty=True),
                spindle_axis=None if axis is None else _unit(w + ' spindle axis', axis), engine_place=place,
                drive_unit=_g(r, 'drive_unit_ref') or None,
                engine_at_m=_vec(w + ' engine_at_json', _g(r, 'engine_at_json'), allow_empty=True),
                spindle_ratio=None if place == 'none' else float(ratio),
                spindle_efficiency=None if place == 'none' else _number_or_words(
                    w + ' spindle_efficiency', _g(r, 'spindle_efficiency'), 'not stated'),
                need_torque_nm=_number_or_words(w + ' spindle_torque_nm', _g(r, 'spindle_torque_nm'), 'not stated')
                if place != 'none' else None,
                need_speed_rad_s=_number_or_words(w + ' spindle_speed_rad_s', _g(r, 'spindle_speed_rad_s'), 'not stated')
                if place != 'none' else None,
                dock_feature=_g(r, 'dock_feature'), source=_g(r, 'source'))


def read_station(manager, name):
    r = _find(manager, 'RoboticToolStation', name)
    w = "station '%s'" % name
    if _g(r, 'kind') not in STATION_KINDS:
        raise ValueError('%s: kind is one of %s' % (w, ', '.join(STATION_KINDS)))
    lock = _g(r, 'lock_kind')
    if not lock:
        raise ValueError("%s: lock_kind is not stated (words, or 'none' when a head only rests there)" % w)
    locks = lock != 'none'
    return dict(name=name, kind=_g(r, 'kind'), cell=_g(r, 'cell_ref'), jig=_g(r, 'jig_ref'), coupling=_g(r, 'coupling_ref'),
                lock_kind=lock, locks=locks,
                holds_without_power=_yes_no(w + ' lock_holds_without_power', _g(r, 'lock_holds_without_power')) if locks else None,
                hold_torque_nm=_number_or_words(w + ' hold_torque_nm', _g(r, 'hold_torque_nm'), 'not stated') if locks else None,
                hold_axial_n=_number_or_words(w + ' hold_axial_n', _g(r, 'hold_axial_n'), 'not stated') if locks else None,
                hold_moment_nm=_number_or_words(w + ' hold_moment_nm', _g(r, 'hold_moment_nm'), 'not stated') if locks else None,
                senses_seated=_yes_no(w + ' senses_seated', _g(r, 'senses_seated')),
                drive_unit=_g(r, 'drive_unit_ref') or None,
                feeds_head=_yes_no(w + ' feeds_head', _g(r, 'feeds_head')), source=_g(r, 'source'))


# ---------------------------------------------------------------- what the arm carries
def _to_link(coupling, p):
    """A place in the coupling's frame (z out of the arm, from the face) -> the same place in the link's frame."""
    x, y, z = coupling['frame']
    return [coupling['at_m'][k] + p[0] * x[k] + p[1] * y[k] + p[2] * z[k] for k in range(3)]


def carried(coupling, head=None, unit=None):
    """What rides on the arm's link `on_link`: the coupling's arm half always, and with a head on it the head's half,
    the head and (engine in the head) its drive unit. unit: the drive unit's figures given by hand, {'mass_kg': ...}.
    -> loads [{what, mass_kg, at_m (coupling frame), on_link_m (link frame)}], the total and its centre of mass where
    every part is known, and what is not known. A part with no stated mass makes the total unknown, never smaller."""
    parts = [('the coupling\'s arm half', coupling['arm_half_mass_kg'], [0.0, 0.0, 0.0])]
    if head is not None:
        if head['coupling'] != coupling['name']:
            raise ValueError("head '%s' fits coupling '%s', not '%s'" % (head['name'], head['coupling'], coupling['name']))
        parts.append(('the coupling\'s head half', coupling['head_half_mass_kg'], [0.0, 0.0, 0.0]))
        parts.append(('head %s' % head['name'], head['mass_kg'], head['com_m']))
        if head['engine_place'] == 'in-head':
            parts.append(('drive unit %s in the head' % head['drive_unit'], _mass('the drive unit\'s mass', (unit or {}).get('mass_kg')),
                          head['engine_at_m']))
    loads, unknown = [], []
    for what, m, at in parts:
        if m is None:
            unknown.append('the mass of %s' % what)
        if at is None:
            unknown.append('where the centre of mass of %s is' % what)
        loads.append(dict(what=what, mass_kg=m, at_m=at, on_link_m=None if at is None else _to_link(coupling, at)))
    total = com = None
    if not unknown:
        total = sum(ld['mass_kg'] for ld in loads)
        if total > 0:
            com = [sum(ld['mass_kg'] * ld['at_m'][k] for ld in loads) / total for k in range(3)]
    return dict(on_link=coupling['on_link'], loads=loads, total_kg=total, com_m=com,
                com_on_link_m=None if com is None else _to_link(coupling, com),
                tool_point_on_link_m=None if head is None or head['tool_point_m'] is None else _to_link(coupling, head['tool_point_m']),
                unknown=unknown,
                note='the two coupling halves are taken at the face; a head\'s places are measured from the face')


# ---------------------------------------------------------------- heads in series
def stack_order(heads):
    """Heads of one coupling fitted in series -> them in order from the coupling outward. Exactly one sits on the
    coupling itself; each of the others is fitted onto one of them, one head per face; a head something is fitted
    onto states its stack face."""
    names = {h['name']: h for h in heads}
    base = [h for h in heads if h.get('stacks_on') is None]
    if len(base) != 1:
        raise ValueError('a stack has exactly one head on the coupling itself; here: %s' % (', '.join(h['name'] for h in base) or 'none'))
    order = [base[0]]
    while len(order) < len(heads):
        nxt = [h for h in heads if h.get('stacks_on') == order[-1]['name']]
        if len(nxt) != 1:
            left = sorted(set(names) - {h['name'] for h in order})
            raise ValueError("after head '%s': %s" % (order[-1]['name'], 'two heads on one face' if len(nxt) > 1 else
                                                      'nothing is fitted onto it, and %s are not in the stack' % ', '.join(left)))
        if order[-1].get('stack_face') is None:
            raise ValueError("head '%s' has a head fitted onto it and states no stack face" % order[-1]['name'])
        order.append(nxt[0])
    return order


def carried_stack(coupling, heads, units=None):
    """carried() for heads in series: each head's places are measured from the stack face of the head before it.
    units: {drive unit name: {'mass_kg': ...}}. -> the same shape as carried(), every place in the coupling's frame
    and on the link; `faces` gives where each head's own face is."""
    units = units or {}
    order = stack_order(heads)
    at, R = [0.0, 0.0, 0.0], [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]      # this head's frame in the coupling's: rows x, y, z
    place = lambda p: [at[k] + p[0] * R[0][k] + p[1] * R[1][k] + p[2] * R[2][k] for k in range(3)]
    parts, faces = [('the coupling\'s arm half', coupling['arm_half_mass_kg'], [0.0, 0.0, 0.0])], {}
    tool = None
    for h in order:
        if h['coupling'] != coupling['name']:
            raise ValueError("head '%s' fits coupling '%s', not '%s'" % (h['name'], h['coupling'], coupling['name']))
        faces[h['name']] = list(at)
        parts.append(('the coupling half of head %s' % h['name'], coupling['head_half_mass_kg'], list(at)))
        parts.append(('head %s' % h['name'], h['mass_kg'], None if h['com_m'] is None else place(h['com_m'])))
        if h['engine_place'] == 'in-head':
            parts.append(('drive unit %s in head %s' % (h['drive_unit'], h['name']), _mass('the drive unit\'s mass', (units.get(h['drive_unit']) or {}).get('mass_kg')),
                          None if h['engine_at_m'] is None else place(h['engine_at_m'])))
        if h['tool_point_m'] is not None:
            tool = place(h['tool_point_m'])
        if h is not order[-1]:
            fa, fR = h['stack_face']
            at, R = place(fa), [[sum(fR[i][j] * R[j][k] for j in range(3)) for k in range(3)] for i in range(3)]
    loads, unknown = [], []
    for what, m, p in parts:
        if m is None:
            unknown.append('the mass of %s' % what)
        if p is None:
            unknown.append('where the centre of mass of %s is' % what)
        loads.append(dict(what=what, mass_kg=m, at_m=p, on_link_m=None if p is None else _to_link(coupling, p)))
    total = com = None
    if not unknown:
        total = sum(ld['mass_kg'] for ld in loads)
        if total > 0:
            com = [sum(ld['mass_kg'] * ld['at_m'][k] for ld in loads) / total for k in range(3)]
    return dict(on_link=coupling['on_link'], order=[h['name'] for h in order], faces=faces, loads=loads, total_kg=total, com_m=com,
                com_on_link_m=None if com is None else _to_link(coupling, com),
                tool_point_on_link_m=None if tool is None else _to_link(coupling, tool), unknown=unknown,
                note='each head carries one coupling half at its own face; the working point is the outermost stated one')


def sampler_loads(*carried_sets):
    """Several couplings of one arm together (the hand's head, and a wire feed on its own coupling on another link):
    the carried() / carried_stack() answers -> one list in the shape materialsScience.arm_samples.from_mujoco takes
    as `carried` ([{what, body, at_m, mass_kg}], each place in its own link's frame). An unknown mass or place is
    refused, never dropped."""
    out = []
    for c in carried_sets:
        if c['unknown']:
            raise ValueError('what rides on %s is not known: %s' % (c['on_link'], '; '.join(c['unknown'])))
        out += [dict(what=ld['what'], body=c['on_link'], at_m=ld['on_link_m'], mass_kg=ld['mass_kg']) for ld in c['loads']]
    return out


def cut_place(strip_length_m, cut_from_strip_start_m, strip_to_cut_m):
    """Where the cut falls against the stripped length. The stripper bares strip_length_m of the wire; the wire is
    then fed on until the place cut_from_strip_start_m into the bared length (measured from its leading end, the one
    that goes out first) is at the cutter, which is strip_to_cut_m further along the wire than the stripper.
    The cut is INSIDE the bared length (Dustin 2026-12-29, the recommendation taken), so the laid piece ends bare and
    the next piece starts bare. -> how far to feed between strip and cut, and the bare length each side of the cut."""
    for k, v in (('strip_length_m', strip_length_m), ('strip_to_cut_m', strip_to_cut_m)):
        if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0:
            raise ValueError('cut_place: %s is a length above 0' % k)
    c = cut_from_strip_start_m
    if c is None or isinstance(c, bool) or not isinstance(c, (int, float)) or c < 0 or c > strip_length_m:
        raise ValueError('cut_place: the cut falls within the bared length (0 to %g m from its leading end)' % strip_length_m)
    back = strip_to_cut_m < c
    return dict(feed_between_strip_and_cut_m=None if back else strip_to_cut_m - c,
                why='the cut place is already past the cutter when the strip ends: the wire would have to be drawn back' if back else None,
                laid_end_bare_m=c, next_start_bare_m=strip_length_m - c, both_bare=0 < c < strip_length_m)


def wire_feed(coupling, heads, wire, cut=None):
    """A wire fed through heads in series (Dustin 2026-12-29: the guide is always there, the stripper and the cutter
    in series with it; "you guide it and then at the end of guiding it gets stripped briefly and then cut").
    wire: {'kind', 'diameter_m', 'least_bend_radius_m', 'stripped': True/False (has it a cover to strip), optionally
    'needs_swivel': True when the arm's twist joints turn the wire and nothing before the heads lets it turn}; a figure
    left out is not stated. cut: {'strip_length_m', 'cut_from_strip_start_m'} for a wire that is stripped (see
    cut_place; the distance from stripper to cutter along the wire is taken between their faces in the stack); left
    out: not stated. -> the order the wire meets the heads, the sequence of one feed, and whether the wire
    passes every way through (bore wider than the wire, lip no tighter than the wire's least bend radius): ok True,
    False, or None where a figure is not stated."""
    if not isinstance(wire.get('stripped'), bool):
        raise ValueError('wire_feed: the wire states stripped (True: it has a cover that is stripped; False: it has none)')
    order = stack_order(heads)
    ops = [h['operation'] for h in order]
    why, unknown = [], []
    if not order[0]['always_fitted'] or ops[0] != 'guide':
        why.append("the head on the coupling is the guide and is always fitted; here it is '%s' (operation %s, always fitted %s)"
                   % (order[0]['name'], ops[0], 'yes' if order[0]['always_fitted'] else 'no'))
    if None in ops or [OPERATIONS.index(o) for o in ops if o] != sorted(OPERATIONS.index(o) for o in ops if o) or len(set(ops)) != len(ops):
        why.append('the wire meets the heads in the order guide, strip, cut, each once; here: %s' % ', '.join(str(o) for o in ops))
    if 'cut' not in ops:
        why.append('no head cuts the wire')
    if wire['stripped'] and 'strip' not in ops:
        why.append('the wire has a cover and no head strips it')
    if not wire['stripped'] and 'strip' in ops:
        why.append('the wire has no cover, and a stripper is in the stack')
    ways = [("coupling '%s' passage '%s'" % (coupling['name'], ln.get('name')), _passage('passage', ln)) for ln in coupling['lines'] if ln['kind'] == 'passage']
    if not ways:
        why.append("coupling '%s' has no way through for a wire" % coupling['name'])
    for h in order:
        if h is order[-1] and h['operation'] == 'cut' and h['passage'] is None:
            continue                                   # the wire ends in the cutter
        if h['passage'] is None:
            why.append("head '%s' has no way through for the wire" % h['name'])
        else:
            ways.append(("head '%s'" % h['name'], h['passage']))
    if wire.get('needs_swivel') is True:        # the arm's twist joints turn the wire's end against its start (econ's route)
        sws = [p['swivel'] for _w, p in ways]
        if True not in sws:
            if None in sws:
                unknown.append('whether the wire can turn freely in any way through (the arm twists it; swivel not stated)')
            else:
                why.append('the arm twists the wire and no way through lets it turn freely (a swivel at the spool is the other answer; then the wire does not need one here)')
    d, rb = wire.get('diameter_m'), wire.get('least_bend_radius_m')
    for what, p in ways:
        if d is None or p['bore_m'] is None:
            unknown.append('whether the wire passes the bore of %s' % what)
        elif p['bore_m'] <= d:
            why.append('%s: bore %.4g m, the wire is %.4g m' % (what, p['bore_m'], d))
        if rb is None or p['lip_radius_m'] is None:
            unknown.append('whether the lip of %s bends the wire tighter than it allows' % what)
        elif p['lip_radius_m'] < rb:
            why.append('%s: lip radius %.4g m, the wire\'s least bend radius is %.4g m' % (what, p['lip_radius_m'], rb))
    place = None
    if cut is not None and not why and 'strip' in ops:
        faces = carried_stack(coupling, heads, {h['drive_unit']: dict(mass_kg=0.0) for h in order if h['drive_unit']})['faces']
        fs, fc_ = faces[order[ops.index('strip')]['name']], faces[order[ops.index('cut')]['name']]
        place = cut_place(cut.get('strip_length_m'), cut.get('cut_from_strip_start_m'), math.sqrt(sum((a - b) ** 2 for a, b in zip(fs, fc_))))
        if place['why']:
            why.append(place['why'])
    seq = ['feed through the guide to the length wanted'] + (['strip briefly'] if 'strip' in ops else [])
    if place and place['feed_between_strip_and_cut_m'] is not None:
        seq.append('feed on %.4g m, so the cut falls %.4g m into the bared length' % (place['feed_between_strip_and_cut_m'], place['laid_end_bare_m']))
    seq += ['cut'] if 'cut' in ops else []
    return dict(wire=wire.get('kind'), order=[h['name'] for h in order], operations=ops, sequence=seq,
                ok=False if why else (None if unknown else True), why='; '.join(why) or None, unknown=unknown,
                cut=place, cut_note='the cut is placed inside the bared length, so the laid piece ends bare and the next starts bare; '
                                    'where in it is stated per feed' if 'strip' in ops else 'a wire with no cover: nothing to place')


# ---------------------------------------------------------------- the engine of a head
def spindle(head, station=None, unit=None):
    """What turns the bit, and what it gives there. unit: the figures of the drive unit that does it, at its output
    shaft, given by hand: {'name', 'torque_nm', 'speed_rad_s'} (the head's own unit for `in-head`, the station's for
    `at-station`).  -> where the engine is, the torque and speed at the spindle (unit torque x ratio x efficiency,
    unit speed / ratio), and against what the work asks (the head row's spindle_torque_nm / spindle_speed_rad_s).
    ok is True, False, or None where something needed is not stated."""
    place = head['engine_place']
    if place == 'none':
        return dict(ok=None, engine_place=place, why='this head turns nothing')
    if place == 'at-station':
        if station is None:
            return dict(ok=None, engine_place=place, why='the engine is fixed to a station, and none was named')
        if station['drive_unit'] is None:
            return dict(ok=False, engine_place=place, why="station '%s' has no drive unit for a head whose engine is at "
                                                          "the station" % station['name'])
        name = station['drive_unit']
    else:
        name = head['drive_unit']
    out = dict(engine_place=place, drive_unit=name, ratio=head['spindle_ratio'], efficiency=head['spindle_efficiency'],
               need_torque_nm=head['need_torque_nm'], need_speed_rad_s=head['need_speed_rad_s'])
    unit = unit or {}
    if unit.get('name') not in (None, name):
        raise ValueError("the figures given are of drive unit '%s', the engine is '%s'" % (unit.get('name'), name))
    t, w = unit.get('torque_nm'), unit.get('speed_rad_s')
    unknown = []
    if t is None:
        unknown.append('the drive unit\'s torque at its shaft')
    if w is None:
        unknown.append('the drive unit\'s speed at its shaft')
    if head['spindle_efficiency'] is None:
        unknown.append('what the head passes on from its input to the bit (spindle_efficiency not stated)')
    torque = None if t is None or head['spindle_efficiency'] is None else t * head['spindle_ratio'] * head['spindle_efficiency']
    speed = None if w is None else w / head['spindle_ratio']
    if head['need_torque_nm'] is None:
        unknown.append('the torque the work asks at the bit (not stated)')
    if head['need_speed_rad_s'] is None:
        unknown.append('the speed the work asks at the bit (not stated)')
    why = []
    if torque is not None and head['need_torque_nm'] is not None and torque < head['need_torque_nm']:
        why.append('%.4g N m at the bit, the work asks %.4g' % (torque, head['need_torque_nm']))
    if speed is not None and head['need_speed_rad_s'] is not None and speed < head['need_speed_rad_s']:
        why.append('%.4g rad/s at the bit, the work asks %.4g' % (speed, head['need_speed_rad_s']))
    out.update(torque_nm=torque, speed_rad_s=speed, unknown=unknown,
               ok=False if why else (None if unknown else True), why='; '.join(why) or None,
               torque_margin=None if torque is None or head['need_torque_nm'] is None else torque / head['need_torque_nm'] - 1.0,
               note='the drive unit\'s own figures are its rating (faults and factors are the unit\'s); no factor is added here')
    return out


def reaction(torque_nm, coupling, station=None, arm_about_axis_nm=None, press_force_n=None):
    """Who takes the torque of the running spindle. With a station: the station's lock (the arm carries no process
    force, D-mfc-7). Without: the coupling's lock and the arm's joints about the spindle axis (arm_about_axis_nm, from
    the arm's own figures at that pose; not stated = unknown). What must be held is the torque x the declared static
    factor (shelving.custom.microfactory_tool_press.dock_requirements)."""
    from shelving.custom import microfactory_tool_press as P
    need = P.dock_requirements(torque_nm, press_force_n)
    out = dict(must_hold_torque_nm=need['reaction_torque_nm'], must_hold_axial_n=need['axial_reaction_n'],
               factor=need['factor'], factor_basis=need['factor_basis'])

    def held(what, cap, want):
        if want is None:
            return None, None
        if cap is None:
            return None, 'how much %s holds is not stated' % what
        return (cap >= want), (None if cap >= want else '%s holds %.4g, %.4g is needed' % (what, cap, want))

    checks = []
    if station is not None:
        if not station['locks']:
            return dict(out, taken_by=station['name'], ok=False,
                        why="station '%s' has no lock: a head only rests there, and nothing takes the torque" % station['name'])
        checks.append(held("station '%s' about the spindle axis" % station['name'], station['hold_torque_nm'], out['must_hold_torque_nm']))
        checks.append(held("station '%s' along the axis" % station['name'], station['hold_axial_n'], out['must_hold_axial_n']))
        taken = station['name']
    else:
        checks.append(held("coupling '%s' about its axis" % coupling['name'], coupling['lock_torque_nm'], out['must_hold_torque_nm']))
        checks.append(held('the arm about the spindle axis at this pose', arm_about_axis_nm, out['must_hold_torque_nm']))
        checks.append(held("coupling '%s' along its axis" % coupling['name'], coupling['lock_axial_n'], out['must_hold_axial_n']))
        taken = 'the arm, through coupling %s' % coupling['name']
    fails = [w for okk, w in checks if okk is False]
    unknown = [w for okk, w in checks if okk is None and w]
    return dict(out, taken_by=taken, ok=False if fails else (None if unknown else True),
                why='; '.join(fails) or None, unknown=unknown)


def engine_choice(coupling, variants, station, scenario, units):
    """Where the engine sits is chosen PER SCENARIO (Dustin 2026-12-29: "it would vary per scenario so we should be
    able to configure for both"). variants: head rows that are the same tool with the engine in different places.
    station: the dock of the scenario, or None for work with no dock. units: {drive unit name: {'mass_kg',
    'torque_nm', 'speed_rad_s'}} given by hand.
    scenario: {'torque_nm': at the bit, 'arm_lets_go': True/False, 'arm_about_axis_nm': what the arm holds about the
    spindle axis there (None = not stated), 'press_force_n': optional}; every key but the last is stated.
    -> every variant's result (failures and unknowns kept, with the words) and the pick: among those that pass, the
    one the arm carries least with. Nothing is picked from an unknown."""
    for k in ('torque_nm', 'arm_lets_go', 'arm_about_axis_nm'):
        if k not in scenario:
            raise ValueError('engine_choice: the scenario states %s' % k)
    if not isinstance(scenario['arm_lets_go'], bool):
        raise ValueError('engine_choice: arm_lets_go is True or False')
    if station is None and scenario['arm_lets_go']:
        raise ValueError('engine_choice: with no dock the arm cannot let go of the head')
    t = scenario['torque_nm']
    rows = []
    for h in variants:
        why, unknown = [], []
        place = h['engine_place']
        unit_name = (station or {}).get('drive_unit') if place == 'at-station' else h['drive_unit']
        unit = units.get(unit_name) if unit_name else None
        if place == 'none':
            why.append('this head turns nothing')
        elif place == 'at-station':
            if station is None:
                why.append('its engine is fixed to a dock, and this work has none')
            elif station['drive_unit'] is None:
                why.append("dock '%s' has no drive unit" % station['name'])
        else:
            fed_by_dock = station is not None and station['feeds_head']
            if scenario['arm_lets_go'] and not fed_by_dock:
                why.append('the arm lets go, and only the coupling feeds the engine in the head')
            elif not scenario['arm_lets_go'] and not (coupling['feeds_power'] or fed_by_dock):
                why.append('nothing feeds the engine in the head')
        sp = None
        if not why:
            sp = spindle(dict(h, need_torque_nm=t), station, dict(unit or {}, name=unit_name))
            if sp['torque_nm'] is None:
                unknown.append('the torque at the bit')
            elif sp['torque_nm'] < t:
                why.append('%.4g N m at the bit, the work asks %.4g' % (sp['torque_nm'], t))
            r = reaction(t, coupling, station, scenario['arm_about_axis_nm'], scenario.get('press_force_n'))
            if r['ok'] is False:
                why.append(r['why'])
            elif r['ok'] is None:
                unknown += r['unknown']
        c = carried(coupling, h, unit if place == 'in-head' else None)
        if c['unknown']:
            unknown += c['unknown']
        rows.append(dict(head=h['name'], engine_place=place, drive_unit=unit_name, carried_kg=c['total_kg'],
                         torque_at_bit_nm=None if sp is None else sp['torque_nm'],
                         ok=False if why else (None if unknown else True), why='; '.join(why) or None, unknown=unknown))
    good = [r for r in rows if r['ok'] is True]
    pick = min(good, key=lambda r: r['carried_kg'])['head'] if good else None
    return dict(pick=pick, rows=rows, rule='among the variants that pass, the one the arm carries least with')


def hazards(coupling, heads, stations):
    """What is unsafe, and what is not stated, about one coupling with its heads and stations -> (hazards, unknown),
    each a list of sentences."""
    hz, un = [], []
    if COUPLING_LOCKS[coupling['lock_kind']]:
        hz.append("coupling '%s' (%s): %s" % (coupling['name'], coupling['lock_kind'], COUPLING_LOCKS[coupling['lock_kind']]))
    if not coupling['holds_without_power']:
        hz.append("coupling '%s' lets go without power: a head on the arm falls when power is lost" % coupling['name'])
    if coupling['repeat_m'] is None:
        un.append("how closely coupling '%s' brings a head back to the same place" % coupling['name'])
    for h in heads:
        if h['coupling'] != coupling['name']:
            hz.append("head '%s' fits coupling '%s', not this one" % (h['name'], h['coupling']))
        if h['engine_place'] == 'in-head' and not coupling['feeds_power'] and not any(s['feeds_head'] for s in stations):
            hz.append("head '%s' has its engine in the head, and neither the coupling nor any station feeds it" % h['name'])
        if h['engine_place'] == 'in-head' and coupling['feeds_power'] and not any(
                s['feeds_head'] for s in stations if s['kind'] == 'jig-dock'):
            hz.append("head '%s' is fed only through the coupling: the arm cannot let go of it while it runs "
                      "(ruling D-mfc-8 has the arm let go during the press)" % h['name'])
        if h['engine_place'] == 'at-station' and not any(s['drive_unit'] for s in stations if s['kind'] == 'jig-dock'):
            hz.append("head '%s' needs a drive unit at the dock, and no dock has one" % h['name'])
    for s in stations:
        if s['coupling'] != coupling['name']:
            hz.append("station '%s' takes the heads of coupling '%s', not this one" % (s['name'], s['coupling']))
        if not s['locks']:
            hz.append("station '%s' has no lock: a head only rests there (a knock can unseat it)" % s['name'])
        elif not s['holds_without_power']:
            hz.append("station '%s' lets go without power" % s['name'])
        if not s['senses_seated']:
            hz.append("station '%s' does not report that a head is in: the coupling is let go on the arm's word alone" % s['name'])
        if s['locks'] and s['kind'] == 'jig-dock' and s['hold_torque_nm'] is None:
            un.append("how much torque dock '%s' holds" % s['name'])
    if len(heads) > sum(1 for s in stations if s['kind'] == 'rack-pocket'):
        hz.append('%d head(s) and %d rack pocket(s): with a head on the arm, every other head needs a pocket, and the '
                  'one on the arm needs a free one to be put down' % (len(heads), sum(1 for s in stations if s['kind'] == 'rack-pocket')))
    return hz, un


# ---------------------------------------------------------------- the state, and the only order allowed
class Changer:
    """One coupling, its heads and its stations, as they stand. Every method that changes something answers
    dict(ok, why) and changes nothing when it refuses. The rule it keeps: a head is at every moment held by the
    locked coupling or by a station; and the spindle turns only where its torque is taken and its engine is fed.

    The arm's place is told to it (`arrive`, `leave`): it does not move the arm. `on_arm` is the head on the
    coupling (locked on), `mated` the station the coupling's face is at, `seated` {station: head}, `station_locked`
    {station: True/False}, `running` the head whose spindle turns."""

    def __init__(self, coupling, heads, stations, seated, on_arm=None, free_run_torque_nm=None, stacked=()):
        """seated: {station name: head name} at the start; on_arm: the head locked on the arm at the start, or None.
        free_run_torque_nm: the torque up to which a spindle may run on the arm with no station (what the arm and
        the coupling were shown to hold, by the caller); None = a spindle never runs off a station."""
        self.coupling = coupling
        self.heads = {h['name']: h for h in heads}
        self.stations = {s['name']: s for s in stations}
        for s, h in seated.items():
            if s not in self.stations or h not in self.heads:
                raise ValueError("seated: station '%s' or head '%s' is not one of these" % (s, h))
        stacked = list(stacked)             # heads fitted in series onto the one on the coupling, from it outward
        if stacked and on_arm is None:
            raise ValueError('stacked: heads are fitted onto the head on the coupling, and none is on it')
        placed = list(seated.values()) + ([on_arm] if on_arm else []) + stacked
        if on_arm is not None and on_arm not in self.heads:
            raise ValueError("on_arm: '%s' is not one of these heads" % on_arm)
        if sorted(placed) != sorted(self.heads):
            raise ValueError('every head is in exactly one place at the start: %s placed, %s exist'
                             % (sorted(placed), sorted(self.heads)))
        self.seated = {s: seated.get(s) for s in self.stations}
        self.station_locked = {s: (self.seated[s] is not None and self.stations[s]['locks']) for s in self.stations}
        self.on_arm = on_arm
        self.stacked = []
        for h in stacked:
            why = self._fits_on_top(h)
            if why:
                raise ValueError('stacked: ' + why)
            self.stacked.append(h)
        self.mated = None
        self.running = None
        self.free_run_torque_nm = free_run_torque_nm
        self.log = []

    def _no(self, why):
        return dict(ok=False, why=why)

    def _did(self, what):
        self.log.append(what)
        return dict(ok=True, did=what)

    def arrive(self, station):
        """The coupling's face has come to this station's place (the arm's doing). With a head on the arm the head
        is now in the station; with none, the face is on the head that waits there (or on an empty station)."""
        if station not in self.stations:
            return self._no("no station '%s'" % station)
        if self.mated is not None:
            return self._no("the arm is at station '%s'" % self.mated)
        if self.running is not None:
            return self._no('the spindle is running')
        if self.on_arm is not None:
            if self.seated[station] is not None:
                return self._no("station '%s' holds head '%s'; the arm carries '%s'" % (station, self.seated[station], self.on_arm))
            self.seated[station] = self.on_arm
        self.mated = station
        return self._did('at ' + station)

    def lock_station(self, station):
        if self.seated.get(station) is None:
            return self._no("no head is in station '%s'" % station)
        if not self.stations[station]['locks']:
            return self._no("station '%s' has no lock" % station)
        self.station_locked[station] = True
        return self._did('station %s locked' % station)

    def unlock_station(self, station):
        h = self.seated.get(station)
        if h is None:
            return self._no("no head is in station '%s'" % station)
        if self.running == h:
            return self._no('the spindle is running')
        if not (self.mated == station and self.on_arm == h):
            return self._no("head '%s' would be held by nothing: the coupling is not locked onto it" % h)
        self.station_locked[station] = False
        return self._did('station %s unlocked' % station)

    def lock_coupling(self):
        if self.on_arm is not None:
            return self._no("the coupling is locked onto '%s'" % self.on_arm)
        h = self.seated.get(self.mated) if self.mated else None
        if h is None:
            return self._no('the coupling\'s face is on no head')
        self.on_arm = h
        return self._did('coupling locked onto %s' % h)

    def unlock_coupling(self):
        h = self.on_arm
        if h is None:
            return self._no('no head is on the coupling')
        if self.heads[h].get('always_fitted'):
            return self._no("head '%s' is always fitted: it is not put down" % h)
        if self.stacked:
            return self._no("head '%s' has '%s' fitted onto it: the outermost head comes off first" % (h, self.stacked[-1]))
        if self.mated is None or self.seated[self.mated] != h:
            return self._no("head '%s' is in no station: it would fall" % h)
        s = self.stations[self.mated]
        if s['locks'] and not self.station_locked[self.mated]:
            return self._no("station '%s' is not locked: head '%s' would be held by nothing" % (self.mated, h))
        if self.running == h and not self._fed(h, without_arm=True):
            return self._no("head '%s' is running and is fed through the coupling" % h)
        self.on_arm = None
        return self._did('coupling unlocked')

    def leave(self):
        """The arm goes from the station it is at: with the head if the coupling is locked onto it, without it
        otherwise."""
        s = self.mated
        if s is None:
            return self._no('the arm is at no station')
        h = self.seated[s]
        if h is not None and self.on_arm == h:
            if self.station_locked[s]:
                return self._no("station '%s' and the coupling both hold head '%s': one must let go first" % (s, h))
            if self.running == h:
                return self._no('the spindle is running')
            self.seated[s] = None
        self.mated = None
        return self._did('left ' + s)

    def _fed(self, h, without_arm=False):
        head = self.heads[h]
        st = next((s for s, x in self.seated.items() if x == h), None)
        if head['engine_place'] == 'at-station':
            return st is not None and self.stations[st]['drive_unit'] is not None
        if head['engine_place'] == 'in-head':
            by_arm = (not without_arm) and self.on_arm == h and self.coupling['feeds_power']
            return by_arm or (st is not None and self.stations[st]['feeds_head'])
        return False

    def start(self, head, torque_nm):
        """Turn the head's spindle, up to torque_nm at the bit."""
        if head not in self.heads:
            return self._no("no head '%s'" % head)
        if isinstance(torque_nm, bool) or not isinstance(torque_nm, (int, float)) or not 0 < torque_nm < float('inf'):
            # the torque is a LIMIT: a negative one, or one that is no number, would pass every "holds at least" test below
            return self._no('the torque at the bit is a limit above 0 (%r was given); the direction is the speed\'s sign' % (torque_nm,))
        if self.running is not None:
            return self._no("head '%s' is running" % self.running)
        if self.heads[head]['engine_place'] == 'none':
            return self._no("head '%s' turns nothing" % head)
        st = next((s for s, x in self.seated.items() if x == head), None)
        if st is not None:
            r = reaction(torque_nm, self.coupling, self.stations[st])
            if not self.station_locked[st]:
                return self._no("station '%s' is not locked" % st)
            if r['ok'] is not True:
                return self._no(r['why'] or 'not known to hold: ' + '; '.join(r['unknown']))
        elif self.on_arm == head:
            if self.free_run_torque_nm is None or torque_nm * reaction(torque_nm, self.coupling)['factor'] > self.free_run_torque_nm:
                return self._no('on the arm with no station, nothing is shown to take %.4g N m' % torque_nm)
        if not self._fed(head):
            return self._no("nothing feeds the engine of head '%s' where it is" % head)
        self.running = head
        return self._did('%s running' % head)

    def stop(self):
        if self.running is None:
            return self._no('no spindle is running')
        h, self.running = self.running, None
        return self._did('%s stopped' % h)

    def torque_taken_by(self):
        """Where the running spindle's reaction goes: a station's name, 'arm', or None when nothing runs."""
        if self.running is None:
            return None
        st = next((s for s, x in self.seated.items() if x == self.running), None)
        return st if st is not None else 'arm'

    # -- heads in series: only the outermost one is taken off or put on, at a station, with the rest staying on the arm
    def stack_now(self):
        """The heads on the arm from the coupling outward ([] with none)."""
        return ([self.on_arm] if self.on_arm else []) + list(self.stacked)

    def _fits_on_top(self, h):
        top = self.stack_now()[-1] if self.on_arm else None
        if top is None:
            return 'no head is on the coupling'
        if self.heads[h].get('stacks_on') != top:
            return "head '%s' is fitted onto '%s', and the outermost head on the arm is '%s'" % (h, self.heads[h].get('stacks_on'), top)
        if self.heads[top].get('stack_face') is None:
            return "head '%s' states no stack face" % top
        return ''

    def top_off(self, station):
        """The outermost head of the stack is left in a station (the arm at it): seated, the station locked, then let
        go. The head on the coupling itself is not a top: it is put down with put_down."""
        if station not in self.stations:
            return self._no("no station '%s'" % station)
        if not self.stacked:
            return self._no('no head is fitted onto the one on the coupling')
        if self.running is not None:
            return self._no('the spindle is running')
        if self.mated is not None:
            return self._no("the arm is at station '%s'" % self.mated)
        if self.seated[station] is not None:
            return self._no("station '%s' holds head '%s'" % (station, self.seated[station]))
        h = self.stacked.pop()
        self.seated[station] = h
        self.station_locked[station] = self.stations[station]['locks']
        return self._did('%s left in %s' % (h, station))

    def top_on(self, station):
        """The head waiting in a station is fitted onto the outermost head on the arm (the arm at it): locked on,
        then the station lets go."""
        if station not in self.stations:
            return self._no("no station '%s'" % station)
        h = self.seated.get(station)
        if h is None:
            return self._no("no head is in station '%s'" % station)
        if self.running is not None:
            return self._no('the spindle is running')
        if self.mated is not None:
            return self._no("the arm is at station '%s'" % self.mated)
        why = self._fits_on_top(h)
        if why:
            return self._no(why)
        self.stacked.append(h)
        self.seated[station] = None
        self.station_locked[station] = False
        return self._did('%s fitted onto %s' % (h, self.stack_now()[-2]))

    def rides_on_arm(self):
        """The head whose weight the arm carries now: the one on the coupling, unless a station holds it too (then
        the station is taken to carry it). None = the coupling's arm half only."""
        if self.on_arm is None or self.on_arm in self.seated.values():
            return None
        return self.on_arm

    def power_lost(self):
        """What happens to each head if power is lost now -> [sentence]. An empty list means nothing falls."""
        out = []
        for h in self.heads:
            st = next((s for s, x in self.seated.items() if x == h), None)
            by_station = st is not None and (not self.stations[st]['locks'] or (
                self.station_locked[st] and self.stations[st]['holds_without_power']))
            by_arm = h in self.stack_now() and self.coupling['holds_without_power']   # a stack's joints are the same coupling
            if not (by_station or by_arm):
                out.append("head '%s' is held by nothing without power" % h)
        return out

    # -- whole sequences, each step through the methods above; a refusal stops it and is returned with what was done
    def _run(self, steps):
        """A sequence done WHOLE or not at all: every rule here is known before anything moves, so a sequence one of
        whose steps is refused leaves the changer as it was (found by random plans, 2026-12-29: a `take` with a head
        already on the arm had first arrived, and left that head seated in the pocket while still on the arm).
        -> dict(ok, done) or dict(ok False, why, done [] , refused_after [what would have been done before it])."""
        before = (dict(self.seated), dict(self.station_locked), self.on_arm, list(self.stacked), self.mated, self.running, len(self.log))
        done = []
        for fn, args in steps:
            r = fn(*args)
            if not r['ok']:
                self.seated, self.station_locked, self.on_arm, self.stacked, self.mated, self.running = (
                    before[0], before[1], before[2], before[3], before[4], before[5])
                del self.log[before[6]:]
                return dict(ok=False, why=r['why'], done=[], refused_after=done)
            done.append(r['did'])
        return dict(ok=True, done=done)

    def put_down(self, station):
        """Arm with a head, away from any station -> head left in the station, arm away and empty."""
        steps = [(self.arrive, (station,))]
        if self.stations.get(station, {}).get('locks'):
            steps.append((self.lock_station, (station,)))
        return self._run(steps + [(self.unlock_coupling, ()), (self.leave, ())])

    def take(self, station):
        """Arm empty, away -> the head of that station on the arm, arm away."""
        steps = [(self.arrive, (station,)), (self.lock_coupling, ())]
        if self.station_locked.get(station):
            steps.append((self.unlock_station, (station,)))
        return self._run(steps + [(self.leave, ())])

    def swap(self, put_in, take_from):
        """Put the head on the arm down in one station and take the head of another."""
        before = (dict(self.seated), dict(self.station_locked), self.on_arm, list(self.stacked), self.mated, self.running, len(self.log))
        a = self.put_down(put_in)
        if not a['ok']:
            return a
        b = self.take(take_from)
        if not b['ok']:                     # WHOLE or not at all, as every sequence here: the head stays on the arm
            self.seated, self.station_locked, self.on_arm, self.stacked, self.mated, self.running = before[:6]
            del self.log[before[6]:]
            return dict(ok=False, why=b['why'], done=[], refused_after=a['done'] + b.get('refused_after', []))
        return dict(ok=True, done=a['done'] + b['done'])

    def work(self, dock, torque_nm, let_go):
        """Seat the head on the arm in a dock and run it there. let_go: True = the arm lets go while it runs (D-mfc-8);
        False = the arm stays on it. Ends running; `finish` ends the work."""
        steps = [(self.arrive, (dock,)), (self.lock_station, (dock,))]
        if let_go:
            steps.append((self.unlock_coupling, ()))
        return self._run(steps + [(self.start, (self.on_arm, torque_nm))])

    def finish(self, dock):
        """Stop, take the head back if the arm had let go, release the dock and go."""
        steps = [(self.stop, ())]
        if self.on_arm is None:
            steps.append((self.lock_coupling, ()))
        return self._run(steps + [(self.unlock_station, (dock,)), (self.leave, ())])


# ---------------------------------------------------------------- the door
@read_only
def tool_head_check(manager, head_name='', station_name='', unit_mass_kg=None, unit_torque_nm=None,
                    unit_speed_rad_s=None, arm_about_axis_nm=None, **_):
    """One head on its coupling: what the arm carries with it, what turns its bit and what that gives there, who
    takes the spindle's torque (at the named station, or on the arm with none), and what is unsafe or not stated
    about the coupling, its heads and its stations."""
    def run():
        head = read_head(manager, head_name)
        coupling = read_coupling(manager, head['coupling'])
        station = read_station(manager, station_name) if station_name else None
        heads = [read_head(manager, _g(r, 'name')) for r in _rows(manager, 'RoboticToolHead') if _g(r, 'coupling_ref') == coupling['name']]
        stations = [read_station(manager, _g(r, 'name')) for r in _rows(manager, 'RoboticToolStation')
                    if _g(r, 'coupling_ref') == coupling['name']]
        unit = dict(mass_kg=_opt('unit_mass_kg', unit_mass_kg), torque_nm=_opt('unit_torque_nm', unit_torque_nm),
                    speed_rad_s=_opt('unit_speed_rad_s', unit_speed_rad_s))
        sp = spindle(head, station, unit)
        t = head['need_torque_nm']
        hz, un = hazards(coupling, heads, stations)
        return dict(ok=True, head=head['name'], kind=head['kind'], coupling=coupling['name'], arm=coupling['arm'],
                    carried=carried(coupling, head, unit), without_head=carried(coupling),
                    spindle=sp,
                    reaction=None if t is None else reaction(t, coupling, station, _opt('arm_about_axis_nm', arm_about_axis_nm)),
                    electrical=head['electrical'],
                    hazards=hz, unknown=un, not_modelled=list(NOT_MODELLED), source=head['source'])
    return _answer(run)
