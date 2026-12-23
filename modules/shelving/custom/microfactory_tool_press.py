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


def spring_feed(force_n, stroke_mm, rate_n_per_mm, max_force_n=None):
    """Option 4: a spring wound once supplies the feed and the depth stop ends it. The force falls by rate x stroke,
    so the spring is preloaded until the force at the END of the stroke is still force_n. -> forces at start and end,
    and whether the start force stays within max_force_n (the vice's or dock's rating). Unknown rate -> unknown."""
    if rate_n_per_mm is None:
        return dict(ok=None, why='spring rate unknown (no spring designed yet)')
    start = force_n + rate_n_per_mm * stroke_mm
    ok = True if max_force_n is None else start <= max_force_n
    return dict(ok=ok, force_end_n=force_n, force_start_n=start, preload_mm=start / rate_n_per_mm,
                stroke_mm=stroke_mm, rate_n_per_mm=rate_n_per_mm, max_force_n=max_force_n,
                why=None if ok else 'start force %.1f N above the %.1f N rating' % (start, max_force_n))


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
