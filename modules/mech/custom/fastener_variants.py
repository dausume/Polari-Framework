"""mech-fastener-variants: equivalent fastener specifications for joints whose fastener choice fails a fit check
(2026-11-30, Dustin: "if the threading size is wrong just change out the screws on the parts, I think 5mm is the minimum
feasible for PLA so we will need to use 5mm. We will need a way to auto-generate part equivalent models with different
threading sizes at the same reference locations if we detect issues like that.").

The rule (2026-11-30, Dustin: the minimum thread is "a manufacturing tool and material junction based property"):
the thread's nominal d must be >= the tool x material junction limit min_thread_d_mm of the printed parts in the stack
(thread_limit; the largest governs), and the engagement rule is fit_checks' own, unchanged (1 x d steel-in-steel for a
steel nut). The check needs only the minimum diameter: the engagement length follows from fit_checks' factor x d.

For each captive-nut joint group (the T-nut recipe, the screw, the thickness the screw passes: the mating part plus a
washer) the search space is the fastener data HELD with rows, never an invented dimension:
  captive nuts     every MechPartVariant of ISO 4035 (thin) and ISO 4032 (regular) hex nuts with d >= 5, single and two
                   stacked (two catalogue nuts on one screw: engagement = 2 m)
  screws           the ISO 7380-1 lengths held for that thread
  commercial nuts  slot T-nuts held only by d (tnut-sliding-slot8-*): their thread length is not held -> a data gap
For each candidate the EXISTING generator decides whether the pocket fits: flat_slot.nut_design (the pocket keeps
NUT_WALL_MM each side over its height inside the slot's T-nut, the pocket bottom sits at a catalogue screw tip L - t, the
tip stays 0.5 mm off the slot floor). A candidate passes when it fits AND engages >= max(d, 5). A passing candidate's
T-nut is made through mech-part-from-source (its own revision hash) and linked in its notes to the variant it is
equivalent to (equivalent_of, fastener_spec, same reference locations). Nothing existing is renamed or removed.
Design changes (a deeper slot) are tried the same way on a copy of the slot row and reported as candidates, not
applied (the rail profile is not changed here)."""
from mech.custom import fastener_choice as _fc
import json

from mech.custom.library_rows import _all, _g

#: Process class used when a part has no route naming its machine (stated on the result).
DEFAULT_PROCESS = 'fdm-print'


def thread_limit(manager, part_variants, process=DEFAULT_PROCESS):
    """The minimum feasible thread for a screw passing / bearing in these parts: the tool x material junction limit
    (capability_coverage.junction_limit) of each printed part, resolved machine x material from the part's route, else
    the process class x material; the GOVERNING value is the largest (the weakest part in the stack governs: the
    modelling choice, flagged for Dustin). Metal catalogue parts (no printed material) are skipped.
    -> dict(value, governing_part, per_part=[...], gaps=[...])."""
    from mech.custom.assembly_geometry import variant_spec
    from mech.custom.capability_coverage import junction_limit
    per, gaps = [], []
    for v in part_variants:
        if not v or v.startswith(('iso', 'din')):
            continue
        mat = (variant_spec(manager, v) or {}).get('material') or ''
        if not mat:
            continue
        route = next((r for r in _all(manager, 'RoutingDefinition') if _g(r, 'variant_ref') == v), None)
        cap = ''
        if route is not None:
            op = next((o for o in _all(manager, 'RoutingOperation') if _g(o, 'routing_ref') == _g(route, 'name')
                       and _g(o, 'capability_rung_ref')), None)
            cap = _g(op, 'capability_rung_ref') if op is not None else ''
        r = junction_limit(manager, 'min_thread_d_mm', mat, capability=cap, process=process)
        r.update(part=v, tool=cap or 'process class %s (no route names the machine)' % process)
        per.append(r)
        if r['value'] is None:
            gaps.append(r['gap'])
    vals = [x for x in per if x['value'] is not None]
    gov = max(vals, key=lambda x: x['value']) if vals else None
    return dict(value=gov['value'] if gov else None, governing_part=gov['part'] if gov else None, per_part=per,
                gaps=gaps)


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def _rows(manager, prefix):
    return [(_g(v, 'name'), _jl(_g(v, 'dims_json'), {})) for v in _all(manager, 'MechPartVariant')
            if (_g(v, 'name') or '').startswith(prefix)]


def _nut_rows(manager):
    """the variants of every hexagon nut family held (family rows of archetype at-nut)"""
    return [r for f in _fc.families_of_role(manager, 'nut') for r in _rows(manager, f + '-')]


def _nut_label(manager, family):
    """'ISO 4035 thin' / 'ISO 4032 regular': the standard and the style word of the family's display name"""
    row = _fc.family_row(manager, family)
    std = _g(row, 'standard') or family
    name = (_g(row, 'display_name') or '').lower()
    return '%s %s' % (std, 'thin' if 'thin' in name else 'regular')


