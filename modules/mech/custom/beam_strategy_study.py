"""
@module mech.custom.beam_strategy_study

mech-beam-strategy-study (EMBEDDED_PLAN_SET_REVIEW_R1 §8; Dustin 2026-11-28: "explore printing methods that can help
remedy the bending weakness through alternate supports being attached to the beam, maybe underneath it as an
additional part. Try multiple strategies to explore the different scenarios to see what is best and keep the
different results").

THE PROBLEM. A printed lattice beam with a T-slot on every face cannot print lying flat within a 45 deg overhang
limit (mech-lattice-print-rules), so mech-part-feasibility prints it STANDING: its length runs along the layer
stacking, the bending tension pulls the layers apart (`printed-Z`, the weak condition) and the piece length is
capped by the machine height, so a shelf beam is several pieces joined by splices (mech-beam-split).

ONE DUTY, SEVERAL STRATEGIES, EVERY RESULT KEPT. For one beam duty (span, simply supported, a load, a deflection
limit, a material, a lattice profile, an access profile or one capability) each registered strategy (STRATEGIES,
below) is evaluated and written as a MechBeamStrategyResult row; the duty is a MechBeamStudy row. Keys:
'<study>@r<revision>' and '<study>@r<revision>:<strategy>', revision = sha256[:12] of every input (parameters,
knobs, every material value and machine limit read, with their basis). The same inputs rewrite the same values
(nothing changes); a changed input writes a new revision beside the old one; nothing is deleted.

WHAT IS READ, NEVER DEFAULTED. Moduli, strengths, densities and friction come from the core material model
(materialsScience.material_view.value, by material and printed condition) or MechMaterialOption friction rows
(joint_fastening._friction), each recorded with its basis and prior flag; a missing one is named and its check is
`not-evaluated`. Geometry choices (rod size, strongback size, fastener spacing ...) are KNOBS (KNOBS below), each
stated with why. The section comes from the profile tree through the existing integrator (beam_mechanics).

MECHANICS (beam_mechanics): simply supported span, uniform load or central point load; Euler-Bernoulli bending
(shear deformation neglected: the FEM cross-check sizes it); transformed-section composites (full composite = the
upper bound, non-composite = the lower bound); unit-load deflection with joints.

THE JOINT MODEL (slice agg-1's core, minimal and stated):
  rigid             a joint adds nothing (upper bound on stiffness): a spliced beam equals the monolithic beam exactly
  knob (headline)   a joint in the ONLY part that carries the moment (S1, S2, S3, S6 splices) is a rotational spring
                    in series, theta = M / k, k = E I / l_j: the joint rotates like an extra l_j of that part
                    (l_j = KNOBS joint_length_mm, one section depth, uncited); a joint in one part of a COMPOSITE
                    (a beam splice under a continuous strongback, a strongback butt joint under the continuous beam)
                    leaves only the other part acting over a zone of length l_j centred on the joint
  pinned            a hinge in a simply supported span is a mechanism: reported as such, never a number
  splice (agg-1)    with splice_json (a named splice definition, custom/beam_splice: core stud or splice plate), the
                    one-part printed strategies (S1, S1z, S2, S6) take k_theta FROM THE JOINT MODEL as the headline
                    (delta_splice_mm, the joint's own checks at each splice, its parts in the parts list); the knob
                    value stays in every result, labelled as the stand-in. The composite strategies (S3, S4, S5) keep
                    their own joint treatment. Without splice_json nothing changes (same revisions).
The splice hardware (core stud, splice plates) is agg-1 and is not modelled: at every splice its tension check is
named `not-evaluated`; the closing force a core stud on the neutral axis would need is given (F = M A c / I, the same
law as post-tensioning). A joint in the middle fifth of the span (|x - L/2| <= L/10) is FLAGGED: there the moment is
>= 80 % (central load) or >= 96 % (uniform load) of the largest. Forbidden zones go to beam_split.split_positions.

MAKEABILITY: printed strategies are judged by mech-part-feasibility-for-profile (per scenario now / after-sign-offs /
once-built) or mech-part-feasibility (one capability). Standing strategies use the chosen orientation's maximum
piece. FLAT strategies (printed lying, printed-XY) need the print rules to pass lying flat; no seeded machine states
an overhang or bridge limit, so the study evaluates lying flat on a VIEW of the tree that adds, for each capability
lacking one, a knob row scale:max_overhang_deg = KNOBS flat_overhang_deg and dimension:max_bridge_length =
KNOBS flat_bridge_mm (basis knob, uncited: provisional). The view is not written anywhere. A strongback is a plain
rectangle printed lying flat (no overhang: every face vertical or horizontal), its piece limited by the bed
(axis-aligned or the diagonal rule, part_feasibility.orientation_max_piece) of the machine that prints the beam.

GRADES (coverage words): `valid` / `provisional` / `invalid` for the short-term stiffness and the evaluated strength
checks, with every prior, knob and missing value named; checks that cannot be evaluated are listed in open_checks.
The LONG-TERM line is separate: material_coverage.evaluate(material, 'creep', condition) for every printed part,
`invalid` today for every material (no creep data), named.

AnalysisCall entry points (seeded in mech_beam_strategy_seed):
  beam_strategy_study(manager, study, span_mm, material, profile, access_profile | capability, load_kg | load_n,
                      load_kind='udl', load_basis, deflection_ratio=200, deflection_basis, forbidden_json='[]',
                      strategies='', knobs_json='{}')                   -> mech-beam-strategy-study
  beam_strategy_compare(manager, study, revision='')                    -> mech-beam-strategy-compare (reads rows)
  beam_fem_cross_check(manager, material, condition, length_mm, depth_mm, load_n, refines_json)
                                                                        -> mech-beam-fem-cross-check
"""
from mech.custom import fastener_choice as _fc
import collections
import datetime
import hashlib
import json
import math
import types

from mech.custom import beam_mechanics as bm
from mech.custom.library_rows import _all, _g, _persist, _put

PROV = 'beam-strategy-study'
G0 = 9.80665                     #: standard gravity, m/s^2 (CGPM 1901 conventional value), for load_kg -> N
SHOWN_SCENARIOS = ('now', 'after-sign-offs', 'once-built')
TRUSTED = ('measured', 'cited')

#: Geometry and process knobs: (default, unit, why). None is a material value; every one is reported as a knob.
KNOBS = collections.OrderedDict([
    ('joint_length_mm', (30.0, 'mm', 'knob joint bound: a joint rotates like an extra l_j of the part it cuts '
                                     '(one section depth of the 30 mm beam); no splice stiffness is cited')),
    ('rod_thread', ('M6', '', 'S3 tension rod: the largest ISO coarse thread whose nominal diameter passes the core '
                              'bore of the 30 mm systems (6.8 mm tap-drill bore)')),
    ('rod_class', ('8.8', '', 'S3 rod property class (ISO 898-1 proof stress from fastener_classes); a DIN 976 '
                              'threaded rod is commonly sold as 4.8 or 8.8: state what is bought')),
    ('rod_material', ('carbon-steel', '', 'S3 rod and nut material in the core model (modulus, density, friction)')),
    ('tension_allow_mpa', (0.0, 'MPa', 'S3: the bottom fibre is held at <= this stress under the design load (0 = '
                                       'the whole printed section stays in compression)')),
    ('end_plate_mm', (3.0, 'mm', 'S3: steel end plate (30 x 30 mm, the section size) that spreads the preload over '
                                 'the end face; its thickness')),
    ('end_plate_material', ('s235', '', 'S3 end plate material')),
    ('strongback_b_mm', (30.0, 'mm', 'S4 printed strongback width (the beam width)')),
    ('strongback_h_mm', (12.0, 'mm', 'S4 printed strongback depth (printed lying flat, 12 mm tall on the bed)')),
    ('fastener_spacing_mm', (60.0, 'mm', 'S4 / S5 screw spacing along the beam bottom slot (two beam depths)')),
    ('stagger_mm', (60.0, 'mm', 'S4 stagger rule: no strongback joint within this distance of a beam splice (one '
                                'fastener spacing), and none in the middle fifth of the span')),
    ('flat_bar_material', ('aluminium-6063', '', 'S5a bought flat bar material')),
    ('flat_bar_condition', ('T6', '', 'S5a flat bar temper')),
    ('flat_bar_b_mm', (30.0, 'mm', 'S5a flat bar width')),
    ('flat_bar_t_mm', (6.0, 'mm', 'S5a flat bar thickness')),
    ('angle_material', ('carbon-steel', '', 'S5b bought angle material')),
    ('angle_leg_mm', (30.0, 'mm', 'S5b equal angle leg (30 x 30)')),
    ('angle_t_mm', (3.0, 'mm', 'S5b angle thickness')),
    ('reference_material', ('aluminium-6063', '', 'S0 bought extrusion alloy (6063 is the usual T-slot alloy)')),
    ('reference_condition', ('T6', '', 'S0 bought extrusion temper')),
    ('flat_overhang_deg', (45.0, 'deg', 'flat strategies: the overhang limit used where a machine states none (the '
                                        'common FDM rule of thumb; no machine row states one)')),
    ('flat_bridge_mm', (10.0, 'mm', 'flat strategies: the bridge limit used where a machine states none (no '
                                    'machine row states one)')),
    ('section_step_mm', (0.05, 'mm', 'section integration grid step (the value is taken at half this step; the '
                                     'change between the two is the stated resolution error)')),
])

# ---- the ledger: every value with its basis --------------------------------------------------------------------


class Ledger:
    """Every value a result used, by name: read (from a row, with its basis), knob (stated), or gap (missing)."""

    def __init__(self):
        self.entries = collections.OrderedDict()

    def read(self, name, value, unit, basis, source, material='', prop='', condition='', why=(), required=True):
        why = [w for w in why if w]
        self.entries[name] = dict(kind='read', value=value, unit=unit, basis=basis, source=source or '',
                                  material=material, property=prop, condition=condition, why='; '.join(why),
                                  provisional=bool(why), required=required)
        return value

    def knob(self, name, value, unit, why):
        self.entries[name] = dict(kind='knob', value=value, unit=unit, basis='knob', source='', why=why,
                                  provisional=True, required=True)
        return value

    def gap(self, name, why, required=True):
        self.entries[name] = dict(kind='gap', value=None, basis='missing', why=why, provisional=False,
                                  required=required)
        return None

    def merge(self, other):
        for k, v in other.entries.items():
            self.entries.setdefault(k, v)
        return self

    def gaps(self):
        e = self.entries
        return dict(priors=['%s (%s)' % (k, v['why']) for k, v in e.items() if v['kind'] == 'read' and v['provisional']],
                    knobs=['%s = %s %s (%s)' % (k, v['value'], v['unit'], v['why']) for k, v in e.items()
                           if v['kind'] == 'knob'],
                    missing=['%s (%s)' % (k, v['why']) for k, v in e.items() if v['kind'] == 'gap'])

    def grade(self):
        e = self.entries.values()
        if any(v['kind'] == 'gap' and v['required'] for v in e):
            return 'invalid'
        if any(v['provisional'] for v in e if v['kind'] != 'gap'):
            return 'provisional'
        return 'valid'


def _f(x, nd=6):
    """JSON-safe rounded float (numpy floats included); None stays None; inf -> None."""
    if x is None:
        return None
    x = float(x)
    if math.isinf(x) or math.isnan(x):
        return None
    return round(x, nd)


_UNIT_SCALE = {'Pa': 1e-6, 'kg/m3': 1e-6, '-': 1.0, '': 1.0}     # -> MPa, g/mm^3


def read_material(manager, led, label, material, prop, condition='', required=True):
    """One core value in mech units (MPa for moduli and strengths, g/mm^3 for density), recorded with its basis."""
    from materialsScience import material_view as mv
    hit = mv.value(manager, material, prop, condition=condition)
    name = '%s.%s' % (label, prop) + ('@' + condition if condition else '')
    if hit is None or hit.get('value') is None:
        return led.gap(name, '%s holds no %s%s' % (material, prop, ' in condition %s or unconditioned' % condition
                                                   if condition else ''), required=required)
    why = []
    if hit.get('basis') not in TRUSTED:
        why.append('basis %s' % hit.get('basis'))
    if hit.get('is_prior'):
        why.append('prior (verify)')
    if condition and hit.get('condition') != condition:
        why.append('condition %s holds no %s: the unconditioned value is used' % (condition, prop))
    v = float(hit['value']) * _UNIT_SCALE.get(hit.get('unit') or '', 1.0)
    return led.read(name, v, {'Pa': 'MPa', 'kg/m3': 'g/mm3'}.get(hit.get('unit'), hit.get('unit')),
                    hit.get('basis'), hit.get('source'), material, prop, hit.get('condition') or '', why, required)


def _option_of(manager, core):
    for o in _all(manager, 'MechMaterialOption'):
        if _g(o, 'msci_material_ref') == core or _g(o, 'name') == core:
            return _g(o, 'name')
    return ''


def read_friction(manager, led, label, core_a, core_b, which='mu_static', required=False):
    """mu for a material pair from MechMaterialOption friction rows (joint_fastening._friction)."""
    from mech.custom import joint_fastening as jf
    a, b = _option_of(manager, core_a), _option_of(manager, core_b)
    jl = jf._Ledger()
    mu = jf._friction(manager, jl, label, a, b, which)
    name = '%s (%s on %s, %s)' % (label, core_a, core_b, which)
    if mu is None:
        return led.gap(name, jl.missing.get(label, 'no friction row'), required=required)
    ent = jl.inputs[label]
    return led.read(name, mu, '-', ent['basis'], ent['basis'], prop='friction ' + which,
                    why=[ent['why']] if ent['why'] else [], required=required)


# ---- parts -----------------------------------------------------------------------------------------------------

def make_part(manager, led, name, role, shape, material, condition, printed, ductile=False):
    """A structural part: its shape (y from the beam bottom), modulus and strength limits read with their basis."""
    E = read_material(manager, led, name, material, 'youngsModulus', condition)
    rho = read_material(manager, led, name, material, 'density', condition, required=False)
    if ductile:
        fy = read_material(manager, led, name, material, 'yieldStrength', condition)
        ft, fc, rule = fy, fy, 'ductile metal: yield strength for both tension and compression'
    else:
        ft = read_material(manager, led, name, material, 'tensileStrength', condition)
        fc = read_material(manager, led, name, material, 'compressiveStrength', condition, required=False)
        rule = 'printed polymer: tensile strength (tension side), compressive strength (compression side)'
    return dict(name=name, role=role, shape=shape, E=E, rho=rho, ft=ft, fc=fc, material=material,
                condition=condition, printed=printed, ductile=ductile, rule=rule)


def _check(check, part, where, demand, capacity, units='MPa', missing='', formula='', extra=None):
    out = dict(check=check, part=part, where=where, units=units, formula=formula)
    if demand is None or capacity is None:
        out.update(status='not-evaluated', demand=_f(demand, 4), capacity=None, margin=None,
                   missing=missing or 'capacity')
    else:
        m = bm.margin(demand, capacity)
        out.update(status='pass' if capacity >= demand else 'fail', demand=_f(demand, 4), capacity=_f(capacity, 4),
                   margin=_f(m, 4), utilisation=_f(demand / capacity, 4) if capacity else None, missing='')
    if extra:
        out.update(extra)
    return out


