"""
@module mech.custom.panel_load

mech-panel-load-check and mech-panel-option-study (Dustin 2026-11-29: "we will need to do a load check of the floor
panel"; "we can try different materials for that as well when needed to try and yield the maximum load/shelving we
can. We want to start with making it feasible with as many 3D printed parts first, then we can find alternate
solutions with other parts and materials").

HOW THE PANEL IS HELD is read from the generated geometry and its joints (furniture_units.panel_supports, through
furniture_units.regenerate: the assembly's stored parameters give back the same assembly, nothing is written): the
bodies the panel is captured by (its edge inside a member's box: a slot capture) or rests on (a member touching its
underside), per edge. Two opposite supported edges -> a ONE-WAY STRIP spanning between them; four-edge support only
when the geometry shows it (or as a stated study option with the geometry change it needs).

MECHANICS (closed form only; structural FEM stays in materialsScience). Units N, mm, MPa.
  effective span   L = clear span + a1 + a2, a_i = min(t / 2, bearing_i / 2) - the effective-span convention of
                   EN 1992-1-1 5.3.2.2 used here as a STATED convention (it is a concrete-design rule, not a citation
                   for printed polymers); bearing = the slot engagement (capture) or the rail top width (resting)
  strip            simply supported (the conservative choice for a slot capture or a screwed edge: any edge fixity
                   only lowers moment and sag), beam theory with E (not E / (1 - nu^2): the free side edges make the
                   strip less stiff than cylindrical bending, so E is the conservative side), width b = the panel
                   length along the supports. Uniform load W (N) over the span, w = W / L, central point load P (N):
                     M = w L^2 / 8 + P L / 4                    sigma = M c / I,  I = b t^3 / 12 (or the ribbed
                     delta = 5 w L^4 / (384 E I) + P L^3 / (48 E I)   section by the parallel-axis theorem)
                   (beam_mechanics.rect / combine / m_max / closed_form_deflection)
  edge draw-in     the sagging strip's chord shortens by dL = 1/2 integral (w')^2 dx (numerical, Simpson, from the
                   closed-form slope; uniform load alone: dL = 2176 / 875 delta^2 / L); each edge moves in dL / 2. A
                   captured edge must keep at least the slot lip thickness inside the slot: allowed draw-in =
                   engagement - lip (slot_lip_mm of the member's MechExtrusionSystem row)
  lip / rail bearing   edge reaction R = (W + P) / 2 over the contact: a captured edge bears on the slot lip end
                   (area = b x lip thickness), a resting edge on the rail top (b x bearing); against the rail
                   material's compressive strength in its printed condition (rails print lying: printed-XY)
  four-edge plate  simply supported on four edges, uniform load: Navier double sine series (m, n odd, to 99),
                   D = E t^3 / (12 (1 - nu^2)), centre moments M_x, M_y, sigma = 6 M / t^2 (a point load on the
                   four-edge plate is not evaluated: named)
  screw points     a screwed, resting panel bears on its rails under a downward load: the screws carry no load in
                   bearing (0 N each, reported) and would carry W / n each only if the bearing were lost (reported)
  rail sag         each supporting member carries R as a uniform load over its own length, simply supported:
                   delta = 5 R L_r^3 / (384 E I_min), I_min = the smaller of the profile row's ixx / iyy (the
                   conservative axis), E of the rail material printed-XY. Reported and added to the total sag; the
                   rails' own strength and joints are NOT checked here (mech-shelf-unit-check does shelf beams).

CHECKS (each pass / fail / not-evaluated with demand, capacity, utilisation): bending tension (sigma vs f_t / SF),
bending compression (vs f_c / SF when held), deflection (panel delta vs L / ratio), edge draw-in, bearing. f_t is
the tensile strength in the printed condition (metals: the yield strength; a material holding a flexural strength
uses it); the safety factor SF (default 2.0) and the deflection ratio (default 200, as mech-shelf-unit-check) are
KNOBS, uncited, so every result is at best provisional. ALLOWABLE uniform load: each check scales with the load (the
draw-in with its square), so the allowable is the load at which the first check reaches utilisation 1; the governing
check is named. Self-weight is not included unless include_self_weight='yes' (so a zero load gives zero).

ALWAYS NAMED: creep under sustained load (no creep data held: no long-term rating is given; every number here is a
short-term figure); the rails' own strength and the joints under the floor load (not checked); the slot lip as a
cantilever under an eccentric (rotated-edge) contact (not checked).

FEM CROSS-CHECK: materialsScience.engines.fem_engine.solve_elasticity_2d fixes whole edges (it clamps x and y over an
edge), so a strip simply supported on two LINE supports cannot be expressed directly. The existing
mech-beam-fem-cross-check (beam_strategy_study.beam_fem_cross_check) runs the same beam theory against the engine on a
cantilever; the selftest runs it once at the panel's depth and records the comparison.

AnalysisCall entry points (seeded in mech_cost_stowage_seed):
  panel_load_check(manager, assembly, panel='bottom', load_kg=0, point_kg=0, material='', condition='',
                   thickness_mm=0, supports='', span_mm=0, ribs_json='', joist_json='', safety_factor=2.0,
                   deflection_ratio=200, include_self_weight='no')
  panel_option_study(manager, assembly, panel='bottom', masses_kg_json='[]', options_json='', ...)
"""
import json
import math

from mech.custom import beam_mechanics as bm
from mech.custom.library_rows import _all, _g

G = 9.80665                         # standard gravity (m/s^2), the defined value (CGPM 1901)
PRINTED = ('pla', 'petg', 'abs', 'asa', 'pa6-gf30')
SHEET = ('aluminium-6061-t6', 'aluminium-6063', 'steel-s235', 'stainless-304', 'carbon-steel', 'birch-plywood',
         'mdf', 'polycarbonate-bpa', 'pvc', 'polypropylene', 'acrylic', 'pmma', 'hdpe')
KNOB_WHY = dict(safety_factor='stated safety factor on the short-term strength (knob, uncited)',
                deflection_ratio='deflection limit = span / ratio (knob, uncited; mech-shelf-unit-check uses 200)')


def _f(x, nd=6):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if math.isinf(x) or math.isnan(x):
        return None
    return round(x, nd)


def _jl(text, default):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def _ductile(manager, material):
    from materialsScience import material_view as mv
    v = mv.view(manager, material, sections=[])
    return 'metal' in ('%s %s' % (v.get('kind') or '', v.get('category') or '')).lower() if v.get('ok') else False


def read_panel_material(manager, led, material, condition):
    """E, strengths, nu, density of the panel material (MPa, g/mm^3) with the rule used, every value in the ledger."""
    from mech.custom.beam_strategy_study import read_material
    from materialsScience import material_view as mv
    if mv.resolve(manager, material) is None:
        led.gap('panel.material', 'no material row held for %r' % material)
        return None
    E = read_material(manager, led, 'panel', material, 'youngsModulus', condition)
    nu = read_material(manager, led, 'panel', material, 'poissonsRatio', condition, required=False)
    rho = read_material(manager, led, 'panel', material, 'density', condition, required=False)
    if _ductile(manager, material):
        ft = read_material(manager, led, 'panel', material, 'yieldStrength', condition)
        fc, rule = ft, 'metal: the yield strength for tension and compression'
    else:
        fl = mv.value(manager, material, 'flexuralStrength', condition=condition)
        if fl and fl.get('value') is not None:
            ft = read_material(manager, led, 'panel', material, 'flexuralStrength', condition)
            fc, rule = ft, 'the flexural strength (a bending strength) for both faces'
        else:
            ft = read_material(manager, led, 'panel', material, 'tensileStrength', condition)
            fc = read_material(manager, led, 'panel', material, 'compressiveStrength', condition, required=False)
            rule = 'tensile strength (tension face), compressive strength (compression face) when held'
    return dict(material=material, condition=condition, E=E, nu=nu, rho=rho, ft=ft, fc=fc, rule=rule)


def _simpson(f, a, b, n=400):
    h = (b - a) / n
    s = f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n))
    return s * h / 3.0


