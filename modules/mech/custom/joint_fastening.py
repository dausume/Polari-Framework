"""
@module mech.custom.joint_fastening

cft-2 (CONTACT_AND_FASTENING_PLAN §4): fastening on joints. One AnalysisCall entry point, seeded in
mech_joint_fastening_seed as `mech-joint-fastening` (one-call solution `mech-run-joint-fastening`):

  joint_fastening(manager, joint='', assembly='', capability='', scatter_factor=None, scatter_basis='',
                  torque_nm=None, shear_load_n=None, tension_load_n=None, n_interfaces=1,
                  clamped_condition='', tapped_condition='', k_tau=1.0, apply=False)

For one MechJoint (or every joint of a MechAssembly that a screw realises) it finds, from rows only:
  the screw        the fastener instance whose variant has a male thread feature (fit_checks._feature)
  the tapped part  a nut fastener (female thread), else the joint side whose feature is a female thread or a bore
                   with a stated tap size
  the clamped part the other side (with a nut: the body that is not the slot carrier, as fit_checks does)
  the stack        clamped feature dims seat_wall, else its extent, else the part's thickness parameter
  engaged length   fit_checks.available_engagement(screw length, stack, female depth); a female depth that is
                   not stated makes the engagement an upper bound (provisional, named)
  head bearing     screw dims dw (the standard's bearing-face diameter), else dk (provisional: the head diameter
                   stands in for the bearing face), capped by a counterbore diameter
  hole             clamped feature dims d, else the part's hole_d parameter
  materials        instance material_option_ref, else the family's first body material default (provisional)
  friction         MechMaterialOption friction rows for the pair (properties_json.friction_json), kinetic mu for
                   tightening, static mu for slip; a prior makes the result provisional, none -> named gap
  strengths        materialsScience core values: compressiveStrength of the clamped material in its condition
                   (head bearing), shearStrength of the tapped material (thread stripping), youngsModulus for the
                   joint stiffness; none -> named gap
  screw limit      MechPartVariant.strength_class via custom/fastener_classes; '' -> the lowest class the product
                   standard allows for the screw's possible materials (decision K-4), provisional
  the tool         `capability` = a ManufacturingCapability whose force-torque limits `torque_range` (range, N*m)
                   and `tightening_factor` (value, alpha_A = F_max/F_min) set the torque window and scatter. No
                   tool (K-5): 'uncontrolled torque'; a scatter factor is used only when given with its basis.

Then (mech.custom.fastening, nothing re-derived):
  recommended torque  the largest torque, rounded DOWN to 0.01 N*m, at which every EVALUATED check passes at
                      the maximum preload: screw tension while tightening (von Mises, VDI 2230 R8), thread
                      stripping, crushing under the head. Each is linear in F, so each gives a preload limit; the
                      smallest governs. A tool's torque range can cap it. With `torque_nm` given, that torque is
                      evaluated instead.
  minimum preload     F_min = F_max / alpha_A; slip and separation at F_min when a load is given.

NO DEFAULTS for strength, friction or scatter. A missing one is a named gap; an uncited one is a provisional input.
Grade words are material_coverage's: valid (every input cited), provisional (some input uncited, each listed),
invalid (some check could not be evaluated, each gap named). A torque bounded by only some checks is returned with
`bounded_by` / `not_bounded_by` so it is never read as a full proof.

Writes nothing unless apply=True: then MechJoint.preload_json = {torque_nm, clamp_n, clamp_n_min, basis, grade}
(torque_nm, clamp_n, basis keep their meaning: the tightening torque, the clamp force it gives (F_max here) and
where the numbers come from), by attribute, persisted by Polari (library_rows._persist). No direct DB calls.
"""
import json
import math

from mech.custom import fastening as fx
from mech.custom.fastener_classes import class_limit, lowest_class
from mech.custom.fit_checks import _feature, available_engagement, parse_thread, variant_params
from mech.custom.library_rows import _persist
from mech.objects.assembly._shared import loads

PROV = 'cft-2'
MM = 1e-3
TRUSTED = ('measured', 'cited')
NON_BODY_CLASSES = ('coating', 'additive')
SUGGEST_TOOL = ('add a ManufacturingCapability (process torque-driver) with force-torque limits torque_range '
                '(range, N*m) and tightening_factor (alpha_A, with its source) and pass it as `capability`: '
                'a torque driver narrows the preload range that hand tightening leaves open')
LIMITS = ['F1 depends on friction more than on anything else: with prior mu the preload is known to roughly '
          '+-30 % (plan §6)',
          'F_max is the preload at the torque with the stated mu; friction below the stated mu gives more',
          'no embedding or creep loss (F4); no bending in the screw',
          'clamped stiffness by the 30 deg pressure cone (Shigley §8-5); a tapped member counts d/2 of its depth']


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _find(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None) if name else None