def _system(manager, tnut_variant):
    """The sloped-lip system whose slot the T-nut was made for (its recipe dims: opening, lip, depth, undercut)."""
    from mech.custom.frame_brackets import system_row
    td = _jl(_g(next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == tnut_variant), None),
                'dims_json'), {})
    for r in _all(manager, 'MechExtrusionSystem'):
        try:
            if float(_g(r, 'slot_lip_underside_deg') or 0) <= 0:
                continue
            if all(abs(float(_g(r, k)) - float(td[k])) < 1e-6 for k in ('slot_opening_mm', 'slot_lip_mm',
                                                                         'slot_depth_mm', 'slot_undercut_mm')
                   if k in td):
                return system_row(manager, _g(r, 'name'))
        except (TypeError, ValueError, KeyError):
            continue
    return None


def candidates(manager):
    """[(spec label, nut dims for nut_design, thread, engagement mm, source rows)] from the rows held (d >= 5)."""
    out = []
    pref = _fc.nut_family(manager)          # the preferred nut family first, then the other nut families held
    fams = sorted(_fc.families_of_role(manager, 'nut'), key=lambda f: f != pref)
    for fam, label in ((f + '-', _nut_label(manager, f)) for f in fams):
        for name, d in sorted(_rows(manager, fam), key=lambda x: float(x[1].get('d', 0))):
            if 'm' not in d or 's_nom' not in d:
                continue
            th = name.split('-')[-1]
            for n in (1, 2):
                out.append(('%s%s %s' % ('2 x ' if n == 2 else '', label, th),
                            dict(d=float(d['d']), s_nom=float(d['s_nom']), m=float(d['m']) * n), th,
                            float(d['m']) * n, [name] * n))
    return out


def _groups(manager, assembly):
    insts = [i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly]
    by = {_g(i, 'name'): i for i in insts}
    var = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    groups = {}
    for jr in _all(manager, 'MechJoint'):
        if _g(jr, 'assembly_ref') != assembly:
            continue
        fr = _jl(_g(jr, 'fastener_refs_json'), [])
        vs = {f: _g(by.get(f), 'variant_ref') or '' for f in fr}
        tn = next((f for f, v in vs.items() if v.startswith('gen-tslot-nut-sloped')), None)
        sc = next((f for f, v in vs.items() if _fc.is_headed_screw(v, manager)), None)
        if not (tn and sc):
            continue
        wv = next((v for v in vs.values() if _fc.is_washer(v)), None)
        mate = _g(by.get(_g(jr, 'instance_a')), 'variant_ref') or ''
        t = float(_jl(_g(var.get(mate), 'dims_json'), {}).get('thickness_mm', 0) or 0)
        if wv:
            t += float(_jl(_g(var.get(wv), 'dims_json'), {}).get('h', 0) or 0)
        kind = (_g(jr, 'name') or '').split('/joint/')[-1].split('-')[0]
        key = (vs[tn], vs[sc], round(t, 4), kind)
        groups.setdefault(key, []).append(_g(jr, 'name'))
    return groups


