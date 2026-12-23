"""
@module shelving.custom.microfactory_tool_press

mfc-tool (MICROFACTORY_CONFIG_PLAN, ruling D-mfc-7): a powered tool (drill or driver) used at a jig is THREE
capabilities, each checked on its own and each with its own owner:

  carry  the arm brings the tool to the jig's dock and holds it there: reach, plus the joint torques of the tool's
         mass at that pose within the arm's cited ratings (materialsScience.arm_models.joint_check). The arm carries
         no process force.
  hold   the jig's dock locks the tool head in position and takes the tool's reaction torque (and the press force's
         reaction). A requirement on the dock design; its capacity is unknown until a dock is designed.
  press  a standard motorised vice wraps the tool head and the dock and presses them together with the process
         force. It is a ganged-SRM lead screw (the hoist actuator of mfc-2), so it is self-locking where the screw
         is: power off keeps the clamp closed.

Factors: the governing static coefficient of D-mfc-1 (1.25) and one failed motor (K_MOTOR_FAULTS) are applied to
the press and the dock as OUR declared choice. Directive 2006/42 states them for lifting machinery, not for a press.

A process force that is not sourced stays unknown (None). The vice series is a catalogue of what each vice size
CAN press, so a later sourced requirement can be matched to it.

Pure: numbers in, dicts out.
"""
import math

from shelving.custom import microfactory_hoist as H
from shelving.custom import microfactory_rating as MR

STATIC = MR.FACTORS[MR.GOVERNING]['static_test_powered'][0]   # 1.25, D-mfc-1


def dock_requirements(tool_torque_nm, press_force_n=None):
    """What the jig's dock must hold: the tool's maximum torque, and the press force's reaction, each x the static
    coefficient. A missing value stays unknown."""
    f = lambda v: None if v is None else v * STATIC
    return dict(reaction_torque_nm=f(tool_torque_nm), axial_reaction_n=f(press_force_n), factor=STATIC,
                factor_basis='D-mfc-1 static coefficient applied to the dock (declared choice)',
                capacity='unknown until a dock is designed')


def carry(arm_key, hold_rows):
    """The arm's part: hold_rows = [{'step', 'approach', 'hold_Nm'}] (the tool's mass at each docking pose) ->
    poses within the cited ratings and the ones that are not. The arm carries no process force."""
    from materialsScience import arm_models as AM
    ok, over = [], []
    for r in hold_rows:
        jc = AM.joint_check(arm_key, r['hold_Nm'])
        (ok if jc['within'] else over).append(dict(step=r['step'], approach=r['approach'], worst=jc['worst'],
                                                   worst_joint=jc['worst_joint']))
    return dict(arm=arm_key, rating_kind=AM.RATINGS[arm_key]['kind'], within=ok, over=over)


def vice(curve_points, sc, n_motors):
    """One vice size: a lead screw sc driven by n_motors ganged SRMs. -> the press force it can hold WITH ONE MOTOR
    FAILED, at the speed where that is largest, divided by the static coefficient (so it is the process force it is
    rated for)."""
    if sc.get('efficiency') is None:
        return dict(ok=False, why=sc.get('why'))
    working = n_motors - MR.K_MOTOR_FAULTS
    if working < 1:
        return dict(ok=False, why='%d motor(s) leave none working with %d failed' % (n_motors, MR.K_MOTOR_FAULTS))
    best = None
    for rpm, t, why in curve_points:
        if t is None:
            continue
        f = 2 * math.pi * t * sc['efficiency'] / (sc['lead_mm'] / 1000.0)
        rated = working * f / STATIC
        if best is None or rated > best['rated_force_n']:
            best = dict(rpm=rpm, torque_nm=t, condition=why, thrust_per_motor_n=f, rated_force_n=rated,
                        close_speed_mm_s=rpm / 60.0 * sc['lead_mm'])
    if best is None:
        return dict(ok=False, why='no usable point on the motor curve')
    return dict(ok=True, motors=n_motors, working_with_one_failed=working, self_locking=sc.get('self_locking'),
                screw='Tr%gx%g' % (sc['d_mm'], sc['pitch_mm']), mu_basis=sc.get('mu_basis'), **best)


def vice_series(curve_points, screws, motor_counts=(2, 3, 4)):
    """The standard vice series: every screw x motor count -> rated press force, sorted by force."""
    rows = [dict(vice(curve_points, sc, n), screw_spec=sc) for sc in screws for n in motor_counts]
    good = sorted((r for r in rows if r['ok']), key=lambda r: r['rated_force_n'])
    return dict(series=good, refused=[r for r in rows if not r['ok']], factor=STATIC, k_motor_faults=MR.K_MOTOR_FAULTS)


