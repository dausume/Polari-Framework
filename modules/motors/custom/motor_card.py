"""
@module motors.custom.motor_card

The motor capability card (arc mcd, Dustin 2026-12-07):
- "let's go to defining electric motors in terms of the Joules of energy they can produce"
- "rotary would be joules per full rotation ... that way all units are 1"
- "we also should account for the step time"
- "let's go ahead and standardize these as core metrics for stepper motors when analyzing them"

One card per subject per operating point (MotorCapabilityCard). Units are "per one":
- energy per actuation (J per step / stroke)
- energy per rotation (J/rev = 2 pi N m) or per metre (J/m = N)
- energy per second (W)
Every value carries a basis and a source; a value nobody can determine is -1 and listed as a gap (never filled in).

Sources of a card:
  stepper_card(entry)   a commercial stepper from its MotorCatalogEntry (datasheet values only), with these
                        DERIVED values (each labelled):
      step time     single full step from rest: the rotor is a pendulum released 90 electrical degrees from its new
                    detent, phi'' = -w_n^2 sin(phi), w_n^2 = N_r T_h / J, N_r = 90 / step_deg (rotor teeth); the
                    quarter period at that amplitude is K(sin 45 deg) / w_n = 1.8541 / w_n. Rotor only, no load, no
                    damping, current already at rated (L/R ignored): a LOWER bound on the real step time.
      efficiency    P_mech / (P_mech + 2 I^2 R) at the published curve's highest-power point: copper loss only (R
                    as stated, both phases at rated current): an UPPER bound (no iron, driver or friction loss).
  explicit_card(...)    any other actuator whose numbers come from its own analyses (the solenoid's motion and
                        lifetime runs, the Lavet clock_sim): every field given with its basis.
"""
import json
import math

from motors.objects.motor_card._shared import (BASES, CARD_FIELDS, CARD_REVISION, KIND_AXES, MOTIONS,
                                              QUANTITY_MOTION, SEED_MOTOR_KINDS)

K_SIN45 = 1.8540746773013719      # complete elliptic integral K(k), k = sin 45 deg (pendulum released at 90 deg)


def _b(basis, source):
    if basis not in BASES:
        raise ValueError('basis %r not in %s' % (basis, BASES))
    return {'basis': basis, 'source': source}


def _und(why):
    return {'basis': 'undetermined', 'source': why}


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v >= 0 else None


def kind_of(name, manager=None):
    """The MotorKindDefinition named `name`: the live row if a manager has one, else the seed."""
    if manager is not None:
        row = next((r for r in getattr(manager, 'objectTables', {}).get('MotorKindDefinition', {}).values()
                    if getattr(r, 'name', '') == name), None)
        if row is not None:
            return {k: getattr(row, k) for k in list(KIND_AXES) + ['name']}
    k = next((k for k in SEED_MOTOR_KINDS if k['name'] == name), None)
    if k is None:
        raise ValueError('unknown motor kind %r (known: %s)' % (name, [k['name'] for k in SEED_MOTOR_KINDS]))
    return k


def apply_kind(card, kind_name, manager=None):
    """Copy the kind's axes onto the card; refuse a card whose motion contradicts the kind's output quantity."""
    k = kind_of(kind_name, manager)
    want = QUANTITY_MOTION[k['output_quantity']]
    if card['motion'] != want:
        raise ValueError('kind %s outputs %s (a %s card) but the card is %s' % (
            kind_name, k['output_quantity'], want, card['motion']))
    card['motor_kind'] = k['name']
    for axis in ('force_principle', 'flux_path', 'output_motion', 'output_quantity'):
        card[axis] = k[axis]
    return card


def _finish(card):
    """Fill the gaps list from the -1 fields and check every field has a basis."""
    gaps = []
    for f in CARD_FIELDS:
        if f not in card['basis']:
            raise ValueError('card field %s has no basis entry' % f)
        if card.get(f, -1) is None or card.get(f, -1) < 0:
            card[f] = -1.0
            gaps.append({'field': f, 'why': card['basis'][f]['source']})
    card['gaps'] = gaps
    card['card_revision'] = CARD_REVISION
    return card