def strip(E, sec, L, W, P):
    """One-way simply supported strip: section sec (beam_mechanics shape: I, y_c, y_bot, y_top), span L, uniform
    total W (N), central point P (N). -> M, delta, sigma_t, sigma_c, theta_end, draw-in per edge."""
    I = sec['I']
    EI = E * I
    w = W / L
    M = bm.m_max(L, dict(kind='udl', w=w)) + bm.m_max(L, dict(kind='point-mid', P=P))
    d = bm.closed_form_deflection(L, dict(kind='udl', w=w), EI) + bm.closed_form_deflection(L, dict(kind='point-mid',
                                                                                                    P=P), EI)
    ct, cc = sec['y_c'] - sec['y_bot'], sec['y_top'] - sec['y_c']

    def slope(x):
        s = w / (24.0 * EI) * (L ** 3 - 6 * L * x ** 2 + 4 * x ** 3)
        xx = x if x <= L / 2 else L - x
        sp = P / (16.0 * EI) * (L ** 2 - 4 * xx ** 2)
        return s + (sp if x <= L / 2 else -sp)
    dL = 0.5 * _simpson(lambda x: slope(x) ** 2, 0.0, L)
    return dict(M=M, delta=d, sigma_t=M * ct / I, sigma_c=M * cc / I, theta=w * L ** 3 / (24 * EI) + P * L ** 2 /
                (16 * EI), drawin_total=dL, drawin_edge=dL / 2.0, c_t=ct, c_c=cc, I=I, EI=EI,
                formula='M = w L^2/8 + P L/4 = %.4g N mm; delta = 5 w L^4/(384 E I) + P L^3/(48 E I) = %.5g mm; '
                        'sigma = M c / I (c_t %.3g, c_c %.3g, I %.6g mm^4)' % (M, d, ct, cc, I))


def plate4(E, nu, t, a, b, q, terms=99):
    """Simply supported rectangular plate a x b under uniform q (MPa): Navier series. -> w_max, Mx, My, sigma."""
    D = E * t ** 3 / (12.0 * (1 - nu ** 2))
    w = Mx = My = 0.0
    for m in range(1, terms + 1, 2):
        for n in range(1, terms + 1, 2):
            sm, sn = math.sin(m * math.pi / 2), math.sin(n * math.pi / 2)
            den = m * n * ((m / a) ** 2 + (n / b) ** 2) ** 2
            w += sm * sn / den
            Mx += sm * sn * ((m / a) ** 2 + nu * (n / b) ** 2) / den
            My += sm * sn * ((n / b) ** 2 + nu * (m / a) ** 2) / den
    k = 16.0 * q / (math.pi ** 6 * D)
    w *= k
    Mx *= k * D * math.pi ** 2
    My *= k * D * math.pi ** 2
    M = max(Mx, My)
    return dict(delta=w, Mx=Mx, My=My, M=M, sigma=6.0 * M / t ** 2, D=D,
                formula='Navier: w = 16 q / (pi^6 D) sum sin sin / (m n ((m/a)^2 + (n/b)^2)^2), m, n odd to %d; '
                        'D = E t^3 / (12 (1 - nu^2)) = %.5g N mm; sigma = 6 M / t^2' % (terms, D))


def _check(name, demand, capacity, exp=1, units='MPa', formula='', missing=''):
    if demand is None or capacity is None:
        return dict(check=name, status='not-evaluated', demand=_f(demand, 5), capacity=None, utilisation=None,
                    exponent=exp, units=units, formula=formula, missing=missing or 'capacity')
    u = demand / capacity if capacity > 0 else float('inf')
    return dict(check=name, status='pass' if u <= 1.0 + 1e-12 else 'fail', demand=_f(demand, 5),
                capacity=_f(capacity, 5), utilisation=_f(u, 5), utilisation_raw=u, exponent=exp, units=units,
                formula=formula, missing='')


def context(manager, assembly, panel='bottom'):
    from mech.custom.furniture_units import regenerate
    res = regenerate(manager, assembly)
    if not res.get('ok'):
        return None, res.get('error')
    sups = (res.get('layout') or {}).get('panel_supports') or {}
    sup = sups.get(panel) or sups.get(str(panel).replace('panel-', ''))
    if sup is None:
        return None, 'assembly %s has no panel %r with supports (held: %s)' % (assembly, panel, ', '.join(sorted(sups)))
    return dict(result=res, supports=sup), ''


def _rail_inputs(manager, led, sup):
    """(E printed-XY, I_min, length, material, profile) of each supporting member, or gaps."""
    from mech.custom.beam_strategy_study import read_material
    out = []
    for s in sup['supports']:
        mbr = s.get('member')
        if not mbr:
            continue
        prow = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == mbr['profile']), None)
        ixx = float(_g(prow, 'ixx_mm4') or -1) if prow is not None else -1
        iyy = float(_g(prow, 'iyy_mm4') or -1) if prow is not None else -1
        I = min(x for x in (ixx, iyy) if x > 0) if max(ixx, iyy) > 0 else None
        if I is None:
            led.gap('rail.%s.I' % s['body'], 'profile %s holds no ixx / iyy' % mbr['profile'], required=False)
        E = read_material(manager, led, 'rail', mbr['material'], 'youngsModulus', 'printed-XY', required=False)
        fc = read_material(manager, led, 'rail', mbr['material'], 'compressiveStrength', 'printed-XY', required=False)
        out.append(dict(body=s['body'], kind=s['kind'], edges=s['edges'], profile=mbr['profile'],
                        length=mbr['length_mm'], material=mbr['material'], E=E, I=I, fc=fc, slot=s.get('slot'),
                        bearing=None))
    return out


def evaluate(manager, sup, load_kg=0.0, point_kg=0.0, material='', condition='', thickness_mm=0.0, supports='',
             span_mm=0.0, ribs=None, joist=None, safety_factor=2.0, deflection_ratio=200.0, self_weight=False,
             led=None):
    """The check on a supports description (from context()) with overrides; pure apart from reading values.
    A RIBBED panel held on four edges: the four-edge plate is checked plain (ribs ignored) and the ribbed section as a
    one-way strip (two edges ignored); each ignores something that only helps, so each is a lower bound, and the
    higher of the two allowables is reported (both kept in `bounds`)."""
    a = _evaluate(manager, sup, load_kg, point_kg, material, condition, thickness_mm, supports, span_mm, ribs, joist,
                  safety_factor, deflection_ratio, self_weight, led)
    has_ribs = bool(ribs) or (ribs is None and sup.get('ribs'))
    if a.get('mode') != 'four-edge' or not has_ribs or supports == 'one-way' or a.get('status') != 'evaluated':
        return a
    b_ = _evaluate(manager, sup, load_kg, point_kg, material, condition, thickness_mm, 'one-way', span_mm, ribs, joist,
                   safety_factor, deflection_ratio, self_weight, None)
    if b_.get('status') != 'evaluated':
        return a
    best = b_ if (b_.get('allowable_udl_kg') or 0) > (a.get('allowable_udl_kg') or 0) else a
    best = dict(best, bounds=dict(four_edge_plain_kg=a.get('allowable_udl_kg'),
                                  one_way_ribbed_kg=b_.get('allowable_udl_kg'),
                                  rule='ribbed panel on four edges: the higher of two lower bounds (plain four-edge '
                                       'plate; ribbed one-way strip)'))
    return best


