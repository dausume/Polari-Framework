"""
@module jig_generation.custom.merge_press

The merge-compression press (strategy jig:merge-compression, D-plw-14): it presses a self-registered sheet stack while
it bonds. It presses only - the sheets' own tabs locate them. Own design: the long-standing caul press (pairs of
stiff bars across the stack, drawn together by threaded rods at their ends), MathShape boxes / cylinders like the
other jig generators, named by the hash of the generator version, the knob set and the geometry.

Frame: the stack is centred on x = y = 0, x along its length, y across; z up from the bottom of the lower cauls.
  caul    n bars across y (section caul_w along x by caul_h in z), below and above the stack, one rod hole per end
  platen  a plate under and over the stack spreading the caul loads (one design, used twice)
  rod     bought threaded rod with a nut and washer at each end (ISO 4032 / ISO 7089 rows give the pitch and the
          bearing diameters); two per caul pair

The pressure is an INPUT: the bonding recipe sets it (a glue's or a binder's stated pressing pressure). With no
pressure, the geometry is still generated from the knobs and every load check reads `unknown` - no default pressure.

Checks [I: statics; II: beam theory, Roark simply supported beam with a centred partial UDL]:
  force     F = p X Y; per caul pair F_c = F / n; per rod F_r = F_c / 2.
  rod       axial stress F_r / A_s (ISO 898-1 stress area) against the property-class limit (fastener_classes), and,
            when thread friction rows and nut / washer rows are held, the tightening torque for F_r (ISO 16047)
            and the VDI 2230 R8 tightening check. Hand torque capability is not held: the hand route says what
            torque it needs and stays `unknown`.
  caul      span L between rod axes, load F_c spread over the stack width Y (centred):
            M = F_c (2L - Y) / 8;  sigma = M (h/2) / I <= yield;  delta = F_c (8L^3 - 4 L Y^2 + Y^3) / (384 E I)
            against caul_defl_max_mm (a stated knob: the pressure non-uniformity the bond tolerates is not held).
  platen    the plate between two cauls as a strip of unit width, simply supported over the caul pitch s under p:
            delta = 5 p s^4 / (384 E t^3 / 12) against platen_defl_max_mm (knob). Conservative (ignores continuity).
  weights   the hand alternative to rods: mass = F / g, reported against weights_max_kg (knob).
Not covered (named): rod elongation and nut relaxation during the bond (pressure loss over time), platen-stack
friction, the stack's own compliance, thermal effects of a heated bond, caul lateral-torsional buckling.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import MERGE_PRESS, MERGE_PRESS_VERSION
from jig_generation.objects.jig._shared import VERDICTS, loads

G = 9.80665


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:MERGE-PRESS@' + MERGE_PRESS_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(MERGE_PRESS, **k), 'live JigKnobSet row'
    return dict(MERGE_PRESS), 'seed knob set'


def _B(x0, x1, y0, y1, z0, z1):
    return ([round(x0, 4), round(y0, 4), round(z0, 4)], [round(x1, 4), round(y1, 4), round(z1, 4)])


def _worst(vs):
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def caul_beam(F_c, L, Y, E, I, c):
    """Roark: simply supported span L, total load F_c spread uniformly over a centred length Y <= L."""
    M = F_c * (2 * L - Y) / 8.0
    delta = F_c * (8 * L ** 3 - 4 * L * Y ** 2 + Y ** 3) / (384.0 * E * I)
    return dict(M_Nmm=M, sigma_MPa=M * c / I, delta_mm=delta)


@read_only
def merge_press(manager=None, stack_x_mm=None, stack_y_mm=None, stack_h_mm=None, pressure_MPa=None, rod_thread='',
                rod_class='', caul_material='', rod_material=''):
    from mech.custom import fastening as fx
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    from mech.custom.beam_strategy_study import Ledger, read_friction, read_material
    from mech.custom.fastener_classes import class_limit
    from mech.custom.library_rows import _all
    X, Y, H = _num(stack_x_mm), _num(stack_y_mm), _num(stack_h_mm)
    if not (X and Y and H) or min(X, Y, H) <= 0:
        return dict(ok=False, error='stack_x_mm, stack_y_mm and stack_h_mm are required (positive)')
    k, k_src = _knobs(manager)
    p = _num(pressure_MPa)
    assumed = [n for n, v in (('rod_thread', rod_thread), ('rod_class', rod_class), ('caul_material', caul_material),
                              ('rod_material', rod_material)) if not v]
    thread = rod_thread or k['rod_thread']
    cls = rod_class or k['rod_class']
    cmat = caul_material or k['caul_material']
    rmat = rod_material or k['rod_material']
    led = Ledger()
    led.knob('caul section', [k['caul_w_mm'], k['caul_h_mm']], 'mm', 'stated knob')
    led.knob('caul pitch max', k['caul_pitch_max_mm'], 'mm', 'stated knob')
    if p is None:
        led.gap('pressing pressure', 'no pressure given: the bonding recipe states it (no default)')
    else:
        led.read('pressing pressure', p, 'MPa', 'stated', 'input (the bonding recipe)')

    # geometry
    n = max(2, int(math.ceil(X / k['caul_pitch_max_mm'])))
    s = X / n                                           # caul pitch = tributary width per caul pair
    cw, ch, tp, ov, ins = k['caul_w_mm'], k['caul_h_mm'], k['platen_t_mm'], k['caul_overhang_mm'], k['rod_inset_mm']
    cl_len = Y + 2 * ov
    L = cl_len - 2 * ins                                # rod axis to rod axis
    xs = [-X / 2 + s * (i + 0.5) for i in range(n)]
    z_top = ch + tp + H + tp
    nut = next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == 'iso4032-%s' % thread), None) \
        if manager else None
    washer = next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == 'iso7089-%s' % thread), None) \
        if manager else None
    nd = loads(_g(nut, 'dims_json', '{}'), {}) if nut is not None else {}
    wd = loads(_g(washer, 'dims_json', '{}'), {}) if washer is not None else {}
    d = float(nd.get('d') or str(thread).lstrip('M'))
    pitch = nd.get('P')
    if pitch is None:
        led.gap('rod pitch', 'no ISO 4032 row iso4032-%s: pitch not read' % thread)
    else:
        led.read('rod pitch', float(pitch), 'mm', 'cited', 'MechPartVariant iso4032-%s dims_json.P' % thread)
    hole_r = (d + k['rod_hole_clear_mm']) / 2
    stick = k['rod_stickout_mm']
    caul = [_B(-cw / 2, cw / 2, -cl_len / 2, cl_len / 2, 0, ch)]
    caul_holes = [dict(kind='cylinder', r=round(hole_r, 4), h=round(ch + 2, 4), origin=[0, round(sy * L / 2, 4), -1],
                       axis=[0, 0, 1]) for sy in (-1, 1)]
    platen = [_B(-X / 2, X / 2, -Y / 2, Y / 2, 0, tp)]
    rod = dict(kind='cylinder', r=round(d / 2, 4), h=round(z_top + ch + 2 * stick, 4), origin=[0, 0, round(-stick, 4)],
               axis=[0, 0, 1])
    geo = dict(n=n, caul=caul, caul_holes=caul_holes, platen=platen, rod=rod, X=X, Y=Y, H=H, thread=thread)
    h = sha(dict(v=MERGE_PRESS_VERSION, k=k, geo=geo))[:12]
    parts = dict(
        caul=dict(spec=dict(kind='cut', base=dict(kind='csg', rows=_rows('mp-caul-%s' % h, caul),
                                                 shape_ref='mp-caul-%s' % h), tool=_fuse(caul_holes)),
                  quantity=2 * n, material=cmat),
        platen=dict(spec=dict(kind='csg', rows=_rows('mp-platen-%s' % h, platen), shape_ref='mp-platen-%s' % h),
                    quantity=2, material=k['platen_material']),
        rod=dict(spec=rod, quantity=2 * n, material=rmat, bought='threaded rod %s, class %s; nut + washer each end'
                 % (thread, cls)))
    placement = dict(caul_x_mm=[round(x, 2) for x in xs], lower_caul_z_mm=0.0, lower_platen_z_mm=ch,
                     stack_z_mm=[ch + tp, ch + tp + H], upper_platen_z_mm=ch + tp + H, upper_caul_z_mm=z_top,
                     rod_y_mm=[round(-L / 2, 2), round(L / 2, 2)])

    # loads
    checks = {}
    F = p * X * Y if p is not None else None
    F_c = F / n if F is not None else None
    F_r = F_c / 2 if F_c is not None else None
    loads_ = dict(pressure_MPa=p, area_mm2=round(X * Y, 1), force_N=None if F is None else round(F, 1),
                  force_tf=None if F is None else round(F / G / 1000, 3), cauls=n, caul_pitch_mm=round(s, 2),
                  per_caul_pair_N=None if F_c is None else round(F_c, 1), per_rod_N=None if F_r is None else round(F_r, 1))

    # rod
    lim = class_limit(str(cls), d)
    if lim.get('ok'):
        led.read('rod limit', lim['limit_pa'] / 1e6, 'MPa', 'cited', lim['source'], prop=lim['quantity'])
    else:
        led.gap('rod limit', lim['why'])
    rod_c = dict(thread=thread, class_=cls, d_mm=d)
    if pitch is not None:
        As = fx.tensile_stress_area(d / 1e3, float(pitch) / 1e3)['value'] * 1e6
        rod_c['stress_area_mm2'] = round(As, 3)
        if F_r is not None:
            rod_c['axial_stress_MPa'] = round(F_r / As, 3)
    mu_th = read_friction(manager, led, 'mu_thread', rmat, rmat, 'mu_kinetic') if manager else \
        led.gap('mu_thread', 'no manager: no friction rows')
    mu_hd = read_friction(manager, led, 'mu_head', rmat, rmat, 'mu_kinetic') if manager else \
        led.gap('mu_head', 'no manager: no friction rows')
    if F_r is None or pitch is None or not lim.get('ok'):
        rod_c['verdict'] = 'unknown'
        rod_c['missing'] = [x for x, v in (('pressure', F_r), ('pitch', pitch), ('rod limit', lim.get('ok'))) if not v]
    elif mu_th is not None:
        tt = fx.check_screw_tension_tightening(F_r, d / 1e3, float(pitch) / 1e3, mu_th, lim['limit_pa'])
        rod_c.update(verdict='passes' if tt['demand'] <= tt['capacity'] else 'fails',
                     tightening_stress_MPa=round(tt['demand'] / 1e6, 3), limit_MPa=round(tt['capacity'] / 1e6, 3),
                     formula=tt['formula'])
    else:
        rod_c.update(verdict='passes' if F_r / As <= lim['limit_pa'] / 1e6 else 'fails', limit_MPa=lim['limit_pa'] / 1e6,
                     note='axial stress only: no thread friction row, so the torsion while tightening is not checked')
    dw, d1 = nd.get('dw'), wd.get('d1_min')
    if F_r is not None and pitch is not None and mu_th is not None and mu_hd is not None and dw and d1:
        dm = fx.mean_bearing_diameter(float(dw) / 1e3, float(d1) / 1e3)['value']
        tq = fx.torque_from_preload(F_r, d / 1e3, float(pitch) / 1e3, mu_th, mu_hd, dm)
        rod_c.update(torque_Nm=round(tq['value'], 3), torque_formula=tq['formula'])
    else:
        rod_c['torque_Nm'] = None
        rod_c['torque_missing'] = [x for x, v in (('pressure', F_r), ('pitch', pitch), ('mu_thread', mu_th),
                                                  ('mu_head', mu_hd), ('nut dw', dw), ('washer d1', d1)) if v is None
                                   or v is False or v == '']
    checks['rod'] = rod_c

    # caul
    E = read_material(manager, led, 'caul', cmat, 'youngsModulus') if manager else led.gap('caul.E', 'no manager')
    fy = read_material(manager, led, 'caul', cmat, 'yieldStrength') if manager else led.gap('caul.fy', 'no manager')
    I = cw * ch ** 3 / 12.0
    if F_c is None or E is None:
        checks['caul'] = dict(verdict='unknown', missing=[x for x, v in (('pressure', F_c), ('E', E)) if v is None],
                              span_mm=round(L, 1), I_mm4=round(I, 1))
    else:
        b = caul_beam(F_c, L, Y, E, I, ch / 2)
        vs = ['passes' if b['delta_mm'] <= k['caul_defl_max_mm'] else 'fails']
        if fy is not None:
            vs.append('passes' if b['sigma_MPa'] <= fy else 'fails')
        I_need = I * b['delta_mm'] / k['caul_defl_max_mm']
        checks['caul'] = dict(verdict=_worst(vs) if fy is not None else (vs[0] if vs[0] == 'fails' else 'unknown'),
                              span_mm=round(L, 1), load_N=round(F_c, 1), I_mm4=round(I, 1),
                              M_Nmm=round(b['M_Nmm'], 1), sigma_MPa=round(b['sigma_MPa'], 2), yield_MPa=fy,
                              delta_mm=round(b['delta_mm'], 4), delta_max_mm=k['caul_defl_max_mm'],
                              I_needed_mm4=round(I_need, 1),
                              h_needed_mm_at_width=round((12 * I_need / cw) ** (1 / 3.0), 1),
                              model='Roark: simply supported, total load spread over the centred stack width')
    # platen
    Ep = read_material(manager, led, 'platen', k['platen_material'], 'youngsModulus') if manager else None
    if p is None or Ep is None:
        checks['platen'] = dict(verdict='unknown', missing=[x for x, v in (('pressure', p), ('E', Ep)) if v is None])
    else:
        dp = 5 * p * s ** 4 / (384.0 * Ep * tp ** 3 / 12.0)
        checks['platen'] = dict(verdict='passes' if dp <= k['platen_defl_max_mm'] else 'fails', pitch_mm=round(s, 1),
                                t_mm=tp, delta_mm=round(dp, 4), delta_max_mm=k['platen_defl_max_mm'],
                                model='unit-width strip simply supported over the caul pitch (ignores continuity)')
    # routes
    mass = F / G if F is not None else None
    routes = dict(
        hand=dict(route='hand screws: tighten the rod nuts in turn',
                  torque_Nm=rod_c.get('torque_Nm'), verdict='unknown',
                  why='hand torque capability is not held (named gap); the torque needed is stated'),
        weights=dict(route='dead weight on the upper platen (no rods)', mass_kg=None if mass is None else round(mass, 1),
                     weights_max_kg=k['weights_max_kg'],
                     verdict='unknown' if mass is None else ('passes' if mass <= k['weights_max_kg'] else 'fails')),
        machine=dict(route='screw press: one screw on a frame driving the upper platen',
                     force_N=None if F is None else round(F, 1), verdict='unknown',
                     why='screw press frame not designed; the force it must supply is stated'))
    verdict = _worst([c['verdict'] for c in checks.values()])
    return dict(ok=True, design='jig:%s' % h, strategy='jig:merge-compression', knob_set='knobs:MERGE-PRESS@' +
                MERGE_PRESS_VERSION, knob_source=k_src, generator_version=MERGE_PRESS_VERSION, parts=parts,
                placement=placement, loads=loads_, checks=checks, routes=routes, verdict=verdict,
                assumed_defaults=assumed, grade=led.grade(), ledger=led.gaps(),
                not_covered=['rod elongation and nut relaxation during the bond (pressure loss over time)',
                             'platen-stack friction', 'the stack\'s own compliance', 'heated-bond thermal effects',
                             'caul lateral-torsional buckling'])