def _num(x):
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip()
    if not s or s.lower() in ('none', 'null'):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _bool(x):
    return x is True or str(x).strip().lower() in ('true', '1', 'yes')


class _Ledger:
    """Every input by name: value, basis, why. `provisional` and `missing` are what the grade reads."""

    def __init__(self):
        self.inputs, self.provisional, self.missing = {}, {}, {}

    def held(self, name, value, basis, why=()):
        why = [w for w in why if w]
        self.inputs[name] = dict(value=value, basis=basis, provisional=bool(why), why='; '.join(why))
        if why:
            self.provisional[name] = '; '.join(why)
        return value

    def gap(self, name, why):
        self.inputs[name] = dict(value=None, basis='missing', provisional=False, why=why)
        self.missing[name] = why
        return None


def _uncited(basis, source, is_prior):
    why = []
    if basis not in TRUSTED:
        why.append('basis %s' % (basis or 'not stated'))
    if not source:
        why.append('no source')
    if is_prior:
        why.append('prior (verify)')
    return why


# ---- rows -> materials ---------------------------------------------------------------------------------------

def _body_options(manager, instance, variant):
    """(chosen option, every candidate, basis, stated): instance material_option_ref, else the family's body
    material defaults (coatings and additives dropped). Mirrors fit_checks.material_class_for, but keeps names."""
    opt = _g(instance, 'material_option_ref', '') if instance is not None else ''
    if opt:
        return opt, [opt], 'instance material_option_ref %s' % opt, True
    fam = _find(manager, 'MechPartFamily', _g(variant, 'family_ref')) if variant is not None else None
    ids = []
    for oid in loads(_g(fam, 'material_default_ids_json', '[]'), []) if fam is not None else []:
        row = _find(manager, 'MechMaterialOption', oid)
        if row is not None and _g(row, 'material_class') not in NON_BODY_CLASSES:
            ids.append(oid)
    if ids:
        return ids[0], ids, 'family %s default material %s (instance material_option_ref is \'\')' % (
            _g(fam, 'name'), ids[0]), False
    return '', [], 'no material option on the instance and no family default', False


def _core_ref(manager, option):
    row = _find(manager, 'MechMaterialOption', option)
    return (_g(row, 'msci_material_ref') or option) if row is not None else option


def _core_value(manager, led, name, option, key, condition, condition_knob):
    """One core value (SI) into the ledger, with its condition; None (a named gap) when not held."""
    from materialsScience import material_view as mv
    if not option:
        return led.gap(name, 'no material for this part, so no %s' % key)
    ref = _core_ref(manager, option)
    hit = mv.value(manager, ref, key, condition=condition)
    if hit is None or hit.get('value') is None:
        return led.gap(name, '%s (core %s) holds no %s%s' % (option, ref, key,
                                                           ' in condition %s or unconditioned' % condition
                                                           if condition else ''))
    why = _uncited(hit.get('basis'), hit.get('source'), hit.get('is_prior'))
    if condition and hit.get('condition') != condition:
        why.append('condition %s holds no %s: the unconditioned value is used' % (condition, key))
    if not condition:
        v = mv.view(manager, ref, sections=[hit.get('section')])
        others = [c for c in (v.get('sections', {}).get(hit.get('section'), {}) or {}) if c]
        if others:
            why.append('no condition stated (%s) though %s has %s: the unconditioned value is used' % (
                condition_knob, ref, ', '.join(sorted(others))))
    return led.held(name, float(hit['value']), '%s %s %s%s' % (ref, key, hit.get('basis'),
                                                                 ' #' + hit['condition'] if hit.get('condition') else ''),
                    why)


def _friction(manager, led, name, a, b, which):
    """mu for the pair (a, b) from either option's friction rows; None (a named gap) when neither holds it."""
    if not a or not b:
        return led.gap(name, 'material pair not known (%s / %s)' % (a or '?', b or '?'))
    for x, y in ((a, b), (b, a)):
        row = _find(manager, 'MechMaterialOption', x)
        if row is None:
            continue
        table = loads(_g(row, 'properties_json', '{}'), {}).get('friction_json', {})
        table = table.get('value', table) if isinstance(table, dict) else {}
        hit = table.get(y) if isinstance(table, dict) else None
        if isinstance(hit, dict) and isinstance(hit.get(which), (int, float)):
            basis = hit.get('basis', '')
            src = 'MechMaterialOption %s friction_json[%s].%s' % (x, y, which)
            why = []
            if basis not in TRUSTED:
                why.append('basis %s' % (basis or 'not stated'))
            if _g(row, 'is_prior', False):
                why.append('prior (verify)')
            return led.held(name, float(hit[which]), '%s (%s)' % (src, basis), why)
    return led.gap(name, 'no friction row for %s on %s (%s)' % (a, b, which))


