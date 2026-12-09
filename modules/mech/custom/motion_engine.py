"""
@module mech.custom.motion_engine

THE 1-DOF engine of Polari's mech module (MECH_FREECAD_INTERCHANGE_PLAN §3.5,
§9.1, D-mxc-4, D-mxc-11). One integrator, linear AND rotary, with nothing
of any consumer inside it: the drawer (mxc-4), the M1 printer axis (mxc-8)
and the clock rotor (mxc-7) each hand it a `model` dict and a `drive`.

    M·q̈ = F_drive − F_friction(μ, N, sign q̇) − c·q̇ − F_detent(q) − F_load − F_gravity

HONESTY — what this is and is not
- A rigid body with ONE degree of freedom. No compliance, no backlash
  dynamics (yet). BY DEFAULT a joint limit is an inelastic hard stop
  (velocity → 0, `at_limit` set) with no contact stiffness and so no
  impact force. OPTIONALLY (cft-6, level C4) a limit may be a COMPLIANT
  stop — see "Compliant stops" below; absent stiffness = the hard stop,
  bit for bit. No 3-D reactions: the lateral load
  (`side_force`) and the cantilever moment (`tip_moment_nm`) are reported
  from the model's own functions, they do not feed back into the motion.
- Friction is Coulomb with distinct static / kinetic levels and a
  STICK/SLIP treatment (Karnopp-style):
    * stuck (|q̇| = 0): the body stays stuck while |F_net| ≤ F_s = μ_s·N and
      the friction force exactly cancels F_net; it breaks away when
      |F_net| > F_s, then kinetic friction F_k = μ_k·N opposes the motion;
    * sliding: F_k opposes sign(q̇); if the step would carry q̇ through
      zero the body is stopped EXACTLY at the zero crossing (q advanced by
      the stopping distance) and re-enters the stick test next step.
  The normal force may depend on position (`friction.normal_fn`) — a drawer
  on fixed runners binds harder the further it is out.
- Integration is velocity-Verlet (q += q̇·dt + ½q̈·dt², q̇ += q̈·dt) with the
  acceleration taken at the start of the step; it is exact for a constant
  net force, which is what the hand-computed selftests pin (x = ½(F/m)t² to
  1e-6). The viscous term is therefore explicit — keep c·dt/M ≪ 1.
- Units: a linear joint integrates in SI metres internally and reports
  `q` in mm (FreeCAD's unit, and the joint's limits_json unit); a rotary
  joint works in rad throughout. Forces are N, torques N·m, time s.
- The drive formula is parsed by a tiny SAFE evaluator (no eval) that
  accepts exactly what FreeCAD's Motion Formula accepts: `time`, + - * /
  ^, parentheses, sin, cos (plus tan, sqrt, abs, exp, pi) — and REFUSES
  min / max by name, because FreeCAD silently produces 0 frames for them
  (verified on econ, 2026-11-03). So a formula that runs here exports.

Compliant stops (cft-6, CONTACT_AND_FASTENING_PLAN C4) — `model['stops']`
= {'max': spec, 'min': spec}, each side optional, spec = {stiffness,
damping, stiffness_basis, damping_basis} in SI of the internal coordinate:
k in N/m and c in N·s/m (linear), N·m/rad and N·m·s/rad (rotary).
- The model: a LINEAR spring-damper (Kelvin-Voigt) acting on the ONE
  degree of freedom while the body is past the limit, penetration x > 0:
      F_stop = max(0, k·x + c·ẋ)        (ẋ = rate of penetration)
  The clamp means the stop never pulls: on the way out, once c·ẋ would
  outweigh k·x the stop force is zero and the body leaves before x = 0
  (the spring energy ½·k·x² still stored then is NOT returned to the
  body — it is part of `stop_energy_absorbed_j`, beside the damper's
  ∫c·ẋ² dt in `stop_damper_energy_j`).
- k is the stop AND the structure behind it lumped into one spring; the
  moving mass is the joint's whole inertia. No plasticity, no wear, no
  rate- or temperature-dependence, no Hertzian (non-linear) contact law,
  no restitution coefficient fitted: the rebound follows from k and c.
- No default stiffness exists anywhere: a side without a spec is the hard
  stop above, and with no `stops` at all every output equals the hard-stop
  engine's (the compliant code paths are not entered).
- Integration (force drives): free flight is the velocity-Verlet step
  above; the step that ENTERS the stop is split at the exact crossing of
  the free parabola, and every step in contact is classical RK4 on the full
  equation (spring, damper, friction with the stage velocity's sign,
  detent, drive at the stage time), with the absorbed and damper energies
  integrated as extra RK4 states. Admission criterion, refused with the
  suggested step otherwise (the same spirit as the rotary c·dt/J ≤ 0.05):
      dt ≤ T_n / 20,  T_n = 2π·√(M/k)                (ω_n·dt ≤ π/10)
      dt ≤ (π/10)·M/c    when c > 0                  (c·dt/M ≤ π/10)
  RK4 at ω_n·dt = π/10 loses ≈ (ω_n·dt)⁶/72 ≈ 1e-5 of the energy per
  step. The summary's peak force / penetration are taken on the engine
  step grid (plus the exact entry point); for an undamped stop the
  sampling can under-read a peak by at most 1 − cos(π·dt/T_n), stated in
  `stop_basis`. A friction reversal inside the stop is resolved to the
  step (the body is held, v = 0, if static friction can hold it there).
- Kinematic (ghost) drives: the prescribed q may enter the stop; the stop
  force is then part of the REQUIRED drive. Nothing is integrated there,
  so no step criterion applies; energies are trapezoid sums on the step.

@consumers mech.custom.motion_runs (drawer), motors M1 (mxc-8), motors/gears clock rotor (mxc-7)
"""
import math

ENGINE_VERSION = 'mech.motion_engine 1'

#: dma-7 / F9: the fixed label every report and result of a ghost run
#: (a position / velocity drive = an ideal actuator, R-8) carries. It is
#: not a knob and cannot be turned off. Re-exported by
#: mech.objects.motion._shared beside DRIVE_SOURCES.
GHOST_LABEL = 'Ghost actuation: ideal drive, not a real motor or firmware'

#: Velocity below which the body is treated as at rest for the stick test.
V_EPS = 1e-9

#: cft-6 admission criterion for a compliant stop under a force drive:
#: at least this many engine steps per undamped natural period
#: T_n = 2π√(M/k) (dt ≤ T_n/20, i.e. ω_n·dt ≤ π/10) ...
STOP_STEPS_PER_PERIOD_MIN = 20
#: ... and the stop damper's c·dt/M at most this (π/10, the same bound on
#: the damper's rate as on the spring's).
STOP_DAMPING_STEP_MAX = math.pi / 10
STOP_CRITERION = ('dt <= T_n/20 with T_n = 2*pi*sqrt(M/k), and c*dt/M <= pi/10 when the stop '
                  'damping c > 0 (force drives; RK4 through the contact)')