def _evaluate(manager, sup, load_kg=0.0, point_kg=0.0, material='', condition='', thickness_mm=0.0, supports='',
              span_mm=0.0, ribs=None, joist=None, safety_factor=2.0, deflection_ratio=200.0, self_weight=False,
              led=None):
    from mech.custom.beam_strategy_study import Ledger
    led = led or Ledger()
    size = list(sup.get('size_mm') or [0, 0, 0])
    t0 = float(size[2])
    t = float(thickness_mm) if thickness_mm and float(thickness_mm) > 0 else t0
    material = str(material or sup.get('material') or '').strip()
    condition = str(condition if condition not in (None,) else '').strip()
    if not condition and material in PRINTED and not _ductile(manager, material):
        condition = 'printed-XY'
    SF = led.knob('safety_factor', float(safety_factor), '-', KNOB_WHY['safety_factor'])
    ratio = led.knob('deflection_ratio', float(deflection_ratio), '-', KNOB_WHY['deflection_ratio'])
    led.knob('effective_span', 'clear + min(t/2, bearing/2) per side', '', 'EN 1992-1-1 5.3.2.2 convention, stated')
    mat = read_panel_material(manager, led, material, condition)
    mode = sup.get('mode', '')
    if supports == 'four-edge':
        mode = 'four-edge'
    elif supports == 'one-way' and mode == 'four-edge':
        mode = 'one-way along %s' % ('y' if 'y' in sup['spans'] else 'x')
    W = float(load_kg or 0) * G
    P = float(point_kg or 0) * G
    out = dict(material=material, condition=condition, thickness_mm=t, generated_thickness_mm=t0, mode=mode,
               load_kg=float(load_kg or 0), point_kg=float(point_kg or 0), checks=[], notes=[])
    gaps_always = ['creep under sustained load: no creep data held, so no long-term load rating is given (every '
                   'figure here is short-term)',
                   'the supporting rails\' own strength and their joints under the floor load are not checked here '
                   '(their sag is added; mech-shelf-unit-check checks shelf beams)',
                   'the slot lip as a cantilever under an eccentric (rotated-edge) contact is not checked']
    if mat is None or mat['E'] is None or mat['ft'] is None:
        out.update(status='not-evaluated', missing=['%s (%s)' % (k, v['why']) for k, v in led.entries.items()
                                                    if v['kind'] == 'gap' and v['required']], grade='invalid', gaps=led.gaps(),
                   always=gaps_always, allowable_udl_kg=None, governing=None)
        return out
    E = mat['E']
    span_ax = 'y' if 'y' in sup['spans'] else ('x' if 'x' in sup['spans'] else None)
    if span_ax is None and mode != 'four-edge':
        out.update(status='not-evaluated', missing=['the panel has no two opposite supported edges'], grade='invalid',
                   gaps=led.gaps(), always=gaps_always, allowable_udl_kg=None, governing=None)
        return out
    sp = sup['spans'][span_ax]
    clear = float(span_mm) if span_mm and float(span_mm) > 0 else sp['clear_span_mm']
    bearing = sp['bearing_mm']
    L = clear + 2 * min(t / 2.0, bearing / 2.0)
    b = sp['strip_width_mm']
    if ribs is None and sup.get('ribs'):          # ribs generated in the panel recipe (read from the geometry)
        gr = sup['ribs']
        ribs = dict(count=gr['count'], width_mm=gr['width_mm'], height_mm=gr['height_mm'], from_geometry=True)
    gj = next((sup['spans'][a_] for a_ in (span_ax, 'x', 'y') if a_ in sup['spans']
               and sup['spans'][a_].get('interior_supports')), None)
    if joist is None and gj is not None and not (span_mm and float(span_mm) > 0):
        joist = joist_from_geometry(gj)
    inner_bodies = {j['body'] for a_ in sup['spans'].values() for j in a_.get('interior_supports') or []}
    rails = [x for x in _rail_inputs(manager, led, sup) if x['body'] not in inner_bodies]
    kind = rails[0]['kind'] if rails else ''
    # section
    sec = bm.rect(b, t, 0.0, label='panel %g x %g' % (b, t))
    rib_mass_mm3 = 0.0
    if ribs:
        n, rw, rh = int(ribs['count']), float(ribs['width_mm']), float(ribs['height_mm'])
        room = sup.get('room_below_mm')
        if room is not None and rh > room + 1e-9 and not ribs.get('from_geometry'):
            out.update(status='refused', missing=['ribs %g mm deep do not fit the %g mm room under the panel' % (
                rh, room)], grade='invalid', gaps=led.gaps(), always=gaps_always, allowable_udl_kg=None,
                governing=None)
            return out
        sec = bm.combine([bm.rect(b, t, rh, label='panel'), ] + [bm.rect(rw, rh, 0.0, label='rib')] * n,
                         label='panel + %d ribs %g x %g' % (n, rw, rh))
        rib_mass_mm3 = n * rw * rh * clear
        out['ribs'] = dict(count=n, width_mm=rw, height_mm=rh, room_below_mm=room, length_mm=clear,
                           note='ribs run along the span between the supports, printed with the panel (lying, ribs '
                                'up); the edges stay plain to enter the slot / rest on the rail')
    sw_N = 0.0
    vol = size[0] * size[1] * t + rib_mass_mm3 if size[0] else b * (clear + 2 * bearing) * t
    mass_g = vol * mat['rho'] if mat['rho'] is not None else None
    if self_weight and mass_g is not None:
        sw_N = mass_g / 1000.0 * G
    out['panel_mass_g'] = _f(mass_g, 3)
    out['section'] = dict(I_mm4=_f(sec['I'], 3), y_na_mm=_f(sec['y_c'], 4), depth_mm=_f(sec['y_top'] - sec['y_bot'], 4),
                          formula=sec.get('formula', ''))
    out['span'] = dict(axis=span_ax, clear_mm=clear, bearing_mm=bearing, effective_mm=_f(L, 4), strip_width_mm=b,
                       rule='L = clear %g + 2 x min(t/2 = %g, bearing/2 = %g) = %g' % (clear, t / 2, bearing / 2, L),
                       support_kind=kind)

    def run(Wn, Pn):
        """-> (results dict, checks list) at uniform Wn, point Pn (N)."""
        res, ch = {}, []
        if mode == 'four-edge':
            ax = 'x' if span_ax == 'y' else 'y'
            other = sup['spans'].get(ax) or dict(clear_span_mm=size[0] - 2 * bearing if span_ax == 'y' else
                                                 size[1] - 2 * bearing)
            a2 = (float(other.get('clear_span_mm')) if other.get('clear_span_mm') else b) + 2 * min(t / 2, bearing / 2)
            if mat['nu'] is None:
                return dict(missing='poissonsRatio'), [
                    _check('bending (four-edge plate)', None, None, missing='%s poissonsRatio' % material)]
            q = Wn / (L * a2)
            r = plate4(E, mat['nu'], t, a2, L, q)
            res.update(delta=r['delta'], M=r['M'], sigma_t=r['sigma'], sigma_c=r['sigma'], plate=dict(
                a_mm=_f(a2, 4), b_mm=_f(L, 4), Mx=_f(r['Mx'], 5), My=_f(r['My'], 5), formula=r['formula']))
            ch.append(_check('bending tension', r['sigma'], mat['ft'] / SF, formula=mat['rule']))
            ch.append(_check('bending compression', r['sigma'], mat['fc'] / SF if mat['fc'] else None,
                             formula=mat['rule'], missing='%s compressive strength (%s)' % (material, condition)))
            ch.append(_check('deflection', r['delta'], min(L, a2) / ratio, units='mm',
                             formula='plate centre deflection vs short span / ratio'))
            if Pn > 0:
                ch.append(_check('point load on the four-edge plate', None, None, missing='not evaluated (series for '
                                 'a point load moment is singular at the load)'))
            ch.append(_check('edge draw-in', None, None, exp=2, units='mm', missing='not evaluated for four-edge '
                             'support'))
            Rb = Wn / 2.0
        else:
            r = strip(E, sec, L, Wn, Pn)
            res.update(delta=r['delta'], M=r['M'], sigma_t=r['sigma_t'], sigma_c=r['sigma_c'], theta_rad=r['theta'],
                       drawin_edge=r['drawin_edge'], formula=r['formula'])
            ch.append(_check('bending tension', r['sigma_t'], mat['ft'] / SF,
                             formula='sigma = M c_t / I vs f_t / SF (%s)' % mat['rule']))
            ch.append(_check('bending compression', r['sigma_c'], mat['fc'] / SF if mat['fc'] else None,
                             formula='sigma = M c_c / I vs f_c / SF',
                             missing='%s compressive strength (%s)' % (material, condition)))
            ch.append(_check('deflection', r['delta'], L / ratio, units='mm',
                             formula='delta vs L / ratio = %.4g / %g' % (L, ratio)))
            if kind == 'slot-capture':
                lips = [x['slot']['slot_lip_mm'] for x in rails if x.get('slot')]
                lip = max(lips) if lips else None
                allowed = bearing - lip if lip is not None else None
                ch.append(_check('edge draw-in', r['drawin_edge'], allowed, exp=2, units='mm',
                                 formula='dL/2 = 1/4 int (w\')^2 dx vs engagement %g - lip %s' % (bearing, lip),
                                 missing='slot lip thickness (no MechExtrusionSystem row)'))
            Rb = (Wn + Pn) / 2.0
        # bearing at each support edge
        for x in rails:
            if x['kind'] == 'slot-capture':
                lip = (x.get('slot') or {}).get('slot_lip_mm')
                area = b * lip if lip else None
                where = 'slot lip end (%s x %s mm)' % (b, lip)
            else:
                area = b * bearing
                where = 'rail top (%g x %g mm)' % (b, bearing)
            ch.append(_check('bearing on %s (%s)' % (x['body'], where), Rb / area if area else None,
                             x['fc'] / SF if x['fc'] else None,
                             formula='R / A vs rail f_c (printed-XY) / SF',
                             missing='%s compressive strength (printed-XY)' % x['material']))
        # rail sag (information, added to the total)
        rs = [5.0 * (Rb / x['length']) * x['length'] ** 4 / (384.0 * x['E'] * x['I']) for x in rails
              if x['E'] and x['I']]
        res['rail_sag_mm'] = max(rs) if rs else None
        res['total_sag_mm'] = res['delta'] + (res['rail_sag_mm'] or 0.0)
        res['edge_reaction_N'] = Rb
        return res, ch

    W_tot = W + sw_N
    res, checks = run(W_tot, P)
    # joist(s) under the panel (an added printed joist at mid-span, or the generated support joists): the panel part is
    # the plain check at the sub-span; each joist carries the largest interior reaction of the continuous strip
    if joist:
        jp = joist_props(manager, led, joist, mat, material, condition)
        jw, jh, Lj = jp['width_mm'], jp['height_mm'], float(joist.get('length_mm') or b)
        Rj = jp['coef'] * (W_tot + P)
        dj = bm.closed_form_deflection(Lj, dict(kind='udl', w=Rj / Lj), jp['E'] * jp['I'])
        Mj = bm.m_max(Lj, dict(kind='udl', w=Rj / Lj))
        sj = Mj * jp['c'] / jp['I']
        checks.append(_check('joist bending tension', sj, jp['ft'] / SF if jp['ft'] else None,
                             formula='joist M c / I, M = R_j L_j / 8, R_j = %.4g (W + P) (%s)' % (jp['coef'],
                                                                                                jp['coef_rule'])))
        checks.append(_check('joist bending compression', sj, jp['fc'] / SF if jp['fc'] else None,
                             missing='%s compressive strength (%s)' % (jp['material'], jp['condition'])))
        checks.append(_check('joist deflection', dj, Lj / ratio, units='mm', formula='5 w L^4 / (384 E I) vs L / ratio'))
        res['joist'] = dict(width_mm=jw, height_mm=jh, length_mm=Lj, reaction_N=_f(Rj, 4), delta_mm=_f(dj, 5),
                            sigma_mpa=_f(sj, 4), material=jp['material'], condition=jp['condition'],
                            I_mm4=_f(jp['I'], 3), E_mpa=_f(jp['E'], 2), count=jp['count'], section=jp['section'],
                            coefficient=jp['coef'], note=joist.get('note', ''))
        res['total_sag_mm'] = res['total_sag_mm'] + dj
        if jp.get('mass_g') is not None:
            out['joist_mass_g'] = _f(jp['mass_g'] * jp['count'], 3)
        elif mass_g is not None and mat['rho'] is not None:
            out['joist_mass_g'] = _f(jw * jh * Lj * mat['rho'], 3)
    # allowable uniform load: the unit-load utilisation of each check, scaled
    unit_res, unit_checks = run(G, 0.0)
    if joist:
        Rj1 = jp['coef'] * G
        dj1 = bm.closed_form_deflection(Lj, dict(kind='udl', w=Rj1 / Lj), jp['E'] * jp['I'])
        sj1 = bm.m_max(Lj, dict(kind='udl', w=Rj1 / Lj)) * jp['c'] / jp['I']
        unit_checks += [_check('joist bending tension', sj1, jp['ft'] / SF if jp['ft'] else None),
                        _check('joist bending compression', sj1, jp['fc'] / SF if jp['fc'] else None),
                        _check('joist deflection', dj1, Lj / ratio, units='mm')]
    allow, gov = None, None
    per = []
    for c in unit_checks:
        if c['status'] == 'not-evaluated' or not c.get('utilisation_raw'):
            continue
        a = (1.0 / c['utilisation_raw']) ** (1.0 / c['exponent'])
        per.append(dict(check=c['check'], allowable_kg=_f(a, 4)))
        if allow is None or a < allow:
            allow, gov = a, c['check']
    strength = [x['allowable_kg'] for x in per if 'deflection' not in x['check']]
    out['allowable_strength_kg'] = min(strength) if strength else None
    out['allowable_strength_note'] = ('the allowable by the strength, draw-in and bearing checks alone (the deflection '
                                      'limit is a knob: L / %g)' % ratio)
    if self_weight and mass_g is not None and allow is not None:
        allow = max(0.0, allow - mass_g / 1000.0)
        out['notes'].append('allowable reduced by the panel self-weight %.1f g' % mass_g)
    out.update(status='evaluated', results={k: (_f(v, 6) if isinstance(v, float) else v) for k, v in res.items()},
               checks=checks, allowable_udl_kg=_f(allow, 4), governing=gov, allowable_by_check=per,
               verdict='pass' if all(c['status'] != 'fail' for c in checks) else 'fail',
               not_evaluated=[c['check'] + ': ' + c['missing'] for c in checks if c['status'] == 'not-evaluated'],
               material_values=dict(E_mpa=_f(E, 2), ft_mpa=_f(mat['ft'], 3), fc_mpa=_f(mat['fc'], 3),
                                    nu=mat['nu'], rho_g_mm3=mat['rho'], rule=mat['rule']),
               screws=None, gaps=led.gaps(), grade=led.grade(), always=gaps_always,
               ledger={k: v for k, v in led.entries.items()})
    screws = [j for j in sup.get('joints') or [] if j['fasteners']]
    if screws:
        out['screws'] = dict(count=len(screws), each_in_bearing_N=0.0,
                             each_if_bearing_lost_N=_f((W_tot + P) / len(screws), 4),
                             note='the panel bears on its rails under a downward load, so the screws carry nothing; '
                                  'W / n each only if the bearing were lost (an uplift or a loose rail)')
    return out