# ---- rows -> geometry ----------------------------------------------------------------------------------------

def _tap_d(feature):
    """Nominal diameter (mm) of a female thread feature, or of a bore with a stated tap size; else None."""
    if feature is None:
        return None
    if _g(feature, 'kind') == 'thread' and _g(feature, 'role') == 'female':
        return parse_thread(_g(feature, 'key'))[0]
    if _g(feature, 'kind') == 'bore':
        tap = loads(_g(feature, 'dims_json', '{}'), {}).get('tap')
        return float(tap) if isinstance(tap, (int, float)) and tap > 0 else None
    return None


def _geometry(manager, joint, instances, led):
    """The screw(s), clamped part, tapped part and their numbers for one joint, or {'error': ...}."""
    fasteners = loads(_g(joint, 'fastener_refs_json', '[]'), [])
    screws, nuts = [], []
    for fn in fasteners:
        inst = instances.get(fn)
        v = _g(inst, 'variant_ref') if inst is not None else ''
        if _feature(manager, v, 'thread', 'male') is not None:
            screws.append(inst)
        elif _feature(manager, v, 'thread', 'female') is not None:
            nuts.append(inst)
    if not screws:
        return dict(error='joint %s has no screw among its fastener_refs_json %s' % (_g(joint, 'name'), fasteners))
    out = dict(screws=screws)
    sides = {}
    for s in ('a', 'b'):
        sides[s] = dict(instance=instances.get(_g(joint, 'instance_' + s)),
                        feature=_find(manager, 'MechFeature', _g(joint, 'feature_' + s)))
    if nuts:
        nut = nuts[0]
        clamped = None
        for s in ('a', 'b'):
            inst = sides[s]['instance']
            if inst is not None and _feature(manager, _g(inst, 'variant_ref'), 'slot', 'channel') is None:
                clamped = inst
                break
        npar = variant_params(_find(manager, 'MechPartVariant', _g(nut, 'variant_ref')))
        out.update(tapped=nut, tapped_how='nut fastener %s' % _g(nut, 'name'), clamped=clamped, clamped_feature=None,
                   female_depth=npar.get('thread_depth'), tap_d=parse_thread(_g(
                       _feature(manager, _g(nut, 'variant_ref'), 'thread', 'female'), 'key'))[0])
    else:
        tapped_side = next((s for s in ('a', 'b') if _tap_d(sides[s]['feature']) is not None), None)
        if tapped_side is None:
            return dict(error='joint %s: no nut fastener and neither joint feature is a female thread or a tapped '
                              'bore, so the tapped part is not known' % _g(joint, 'name'))
        other = 'b' if tapped_side == 'a' else 'a'
        tf = sides[tapped_side]['feature']
        fd = loads(_g(tf, 'dims_json', '{}'), {})
        depth = fd.get('engagement_available_mm') if _g(tf, 'kind') == 'thread' else fd.get('tap_depth')
        out.update(tapped=sides[tapped_side]['instance'], tapped_how='joint feature %s' % _g(tf, 'name'),
                   clamped=sides[other]['instance'], clamped_feature=sides[other]['feature'],
                   female_depth=depth, tap_d=_tap_d(tf))
    clamped, cf = out['clamped'], out['clamped_feature']
    cvar = _find(manager, 'MechPartVariant', _g(clamped, 'variant_ref')) if clamped is not None else None
    cp = variant_params(cvar) if cvar is not None else {}
    cfd = loads(_g(cf, 'dims_json', '{}'), {}) if cf is not None else {}
    if isinstance(cfd.get('seat_wall'), (int, float)) and cfd['seat_wall'] > 0:
        out['stack'], out['stack_how'] = float(cfd['seat_wall']), 'clamped feature %s dims seat_wall' % _g(cf, 'name')
    elif cf is not None and isinstance(_g(cf, 'extent_mm'), (int, float)) and _g(cf, 'extent_mm') > 0:
        out['stack'], out['stack_how'] = float(_g(cf, 'extent_mm')), 'clamped feature %s extent_mm' % _g(cf, 'name')
    elif isinstance(cp.get('thickness'), (int, float)) and cp['thickness'] > 0:
        out['stack'], out['stack_how'] = float(cp['thickness']), 'clamped part parameter thickness'
    else:
        out['stack'], out['stack_how'] = None, 'no seat_wall, extent or thickness on the clamped part'
    if isinstance(cfd.get('d'), (int, float)) and cfd['d'] > 0:
        out['hole'], out['hole_how'] = float(cfd['d']), 'clamped feature %s dims d' % _g(cf, 'name')
    elif isinstance(cp.get('hole_d'), (int, float)) and cp['hole_d'] > 0:
        out['hole'], out['hole_how'] = float(cp['hole_d']), 'clamped part parameter hole_d'
    else:
        out['hole'], out['hole_how'] = None, 'no hole diameter on the clamped feature or part'
    out['counterbore'] = float(cfd['counterbore']) if isinstance(cfd.get('counterbore'), (int, float)) else None
    out['clamped_variant'] = cvar
    out['tapped_variant'] = _find(manager, 'MechPartVariant', _g(out['tapped'], 'variant_ref')) \
        if out['tapped'] is not None else None
    return out


