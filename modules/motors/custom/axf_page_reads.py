"""
@module motors.custom.axf_page_reads

The two reads the axial-flux motor page (/display/motor-axf, axf_page.py) needs and the existing analyses did not offer:

  axf_card         compute ONE design's model card with the engine its topology needs - the PM card (axial_flux.axf_pm_card)
                   for the coreless dual-rotor designs, the SRM card (axf_srm.axf_srm_card) for the dual-stator reluctance
                   designs - and store it as its MotorModelEntry (write defaults to yes, as both cards do). A page row button
                   calls this so it need not know which engine a row is.
  axf_stored_card  read back the card a design already has: its MotorModelEntry headline, the gaps and validity as stored, and
                   the torque-speed curve with the shaft output power of each point. No engine runs, so the page's card panel
                   and both graphs can read it on every pick; the SRM card takes about 47 s on a desktop host (2026-12-17),
                   which is why the page computes it on a button and reads it everywhere else.

Output power is derived, not stored: P = T * omega, omega = 2 * pi * n (n in rev/s), so P [W] = 2 * pi * n * T. Nothing else
is computed here; every other number is the stored card's own.

@consumers motors.axial_flux_seed (analyses motors-axf-card / motors-axf-stored-card), motors.axf_page
"""
import json
import math

PM_TOPOLOGY = 'axial-dual-rotor-coreless'
SRM_TOPOLOGY = 'axial-dual-stator'

#: The headline fields of a stored card, in reading order (MotorModelEntry field names).
HEADLINE = ('display_name', 'status', 'motor_kind', 'phases', 'connection', 'rated_voltage_v', 'rated_current_a',
            'holding_torque_nm', 'holding_condition', 'torque_constant_nm_a', 'phase_resistance_ohm',
            'phase_inductance_mh', 'rotor_inertia_g_cm2', 'mass_kg', 'outer_diameter_mm', 'body_length_mm',
            'step_angle_deg', 'torque_speed_conditions')


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values())


def _design(manager, name):
    return next((r for r in _rows(manager, 'MotorDesignDefinition') if getattr(r, 'name', '') == name), None)


def _loads(text, default):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def axf_card(manager, design='', write='yes', **params):
    """analysis motors-axf-card: the model card of one axial-flux design, by the engine its topology needs"""
    if not design:
        return dict(ok=False, error='pass design (an axial-flux MotorDesignDefinition name)')
    d = _design(manager, design)
    if d is None:
        return dict(ok=False, error='no MotorDesignDefinition %r' % design)
    topology = getattr(d, 'topology', '')
    if topology == PM_TOPOLOGY:
        from motors.custom.axial_flux import axf_pm_card as card
    elif topology == SRM_TOPOLOGY:
        from motors.custom.axf_srm import axf_srm_card as card
    else:
        return dict(ok=False, error='%s is %r: no axial-flux card engine for that topology (PM: %s, SRM: %s)'
                    % (design, topology, PM_TOPOLOGY, SRM_TOPOLOGY))
    out = card(manager, design=design, write=write, **{k: v for k, v in params.items() if k in (
        'bus_v', 'h_w_m2k', 'fem', 'bh', 'mu_ri', 'curve_model')})
    if 'error' in out:
        return dict(ok=False, error=out['error'], design=design)
    return dict(out, ok=True)


def _entry(manager, design):
    """The design's own card row (the name both card writers give it), else any row that names the design."""
    rows = [r for r in _rows(manager, 'MotorModelEntry') if getattr(r, 'design_ref', '') == design]
    own = 'axf-model-' + design.replace('axf-', '', 1)
    return next((r for r in rows if getattr(r, 'name', '') == own), rows[0] if rows else None)


def axf_stored_card(manager, design='', **_):
    """analysis motors-axf-stored-card: the card a design already has, with its torque-speed curve; no engine runs"""
    if not design:
        return dict(ok=False, error='pass design (an axial-flux MotorDesignDefinition name)')
    row = _entry(manager, design)
    if row is None:
        return dict(ok=False, error='%s has no stored card yet: press "Compute the card" on its row' % design)
    curve = []
    for p in _loads(getattr(row, 'torque_speed_json', ''), []):
        n, t = p.get('speed_rps'), p.get('torque_nm')
        if n is None or t is None:
            continue
        curve.append(dict(speed_rps=n, speed_rpm=round(60.0 * n, 3), torque_nm=t,
                          out_w=round(2.0 * math.pi * n * t, 4)))
    return dict(ok=True, design=design, row=getattr(row, 'name', ''),
                card={k: getattr(row, k, None) for k in HEADLINE},
                validity=getattr(row, 'validity', ''), gaps=_loads(getattr(row, 'gaps_json', ''), []),
                curve=curve, basis='stored MotorModelEntry; out_w = 2*pi*speed_rps*torque_nm (P = T*omega)')