def continuous_reactions(n_spans):
    """Support reactions of a strip continuous over n_spans equal spans l under a uniform w, simply supported at the
    ends, as fractions of the total load W = n w l: the three-moment equation M_(i-1) + 4 M_i + M_(i+1) = -w l^2 / 2
    (M_0 = M_n = 0), then R_i = w l + (M_(i-1) - 2 M_i + M_(i+1)) / l. Two spans: 0.1875, 0.625, 0.1875."""
    n = int(n_spans)
    if n <= 1:
        return [0.5, 0.5]
    m = n - 1                                        # interior moments, in units of w l^2 (Thomas algorithm)
    a, bb, c, d = [1.0] * m, [4.0] * m, [1.0] * m, [-0.5] * m
    for i in range(1, m):
        f = a[i] / bb[i - 1]
        bb[i] -= f * c[i - 1]
        d[i] -= f * d[i - 1]
    M = [0.0] * m
    M[-1] = d[-1] / bb[-1]
    for i in range(m - 2, -1, -1):
        M[i] = (d[i] - c[i] * M[i + 1]) / bb[i]
    Mf = [0.0] + M + [0.0]
    R = [0.5 + Mf[1]] + [1.0 + Mf[i - 1] - 2 * Mf[i] + Mf[i + 1] for i in range(1, n)] + [0.5 + Mf[n - 1]]
    return [r / n for r in R]


#: the generators' default support joist profile (furniture_units.SLOPED_POST)
JOIST_PROFILE = '30-4-sloped'
#: four-slot lattice profiles are printed STANDING (the beam axis along the machine Z), the flat rail lying flat
STANDING_PROFILES = ('30-4', '30-4-sloped')