def press(force_n, series):
    """The smallest vice of the series rated for force_n (self-locking preferred). Unknown force -> no choice."""
    if force_n is None:
        return dict(ok=None, why='process force unknown (no sourced value)')
    fit = [r for r in series['series'] if r['rated_force_n'] >= force_n]
    if not fit:
        return dict(ok=False, why='no vice of the series is rated for %.1f N' % force_n)
    pick = min(fit, key=lambda r: (not r['self_locking'], r['motors'], r['rated_force_n']))
    return dict(ok=True, vice=pick, margin=pick['rated_force_n'] / force_n - 1.0)


# --- D-mfc-9: what turns the vice. Every option is kept; per scenario the first one that passes is used, in this order.
DRIVE_ORDER = ('spring', 'head', 'gantry', 'vice_motors')   # 'vice_motors' is the last resort (Dustin, 2026-12-23)


def screw_input_torque(force_n, sc):
    """Torque at the vice screw's input for an axial force: T = F L / (2 pi eta). Unknown efficiency -> None."""
    if sc.get('efficiency') is None:
        return None
    return force_n * (sc['lead_mm'] / 1000.0) / (2 * math.pi * sc['efficiency'])


def spring_feed(force_n, stroke_mm, rate_n_per_mm, max_force_n=None, over_wind_mm=0.0, limit_n=None, sc=None,
                winder_torque_nm=None):
    """Option 4: a spring wound once supplies the feed, and the depth stop ends it.

    Winding: the vice's self-locking screw compresses the spring against the feed carriage, and the screw holds the
    wind. A driver head seated on the vice's standard input turns the screw. The arm only seats the head: winding
    takes many turns, more than a wrist joint can travel.
    Over-wind: over_wind_mm of preload beyond the minimum, as margin.
    Excess: a preloaded slip/breakaway limiter between spring and carriage caps the force that reaches the tool and
    the dock at limit_n. While the spring is above the limit it slips, and the spring's excess energy becomes heat
    there. So over-wind above the limit is margin, not extra force.

    -> forces (spring and delivered), the energy dissipated, the winding turns and torque, and the checks:
    delivered >= force_n over the whole stroke; delivered <= max_force_n (the vice/dock rating); the winding
    torque within the winder's. An unknown rate stays unknown."""
    if rate_n_per_mm is None:
        return dict(ok=None, why='spring rate unknown (no spring designed yet)')
    k = rate_n_per_mm
    start = force_n + k * stroke_mm + k * over_wind_mm       # spring force at the start of the stroke
    end = start - k * stroke_mm
    cap = limit_n if limit_n is not None else math.inf
    delivered_start, delivered_end = min(start, cap), min(end, cap)
    # energy above the limit over the stroke: integral of (F(x) - limit)+ dx, F falls linearly from start to end
    if cap >= start:
        diss = 0.0
    else:
        x_star = min(stroke_mm, (start - cap) / k)            # where the spring falls to the limit
        diss = (start - cap) * x_star / 2.0 / 1000.0          # triangle area, N mm -> J
    why = []
    if delivered_end < force_n:
        why.append('delivered %.1f N at the end of the stroke, below the %.1f N needed' % (delivered_end, force_n))
    if max_force_n is not None and delivered_start > max_force_n:
        why.append('delivered %.1f N above the %.1f N rating%s' % (delivered_start, max_force_n,
                                                                  '' if limit_n is not None else ' (no limiter)'))
    out = dict(spring_start_n=start, spring_end_n=end, delivered_start_n=delivered_start, delivered_end_n=delivered_end,
               limit_n=limit_n, dissipated_j=diss, preload_mm=start / k, stroke_mm=stroke_mm, rate_n_per_mm=k,
               over_wind_mm=over_wind_mm, max_force_n=max_force_n)
    if sc is not None:
        t = screw_input_torque(start * STATIC, sc)
        out.update(wind_turns=out['preload_mm'] / sc['lead_mm'], wind_torque_nm=t, winder_torque_nm=winder_torque_nm)
        if t is not None and winder_torque_nm is not None and t > winder_torque_nm:
            why.append('winding needs %.3f N m, the winder gives %.3f' % (t, winder_torque_nm))
    out.update(ok=not why, why='; '.join(why) or None)
    return out


def head_feed(force_n, sc, head_torque_nm, ratio, gear_efficiency):
    """Option 1: the head's own motor drives the vice input through a fixed ratio (positive feed). Needs
    T_input / (ratio x eta_gear) <= the head's torque, which is shared with the bit. Unknown gear efficiency ->
    unknown."""
    t_in = screw_input_torque(force_n * STATIC, sc)
    if t_in is None or gear_efficiency is None:
        return dict(ok=None, why='screw or gear efficiency unknown')
    need = t_in / (ratio * gear_efficiency)
    return dict(ok=need <= head_torque_nm, head_torque_needed_nm=need, head_torque_nm=head_torque_nm,
                vice_input_nm=t_in, ratio=ratio, feed_mm_per_head_rev=sc['lead_mm'] / ratio)


