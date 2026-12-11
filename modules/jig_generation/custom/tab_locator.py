"""
@module jig_generation.custom.tab_locator

The tab locator (strategy jig:tab-locator): it holds two folded units square to each other while the tabs of one,
passed through the slots of the other, are bent over to lock (joint-tab-slot). The tabs and slots register the units
along the joint; the locator only holds the corner square and gives the tool room under the slotted sheet. Own
design (tab-and-slot rules are prior art), MathShape boxes like the other jig generators, named by the hash of the
generator version, the knob set and the geometry. jgn-tab-1 builds the 90-degree corner only.

Frame: the joint runs along x, centred on x = 0. Unit A (slotted) lies flat on the base, its top face at z = 0 being
the base top; unit B (tabbed) stands on A against the fence, its inner face on the plane y = 0, the fence behind it
(y < 0). B's tabs pass down through A's slots, which sit in y in [0, t].
  base    a plate under A (z in [-base_t, 0]) with a relief window under each slot, carried on two risers so a tool
          reaches the tab ends from below
  riser   two bars along y under the base ends, tall enough for the tab plus tool clearance
  fence   an upright plate behind B (y in [-fence_t, 0]), the squareness datum

Checks:
  tab rules   joint-tab-slot geometry rules (OrigamiJointType row): tab width >= the larger of 2t and 3.2 mm (the row's
              "2t or 3.2 mm", read conservatively), tab length <= 5 x width; slot = tab + start clearance per side
              (0.13 mm, the row) in width, t + 2 x clearance in length (the row's "thickness tolerance" is not held:
              the start clearance stands in, stated).
  bend        each tab is bent over as a fold of width = tab width (material_origami fold_check: plastic-hinge torque,
              hand force at the tool lever, <= 200 N, D-plw-12); minimum inside radius from the fold capability rows.
  hold        bending a tab pushes B against the fence: the fence must carry the tab torque; the clamp holding B to
              the fence at height h needs F = M / h (per tab, one tab bent at a time).
  access      riser height >= tab length + tool clearance (a knob: the tool's size is not held).
Not covered (named): springback of the bent tab (lock tightness), the twist-tab variant (its slot geometry is set by
test, US2722625A gives no dimensions), angles other than 90 degrees, fence deflection.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import TAB_LOCATOR, TAB_LOCATOR_VERSION
from jig_generation.objects.jig._shared import VERDICTS, loads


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
        if _g(r, 'name') == 'knobs:TAB-LOCATOR@' + TAB_LOCATOR_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(TAB_LOCATOR, **k), 'live JigKnobSet row'
    return dict(TAB_LOCATOR), 'seed knob set'


def _B(x0, x1, y0, y1, z0, z1):
    return ([round(x0, 4), round(y0, 4), round(z0, 4)], [round(x1, 4), round(y1, 4), round(z1, 4)])


def _worst(vs):
    vs = list(vs)
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def _joint_rules(manager, name):
    from material_origami.custom.origami_checks import _rows as origami_rows
    jt = next((r for r in origami_rows(manager, 'OrigamiJointType') if _g(r, 'name') == name), None)
    return jt, (loads(_g(jt, 'geometry_rules_json', '{}'), {}) if jt is not None else {})


@read_only
def tab_locator(manager=None, material_key='', temper='', thickness_mm=None, joint_length_mm=None, tab_count=None,
                tab_width_mm=None, tab_length_mm=None, inside_radius_mm=None, joint_angle_deg=None, lever_m=None):
    from material_origami.custom.origami_checks import fold_check
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    t, L = _num(thickness_mm), _num(joint_length_mm)
    if not material_key or not t or t <= 0 or not L or L <= 0:
        return dict(ok=False, error='material_key, thickness_mm and joint_length_mm are required (positive)')
    ang = _num(joint_angle_deg) or 90.0
    if abs(ang - 90.0) > 1e-6:
        return dict(ok=False, error='jgn-tab-1 builds the 90 degree corner only (asked %g)' % ang)
    k, k_src = _knobs(manager)
    assumed = [n for n, v in (('tab_count', tab_count), ('tab_width_mm', tab_width_mm), ('tab_length_mm', tab_length_mm),
                              ('lever_m', lever_m)) if v in (None, '')]
    jt, rules = _joint_rules(manager, 'joint-tab-slot')
    if jt is None:
        return dict(ok=False, error='no OrigamiJointType joint-tab-slot row')
    c = _num(rules.get('start_clearance_mm_per_side'))
    w_min = max(2 * t, 3.2)
    w = _num(tab_width_mm) or max(w_min, k['tab_width_default_mm'])
    tl = _num(tab_length_mm) or round(t + k['tab_bend_over_mm'], 3)       # through A (t) plus the bent-over part
    n = int(_num(tab_count) or max(2, math.ceil(L / k['tab_pitch_max_mm'])))
    lev = _num(lever_m) or k['tool_lever_m']
    checks = {}
    checks['tab_rules'] = dict(
        verdict=_worst(['passes' if w >= w_min - 1e-9 else 'fails', 'passes' if tl <= 5 * w + 1e-9 else 'fails',
                        'passes' if n * w < L else 'fails']),
        tab_width_mm=w, tab_width_min_mm=w_min, tab_length_mm=tl, tab_length_max_mm=5 * w, tabs=n,
        rule_source=_g(jt, 'source'), rules=dict(tab_width=rules.get('tab_width'), tab_length=rules.get('tab_length')),
        reading='"2t or 3.2 mm" read as the larger of the two (conservative)')
    if c is None:
        return dict(ok=False, error='joint-tab-slot holds no start_clearance_mm_per_side')
    slot_w, slot_l = w + 2 * c, t + 2 * c
    xs = [-L / 2 + L * (i + 0.5) / n for i in range(n)]
    # geometry
    bt, ft, fh, mrg, rel = k['base_t_mm'], k['fence_t_mm'], k['fence_h_mm'], k['base_margin_mm'], k['window_relief_mm']
    X = L + 2 * mrg
    Yb = k['base_depth_mm']
    rh = tl - t + k['tool_clear_mm']                    # riser height below the base: bent tab + the tool
    rw = k['riser_w_mm']
    base = [_B(-X / 2, X / 2, -ft, Yb, -bt, 0)]
    windows = [_B(x - slot_w / 2 - rel, x + slot_w / 2 + rel, -rel + 0.0, slot_l + rel + (tl - t), -bt - 1, 1.0)
               for x in xs]                     # past the slot by the bent-over length, so the tab folds into it
    risers = [[_B(sx * X / 2 - (rw if sx > 0 else 0), sx * X / 2 + (0 if sx > 0 else rw), -ft, Yb, -bt - rh, -bt)]
              for sx in (-1, 1)]
    fence = [_B(-X / 2, X / 2, -ft, 0, 0, fh)]
    geo = dict(base=base, windows=windows, risers=risers, fence=fence, t=t, L=L, w=w, tl=tl, n=n)
    h = sha(dict(v=TAB_LOCATOR_VERSION, k=k, geo=geo))[:12]
    base_spec = dict(kind='csg', rows=_rows('tl-base-%s' % h, base), shape_ref='tl-base-%s' % h)
    parts = dict(
        base=dict(spec=dict(kind='cut', base=base_spec, tool=_fuse([
            dict(kind='box', origin=list(lo), size=[round(hi[i] - lo[i], 4) for i in range(3)])
            for lo, hi in windows])), quantity=1),      # separate windows: fused worker boxes (mm), not one csg union
        fence=dict(spec=dict(kind='csg', rows=_rows('tl-fence-%s' % h, fence), shape_ref='tl-fence-%s' % h),
                   quantity=1),
        **{'riser-%d' % (i + 1): dict(spec=dict(kind='csg', rows=_rows('tl-riser%d-%s' % (i, h), r),
                                                shape_ref='tl-riser%d-%s' % (i, h)), quantity=1)
           for i, r in enumerate(risers)})
    # bending each tab over (a fold of width w)
    fc = fold_check(manager, material_key, temper, t, inside_radius_mm, 'line-plain', w, None, 'hand', lev)
    if not fc.get('ok'):
        return fc
    hf = fc['checks'].get('hand_force', {})
    checks['bend'] = dict(verdict=fc['verdict'], hand_force=hf, min_radius=fc['checks'].get('min_radius'),
                          tool_lever_m=lev, note='one tab at a time; each is a fold of width = tab width')
    M_Nm = hf.get('torque_Nm')
    hc = k['clamp_height_mm']
    if M_Nm is None:
        checks['hold'] = dict(verdict='unknown', reason='no tab torque (see bend)')
    else:
        F = M_Nm * 1000.0 / hc
        checks['hold'] = dict(verdict='passes' if hc <= fh else 'fails', clamp_force_N=round(F, 1), clamp_height_mm=hc,
                              tab_torque_Nm=M_Nm, model='F = M / h: B is pushed into the fence by the bending tab, '
                              'the clamp at height h on the fence keeps it from rocking',
                              note='clamp rating not held: the force it must hold is stated')
    checks['access'] = dict(verdict='passes' if rh >= tl - t else 'fails', riser_height_mm=round(rh, 2),
                            bent_tab_mm=round(tl - t, 2), tool_clear_mm=k['tool_clear_mm'])
    verdict = _worst(c_['verdict'] for c_ in checks.values())
    return dict(ok=True, design='jig:%s' % h, strategy='jig:tab-locator', knob_set='knobs:TAB-LOCATOR@' +
                TAB_LOCATOR_VERSION, knob_source=k_src, generator_version=TAB_LOCATOR_VERSION, material=k['material'],
                parts=parts, assumed_defaults=assumed,
                design_json=dict(tabs_x_mm=[round(x, 2) for x in xs], slot_mm=[round(slot_w, 3), round(slot_l, 3)],
                                 tab_mm=[w, tl], base_mm=[round(X, 1), round(Yb + ft, 1), bt], fence_h_mm=fh,
                                 riser_h_mm=round(rh, 2)),
                routes=dict(hand=dict(route='bend each tab over with a lever tool', force_N=hf.get('force_N'),
                                      verdict=hf.get('verdict', 'unknown')),
                            machine=dict(route='pick-and-place + tab bender (not designed)', torque_Nm=M_Nm,
                                         verdict='unknown', why='not designed; the torque per tab is stated')),
                checks=checks, verdict=verdict,
                not_covered=['springback of the bent tab (lock tightness)', 'the twist-tab variant (slot geometry '
                             'set by test)', 'angles other than 90 degrees', 'fence deflection'])