def evaluate(manager, assembly, slot_depths=()):
    """-> dict(rows=[...], chosen, gaps, design_changes=[...])."""
    from mech.custom.flat_slot import nut_design
    groups = _groups(manager, assembly)
    if not groups:
        return dict(ok=False, error='no captive-nut joints in %s' % assembly)
    sysd = _system(manager, next(iter(groups))[0])
    if sysd is None:
        return dict(ok=False, error='no sloped-lip MechExtrusionSystem row matches the T-nut\'s slot')
    lengths = {}
    for name, d in _rows(manager, _fc.screw_family(manager)[0] + '-'):
        lengths.setdefault(float(d.get('d', 0)), []).append(float(d['L']))
    cands = candidates(manager)
    rows, chosen = [], {}
    limits = {}
    for (tv, sv, t, kind), joints in sorted(groups.items()):
        jr = next(x for x in _all(manager, 'MechJoint') if _g(x, 'name') == joints[0])
        by = {_g(i, 'name'): _g(i, 'variant_ref') for i in _all(manager, 'MechPartInstance')
              if _g(i, 'name') in (_g(jr, 'instance_a'), _g(jr, 'instance_b'))}
        tl = thread_limit(manager, [tv] + list(by.values()))
        limits[kind] = tl
        for label, nd, th, eng, src in cands:
            if tl['value'] is None:
                rows.append(dict(joint_kind=kind, joints=len(joints), tnut=tv, screw=sv, through_mm=t, spec=label,
                                 nut_rows=src, engagement_mm=eng, required_mm=None, pocket_fits=None, passes=False,
                                 screw_L_mm=None, why='thread limit not held: ' + '; '.join(tl['gaps']), params=None))
                continue
            if nd['d'] < tl['value'] - 1e-9:
                continue                                  # below the junction's minimum thread: not a candidate
            need = nd['d']                                 # fit_checks: 1 x d for a screw in a steel nut
            p, words = nut_design(sysd, nd, sorted(lengths.get(nd['d'], [])), t, th)
            fits = p is not None
            ok = fits and eng >= need - 1e-9
            why = []
            if eng < need - 1e-9:
                why.append('engagement %g < %g (fit_checks 1 x d, steel nut)' % (eng, need))
            if not fits:
                why.append(words.get('refused', '') + '; ' + words.get('walls', '') + '; ' + words.get('tips', ''))
            L = None
            if fits:
                L = round(p['nut_top_mm'] + p['nut_height_mm'] + t, 4)
            rows.append(dict(joint_kind=kind, joints=len(joints), tnut=tv, screw=sv, through_mm=t, spec=label,
                             nut_rows=src, engagement_mm=eng, required_mm=need, pocket_fits=fits, passes=ok,
                             screw_L_mm=L, why='; '.join(why) if why else 'passes', params=p))
            if ok and (tv, sv, t, kind) not in chosen:
                chosen[(tv, sv, t, kind)] = rows[-1]
    gaps = [dict(id='fastener-data', what='slot T-nuts held only by thread (tnut-sliding-slot8-M6/M8): their thread '
                 'length is not held', source_to='the manufacturer datasheet of a slot-8 T-nut (commercial)'),
            dict(id='fastener-data', what='no long (coupling) nut row: DIN 6334 / ISO 4033 high nut not held',
                 source_to='DIN 6334 or ISO 4033 dimension tables'),
            dict(id='fastener-data', what='no threaded-insert row (heat-set insert for PLA)',
                 source_to='a heat-set insert manufacturer datasheet (commercial)')]
    changes = []
    for depth in slot_depths:
        s2 = dict(sysd, slot_depth_mm=float(depth))
        for label, nd, th, eng, src in cands:
            lo = max((x['value'] for x in limits.values() if x['value'] is not None), default=None)
            if eng < nd['d'] - 1e-9 or lo is None or nd['d'] < lo - 1e-9:
                continue
            for t in sorted({r['through_mm'] for r in rows}):
                p, words = nut_design(s2, nd, sorted(lengths.get(nd['d'], [])), t, th)
                pok, pmsg = profile_ok(s2, depth)
                changes.append(dict(change='slot depth %g mm (rail profile change)' % depth, spec=label, through_mm=t,
                                    fits=p is not None and pok, profile_ok=pok, why=('profile fails: ' + pmsg[0]) if
                                    not pok else'fits' if p else words.get('refused', '') + '; ' +
                                    words.get('walls', '') + '; ' + words.get('tips', '')))
    return dict(ok=True, system=sysd.get('name'), rows=rows, chosen=list(chosen.values()), gaps=gaps,
                design_changes=changes, thread_limits={k: dict(value=v['value'], governing_part=v['governing_part'],
                                                               gaps=v['gaps'], per_part=[dict(part=x['part'],
                                                               value=x['value'], tool=x['tool'],
                                                               resolved_by=x['resolved_by'],
                                                               credibility=x['credibility']) for x in v['per_part']])
                                                       for k, v in limits.items()},
                rule='d >= the tool x material junction min_thread_d_mm (largest of the printed parts in the stack); '
                     'engagement >= fit_checks factor x d (1 x d, steel nut)')


def make_equivalent(manager, row):
    """A passing candidate's T-nut through mech-part-from-source, linked to the variant it replaces."""
    from mech.custom.parametric_parts import SCHEMA
    from mech.custom.part_source import part_from_source
    rec = dict(schema=SCHEMA, family='tslot-nut-sloped', units='mm', parameters=row['params'], features=[])
    out = part_from_source(manager, source='parametric:tslot-nut-sloped', recipe=json.dumps(rec), material='pla')
    if not out.get('ok'):
        return None
    v = next((x for x in _all(manager, 'MechPartVariant') if _g(x, 'name') == out['variant']), None)
    link = dict(equivalent_of=row['tnut'], fastener_spec=dict(nut=row['nut_rows'], screw_L_mm=row['screw_L_mm']),
                same_reference_locations=True)
    if v is not None:
        try:
            setattr(v, 'notes', json.dumps(link)) if not isinstance(v, dict) else v.__setitem__('notes', json.dumps(link))
        except Exception:
            pass
    return dict(variant=out['variant'], **link)


def fastener_variants(manager, assembly='', slot_depths='', make='yes', **_):
    """mech-fastener-variants (analysis entry): the table, the passing candidates' equivalent T-nuts."""
    deps = [float(x) for x in str(slot_depths or '').replace(',', ' ').split()] or [10.0, 11.0, 12.0]
    r = evaluate(manager, assembly, deps)
    if r.get('ok') and str(make) == 'yes':
        r['made'] = [m for m in (make_equivalent(manager, c) for c in r['chosen']) if m]
    for x in r.get('rows', []):
        x.pop('params', None)
    for x in r.get('chosen', []):
        x.pop('params', None)
    return r