def stress_checks(parts, stresses, where):
    """Tension and compression checks of each part from fibre_stresses()."""
    out = []
    for p, s in zip(parts, stresses):
        cond = p['condition'] or 'unconditioned'
        if s['tension'] > 1e-12:
            out.append(_check('bending tension', p['name'], where, s['tension'], p['ft'],
                              missing='%s %s strength (%s)' % (p['material'], 'yield' if p['ductile'] else 'tensile',
                                                               cond),
                              formula=p['rule']))
        if s['compression'] < -1e-12:
            out.append(_check('bending compression', p['name'], where, -s['compression'], p['fc'],
                              missing='%s %s strength (%s)' % (p['material'], 'yield' if p['ductile'] else
                                                               'compressive', cond),
                              formula=p['rule']))
    return out


# ---- sections ----------------------------------------------------------------------------------------------------

_SECTION_CACHE = {}


def profile_section(manager, profile, step):
    """(shape with its bottom at y = 0, info) of a MechExtrusionProfile's section, by the existing integrator at
    step / 2 with the change from step as the resolution error. None + why when the row cannot be evaluated."""
    from mech.custom.families import extrusion_lattice as el
    row = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == profile), None)
    if row is None:
        return None, 'no MechExtrusionProfile named %r (run mech-extrusion-refresh)' % profile
    spec = json.loads(_g(row, 'spec_json') or '{}')
    key = json.dumps(dict(spec=spec, step=step), sort_keys=True)
    if key not in _SECTION_CACHE:
        try:
            spec_c = el.normalize(spec)
        except ValueError as e:
            return None, 'profile %s: %s' % (profile, e)
        sysd = el.SYSTEMS.get(spec_c['system'], {})
        srow = next((r for r in _all(manager, 'MechExtrusionSystem') if _g(r, 'name') == spec_c['system']), None)
        if srow is not None:
            from mech.custom.lattice_print_rules import system_values
            sysd = system_values(srow)[0]
        tree, _features, bounds = el.profile_tree(spec_c, system=sysd)
        s = bm.section_with_error(tree, bounds, step)
        _SECTION_CACHE[key] = (s, dict(system=spec_c['system'], bore_mm=float(sysd.get('bore_mm') or 0.0),
                                       end_tap=sysd.get('end_tap', ''), spec=spec_c,
                                       row_ixx_mm4=float(_g(row, 'ixx_mm4') or 0.0),
                                       row_area_mm2=float(_g(row, 'area_mm2') or 0.0)))
    s, info = _SECTION_CACHE[key]
    shape = bm.shifted(s, -s['y_bot'], label='profile %s' % profile)
    return shape, dict(info, profile=profile, resolution=s['resolution'], step_mm=s['step_mm'],
                       formula=s['formula'])


# ---- makeability -------------------------------------------------------------------------------------------------

def _beam_variant(manager, profile, material, L):
    """A MechExtrusionBeam of one profile segment and its MechPartVariant (mech-part-from-source), by name."""
    from mech import mech_extrusion_basis as xrows
    from mech.custom import extrusion_rows as er
    from mech.custom.part_source import part_from_source
    name = 'bss-beam-%s-%s-L%g' % (profile, material, L)
    row = er._beam(manager, name)
    if row is None:
        row = _put(manager, xrows.MechExtrusionBeam, dict(
            name=name, label='Beam strategy study: %g mm of %s in %s' % (L, profile, material), listed='yes',
            beam_json=json.dumps(dict(units='mm', process='printed', segments=[dict(length_mm=float(L),
                                                                                    profile_ref=profile)]),
                                 sort_keys=True), material_ref=material))
    if _g(row, 'status') != 'valid' or not _g(row, 'evaluated_at'):
        er._beam_evaluate_row(manager, row)
    made = part_from_source(manager, source='MechExtrusionBeam:' + name)
    return (made.get('variant'), made) if made.get('ok') else (None, made)


def flat_view(manager, overhang_deg, bridge_mm):
    """A read-only view of the tree in which every capability lacking scale:max_overhang_deg or
    dimension:max_bridge_length has a KNOB row for it (basis knob, uncited). Nothing is written."""
    tables = dict(manager.objectTables)
    lims = dict(tables.get('ManufacturingLimit') or {})
    have = {(_g(r, 'capability_ref'), _g(r, 'group'), _g(r, 'key')) for r in lims.values()}
    added = []
    for cap in [_g(c, 'name') for c in _all(manager, 'ManufacturingCapability')]:
        for group, key, val, unit in (('scale', 'max_overhang_deg', overhang_deg, 'deg'),
                                      ('dimension', 'max_bridge_length', bridge_mm, 'mm')):
            if (cap, group, key) in have:
                continue
            n = '%s:%s:%s' % (cap, group, key)
            lims[n] = dict(name=n, capability_ref=cap, group=group, key=key, kind='value', value=float(val),
                           text_value='', unit=unit, basis='knob', source='', is_prior=True, material_scope='',
                           condition_scope='', provenance_id=PROV + ' (view only, not written)')
            added.append(n)
    tables['ManufacturingLimit'] = lims
    return types.SimpleNamespace(objectTables=tables, idList=[]), added


class _Make:
    """Makeability per scenario (or for one capability), cached per variant and view."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.cache = {}

    def scenarios(self, variant, view):
        m, key = (self.ctx.flat_manager() if view == 'flat' else self.ctx.manager), (variant, view)
        if key in self.cache:
            return self.cache[key]
        c = self.ctx
        if c.access_profile:
            from mech.custom.profile_feasibility import part_feasibility_for_profile
            pf = part_feasibility_for_profile(m, variant=variant, profile=c.access_profile, material=c.material)
            if not pf.get('ok'):
                out = dict(ok=False, error=pf.get('error'), scenarios=[])
            else:
                rows = []
                for s in pf['scenarios']:
                    if s['scenario'] not in SHOWN_SCENARIOS:
                        continue
                    b = s.get('best') or {}
                    rows.append(dict(scenario=s['scenario'], capability=b.get('capability', ''),
                                     verdict=b.get('verdict', ''), grade=b.get('grade', ''),
                                     gaps=b.get('gaps') or [], needs=b.get('needs') or [],
                                     uncited=[u.get('limit') if isinstance(u, dict) else u
                                              for u in b.get('uncited') or []],
                                     answer=s.get('answer', ''), excluded=s.get('excluded', [])))
                out = dict(ok=True, scenarios=rows, profile=c.access_profile)
        else:
            out = dict(ok=True, scenarios=[dict(scenario='capability', capability=c.capability, verdict='', grade='',
                                                gaps=[], needs=[], uncited=[], answer='', excluded=[])])
        self.cache[key] = out
        return out

    def pieces(self, variant, cap, view, mode):
        """{ok, M, orientation, condition, how, fits, failing} for one capability; mode standing | flat."""
        from mech.custom.part_feasibility import part_feasibility
        key = ('pieces', variant, cap, view, mode)
        if key in self.cache:
            return self.cache[key]
        m = self.ctx.flat_manager() if view == 'flat' else self.ctx.manager
        f = part_feasibility(m, variant=variant, material=self.ctx.material, capability=cap)
        if not f.get('ok'):
            out = dict(ok=False, why=f.get('error', 'refused'))
        elif mode == 'standing':
            ch = f.get('chosen_orientation') or {}
            if not ch:
                out = dict(ok=False, why='no orientation passes on %s: %s' % (cap, '; '.join(f.get('refusals') or [])))
            else:
                out = dict(ok=True, M=float(ch['max_piece_length_mm']), orientation=ch['orientation'],
                           condition=ch['material_condition'], fits=bool(ch['fits']), how=ch['max_piece_how'],
                           verdict=f['verdict'], grade=f['grade'], gaps=f['gaps'])
        else:
            lying = [o for o in f.get('orientations') or [] if o['orientation'].startswith('lying')]
            ok = [o for o in lying if o.get('print_rules') == 'pass' and o.get('max_piece_length_mm')]
            if not ok:
                fail = sorted({w.get('words', str(w)) if isinstance(w, dict) else str(w)
                               for o in lying for w in o.get('print_rules_failing') or []})
                ne = sorted({str(w) for o in lying for w in o.get('print_rules_not_evaluated') or []})
                out = dict(ok=False, why='no lying orientation passes the print rules on %s%s%s' % (
                    cap, (': ' + '; '.join(fail[:6])) if fail else '', (' (not evaluated: %s)' % '; '.join(ne[:3]))
                    if ne else ''), failing=fail, not_evaluated=ne)
            else:
                best = max(ok, key=lambda o: (bool(o['fits']), o['max_piece_length_mm']))
                out = dict(ok=True, M=float(best['max_piece_length_mm']), orientation=best['orientation'],
                           condition=best['material_condition'], fits=bool(best['fits']), how=best['max_piece_how'],
                           verdict=f['verdict'], grade=f['grade'], gaps=f['gaps'])
        self.cache[key] = out
        return out

    def limits(self, cap):
        from mech.custom.part_feasibility import _Limits
        lim = _Limits(self.ctx.manager, cap, self.ctx.material)
        env = [lim.get('dimension:build_%s' % a, need=False) for a in 'xyz']
        return None if None in env else tuple(float(e['value']) for e in env)


def split(L, M, fits, forbidden):
    from mech.custom.beam_split import split_positions
    if fits and L <= M + 1e-9:
        return dict(ok=True, n=1, joints_mm=[], lengths_mm=[L], rule='one piece (%g <= %g mm)' % (L, M))
    return split_positions(L, M, forbidden)


# ---- the strategy registry ---------------------------------------------------------------------------------------

STRATEGIES = collections.OrderedDict()


def strategy(key, label, description, adds, stiffness, strength, kind, bounds=('',)):
    """Register a strategy: kind = bought | standing | flat; bounds = the attachment bounds it writes."""
    def deco(fn):
        STRATEGIES[key] = dict(key=key, label=label, description=description, adds=adds, stiffness=stiffness,
                               strength=strength, kind=kind, bounds=bounds, fn=fn)
        return fn
    return deco


class _Ctx:
    pass


def _long_term(manager, parts):
    from materialsScience.material_coverage import evaluate
    lines = []
    for p in parts:
        if not p.get('printed') and not p.get('creep_check'):
            continue
        e = evaluate(manager, p['material'], 'creep', p['condition'])
        lines.append(dict(part=p['name'], material=p['material'], condition=p['condition'],
                          status=e.get('status', 'invalid') if e.get('ok') else 'invalid',
                          missing=[x.get('property') for x in e.get('missing') or []] if e.get('ok') else [],
                          why=('sustained load: creep deflection and creep rupture need creepModulus and '
                               'creepRuptureStrength, which %s does not hold' % p['material'])
                          if e.get('ok') and e.get('status') == 'invalid' else (e.get('error') or '')))
    if not lines:
        return dict(status='not-applicable', lines=[], words='no printed part carries the load long-term')
    st = 'invalid' if any(x['status'] == 'invalid' for x in lines) else \
        'provisional' if any(x['status'] == 'provisional' for x in lines) else 'valid'
    return dict(status=st, lines=lines, words='long-term (creep): %s - %s' % (st, '; '.join(
        '%s (%s, %s): %s' % (x['part'], x['material'], x['condition'] or 'unconditioned', x['status'])
        for x in lines)))


def _mass(part_len_mm, area, rho):
    return None if rho is None else area * part_len_mm * rho


def _variant_mass(manager, variant):
    r = next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == variant), None)
    if r is None:
        return None, 'no MechPartVariant %s' % variant
    m = _g(r, 'mass_g', -1)
    return (float(m), _g(r, 'mass_g_basis', '')) if isinstance(m, (int, float)) and m >= 0 else \
        (None, '%s mass not held (mass_g %s)' % (variant, m))


def _parts_summary(items):
    """items: [{item, kind printed|bought|fastener|splice, count, mass_g (None = unknown), why}]."""
    known = all(i['mass_g'] is not None for i in items)
    total = sum(i['mass_g'] * 1 for i in items if i['mass_g'] is not None)
    return dict(items=items, part_count=sum(int(i['count']) for i in items),
                printed_count=sum(int(i['count']) for i in items if i['kind'] == 'printed'),
                bought_count=sum(int(i['count']) for i in items if i['kind'] in ('bought', 'fastener')),
                mass_known_g=_f(total, 1), mass_complete=known,
                mass_unknown=[i['item'] for i in items if i['mass_g'] is None],
                mass_words=('%.1f g' % total) if known else ('%.1f g known + unknown: %s' % (
                    total, ', '.join('%s (%s)' % (i['item'], i.get('why', '')) for i in items if i['mass_g'] is None))))


# ---- shared evaluation of one layout -----------------------------------------------------------------------------

def _deflections(ctx, EI, joint_springs=(), zones=()):
    """(rigid, knob) deflection dicts. joint_springs: [x] joints in the only part (spring k = EI / l_j); zones:
    [(x, EI_zone)] joints in one part of a composite."""
    L, lj = ctx.L, ctx.knobs['joint_length_mm']
    rigid = bm.deflection(L, ctx.load, EI)
    knob = bm.deflection(L, ctx.load, EI, zones=[(x - lj / 2, x + lj / 2, e) for x, e in zones],
                         springs=[(x, EI / lj) for x in joint_springs])
    return rigid, knob


def _deflection_checks(ctx, stf):
    return [_check('deflection, %s joints' % w, 'beam', 'mid-span', stf.get(k), ctx.dlim, units='mm',
                   missing='a modulus', formula='delta_mid by the unit-load method <= span / %g' % (ctx.L / ctx.dlim))
            for w, k in (('rigid', 'delta_rigid_mm'), ('knob', 'delta_knob_mm'))]


def _defl_words(d):
    return d['delta'] if d.get('ok') else None


def _joint_rows(ctx, joints, label):
    out = []
    for x in joints:
        Mx = bm.moment(ctx.L, ctx.load, x)
        out.append(dict(part=label, at_mm=_f(x, 3), moment_nmm=_f(Mx, 2), moment_fraction=_f(Mx / ctx.Mmax, 4),
                        middle_fifth=bm.middle_flag(ctx.L, x),
                        flag=('JOINT IN THE MIDDLE FIFTH OF THE SPAN (%.0f %% of the largest moment): the worst place'
                              % (100 * Mx / ctx.Mmax)) if bm.middle_flag(ctx.L, x) else ''))
    return out


def _scenario_layouts(ctx, variant, view, mode):
    """[(scenario row, pieces info, split)] for the shown scenarios; unmakeable ones carry ok False."""
    sc = ctx.make.scenarios(variant, view)
    out = []
    if not sc.get('ok'):
        return [], sc.get('error')
    for s in sc['scenarios']:
        if not s['capability']:
            reasons = sorted({'%s: %s' % (e['capability'], e['reason'][:240]) for e in s.get('excluded') or []
                              if e.get('reason')})
            out.append((s, dict(ok=False, why='%s (%s)' % (s.get('answer') or 'no tool in this scenario',
                                                           '; '.join(reasons[:4]) or 'none admitted')), None))
            continue
        pc = ctx.make.pieces(variant, s['capability'], view, mode)
        if not pc['ok']:
            out.append((s, pc, None))
            continue
        sp = split(ctx.L, pc['M'], pc['fits'], ctx.forbidden)
        out.append((s, pc, sp))
    return out, ''


def _headline(per):
    for p in per:
        if p.get('makeable'):
            return p
    return None


def _make_words(s, pc, sp):
    if sp is not None and not sp.get('ok'):
        return '%s: %s, no split exists (%s)' % (s['scenario'], s['capability'], sp.get('error', ''))
    if sp is None:
        return '%s: not makeable (%s)' % (s['scenario'], pc.get('why', ''))
    return '%s: %s, %s, %d piece%s %s' % (s['scenario'], s['capability'], pc['orientation'], sp['n'],
                                          '' if sp['n'] == 1 else 's', sp['lengths_mm'])


# ---- S0 ----------------------------------------------------------------------------------------------------------

@strategy('S0', 'S0 reference: bought aluminium extrusion',
          'Buy a 30 x 30 aluminium T-slot extrusion of the same size, cut to length. No printing, no joints. The '
          'yardstick every printed strategy is compared with.',
          adds='one bought extrusion (procure route)',
          stiffness='E (aluminium, from the core) x I of the 30-4 lattice section (Polari layout like 8020 30-3030; '
                    'the vendor section is not held)',
          strength='bending stress M c / I against the yield strength of the alloy and temper', kind='bought')
def _s0(ctx, bound):
    led = Ledger()
    k = ctx.knobs
    led.knob('reference_material', k['reference_material'], '', KNOBS['reference_material'][2])
    led.knob('section', ctx.profile, '', 'the 30-4 lattice section (Polari layout, not the vendor drawing; the '
                                          'vendor Ixx is not held): an approximation of the bought profile')
    p = make_part(ctx.manager, led, 'extrusion', 'beam', ctx.beam_shape, k['reference_material'],
                  k['reference_condition'], printed=False, ductile=True)
    out = _single_layout(ctx, led, p, joints=[])
    mass = _mass(ctx.L, ctx.beam_shape['A'], p['rho'])
    out['parts'] = _parts_summary([dict(item='aluminium extrusion %s, %g mm' % (ctx.profile, ctx.L), kind='bought',
                                        count=1, mass_g=mass, why='' if mass is not None else 'density missing')])
    out['makeability'] = dict(route='procure', scenarios=[dict(scenario=s, capability='(bought)', pieces=1,
                                                               makeable=True, words='bought: no machine needed')
                                                          for s in ctx.scenario_names],
                              words='bought in one length and cut to %g mm; no supplier offering rows are held, so '
                                    'price and lead time are not evaluated' % ctx.L)
    out['explanation'] = (
        'A bought aluminium extrusion is one solid-walled piece with no layers and no joints, so it is as stiff as '
        'its section allows: E*I = %.3g N mm^2, deflecting %.2f mm under the load against the %.2f mm limit, with '
        'its peak stress %.1f MPa far below the alloy\'s yield. It is the yardstick. What limits it: it must be '
        'bought (cost, lead time), and the section here is Polari\'s 30-4 layout, not the vendor\'s drawing, so '
        'the number is an approximation of the real profile.' % (
            out['stiffness']['EI'], out['stiffness']['delta_knob_mm'] or -1, ctx.dlim,
            out['strength']['peak_tension_mpa'] or 0))
    return out, led


def _single_layout(ctx, led, p, joints, closure=True):
    """A one-part beam (S0, S1, S2, S6): stiffness with splice springs, stresses at mid-span, joint rows."""
    EI = p['E'] * p['shape']['I'] if p['E'] else None
    model = bm.non_composite([p]) if EI else None
    if EI is None:
        return dict(stiffness=dict(EI=None, delta_rigid_mm=None, delta_knob_mm=None, words='E missing'),
                    strength=dict(checks=[], peak_tension_mpa=None), joints=[], checks=[])
    rigid, knob = _deflections(ctx, EI, joint_springs=joints)
    st = bm.fibre_stresses(ctx.Mmax, [p], model)
    checks = stress_checks([p], st, 'mid-span (M max = %.1f N mm)' % ctx.Mmax)
    jr = _joint_rows(ctx, joints, p['name'])
    s = p['shape']
    c_b = s['y_c'] - s['y_bot']
    for j in jr:
        Mx = j['moment_nmm']
        j['closing_force_n'] = _f(Mx * c_b * s['A'] / s['I'], 2)
        j['model'] = ('butt joint of two pieces: the compression side bears by contact; the tension side needs splice '
                      'hardware (core stud / plates, agg-1: not modelled). A core stud on the neutral axis keeps the '
                      'joint closed only while its preload >= M A c / I = %.1f N' % j['closing_force_n'])
        checks.append(_check('splice tension (hardware)', p['name'], 'splice at %g mm' % j['at_mm'],
                             Mx * c_b / s['I'], None, missing='splice hardware model (agg-1: core stud / splice '
                                                              'plates not chosen)',
                             extra=dict(note='the tension the splice hardware must carry at the bottom fibre')))
    stf = dict(EI=_f(EI, 1), I_mm4=_f(s['I'], 1), A_mm2=_f(s['A'], 2), E_mpa=_f(p['E'], 1),
               delta_rigid_mm=_f(_defl_words(rigid), 4), delta_knob_mm=_f(_defl_words(knob), 4),
               delta_pinned='mechanism (a hinge in a simply supported span)' if joints else 'no joints',
               limit_mm=_f(ctx.dlim, 4), closed_form_mm=_f(bm.closed_form_deflection(ctx.L, ctx.load, EI), 4))
    stf['passes_rigid'] = stf['delta_rigid_mm'] is not None and stf['delta_rigid_mm'] <= ctx.dlim
    stf['passes_knob'] = stf['delta_knob_mm'] is not None and stf['delta_knob_mm'] <= ctx.dlim
    checks += _deflection_checks(ctx, stf)
    if getattr(ctx, 'splice', None) and getattr(ctx, 'splice_profile', None) and joints:
        checks += _splice_layout(ctx, led, p, joints, EI, stf, jr)
    return dict(stiffness=stf, strength=dict(checks=checks, peak_tension_mpa=_f(st[0]['tension'], 4),
                                             peak_compression_mpa=_f(st[0]['compression'], 4),
                                             condition=p['condition'] or 'unconditioned'),
                joints=jr, checks=checks, parts_struct=[p])


def _splice_layout(ctx, led, p, joints, EI, stf, jr):
    """agg-1: a NAMED SPLICE DEFINITION (beam_splice) in place of the knob joint: k_theta from the joint model,
    the spliced deflection, and the joint's checks at each splice. The knob values stay (labelled)."""
    from mech.custom import beam_splice as bs
    sp = ctx.splice
    d = bs.define(ctx.manager, led, sp['kind'], ctx.splice_profile, p['material'], p['condition'], 'N', sp['knobs'])
    stf['splice'] = dict(kind=sp['kind'], profile=ctx.splice_profile, ok=bool(d.get('ok')))
    if not d.get('ok'):
        stf.update(delta_splice_mm=None, passes_splice=False)
        stf['splice'].update(refused=d.get('why'))
        return [_check('deflection, %s splice' % sp['kind'], 'beam', 'mid-span', None, ctx.dlim, units='mm',
                       missing='splice %s refused on %s: %s' % (sp['kind'], ctx.splice_profile, d.get('why')))]
    k = d['k_theta']
    sd = bm.deflection(ctx.L, ctx.load, EI, springs=[(x, k) for x in joints]) if k is not None else None
    stf.update(delta_splice_mm=_f(sd['delta'], 4) if sd and sd.get('ok') else None)
    stf['passes_splice'] = stf['delta_splice_mm'] is not None and stf['delta_splice_mm'] <= ctx.dlim
    stf['splice'].update(k_theta=_f(k, 1), bound=d['k_theta_bound'], formula=d.get('formula'),
                         parts=[dict(role=q['role'], count=q['count'], label=q.get('label')) for q in d['parts']])
    out = [_check('deflection, %s splice' % sp['kind'], 'beam', 'mid-span', stf['delta_splice_mm'], ctx.dlim,
                  units='mm', missing='splice k_theta', formula='unit-load method with k_theta = %s (%s)' % (
                      ('%.4g' % k) if k is not None else '?', d['k_theta_bound']))]
    for j in jr:
        x = j['at_mm']
        for c in bs.joint_checks(d, bm.moment(ctx.L, ctx.load, x), bm.shear(ctx.L, ctx.load, x),
                                 'splice at %g mm' % x, p['material'], p['condition']):
            out.append(dict(c, part=p['name']))
        j['splice'] = sp['kind']
    ctx.splice_used = d
    return out