def stepper_card(entry, label='', manager=None):
    """Card for a commercial hybrid stepper from its catalogue entry (a dict with MotorCatalogEntry's fields;
    torque_speed_json may be a list or a JSON string)."""
    src = '%s %s datasheet (%s)' % (entry.get('company', ''), entry.get('model', ''),
                                    entry.get('datasheet_url', '') or 'no url')
    step_deg = _num(entry.get('step_angle_deg'))
    th = _num(entry.get('holding_torque_nm'))
    i = _num(entry.get('rated_current_a'))
    r = _num(entry.get('phase_resistance_ohm'))
    jr = _num(entry.get('rotor_inertia_g_cm2'))
    curve = entry.get('torque_speed_json') or []
    if isinstance(curve, str):
        curve = json.loads(curve or '[]')
    pts = sorted([p for p in curve if _num(p.get('speed_rps')) is not None and _num(p.get('torque_nm')) is not None],
                 key=lambda p: float(p['speed_rps']))
    b = {}
    card = {'subject_class': 'MotorCatalogEntry', 'subject_ref': entry.get('name', ''), 'motion': 'rotary',
            'actuation': 'full step', 'actuation_size_unit': 'rad', 'energy_per_unit_label': 'J per rotation',
            'holding_unit': 'N m',
            'operating': {'curve_conditions': entry.get('torque_speed_conditions', ''),
                          'rated_current_a': i, 'connection': entry.get('connection', ''),
                          'note': 'the datasheet operating point; holding at rated current'}}
    if step_deg is None:
        raise ValueError('%s: no step angle stated' % entry.get('name'))
    th_rad = math.radians(step_deg)
    card['actuation_size'] = th_rad
    steps_rev = 360.0 / step_deg
    # energy per actuation / per rotation: the published pull-out torque at its lowest listed speed, else holding
    if pts:
        p0 = pts[0]
        t0 = float(p0['torque_nm'])
        bas = 'graph-read' if p0.get('basis') == 'graph-read' else 'cited'
        card['energy_per_actuation_j'] = t0 * th_rad
        b['energy_per_actuation_j'] = _b(bas, 'pull-out torque %.4g N m at %.3g rev/s x step %.3g deg (%s)' % (
            t0, float(p0['speed_rps']), step_deg, src))
        card['energy_per_unit_j'] = 2 * math.pi * t0
        b['energy_per_unit_j'] = _b(bas, '2 pi x %.4g N m (lowest-speed curve point)' % t0)
    elif th is not None:
        card['energy_per_actuation_j'] = th * th_rad
        b['energy_per_actuation_j'] = _b('estimate', 'NO curve: holding torque %.4g N m x step angle, a static '
                                                     'upper bound on the work per step (%s)' % (th, src))
        card['energy_per_unit_j'] = 2 * math.pi * th
        b['energy_per_unit_j'] = _b('estimate', '2 pi x holding torque (no curve): static upper bound')
    else:
        b['energy_per_actuation_j'] = _und('neither a torque-speed curve nor a holding torque stated')
        b['energy_per_unit_j'] = _und('neither a torque-speed curve nor a holding torque stated')
    # step time (derived lower bound) and power during the step
    if th is not None and jr is not None and jr > 0:
        nr = 90.0 / step_deg
        wn = math.sqrt(nr * th / (jr * 1e-7))
        card['step_time_s'] = K_SIN45 / wn
        b['step_time_s'] = _b('derived', 'single full step, rotor only: 1.854 / w_n, w_n = sqrt(%g teeth x %.4g N m / '
                                         '%.4g g cm2) = %.1f rad/s; no load, damping or current rise: a LOWER bound'
                              % (nr, th, jr, wn))
    else:
        b['step_time_s'] = _und('needs holding torque and rotor inertia')
    card['reset_time_s'] = 0.0
    b['reset_time_s'] = _b('derived', 'a stepper steps straight on from the new detent: no return stroke')
    if card.get('energy_per_actuation_j', -1) >= 0 and card.get('step_time_s', -1) > 0:
        card['step_power_w'] = card['energy_per_actuation_j'] / card['step_time_s']
        b['step_power_w'] = _b('derived', 'energy per step / step time (inherits the step time lower bound, so '
                                          'this is an upper bound)')
    else:
        b['step_power_w'] = _und('needs energy per step and step time')
    # rates and sustained power from the published curve
    if pts:
        top = max((p for p in pts if float(p['torque_nm']) > 0), key=lambda p: float(p['speed_rps']))
        card['max_rate_motion_hz'] = float(top['speed_rps']) * steps_rev
        b['max_rate_motion_hz'] = _b('graph-read' if top.get('basis') == 'graph-read' else 'cited',
                                     'highest speed on the published curve with torque > 0 (%.3g rev/s); the curve '
                                     'may continue past it, so this is the highest SHOWN rate' % float(top['speed_rps']))
        card['sustained_rate_hz'] = card['max_rate_motion_hz']
        card['sustained_limited_by'] = 'rating'
        b['sustained_rate_hz'] = _b('estimate', 'rated current taken as a continuous rating (ASSUMED: the datasheet '
                                                'rates the current, not a duty); so motion sets the rate')
        pw = [(float(p['torque_nm']) * 2 * math.pi * float(p['speed_rps']), p) for p in pts]
        pmax, pp = max(pw, key=lambda x: x[0])
        card['sustained_power_w'] = pmax
        b['sustained_power_w'] = _b('derived', 'max of T x 2 pi x speed over the curve: %.3g N m at %.3g rev/s' % (
            float(pp['torque_nm']), float(pp['speed_rps'])))
        ic = _num(entry.get('curve_current_a'))
        i_used = ic if ic else i
        if i_used is not None and r is not None:
            cu = 2 * i_used * i_used * r
            card['efficiency'] = pmax / (pmax + cu)
            b['efficiency'] = _b('derived', 'P / (P + 2 I^2 R) = %.3g / (%.3g + %.3g W) at %s %.3g A: copper loss only, '
                                            'an UPPER bound%s' % (
                                                pmax, pmax, cu, 'the curve\'s stated' if ic else 'the RATED', i_used,
                                                '' if ic else ' (the curve current is not stated; if it was run above '
                                                              'the rating this overstates more)'))
        else:
            b['efficiency'] = _und('needs rated current and phase resistance')
    else:
        for f in ('max_rate_motion_hz', 'sustained_rate_hz', 'sustained_power_w', 'efficiency'):
            b[f] = _und('no published torque-speed curve')
    if th is not None:
        card['holding_value'] = th
        b['holding_value'] = _b('cited', '%s (condition: %s)' % (entry.get('holding_torque_text') or th,
                                                                 entry.get('holding_condition') or 'not stated'))
    else:
        b['holding_value'] = _und('holding torque not stated')
    b['life_h'] = _und('no life rating in the datasheet%s' % (
        ' (note: %s)' % entry['life_note'] if entry.get('life_note') else ''))
    card['life_actuations'] = -1.0
    card['basis'] = b
    card['name'] = 'card:%s%s' % (entry.get('name', ''), ('@' + label) if label else '')
    if not entry.get('motor_kind'):
        raise ValueError('catalogue entry %r names no motor_kind' % entry.get('name', ''))
    apply_kind(card, entry['motor_kind'], manager)
    return _finish(card)