def joist_from_geometry(sp):
    """The joist description of the generated support joists under a panel (panel_supports interior_supports)."""
    inner = sp['interior_supports']
    mb = inner[0].get('member') or {}
    w = inner[0]['at_mm'][1] - inner[0]['at_mm'][0]
    return dict(profile=mb.get('profile'), material=mb.get('material'), length_mm=mb.get('length_mm'),
                width_mm=w, count=len(inner), from_geometry=True,
                note='%d generated support joist(s) %s (%s), read from the geometry' % (
                    len(inner), mb.get('profile'), ', '.join(j['body'] for j in inner)))


def joist_props(manager, led, joist, mat, material, condition):
    """Section, material and reaction coefficient of a joist description: a solid bar width x height in the panel
    material (the study's added joist), or a profile member (`profile`: its MechExtrusionProfile ixx about the
    horizontal axis, c = height / 2, E and strengths of its own material, printed-Z for a four-slot profile printed
    standing, else printed-XY); count joists at equal spacing -> the largest interior reaction coefficient."""
    from mech.custom.beam_strategy_study import read_material
    n = int(joist.get('count') or 1)
    co = continuous_reactions(n + 1)
    coef = max(co[1:-1])
    rule = 'the largest interior reaction of a strip continuous over %d equal spans (three-moment equation)' % (n + 1)
    if joist.get('profile'):
        prow = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == joist['profile']), None)
        if prow is None:
            raise ValueError('joist profile %r has no MechExtrusionProfile row' % joist['profile'])
        I = float(_g(prow, 'ixx_mm4') or -1)
        h = float(_g(prow, 'height_mm') or -1)
        jm = joist.get('material') or material
        cond = joist.get('condition') or ('printed-Z' if joist['profile'] in STANDING_PROFILES else 'printed-XY')
        E = read_material(manager, led, 'joist', jm, 'youngsModulus', cond)
        ft = read_material(manager, led, 'joist', jm, 'tensileStrength', cond)
        fc = read_material(manager, led, 'joist', jm, 'compressiveStrength', cond, required=False)
        rho = read_material(manager, led, 'joist', jm, 'density', cond, required=False)
        area = float(_g(prow, 'area_mm2') or -1)
        return dict(I=I, c=h / 2.0, E=E, ft=ft, fc=fc, coef=coef, coef_rule=rule, count=n, material=jm,
                    condition=cond, width_mm=float(_g(prow, 'width_mm') or -1), height_mm=h,
                    section='profile %s ixx %.6g mm^4' % (joist['profile'], I),
                    mass_g=area * float(joist.get('length_mm') or 0) * rho if (rho and area > 0) else None)
    jw, jh = float(joist['width_mm']), float(joist['height_mm'])
    sec = bm.rect(jw, jh, 0.0, label='joist %g x %g' % (jw, jh))
    return dict(I=sec['I'], c=jh / 2.0, E=mat['E'], ft=mat['ft'], fc=mat['fc'], coef=coef, coef_rule=rule, count=n,
                material=material, condition=condition, width_mm=jw, height_mm=jh,
                section='solid bar %g x %g (panel material)' % (jw, jh), mass_g=None)


def panel_load_check(manager, assembly='', panel='bottom', load_kg=0.0, point_kg=0.0, material='', condition='',
                     thickness_mm=0.0, supports='', span_mm=0.0, ribs_json='', joist_json='', safety_factor=2.0,
                     deflection_ratio=200.0, include_self_weight='no', **_):
    """mech-panel-load-check (module doc)."""
    panel = str(panel or 'bottom').strip()
    per_panel = None
    if panel == 'governing':
        # every load-bearing panel of the design (the cubby's bottom, every shelf tile) checked as generated; the one
        # with the lowest allowable uniform load is the one reported (ties: the first by name)
        from mech.custom.furniture_units import regenerate
        res = regenerate(manager, str(assembly or '').strip())
        if not res.get('ok'):
            return dict(ok=False, status=404, knob='assembly', error=res.get('error'))
        sups = (res.get('layout') or {}).get('panel_supports') or {}
        names = [k for k in sorted(sups) if k.startswith('tile-')] or [k for k in ('bottom',) if k in sups]
        per_panel = []
        for k in names:
            r = evaluate(manager, sups[k], 0.0, 0.0, material, condition, float(thickness_mm or 0),
                         str(supports or '').strip(), float(span_mm or 0), _jl(ribs_json, None), _jl(joist_json, None),
                         float(safety_factor), float(deflection_ratio))
            per_panel.append(dict(panel=k, allowable_kg=r.get('allowable_udl_kg'), governing=r.get('governing'),
                                  mode=r.get('mode')))
        ev = [x for x in per_panel if x['allowable_kg'] is not None]
        if not ev:
            return dict(ok=False, status=422, knob='panel', error='no panel of %s could be evaluated' % assembly,
                        per_panel=per_panel)
        panel = min(ev, key=lambda x: (x['allowable_kg'], x['panel']))['panel']
        ctx = dict(result=res, supports=sups[panel])
    else:
        ctx, err = context(manager, str(assembly or '').strip(), panel)
        if ctx is None:
            return dict(ok=False, status=404, knob='assembly / panel', error=err)
    try:
        out = evaluate(manager, ctx['supports'], float(load_kg or 0), float(point_kg or 0), material, condition,
                       float(thickness_mm or 0), str(supports or '').strip(), float(span_mm or 0),
                       _jl(ribs_json, None), _jl(joist_json, None), float(safety_factor), float(deflection_ratio),
                       str(include_self_weight).lower() in ('yes', 'true', '1'))
    except (TypeError, ValueError, KeyError) as e:
        return dict(ok=False, status=400, knob='parameters', error=str(e))
    sup = ctx['supports']
    if per_panel is not None:
        out['per_panel'] = per_panel
        out['governing_panel'] = panel
    out.update(ok=True, assembly=assembly, panel=panel, supports=dict(
        mode=sup['mode'], spans=sup['spans'], supported_edges=sup['supported_edges'],
        bodies=[(s['body'], s['kind'], s['edges']) for s in sup['supports']], joints=sup['joints'],
        room_below_mm=sup.get('room_below_mm')))
    if out.get('status') == 'evaluated':
        out['words'] = ('%s %s: %s %g mm (%s), %s; at %g kg uniform%s: sag %.3f mm (+ rail %.3f), %s; allowable '
                        'uniform load %.2f kg (governed by %s); grade %s; creep not rated (no data)' % (
                            assembly, panel, out['material'], out['thickness_mm'], out['condition'] or 'unconditioned',
                            out['mode'], out['load_kg'], ' + %g kg at the centre' % out['point_kg']
                            if out['point_kg'] else '', out['results']['delta'], out['results']['rail_sag_mm'] or 0,
                            out['verdict'], out['allowable_udl_kg'] or 0, out['governing'], out['grade']))
    else:
        out['words'] = '%s %s: not evaluated (%s)' % (assembly, panel, '; '.join(out.get('missing') or []))
    return out


# ---- the option study --------------------------------------------------------------------------------------------

def _hours(manager, material, mass_g, capability='', knobs=None):
    """Printed hours of mass_g by mech-bom-cost's print_rate lookup (device rate in the limit group `rate` -> the
    rate_g_per_h_json knob -> the stated default 8 g/h, level 'default'): a separate time account, never money.
    -> (hours or None, basis dict)."""
    from mech.custom.bom_cost import print_rate, time_display
    if mass_g is None:
        return None, dict(missing='mass undetermined')
    rate, level, basis = print_rate(manager, material, capability, knobs or {})
    if not rate:
        return None, dict(missing='no rate')
    grade = 'valid' if level == 'device' and basis.get('basis') in ('cited', 'measured') else 'provisional'
    return round(mass_g / rate, 4), dict(rate_g_per_h=rate, level=level, grade=grade, capability=capability,
                                         formula='%.3f g / %g g/h' % (mass_g, rate),
                                         display=time_display(mass_g / rate), **basis)


def _cost(manager, material, mass_g):
    from mech.custom.bom_cost import best_price
    if mass_g is None:
        return None, 'mass undetermined'
    pv, _alts, why = best_price(manager, 'filament-%s' % material, 'kg')
    if pv is None:
        return None, 'no feedstock price (%s)' % why
    return dict(cost=round(mass_g / 1000.0 * pv['unit_price'], 4), currency=pv['currency'], citation=pv['citation'],
                is_estimate=pv['is_estimate'], basis='solid mass x %s %.2f/kg (feedstock only)' % (
                    pv['currency'], pv['unit_price'])), ''