def nut_height_search(manager, assembly, d_max_extra=4.0, step=0.5):
    """Dustin 2026-11-30: "Just change the nut height if it needs changed" and "some excess is also allowable".
    The captive nut's height is free: ONE T-nut design for every captive-nut joint of the assembly, with a nut of height
    m >= the engagement fit_checks needs (1 x d, d = the tool x material minimum thread). Excess is allowed where it sits
    in free slot space: the nut may extend below the pocket's walled part (the T-nut flanks narrow there) down to the
    slot's own flank line (clearance NUT_CLEARANCE_MM), and the screw may run past the nut down to 0.5 mm off the slot
    floor (nut_design's tip rule). The pocket keeps its walls (NUT_WALL_MM) from the nut top down to the flank limit
    n_hi; below that the nut stands in the slot channel. Tried at the current slot depth, then deeper in `step` mm
    (a rail-profile change), smallest first. -> dict(chosen, tried=[...], basis)."""
    import math
    from mech.custom import flat_slot as fs
    from mech.custom.families import extrusion_lattice as el
    groups = _groups(manager, assembly)
    tv = next(iter(groups))[0]
    sysd = _system(manager, tv)
    lim = [thread_limit(manager, [k[0]])['value'] for k in groups]
    dmin = max(x for x in lim if x is not None) if any(x is not None for x in lim) else None
    if dmin is None:
        return dict(ok=False, error='no tool x material min_thread_d_mm row')
    nuts = sorted([(float(d['d']), float(d['s_nom']), n) for n, d in _nut_rows(manager) if 'd' in d and 's_nom'
                   in d and float(d['d']) >= dmin - 1e-9])
    d_thr, s_nom, src = nuts[0]
    lengths = sorted(float(dd['L']) for n, dd in _rows(manager, _fc.screw_family(manager)[0] + '-') if float(dd.get('d', 0)) == d_thr)
    thick = sorted({k[2] for k in groups})
    w, lip, D0 = (float(sysd[k]) for k in ('slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm'))
    th = el.lip_underside_deg(sysd)
    c, tt, co = fs.NUT_CLEARANCE_MM, math.tan(math.radians(th)), math.cos(math.radians(th))
    s_p = s_nom + 2 * fs.POCKET_CLEARANCE_MM
    need = s_p / 2 + fs.NUT_WALL_MM
    n_lo = lip + c / co + (need - w / 2) * tt
    tried = []
    D = D0
    while D <= D0 + d_max_extra + 1e-9:
        n_hi = D + w / 2 - c * math.sqrt(2) - need               # walled pocket ends here
        n_flank = D + w / 2 - c * math.sqrt(2) - s_p / 2          # the nut itself clear of the slot flank
        tip_max = D - 0.5
        best = None
        for i in range(0, 61):
            top = round(n_lo + 0.05 * i, 4)
            if top >= n_hi:
                break
            for j in range(0, 41):
                m_ = round(d_thr + 0.1 * j, 4)                    # parametric height >= 1 x d
                if top + m_ + fs.POCKET_CLEARANCE_MM > n_flank + 1e-9:
                    break
                ok, per = True, {}
                for t in thick:
                    Ls = [L for L in lengths if L - t <= tip_max + 1e-9 and min(L - t, top + m_) - top >= d_thr - 1e-9]
                    if not Ls:
                        ok = False
                        break
                    L = min(Ls)
                    per[t] = dict(screw_L=L, tip=round(L - t, 4), engagement=round(min(L - t, top + m_) - top, 4),
                                  screw_past_nut_mm=round(max(0.0, L - t - top - m_), 4),
                                  tip_to_floor_mm=round(D - (L - t), 4))
                if ok:
                    best = dict(slot_depth_mm=D, nut_top_mm=top, nut_height_mm=m_, per_thickness=per,
                                walled_pocket_mm=round(min(n_hi, top + m_) - top, 4),
                                nut_below_walls_mm=round(max(0.0, top + m_ - n_hi), 4),
                                nut_to_flank_mm=round(n_flank - (top + m_), 4))
                    break
            if best:
                break
        pok, pmsg = profile_ok(sysd, D)
        if not pok:
            best = None
        tried.append(dict(slot_depth_mm=D, fits=bool(best), profile_ok=pok, profile_errors=pmsg[:2],
                          window=[round(n_lo, 4), round(n_hi, 4)],
                          nut_flank_limit=round(n_flank, 4), tip_max=round(tip_max, 4),
                          why='fits' if best else ('the profile fails extrusion_lattice.check: %s' % pmsg[0] if not
                                                    pok else None) or 'no nut top / height (>= %g) gives every joint thickness %s a '
                          'catalogue screw (%s) that engages %g mm with its tip <= %.2f' % (
                              d_thr, thick, ', '.join('%g' % L for L in lengths[:6]), d_thr, tip_max)))
        if best:
            best.update(thread='M%g' % d_thr, nut_af_mm=s_nom, nut_af_source=src, rail_profile_change=D > D0 + 1e-9,
                        basis='PARAMETRIC nut height %g mm: a non-catalogue design value awaiting a sourced part (no '
                              'held taller M%g nut row reaches it: ISO 4032 m 4.7; ISO 4033 / DIN 6334 not held)' % (
                                  best['nut_height_mm'], d_thr))
            return dict(ok=True, chosen=best, tried=tried, min_thread_mm=dmin)
        D = round(D + step, 4)
    return dict(ok=True, chosen=None, tried=tried, min_thread_mm=dmin)


