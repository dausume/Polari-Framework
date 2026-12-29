"""
@module motors.custom.motor_engine_card

Arc mdg (Dustin 2026-12-28: "making it so that our designed motors can be plugged into motor engine assemblies is
critical, because in the end what we are going to want is Mechanical Drivers made from our own custom motors"). The
adapter that joins OUR OWN designed motors to the motor engine through the card their own model already gives.

Every own model (axial and radial switched reluctance, the doubly salient hybrids, the coreless axial PM) answers with
one card shape: rated current, holding torque, a continuous torque-speed curve, mass, inertia, size, the winding
limit. This adapter reads that card and answers in the motor engine's shape. It adds no physics.

  which card   the MechanicalMotorGenerator row of the topology names it (parameters_json 'card_ref')
  patch        applied to a copy of the design row; the stored row is not touched
  bus          conditions['bus_v'] when given, else the design's own
  heat         the model's OWN heat path and winding limit (its own surface, its own coefficient), NOT the case and
               cooling of a drive unit: reported under conditions as heat_path 'own model', and listed as a gap
  detail       card only. The card's curve ends at the model's validity edge (for the reluctance kinds the
               flat-topped-current edge, a few turns a second); beyond it the drive simulation is the model, and it
               is not behind the engine yet. Asking past the edge answers 'not modelled', never zero.
  ask          continuous torque at a speed = the card's curve there; the speed the bus still reaches at a torque =
               the highest curve speed that still gives it; a torque above the continuous curve is a peak, and peaks
               are not modelled (driver_ok None)

@consumers motors.custom.motor_engine (model_ref of the generator rows of our own kinds)
"""
import copy
import importlib
import json
import math
from types import SimpleNamespace

TWO_PI = 2 * math.pi
_SEED_TABLES = {}


def _seed_tables():
    """the motors seed rows as tables, for use without a running manager"""
    if not _SEED_TABLES:
        import motors.stepper_seed as SS
        for name, _cls, rows in SS.MOTORS_SEED_PAIRS:
            _SEED_TABLES.setdefault(name, {}).update({r['name']: SimpleNamespace(**{
                k: v for k, v in r.items() if k != '_converge'}) for r in rows if 'name' in r})
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
        _SEED_TABLES['MagneticMaterialOption'] = {r['name']: SimpleNamespace(**r) for r in SEED_MATERIAL_OPTIONS}
    return _SEED_TABLES


class _Patched:
    """a manager whose design row is a patched copy; everything else is the real one"""

    def __init__(self, manager, row, params):
        base = (getattr(manager, 'objectTables', None) or {}) if manager is not None else _seed_tables()
        self._m = manager
        self.objectTables = dict(base)
        self.objectTables['MotorDesignDefinition'] = dict(base.get('MotorDesignDefinition') or {})
        self.objectTables['MotorDesignDefinition']['_engine'] = SimpleNamespace(**dict(row, name='_engine', params_json=json.dumps(
            params)))
        self.idList = []

    def __getattr__(self, k):
        return getattr(self._m, k)


def _interp(curve, w):
    """continuous torque of the curve at speed w (rad/s), None past its end"""
    if not curve or w > curve[-1][0] * (1 + 1e-9) or w < curve[0][0] * (1 - 1e-9):
        return None
    for (w0, t0), (w1, t1) in zip(curve, curve[1:]):
        if w <= w1:
            return t0 if w1 == w0 else t0 + (t1 - t0) * (w - w0) / (w1 - w0)
    return curve[-1][1]


def _reach(curve, torque):
    """highest curve speed that still gives the torque; 0.0 when none does"""
    best = None
    for (w0, t0), (w1, t1) in zip(curve, curve[1:]):
        if t0 >= torque and t1 >= torque:
            best = w1
        elif t0 >= torque > t1:
            best = w0 + (w1 - w0) * (t0 - torque) / (t0 - t1)
    if best is None and curve and curve[0][1] >= torque:
        best = curve[0][0]
    return best or 0.0