# ---- S1 / S1z / S2 / S6: one printed part with splices ---------------------------------------------------------

def _spliced_printed(ctx, led, shape, variant, view, mode, label, forbidden_extra=()):
    saved = ctx.forbidden
    ctx.forbidden = list(ctx.forbidden) + [list(z) for z in forbidden_extra]
    try:
        lays, err = _scenario_layouts(ctx, variant, view, mode)
    finally:
        ctx.forbidden = saved
    if err:
        return dict(status='refused', error=err)
    per = []
    for s, pc, sp in lays:
        row = dict(scenario=s['scenario'], capability=s['capability'], words=_make_words(s, pc, sp),
                   profile_verdict=s.get('verdict'), profile_grade=s.get('grade'), needs=s.get('needs'))
        if sp is None or not sp.get('ok'):
            row.update(makeable=False, why=pc.get('why') if sp is None else sp.get('error'))
            per.append(row)
            continue
        cond = pc['condition']
        sled = Ledger()
        p = make_part(ctx.manager, sled, label, 'beam', shape, ctx.material, cond, printed=True)
        lay = _single_layout(ctx, sled, p, sp['joints_mm'])
        row.update(makeable=True, orientation=pc['orientation'], condition=cond, max_piece_mm=_f(pc['M'], 3),
                   max_piece_how=pc['how'], pieces=sp['n'], lengths_mm=sp['lengths_mm'], joints_mm=sp['joints_mm'],
                   split_rule=sp.get("rule"), layout=lay, ledger=sled, beam_part=p)
        per.append(row)
    return dict(status='evaluated', per=per)


def _finish_spliced(ctx, led, res, label, plain, piece_item):
    """Common result assembly for the one-part printed strategies."""
    per = res['per']
    head = _headline(per)
    out = dict(makeability=dict(route='print', view=res.get('view', ''), scenarios=[
        {k: v for k, v in p.items() if k not in ('layout', 'ledger', 'beam_part')} for p in per]))
    if head is None:
        out.update(status='not-makeable', stiffness={}, strength=dict(checks=[]), joints=[], checks=[],
                   parts=_parts_summary([]), explanation=plain(None, per))
        return out
    led.merge(head['ledger'])
    lay = head['layout']
    for p in per:
        if p.get('makeable'):
            p_l = p['layout']
            p['delta_rigid_mm'] = p_l['stiffness']['delta_rigid_mm']
            p['delta_knob_mm'] = p_l['stiffness']['delta_knob_mm']
            p['flags'] = [j['flag'] for j in p_l['joints'] if j['flag']]
    out['makeability']['scenarios'] = [{k: v for k, v in p.items() if k not in ('layout', 'ledger', 'beam_part')}
                                       for p in per]
    out['makeability']['headline'] = head['scenario']
    rho = head['beam_part']['rho']
    n = head['pieces']
    items = [piece_item(head, rho)]
    used = head['layout']['stiffness'].get('splice') if getattr(ctx, 'splice', None) else None
    if n > 1 and used and used.get('ok'):
        for q in used.get('parts') or []:
            items.append(dict(item='splice %s: %s x %d per joint x %d joints' % (ctx.splice['kind'], q['label'],
                                                                                q['count'], n - 1),
                              kind='fastener' if q['role'] in ('screw', 'captive nut', 'stud') else 'splice',
                              count=q['count'] * (n - 1), mass_g=None, why='splice part mass: mech-beam-splice'))
    elif n > 1:
        items.append(dict(item='splice hardware x %d (kind not chosen: agg-1)' % (n - 1), kind='splice', count=n - 1,
                          mass_g=None, why='splice kind not chosen (agg-1)'))
    out.update(status='evaluated', stiffness=dict(lay['stiffness'], scenario=head['scenario']),
               strength=lay['strength'], joints=lay['joints'], checks=lay['checks'], parts=_parts_summary(items),
               parts_struct=lay['parts_struct'], headline=head)
    out['explanation'] = plain(out, per)
    return out


def _printed_piece_item(ctx, shape, what):
    def item(head, rho):
        m = _mass(ctx.L, shape['A'], rho)
        return dict(item='%s: %d printed piece%s %s mm (%s, %s)' % (what, head['pieces'], '' if head['pieces'] == 1
                                                                    else 's', head['lengths_mm'], head['orientation'],
                                                                    head['condition']),
                    kind='printed', count=head['pieces'], mass_g=m, why='' if m is not None else 'density missing')
    return item


def _plain_spliced(ctx, name, how_it_works):
    def words(out, per):
        if out is None:
            return ('%s %s It cannot be made under the given tools: %s.' % (name, how_it_works, '; '.join(
                '%s: %s' % (p['scenario'], p.get('why', '')) for p in per)))
        st, h = out['stiffness'], out['headline']
        flags = [j for j in out['joints'] if j['middle_fifth']]
        tens = next((c for c in out['checks'] if c['check'] == 'bending tension'), None)
        return ('%s %s In the %s scenario it is %d piece%s on %s (%s, %s along the length): E*I = %.3g N mm^2, '
                'deflection %.2f mm with rigid joints and %.2f mm with the knob joints against the %.2f mm limit; '
                'peak bending tension %.2f MPa against %s MPa (%s). %s What limits it: %s' % (
                    name, how_it_works, h['scenario'], h['pieces'], '' if h['pieces'] == 1 else 's',
                    h['capability'], h['orientation'], h['condition'], st['EI'] or -1, st['delta_rigid_mm'] or -1,
                    st['delta_knob_mm'] or -1, ctx.dlim, (tens or {}).get('demand') or 0,
                    (tens or {}).get('capacity'), (tens or {}).get('status', 'n/a'),
                    ('A splice falls in the middle fifth of the span at %s mm, where the moment is largest. ' %
                     ', '.join('%g' % j['at_mm'] for j in flags)) if flags else '',
                    'the layer direction (strength in %s), the splices (their hardware is not designed yet), and '
                    'creep under a sustained load (no data).' % h['condition']))
    return words


@strategy('S1', 'S1 standing print, spliced (today\'s default)',
          'Print the slotted lattice beam standing on end, in pieces as tall as the machine allows, and join the '
          'pieces end to end with splices. Bending pulls the layers apart on the tension side (printed-Z).',
          adds='splices between pieces (kind not chosen yet: agg-1)',
          stiffness='E (printed-Z) x I of the lattice section; splices as rotational springs (rigid and knob bounds)',
          strength='M c / I at mid-span against the printed-Z tensile strength; at each splice the tension the '
                   'hardware must carry (not modelled) and the closing force a core stud would need',
          kind='standing')