class StopModelError(ValueError):
    """A compliant-stop spec that is incomplete, or a step too coarse for it."""


_STOP_UNITS = {'linear': ('N/m', 'N·s/m'), 'rotary': ('N·m/rad', 'N·m·s/rad')}


def _stops(model, lo, hi):
    """The validated compliant stops {'max': spec | None, 'min': spec | None}.
    No `stops` (or a side left out) = the hard stop; a side that is given
    must be complete — no default stiffness or damping exists."""
    out = {'max': None, 'min': None}
    raw = model.get('stops')
    if not raw:
        return out
    if not isinstance(raw, dict):
        raise StopModelError('model.stops must be a dict {max: spec, min: spec}')
    ku, cu = _STOP_UNITS['rotary' if model.get('coord', 'linear') == 'rotary' else 'linear']
    for side, lim in (('max', hi), ('min', lo)):
        spec = raw.get(side)
        if spec is None:
            continue
        if not isinstance(spec, dict):
            raise StopModelError(f'stops.{side} must be a dict {{stiffness, damping, stiffness_basis, damping_basis}}')
        if lim is None:
            raise StopModelError(f'compliant stop {side!r} given, but the joint has no {side} limit to put it at')
        vals = {}
        for key, units in (('stiffness', ku), ('damping', cu)):
            v = spec.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise StopModelError(f'stops.{side}.{key} must be an explicit finite number ({units}); '
                                     f'there is no default')
            vals[key] = float(v)
        if vals['stiffness'] <= 0:
            raise StopModelError(f'stops.{side}.stiffness must be > 0 ({ku}); leave the side out for a hard stop')
        if vals['damping'] < 0:
            raise StopModelError(f'stops.{side}.damping must be >= 0 ({cu})')
        for key in ('stiffness_basis', 'damping_basis'):
            b = spec.get(key)
            if not isinstance(b, str) or not b.strip():
                raise StopModelError(f'stops.{side}.{key} must state the basis')
            vals[key] = b
        vals['units'] = {'stiffness': ku, 'damping': cu}
        out[side] = vals
    return out


def stop_step_limit(inertia, spec):
    """The largest engine step a compliant stop admits under a force drive:
    {dt_max, T_n, dt_stiffness, dt_damping}, with T_n = 2π√(M/k),
    dt_stiffness = T_n/20, dt_damping = (π/10)·M/c (inf when c = 0)."""
    M, k, c = float(inertia), float(spec['stiffness']), float(spec['damping'])
    T_n = 2.0 * math.pi * math.sqrt(M / k)
    dt_k = T_n / STOP_STEPS_PER_PERIOD_MIN
    dt_c = STOP_DAMPING_STEP_MAX * M / c if c > 0 else math.inf
    return {'dt_max': min(dt_k, dt_c), 'T_n': T_n, 'dt_stiffness': dt_k, 'dt_damping': dt_c}


class _StopTrack:
    """Peak force, penetration, contact time and energies of compliant stops."""

    def __init__(self):
        self.peak, self.peak_t, self.max_pen = 0.0, None, 0.0
        self.duration, self.count, self.t_in, self.first_entry = 0.0, 0, None, None
        self.absorbed, self.damper = 0.0, 0.0
        self.prev = None          # (t, penetration)
        self.prev_pw = None       # (t, absorbed power, damper power) — kinematic trapezoid

    def point(self, t, pen, force):
        if force > self.peak:
            self.peak, self.peak_t = force, t
        self.max_pen = max(self.max_pen, pen)
        if self.prev is None:
            if pen > 0:
                self._enter(t)
        else:
            tp, pp = self.prev
            if pp <= 0 < pen:
                self._enter(tp + (t - tp) * (-pp) / (pen - pp))
            elif pp > 0 >= pen and self.t_in is not None:
                self.duration += tp + (t - tp) * pp / (pp - pen) - self.t_in
                self.t_in = None
        self.prev = (t, pen)

    def _enter(self, t):
        self.t_in = t
        self.count += 1
        if self.first_entry is None:
            self.first_entry = t

    def power(self, t, p_abs, p_damp):
        if self.prev_pw is not None:
            tp, pa, pd = self.prev_pw
            self.absorbed += 0.5 * (pa + p_abs) * (t - tp)
            self.damper += 0.5 * (pd + p_damp) * (t - tp)
        self.prev_pw = (t, p_abs, p_damp)

    def finish(self, t_end):
        in_contact = self.t_in is not None
        if in_contact:
            self.duration += t_end - self.t_in
        return in_contact

# ---------------------------------------------------------------------------
# Formula evaluator — FreeCAD Motion Formula syntax, no eval.
# ---------------------------------------------------------------------------
_FUNCS = {
    'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
    'sqrt': math.sqrt, 'abs': abs, 'exp': math.exp,
}
_REFUSED = ('min', 'max', 'clamp', 'if')


class FormulaError(ValueError):
    """A formula FreeCAD's Motion object (and therefore this engine) refuses."""


def _tokenize(text):
    out, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch.isdigit() or ch == '.':
            j = i
            while j < n and (text[j].isdigit() or text[j] in '.eE'
                             or (text[j] in '+-' and text[j - 1] in 'eE')):
                j += 1
            out.append(('num', float(text[i:j])))
            i = j
        elif ch.isalpha() or ch == '_':
            j = i
            while j < n and (text[j].isalnum() or text[j] == '_'):
                j += 1
            out.append(('id', text[i:j]))
            i = j
        elif ch in '+-*/^(),':
            out.append((ch, ch))
            i += 1
        else:
            raise FormulaError(f'unexpected character {ch!r} in formula {text!r}')
    return out