def open_motor(manager, row, conditions, patch, detail, winding):
    from motors.custom import motor_engine as ME, spm_radial as S
    gen = ME.generators(manager)[row['topology']]
    knob = S._j(gen.get('parameters_json')).get('card_ref') or {}
    ref = knob.get('default')
    if not ref:
        return None, None, 'motor generator %s names no card_ref' % gen['name']
    if detail == 'drive':
        from motors.custom import motor_engine_drive
        return motor_engine_drive.open_motor(manager, row, conditions, patch, gen)
    if detail != 'card':
        return None, None, '%s answers at detail card or drive, not %s' % (gen['name'], detail)
    if winding:
        return None, None, '%s takes the winding of the design row; a free winding is not behind the engine yet' % \
            gen['name']
    P = S._scale(S._j(row['params_json']), patch) if patch else S._j(row['params_json'])
    mod, fn = ref.split(':')
    kw = knob.get('kwargs') or {}
    bus = conditions.get('bus_v')
    card = getattr(importlib.import_module(mod), fn)(_Patched(manager, row, P), '_engine',
                                                     ('' if bus is None else bus) if kw else bus, **kw)
    if card.get('error'):
        return None, None, '%s: %s' % (ref, card['error'])
    edge = card.get('valid_speed_max_rps')
    pts = [p for p in card.get('curve') or [] if edge is None or p['speed_rps'] <= edge * (1 + 1e-9)]
    curve = [(p['speed_rps'] * TWO_PI, p['torque_nm']) for p in pts]
    i_rated, heat = card.get('rated_current_a'), card.get('allowed_copper_loss_w')
    w_end = curve[-1][0] if curve else None

    def ask(torque, w):
        cont = None if w is None else _interp(curve, w)
        at0 = curve[0][1] if curve else None
        note = 'the card\'s continuous curve (own heat path); peaks are not modelled'
        if w is not None and cont is None:
            note = 'past the card\'s validity edge (%.3g rad/s): not modelled here' % (w_end or 0.0)
        top = cont if w is not None else at0
        ref_t = top if top is not None else at0
        within = None if torque is None or ref_t is None else torque <= ref_t * (1 + 1e-9)
        return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=i_rated if within else None,
                    driver_ok=True if within else None,
                    # None = not modelled: a peak above the continuous curve, or a speed past the validity edge
                    speed_reachable_rad_s=_reach(curve, torque) if within and (w is None or cont is not None)
                    else None,
                    heat_limited_torque_nm=top, heat_note=note)

    cm = card.get('magnet') or {}
    mag = cm.get('material') or P.get('magnet_material')
    mprops = S.magnet_props(manager, mag)[0] if mag else None
    rho = (mprops or {}).get('density_kg_m3')
    m_mag = cm['volume_cm3'] * 1e-6 * rho if cm.get('volume_cm3') is not None and rho else (None if mag else 0.0)
    out = dict(
        model=card.get('model_ref'), status='ok' if curve else 'unknown',
        dims=dict(outer_d_mm=card.get('outer_diameter_mm'), bore_d_mm=P.get('shaft_d_mm'), active_length_mm=P.get(
            'stack_mm'), length_over_end_turns_mm=card.get('body_length_mm'),
            end_turn_basis='the body length of the own model\'s card'),
        masses=dict(active_kg=card.get('mass_kg'), magnet_kg=m_mag,
                    copper_kg=None, stator_steel_kg=None, rotor_steel_kg=None,
                    basis='the own model\'s card: active parts only; %s' % next((
                        g for g in card.get('gaps') or [] if g.startswith('mass')), 'what it leaves out is in gaps')),
        rotor_inertia_kg_m2=None if card.get('rotor_inertia_g_cm2') is None else card['rotor_inertia_g_cm2'] * 1e-7,
        materials=dict(magnet=mag, conductor=P.get('conductor') or P.get('wire_material'),
                       stator=P.get('steel_bh') or (card.get('checks') or {}).get('steel_curve'),
                       reference_only=bool(mprops and mprops.get('reference_only')), magnet_grade_stated=None),
        winding=dict(turns_per_coil=card.get('turns_per_coil'), coils=None if card.get('coils_per_phase') is None
                     else card['coils_per_phase'] * card.get('phases', 1), pole_pairs=None, phases=card.get('phases'),
                     copper_share=(card.get('checks') or {}).get('fill'),
                     r_ph_20c_ohm=card.get('phase_resistance_ohm_20c'),
                     l_ph_h=None if card.get('phase_inductance_mh') is None else card['phase_inductance_mh'] * 1e-3,
                     kt_nm_a_peak=card.get('torque_constant_nm_a') or None,
                     basis=json.dumps(card.get('basis'), default=str)),
        limits=dict(driver_i_max_a_peak=None, rated_speed_rad_s=w_end,
                    # the curve running down to zero torque inside the validity edge is the no-load speed
                    no_load_speed_rad_s=w_end if curve and curve[-1][1] == 0.0 and len(pts) == len(
                        card.get('curve') or []) else None, voltage_peak_v=card.get('bus_v'),
                    demag_margin=(card.get('demag') or {}).get('margin'),
                    demag_area_share=None, rated_current_a=i_rated,
                    base_speed_rad_s=None if card.get('base_speed_rps') is None else card['base_speed_rps'] * TWO_PI,
                    valid_speed_max_rad_s=None if edge is None else edge * TWO_PI,
                    winding_limit_c=card.get('t_winding_max_c')),
        curve=[dict(speed_rad_s=p['speed_rps'] * TWO_PI, continuous_torque_nm=p['torque_nm'],
                    limited_by='heat (own model)', current_a_peak=i_rated, heat_w=heat,
                    efficiency=p.get('efficiency'), peak_torque_nm=None) for p in pts],
        gaps=['heat path is the own model\'s, not a drive unit case and cooling', 'peak torque and peak current',
              'no-load speed', 'speeds past the card\'s validity edge (the drive simulation is not behind the engine)',
              'driver current limit'] + list(card.get('gaps') or []),
        basis='MODEL: the card of %s, read as it stands (%s)' % (ref, card.get('validity', '')[:160]),
        conditions_own=dict(heat_path='own model', limit_c=card.get('t_winding_max_c'),
                            ambient_c=card.get('t_ambient_c'), bus_v=card.get('bus_v'),
                            cooling=(card.get('basis') or {}).get('cooling'), case_d_mm=card.get('outer_diameter_mm'),
                            case_l_mm=card.get('body_length_mm')))
    return out, ask, None


def own_conditions(bus_v=None):
    """conditions for a motor that is not in a drive unit yet: its own heat path"""
    return dict(thermal=dict(limit_c=None, ambient_c=None, case_d_mm=None, case_l_mm=None,
                             cooling=[dict(name='own model')]), cooling='own model', bus_v=bus_v)