def _s1(ctx, bound, forbidden_extra=(), key='S1'):
    led = Ledger()
    led.knob('joint_length_mm', ctx.knobs['joint_length_mm'], 'mm', KNOBS['joint_length_mm'][2])
    ctx.splice_profile = ctx.profile                       # agg-1: a stated splice definition applies here
    try:
        res = _spliced_printed(ctx, led, ctx.beam_shape, ctx.beam_variant, 'real', 'standing', 'beam',
                               forbidden_extra)
    finally:
        ctx.splice_profile = None
    if res['status'] != 'evaluated':
        return dict(status='refused', explanation=res.get('error')), led
    how = ('It is printed standing on end, so its layers stack along the length: the bending tension at the bottom '
           'face pulls them apart.')
    if forbidden_extra:
        how += (' The splices are kept out of the middle fifth of the span (forbidden zone %g..%g mm, passed to '
                'beam_split.split_positions).' % tuple(forbidden_extra[0]))
    return _finish_spliced(ctx, led, res, key, _plain_spliced(ctx, 'A standing printed beam in pieces.', how),
                           _printed_piece_item(ctx, ctx.beam_shape, 'beam %s' % ctx.profile)), led


@strategy('S1z', 'S1z standing print, spliced, no splice in the middle fifth',
          'S1 with the splices moved out of the middle fifth of the span (where the moment is largest), using '
          'beam_split\'s forbidden zones. Added because the common machines put a splice exactly at mid-span.',
          adds='as S1 (one more piece where the zone forces it)',
          stiffness='as S1', strength='as S1', kind='standing')
def _s1z(ctx, bound):
    L = ctx.L
    return _s1(ctx, bound, forbidden_extra=[(0.4 * L, 0.6 * L)], key='S1z')


# ---- S3 post-tensioned -------------------------------------------------------------------------------------------

@strategy('S3', 'S3 standing print + tension rod through the core (post-tensioning)',
          'Print standing as S1, then run a steel threaded rod through the core bore of every piece, with end '
          'plates, washers and nuts, and tighten it so the whole printed section is squeezed: under the shelf load '
          'the bottom face stays in compression, so the layers are never pulled apart. The rod also holds the '
          'pieces together, so it is the splice.',
          adds='one threaded rod, two end plates, two washers, two nuts',
          stiffness='E (printed-Z) x I of the lattice section; the unbonded rod on the neutral axis adds ~nothing '
                    '(its bonded upper bound is reported); joints closed by the preload',
          strength='preload P = (M c / I - sigma_allow) A for zero tension; top fibre -P/A - M c/I against the '
                   'compressive strength; rod stress (tightening, VDI 2230 R8) against its class; torque from '
                   'fastening.py; bearing; bore fit; joint slip; creep loss of preload (long-term)',
          kind='standing')
def _s3(ctx, bound):
    from mech.custom import fastening as fx
    from mech.custom.fastener_classes import class_limit
    led = Ledger()
    k = ctx.knobs
    for kk in ('joint_length_mm', 'rod_thread', 'rod_class', 'tension_allow_mpa', 'end_plate_mm', 'rod_material',
               'end_plate_material'):
        led.knob(kk, k[kk], KNOBS[kk][1], KNOBS[kk][2])
    res = _spliced_printed(ctx, led, ctx.beam_shape, ctx.beam_variant, 'real', 'standing', 'beam')
    if res['status'] != 'evaluated':
        return dict(status='refused', explanation=res.get('error')), led
    base = _finish_spliced(ctx, led, res, 'S3', lambda o, p: '', _printed_piece_item(ctx, ctx.beam_shape,
                                                                                      'beam %s' % ctx.profile))
    if base['status'] != 'evaluated':
        base['explanation'] = 'A post-tensioned standing beam cannot be made: the standing beam is not makeable.'
        return base, led
    # the splice hardware rows of S1 do not apply: the rod is the splice; replace them by the post-tension checks
    checks = [c for c in base['checks'] if c['check'] != 'splice tension (hardware)']
    p = base['parts_struct'][0]
    s = p['shape']
    A, I = s['A'], s['I']
    c_b, c_t = s['y_c'] - s['y_bot'], s['y_top'] - s['y_c']
    pt = bm.post_tension(ctx.Mmax, A, I, c_b, c_t, e=0.0, sigma_allow=float(k['tension_allow_mpa']))
    P = pt['P']
    checks = [c for c in checks if c['check'] not in ('bending tension', 'bending compression')]
    sa = float(k['tension_allow_mpa'])
    checks.append(dict(check='bottom fibre with preload', part='beam', where='mid-span', units='MPa',
                       status='pass' if pt['sigma_bottom'] <= sa + 1e-9 else 'fail', demand=_f(pt['sigma_bottom'], 4),
                       capacity=_f(sa, 4), margin=None, utilisation=None, missing='',
                       formula='sigma_b = -P/A + M c_b / I <= sigma_allow (tension positive)'))
    checks.append(_check('top fibre compression with preload', 'beam', 'mid-span', -pt['sigma_top'], p['fc'],
                         missing='%s compressive strength (%s)' % (p['material'], p['condition']),
                         formula='sigma_t = -P/A - M c_t / I (compression)'))
    checks.append(_check('end bearing (preload over the section under a full end plate)', 'beam', 'beam ends',
                         P / A, p['fc'], missing='%s compressive strength (%s)' % (p['material'], p['condition']),
                         formula='p = P / A_section (end plate covers the section)'))
    # rod
    thread = str(k['rod_thread'])
    nut = _fc.sized_variant(ctx.manager, 'nut', 'through-bolt', thread)
    washer = _fc.sized_variant(ctx.manager, 'washer', 'through-bolt', thread)
    nrow = next((v for v in _all(ctx.manager, 'MechPartVariant') if _g(v, 'name') == nut), None)
    wrow = next((v for v in _all(ctx.manager, 'MechPartVariant') if _g(v, 'name') == washer), None)
    nd = json.loads(_g(nrow, 'dims_json') or '{}') if nrow is not None else {}
    wd = json.loads(_g(wrow, 'dims_json') or '{}') if wrow is not None else {}
    d = float(nd.get('d') or thread.lstrip('M'))
    pitch = nd.get('P')
    if pitch is None:
        led.gap('rod pitch', 'no ISO 4032 row %s, so the pitch of %s is not read' % (nut, thread))
    else:
        led.read('rod pitch', float(pitch), 'mm', 'cited', 'MechPartVariant %s dims_json.P' % nut)
    dw = nd.get('dw')
    d1, d2 = wd.get('d1_min'), wd.get('d2_max')
    bore = ctx.beam_info['bore_mm']
    led.read('core bore', bore, 'mm', 'derived', 'MechExtrusionSystem %s bore_mm' % ctx.beam_info['system'])
    checks.append(_check('rod passes the core bore', 'rod', 'core', d, bore, units='mm',
                         formula='nominal rod diameter <= printed core bore (no tolerance rows: the printed bore '
                                 'size is unverified)'))
    cl = class_limit(str(k['rod_class']), d)
    if cl.get('ok'):
        led.read('rod limit', cl['limit_pa'] / 1e6, 'MPa', 'cited', cl['source'], prop=cl['quantity'])
    else:
        led.gap('rod limit', cl['why'])
    rod_E = read_material(ctx.manager, led, 'rod', k['rod_material'], 'youngsModulus')
    rod_rho = read_material(ctx.manager, led, 'rod', k['rod_material'], 'density', required=False)
    mu_th = read_friction(ctx.manager, led, 'mu_thread', k['rod_material'], k['rod_material'], 'mu_kinetic')
    mu_hd = read_friction(ctx.manager, led, 'mu_head', k['rod_material'], k['rod_material'], 'mu_kinetic')
    rod = dict(thread=thread, d_mm=d, pitch_mm=pitch, preload_n=_f(P, 2))
    if pitch is not None:
        As = fx.tensile_stress_area(d / 1e3, float(pitch) / 1e3)['value'] * 1e6
        rod['stress_area_mm2'] = _f(As, 3)
        rod['axial_stress_mpa'] = _f(P / As, 3)
        if mu_th is not None and cl.get('ok'):
            tt = fx.check_screw_tension_tightening(P, d / 1e3, float(pitch) / 1e3, mu_th, cl['limit_pa'])
            checks.append(_check('rod stress while tightening (VDI 2230 R8)', 'rod', 'rod', tt['demand'] / 1e6,
                                 tt['capacity'] / 1e6, formula=tt['formula']))
        else:
            checks.append(_check('rod stress while tightening (VDI 2230 R8)', 'rod', 'rod', P / As, None,
                                 missing=', '.join(x for x, v in (('mu_thread', mu_th), ('rod limit', cl.get('ok')))
                                                   if not v)))
        if mu_th is not None and mu_hd is not None and dw and d1:
            dm = fx.mean_bearing_diameter(float(dw) / 1e3, float(d1) / 1e3)['value']
            tq = fx.torque_from_preload(P, d / 1e3, float(pitch) / 1e3, mu_th, mu_hd, dm)
            rod.update(torque_nm=_f(tq['value'], 4), torque_terms={kk: _f(v, 4) for kk, v in tq['terms'].items()},
                       torque_formula=tq['formula'], d_m_mm=_f(dm * 1e3, 3))
        else:
            rod['torque_nm'] = None
            rod['torque_missing'] = [x for x, v in (('mu_thread', mu_th), ('mu_head', mu_hd), ('nut dw', dw),
                                                    ('washer d1', d1)) if not v]
    rod['scatter'] = ('not evaluated: no tightening scatter factor stated (hand torque wrench accuracy unknown), so '
                      'the minimum preload cannot be stated; tighten to F_max = alpha x %.0f N once alpha is known' % P)
    led.gap('tightening scatter factor (alpha_A)', 'no tool stated: F_min = F_max / alpha cannot be evaluated',
            required=False)
    # washer on the steel end plate (the plate spreads the load over the section)
    plate_fy = read_material(ctx.manager, led, 'end plate', k['end_plate_material'], 'yieldStrength', required=False)
    plate_rho = read_material(ctx.manager, led, 'end plate', k['end_plate_material'], 'density', required=False)
    if d1 and d2:
        # bearing pressure at the washer's least material (largest hole, smallest outside diameter), not as drawn
        try:
            from tolerancing.custom.iso4759 import washer_least_material
            lm = washer_least_material(_g(wrow, 'family_ref'), d1, d2, wd.get('h'))
        except ImportError:
            lm = dict(ok=False, why='the tolerancing module is not installed')
        if lm['ok']:
            d1, d2 = lm['d1_max_mm'], lm['d2_min_mm']
            led.read('washer bearing ring', '%g / %g' % (d1, d2), 'mm', 'cited', lm['basis'])
        else:
            led.gap('washer least-material sizes', '%s: the bearing check uses the washer as drawn (hole %g, outside '
                    '%g mm), which is the largest ring it can have' % (lm['why'], d1, d2), required=False)
        bb = fx.check_head_bearing(P, float(d2) / 1e3, float(d1) / 1e3, plate_fy * 1e6 if plate_fy else None)
        checks.append(_check('washer bearing on the steel end plate', 'end plate', 'ends',
                             P / (math.pi / 4 * (float(d2) ** 2 - float(d1) ** 2)), plate_fy,
                             missing='%s yield strength' % k['end_plate_material'], formula=bb['formula']))
    # joints: closed by the preload; shear by friction across the butt faces
    mu_pp = read_friction(ctx.manager, led, 'mu_joint', ctx.material, ctx.material, 'mu_static')
    joints = base['joints']
    for j in joints:
        j['model'] = ('butt joint clamped by the rod preload %.0f N: it stays closed while the bottom fibre stays '
                      'in compression (checked at the largest moment, so at every joint)' % P)
        j.pop('closing_force_n', None)
    V = bm.v_max(ctx.L, ctx.load)
    if joints:
        Vj = max(abs(bm.shear(ctx.L, ctx.load, j['at_mm'])) for j in joints)
        checks.append(_check('joint shear by friction (mu P >= V)', 'joints', 'worst joint', Vj,
                             None if mu_pp is None else mu_pp * P, units='N',
                             missing='friction %s on %s' % (ctx.material, ctx.material),
                             formula='mu F q >= F_Q (VDI 2230 R9), q = 1; the rod in a clearance bore gives no dowel '
                                     'action until it touches the wall'))
    # stiffness
    EI = base['stiffness']['EI']
    I_rod = math.pi * (d - 0.9382 * float(pitch or 0)) ** 4 / 64.0 if pitch else math.pi * d ** 4 / 64.0
    bonded = (rod_E * I_rod) if rod_E else None
    base['stiffness'].update(rod_unbonded_EI_added=0.0, rod_bonded_EI_added=_f(bonded, 1),
                             rod_bonded_fraction=_f(bonded / EI, 5) if bonded and EI else None,
                             rod_words=('an unbonded rod free in a clearance bore on the neutral axis adds no E*I; '
                                        'even bonded it would add E_rod I_rod = %.3g N mm^2 (%.2f %% of the beam) '
                                        'because it sits on the neutral axis' % (bonded or 0, 100 * (bonded or 0) /
                                                                                 (EI or 1))),
                             joints_words='joints held closed by the preload: the rigid-joint value applies while '
                                          'they stay closed; the knob value is shown for comparison with S1')
    rod_len = ctx.L + 2 * (float(k['end_plate_mm']) + float(wd.get('h') or 0) + float(nd.get('m') or 0) +
                           2 * float(pitch or 0))
    rod_mass = (math.pi / 4 * d ** 2 * rod_len * rod_rho) if rod_rho else None
    plate_mass = ((30.0 * 30.0 - math.pi / 4 * (d1 or d) ** 2) * float(k['end_plate_mm']) * plate_rho) \
        if plate_rho else None
    nut_m, nut_b = _variant_mass(ctx.manager, nut)
    wash_m, wash_b = _variant_mass(ctx.manager, washer)
    items = [it for it in base['parts']['items'] if it['kind'] != 'splice']
    items += [dict(item='threaded rod %s x %.0f mm (class %s, nominal-diameter mass)' % (thread, rod_len, k['rod_class']),
                   kind='bought', count=1, mass_g=rod_mass, why='' if rod_mass is not None else 'density missing'),
              dict(item='steel end plate 30 x 30 x %g mm' % float(k['end_plate_mm']), kind='bought', count=2,
                   mass_g=None if plate_mass is None else 2 * plate_mass, why='density missing' if plate_mass is None
                   else ''),
              dict(item='washer %s' % washer, kind='fastener', count=2, mass_g=None if wash_m is None else 2 * wash_m,
                   why=wash_b if wash_m is None else ''),
              dict(item='nut %s' % nut, kind='fastener', count=2, mass_g=None if nut_m is None else 2 * nut_m,
                   why=nut_b if nut_m is None else '')]
    base['parts'] = _parts_summary(items)
    base['checks'] = checks
    base['strength'] = dict(base['strength'], checks=checks, post_tension=dict(
        preload_n=_f(P, 2), sigma_bottom_mpa=_f(pt['sigma_bottom'], 4), sigma_top_mpa=_f(pt['sigma_top'], 4),
        sigma_uniform_mpa=_f(pt['sigma_uniform'], 4), formula=pt['formula'],
        hand='P = M c A / I = %.2f x %.3f x %.2f / %.1f = %.2f N' % (ctx.Mmax, c_b, A, I, ctx.Mmax * c_b * A / I)),
        rod=rod)
    base['parts_struct'] = [p, dict(name='rod', material=k['rod_material'], condition='', printed=False)]
    base['long_term_extra'] = ('loss of preload by creep of the printed section under the sustained squeeze %.2f '
                               'MPa (P / A): not evaluated, no creep data - if the printed section creeps the rod '
                               'slackens and the bottom face can go into tension again' % (P / A))
    h = base['headline']
    base['explanation'] = (
        'A standing printed beam, squeezed lengthwise by a steel rod through its core. Bending puts the bottom '
        'face in tension; the rod squeezes the whole section by P / A, so if P is large enough the bottom never '
        'goes into tension and the weak layer bonds are never pulled apart. For this load P = %.0f N (about %.1f '
        'kg-force), giving a %s rod %.1f MPa of %s MPa and a tightening torque of %s N m. The top face then carries '
        'twice the bending compression (%.2f MPa), which cannot be checked because the core holds no compressive '
        'strength for %s. The rod also clamps every splice closed, so the pieces act as one beam without separate '
        'splice hardware. It does not make the beam stiffer (the rod sits on the neutral axis; E*I is unchanged at '
        '%.3g N mm^2, deflection %.2f mm against %.2f mm). What limits it: the preload must not be lost - printed '
        'plastic creeps under a sustained squeeze and there is no creep data, so the long-term line is invalid; '
        'and the torque depends on prior friction values (+-30 %%).' % (
            P, P / G0, thread, P / rod.get('stress_area_mm2', 1) if rod.get('stress_area_mm2') else -1,
            '%.0f' % (cl['limit_pa'] / 1e6) if cl.get('ok') else '?',
            '%.3f' % rod['torque_nm'] if rod.get('torque_nm') is not None else 'not evaluated',
            -pt['sigma_top'], p['material'], EI or -1, base['stiffness']['delta_knob_mm'] or -1, ctx.dlim))
    return base, led