class _Parser:
    def __init__(self, text):
        self.text = text
        self.toks = _tokenize(text)
        self.pos = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else (None, None)

    def take(self, kind=None):
        tok = self.peek()
        if kind is not None and tok[0] != kind:
            raise FormulaError(f'expected {kind!r} in formula {self.text!r}')
        self.pos += 1
        return tok

    def parse(self):
        fn = self.expr()
        if self.peek()[0] is not None:
            raise FormulaError(f'trailing input in formula {self.text!r}')
        return fn

    def expr(self):
        fn = self.term()
        while self.peek()[0] in ('+', '-'):
            op = self.take()[0]
            rhs = self.term()
            lhs = fn
            fn = ((lambda t, a=lhs, b=rhs: a(t) + b(t)) if op == '+'
                  else (lambda t, a=lhs, b=rhs: a(t) - b(t)))
        return fn

    def term(self):
        fn = self.power()
        while self.peek()[0] in ('*', '/'):
            op = self.take()[0]
            rhs = self.power()
            lhs = fn
            fn = ((lambda t, a=lhs, b=rhs: a(t) * b(t)) if op == '*'
                  else (lambda t, a=lhs, b=rhs: a(t) / b(t)))
        return fn

    def power(self):
        base = self.unary()
        if self.peek()[0] == '^':
            self.take()
            exp = self.power()          # right-associative
            return lambda t, a=base, b=exp: a(t) ** b(t)
        return base

    def unary(self):
        if self.peek()[0] == '-':
            self.take()
            inner = self.unary()
            return lambda t, a=inner: -a(t)
        if self.peek()[0] == '+':
            self.take()
            return self.unary()
        return self.atom()

    def atom(self):
        kind, val = self.peek()
        if kind == 'num':
            self.take()
            return lambda t, v=val: v
        if kind == '(':
            self.take()
            inner = self.expr()
            self.take(')')
            return inner
        if kind == 'id':
            self.take()
            if val == 'time':
                return lambda t: t
            if val == 'pi':
                return lambda t: math.pi
            if val in _REFUSED:
                raise FormulaError(
                    f'{val}() is not in FreeCAD\'s Motion formula language '
                    f'(FreeCAD gives 0 frames, no error) — express the stop as '
                    f'a joint limit, not a formula clamp: {self.text!r}')
            if val in _FUNCS:
                self.take('(')
                arg = self.expr()
                self.take(')')
                return lambda t, f=_FUNCS[val], a=arg: f(a(t))
            raise FormulaError(f'unknown identifier {val!r} in formula {self.text!r}')
        raise FormulaError(f'unexpected token {val!r} in formula {self.text!r}')


def parse_formula(text):
    """Compile a FreeCAD Motion formula of `time` into a callable f(t).
    Raises FormulaError for anything FreeCAD would refuse."""
    text = (text or '').strip()
    if not text:
        raise FormulaError('empty formula')
    return _Parser(text).parse()


# ---------------------------------------------------------------------------
# Model helpers
# ---------------------------------------------------------------------------
def _scale(model):
    """Internal SI unit per reported unit: 1e-3 (mm → m) or 1 (rad)."""
    return 1e-3 if model.get('coord', 'linear') == 'linear' else 1.0


def _const_or_fn(model, key, q_units, default=0.0):
    fn = model.get(key + '_fn')
    if callable(fn):
        return float(fn(q_units))
    return float(model.get(key, default) or 0.0)


def _coulomb(model, q_units):
    """(F_static_max, F_kinetic, normal) at position q (reported units).
    friction = {mu_s, mu_k, normal | torque | normal_fn} or {static, kinetic}."""
    fr = model.get('friction') or {}
    if 'static' in fr or 'kinetic' in fr:
        fs = float(fr.get('static', fr.get('kinetic', 0.0)) or 0.0)
        fk = float(fr.get('kinetic', fs) or 0.0)
        return fs, fk, float(fr.get('normal', 0.0) or 0.0)
    normal_fn = fr.get('normal_fn')
    if callable(normal_fn):
        normal = float(normal_fn(q_units))
    else:
        normal = float(fr.get('normal', fr.get('torque', 0.0)) or 0.0)
    mu_k = float(fr.get('mu_k', 0.0) or 0.0)
    mu_s = float(fr.get('mu_s', mu_k) or 0.0)
    return mu_s * normal, mu_k * normal, normal


def _detent(model, q_si, scale):
    """Restoring force of a detent at `position` (default: the lower limit)
    that holds with `force` and decays linearly to zero over `width`
    (reported units). Positive = opposes leaving the detent."""
    d = model.get('detent')
    if not d:
        return 0.0
    force = float(d.get('force', 0.0) or 0.0)
    width = float(d.get('width', 0.0) or 0.0) * scale
    lo, _ = _limits(model, scale)
    pos = d.get('position')
    pos = (float(pos) * scale) if pos is not None else (lo if lo is not None else 0.0)
    if width <= 0 or force <= 0:
        return 0.0
    dq = q_si - pos
    if 0.0 <= dq < width:
        return force * (1.0 - dq / width)
    return 0.0


def _table_force_fn(model, scale):
    """mpe-8: a position-dependent drive force from a lookup table (materialsScience.engines.lookup_tables).
    model.force_table = {q: [...] (reported units, increasing), value: [...], per: 'none' | 'current_squared',
    current: 'I(time)' formula (A) when per = current_squared}. F(q, t) = value(q) [x I(t)^2], linear interpolation,
    positive along +q. The table must cover the motion: limits are required and must lie inside its range (no
    extrapolation of a field solve). Returns None without a table, else f(q_si, t) -> N."""
    tab = model.get('force_table')
    if not tab:
        return None
    if model.get('coord', 'linear') != 'linear':
        raise ValueError('force_table is a linear force table (N), not rotary torque')
    qs = [float(x) for x in tab.get('q') or []]
    vals = [float(x) for x in tab.get('value') or []]
    if not all(math.isfinite(x) for x in qs + vals):
        raise ValueError('force_table coordinates and forces must be finite')
    if len(qs) < 2 or len(qs) != len(vals) or any(b <= a for a, b in zip(qs[:-1], qs[1:])):
        raise ValueError('force_table needs q (increasing) and value of the same length >= 2')
    lim = model.get('limits') or (None, None)
    if lim[0] is None or lim[1] is None or float(lim[0]) < qs[0] or float(lim[1]) > qs[-1]:
        raise ValueError('force_table covers q in [%g, %g]: set limits inside it (no extrapolation)'
                         % (qs[0], qs[-1]))
    if not all(math.isfinite(float(x)) for x in lim) or float(lim[0]) >= float(lim[1]):
        raise ValueError('force_table limits must be finite and increasing')
    per = tab.get('per', 'none')
    if per not in ('none', 'current_squared'):
        raise ValueError("force_table.per must be 'none' or 'current_squared'")
    cur = parse_formula(str(tab.get('current', ''))) if per == 'current_squared' else None
    if per == 'current_squared' and not tab.get('current'):
        raise ValueError('force_table.per = current_squared needs a current formula (A, of time)')

    def force(q_si, t):
        q = q_si / scale
        if not math.isfinite(q) or not qs[0] <= q <= qs[-1]:
            raise ValueError('force_table position outside solved range; extrapolation refused')
        i = 0
        while i < len(qs) - 2 and q > qs[i + 1]:
            i += 1
        w = (q - qs[i]) / (qs[i + 1] - qs[i])
        v = vals[i] + w * (vals[i + 1] - vals[i])
        value = v * float(cur(t)) ** 2 if cur is not None else v
        if not math.isfinite(value):
            raise ValueError('force_table evaluated nonfinite force/current')
        return value
    return force


def _limits(model, scale):
    lim = model.get('limits') or (None, None)
    lo = None if lim[0] is None else float(lim[0]) * scale
    hi = None if lim[1] is None else float(lim[1]) * scale
    return lo, hi