# ---- the tool --------------------------------------------------------------------------------------------------

def _tool(manager, led, capability, scatter_factor, scatter_basis):
    from mech.custom.capability_coverage import _match, limit_view, parse_request, uncited_reasons
    out = dict(capability=capability or '', torque_range=None, controlled=bool(capability))
    if not capability:
        out['mode'] = 'uncontrolled torque'
        out['suggestion'] = SUGGEST_TOOL
        a = _num(scatter_factor)
        if a is not None and str(scatter_basis or '').strip():
            led.held('tightening_factor', a, 'input scatter_factor: %s' % scatter_basis,
                     ['stated as an input, not a tool limit row'])
            out['alpha'] = a
        else:
            out['alpha'] = led.gap('tightening_factor', 'no tool and no scatter_factor with scatter_basis given '
                                                        '(uncontrolled torque): F_min is not known')
        return out
    cap = _find(manager, 'ManufacturingCapability', capability)
    if cap is None:
        out['mode'] = 'unknown tool'
        led.gap('capability', 'no ManufacturingCapability named %s' % capability)
        out['alpha'] = led.gap('tightening_factor', 'tool %s not found' % capability)
        return out
    out['mode'] = 'controlled torque (%s)' % capability
    lims = [limit_view(r) for r in _rows(manager, 'ManufacturingLimit') if _g(r, 'capability_ref') == capability]
    rng = _match(lims, parse_request('force-torque:torque_range'))
    if rng is None or rng['kind'] != 'range' or rng['value'] is None or rng['unit'] != 'N*m':
        led.gap('torque_range', '%s holds no force-torque:torque_range limit as a range in N*m' % capability)
    else:
        out['torque_range'] = led.held('torque_range', [float(rng['value'][0]), float(rng['value'][1])],
                                       '%s (%s)' % (rng['name'], rng['basis']), uncited_reasons(rng))
    tf = _match(lims, parse_request('force-torque:tightening_factor'))
    if tf is None or tf['value'] is None or tf['kind'] != 'value':
        out['alpha'] = led.gap('tightening_factor', '%s holds no force-torque:tightening_factor value' % capability)
    else:
        out['alpha'] = led.held('tightening_factor', float(tf['value']), '%s (%s)' % (tf['name'], tf['basis']),
                                uncited_reasons(tf))
    return out


# ---- one screw ---------------------------------------------------------------------------------------------------

#: inputs every check depends on: the preload comes from the torque through these.
_BASE = ('mu_thread', 'mu_head', 'head_bearing_diameter', 'hole_diameter', 'screw_material')


def _grade(check, led_names, led):
    """valid / provisional / invalid for one check; `provisional_inputs` lists the uncited inputs it used."""
    names = list(dict.fromkeys(list(_BASE) + list(led_names)))
    check['provisional_inputs'] = {n: led.provisional[n] for n in names if n in led.provisional}
    if check['status'] == 'not-evaluated':
        return 'invalid'
    return 'provisional' if check['provisional_inputs'] else 'valid'