# ---- composite: S4 / S5 ------------------------------------------------------------------------------------------

def _zone_EI(parts, bound, cut, factor):
    """EI of a joint zone: part `cut` keeps `factor` of its modulus (0.5 = the knob joint, 0 = nothing across)."""
    ps = [dict(p, E=p['E'] * (factor if i == cut else 1.0)) for i, p in enumerate(parts)]
    ps = [p for p in ps if p['E'] > 0]
    if not ps:
        return 0.0
    return (bm.transformed(ps) if bound == 'full' and len(ps) > 1 else bm.non_composite(ps))['EI']


def _composite_layout(ctx, led, parts, bound, beam_joints, stiff_joints):
    """Two parts (beam on top of an attached part) under one attachment bound. Joints as zones of length l_j:
    knob = a beam splice keeps half the beam modulus there (the same law as the S1 spring k = E I / l_j), a
    strongback butt joint (no splice plate) carries nothing; beam-splices-open = no splice hardware at all."""
    model = bm.transformed(parts) if bound == 'full' else bm.non_composite(parts)
    EI = model['EI']
    beam, stiff = parts
    EIb, EIs = beam['E'] * beam['shape']['I'], stiff['E'] * stiff['shape']['I']
    L, lj = ctx.L, ctx.knobs['joint_length_mm']
    z_knob = [(x, _zone_EI(parts, bound, 0, 0.5)) for x in beam_joints] + \
             [(x, _zone_EI(parts, bound, 1, 0.0)) for x in stiff_joints]
    z_open = [(x, _zone_EI(parts, bound, 0, 0.0)) for x in beam_joints] + \
             [(x, _zone_EI(parts, bound, 1, 0.0)) for x in stiff_joints]
    rigid = bm.deflection(L, ctx.load, EI)
    knob = bm.deflection(L, ctx.load, EI, zones=[(x - lj / 2, x + lj / 2, e) for x, e in z_knob])
    opened = bm.deflection(L, ctx.load, EI, zones=[(x - lj / 2, x + lj / 2, e) for x, e in z_open])
    st = bm.fibre_stresses(ctx.Mmax, parts, model)
    checks = stress_checks(parts, st, 'mid-span (continuous section)')
    jr = _joint_rows(ctx, beam_joints, 'beam') + _joint_rows(ctx, stiff_joints, stiff['name'])
    single_s = bm.non_composite([stiff])
    single_b = bm.non_composite([beam])
    for j in jr:
        Mx = j['moment_nmm']
        if j['part'] == 'beam':
            loc = bm.fibre_stresses(Mx, parts, model)[0]
            j['beam_bottom_continuous_mpa'] = _f(loc['bottom'], 4)
            j['model'] = ('beam splice bridged by the continuous %s. Rigid view: the butt joint sees %.3f MPa at the '
                          'beam bottom (%s). Knob view: the beam keeps half its modulus over %g mm. If the splice had '
                          'no hardware and opened, the %s alone would carry M there (checked).' % (
                              stiff['name'], loc['bottom'], 'compression: it stays closed by contact'
                              if loc['bottom'] <= 0 else 'tension: it opens unless splice hardware carries it',
                              ctx.knobs['joint_length_mm'], stiff['name']))
            if loc['bottom'] > 1e-9:
                checks.append(_check('beam splice tension (hardware)', 'beam', 'splice at %g mm' % j['at_mm'],
                                     loc['bottom'], None, missing='splice hardware model (agg-1)'))
            checks += stress_checks([stiff], bm.fibre_stresses(Mx, [stiff], single_s),
                                    'beam splice at %g mm (%s alone: splice opened)' % (j['at_mm'], stiff['name']))
        else:
            j['model'] = ('%s butt joint (no splice plate) under the continuous beam: over %g mm the beam alone '
                          'carries M' % (stiff['name'], ctx.knobs['joint_length_mm']))
            checks += stress_checks([beam], bm.fibre_stresses(Mx, [beam], single_b),
                                    '%s joint at %g mm (beam alone)' % (stiff['name'], j['at_mm']))
    stf = dict(EI=_f(EI, 1), model=model['model'], formula=model['formula'], E_ref_mpa=_f(model.get('E_ref'), 1),
               n=[_f(x, 5) for x in model.get('n', [])], y_na_mm=_f(model.get('y_na'), 4),
               I_tr_mm4=_f(model.get('I_tr'), 1), EI_beam=_f(EIb, 1), EI_attached=_f(EIs, 1),
               delta_rigid_mm=_f(_defl_words(rigid), 4), delta_knob_mm=_f(_defl_words(knob), 4),
               delta_beam_splices_open_mm=_f(_defl_words(opened), 4) if beam_joints else _f(_defl_words(knob), 4),
               joint_zones=dict(knob=[(_f(x, 3), _f(e, 1)) for x, e in z_knob],
                                beam_splices_open=[(_f(x, 3), _f(e, 1)) for x, e in z_open]),
               limit_mm=_f(ctx.dlim, 4), closed_form_mm=_f(bm.closed_form_deflection(ctx.L, ctx.load, EI), 4),
               stiffening_vs_beam=_f(EI / EIb, 4))
    stf['passes_rigid'] = stf['delta_rigid_mm'] is not None and stf['delta_rigid_mm'] <= ctx.dlim
    stf['passes_knob'] = stf['delta_knob_mm'] is not None and stf['delta_knob_mm'] <= ctx.dlim
    checks += _deflection_checks(ctx, stf)
    if getattr(ctx, 'splice', None) and getattr(ctx, 'splice_profile', None) and joints:
        checks += _splice_layout(ctx, led, p, joints, EI, stf, jr)
    stf['partial'] = dict(method='EN 1995-1-1 Annex B gamma method (beam_mechanics.gamma_method)',
                          status='not-evaluated',
                          missing='slip modulus K of one screw + T-nut in the printed slot (no test, no row)',
                          words='any partial attachment lies between the two bounds; the gamma method would place it '
                                'once the slip modulus K per fastener is measured: g = 1 / (1 + pi^2 E A s / (K L^2))')
    shear = None
    if bound == 'full':
        V = bm.v_max(ctx.L, ctx.load)
        q = bm.shear_flow(V, [(1, stiff)], model)
        s = float(ctx.knobs['fastener_spacing_mm'])
        shear = dict(V_max_n=_f(V, 3), Q_mm3=_f(q['Q'], 2), q_n_per_mm=_f(q['q'], 5), spacing_mm=s,
                     per_fastener_n=_f(q['q'] * s, 3), formula=q['formula'] + '; F per fastener = q s',
                     words='full composite action needs every fastener near the supports to carry %.1f N of '
                           'interface shear without slipping, at %g mm spacing (q = %.4f N/mm)' % (q['q'] * s, s,
                                                                                                    q['q']))
    return dict(stiffness=stf, model=model, checks=checks, joints=jr, stresses=st, shear=shear)


def _attached(ctx, bound, key, stiff_factory, bought, words_name, how):
    """S4 / S5: standing beam pieces + an attached part under it, under one attachment bound."""
    led = Ledger()
    for kk in ('joint_length_mm', 'fastener_spacing_mm'):
        led.knob(kk, ctx.knobs[kk], KNOBS[kk][1], KNOBS[kk][2])
    led.knob('attachment bound', bound, '', 'full = fully composite (no slip at the interface: upper bound); none = '
                                            'non-composite (the parts bend independently: lower bound)')
    led.gap('slip modulus K per fastener', 'no test or row for a screw + T-nut in the printed slot: the partial '
                                           'composite case (between the bounds) cannot be placed', required=False)
    lays, err = _scenario_layouts(ctx, ctx.beam_variant, 'real', 'standing')
    if err:
        return dict(status='refused', explanation=err), led
    per = []
    for s, pc, sp in lays:
        row = dict(scenario=s['scenario'], capability=s['capability'], words=_make_words(s, pc, sp),
                   profile_verdict=s.get('verdict'), profile_grade=s.get('grade'), needs=s.get('needs'))
        if sp is None or not sp.get('ok'):
            row.update(makeable=False, why=pc.get('why') if sp is None else sp.get('error'))
            per.append(row)
            continue
        sled = Ledger()
        beam = make_part(ctx.manager, sled, 'beam', 'beam', ctx.beam_shape, ctx.material, pc['condition'], True)
        stiff, sj, extra = stiff_factory(ctx, sled, s, sp)
        if stiff is None:
            row.update(makeable=False, why=extra.get('why'))
            per.append(row)
            continue
        lay = _composite_layout(ctx, sled, [beam, stiff], bound, sp['joints_mm'], sj)
        row.update(makeable=True, orientation=pc['orientation'], condition=pc['condition'], pieces=sp['n'],
                   lengths_mm=sp['lengths_mm'], joints_mm=sp['joints_mm'], max_piece_mm=_f(pc['M'], 3),
                   attached=extra, layout=lay, ledger=sled, parts_pair=[beam, stiff],
                   delta_rigid_mm=lay['stiffness']['delta_rigid_mm'], delta_knob_mm=lay['stiffness']['delta_knob_mm'],
                   flags=[j['flag'] for j in lay['joints'] if j['flag']])
        per.append(row)
    head = _headline(per)
    out = dict(makeability=dict(route='print + %s' % ('procure' if bought else 'print'), scenarios=[
        {k: v for k, v in p.items() if k not in ('layout', 'ledger', 'parts_pair')} for p in per]))
    if head is None:
        out.update(status='not-makeable', stiffness={}, strength=dict(checks=[]), joints=[], checks=[],
                   parts=_parts_summary([]), explanation='%s cannot be made under the given tools: %s' % (
                       words_name, '; '.join('%s: %s' % (p['scenario'], p.get('why', '')) for p in per)))
        return out, led
    out['makeability']['headline'] = head['scenario']
    led.merge(head['ledger'])
    lay = head['layout']
    beam, stiff = head['parts_pair']
    nf = int(math.floor(ctx.L / float(ctx.knobs['fastener_spacing_mm']))) + 1
    items = [dict(item='beam %s: %d printed pieces %s mm (standing, %s)' % (ctx.profile, head['pieces'],
                                                                            head['lengths_mm'], head['condition']),
                  kind='printed', count=head['pieces'], mass_g=_mass(ctx.L, ctx.beam_shape['A'], beam['rho']),
                  why='' if beam['rho'] else 'density missing')]
    items += head['attached']['items']
    if head['pieces'] > 1:
        items.append(dict(item='beam splice hardware x %d (kind not chosen: agg-1)' % (head['pieces'] - 1),
                          kind='splice', count=head['pieces'] - 1, mass_g=None, why='splice kind not chosen (agg-1)'))
    items += [dict(item='screw M6 into the bottom slot x %d (%g mm spacing)' % (nf, ctx.knobs['fastener_spacing_mm']),
                   kind='fastener', count=nf, mass_g=None, why='screw length not chosen'),
              dict(item='T-nut for the printed 8 mm slot x %d' % nf, kind='fastener', count=nf, mass_g=None,
                   why='no catalogue T-nut fits the printed lattice slot (bracket-corner finding): the row is missing')]
    checks = list(lay['checks'])
    if lay['shear']:
        mu = read_friction(ctx.manager, led, 'mu_interface', ctx.material, stiff['material'], 'mu_static')
        checks.append(_check('interface slip per fastener (full composite)', 'fasteners', 'near the supports',
                             lay['shear']['per_fastener_n'], None, units='N',
                             missing='fastener preload (no T-nut row fits the printed slot, so no screw joint can be '
                                     'evaluated)%s' % ('' if mu is not None else '; friction %s on %s' % (
                                         ctx.material, stiff['material'])),
                             formula='mu F_preload >= q s (VDI 2230 R9)'))
    out.update(status='evaluated', stiffness=dict(lay['stiffness'], scenario=head['scenario']),
               strength=dict(checks=checks, stresses=[{k: _f(v, 4) if isinstance(v, float) else v for k, v in x.items()}
                                                      for x in lay['stresses']],
                             condition_beam=head['condition'], condition_attached=stiff['condition'] or 'unconditioned',
                             shear=lay['shear']),
               joints=lay['joints'], checks=checks, parts=_parts_summary(items), parts_struct=[beam, stiff],
               headline=head)
    out['joints_extra'] = head['attached'].get('stagger')
    st = lay['stiffness']
    tens = sorted([c for c in checks if c['check'] == 'bending tension' and c.get('utilisation') is not None],
                  key=lambda c: -c['utilisation'])
    out['explanation'] = (
        '%s %s Attachment bound "%s" (%s). In the %s scenario: E*I = %.3g N mm^2 (%.2f x the beam alone), deflection '
        '%.2f mm with rigid joints and %.2f mm with the knob joints against %.2f mm (%.2f mm if the beam splices had '
        'no hardware at all). %s %s What limits it: the bound '
        'that applies depends on how well the fasteners stop the parts slipping, which cannot be checked yet (no '
        'T-nut fits the printed slot, so no screw preload; friction values are priors or missing); %s; and creep of '
        'the printed parts (no data).' % (
            words_name, how, bound, 'no slip: the upper bound' if bound == 'full' else 'independent bending: the '
            'lower bound', head['scenario'], st['EI'] or -1, st['stiffening_vs_beam'] or -1, st['delta_rigid_mm'] or -1,
            st['delta_knob_mm'] or -1, ctx.dlim, st.get('delta_beam_splices_open_mm') or -1,
            ('The highest bending tension is %.2f MPa in the %s (%s) at %s, against %s MPa.' % (
                tens[0]['demand'], tens[0]['part'], 'printed-Z' if tens[0]['part'] == 'beam' else
                (stiff['condition'] or 'unconditioned'), tens[0]['where'], tens[0]['capacity'])) if tens else '',
            lay['shear']['words'] + '.' if lay['shear'] else '',
            'the beam splices still need hardware wherever the beam bottom is in tension'))
    return out, led