def _drive_fn(drive, scale):
    """Normalise a drive spec to (kind, f(t) in SI units of its kind)."""
    kind = (drive or {}).get('kind', 'force')
    if kind not in ('position', 'velocity', 'force'):
        raise ValueError(f'unknown drive kind {kind!r}')
    formula = (drive or {}).get('formula', '')
    if kind == 'force':
        if formula:
            g = parse_formula(formula)
            return kind, g
        val = float((drive or {}).get('value', 0.0) or 0.0)
        return kind, (lambda t, v=val: v)
    g = parse_formula(formula)
    units = (drive or {}).get('units', '')
    # FreeCAD's Angular motion formula is in degrees; rotary callers may
    # say units='rad'. Linear formulas are mm (FreeCAD) unless units='m'.
    if units == 'deg' or (scale == 1.0 and units != 'rad'):
        k = math.pi / 180.0
    elif units == 'm':
        k = 1.0
    else:
        k = scale
    return kind, (lambda t, f=g, kk=k: f(t) * kk)


# ---------------------------------------------------------------------------
# The integrator
# ---------------------------------------------------------------------------
def integrate(model, drive, t_end, dt, record_dt=None):
    """Integrate the 1-DOF model under `drive` from t = 0 to t_end.

    model (dict):
      coord          'linear' | 'rotary'
      inertia        kg | kg·m²
      limits         (min, max) in mm | rad; None = unbounded
      friction       {mu_s, mu_k, normal (N) | torque (N·m) | normal_fn(q)}
                     or {static, kinetic} (levels given directly)
      viscous_c      N·s/m | N·m·s/rad
      detent         {force, width[, position]} optional
      load           constant opposing force / torque (N | N·m)
      gravity_component  signed constant subtracted from the drive (N | N·m)
      side_force / side_force_fn(q)    reported (N)
      tip_moment_fn(q)                 reported (N·m)
      q0, v0         initial state (reported units)
      stops          optional {max, min: {stiffness, damping, stiffness_basis,
                     damping_basis}} — a compliant stop at that limit (cft-6,
                     see the module docstring); absent = hard stop
    drive (dict):
      {kind: 'force', value: F} | {kind: 'force', formula: 'F(time)'}
      {kind: 'position', formula: 'q(time)'}   mm (deg for rotary; units='rad')
      {kind: 'velocity', formula: 'v(time)'}   mm/s (deg/s for rotary)
    Returns {'steps': [per-step dicts in the MechMotionSimState field names],
             'coord', 'units', 'summary', 'engine_version', 'dt'}.
    """
    coord = model.get('coord', 'linear')
    scale = _scale(model)
    M = float(model.get('inertia', 0.0) or 0.0)
    if M <= 0:
        raise ValueError('model.inertia must be > 0')
    c = float(model.get('viscous_c', 0.0) or 0.0)
    load = float(model.get('load', 0.0) or 0.0)
    grav = float(model.get('gravity_component', 0.0) or 0.0)
    lo, hi = _limits(model, scale)
    kind, f = _drive_fn(drive, scale)
    _tab = _table_force_fn(model, scale)                 # mpe-8: lookup-table force F(q, t), None if absent
    if _tab is not None and kind != 'force':
        raise ValueError('force_table needs a force drive (it is a force)')

    def tab_f(qq, tt):
        return _tab(qq, tt) if _tab is not None else 0.0
    record_dt = record_dt or dt
    n_steps = int(round(t_end / dt))
    rec_every = max(1, int(round(record_dt / dt)))

    # cft-6: compliant stops. With none given, soft is False and none of
    # the compliant branches below is entered (the hard-stop engine).
    stops = _stops(model, lo, hi)
    soft_hi = stops['max'] is not None
    soft_lo = stops['min'] is not None
    soft = soft_hi or soft_lo
    stop_limits = {}
    if soft:
        for side in ('max', 'min'):
            if stops[side] is None:
                continue
            lim_s = stop_step_limit(M, stops[side])
            stop_limits[side] = lim_s
            if kind == 'force' and dt > lim_s['dt_max'] * (1 + 1e-12):
                sp = stops[side]
                raise StopModelError(
                    f"compliant stop {side!r} refused: engine step dt = {dt:.6g} s is too coarse. "
                    f"Criterion {STOP_CRITERION}: T_n = 2π√(M/k) = 2π√({M:.6g}/{sp['stiffness']:.6g}) = "
                    f"{lim_s['T_n']:.6g} s → T_n/20 = {lim_s['dt_stiffness']:.6g} s"
                    + (f"; (π/10)·M/c = {lim_s['dt_damping']:.6g} s" if sp['damping'] > 0 else '')
                    + f". Suggested step: dt <= {lim_s['dt_max']:.6g} s")
        trk = _StopTrack()

    q = float(model.get('q0', 0.0) or 0.0) * scale
    v = float(model.get('v0', 0.0) or 0.0)
    if lo is not None and q < lo:
        q = lo
    if hi is not None and q > hi:
        q = hi

    steps = []
    at_limit_first_t = None
    stuck_now = False

    def clamp(qq, vv):
        hit = False
        if hi is not None and not soft_hi and qq >= hi:
            if qq > hi or vv > 0:
                hit = qq > hi or vv > 0
            qq, vv = hi, (0.0 if vv > 0 else vv)
        if lo is not None and not soft_lo and qq <= lo:
            if qq < lo or vv < 0:
                hit = True
            qq, vv = lo, (0.0 if vv < 0 else vv)
        return qq, vv, hit

    def pen_of(qq):
        """Signed penetration (SI) into the nearer compliant stop; > 0 = in."""
        p = -math.inf
        if soft_hi:
            p = max(p, qq - hi)
        if soft_lo:
            p = max(p, lo - qq)
        return p

    def stop_force(qq, vv):
        """(signed force on the body, |F| ≥ 0, absorbed power F·ẋ, damper power c·ẋ²)."""
        if soft_hi and qq >= hi:        # at x = 0 moving in: the damper's c·ẋ alone
            x, xd, sp, sgn = qq - hi, vv, stops['max'], -1.0
        elif soft_lo and qq <= lo:
            x, xd, sp, sgn = lo - qq, -vv, stops['min'], 1.0
        else:
            return 0.0, 0.0, 0.0, 0.0
        F = sp['stiffness'] * x + sp['damping'] * xd
        if F <= 0.0:            # the stop never pulls
            return 0.0, 0.0, 0.0, 0.0
        return sgn * F, F, F * xd, sp['damping'] * xd * xd

    def deriv(tt, qq, vv):
        """The full equation of motion in contact (RK4 stages)."""
        Fs_, Fk_, _ = _coulomb(model, qq / scale)
        Fsb, _, p_abs, p_damp = stop_force(qq, vv)
        F_other = float(f(tt)) + tab_f(qq, tt) - load - grav - c * vv - _detent(model, qq, scale) + Fsb
        if abs(vv) < V_EPS:
            fr = -F_other if abs(F_other) <= Fs_ else -math.copysign(Fk_, F_other)
        else:
            fr = -math.copysign(Fk_, vv)
        return vv, (F_other + fr) / M, p_abs, p_damp

    def rk4_raw(t0, q0, v0, hh):
        """One classical RK4 step; returns (q1, v1, absorbed energy, damper energy)."""
        k1 = deriv(t0, q0, v0)
        k2 = deriv(t0 + hh / 2, q0 + hh / 2 * k1[0], v0 + hh / 2 * k1[1])
        k3 = deriv(t0 + hh / 2, q0 + hh / 2 * k2[0], v0 + hh / 2 * k2[1])
        k4 = deriv(t0 + hh, q0 + hh * k3[0], v0 + hh * k3[1])

        def comb(j):
            return (k1[j] + 2 * k2[j] + 2 * k3[j] + k4[j]) * hh / 6.0
        return q0 + comb(0), v0 + comb(1), comb(2), comb(3)

    def rk4(t0, q0, v0, hh):
        """RK4 from inside the stop. A step at whose end the stop has let go
        (k·x + c·ẋ ≤ 0 — at x = 0 for an undamped stop, before it for a
        damped one) is split at that release (regula falsi, Illinois, on
        k·x + c·ẋ) and finished in free flight, so the kink of the clamped
        force is never straddled by an RK4 step."""
        q1, v1, e_abs, e_damp = rk4_raw(t0, q0, v0, hh)
        if soft_hi and q0 > hi:
            sp, lim, into = stops['max'], hi, 1.0
        elif soft_lo and q0 < lo:
            sp, lim, into = stops['min'], lo, -1.0
        else:
            sp = None

        def engage(qq, vv):
            return sp['stiffness'] * into * (qq - lim) + sp['damping'] * into * vv
        if sp is not None and engage(q0, v0) > 0 and engage(q1, v1) <= 0:
            sa, fa, sb, fb = 0.0, engage(q0, v0), hh, engage(q1, v1)
            side = 0
            for _ in range(40):
                se = (sa * fb - sb * fa) / (fb - fa)
                qe, ve, ea, ed = rk4_raw(t0, q0, v0, se)
                fe = engage(qe, ve)
                if abs(fe) <= 1e-12 * max(abs(fa), 1e-300) or sb - sa <= 1e-15 * hh:
                    break
                if fe > 0:
                    sa, fa = se, fe
                    if side == 1:
                        fb /= 2
                    side = 1
                else:
                    sb, fb = se, fe
                    if side == -1:
                        fa /= 2
                    side = -1
            rest = hh - se
            Fs_, Fk_, _ = _coulomb(model, qe / scale)
            F_o = float(f(t0 + se)) + tab_f(qe, t0 + se) - load - grav - c * ve - _detent(model, qe, scale)
            if abs(ve) < V_EPS:
                fr = -F_o if abs(F_o) <= Fs_ else -math.copysign(Fk_, F_o)
            else:
                fr = -math.copysign(Fk_, ve)
            ae = (F_o + fr) / M
            v_new = ve + ae * rest
            if ve != 0.0 and (v_new == 0.0 or (v_new > 0) != (ve > 0)):
                t_stop = -ve / ae if ae != 0 else 0.0
                q1, v1 = qe + ve * t_stop + 0.5 * ae * t_stop * t_stop, 0.0
            else:
                q1, v1 = qe + ve * rest + 0.5 * ae * rest * rest, v_new
            trk.point(t0 + se, pen_of(qe), 0.0)
            e_abs, e_damp = ea, ed
        trk.absorbed += e_abs
        trk.damper += e_damp
        if v0 != 0.0 and v1 != 0.0 and (v1 > 0) != (v0 > 0) and pen_of(q1) > 0:
            # friction reversal inside the stop: held if static friction can
            Fs1, _, _ = _coulomb(model, q1 / scale)
            F_rest = (float(f(t0 + hh)) + tab_f(q1, t0 + hh) - load - grav - _detent(model, q1, scale)
                      + stop_force(q1, 0.0)[0])
            if Fs1 > 0 and abs(F_rest) <= Fs1:
                v1 = 0.0
        return q1, v1

    def soft_step(t0, q0, v0, a0, hh):
        """One engine step with compliant stops: RK4 in contact; free flight
        (the hard-stop engine's own step) outside, split at the entry."""
        if pen_of(q0) > 0:
            q1, v1 = rk4(t0, q0, v0, hh)
        else:
            v_new = v0 + a0 * hh
            if v0 != 0.0 and (v_new == 0.0 or (v_new > 0) != (v0 > 0)):
                t_stop = -v0 / a0 if a0 != 0 else 0.0
                q1, v1 = q0 + v0 * t_stop + 0.5 * a0 * t_stop * t_stop, 0.0
            else:
                q1, v1 = q0 + v0 * hh + 0.5 * a0 * hh * hh, v_new
            if pen_of(q1) > 0:
                # entry inside this step: the free parabola meets the limit at s
                if soft_hi and q1 > hi:
                    d, u, b, lim, sp = hi - q0, v0, a0, hi, stops['max']
                else:
                    d, u, b, lim, sp = q0 - lo, -v0, -a0, lo, stops['min']
                disc = max(u * u + 2.0 * b * d, 0.0)
                den = u + math.sqrt(disc)
                s = (2.0 * d / den) if den > 0 else 0.0
                s = min(max(s, 0.0), hh)
                v_s = v0 + a0 * s
                # at x = 0 the stop force is the damper's alone, c·ẋ
                trk.point(t0 + s, 0.0, max(0.0, sp['damping'] * (u + b * s)))
                q1, v1 = rk4(t0 + s, lim, v_s, hh - s)
        trk.point(t0 + hh, pen_of(q1), stop_force(q1, v1)[1])
        return q1, v1

    def record(i, t, q, v, a, F_drive, F_fric, normal, hit):
        q_units = q / scale
        steps.append({
            'step': len(steps), 't_s': t, 'q': q_units, 'q_dot': v / scale,
            'q_ddot': a / scale, 'drive': F_drive, 'friction': F_fric,
            'normal': normal,
            'side_force': _const_or_fn(model, 'side_force', q_units),
            'tip_moment_nm': _const_or_fn(model, 'tip_moment', q_units),
            'power_w': F_drive * v, 'at_limit': bool(hit),
        })

    h = dt
    for i in range(n_steps + 1):
        t = i * dt
        q_units = q / scale
        Fs, Fk, normal = _coulomb(model, q_units)
        F_det = _detent(model, q, scale)
        hit = False

        if kind == 'force':
            F_drive = float(f(t)) + tab_f(q, t)
            F_ext = F_drive - load - grav - c * v - F_det
            if soft:
                F_sb, F_sm, _, _ = stop_force(q, v)
                F_ext += F_sb
                if i == 0:
                    trk.point(t, pen_of(q), F_sm)
            if abs(v) < V_EPS:
                v_keep = v
                v = 0.0
                if abs(F_ext) <= Fs:
                    F_fric, a = -F_ext, 0.0
                    stuck_now = True
                else:
                    F_fric = -math.copysign(Fk, F_ext)
                    a = (F_ext + F_fric) / M
                    stuck_now = False
                    if soft and pen_of(q) > 0:
                        # in a compliant stop and not held: the spring keeps
                        # it moving, so the tiny velocity is not zeroed
                        # (zeroing it each step would stall the settling)
                        v = v_keep
            else:
                F_fric = -math.copysign(Fk, v)
                a = (F_ext + F_fric) / M
                stuck_now = False
            # Hard stop: a body resting on a limit cannot accelerate into it.
            if hi is not None and not soft_hi and q >= hi and a > 0 and v <= 0:
                a, F_fric, hit = 0.0, -F_ext, True
            if lo is not None and not soft_lo and q <= lo and a < 0 and v >= 0:
                a, F_fric, hit = 0.0, -F_ext, True
            if soft and pen_of(q) > 0:
                hit = True          # in a compliant stop
            if i % rec_every == 0:
                record(i, t, q, v, a, F_drive, F_fric, normal, hit)
                if soft:
                    steps[-1]['stop_force'] = F_sm
            if i == n_steps:
                break
            if soft:
                q, v = soft_step(t, q, v, a, h)
                q, v, _hit2 = clamp(q, v)       # the hard side, if any
                if _hit2 and at_limit_first_t is None:
                    at_limit_first_t = t + h
                continue
            # velocity-Verlet step with an exact stop at a friction zero crossing
            v_new = v + a * h
            if v != 0.0 and (v_new == 0.0 or (v_new > 0) != (v > 0)):
                t_stop = -v / a if a != 0 else 0.0
                q = q + v * t_stop + 0.5 * a * t_stop * t_stop
                v = 0.0
            else:
                q = q + v * h + 0.5 * a * h * h
                v = v_new
            q, v, _hit2 = clamp(q, v)
            if _hit2 and at_limit_first_t is None:
                at_limit_first_t = t + h
        else:
            # Kinematic drive: q(t) (or ∫v dt) is prescribed; the engine
            # reports the force REQUIRED to follow it (inverse dynamics).
            if kind == 'position':
                def qp(tt):
                    qq = float(f(max(tt, 0.0)))
                    qq2, _, _ = clamp(qq, 0.0)
                    return qq2
                q_prev = qp(t - h) if t - h >= 0 else qp(0.0)
                q_here = qp(t)
                q_next = qp(t + h)
                v = (q_next - q_prev) / (2 * h)
                a = (q_next - 2 * q_here + q_prev) / (h * h)
                if soft:
                    hit = ((hi is not None and not soft_hi and float(f(t)) >= hi)
                           or (lo is not None and not soft_lo and float(f(t)) <= lo))
                else:
                    hit = (hi is not None and float(f(t)) >= hi) or (lo is not None and float(f(t)) <= lo)
                q = q_here
            else:   # velocity
                v_here = float(f(t))
                a = (float(f(t + h)) - (float(f(t - h)) if t - h >= 0 else v_here)) / (2 * h if t - h >= 0 else h)
                q_next = q + v_here * h
                q_next, v_c, hit = clamp(q_next, v_here)
                v = v_c if hit else v_here
            F_det_k = F_det
            if soft:
                # the prescribed q may sit in a compliant stop: its push is
                # part of the force the ideal drive must supply
                F_sb, F_sm, p_abs, p_damp = stop_force(q, v)
                F_det_k = F_det - F_sb
                hit = hit or pen_of(q) > 0
                trk.point(t, pen_of(q), F_sm)
                trk.power(t, p_abs, p_damp)
            if abs(v) < V_EPS:
                F_fric = 0.0
                F_drive = load + grav + F_det_k + M * a
                if abs(F_drive) <= Fs:
                    F_fric, F_drive = -F_drive, 0.0
                else:
                    F_drive = F_drive + math.copysign(Fk, F_drive)
                    F_fric = -math.copysign(Fk, F_drive)
            else:
                F_fric = -math.copysign(Fk, v)
                F_drive = M * a - F_fric + c * v + F_det_k + load + grav
            if hit and at_limit_first_t is None:
                at_limit_first_t = t
            if i % rec_every == 0:
                record(i, t, q, v, a, F_drive, F_fric, normal, hit)
                if soft:
                    steps[-1]['stop_force'] = F_sm
            if i == n_steps:
                break
            if kind == 'velocity':
                q = q_next

    qs = [s['q'] for s in steps]
    units = ({'q': 'mm', 'q_dot': 'mm/s', 'q_ddot': 'mm/s2', 'drive': 'N',
              'friction': 'N', 'normal': 'N', 'side_force': 'N',
              'tip_moment_nm': 'N·m', 'power_w': 'W'} if coord == 'linear' else
             {'q': 'rad', 'q_dot': 'rad/s', 'q_ddot': 'rad/s2', 'drive': 'N·m',
              'friction': 'N·m', 'normal': 'N·m', 'side_force': 'N',
              'tip_moment_nm': 'N·m', 'power_w': 'W'})
    summary = {
        'q_max': max(qs) if qs else None,
        'q_min': min(qs) if qs else None,
        'q_end': qs[-1] if qs else None,
        'peak_drive': max((abs(s['drive']) for s in steps), default=0.0),
        'peak_speed': max((abs(s['q_dot']) for s in steps), default=0.0),
        'at_limit_first_t_s': at_limit_first_t,
        'stuck_at_end': bool(stuck_now) if kind == 'force' else None,
        'n_recorded': len(steps),
    }
    # dma-7: the demand a drive made, beside the peak (RMS, power).
    st = drive_stats(steps)
    summary.update({
        'peak_drive_t_s': st['peak_t'], 'mean_drive': st['mean'],
        'rms_drive': st['rms'], 'peak_power_w': st['peak_power'],
        'peak_power_t_s': st['peak_power_t'], 'rms_power_w': st['rms_power'],
        'peak_drive_after_start': st['peak_after_start'],
        'rms_drive_after_start': st['rms_after_start'],
        'peak_power_after_start_w': st['peak_power_after_start'],
        'rms_power_after_start_w': st['rms_power_after_start'],
        'drive_stats_basis': st['basis'],
    })
    if soft:
        _stop_summary(summary, units, coord, scale, stops, stop_limits, trk, kind, dt, n_steps * dt)
        if trk.first_entry is not None and (at_limit_first_t is None or trk.first_entry < at_limit_first_t):
            summary['at_limit_first_t_s'] = trk.first_entry
    out = {'steps': steps, 'coord': coord, 'units': units, 'summary': summary,
           'engine_version': ENGINE_VERSION, 'dt': dt, 'record_dt': record_dt,
           'drive_kind': kind}
    if kind in ('position', 'velocity'):
        # A kinematic drive IS the ghost actuator (R-8); the label travels
        # on the result and cannot be turned off.
        out['ghost_label'] = GHOST_LABEL
        summary['ghost_label'] = GHOST_LABEL
    return out