def screw_note(manager, sup, t):
    """For a panel screwed through into T-nuts in its rails' slots: the ISO 7380-1 length the generator's rule picks
    (furniture_units.Builder.screw_for: L in [t + nut depth, t + slot depth]), or the design change when none is held."""
    from mech.custom.beam_splice import nut_for_face
    from mech.custom.frame_brackets import screw_head
    mb = next((s['member'] for s in sup['supports'] if s.get('member')), None)
    prow = next((r for r in _all(manager, 'MechExtrusionProfile') if mb and _g(r, 'name') == mb['profile']), None)
    sysname = _g(prow, 'system_ref', '') if prow is not None else ''
    fit, _p, sysd = nut_for_face(manager, sysname) if sysname else (None, None, None)
    if not fit or not sysd:
        return 'screw length not checked (no T-nut fit for the rail slot)'
    lo = t + fit.get('screw_min_depth_mm', sysd['slot_lip_mm'] + fit['body_mm'][1])
    hi = t + sysd['slot_depth_mm']
    head = screw_head(manager, fit['thread'], joint_kind='panel-to-rail') or {}
    std = head.get('standard', 'screw')
    L = next((x for x in head.get('lengths', []) if lo - 1e-9 <= x <= hi + 1e-9), None)
    if L is None:
        return ('DESIGN CHANGE: no held ' + std + ' %s length in [%g, %g] for a %g mm panel: the generator would write '
                'these joints invalid (a counterbored hole or another screw is needed)' % (fit['thread'], lo, hi, t))
    return 'screws become %s %sx%g (L in [%g, %g])' % (std, fit['thread'], L, lo, hi)


def default_options(manager, sup):
    """The study's option list for one panel (module doc of panel_option_study)."""
    from materialsScience import material_view as mv
    t0 = float(sup['size_mm'][2])
    capture = any(s['kind'] == 'slot-capture' for s in sup['supports'])
    opts = []
    if capture:
        slot = next(s['slot'] for s in sup['supports'] if s.get('slot'))
        play = next((j.get('play_mm') for j in sup.get('joints') or [] if j.get('play_mm') is not None), None)
        play = 0.2 if play is None else play
        tmax = slot['slot_opening_mm'] - 2 * play
        cand = [(4.0, 'the 4 mm floor of before the 7.6 mm ruling'), (round((4.0 + tmax) / 2, 3), ''),
                (round(tmax, 3), 'the thickest panel the %g mm slot opening takes with %g mm play each side' % (
                    slot['slot_opening_mm'], play)),
                (round(tmax + 2.4, 3), 'DESIGN CHANGE: the edge must be stepped (rebated) to %g mm to enter the '
                 'slot; the step is not modelled (the strip is checked at full thickness)' % tmax)]
    else:
        cand = [(4.0, 'the 4 mm floor of before the 7.6 mm ruling')] + [
            (t0 + k, screw_note(manager, sup, t0 + k)) for k in (2, 4, 6)]
    thick = [(t0, '')] + [(x, n) for x, n in cand if abs(x - t0) > 1e-9]
    seen = set()
    thick = [(x, n) for x, n in thick if not (x in seen or seen.add(x))]
    room = sup.get('room_below_mm') or 0.0
    span_ax = 'y' if 'y' in sup['spans'] else 'x'
    clear = sup['spans'][span_ax]['clear_span_mm']
    jh = min(room, 30.0)
    jw = 30.0
    frame_mat = next((x['member']['material'] for x in sup['supports'] if x.get('member')), 'pla')
    prow = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == JOIST_PROFILE), None)
    jprof = (JOIST_PROFILE, float(_g(prow, 'height_mm') or 0), float(_g(prow, 'width_mm') or 0)) if prow else None
    for mat in PRINTED:
        for t, note in thick:
            opts.append(dict(tier=1, key='%s-t%g' % (mat, t), material=mat, thickness_mm=t,
                             change='' if t == t0 else note or 'thicker panel (same supports)'))
        if room >= 3.0:
            for rh in sorted({min(6.0, room - 1.0), min(10.0, room - 1.0)}):
                opts.append(dict(tier=1, key='%s-t%g-ribs3x4x%g' % (mat, t0, rh), material=mat, thickness_mm=t0,
                                 ribs=dict(count=3, width_mm=4.0, height_mm=rh),
                                 change='DESIGN CHANGE: 3 printed ribs 4 x %g mm under the panel along the span '
                                        '(rib size a stated knob; the room under the panel is %g mm)' % (rh, room)))
        if jh >= 3.0:
            opts.append(dict(tier=1, key='%s-t%g-joist' % (mat, t0), material=mat, thickness_mm=t0,
                             span_mm=(clear - jw) / 2.0,
                             joist=dict(width_mm=jw, height_mm=jh, length_mm=sup['spans'][span_ax]['strip_width_mm'],
                                        note='a solid printed bar %g x %g under the panel at mid-span, its ends on the '
                                             'side rails (fixing to them is a design change: the shelf unit\'s '
                                             'joists use joint plates or brackets in slotted faces)' % (jw, jh)),
                             change='DESIGN CHANGE: an added printed joist %g x %g at mid-span halves the clear span '
                                    'to (%g - %g) / 2 = %g mm' % (jw, jh, clear, jw, (clear - jw) / 2.0)))
        if jprof and room >= jprof[1] - 1e-9:
            opts.append(dict(tier=1, key='%s-t%g-joist-%s' % (mat, t0, jprof[0]), material=mat, thickness_mm=t0,
                             span_mm=(clear - jprof[2]) / 2.0,
                             joist=dict(profile=jprof[0], material=frame_mat,
                                        length_mm=sup['spans'][span_ax]['strip_width_mm'],
                                        note='the generators\' support joist (support_joists=1): a %s member at '
                                             'mid-span, its ends plated to the side rails' % jprof[0]),
                             change='generator option support_joists=1 (support_joist_profile %s): one %s joist at '
                                    'mid-span, clear span (%g - %g) / 2 = %g mm' % (
                                        jprof[0], jprof[0], clear, jprof[2], (clear - jprof[2]) / 2.0)))
        opts.append(dict(tier=1, key='%s-t%g-four-edge' % (mat, t0), material=mat, thickness_mm=t0,
                         supports='four-edge',
                         change=('DESIGN CHANGE: slots on the side rails\' inner faces at the panel level and the '
                                 'panel %g mm longer to enter them (three-way: the y-rails turned a quarter, which the '
                                 'cube key layout blocks at some corners, or another rail profile)' % (
                                     2 * (sup['spans'][span_ax]['bearing_mm'])) if capture else
                                 'DESIGN CHANGE: the panel widened over the side rails\' tops (240 wide with 30 x 30 '
                                 'corner notches round the posts) and screwed to them')))
    for mat in SHEET:
        if mv.resolve(manager, mat) is None:
            opts.append(dict(tier=2, key='%s-t%g' % (mat, t0), material=mat, thickness_mm=t0, absent=True,
                             change='no material row held'))
            continue
        opts.append(dict(tier=2, key='%s-t%g' % (mat, t0), material=mat, thickness_mm=t0, condition='',
                         change='bought sheet at the same thickness (no stock-size rows are held: real stock '
                                'thicknesses not checked)'))
    return opts