def _strongback_factory(ctx, sled, s, sp):
    from mech.custom.beam_split import split_positions
    from mech.custom.part_feasibility import orientation_max_piece
    k = ctx.knobs
    b, h = float(k['strongback_b_mm']), float(k['strongback_h_mm'])
    sled.knob('strongback_b_mm', b, 'mm', KNOBS['strongback_b_mm'][2])
    sled.knob('strongback_h_mm', h, 'mm', KNOBS['strongback_h_mm'][2])
    sled.knob('stagger_mm', k['stagger_mm'], 'mm', KNOBS['stagger_mm'][2])
    env = ctx.make.limits(s['capability'])
    if env is None:
        return None, [], dict(why='%s states no build volume, so the strongback piece length is unknown' %
                              s['capability'])
    X, Y, Z = env
    M = orientation_max_piece(dict(x=b, y=h, z=ctx.L), 'z', X, Y, Z, 'y-up')
    if M[0] is None:
        return None, [], dict(why='the %g x %g strongback does not fit %s lying flat: %s' % (b, h, s['capability'],
                                                                                            M[1]))
    Ms, how = M
    st = float(k['stagger_mm'])
    L = ctx.L
    rules = [('stagger: no strongback joint within %g mm of a beam splice, none in the middle fifth' % st,
              [[x - st, x + st] for x in sp['joints_mm']] + [[0.4 * L, 0.6 * L]] + list(ctx.forbidden)),
             ('stagger only (the middle fifth could not be kept clear)',
              [[x - st, x + st] for x in sp['joints_mm']] + list(ctx.forbidden)),
             ('no stagger possible: plain equal split (joints may coincide)', list(ctx.forbidden))]
    if L <= Ms + 1e-9:
        ssp, rule = dict(ok=True, n=1, joints_mm=[], lengths_mm=[L]), 'one piece (%g <= %.1f mm)' % (L, Ms)
    else:
        ssp, rule = None, ''
        for words, zones in rules:
            t = split_positions(L, Ms, zones)
            if t['ok']:
                ssp, rule = t, words
                break
        if ssp is None:
            return None, [], dict(why='no strongback split exists at %.1f mm pieces' % Ms)
    cond = 'printed-XY'
    shape = bm.rect(b, h, -h, label='strongback %g x %g' % (b, h))
    part = make_part(ctx.manager, sled, 'strongback', 'strongback', shape, ctx.material, cond, printed=True)
    m = _mass(L, shape['A'], part['rho'])
    return part, ssp['joints_mm'], dict(
        items=[dict(item='strongback %g x %g mm: %d printed piece%s %s mm (lying flat, printed-XY)' % (
            b, h, ssp['n'], '' if ssp['n'] == 1 else 's', ssp['lengths_mm']), kind='printed', count=ssp['n'],
            mass_g=m, why='' if m is not None else 'density missing')],
        stagger=dict(rule=rule, strongback_max_piece_mm=_f(Ms, 3), strongback_max_piece_how=how,
                     strongback_joints_mm=ssp['joints_mm'], beam_joints_mm=sp['joints_mm'],
                     words='strongback pieces up to %.1f mm (%s); joints %s, beam splices %s; rule: %s' % (
                         Ms, how, ssp['joints_mm'], sp['joints_mm'], rule)))


@strategy('S4', 'S4 standing print + flat-printed strongback underneath',
          'Dustin\'s suggestion: print the slotted beam standing as S1, and print a separate plain rail lying flat '
          '(its length along the roads, printed-XY, the strong direction), then screw it under the beam through '
          'the beam\'s bottom slot at intervals. The pair acts as a deeper beam with the strong part on the '
          'tension side. Its joints are staggered against the beam\'s splices.',
          adds='a printed strongback (pieces limited by the bed), screws and T-nuts in the bottom slot',
          stiffness='transformed section (full composite, upper bound) or sum of E I (non-composite, lower bound); '
                    'joints as zones where only the other part acts (knob)',
          strength='fibre stresses of both parts against their printed-condition strengths; at each beam splice the '
                   'strongback alone, at each strongback joint the beam alone; shear flow q = V Q / I per fastener',
          kind='standing', bounds=('full', 'none'))
def _s4(ctx, bound):
    return _attached(ctx, bound, 'S4', _strongback_factory, False, 'A standing printed beam with a flat-printed '
                     'strongback screwed underneath.',
                     'The strongback is printed lying flat, so along its length the plastic is laid in continuous '
                     'roads (printed-XY) and is strong in tension; under the beam it takes the tension the standing '
                     'beam is weak in.')


def _metal_factory(kind):
    def factory(ctx, sled, s, sp):
        k = ctx.knobs
        if kind == 'flat':
            mat, cond = k['flat_bar_material'], k['flat_bar_condition']
            b, t = float(k['flat_bar_b_mm']), float(k['flat_bar_t_mm'])
            for kk in ('flat_bar_material', 'flat_bar_condition', 'flat_bar_b_mm', 'flat_bar_t_mm'):
                sled.knob(kk, k[kk], KNOBS[kk][1], KNOBS[kk][2])
            shape, what = bm.rect(b, t, -t, label='flat bar %g x %g' % (b, t)), 'flat bar %g x %g mm' % (b, t)
        else:
            mat, cond = k['angle_material'], ''
            a, t = float(k['angle_leg_mm']), float(k['angle_t_mm'])
            for kk in ('angle_material', 'angle_leg_mm', 'angle_t_mm'):
                sled.knob(kk, k[kk], KNOBS[kk][1], KNOBS[kk][2])
            shape, what = bm.angle_section(a, a, t, 0.0, label='angle %g x %g x %g' % (a, a, t)), \
                'equal angle %g x %g x %g mm' % (a, a, t)
        part = make_part(ctx.manager, sled, 'stiffener', 'stiffener', shape, mat, cond, printed=False, ductile=True)
        m = _mass(ctx.L, shape['A'], part['rho'])
        return part, [], dict(items=[dict(item='%s %s, %g mm, bought in one length' % (mat, what, ctx.L),
                                          kind='bought', count=1, mass_g=m, why='' if m is not None else
                                          'density missing')])
    return factory


@strategy('S5a', 'S5a standing print + bought aluminium flat bar underneath',
          'Print the beam standing as S1 and screw a bought aluminium flat bar under it through the bottom slot. The '
          'metal takes the tension; it is one piece, so it bridges every splice.',
          adds='a bought aluminium flat bar (procure), screws and T-nuts in the bottom slot',
          stiffness='transformed section (full composite) or sum of E I (non-composite); beam splices as zones where '
                    'the bar alone acts (knob)',
          strength='fibre stresses against printed-Z (beam) and the alloy yield (bar); shear flow per fastener',
          kind='standing', bounds=('full', 'none'))
def _s5a(ctx, bound):
    return _attached(ctx, bound, 'S5a', _metal_factory('flat'), True, 'A standing printed beam with a bought '
                     'aluminium flat bar screwed underneath.',
                     'Aluminium is about 20 times stiffer than printed plastic, so even a thin bar under the beam '
                     'carries much of the bending.')


@strategy('S5b', 'S5b standing print + bought steel angle underneath',
          'Print the beam standing as S1 and screw a bought steel angle under it (one leg against the bottom face, '
          'the other hanging down), through the bottom slot. Deeper and stiffer than a flat bar.',
          adds='a bought steel angle (procure), screws and T-nuts in the bottom slot',
          stiffness='as S5a with the angle section (two rectangles, parallel axis)',
          strength='as S5a with the steel yield', kind='standing', bounds=('full', 'none'))
def _s5b(ctx, bound):
    return _attached(ctx, bound, 'S5b', _metal_factory('angle'), True, 'A standing printed beam with a bought '
                     'steel angle screwed underneath.',
                     'Steel is about 70 times stiffer than printed plastic and the hanging leg adds depth, so the '
                     'angle carries most of the bending.')


# ---- flat-printed beams: S2, S6 ----------------------------------------------------------------------------------

def _flat_strategy(ctx, profile, key, name, how):
    led = Ledger()
    for kk in ('joint_length_mm', 'flat_overhang_deg', 'flat_bridge_mm'):
        led.knob(kk, ctx.knobs[kk], KNOBS[kk][1], KNOBS[kk][2])
    shape, info = profile_section(ctx.manager, profile, float(ctx.knobs['section_step_mm']))
    if shape is None:
        return dict(status='refused', explanation=info), led
    variant, made = _beam_variant(ctx.manager, profile, ctx.material, ctx.L)
    if variant is None:
        return dict(status='refused', explanation='profile %s: %s' % (profile, made.get('error'))), led
    sect_shape = shape
    ctx.splice_profile = profile                           # agg-1: a stated splice definition applies here
    try:
        res = _spliced_printed(ctx, led, sect_shape, variant, 'flat', 'flat', 'beam')
    finally:
        ctx.splice_profile = None
    if res['status'] != 'evaluated':
        return dict(status='refused', explanation=res.get('error')), led
    res['view'] = 'flat view: knob rows %s' % ', '.join(sorted({n.split(':', 1)[1] for n in ctx.flat_added})) \
        if ctx.flat_added else 'flat view: every capability states its own overhang and bridge limits'
    out = _finish_spliced(ctx, led, res, key, _plain_spliced(ctx, name, how),
                          _printed_piece_item(ctx, sect_shape, 'beam %s' % profile))
    out['section'] = dict(profile=profile, A_mm2=_f(shape['A'], 3), I_mm4=_f(shape['I'], 1),
                          resolution=info['resolution'], system=info['system'], approximated=False)
    return out, led


S6_CANDIDATES = collections.OrderedDict([
    ('S6a', dict(name='bss-30-solid-smooth', label='30 x 30 solid cell, all sides smooth',
                 cells='solid', sides={'N': 'smooth', 'E': 'smooth', 'S': 'smooth', 'W': 'smooth'})),
    ('S6b', dict(name='bss-30-solid-slot-S', label='30 x 30 solid cell, one T-slot on the bed face (S)',
                 cells='solid', sides={'N': 'smooth', 'E': 'smooth', 'S': 't-slot', 'W': 'smooth'})),
    ('S6c', dict(name='bss-30-xties-smooth', label='30 x 30 x-ties cell, all sides smooth',
                 cells='x-ties', sides={'N': 'smooth', 'E': 'smooth', 'S': 'smooth', 'W': 'smooth'})),
])


def candidate_profile(manager, key):
    """Write (idempotently) the MechExtrusionProfile row of an S6 candidate section and evaluate it."""
    from mech import mech_extrusion_basis as xrows
    from mech.custom import extrusion_rows as er
    from mech.custom.families import extrusion_lattice as el
    c = S6_CANDIDATES[key]
    spec = el.default_spec('p30-s8', support=c['cells'])
    for k in list(spec['sides']):
        spec['sides'][k] = c['sides'][k.rsplit(',', 1)[1]]
    spec = el.complete(spec)
    row = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == c['name']), None)
    sj = json.dumps(spec, sort_keys=True)
    if row is None or _g(row, 'spec_json') != sj:
        row = _put(manager, xrows.MechExtrusionProfile, dict(
            name=c['name'], label='Beam strategy study %s: %s' % (key, c['label']), like='', listed='yes',
            editable='no', spec_json=sj))
        er._evaluate_row(manager, row)
    elif _g(row, 'status') not in ('valid', 'refused'):
        er._evaluate_row(manager, row)
    return c['name'], _g(row, 'status')


def _s6(key):
    def fn(ctx, bound):
        name, status = candidate_profile(ctx.manager, key)
        if status != 'valid':
            led = Ledger()
            return dict(status='refused', explanation='candidate profile %s is refused by the lattice grammar' % name), led
        c = S6_CANDIDATES[key]
        out, led = _flat_strategy(ctx, name, key, 'A beam of section "%s" printed lying flat.' % c['label'],
                                  'Lying flat, its length runs along the roads (printed-XY), the strong direction, '
                                  'and pieces are limited by the bed (the diagonal rule) instead of the height.')
        return out, led
    return fn


for _k, _c in S6_CANDIDATES.items():
    strategy(_k, '%s smooth-sided / partly slotted beam printed flat: %s' % (_k, _c['label']),
             'A section the existing grammar can express that might pass the print rules lying flat: %s. Lying flat '
             'the beam bends in printed-XY. Checked with mech-lattice-print-rules on every face; a section that '
             'fails is recorded as not makeable, never forced.' % _c['label'],
             adds='nothing beyond splices; the section changes (fewer or no T-slots)',
             stiffness='E (printed-XY) x I of the candidate section (integrated); splices as in S1',
             strength='M c / I against the printed-XY tensile strength; splices as in S1', kind='flat')(_s6(_k))


def flat_slot_profiles(manager):
    """MechExtrusionProfile rows whose system slopes the slot lip underside (slot_lip_underside_deg > 0), if the
    profile grammar has it (the flat-printable slot, a sibling slice)."""
    out = []
    systems = {_g(r, 'name'): r for r in _all(manager, 'MechExtrusionSystem')}
    for r in _all(manager, 'MechExtrusionProfile'):
        srow = systems.get(_g(r, 'system_ref'))
        deg = _g(srow, 'slot_lip_underside_deg', None) if srow is not None else None
        try:
            deg = float(deg)
        except (TypeError, ValueError):
            continue
        if deg > 0 and _g(r, 'status') == 'valid':
            spec = json.loads(_g(r, 'spec_json') or '{}')
            out.append(dict(name=_g(r, 'name'), system=_g(r, 'system_ref'), deg=deg, nx=spec.get('nx'),
                            ny=spec.get('ny'), pitch=_g(srow, 'pitch_mm'),
                            sides=sorted(set((spec.get('sides') or {}).values()))))
    return out


@strategy('S2', 'S2 flat-printable slot, printed lying flat',
          'A slotted lattice whose slot lips have a 45 deg underside (the flat-printable slot), so the beam can be '
          'printed lying flat: bending along the roads (printed-XY) and pieces limited by the bed instead of the '
          'height.',
          adds='nothing beyond splices (fewer, longer pieces)',
          stiffness='E (printed-XY) x I of the flat-slot section; splices as in S1',
          strength='M c / I against the printed-XY tensile strength; splices as in S1', kind='flat')