def _stop_summary(summary, units, coord, scale, stops, stop_limits, trk, kind, dt, t_end):
    """cft-6: the compliant-stop numbers, added ONLY when a stop is compliant."""
    in_contact = trk.finish(t_end)
    units['stop_force'] = 'N' if coord == 'linear' else 'N·m'
    sides = {}
    for side in ('max', 'min'):
        sp = stops[side]
        if sp is None:
            sides[side] = 'hard'
            continue
        lim_s = stop_limits[side]
        sides[side] = dict(sp, T_n_s=lim_s['T_n'],
                           dt_max_s=lim_s['dt_max'] if kind == 'force' else None,
                           steps_per_period=lim_s['T_n'] / dt,
                           peak_sampling_bound=1.0 - math.cos(math.pi * min(dt / lim_s['T_n'], 1.0)))
    bounds = [s['peak_sampling_bound'] for s in sides.values() if isinstance(s, dict)]
    summary.update({
        'stop_model': 'compliant',
        'stops': sides,
        'stop_peak_force': trk.peak,
        'stop_peak_force_t_s': trk.peak_t,
        'stop_max_penetration': trk.max_pen / scale,
        'stop_contact_duration_s': trk.duration,
        'stop_contact_count': trk.count,
        'stop_energy_absorbed_j': trk.absorbed,
        'stop_damper_energy_j': trk.damper,
        'stop_in_contact_at_end': in_contact,
        'stop_criterion': STOP_CRITERION if kind == 'force' else 'kinematic drive: no integration, no step criterion',
        'stop_basis': ('linear spring-damper F = max(0, k·x + c·ẋ) on the one dof; k = stop and structure lumped; '
                       'no plasticity; peak / penetration on the engine step grid plus the exact entry point, '
                       f'an undamped peak under-read by at most 1 − cos(π·dt/T_n) = {max(bounds):.3g}; '
                       'contact time from the exact entry and a linear-interpolated exit; '
                       + ('energies integrated as RK4 states' if kind == 'force'
                          else 'energies by the trapezoid rule on the engine step')
                       + '; absorbed = work taken from the body (damper + spring energy not returned '
                         'after the never-pull clamp)'),
    })