def nut_window(d, top, tip, flank_limit, pocket_clearance, standard, optimum=None, strict=None):
    """Dustin 2026-11-30: "a minima and maxima of what is allowed in terms of nut height ... an optimum nut height to
    aim to get as close as possible to ... a strict setting where ... it has to be a very exact height".
      min       the height giving the engagement fit_checks needs (1 x d) within the screw's reach: d, provided the
                screw tip reaches top + d (else the window is empty: the screw is short)
      max       the tallest nut whose bottom (+ the pocket clearance) stays inside the slot's own flank line below the
                pocket (its excess in free slot space); first obstruction = the slot flank
      optimum   default the minimum (least excess, least material) unless set; always clipped into [min, max]
      strict    dict(height, tol): a standard nut only if within tol of the height, else custom-made, or 'file down'
                the nearest taller standard nut
    standard: [(row name, height m)]. -> dict(min, max, optimum, optimum_rule, strict, candidates, chosen, kind,
    excess_mm, clearance_mm, empty_reason)."""
    mn = d if tip - top >= d - 1e-9 else None
    mx = round(flank_limit - pocket_clearance - top, 4)
    out = dict(min=mn, max=mx, first_obstruction='the slot flank below the pocket (clearance %g)' % pocket_clearance,
               strict=strict, candidates=[(n, h, mn is not None and mn - 1e-9 <= h <= mx + 1e-9) for n, h in standard])
    if mn is None or mx < mn - 1e-9:
        out.update(kind='infeasible', chosen=None, optimum=None,
                   empty_reason='screw tip reaches only %.3f mm below the nut top (needs %g)' % (tip - top, d) if mn is
                   None else 'max %.3f < min %g' % (mx, mn))
        return out
    opt = mn if optimum is None else min(max(optimum, mn), mx)
    out.update(optimum=opt, optimum_rule='set' if optimum is not None else 'default: the minimum (least excess, least '
               'material)')
    if strict:
        h, tol = strict['height'], strict['tol']
        hit = [(n, m) for n, m in standard if abs(m - h) <= tol + 1e-9]
        if hit:
            n, m = hit[0]
            out.update(kind='standard (strict)', chosen=dict(name=n, height=m))
        else:
            taller = sorted([(m, n) for n, m in standard if m > h + tol], key=lambda x: x[0])
            out.update(kind='custom (strict)', chosen=dict(name=None, height=h, route=(
                'file down standard nut %s from %g to %g mm' % (taller[0][1], taller[0][0], h)) if taller else
                'custom-made (no taller standard nut held to file down)'))
    else:
        inside = [(abs(m - opt), m - mn, n, m) for n, m in standard if mn - 1e-9 <= m <= mx + 1e-9]
        if inside:
            _a, _b, n, m = sorted(inside)[0]
            out.update(kind='standard', chosen=dict(name=n, height=m))
        else:
            near = sorted(((m - mn) if m < mn else (m - mx), n, m) for n, m in standard)
            out.update(kind='custom (no standard height in the window)', chosen=dict(
                name=None, height=opt, route='custom-made at the optimum %g mm; nearest standard heights outside the '
                'window: %s' % (opt, ', '.join('%s %g (%+.2f)' % (n, m, dd) for dd, n, m in sorted(near, key=lambda x:
                                                                                                  abs(x[0]))[:3]))))
    h = out['chosen']['height']
    out.update(excess_mm=round(max(0.0, top + h - min(tip, top + h)), 4) if h else None,
               screw_past_nut_mm=round(max(0.0, tip - (top + h)), 4),
               clearance_mm=round(flank_limit - pocket_clearance - (top + h), 4))
    return out


def station_windows(manager, assembly, slot_depth=None, top=None, optimum=None, strict=None):
    """Per nut station type (the thickness the screw passes) at a slot depth: the nut-height window and the choice.
    Standard heights: the held ISO 4035 / ISO 4032 rows of the thread (single nuts)."""
    import math
    from mech.custom import flat_slot as fs
    from mech.custom.families import extrusion_lattice as el
    groups = _groups(manager, assembly)
    sysd = _system(manager, next(iter(groups))[0])
    dmin = max(x for x in (thread_limit(manager, [k[0]])['value'] for k in groups) if x is not None)
    rows = sorted([(float(dd['d']), n, float(dd['m']), float(dd['s_nom'])) for n, dd in _nut_rows(manager)
                   if 'm' in dd and float(dd.get('d', 0)) == dmin])
    standard = [(n, m) for _d, n, m, _s in rows]
    s_nom = rows[0][3]
    w, lip = float(sysd['slot_opening_mm']), float(sysd['slot_lip_mm'])
    D = float(slot_depth if slot_depth is not None else sysd['slot_depth_mm'])
    th = el.lip_underside_deg(sysd)
    c, tt, co = fs.NUT_CLEARANCE_MM, math.tan(math.radians(th)), math.cos(math.radians(th))
    s_p = s_nom + 2 * fs.POCKET_CLEARANCE_MM
    n_lo = lip + c / co + (s_p / 2 + fs.NUT_WALL_MM - w / 2) * tt
    top = n_lo if top is None else top
    flank = D + w / 2 - c * math.sqrt(2) - s_p / 2
    # r9: the window's max obeys the T-nut generator's own pocket check (0.8 mm walls top and bottom), not only the
    # slot flank: the nut must sit inside a pocket the T-nut rule accepts
    from mech.custom import parametric_parts as pp
    base = dict(zip(pp.SLOPED_NUT_DIMS, pp.SLOPED_NUT_DEFAULT), slot_depth_mm=D)
    flank = min(flank, top + max_pocket(base, s_p, round(top + 0.01, 4)))
    lengths = sorted(float(dd['L']) for n, dd in _rows(manager, _fc.screw_family(manager)[0] + '-') if float(dd.get('d', 0)) == dmin)
    out = {}
    pok, pmsg = profile_ok(sysd, D)
    for (tv, sv, t, kind), joints in sorted(groups.items()):
        Ls = [L for L in lengths if L - t <= D - 0.5 + 1e-9]
        L = max(Ls) if Ls else None
        tip = (L - t) if L else 0.0
        w_ = nut_window(dmin, top, tip, flank, fs.POCKET_CLEARANCE_MM, standard, optimum, strict)
        w_.update(slot_depth_mm=D, nut_top_mm=round(top, 4), screw_L=L, tip=round(tip, 4), through_mm=t,
                  joints=len(joints), profile_ok=pok, profile_errors=pmsg[:2])
        if not pok:                                       # the window may exist, the profile does not
            w_.update(kind='infeasible (profile)', chosen=None,
                      empty_reason='the slot depth %g fails extrusion_lattice.check: %s' % (D, pmsg[0]))
        out['%s t=%g' % (kind, t)] = w_
    return out