def choose_drive(results):
    """results: {option: dict with ok True/False/None}. -> the first option in DRIVE_ORDER that passes, with every
    option's result kept (failures included)."""
    pick = next((o for o in DRIVE_ORDER if (results.get(o) or {}).get('ok') is True), None)
    return dict(drive=pick, order=DRIVE_ORDER, results=results)


# --- The standard drive unit (built first: the most adaptive option). One SRM gang with the standard output, coupled
# to any vice's standard input. The same unit is option 'gantry' when the top gantry holds it and 'vice_motors' when it
# is fixed to a jig. Force is set by motor current anywhere up to its rating, and holds over any stroke.

def unit_curve(curve):
    """srm_torque_speed.curve() -> [(rpm, worst usable torque N m, input power W at that torque, condition)]: at
    each speed the worst condition, with its losses (shaft + copper + steel). A refused point stays refused."""
    by = {}
    for s in curve.get('series', []):
        for p in s['points']:
            rpm = float(p['speed_rpm'])
            if not p.get('ok') or p.get('usable_torque_nm') is None:
                by[rpm] = (None, None, p.get('error') or 'refused')
                continue
            t = p['usable_torque_nm']
            parts = [p.get('shaft_power_w'), p.get('copper_loss_w'), p.get('steel_loss_w')]
            pin = sum(parts) if None not in parts else None
            cur = by.get(rpm)
            if cur is None or (cur[0] is not None and t < cur[0]):
                by[rpm] = (t, pin, '%g V / %g C' % (s['supply_v'], s['ambient_c']))
    return [(rpm,) + v for rpm, v in sorted(by.items())]


def drive_unit(points, n_motors, reduction=1.0, reduction_efficiency=1.0, reduction_basis='direct drive'):
    """A drive unit of n_motors on one output, rated with K_MOTOR_FAULTS failed. A reduction needs a cited
    efficiency; None leaves the unit unknown. -> rows per speed: output torque and speed, input power (all motors,
    at the rated torque: an upper bound for lighter loads)."""
    working = n_motors - MR.K_MOTOR_FAULTS
    if working < 1:
        return dict(ok=False, why='%d motor(s) leave none working with %d failed' % (n_motors, MR.K_MOTOR_FAULTS))
    if reduction_efficiency is None:
        return dict(ok=None, why='reduction efficiency unknown (%s)' % reduction_basis)
    rows = []
    for rpm, t, pin, why in points:
        if t is None:
            rows.append(dict(rpm=rpm, ok=False, why=why))
            continue
        rows.append(dict(rpm=rpm, ok=True, condition=why, out_rpm=rpm / reduction,
                         out_torque_nm=working * t * reduction * reduction_efficiency,
                         input_power_w=None if pin is None else working * pin))
    return dict(ok=True, motors=n_motors, working=working, reduction=reduction,
                reduction_efficiency=reduction_efficiency, reduction_basis=reduction_basis, rows=rows)


def unit_feed(unit, sc, force_n, stroke_mm):
    """The drive unit feeding a vice screw sc over stroke_mm at force_n (x the static coefficient). -> per speed: can
    it, the feed speed, the stroke time and the energy (input power x time, an upper bound). Chosen: the least
    energy, then the faster. Also the largest force the unit can set (its adaptive range)."""
    if not unit.get('ok'):
        return dict(ok=unit.get('ok'), why=unit.get('why'))
    if force_n is None:
        return dict(ok=None, why='process force unknown (no sourced value)')
    t_in = screw_input_torque(force_n * STATIC, sc)
    if t_in is None:
        return dict(ok=None, why=sc.get('why'))
    rows, fmax = [], 0.0
    for r in unit['rows']:
        if not r['ok']:
            continue
        f_can = 2 * math.pi * r['out_torque_nm'] * sc['efficiency'] / (sc['lead_mm'] / 1000.0) / STATIC
        fmax = max(fmax, f_can)
        if r['out_torque_nm'] < t_in:
            continue
        v = r['out_rpm'] / 60.0 * sc['lead_mm']
        time_s = stroke_mm / v
        rows.append(dict(rpm=r['rpm'], feed_mm_s=v, time_s=time_s, force_max_n=f_can,
                         energy_j=None if r['input_power_w'] is None else r['input_power_w'] * time_s))
    if not rows:
        return dict(ok=False, why='the unit gives at most %.1f N on this screw' % fmax, force_max_n=fmax)
    key = lambda r: (r['energy_j'] if r['energy_j'] is not None else math.inf, -r['feed_mm_s'])
    return dict(ok=True, chosen=min(rows, key=key), rows=rows, input_torque_nm=t_in, force_max_n=fmax,
                force_range_n=(0.0, fmax), work_j=force_n * stroke_mm / 1000.0,
                note='energy is input power at the rated torque x time: an upper bound when the force is lower')