# ---------------------------------------------------------------------------
# Derived helpers every consumer needs
# ---------------------------------------------------------------------------
def time_to_reach(result, target):
    """First recorded time at which q ≥ target (reported units), else None."""
    for s in result['steps']:
        if s['q'] >= target - 1e-9:
            return s['t_s']
    return None


def peak_jerk(result):
    """Peak |d(q̈)/dt| over the RECORDED grid, in reported units/s³, every
    pair included (transitions too). jerk_profile() is the 'smooth' number."""
    return jerk_profile(result)['peak_all']


def jerk_profile(result):
    """Jerk = Δq̈/Δt on the RECORDED grid, split into what the drive's
    discontinuities cause and what the motion itself does — the 'smooth'
    check reads `peak` (the motion), the note reports the rest:
      peak           peak jerk over the SLIDING phase only: both samples
                     moving (|q̇| > 0), neither on a hard stop
      start_jerk     the first grid pair (a step force at t = 0, or the
                     impulsive start of a formula such as '100*time')
      breakaway_jerk largest jerk across a rest → moving pair (static
                     friction letting go: q̈ jumps from 0 to (F − μ_k N)/M)
      stop_jerk      largest jerk into a hard stop / a stop by friction
      peak_all       the old definition, every pair
    A step force is the INPUT's discontinuity, not drawer motion quality,
    so it is excluded from `peak` by construction and still stated."""
    st = result['steps']
    out = {'peak': 0.0, 'peak_t': None, 'start_jerk': 0.0, 'breakaway_jerk': 0.0,
           'stop_jerk': 0.0, 'peak_all': 0.0, 'sliding_pairs': 0}
    for i, (a, b) in enumerate(zip(st, st[1:])):
        dtt = b['t_s'] - a['t_s']
        if dtt <= 0:
            continue
        j = abs(b['q_ddot'] - a['q_ddot']) / dtt
        out['peak_all'] = max(out['peak_all'], j)
        a_rest, b_rest = abs(a['q_dot']) < V_EPS, abs(b['q_dot']) < V_EPS
        if i == 0:
            out['start_jerk'] = j
        if a_rest and not b_rest:
            out['breakaway_jerk'] = max(out['breakaway_jerk'], j)
        if (b_rest and not a_rest) or a['at_limit'] or b['at_limit']:
            out['stop_jerk'] = max(out['stop_jerk'], j)
        if i > 0 and not a_rest and not b_rest and not a['at_limit'] and not b['at_limit']:
            out['sliding_pairs'] += 1
            if j > out['peak']:
                out['peak'], out['peak_t'] = j, b['t_s']
    return out