def panel_option_study(manager, assembly='', panel='bottom', masses_kg_json='[]', options_json='',
                       safety_factor=2.0, deflection_ratio=200.0, capability='', rate_g_per_h_json='', **_):
    """mech-panel-option-study: the panel check over a list of options, ranked by allowable uniform load, every
    result kept, in two tiers. Tier 1 (all printed): every polymer in PRINTED that the core holds E and strength for
    (printed-XY), the thicknesses the slot takes (thicker = a stepped edge, a design change), printed ribs, an added
    printed joist at mid-span, four-edge support (the geometry change stated). Tier 2 (not printed): the SHEET
    materials the core holds (unconditioned values, the generated thickness; absent rows listed). Per option:
    allowable load, governing check, sag at each of masses_kg_json, panel mass, grade, gaps, material cost when a
    feedstock price row exists. Results are returned, not stored (no result row class fits: see the report)."""
    ctx, err = context(manager, str(assembly or '').strip(), str(panel or 'bottom').strip())
    if ctx is None:
        return dict(ok=False, status=404, knob='assembly / panel', error=err)
    sup = ctx['supports']
    masses = [float(x) for x in _jl(masses_kg_json, [])]
    rate_knobs = _jl(rate_g_per_h_json, {}) or {}
    opts = _jl(options_json, None) or default_options(manager, sup)
    rows = []
    for o in opts:
        if o.get('absent'):
            rows.append(dict(o, status='not-evaluated', missing=['no material row held for %s' % o['material']]))
            continue
        o_ribs = o.get('ribs', False if o.get('tier') == 2 else None)       # a bought sheet carries no printed ribs
        r = evaluate(manager, sup, 0.0, 0.0, o['material'], o.get('condition', ''), o.get('thickness_mm', 0),
                     o.get('supports', ''), o.get('span_mm', 0), o_ribs, o.get('joist'), safety_factor,
                     deflection_ratio)
        row = dict(o, status=r['status'], allowable_kg=r.get('allowable_udl_kg'), governing=r.get('governing'),
                   allowable_strength_kg=r.get('allowable_strength_kg'),
                   grade=r.get('grade'), condition=r.get('condition'), panel_mass_g=r.get('panel_mass_g'),
                   joist_mass_g=r.get('joist_mass_g'), missing=r.get('missing') or r.get('not_evaluated') or [],
                   gaps=r.get('gaps'), material_values=r.get('material_values'))
        if r['status'] == 'evaluated':
            sag = {}
            for mkg in masses:
                rr = evaluate(manager, sup, mkg, 0.0, o['material'], o.get('condition', ''), o.get('thickness_mm', 0),
                              o.get('supports', ''), o.get('span_mm', 0), o_ribs, o.get('joist'),
                              safety_factor, deflection_ratio)
                sag['%g' % mkg] = dict(panel_mm=rr['results']['delta'], total_mm=rr['results']['total_sag_mm'],
                                       verdict=rr['verdict'])
            row['sag_at'] = sag
            m_tot = (r.get('panel_mass_g') or 0) + (r.get('joist_mass_g') or 0) if r.get('panel_mass_g') else None
            if o['tier'] == 1:
                c, why = _cost(manager, o['material'], m_tot)
                row['cost'] = c
                if c is None:
                    row['cost_gap'] = why
                row['printed_hours'], row['hours_basis'] = _hours(manager, o['material'], m_tot, capability,
                                                                  rate_knobs)
            else:
                row['cost'] = None
                row['cost_gap'] = 'no price row for sheet %s (Task 1 priced filament only)' % o['material']
        rows.append(row)
    tiers = {}
    for tier in (1, 2):
        ev = sorted([r for r in rows if r['tier'] == tier and r['status'] == 'evaluated' and r['allowable_kg']
                     is not None], key=lambda r: -r['allowable_kg'])
        ne = [r for r in rows if r['tier'] == tier and r not in ev]
        tiers[tier] = dict(ranked=ev, not_ranked=ne)
    best1 = tiers[1]['ranked'][0] if tiers[1]['ranked'] else None
    base = next((r for r in tiers[1]['ranked'] if r['key'] == '%s-t%g' % (sup.get('material'), sup['size_mm'][2])),
                None)
    for r in tiers[2]['ranked']:
        r['beyond_best_printed_kg'] = _f(r['allowable_kg'] - best1['allowable_kg'], 4) if best1 else None
    words = ('%s %s: as generated (%s) allowable %s kg (%s); best all-printed %s: %s kg (%s); best not printed %s' % (
        assembly, panel, base['key'] if base else '?', base['allowable_kg'] if base else '?',
        base['governing'] if base else '?', best1['key'] if best1 else 'none', best1['allowable_kg'] if best1 else '-',
        best1['governing'] if best1 else '-',
        ('%s: %s kg' % (tiers[2]['ranked'][0]['key'], tiers[2]['ranked'][0]['allowable_kg'])
         if tiers[2]['ranked'] else 'none'))) + '; short-term only (creep not rated)'
    return dict(ok=True, assembly=assembly, panel=panel, supports_mode=sup['mode'], masses_kg=masses,
                tier1=tiers[1], tier2=tiers[2], as_generated=base, best_printed=best1, stored=False,
                storage_note='results returned only: MechBeamStudy / MechBeamStrategyResult are one BEAM duty with '
                             'strategies from the beam strategy registry, and storing panel options there would bend '
                             'their meaning; a panel-study result row class is needed to keep them',
                words=words)


# ---- the hybrid ladder (Dustin 2026-11-29: "find key structural areas that can be replaced that raise the load it
# can carry while keeping non-critical parts printed, this way we can minimize cost") ----------------------------
#
# THE LOAD PATH of a floor load: the floor panel (bending, deflection, edge draw-in, bearing: evaluate() above) ->
# the two supporting rails (each carries half the floor load as a uniform load over its own length: the rail duty is
# run through mech-beam-strategy-study, custom/beam_strategy_study, NOT rewritten here; its result rows are kept
# there as that study keeps them) -> the rail-end corner joints (mech-joint-fastening grades a joint for a stated
# force but returns no capacity to scale, so the joints are NOT chained: named in every step).
# EACH STEP evaluates every element's allowable floor load (each check's utilisation scaled linearly from the
# reference load; exact for the linear strategies, approximate for the post-tensioned S3, named), names the
# governing element, then replaces ONLY that element by the non-printed alternative the model holds with the highest
# allowable: the panel by a sheet material with values (SHEET), a rail by a beam-strategy-study strategy with bought
# parts (S0 bought aluminium extrusion, S3 tension rod, S4 strongback with bought fasteners, S5 bought metal
# strongback; the 'none' attachment bound, the lower one, is used for S4 / S5). It stops when no alternative raises
# the governing element, the gain is below min_gain (a knob), or max_steps is reached. Every step is kept.
# A printed design change (a Tier 1 option of the study: thickness, ribs, joist, four-edge) may start the ladder
# (start_json), so a design change combines with the swaps.

RAIL_REF_KG = 10.0          # reference rail load for the strategy study (results scale linearly; the value is moot)


def _strategy_view(d):
    items = (d.get('parts') or {}).get('items') or []
    printed = sum(x['mass_g'] or 0 for x in items if x['kind'] == 'printed')
    other = [x for x in items if x['kind'] != 'printed']
    np_mass = sum(x['mass_g'] for x in other if x['mass_g'] is not None)
    np_unknown = [x['item'] for x in other if x['mass_g'] is None]
    ut = [c['utilisation'] for c in d.get('checks') or [] if c.get('status') in ('pass', 'fail')
          and c.get('utilisation') and not str(c.get('check', '')).startswith('deflection, rigid')]
    gov = max((c for c in d.get('checks') or [] if c.get('utilisation') and c.get('status') in ('pass', 'fail')
               and not str(c.get('check', '')).startswith('deflection, rigid')), key=lambda c: c['utilisation'],
              default=None)
    return dict(key=d['key'], label=d['label'], status=d['status'], grade=d['grade'],
                allowable_rail_kg=_f(RAIL_REF_KG / max(ut), 4) if ut else None,
                governing='%s %s' % (gov['check'], gov['part']) if gov else None,
                printed_mass_g=_f(printed, 3), non_printed_mass_g=_f(np_mass, 3), non_printed_unknown=np_unknown,
                non_printed_count=sum(x['count'] for x in other), bought=d.get('bought_count', 0) > 0)