def explicit_card(name, subject_class, subject_ref, motion, actuation, actuation_size, actuation_size_unit, fields,
                  operating=None, holding_unit='', motor_kind='', manager=None):
    """A card from values another analysis produced. fields: {card field: (value or None, basis, source)}; every
    CARD_FIELDS entry must be present (None = undetermined, with the source saying why)."""
    if motion not in MOTIONS:
        raise ValueError('motion must be one of %s' % (MOTIONS,))
    card = {'name': name, 'subject_class': subject_class, 'subject_ref': subject_ref, 'motion': motion,
            'actuation': actuation, 'actuation_size': actuation_size, 'actuation_size_unit': actuation_size_unit,
            'energy_per_unit_label': 'J per rotation' if motion == 'rotary' else 'J per metre',
            'holding_unit': holding_unit or ('N m' if motion == 'rotary' else 'N'), 'operating': operating or {}}
    b = {}
    for f in CARD_FIELDS:
        if f not in fields:
            raise ValueError('field %s missing (give None with a reason if undetermined)' % f)
        v, basis, source = fields[f]
        b[f] = _und(source) if v is None else _b(basis, source)
        card[f] = -1.0 if v is None else float(v)
    for extra in ('sustained_limited_by', 'life_actuations'):
        if extra in fields:
            card[extra] = fields[extra][0] if extra == 'sustained_limited_by' else float(fields[extra][0])
    card['basis'] = b
    if not motor_kind:
        raise ValueError('an explicit card must name its motor kind')
    apply_kind(card, motor_kind, manager)
    return _finish(card)