def required_drive(model, profile, t_end, dt, record_dt=None):
    """Inverse dynamics: the force (torque) needed to follow a position
    profile — the hand-effort number for a prescribed opening. `profile` is
    a FreeCAD-syntax position formula or a position/velocity drive dict.
    Returns {peak, peak_t, peak_after_start, mean, samples [(t, F)], result}.
    `peak_after_start` skips the first two samples, where a formula that
    starts with a velocity step (e.g. '100*time') has its impulsive start."""
    drive = profile if isinstance(profile, dict) else {'kind': 'position', 'formula': profile}
    res = integrate(model, drive, t_end, dt, record_dt)
    samples = [(s['t_s'], s['drive']) for s in res['steps']]
    peak_i = max(range(len(samples)), key=lambda i: abs(samples[i][1])) if samples else None
    later = samples[2:] if len(samples) > 2 else samples
    return {
        'peak': abs(samples[peak_i][1]) if samples else 0.0,
        'peak_t': samples[peak_i][0] if samples else None,
        'peak_after_start': max((abs(v) for _, v in later), default=0.0),
        'mean': (sum(abs(v) for _, v in samples) / len(samples)) if samples else 0.0,
        'samples': samples, 'result': res,
    }


#: Samples skipped by the *_after_start values: the same two as
#: required_drive's peak_after_start (the impulsive start of a formula
#: whose velocity at t = 0 is not zero, e.g. '100*time' or 'A*sin(w*time)').
START_SKIP = 2


def _trapz_mean(ts, vals):
    """Time-weighted (trapezoid) mean of vals over [ts[0], ts[-1]];
    the plain mean when the window has no length."""
    if not vals:
        return 0.0
    if len(vals) == 1 or ts[-1] <= ts[0]:
        return sum(vals) / len(vals)
    acc = 0.0
    for i in range(1, len(vals)):
        acc += 0.5 * (vals[i] + vals[i - 1]) * (ts[i] - ts[i - 1])
    return acc / (ts[-1] - ts[0])