def _one(manager, joint, screw, geo, opts):
    led = _Ledger()
    jn = _g(joint, 'name')
    sv = _find(manager, 'MechPartVariant', _g(screw, 'variant_ref'))
    sp = variant_params(sv)
    dims = loads(_g(sv, 'dims_json', '{}'), {})
    axis = loads(_g(sv, 'axis_values_json', '{}'), {})
    d_mm, p_mm = parse_thread(sp.get('thread', ''))
    d_mm = d_mm if d_mm is not None else _num(dims.get('d'))
    p_mm = p_mm if p_mm is not None else _num(dims.get('P'))
    length = _num(sp.get('length'))
    res = dict(joint=jn, screw=_g(screw, 'name'), screw_variant=_g(sv, 'name'),
               clamped=_g(geo['clamped'], 'name'), tapped=_g(geo['tapped'], 'name'), tapped_how=geo['tapped_how'])
    if d_mm is None or p_mm is None or length is None:
        res.update(ok=False, status='not-evaluated', grade='invalid',
                   error='screw %s lacks d, pitch or length' % _g(sv, 'name'))
        return res, led
    if geo['tap_d'] is not None and abs(geo['tap_d'] - d_mm) > 1e-9:
        res.update(ok=False, status='not-evaluated', grade='invalid',
                   error='screw M%g into a tap of M%g: wrong pairing' % (d_mm, geo['tap_d']))
        return res, led
    led.held('d', d_mm, 'screw %s thread' % _g(sv, 'name'))
    led.held('pitch', p_mm, 'screw %s thread' % _g(sv, 'name'))

    # geometry
    stack = geo['stack'] if geo['stack'] is not None else led.gap('stack', geo['stack_how'])
    if stack is not None:
        led.held('stack', stack, geo['stack_how'])
    hole = led.held('hole_diameter', geo['hole'], geo['hole_how']) if geo['hole'] is not None \
        else led.gap('hole_diameter', geo['hole_how'])
    if isinstance(dims.get('dw'), (int, float)) and dims['dw'] > 0:
        dw, dw_how, dw_why = float(dims['dw']), 'screw dims dw (bearing-face diameter of %s)' % \
            (axis.get('standard') or _g(sv, 'family_ref')), []
    elif isinstance(dims.get('dk'), (int, float)) and dims['dk'] > 0:
        dw, dw_how = float(dims['dk']), 'screw dims dk'
        dw_why = ['the standard row gives no dw: the head diameter dk stands in for the bearing face']
    else:
        dw, dw_how, dw_why = None, '', []
    if dw is not None and geo['counterbore'] is not None and geo['counterbore'] < dw:
        dw, dw_how = geo['counterbore'], dw_how + ', capped by the counterbore diameter'
    head_d = led.held('head_bearing_diameter', dw, dw_how, dw_why) if dw is not None \
        else led.gap('head_bearing_diameter', 'screw %s has neither dw nor dk' % _g(sv, 'name'))
    depth = _num(geo['female_depth'])
    if stack is not None:
        if depth is not None and depth > 0:
            le = led.held('engaged_length', available_engagement(length, stack, depth),
                          'fit_checks.available_engagement(L %g, stack %g, female depth %g)' % (length, stack, depth))
        else:
            le = led.held('engaged_length', max(length - stack, 0.0),
                          'screw length %g - stack %g' % (length, stack),
                          ['female thread depth not stated (%s): engagement is an upper bound' % geo['tapped_how']])
    else:
        le = led.gap('engaged_length', 'stack unknown')

    # materials
    s_opt, s_cands, s_how, s_stated = _body_options(manager, screw, sv)
    c_opt, _c, c_how, c_stated = _body_options(manager, geo['clamped'], geo['clamped_variant'])
    t_opt, _t, t_how, t_stated = _body_options(manager, geo['tapped'], geo['tapped_variant'])
    for name, opt, how, stated in (('screw_material', s_opt, s_how, s_stated),
                                   ('clamped_material', c_opt, c_how, c_stated),
                                   ('tapped_material', t_opt, t_how, t_stated)):
        if opt:
            led.held(name, opt, how, [] if stated else ['family default, not stated on the instance'])
        else:
            led.gap(name, how)
    cond_c, cond_t = opts['clamped_condition'], opts['tapped_condition']
    mu_th = _friction(manager, led, 'mu_thread', s_opt, t_opt, 'mu_kinetic')
    mu_hd = _friction(manager, led, 'mu_head', s_opt, c_opt, 'mu_kinetic')
    p_g = _core_value(manager, led, 'clamped_compressive_strength', c_opt, 'compressiveStrength', cond_c,
                      'clamped_condition')
    tau_u = _core_value(manager, led, 'tapped_shear_strength', t_opt, 'shearStrength', cond_t, 'tapped_condition')

    # screw limit (K-4)
    cls = (_g(sv, 'strength_class', '') or '').strip()
    standard = axis.get('standard') or _g(_find(manager, 'MechPartFamily', _g(sv, 'family_ref')), 'standard', '')
    if cls:
        lim = class_limit(cls, d_mm)
        screw_limit = led.held('screw_limit', lim['limit_pa'], '%s %s: %s' % (cls, lim['quantity'], lim['source'])) \
            if lim['ok'] else led.gap('screw_limit', lim['why'])
        res['strength_class'] = dict(stated=cls, used=cls if lim['ok'] else None, why=lim.get('why', 'stated on '
                                                                                                   'the variant'))
    else:
        low = lowest_class(standard, s_cands, d_mm)
        if low['ok']:
            screw_limit = led.held('screw_limit', low['limit_pa'], '%s %s: %s' % (
                low['strength_class'], low['quantity'], low['source']),
                ['strength_class unknown (K-4): computed against %s, the lowest class %s allows: %s' % (
                    low['strength_class'], standard, low['why'])])
            res['strength_class'] = dict(stated='', used=low['strength_class'], why=low['why'],
                                         candidates=low['candidates'], product_source=low['product_source'])
        else:
            screw_limit = led.gap('screw_limit', 'strength_class unknown (K-4) and the lowest class cannot be '
                                                 'established: ' + low['why'] + ' [missing: %s]' % ', '.join(
                                                     low['missing']))
            res['strength_class'] = dict(stated='', used=None, why=low['why'], missing=low['missing'])

    tool = _tool(manager, led, opts['capability'], opts['scatter_factor'], opts['scatter_basis'])
    res['tool'] = dict(mode=tool['mode'], capability=tool['capability'], torque_range=tool['torque_range'],
                       tightening_factor=tool.get('alpha'))
    if tool.get('suggestion'):
        res['tool']['suggestion'] = tool['suggestion']

    # SI
    d, p = d_mm * MM, p_mm * MM
    dm = fx.mean_bearing_diameter(head_d * MM, hole * MM)['value'] if head_d is not None and hole is not None else None
    if dm is not None:
        led.held('mean_bearing_diameter', dm / MM, '(dw + Dh)/2 = (%g + %g)/2' % (head_d, hole))
    if mu_th is None or mu_hd is None or dm is None:
        res.update(ok=True, status='not-evaluated', grade='invalid', torque_nm=None,
                   why='the torque-preload relation needs mu_thread, mu_head and the mean bearing diameter',
                   inputs=led.inputs, provisional=led.provisional, missing=led.missing)
        return res, led
    lever = fx.preload_from_torque(1.0, d, p, mu_th, mu_hd, dm)['lever_m']           # T / F (m)
    k_tau = opts['k_tau']

    # preload limits of the three tightening checks (each linear in F)
    unit_tension = fx.check_screw_tension_tightening(1.0, d, p, mu_th, screw_limit, k_tau=k_tau) \
        if screw_limit is not None else None
    a_n = fx.thread_strip_area(d, p, le * MM)['value'] if le is not None and le > 0 else None
    a_p = math.pi / 4 * ((head_d * MM) ** 2 - (hole * MM) ** 2) if head_d is not None and hole is not None else None
    limits = {}
    if unit_tension is not None:
        limits['screw-tension-tightening'] = unit_tension['preload_limit']
    if a_n is not None and tau_u is not None:
        limits['thread-strip'] = tau_u * a_n
    if a_p is not None and a_p > 0 and p_g is not None:
        limits['head-bearing'] = p_g * a_p
    res['preload_limits_n'] = dict(limits)
    tmode = opts['torque_nm']
    governing, capped = None, None
    if tmode is not None:
        torque = tmode
        governing = 'torque_nm input'
    elif not limits:
        res.update(ok=True, status='not-evaluated', grade='invalid', torque_nm=None,
                   why='no tightening check could be evaluated, so nothing bounds the torque',
                   inputs=led.inputs, provisional=led.provisional, missing=led.missing)
        return res, led
    else:
        governing = min(limits, key=limits.get)
        torque = math.floor(limits[governing] * lever * 100.0) / 100.0          # rounded DOWN to 0.01 N*m
        rng = tool['torque_range']
        if rng is not None and torque > rng[1]:
            capped, torque = 'the tool maximum %g N*m is below the checks\' limit %.2f N*m' % (rng[1], torque), rng[1]
    f_max = torque / lever
    tq = fx.torque_from_preload(f_max, d, p, mu_th, mu_hd, dm)
    alpha = tool.get('alpha')
    pr = fx.preload_range(f_max, alpha, 'tightening_factor' if alpha is not None else '') if alpha is not None \
        else None
    f_min = pr['f_min'] if pr is not None and pr['status'] == 'evaluated' else None

    checks = []
    c1 = fx.check_screw_tension_tightening(f_max, d, p, mu_th, screw_limit, k_tau=k_tau)
    c1['grade'] = _grade(c1, ['screw_limit'], led)
    checks.append(c1)
    c2 = fx.check_thread_strip(f_max, d, p, le * MM if le is not None else None, tau_u)
    c2['grade'] = _grade(c2, ['tapped_shear_strength', 'engaged_length', 'tapped_material'], led)
    checks.append(c2)
    c3 = fx.check_head_bearing(f_max, head_d * MM if head_d is not None else None,
                               hole * MM if hole is not None else None, p_g)
    c3['grade'] = _grade(c3, ['clamped_compressive_strength', 'clamped_material'], led)
    checks.append(c3)
    for c, why in ((c1, 'screw_limit'), (c2, 'tapped_shear_strength'), (c3, 'clamped_compressive_strength')):
        if c['status'] == 'not-evaluated' and why in led.missing:
            c['missing'] = sorted(set(c['missing'] + [why]))
            c['why'] = '%s: %s' % (why, led.missing[why])
    rng = tool['torque_range']
    if rng is not None:
        ok = rng[0] <= torque <= rng[1]
        ct = dict(check='tool-torque-range', status='pass' if ok else 'fail', demand=torque, capacity=rng,
                  units='N*m', missing=[],
                  why='' if ok else 'torque %.2f N*m outside the tool range %g..%g N*m' % (torque, *rng))
        ct['grade'] = 'provisional' if 'torque_range' in led.provisional else 'valid'
        ct['provisional_inputs'] = {k: led.provisional[k] for k in ('torque_range',) if k in led.provisional}
        checks.append(ct)

    # joint stiffness (for separation and the turns past snug), only when every E is held
    e_s = _core_value(manager, led, 'screw_e', s_opt, 'youngsModulus', '', 'screw')
    e_c = _core_value(manager, led, 'clamped_e', c_opt, 'youngsModulus', cond_c, 'clamped_condition')
    e_t = _core_value(manager, led, 'tapped_e', t_opt, 'youngsModulus', cond_t, 'tapped_condition')
    phi, ks, kinfo = None, None, None
    if None not in (e_s, e_c, e_t, stack, head_d) and head_d > d_mm:
        grip = stack + d_mm / 2.0
        full = axis.get('thread_extent') == 'full'
        b = _num(dims.get('b'))
        l_d = 0.0 if full or b is None else min(max(length - b, 0.0), grip)
        kb = fx.screw_stiffness(e_s, d, p, l_d * MM, (grip - l_d) * MM)['value']
        kc = fx.clamped_stiffness([(stack * MM, e_c), (d_mm / 2.0 * MM, e_t)], d, head_d * MM)['value']
        phi = fx.load_factor(kb, kc)['value']
        ks = fx.series_stiffness(kb, kc)['value']
        kinfo = dict(k_b=kb, k_c=kc, phi=phi, k_s=ks, grip_mm=grip,
                     how='grip = stack + d/2 (tapped member, Shigley); layers [stack %g mm, d/2 %g mm]' % (
                         stack, d_mm / 2.0))

    shear, tension = opts['shear_load_n'], opts['tension_load_n']
    if shear is not None:
        mu_if = _friction(manager, led, 'mu_interface', c_opt, t_opt, 'mu_static')
        cs = fx.check_slip(f_min, mu_if, opts['n_interfaces'], shear)
        if f_min is None:
            cs['missing'] = sorted(set(cs['missing'] + ['tightening_factor']))
        cs['state'] = 'minimum preload'
        cs['grade'] = _grade(cs, ['mu_interface', 'tightening_factor', 'clamped_material', 'tapped_material'], led)
        checks.append(cs)
    if tension is not None:
        cse = fx.check_separation(f_min, phi, tension)
        if f_min is None:
            cse['missing'] = sorted(set(cse['missing'] + ['tightening_factor']))
        cse['state'] = 'minimum preload'
        cse['grade'] = _grade(cse, ['tightening_factor', 'screw_e', 'clamped_e', 'tapped_e', 'stack'], led)
        checks.append(cse)
        cst = fx.check_screw_tension(f_max, fx.tensile_stress_area(d, p)['value'], screw_limit, phi, tension)
        cst['check'] = 'screw-tension-service'
        cst['grade'] = _grade(cst, ['screw_limit', 'screw_e', 'clamped_e', 'tapped_e', 'stack'], led)
        checks.append(cst)

    turns = dict(run_in=fx.run_in_turns(le * MM, p)['value'] if le is not None else None,
                 tighten=(f_max / ks / p) if ks else None,
                 basis='run-in = engaged length / P; tighten = F_max / k_s / P past snug (series springs)')
    turns['total'] = turns['run_in'] + turns['tighten'] if None not in (turns['run_in'], turns['tighten']) else None

    evaluated = [c for c in checks if c['status'] != 'not-evaluated']
    not_eval = [c['check'] for c in checks if c['status'] == 'not-evaluated']
    failed = [c['check'] for c in checks if c['status'] == 'fail']
    grade = 'invalid' if not_eval else ('provisional' if any(c['grade'] == 'provisional' for c in checks)
                                        else 'valid')
    bounded = [k for k in ('screw-tension-tightening', 'thread-strip', 'head-bearing') if k in limits]
    res.update(
        ok=True, grade=grade,
        status='fail' if failed else 'not-evaluated' if not evaluated else 'incomplete' if not_eval else 'pass',
        torque_nm=torque, governing=governing, capped_by=capped,
        bounded_by=bounded, not_bounded_by=[k for k in ('screw-tension-tightening', 'thread-strip', 'head-bearing')
                                            if k not in limits],
        preload_n=dict(max=f_max, min=f_min,
                       basis='F_max = T / %.6g m; F_min = F_max / alpha_A' % lever if f_min is not None else
                       'F_max = T / %.6g m; F_min not known (no tightening factor)' % lever),
        torque_terms_nm=tq['terms'], torque_shares=tq['shares'], lever_m=lever,
        checks=checks, failed=failed, not_evaluated=not_eval, turns=turns, stiffness=kinfo,
        inputs=led.inputs, provisional=led.provisional, missing=led.missing, limits=list(LIMITS),
        engine_version=fx.ENGINE_VERSION)
    if tool['mode'] == 'uncontrolled torque':
        res['torque_control'] = 'uncontrolled torque'
    else:
        res['torque_control'] = tool['mode']
    if governing and tmode is None and not_eval:
        res['warning'] = ('torque bounded only by %s; %s could not be evaluated, so it may exceed what they '
                          'allow' % (', '.join(bounded), ', '.join(n for n in not_eval)))
    return res, led