def profile_ok(sysd, slot_depth):
    """r9 (2026-11-30): a proposed slot depth must pass the profile's own rule (extrusion_lattice.check) for every
    profile the shelf uses on this system (the 4-slot posts / joists and the 2-slot rails). -> (ok, [messages])."""
    from mech.custom.families import extrusion_lattice as el
    msgs = []
    tmp = '_fv_check'
    base = el.SYSTEMS.get(sysd.get('name')) or sysd     # the full system (bore, walls) behind the row
    el.SYSTEMS[tmp] = dict(base, slot_depth_mm=float(slot_depth))
    try:
        for label, kinds in (('4-slot', {}), ('2-slot', {'E': 'covered-slot', 'W': 'covered-slot'})):
            spec = el.default_spec(tmp)
            for k in spec['sides']:
                spec['sides'][k] = kinds.get(k[-1], 't-slot')
            for e in el.check(el.complete(spec)):
                msgs.append('%s %s %s: %s' % (label, e['rule'], e['element'], e['message']))
    finally:
        el.SYSTEMS.pop(tmp, None)
    return not msgs, msgs


#: The screw tip stays this far off the slot floor. UNSOURCED design default: it was a literal inside
#: flat_slot.nut_design ("stops at least 0.5 mm off the slot floor"); named here, value unchanged (Dustin 2026-11-30:
#: keep 0.5).
FLOOR_ALLOWANCE_MM = 0.5