def drive_stats(steps, skip=START_SKIP):
    """Demand statistics of a drive over the RECORDED steps (dma-7):
      peak, peak_t        max |F| (N | N·m) and when
      mean                plain sample mean of |F| (required_drive's 'mean')
      rms                 sqrt(time-weighted mean of F²) — trapezoid rule
                          over the recorded grid
      peak_power, peak_power_t   max |P|, P = F·q̇ (W), and when
      rms_power           sqrt(time-weighted mean of P²)
      *_after_start       the same over steps[skip:] (default 2, as
                          peak_after_start): a formula that starts with a
                          velocity step has an impulsive first sample
    The trapezoid rule is exact for a constant and, over whole periods of
    a sampled sinusoid, exact to rounding; the after-start window starts
    skip·record_dt late, which (for a sinusoid starting at zero) biases its
    RMS up by about skip·record_dt/(2·T)."""
    def block(ss):
        ts = [s['t_s'] for s in ss]
        F = [s['drive'] for s in ss]
        P = [s['power_w'] for s in ss]
        if not ss:
            return {'peak': 0.0, 'peak_t': None, 'mean': 0.0, 'rms': 0.0,
                    'peak_power': 0.0, 'peak_power_t': None, 'rms_power': 0.0}
        i_f = max(range(len(F)), key=lambda i: abs(F[i]))
        i_p = max(range(len(P)), key=lambda i: abs(P[i]))
        return {'peak': abs(F[i_f]), 'peak_t': ts[i_f],
                'mean': sum(abs(v) for v in F) / len(F),
                'rms': math.sqrt(_trapz_mean(ts, [v * v for v in F])),
                'peak_power': abs(P[i_p]), 'peak_power_t': ts[i_p],
                'rms_power': math.sqrt(_trapz_mean(ts, [v * v for v in P]))}
    full = block(steps)
    later = block(steps[skip:] if len(steps) > skip else steps)
    out = dict(full)
    out.update({'peak_after_start': later['peak'], 'rms_after_start': later['rms'],
                'peak_power_after_start': later['peak_power'],
                'peak_power_after_start_t': later['peak_power_t'],
                'rms_power_after_start': later['rms_power'],
                'basis': ('recorded grid; rms = sqrt(trapezoid time-mean of F^2); power = drive * q_dot (SI); '
                          f'*_after_start skip the first {skip} samples')})
    return out


def ghost_drive(model, profile, t_end, dt, record_dt=None):
    """The ghost actuator's demand (dma-7, R-8): required_drive() — whose
    return keys are unchanged — plus RMS force / torque, peak power (and
    when) and RMS power, each also after the start, and the fixed label.
    `profile` must be a position / velocity drive: a force drive is not a
    ghost actuator and is refused."""
    drive = profile if isinstance(profile, dict) else {'kind': 'position', 'formula': profile}
    if drive.get('kind', 'force') not in ('position', 'velocity'):
        raise ValueError('ghost_drive needs a position or velocity drive; a force drive is not a ghost actuator')
    rd = required_drive(model, drive, t_end, dt, record_dt)
    st = drive_stats(rd['result']['steps'])
    rd.update({
        'rms': st['rms'], 'rms_after_start': st['rms_after_start'],
        'peak_power': st['peak_power'], 'peak_power_t': st['peak_power_t'],
        'peak_power_after_start': st['peak_power_after_start'],
        'peak_power_after_start_t': st['peak_power_after_start_t'],
        'rms_power': st['rms_power'], 'rms_power_after_start': st['rms_power_after_start'],
        'stats_basis': st['basis'], 'drive_source': 'ghost', 'ghost_label': GHOST_LABEL,
    })
    return rd


def minimum_constant_drive(model, target, t_end, dt, upper=1000.0, tol=1e-3):
    """Smallest constant drive (N | N·m) that carries q from its start to
    `target` within t_end — bisection on integrate(). Returns (F, t_reach)
    or (None, None) when even `upper` does not reach it."""
    def reaches(F):
        res = integrate(model, {'kind': 'force', 'value': F}, t_end, dt)
        return time_to_reach(res, target)
    if reaches(upper) is None:
        return None, None
    lo_f, hi_f = 0.0, upper
    while hi_f - lo_f > tol:
        mid = 0.5 * (lo_f + hi_f)
        if reaches(mid) is None:
            lo_f = mid
        else:
            hi_f = mid
    return hi_f, reaches(hi_f)


def quasi_static_pull(model, q_from=None, q_to=None, n=251):
    """The HAND-EFFORT number: the drive needed to move the body SLOWLY
    (no inertia) over [q_from, q_to] — the breakaway at the start
    (μ_s·N(q0) + detent + load + gravity) and the kinetic level μ_k·N(q)
    + c·0 + load + gravity sampled along the travel. The slowest pull is
    the hardest when the normal force grows with extension (a fixed
    runner), whereas a constant dynamic pull can coast past it on momentum —
    so this, not minimum_constant_drive, is what a hand feels.
    Returns {breakaway, peak_sliding, at_q, peak, samples [(q, F)]}."""
    scale = _scale(model)
    lo, hi = _limits(model, scale)
    q0 = float(q_from) if q_from is not None else (lo / scale if lo is not None else 0.0)
    q1 = float(q_to) if q_to is not None else (hi / scale if hi is not None else q0)
    load = float(model.get('load', 0.0) or 0.0) + float(model.get('gravity_component', 0.0) or 0.0)
    Fs0, _, _ = _coulomb(model, q0)
    breakaway = Fs0 + _detent(model, q0 * scale, scale) + load
    samples, peak_sliding, at_q, peak_friction = [], 0.0, q0, 0.0
    for i in range(n):
        q = q0 + (q1 - q0) * i / max(n - 1, 1)
        _, Fk, _ = _coulomb(model, q)
        F = Fk + _detent(model, q * scale, scale) + load
        samples.append((q, F))
        peak_friction = max(peak_friction, Fk)
        if F > peak_sliding:
            peak_sliding, at_q = F, q
    # peak_sliding includes the detent and load along the travel;
    # peak_friction is the kinetic friction level alone.
    return {'breakaway': breakaway, 'peak_sliding': peak_sliding, 'at_q': at_q,
            'peak_friction': peak_friction, 'peak': max(breakaway, peak_sliding),
            'samples': samples}


def reflected_inertia(J_list, ratios):
    """Inertia seen at the INPUT shaft of a train. J_list[0] sits on the
    input shaft; J_list[k] on the shaft after stage k; ratios[k] is stage
    k's speed reduction (ω_in / ω_out, > 1 for a reduction). A body behind
    a 12:1 reduction is felt 1/144 as large:
        J_ref = J_0 + Σ_k J_k / (Π_{i≤k} r_i)²
    (gears' solve_train stays the ratio authority — pass its ratios here.)"""
    J_list = list(J_list)
    ratios = list(ratios)
    if len(J_list) != len(ratios) + 1:
        raise ValueError('J_list needs one entry more than ratios (input shaft first)')
    total = float(J_list[0])
    cum = 1.0
    for k, r in enumerate(ratios):
        cum *= float(r)
        total += float(J_list[k + 1]) / (cum * cum)
    return total