def _s2(ctx, bound):
    want = [p for p in flat_slot_profiles(ctx.manager) if p['pitch'] in (30, 30.0) and p['nx'] == 1 and p['ny'] == 1]
    if want:
        prof = sorted(want, key=lambda p: (-len([s for s in p['sides'] if 'slot' in s]), p['name']))[0]
        out, led = _flat_strategy(ctx, prof['name'], 'S2', 'A flat-printable slotted beam printed lying flat.',
                                  'Its slot lips slope at %g deg underneath, so lying flat nothing overhangs more '
                                  'than the limit; its length runs along the roads (printed-XY).' % prof['deg'])
        out['section_source'] = 'real flat-slot section: profile %s (system %s, slot_lip_underside_deg %g)' % (
            prof['name'], prof['system'], prof['deg'])
        return out, led
    # not landed: the standard section, labelled, provisional; pieces from the lying bed rule
    led = Ledger()
    for kk in ('joint_length_mm',):
        led.knob(kk, ctx.knobs[kk], KNOBS[kk][1], KNOBS[kk][2])
    led.knob('section approximation', 'standard 30-4 slot', '',
             'section approximated by the standard slot; pending the flat-slot profile (slot_lip_underside_deg not in '
             'the grammar yet)')
    led.knob('flat printability', 'assumed', '', 'that the flat-slot section passes the print rules lying flat is '
                                                 'ASSUMED (it cannot be checked until the profile exists)')
    out = _s2_approx(ctx, led)
    out['section_source'] = 'section approximated by the standard slot; pending the flat-slot profile'
    return out, led


def _s2_approx(ctx, led):
    from mech.custom.part_feasibility import orientation_max_piece
    lays = ctx.make.scenarios(ctx.beam_variant, 'real')
    per = []
    w, h = ctx.beam_shape['width'], ctx.beam_shape['y_top'] - ctx.beam_shape['y_bot']
    for s in lays.get('scenarios') or []:
        row = dict(scenario=s['scenario'], capability=s['capability'])
        env = ctx.make.limits(s['capability']) if s['capability'] else None
        if env is None:
            row.update(makeable=False, why=s.get('answer') or 'no build volume')
            per.append(row)
            continue
        X, Y, Z = env
        M, how = orientation_max_piece(dict(x=w, y=h, z=ctx.L), 'z', X, Y, Z, 'y-up')
        if M is None:
            row.update(makeable=False, why=how)
            per.append(row)
            continue
        sp = split(ctx.L, M, ctx.L <= M, ctx.forbidden)
        if not sp.get('ok'):
            row.update(makeable=False, why=sp.get('error'))
            per.append(row)
            continue
        sled = Ledger()
        p = make_part(ctx.manager, sled, 'beam', 'beam', ctx.beam_shape, ctx.material, 'printed-XY', printed=True)
        lay = _single_layout(ctx, sled, p, sp['joints_mm'])
        row.update(makeable=True, orientation='lying (assumed printable)', condition='printed-XY',
                   max_piece_mm=_f(M, 3), max_piece_how=how, pieces=sp['n'], lengths_mm=sp['lengths_mm'],
                   joints_mm=sp['joints_mm'], words='%s: %s lying (assumed), %d pieces %s' % (
                       s['scenario'], s['capability'], sp['n'], sp['lengths_mm']),
                   layout=lay, ledger=sled, beam_part=p, profile_verdict='(approximation)', profile_grade='provisional')
        per.append(row)
    out = _finish_spliced(ctx, led, dict(status='evaluated', per=per), 'S2', _plain_spliced(
        ctx, 'A flat-printable slotted beam printed lying flat (SECTION APPROXIMATED by the standard slot; pending the '
             'flat-slot profile).', 'Lying flat, its length runs along the roads (printed-XY) and pieces are limited '
                                    'by the bed; that the section prints flat is assumed until the profile exists.'),
        _printed_piece_item(ctx, ctx.beam_shape, 'beam (approximated section)'))
    out['section'] = dict(profile=ctx.profile, approximated=True, A_mm2=_f(ctx.beam_shape['A'], 3),
                          I_mm4=_f(ctx.beam_shape['I'], 1))
    if out.get('status') == 'evaluated':
        out['grade_cap'] = 'provisional'
    return out


# ---- the study analysis ------------------------------------------------------------------------------------------

def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _j(v):
    return json.dumps(v, sort_keys=True, default=lambda o: float(o) if hasattr(o, '__float__') else str(o))


def _num(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _clean(obj):
    """JSON-ready copy (numpy floats -> float; internal keys dropped)."""
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items() if k not in ('ledger', 'layout', 'beam_part', 'parts_pair',
                                                                  'parts_struct', 'model')}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if hasattr(obj, 'item') and not isinstance(obj, (str, bytes)):
        try:
            return obj.item()
        except (TypeError, ValueError):
            return obj
    if isinstance(obj, float) and (math.isinf(obj) or math.isnan(obj)):
        return None
    return obj


def beam_strategy_study(manager, study='', span_mm=0.0, material='', profile='30-4', access_profile='', capability='',
                        load_kg=0.0, load_n=0.0, load_kind='udl', load_basis='', deflection_ratio=200.0,
                        deflection_basis='', forbidden_json='[]', strategies='', knobs_json='{}', splice_json='',
                        **_):
    """mech-beam-strategy-study: evaluate every registered strategy for one beam duty and keep each result.
    splice_json (agg-1, optional): a named splice definition {"kind": "core-stud" | "splice-plate", "knobs": {...}}
    (custom/beam_splice) used for the joints of the one-part printed strategies (S1, S1z, S2, S6) IN PLACE OF the
    knob joint as the headline; the knob value stays in each result, labelled. Hashed only when given."""
    from mech import mech_study_basis as srows
    study, material, profile, access_profile, capability = (str(x or '').strip() for x in (
        study, material, profile, access_profile, capability))
    # a no-code solution passes unset parameters as None / '': they take the stated defaults
    profile = profile or '30-4'
    load_kind = str(load_kind or 'udl').strip()
    deflection_ratio = deflection_ratio if deflection_ratio not in (None, '') else 200.0
    forbidden_json = forbidden_json if forbidden_json not in (None, '') else '[]'
    knobs_json = knobs_json if knobs_json not in (None, '') else '{}'
    L = _num(span_mm, 0.0)
    errs = []
    if not study:
        errs.append(('study', 'name the study (the row key is <study>@r<revision>)'))
    if not L or L <= 0:
        errs.append(('span_mm', 'the clear span must be > 0 mm'))
    if not material:
        errs.append(('material', 'name a core material (no default)'))
    if bool(access_profile) == bool(capability):
        errs.append(('access_profile / capability', 'give exactly one: an AccessProfile or a ManufacturingCapability'))
    W = _num(load_n, 0.0) or (_num(load_kg, 0.0) * G0)
    if not W or W <= 0:
        errs.append(('load_kg / load_n', 'state the load (no default)'))
    if not str(load_basis or '').strip():
        errs.append(('load_basis', 'state where the load comes from (an assumption is fine, said as one)'))
    if load_kind not in ('udl', 'point-mid'):
        errs.append(('load_kind', "udl (uniform over the span) | point-mid (one load at mid-span)"))
    ratio = _num(deflection_ratio, 0.0)
    if not ratio or ratio <= 0:
        errs.append(('deflection_ratio', 'the limit is span / ratio; ratio > 0'))
    try:
        forbidden = json.loads(forbidden_json) if isinstance(forbidden_json, str) else list(forbidden_json or [])
        assert isinstance(forbidden, list)
    except (ValueError, AssertionError):
        forbidden = None
        errs.append(('forbidden_json', 'a JSON list of [from_mm, to_mm] pairs'))
    try:
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else dict(knobs_json or {})
        assert isinstance(given, dict)
    except (ValueError, AssertionError):
        given = None
        errs.append(('knobs_json', 'a JSON object of knob -> value (see KNOBS)'))
    if given:
        unknown = sorted(set(given) - set(KNOBS))
        if unknown:
            errs.append(('knobs_json', 'unknown knobs %s (known: %s)' % (unknown, ', '.join(KNOBS))))
    splice = None
    if splice_json not in (None, ''):
        try:
            sj = json.loads(splice_json) if isinstance(splice_json, str) else dict(splice_json)
            if isinstance(sj, str):
                sj = dict(kind=sj)
            from mech.custom import beam_splice as _bs
            assert sj.get('kind') in _bs.SPLICE_KINDS
            splice = dict(kind=sj['kind'], knobs=_bs.knobs(sj.get('knobs') or {}))
        except (ValueError, AssertionError, TypeError, AttributeError) as e:
            errs.append(('splice_json', 'a splice definition {"kind": "core-stud" | "splice-plate", "knobs": {}} '
                                        '(%s)' % e))
    if errs:
        return dict(ok=False, status='refused', knob=', '.join(k for k, _ in errs),
                    error='; '.join('%s: %s' % e for e in errs))
    keys = [s.strip() for s in str(strategies or '').split(',') if s.strip()] or list(STRATEGIES)
    bad = [k for k in keys if k not in STRATEGIES]
    if bad:
        return dict(ok=False, status='refused', knob='strategies', error='unknown strategies %s (known: %s)' % (
            bad, ', '.join(STRATEGIES)))
    if not _all(manager, 'ManufacturingCapability'):
        return dict(ok=False, status='refused', knob='ManufacturingCapability rows',
                    error='No ManufacturingCapability rows are loaded (mech seeds none: load shopprofiles / voron).')
    knobs = {k: (given[k] if k in (given or {}) else v[0]) for k, v in KNOBS.items()}
    ctx = _Ctx()
    ctx.manager, ctx.L, ctx.material, ctx.profile = manager, L, material, profile
    ctx.access_profile, ctx.capability, ctx.forbidden, ctx.knobs = access_profile, capability, forbidden, knobs
    ctx.splice, ctx.splice_profile = splice, None
    ctx.load = dict(kind='udl', w=W / L) if load_kind == 'udl' else dict(kind='point-mid', P=W)
    ctx.W, ctx.Mmax, ctx.dlim = W, bm.m_max(L, ctx.load), L / ratio
    ctx.scenario_names = list(SHOWN_SCENARIOS) if access_profile else ['capability']
    shape, info = profile_section(manager, profile, float(knobs['section_step_mm']))
    if shape is None:
        return dict(ok=False, status='refused', knob='profile', error=info)
    ctx.beam_shape, ctx.beam_info = shape, info
    variant, made = _beam_variant(manager, profile, material, L)
    if variant is None:
        return dict(ok=False, status='refused', knob='profile', error='the duty beam could not be made a variant: %s'
                    % made.get('error'), detail=made)
    ctx.beam_variant = variant
    ctx.flat_manager = lambda: flat_view(manager, knobs['flat_overhang_deg'], knobs['flat_bridge_mm'])[0]
    ctx.flat_added = flat_view(manager, knobs['flat_overhang_deg'], knobs['flat_bridge_mm'])[1]
    ctx.make = _Make(ctx)
    duty = dict(span_mm=L, support='simply-supported', load_kind=load_kind, load_total_n=_f(W, 4),
                load_kg=_f(W / G0, 4), load_basis=str(load_basis), w_n_per_mm=_f(ctx.load.get('w'), 6),
                M_max_nmm=_f(ctx.Mmax, 3), V_max_n=_f(bm.v_max(L, ctx.load), 4), deflection_ratio=ratio,
                deflection_limit_mm=_f(ctx.dlim, 4), deflection_basis=str(deflection_basis or
                                                                         'knob: span / %g, uncited' % ratio),
                material=material, profile=profile, access_profile=access_profile, capability=capability,
                forbidden=forbidden, section=dict(A_mm2=_f(shape['A'], 3), I_mm4=_f(shape['I'], 1),
                                                  y_c_mm=_f(shape['y_c'], 4), depth_mm=_f(shape['y_top'], 3),
                                                  resolution=info['resolution'], formula=info['formula']),
                beam_variant=variant)
    results = []
    for key in keys:
        sdef = STRATEGIES[key]
        for bound in sdef['bounds']:
            out, led = sdef['fn'](ctx, bound)
            results.append(_assemble(ctx, sdef, bound, out, led))
    inputs = dict(study=study, duty=duty, knobs=knobs, strategies=keys,
                  read={r['key']: r['read'] for r in results},
                  makeability={r['key']: [(s.get('scenario'), s.get('capability'), s.get('max_piece_mm'),
                                           s.get('pieces')) for s in r['makeability'].get('scenarios', [])]
                               for r in results},
                  flat_view_knob_rows=sorted(ctx.flat_added), section_resolution=info['resolution'])
    if splice:                              # agg-1: hashed only when given, so earlier revisions are unchanged
        inputs['splice'] = splice
        duty['splice'] = splice
    rev = hashlib.sha256(_j(_clean(inputs)).encode()).hexdigest()[:12]
    tag = '%s@r%s' % (study, rev)
    created = []
    existing = next((r for r in _all(manager, 'MechBeamStudy') if _g(r, 'name') == tag), None)
    names = []
    for i, r in enumerate(results):
        rname = '%s:%s' % (tag, r['key'])
        names.append(rname)
        if next((x for x in _all(manager, 'MechBeamStrategyResult') if _g(x, 'name') == rname), None) is None:
            created.append('MechBeamStrategyResult:' + rname)
        _put(manager, srows.MechBeamStrategyResult, dict(
            name=rname, study_ref=tag, revision=rev, strategy=r['strategy'], bound=r['bound'], position=i,
            label=r['label'], description=r['description'], status=r['status'], parts_json=_j(_clean(r['parts'])),
            makeability_json=_j(_clean(r['makeability'])), stiffness_json=_j(_clean(r['stiffness'])),
            strength_json=_j(_clean(r['strength'])), joints_json=_j(_clean(r['joints'])),
            checks_json=_j(_clean(r['checks'])), grade=r['grade'], gaps_json=_j(_clean(r['gaps'])),
            long_term_json=_j(_clean(r['long_term'])), explanation=r['explanation'],
            mass_g=r['mass_g'], delta_mm=r['delta_mm'], delta_limit_mm=_f(ctx.dlim, 4), ei_nmm2=r['ei'],
            part_count=r['part_count'], bought_count=r['bought_count'], is_prior=r['grade'] != 'valid',
            provenance_id=PROV, notes='strategy registry %s; %s' % (r['strategy'], r['kind'])))
    comparison = compare_rows([dict(name=n, **_row_view(r)) for n, r in zip(names, results)])
    fields = dict(name=tag, study=study, revision=rev, label='%s: %g mm, %s, %s, %s' % (
        study, L, material, profile, access_profile or capability), duty_json=_j(_clean(duty)),
        inputs_json=_j(_clean(inputs)), result_refs_json=_j(names), comparison_json=_j(_clean(comparison)),
        summary='%d strategy results; deflection limit %.2f mm; %s' % (len(results), ctx.dlim, comparison['words']),
        is_prior=True, provenance_id=PROV,
        notes='mech-beam-strategy-study; results are MechBeamStrategyResult rows with study_ref %s' % tag)
    if existing is None:
        seq = 1 + len([r for r in _all(manager, 'MechBeamStudy') if _g(r, 'study') == study])
        fields.update(sequence=seq, created_at=_now())
        created.append('MechBeamStudy:' + tag)
    _put(manager, srows.MechBeamStudy, fields)
    _persist(manager, 'mech-beam-strategy-study')
    return dict(ok=True, study=study, revision=rev, row=tag, results=names, created=created, duty=_clean(duty),
                table=comparison['table'], rankings=comparison['rankings'], comparison_words=comparison['words'],
                details={r['key']: _clean(r) for r in results}, section=duty['section'])