def generated_search(manager, assembly, af_step=0.25, m_step=0.1, top_step=0.01):
    """Dustin 2026-11-30: custom nut types / heights / threads may be generated from the thread math. Search a
    GENERATED hex nut (the held M5 template's thread and pitch; across-flats and height free) and GENERATED screw lengths
    per station, at the CURRENT rail (slot depth unchanged), running every existing rule:
      R1 T-nut pocket: parametric_parts._sloped_nut_check (0.8 mm wall at the pocket top AND bottom, floor clearance,
         lip / stem) on the T-nut recipe that would carry the nut
      R2 T-nut body in the slot: flat_slot.fit (clearance to every slot face)
      R3 rail profile: extrusion_lattice.check at the current depth (unchanged)
      R4 tip <= slot depth - FLOOR_ALLOWANCE_MM (0.5, unsourced default)
      R5 engagement: fit_checks.thread_engagement (1 x d steel) on min(tip, nut bottom) - nut top
      R6 the nut's own wall around the thread (s - d) / 2 > 0 (no sourced minimum: reported, a gap)
    Order: across-flats from the template's down (closest to the standard first), height from 1 x d up (the optimum =
    the minimum), the nut top as high as R1 allows (more room for the tip). Per station the tip is the middle of
    [nut top + engagement, slot depth - allowance]; L = tip + the thickness the screw passes.
    -> dict(chosen, rules=[...], near_misses=[...], stations={...})."""
    import math
    from mech.custom import parametric_parts as pp, flat_slot as fs
    from mech.custom.fit_checks import thread_engagement
    groups = _groups(manager, assembly)
    tv = next(iter(groups))[0]
    sysd = _system(manager, tv)
    td = _jl(_g(next(v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == tv), 'dims_json'), {})
    base = {k: td[k] for k in pp.SLOPED_NUT_DIMS if k in td}
    if len(base) != len(pp.SLOPED_NUT_DIMS):
        base = dict(zip(pp.SLOPED_NUT_DIMS, pp.SLOPED_NUT_DEFAULT))
    dmin = max(x for x in (thread_limit(manager, [k[0]])['value'] for k in groups) if x is not None)
    tmpl = next((n for n, dd in _rows(manager, _fc.nut_family(manager) + '-') if float(dd.get('d', 0)) == dmin), None)
    tdims = _jl(_g(next(v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == tmpl), 'dims_json'), {})
    d, s0 = float(tdims['d']), float(tdims['s_nom'])
    D = float(sysd['slot_depth_mm'])
    tip_max = round(D - FLOOR_ALLOWANCE_MM, 4)
    pok, pmsg = profile_ok(sysd, D)
    thick = sorted({k[2] for k in groups})
    near = []
    s = s0
    while s > d + 1e-9:
        wall = (s - d) / 2.0
        m = d
        while m <= d + 1.0 + 1e-9:
            ok_top = None
            for i in range(0, 400):
                top = round(2.0 + top_step * i, 4)
                if top + d > tip_max + 1e-9:
                    break
                q = dict(base, nut_af_mm=round(s + 2 * fs.POCKET_CLEARANCE_MM, 6),
                         nut_height_mm=round(m + fs.POCKET_CLEARANCE_MM, 6), nut_top_mm=top,
                         length_mm=math.ceil((2 * (s + 2 * fs.POCKET_CLEARANCE_MM) / math.sqrt(3) + 2 * base['wall_mm'])
                                             * 2 - 1e-9) / 2)
                try:
                    pp._sloped_nut_check(q)
                except ValueError as e:
                    last = str(e)
                    continue
                probs, _info = fs.fit(q, sysd)
                if probs:
                    last = '; '.join(probs)
                    continue
                ok_top = (top, q)
                break
            if ok_top is None:
                near.append(dict(af=s, m=m, why='R1/R2: ' + last))
                m = round(m + m_step, 4)
                continue
            top, q = ok_top
            lo = round(top + d, 4)
            if lo > tip_max + 1e-9:
                near.append(dict(af=s, m=m, why='R4: needs tip %g > %g' % (lo, tip_max)))
                m = round(m + m_step, 4)
                continue
            tip = round((lo + tip_max) / 2.0, 1)
            tip = min(max(tip, lo), tip_max)
            eng = round(min(tip, top + m) - top, 4)
            te = thread_engagement(d, eng, 'steel')
            if te['ok'] is not True:
                near.append(dict(af=s, m=m, why='R5: engagement %g' % eng))
                m = round(m + m_step, 4)
                continue
            stations = {}
            for t in thick:
                L = round(tip + t, 4)
                stations['t=%g' % t] = dict(through_mm=t, screw_L=L, tip=tip, engagement=eng,
                                            engagement_margin=round(eng - d, 4),
                                            floor_clearance=round(D - tip, 4),
                                            floor_margin=round(D - tip - FLOOR_ALLOWANCE_MM, 4),
                                            screw_past_nut=round(max(0.0, tip - top - m), 4))
            rules = [dict(rule='R1 parametric_parts._sloped_nut_check (T-nut pocket walls 0.8 top and bottom, floor, '
                               'lip)', result='pass', at=dict(top=top, pocket=q['nut_height_mm'],
                                                              af=q['nut_af_mm'], length=q['length_mm'])),
                     dict(rule='R2 flat_slot.fit (T-nut body clearance to the slot)', result='pass'),
                     dict(rule='R3 extrusion_lattice.check (rail, depth %g unchanged)' % D,
                          result='pass' if pok else 'fail: ' + pmsg[0]),
                     dict(rule='R4 tip <= depth - %g (unsourced default)' % FLOOR_ALLOWANCE_MM,
                          result='pass (tip %g <= %g)' % (tip, tip_max)),
                     dict(rule='R5 fit_checks.thread_engagement (1 x d, steel)', result='pass (%g >= %g)' % (eng, d)),
                     dict(rule='R6 nut wall around the thread (s - d) / 2 > 0', result='pass (%g mm; no sourced '
                          'minimum held: a gap)' % round(wall, 4))]
            return dict(ok=pok, chosen=dict(template=tmpl, across_flats=s, height=m, nut_top=top, tnut_params=q,
                                            thread_wall_mm=round(wall, 4), tip=tip,
                                            window=dict(min=d, max=round(q['nut_height_mm'] - fs.POCKET_CLEARANCE_MM, 4),
                                                        optimum=m, optimum_rule='default: the minimum (1 x d)',
                                                        strict=False, chosen=m, how='generated (custom-made)')),
                        rules=rules, near_misses=near[:12], stations=stations, slot_depth=D, tip_max=tip_max)
        s = round(s - af_step, 4)
    return dict(ok=False, chosen=None, near_misses=near[-12:], rules=[], slot_depth=D)