def _row_dict(row):
    return {k: v for k, v in vars(row).items() if not k.startswith('_') and k != 'manager'}


def write_card(manager, card, provenance='mcd'):
    """Write (or replace the values of) the MotorCapabilityCard row named card['name']."""
    from motors.objects.motor_card.MotorCapabilityCard import MotorCapabilityCard
    vals = {k: card.get(k) for k in ('subject_class', 'subject_ref', 'motor_kind', 'force_principle', 'flux_path',
                                     'output_motion', 'output_quantity', 'motion', 'actuation', 'actuation_size',
                                     'actuation_size_unit', 'energy_per_unit_label', 'holding_unit',
                                     'sustained_limited_by', 'life_actuations', 'card_revision') if k in card}
    vals.update({f: card[f] for f in CARD_FIELDS})
    vals.update(operating_json=json.dumps(card.get('operating', {}), default=str),
                basis_json=json.dumps(card['basis']), gaps_json=json.dumps(card['gaps']), is_prior=False,
                provenance_id=provenance)
    table = manager.objectTables.get('MotorCapabilityCard', {})
    row = next((r for r in table.values() if getattr(r, 'name', '') == card['name']), None)
    if row is None:
        MotorCapabilityCard(name=card['name'], manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(row, k, v)
    return 'updated'


def capability_card_analysis(manager, subject_class='MotorCatalogEntry', subject_ref='', card_json='', write='yes',
                             **_):
    """motors-capability-card: the card for a catalogue stepper (subject_ref = its MotorCatalogEntry name), or an
    explicit card computed by another analysis (card_json = explicit_card's arguments)."""
    try:
        if card_json:
            a = json.loads(card_json)
            fields = {k: tuple(v) for k, v in a['fields'].items()}
            card = explicit_card(a['name'], a['subject_class'], a['subject_ref'], a['motion'], a['actuation'],
                                 a['actuation_size'], a['actuation_size_unit'], fields, a.get('operating'),
                                 a.get('holding_unit', ''), a.get('motor_kind', ''), manager)
        elif subject_class == 'MotorCatalogEntry':
            row = next((r for r in manager.objectTables.get('MotorCatalogEntry', {}).values()
                        if getattr(r, 'name', '') == subject_ref), None)
            if row is None:
                return {'ok': False, 'error': 'no MotorCatalogEntry %r' % subject_ref}
            card = stepper_card(_row_dict(row), manager=manager)
        else:
            return {'ok': False, 'error': 'give subject_class MotorCatalogEntry + subject_ref, or card_json'}
    except (KeyError, ValueError, TypeError) as exc:
        return {'ok': False, 'error': str(exc)[:300]}
    out = {'ok': True, 'card': card}
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = write_card(manager, card)
    return out


def all_catalog_cards(manager, write='yes', **_):
    """motors-capability-cards-catalog: a card for every MotorCatalogEntry (refusals listed, not dropped)."""
    out, bad = [], []
    for row in list(manager.objectTables.get('MotorCatalogEntry', {}).values()):
        try:
            card = stepper_card(_row_dict(row), manager=manager)
        except (ValueError, TypeError, KeyError) as exc:
            bad.append({'entry': row.name, 'error': str(exc)[:200]})
            continue
        if str(write).lower() in ('yes', 'true', '1'):
            write_card(manager, card)
        out.append({k: card[k] for k in ('name', 'energy_per_actuation_j', 'energy_per_unit_j', 'step_time_s',
                                         'sustained_power_w', 'efficiency', 'holding_value')})
    return {'ok': True, 'cards': out, 'refused': bad}