# ---- the analysis ------------------------------------------------------------------------------------------------

def joint_fastening(manager, joint='', assembly='', capability='', scatter_factor=None, scatter_basis='',
                    torque_nm=None, shear_load_n=None, tension_load_n=None, n_interfaces=1,
                    clamped_condition='', tapped_condition='', k_tau=1.0, apply=False, **_):
    """AnalysisCall `mech-joint-fastening` (see module doc)."""
    joint, assembly = str(joint or '').strip(), str(assembly or '').strip()
    all_joints = _rows(manager, 'MechJoint')
    if joint:
        rows = [j for j in all_joints if _g(j, 'name') == joint]
        if not rows:
            return dict(ok=False, status=404, error='Unknown MechJoint %r.' % joint)
    elif assembly:
        rows = [j for j in all_joints if _g(j, 'assembly_ref') == assembly]
        if not rows:
            return dict(ok=False, status=404, error='MechAssembly %r has no MechJoint rows.' % assembly)
    else:
        return dict(ok=False, status='refused', knob='joint or assembly',
                    error='Name a MechJoint (`joint`) or a MechAssembly (`assembly`).')
    opts = dict(capability=str(capability or '').strip(), scatter_factor=scatter_factor,
                scatter_basis=str(scatter_basis or '').strip(), torque_nm=_num(torque_nm),
                shear_load_n=_num(shear_load_n), tension_load_n=_num(tension_load_n),
                n_interfaces=int(_num(n_interfaces) or 1), clamped_condition=str(clamped_condition or '').strip(),
                tapped_condition=str(tapped_condition or '').strip(),
                k_tau=_num(k_tau) if _num(k_tau) is not None else 1.0)
    out, skipped = [], []
    for j in rows:
        a_name = _g(j, 'assembly_ref')
        instances = {_g(i, 'name'): i for i in _rows(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == a_name}
        geo = _geometry(manager, j, instances, _Ledger())
        if 'error' in geo:
            if joint:
                return dict(ok=False, status='refused', joint=joint, error=geo['error'])
            skipped.append(dict(joint=_g(j, 'name'), why=geo['error']))
            continue
        per = [_one(manager, j, s, geo, opts)[0] for s in geo['screws']]
        governing = min((r for r in per if r.get('torque_nm') is not None), key=lambda r: r['torque_nm'],
                        default=per[0])
        entry = dict(joint=_g(j, 'name'), screws=per, governing_screw=governing.get('screw'))
        if _bool(apply) and governing.get('torque_nm') is not None:
            pre = dict(torque_nm=round(governing['torque_nm'], 2), clamp_n=round(governing['preload_n']['max'], 1),
                       clamp_n_min=(round(governing['preload_n']['min'], 1)
                                    if governing['preload_n']['min'] is not None else None),
                       basis='derived: mech-joint-fastening (%s, %s), governing %s, %s; %s' % (
                           PROV, fx.ENGINE_VERSION, governing.get('governing'), governing.get('torque_control'),
                           fx.BASIS['iso16047']),
                       grade=governing['grade'])
            text = json.dumps(pre, sort_keys=True)
            if isinstance(j, dict):
                j['preload_json'] = text
            else:
                setattr(j, 'preload_json', text)
            entry['applied'] = pre
        out.append(entry)
    if _bool(apply) and any('applied' in e for e in out):
        _persist(manager, 'mech-joint-fastening')
    flat = [s for e in out for s in e['screws']]
    order = {'valid': 0, 'provisional': 1, 'invalid': 2}
    grade = max((s.get('grade', 'invalid') for s in flat), key=lambda g: order.get(g, 2), default='invalid')
    first = flat[0] if (joint and len(flat) == 1) else None
    result = dict(ok=True, analysis='mech-joint-fastening', joint=joint, assembly=assembly, grade=grade,
                  joints=out, skipped=skipped, applied=_bool(apply))
    if first is not None:                                 # one joint, one screw: its result at the top level too
        result.update({k: v for k, v in first.items() if k not in ('ok', 'joint')})
        result['grade'] = first.get('grade', grade)
    return result