def _assemble(ctx, sdef, bound, out, led):
    key = sdef['key'] + ('-' + bound if bound else '')
    checks = out.get('checks') or []
    gaps = led.gaps()
    open_checks = ['%s (%s, %s): %s' % (c['check'], c['part'], c['where'], c.get('missing') or 'not evaluated')
                   for c in checks if c['status'] == 'not-evaluated']
    status = out.get('status', 'evaluated')
    grade = 'invalid' if status != 'evaluated' else led.grade()
    if out.get('grade_cap') == 'provisional' and grade == 'valid':
        grade = 'provisional'
    printed_parts = [p for p in out.get('parts_struct') or [] if p.get('printed')]
    lt = _long_term(ctx.manager, printed_parts) if printed_parts else dict(
        status='not-applicable', lines=[], words='no printed part carries the load')
    if out.get('long_term_extra'):
        lt['lines'].append(dict(part='rod preload', status='invalid', missing=['creepModulus'],
                                why=out['long_term_extra']))
        lt['status'] = 'invalid'
        lt['words'] += '; ' + out['long_term_extra']
    parts = out.get('parts') or _parts_summary([])
    stf = out.get('stiffness') or {}
    mass = parts.get('mass_known_g') if parts.get('mass_complete') and parts.get('items') else -1.0
    read = {k: dict(v=v.get('value'), b=v.get('basis'), s=v.get('source'), c=v.get('condition'), m=v.get('material'))
            for k, v in led.entries.items()}
    label = sdef['label'] + (' [%s]' % {'full': 'fully composite: upper bound',
                                         'none': 'non-composite: lower bound'}[bound] if bound else '')
    if 'approximated' in (out.get('section_source') or ''):
        label += ' [section approximated by the standard slot; pending the flat-slot profile]'
    return dict(key=key, strategy=sdef['key'], bound=bound, label=label,
        description=sdef['description'], kind=sdef['kind'], status=status, parts=parts,
        makeability=out.get('makeability') or {}, stiffness=stf, strength=out.get('strength') or {},
        joints=dict(joints=out.get('joints') or [], extra=out.get('joints_extra'),
                    model=(('rigid (upper bound), splice %s (headline: custom/beam_splice) and knob l_j = %g mm '
                            '(kept for comparison: the stand-in); pinned = mechanism' % (
                                ctx.splice['kind'], ctx.knobs['joint_length_mm']))
                           if stf.get('splice') else
                           'rigid (upper bound) and knob l_j = %g mm (headline); pinned = mechanism' %
                           ctx.knobs['joint_length_mm'])),
        checks=checks, grade=grade, gaps=dict(gaps, open_checks=open_checks, entries=list(led.entries.items())),
        long_term=lt, explanation=out.get('explanation') or '', read=read,
        section=out.get('section'), section_source=out.get('section_source', ''),
        mass_g=_f(mass, 1) if mass is not None else -1.0,
        delta_mm=(_f(stf.get('delta_splice_mm'), 4) if stf.get('delta_splice_mm') is not None else -1.0)
        if stf.get('splice') else (_f(stf.get('delta_knob_mm'), 4) if stf.get('delta_knob_mm') is not None else -1.0),
        delta_rigid_mm=stf.get('delta_rigid_mm'),
        ei=_f(stf.get('EI'), 1) if stf.get('EI') else -1.0,
        part_count=parts.get('part_count', -1) if parts.get('items') else -1,
        bought_count=parts.get('bought_count', -1) if parts.get('items') else -1,
        fails=[('%s %s at %s' % (c['check'], c['part'], c['where'])) for c in checks if c['status'] == 'fail'])


def _row_view(r):
    """The comparable fields of one result (from _assemble, or a row)."""
    stf = r.get('stiffness') or {}
    gov = max([c for c in r.get('checks') or [] if c.get('utilisation') is not None and c.get('units') == 'MPa'],
              key=lambda c: c['utilisation'], default=None)
    return dict(key=r['key'], label=r['label'], status=r['status'], grade=r['grade'], mass_g=r['mass_g'],
                mass_known_g=(r.get('parts') or {}).get('mass_known_g'),
                mass_unknown=(r.get('parts') or {}).get('mass_unknown') or [],
                mass_words=(r.get('parts') or {}).get('mass_words', ''), delta_knob_mm=r['delta_mm'],
                delta_rigid_mm=stf.get('delta_rigid_mm'), limit_mm=stf.get('limit_mm'), ei=r['ei'],
                part_count=r['part_count'], bought_count=r['bought_count'], fails=r.get('fails') or [],
                passes_limit_knob=stf.get('passes_knob'), passes_limit_rigid=stf.get('passes_rigid'),
                governing=gov and '%s %s at %s: %.2f / %s (%.0f %%)' % (gov['check'], gov['part'], gov['where'],
                                                                        gov['demand'], gov['capacity'],
                                                                        100 * gov['utilisation']),
                open_checks=len((r.get('gaps') or {}).get('open_checks') or []),
                long_term=(r.get('long_term') or {}).get('status'),
                pieces=[(s.get('scenario'), s.get('capability'), s.get('pieces')) for s in
                        (r.get('makeability') or {}).get('scenarios') or []])


def compare_rows(views):
    """Side-by-side table and plain factual rankings per single measure (no score, no winner)."""
    ev = [v for v in views if v['status'] == 'evaluated']

    def rank(items, key):
        return [v['key'] for v in sorted(items, key=key)]
    known_mass = [v for v in ev if v['mass_g'] is not None and v['mass_g'] >= 0]
    stiff_k = [v for v in ev if v['delta_knob_mm'] is not None and v['delta_knob_mm'] >= 0]
    stiff_r = [v for v in ev if v['delta_rigid_mm'] is not None]
    counted = [v for v in ev if v['part_count'] >= 0]
    rankings = dict(
        lightest=rank(known_mass, lambda v: v['mass_g']),
        mass_unknown=[v['key'] for v in ev if not (v['mass_g'] is not None and v['mass_g'] >= 0)],
        lightest_known_parts=rank([v for v in ev if v.get('mass_known_g') is not None], lambda v: v['mass_known_g']),
        stiffest_knob_joints=rank(stiff_k, lambda v: v['delta_knob_mm']),
        stiffest_rigid_joints=rank(stiff_r, lambda v: v['delta_rigid_mm']),
        fewest_parts=rank(counted, lambda v: v['part_count']),
        fewest_bought_parts=rank(counted, lambda v: v['bought_count']),
        within_deflection_limit_knob=[v['key'] for v in ev if v['passes_limit_knob']],
        over_deflection_limit_knob=[v['key'] for v in ev if v['passes_limit_knob'] is False],
        failing_a_check={v['key']: v['fails'] for v in ev if v['fails']},
        not_makeable=[v['key'] for v in views if v['status'] != 'evaluated'])
    words = ('stiffest (knob joints): %s; lightest (known mass): %s; within the deflection limit: %s; failing a '
             'check: %s; not makeable: %s' % (
                 ', '.join(rankings['stiffest_knob_joints'][:3]) or 'none', ', '.join(rankings['lightest'][:3]) or
                 'none', ', '.join(rankings['within_deflection_limit_knob']) or 'none',
                 ', '.join(rankings['failing_a_check']) or 'none', ', '.join(rankings['not_makeable']) or 'none'))
    return dict(table=views, rankings=rankings, words=words,
                note='plain rankings per single measure; no score or winner is computed (no weights were set)')


def beam_strategy_compare(manager, study='', revision='', **_):
    """mech-beam-strategy-compare: the kept results of one study revision side by side (default: the latest)."""
    study = str(study or '').strip()
    rows = [r for r in _all(manager, 'MechBeamStudy') if _g(r, 'study') == study]
    if not rows:
        return dict(ok=False, status=404, knob='study', error='no MechBeamStudy rows for study %r' % study,
                    suggestion=dict(knob='study', evidence=sorted({_g(r, 'study') for r in _all(manager,
                                                                                                'MechBeamStudy')})))
    if revision:
        row = next((r for r in rows if _g(r, 'revision') == str(revision).strip()), None)
        if row is None:
            return dict(ok=False, status=404, knob='revision', error='study %s has no revision %s' % (study, revision),
                        suggestion=dict(knob='revision', evidence=[_g(r, 'revision') for r in rows]))
    else:
        row = max(rows, key=lambda r: (_g(r, 'sequence') or 0, _g(r, 'created_at') or ''))
    tag = _g(row, 'name')
    res = sorted([r for r in _all(manager, 'MechBeamStrategyResult') if _g(r, 'study_ref') == tag],
                 key=lambda r: _g(r, 'position') or 0)
    views = []
    for r in res:
        rr = dict(key=_g(r, 'name').split(':', 1)[1], label=_g(r, 'label'), status=_g(r, 'status'),
                  grade=_g(r, 'grade'), mass_g=_g(r, 'mass_g'), delta_mm=_g(r, 'delta_mm'), ei=_g(r, 'ei_nmm2'),
                  part_count=_g(r, 'part_count'), bought_count=_g(r, 'bought_count'),
                  stiffness=json.loads(_g(r, 'stiffness_json') or '{}'), checks=json.loads(_g(r, 'checks_json') or '[]'),
                  parts=json.loads(_g(r, 'parts_json') or '{}'), gaps=json.loads(_g(r, 'gaps_json') or '{}'),
                  long_term=json.loads(_g(r, 'long_term_json') or '{}'),
                  makeability=json.loads(_g(r, 'makeability_json') or '{}'))
        rr['fails'] = ['%s %s at %s' % (c['check'], c['part'], c['where']) for c in rr['checks'] if c['status'] == 'fail']
        views.append(dict(name=_g(r, 'name'), **_row_view(rr)))
    cmp_ = compare_rows(views)
    return dict(ok=True, study=study, revision=_g(row, 'revision'), row=tag, sequence=_g(row, 'sequence'),
                revisions=sorted((_g(r, 'sequence'), _g(r, 'revision')) for r in rows),
                duty=json.loads(_g(row, 'duty_json') or '{}'), **cmp_)


# ---- FEM cross-check ---------------------------------------------------------------------------------------------

def beam_fem_cross_check(manager, material='', condition='', length_mm=300.0, depth_mm=30.0, load_n=100.0,
                         refines_json='[10, 20, 40]', **_):
    """mech-beam-fem-cross-check: a solid rectangular cantilever (plane stress, unit thickness) through
    materialsScience.engines.fem_engine.solve_elasticity_2d, tip deflection against beam theory. The engine holds
    ONE material per domain, so the two-material composite case cannot be expressed (stated, not run)."""
    from materialsScience import material_view as mv
    from materialsScience.engines import fem_engine as fe
    material, condition = str(material or '').strip(), str(condition or '').strip()
    led = Ledger()
    E = read_material(manager, led, 'fem', material, 'youngsModulus', condition)
    nu = read_material(manager, led, 'fem', material, 'poissonsRatio', condition)
    if E is None or nu is None:
        return dict(ok=False, status='refused', knob='material', error='; '.join(led.gaps()['missing']))
    cap = fe.elastic_capability()
    if not cap.get('available'):
        return dict(ok=False, status='skipped', error='FEM elasticity unavailable (scikit-fem not importable)',
                    suggestion=cap.get('suggestion'))
    L, h, P = float(length_mm), float(depth_mm), float(load_n)
    t = 1.0                                                   # mm: plane stress per unit thickness
    I = t * h ** 3 / 12.0
    A = t * h
    G = E / (2 * (1 + nu))
    eb = P * L ** 3 / (3 * E * I)
    tim = eb + P * L / ((5.0 / 6.0) * G * A)
    refines = json.loads(refines_json) if isinstance(refines_json, str) else list(refines_json)
    runs = []
    for rf in refines:
        r = fe.solve_elasticity_2d(width=L / 1e3, height=h / 1e3, youngs_modulus=E * 1e6, poisson_ratio=nu,
                                   tractions=[{'edge': 'right', 'tx': 0.0, 'ty': -P / (h * t) * 1e6}],
                                   fixed_edges=[{'edge': 'left', 'dof': 'xy'}], refine=int(rf), include_field=True)
        if not r.get('ok'):
            runs.append(dict(refine=rf, ok=False, error=r.get('error')))
            continue
        nodes, disp = r['tensorField']['nodes'], r['tensorField']['displacement']
        tip = [d[1] for p_, d in zip(nodes, disp) if abs(p_[0] - L / 1e3) < 1e-9]
        uy = -sum(tip) / len(tip) * 1e3 / 1.0                 # m -> mm (per unit thickness, traction in Pa)
        sx = r['stressRange']['sxx']
        runs.append(dict(refine=rf, ok=True, elements=r['elementCount'], tip_mm=_f(uy, 6),
                         vs_euler_bernoulli=_f(uy / eb - 1, 5), vs_timoshenko=_f(uy / tim - 1, 5),
                         sxx_root_mpa=_f(max(abs(sx[0]), abs(sx[1])) / 1e6, 4)))
    return dict(ok=True, material=material, condition=condition, E_mpa=_f(E, 1), nu=nu,
                basis={k: v for k, v in led.entries.items()}, case='cantilever %g x %g mm, unit thickness, tip load '
                                                                  '%g N as a uniform shear traction on the free end; '
                                                                  'clamped end fixed in x and y' % (L, h, P),
                euler_bernoulli_mm=_f(eb, 6), timoshenko_mm=_f(tim, 6), shear_share=_f((tim - eb) / tim, 5),
                bending_stress_root_mpa=_f(P * L * (h / 2) / I, 4), runs=runs,
                composite='not run: solve_elasticity_2d holds one material per domain (isotropic, or one orthotropic '
                          'set), so a two-material section cannot be expressed; the composite is checked by hand '
                          '(transformed section) only',
                words='beam theory P L^3 / (3 E I) = %.4f mm; with shear (Timoshenko, kappa 5/6) %.4f mm; the FEM '
                      'tip deflection approaches the Timoshenko value as the mesh is refined (linear triangles are '
                      'too stiff in bending on coarse meshes); the fully clamped end (x and y fixed over the whole '
                      'edge) is slightly stiffer than the beam-theory clamp' % (eb, tim))


#: the order results are written and shown in (registration order differs: S2 is built last)
STRATEGY_ORDER = ('S0', 'S1', 'S1z', 'S2', 'S3', 'S4', 'S5a', 'S5b', 'S6a', 'S6b', 'S6c')
STRATEGIES = collections.OrderedDict([(k, STRATEGIES[k]) for k in STRATEGY_ORDER] +
                                     [(k, v) for k, v in STRATEGIES.items() if k not in STRATEGY_ORDER])