def apply_generated(manager, assembly, suffix='~fv1'):
    """Build the EQUIVALENT assembly (additive: nothing existing is changed or removed): the generated nut, the
    generated screw per station, the T-nut recipe re-made through mech-part-from-source for the generated nut, every
    other instance / joint copied unchanged at the SAME placement. Station equality is then PROVEN (every placement,
    joint origin and feature reference compared with the original). -> dict(assembly, made, equality, search)."""
    import copy as _copy
    import types
    from mech.custom.fastener_generator import generate_nut, generate_screw
    from mech.custom.parametric_parts import SCHEMA
    from mech.custom.part_source import part_from_source
    r = generated_search(manager, assembly)
    if not r.get('ok') or not r.get('chosen'):
        return dict(ok=False, error='no generated nut passes every rule', search=r)
    ch = r['chosen']
    nut = generate_nut(manager, ch['template'], ch['height'], ch['across_flats'])
    rec = dict(schema=SCHEMA, family='tslot-nut-sloped', units='mm', parameters=ch['tnut_params'], features=[])
    tn = part_from_source(manager, source='parametric:tslot-nut-sloped', recipe=json.dumps(rec), material='pla')
    if not tn.get('ok'):
        return dict(ok=False, error='the T-nut recipe was refused: %s' % tn.get('error'), search=r)
    groups = _groups(manager, assembly)
    screw_for, made = {}, dict(nut=nut['variant'], tnut=tn['variant'], screws={})
    for (tv, sv, t, kind), joints in groups.items():
        st = r['stations']['t=%g' % t]
        g = generate_screw(manager, sv, st['screw_L'])
        made['screws'][g['variant']] = dict(template=sv, how=g['how_obtained'], through=t)
        for jn in joints:
            screw_for[jn] = g['variant']
    new = assembly + suffix
    tabs = manager.objectTables
    rn = lambda x: new + x[len(assembly):] if isinstance(x, str) and x.startswith(assembly) else x
    a0 = next(x for x in _all(manager, 'MechAssembly') if _g(x, 'name') == assembly)
    a1 = _copy.deepcopy(dict(vars(a0)) if not isinstance(a0, dict) else a0)
    a1 = {k: v for k, v in a1.items() if not k.startswith('_')}
    a1.update(name=new, ground_instance=rn(a1.get('ground_instance')),
              notes='EQUIVALENT of %s (fastener_spec: thread engagement; generated nut %s, generated screws, T-nut %s; '
                    'same reference locations)' % (assembly, nut['variant'], tn['variant']))
    tabs['MechAssembly'][new] = types.SimpleNamespace(**a1)
    swap = {}
    for jr in _all(manager, 'MechJoint'):
        if _g(jr, 'assembly_ref') != assembly or _g(jr, 'name') not in screw_for:
            continue
        for f in _jl(_g(jr, 'fastener_refs_json'), []):
            v = _g(tabs['MechPartInstance'].get(f), 'variant_ref') or ''
            if v.startswith('gen-tslot-nut'):
                swap[f] = tn['variant']
            elif _fc.is_nut(v):
                swap[f] = nut['variant']
            elif _fc.is_headed_screw(v, manager) and not v.startswith(_fc.GENERATED_SCREW_PREFIX):
                swap[f] = screw_for[_g(jr, 'name')]
    for i in list(_all(manager, 'MechPartInstance')):
        if _g(i, 'assembly_ref') != assembly:
            continue
        d_ = {k: v for k, v in (vars(i) if not isinstance(i, dict) else i).items() if not k.startswith('_')}
        d_ = _copy.deepcopy(d_)
        d_.update(name=rn(d_['name']), assembly_ref=new, variant_ref=swap.get(d_['name'], d_['variant_ref']))
        tabs['MechPartInstance'][d_['name']] = types.SimpleNamespace(**d_)
    for jr in list(_all(manager, 'MechJoint')):
        if _g(jr, 'assembly_ref') != assembly:
            continue
        d_ = _copy.deepcopy({k: v for k, v in (vars(jr) if not isinstance(jr, dict) else jr).items()
                             if not k.startswith('_')})
        d_.update(name=rn(d_['name']), assembly_ref=new, instance_a=rn(d_['instance_a']),
                  instance_b=rn(d_['instance_b']),
                  fastener_refs_json=json.dumps([rn(x) for x in _jl(d_.get('fastener_refs_json'), [])]))
        tabs['MechJoint'][d_['name']] = types.SimpleNamespace(**d_)
    # equality proof: every instance's placement and every joint's origin and feature references are identical
    diff = []
    i0 = {_g(i, 'name')[len(assembly):]: i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly}
    i1 = {_g(i, 'name')[len(new):]: i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == new}
    if set(i0) != set(i1):
        diff.append('instance sets differ')
    for k in i0:
        if _jl(_g(i0[k], 'placement_json'), {}) != _jl(_g(i1.get(k), 'placement_json'), {}):
            diff.append('placement %s' % k)
    j0 = {_g(j, 'name')[len(assembly):]: j for j in _all(manager, 'MechJoint') if _g(j, 'assembly_ref') == assembly}
    j1 = {_g(j, 'name')[len(new):]: j for j in _all(manager, 'MechJoint') if _g(j, 'assembly_ref') == new}
    for k in j0:
        for f in ('limits_json', 'feature_a', 'feature_b', 'kind'):
            if _g(j0[k], f) != _g(j1.get(k), f):
                diff.append('joint %s %s' % (k, f))
    swapped = sorted({(_g(i0[k], 'variant_ref'), _g(i1[k], 'variant_ref')) for k in i0
                      if _g(i0[k], 'variant_ref') != _g(i1[k], 'variant_ref')})
    equality = dict(instances=len(i0), joints=len(j0), placement_and_station_differences=diff,
                    ok=not diff, variant_swaps=swapped)
    return dict(ok=not diff, assembly=new, equivalent_of=assembly, made=made, equality=equality, search=r)


def max_pocket(base, nut_af_pocket, top, step=0.01):
    """The tallest pocket the T-nut generator's own check (parametric_parts._sloped_nut_check) accepts at this pocket top
    and across-flats; 0 when none."""
    from mech.custom import parametric_parts as pp
    best, h = 0.0, step
    while h < 12.0:
        try:
            pp._sloped_nut_check(dict(base, nut_af_mm=nut_af_pocket, nut_height_mm=round(h, 4), nut_top_mm=top))
            best = round(h, 4)
        except ValueError:
            if best:
                break
        h += step
    return best