def _rail_study(manager, sup, capability, tag):
    from mech.custom.beam_strategy_study import beam_strategy_study
    rails = [s for s in sup['supports'] if s.get('member')]
    if not rails:
        return None, 'no supporting member'
    mb = rails[0]['member']
    r = beam_strategy_study(manager, study='%s-rail' % tag, span_mm=mb['length_mm'], material=mb['material'],
                            profile=mb['profile'], capability=capability, load_kg=RAIL_REF_KG,
                            load_basis='mech-panel-hybrid-ladder: reference rail load (results scaled linearly)',
                            deflection_basis='knob, as mech-panel-load-check')
    if not r.get('ok'):
        return None, r.get('error')
    views = {}
    for k, d in r['details'].items():
        if d.get('status') != 'evaluated':
            continue
        if k.endswith('-full'):
            continue
        views[k] = _strategy_view(d)
    return dict(study_row=r['row'], strategies=views, n_rails=len(rails), member=mb), ''


def hybrid_ladder(manager, assembly='', panel='bottom', capability='', start_json='', max_steps=4, min_gain=0.05,
                  safety_factor=2.0, deflection_ratio=200.0, rate_g_per_h=0.0, rate_g_per_h_json='', **_):
    """mech-panel-hybrid-ladder (comment block above)."""
    from mech.custom.bom_cost import best_price
    ctx, err = context(manager, str(assembly or '').strip(), str(panel or 'bottom').strip())
    if ctx is None:
        return dict(ok=False, status=404, knob='assembly / panel', error=err)
    if not capability:
        return dict(ok=False, status=400, knob='capability', error='state the ManufacturingCapability the rails are '
                                                                   'printed on (mech seeds no machine)')
    sup, res = ctx['supports'], ctx['result']
    start = _jl(start_json, {}) or {}
    t0 = float(sup['size_mm'][2])
    state = dict(material=start.get('material', sup.get('material')), thickness_mm=start.get('thickness_mm', t0),
                 ribs=start.get('ribs'), joist=start.get('joist'), supports=start.get('supports', ''),
                 span_mm=start.get('span_mm', 0), condition=start.get('condition', ''), rail='S2',
                 change=start.get('change', 'as generated'))
    rs, why = _rail_study(manager, sup, capability, assembly)
    if rs is None:
        return dict(ok=False, status=422, knob='capability', error='rail strategy study refused: %s' % why)
    n_r = rs['n_rails']
    gen_panel = evaluate(manager, sup, 0.0, 0.0, sup.get('material'))
    base_printed = float(res.get('mass_g') or 0.0)
    rail_base = rs['strategies']['S2']
    price, _a, pwhy = best_price(manager, 'filament-%s' % sup.get('material'), 'kg')
    rate_knobs = dict(_jl(rate_g_per_h_json, {}) or {})
    if rate_g_per_h and float(rate_g_per_h) > 0:          # the old single-number knob: the frame material's rate
        rate_knobs.setdefault(sup.get('material'), float(rate_g_per_h))
    steps = []

    def account(st, pe):
        printed = base_printed - (gen_panel.get('panel_mass_g') or 0)
        nonp, nonp_n, unknown = 0.0, 0, []
        if st['material'] in PRINTED:
            printed += (pe.get('panel_mass_g') or 0) + (pe.get('joist_mass_g') or 0)
        else:
            nonp += pe.get('panel_mass_g') or 0
            nonp_n += 1
            printed += pe.get('joist_mass_g') or 0
        rv = rs['strategies'][st['rail']]
        printed += n_r * ((rv['printed_mass_g'] or 0) - (rail_base['printed_mass_g'] or 0))
        nonp += n_r * (rv['non_printed_mass_g'] or 0)
        nonp_n += n_r * rv['non_printed_count']
        unknown += rv['non_printed_unknown']
        cost = dict(printed=round(printed / 1000.0 * price['unit_price'], 4) if price else None,
                    currency=price['currency'] if price else None,
                    printed_basis='printed mass x %s' % (price['citation'] if price else pwhy),
                    non_printed=None if nonp_n else 0.0,
                    non_printed_gap=('no price rows for the non-printed parts (sheet, extrusion, rod, bar, '
                                     'fasteners): cost not evaluated' if nonp_n else ''))
        hours, hb = _hours(manager, sup.get('material'), printed, capability, rate_knobs)
        return dict(printed_mass_g=_f(printed, 2), non_printed_mass_g=_f(nonp, 2), non_printed_count=nonp_n,
                    non_printed_mass_unknown=sorted(set(unknown)), cost=cost, printed_hours=hours, hours_basis=hb,
                    printed_hours_gap='' if hours is not None else hb.get('missing', ''))

    prev = None
    for k in range(int(max_steps) + 1):
        pe = evaluate(manager, sup, 0.0, 0.0, state['material'], state['condition'], state['thickness_mm'],
                      state['supports'], state['span_mm'], state['ribs'], state['joist'], safety_factor,
                      deflection_ratio)
        rv = rs['strategies'][state['rail']]
        elems = [dict(element='floor panel', check=pe.get('governing'), allowable_kg=pe.get('allowable_udl_kg')),
                 dict(element='support rails (%s, each carrying half)' % rv['key'], check=rv['governing'],
                      allowable_kg=_f(2 * rv['allowable_rail_kg'], 4) if rv['allowable_rail_kg'] else None)]
        ev = [e for e in elems if e['allowable_kg'] is not None]
        gov = min(ev, key=lambda e: e['allowable_kg']) if ev else None
        step = dict(step=k, state=dict((x, state[x]) for x in ('material', 'thickness_mm', 'rail', 'change')),
                    elements=elems, governing=gov, allowable_kg=gov['allowable_kg'] if gov else None,
                    grade=pe.get('grade'), not_chained=['rail-end corner joints (mech-joint-fastening gives a grade, '
                                                        'not a capacity)'], **account(state, pe))
        steps.append(step)
        if gov is None:
            break
        if prev is not None and (gov['allowable_kg'] - prev) / prev < float(min_gain):
            step['stop'] = 'gain %.1f %% below min_gain %g' % (100 * (gov['allowable_kg'] - prev) / prev, min_gain)
            break
        prev = gov['allowable_kg']
        if k == int(max_steps):
            break
        nxt = None
        if gov['element'] == 'floor panel':
            best = None
            for mat in SHEET:
                if mat == state['material']:
                    continue
                r = evaluate(manager, sup, 0.0, 0.0, mat, '', state['thickness_mm'], state['supports'],
                             state['span_mm'], False, state['joist'], safety_factor, deflection_ratio)
                if r.get('allowable_udl_kg') and (best is None or r['allowable_udl_kg'] > best[1]):
                    best = (mat, r['allowable_udl_kg'])
            if best and best[1] > gov['allowable_kg']:
                nxt = dict(state, material=best[0], condition='', ribs=False,
                           change='panel -> %s sheet %g mm' % (best[0], state['thickness_mm']))
        else:
            cands = [v for v in rs['strategies'].values() if v['bought'] and v['allowable_rail_kg']]
            best = max(cands, key=lambda v: v['allowable_rail_kg'], default=None)
            if best and 2 * best['allowable_rail_kg'] > gov['allowable_kg'] and best['key'] != state['rail']:
                nxt = dict(state, rail=best['key'], change='rails -> %s' % best['label'])
        if nxt is None:
            step['stop'] = 'no held non-printed alternative raises the governing element (%s)' % gov['element']
            break
        step['next_swap'] = nxt['change']
        state = nxt
    words = '; '.join('step %d %s: %s kg (%s, %s)%s%s' % (
        s['step'], s['state']['change'], s['allowable_kg'], (s['governing'] or {}).get('element'),
        (s['governing'] or {}).get('check'), '' if s['cost']['printed'] is None else ', printed %s %.2f' % (
            s['cost']['currency'], s['cost']['printed']),
        ', printing %s' % s['hours_basis']['display']['text'] if (s.get('hours_basis') or {}).get('display') else '')
        for s in steps)
    return dict(ok=True, assembly=assembly, panel=panel, capability=capability, rail_study=rs['study_row'],
                rail_strategies=rs['strategies'], steps=steps, words=words,
                knee='not named: the ladder has %d step(s); a knee is named only when the numbers show one '
                     '(see the step table)' % len(steps),
                candidates_no_rows=['catalogue aluminium extrusion as a drop-in rail with fittings: S0 prices the '
                                    'section only (no fitting rows join it to the printed cubes)',
                                    'acrylic / PMMA / HDPE sheet: no material row held'],
                always=['creep under sustained load: not rated (no creep data)',
                        'rail-end corner joints not chained into the load path'])
