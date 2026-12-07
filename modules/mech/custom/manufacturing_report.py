"""
@module mech.custom.manufacturing_report

pfp-2 (EMBEDDED_PLAN_SET_REVIEW_R1 §4; PRINTED_FURNITURE_PROOF_PLAN §3.9 "tool gap", §4 "Manufacturing report per
assembly"): one assembly, one access profile -> what has to be made or bought, how, on which machine, in how many
pieces, and what it weighs. Reads rows only; writes nothing (an analysis result, like mech-part-feasibility).

PER PART (one line per distinct MechPartVariant, with its instance count):
  source     the variant's source_ref (MechExtrusionBeam:<name>, parametric:<family>, tslot-corner-cube-3way:<cfg>,
             mirror:<variant>) or 'catalogue' (a catalogue row: a bought part)
  material   the beam row's material_ref, else the variant name's '~<material>' suffix, else the catalogue row's
             material option (bought parts: not needed for the route)
  route      make = print (a polymer: pla, petg, abs, asa) or procure (a metal recipe part: threaded rod cut to length,
             a metal strip; every catalogue row). For printed parts the route per scenario is the best capability of
             mech-part-feasibility-for-profile: machine, orientation and material condition (beams: the chosen
             orientation), pieces, verdict, grade, gaps
  mass       variant mass_g x count; undetermined masses are named (most catalogue fasteners hold none)
AGGREGATE PARTS (an instance whose component_ref is a CompositionNode, mech-beam-split): the logical part's own line
  carries its feasibility per scenario (pieces from the unsplit variant on each scenario's machine); the node's
  pieces and its splice hardware (members with quantity) are listed as 'as built' (the split was made for one
  capability), and the hardware is counted in the bought / fastener totals. A scenario whose machine needs a
  different piece count than the node says so (the splice hardware then scales with pieces - 1; reported, labelled).
TOTALS: part count (instances), printed / bought counts, printed piece count per scenario, known mass, fasteners by
  size (ISO designation), the assembly's invalid joints, and every gap by name.

PRINT LIMITS: print_limits='knob' (default) judges lying-flat prints on a read-only view in which every machine that
  states no overhang / bridge limit gets the knob rows of mech-beam-strategy-study (45 deg, 10 mm; uncited, listed in
  the gaps), so the flat-printable rails can be judged lying flat as ruled; 'stated' uses the rows only (then lying is
  not evaluated and the rails are chosen standing). Generated parts whose dims_json holds no size (recipes, corner
  cubes) get a bbox_mm from their recipe parameters on the same view (recipe_bbox), stated per part.

AnalysisCall entry point (seeded in mech_shelving_seed as `mech-manufacturing-report`):
  manufacturing_report(manager, assembly, profile, scenarios='now,after-sign-offs,once-built', print_limits='knob')
"""
import json

from mech.custom.library_rows import _all, _g

POLYMERS = ('pla', 'petg', 'abs', 'asa', 'pa6-gf30')
SHOWN = ('now', 'after-sign-offs', 'once-built')


def _jl(row, key, default):
    try:
        return json.loads(_g(row, key) or '')
    except (TypeError, ValueError):
        return default


def _material(manager, v):
    src = _g(v, 'source_ref', '') or ''
    if src.startswith('MechExtrusionBeam:'):
        b = next((r for r in _all(manager, 'MechExtrusionBeam') if _g(r, 'name') == src.split(':', 1)[1]), None)
        if b is not None and _g(b, 'material_ref'):
            return _g(b, 'material_ref')
    name = _g(v, 'name')
    if '~' in name:
        suf = name.split('~')[-1]
        if suf not in ('mirror-xy',):
            return suf.split('@')[0]
    if src.startswith('mirror:'):
        return _material(manager, next((r for r in _all(manager, 'MechPartVariant') if _g(r, 'name') == src[7:]), v))
    if src.startswith('tslot-corner-cube'):
        from mech.custom.part_source import CUBE_MATERIAL
        return CUBE_MATERIAL
    return _g(v, 'material_option_ref', '') or ''


def _kind(manager, v):
    src = _g(v, 'source_ref', '') or ''
    if _g(v, 'source_kind', '') != 'generated' or not src:
        return 'catalogue'
    return src.split(':', 1)[0]


def _fastener_size(v):
    ax = _jl(v, 'axis_values_json', {})
    return _g(v, 'designation', '') or ax.get('thread') or _g(v, 'name')


def recipe_bbox(v):
    """(bbox_mm [x, y, z], how) of a generated part whose dims_json holds no size (recipe families, the corner cubes),
    from its recipe parameters; None when the family is not listed here."""
    fam, d = _g(v, 'family_ref', ''), _jl(v, 'dims_json', {})
    try:
        if fam == 'panel' and d.get('rib_depth_mm'):
            return [d['width_mm'], d['height_mm'], d['thickness_mm'] + d['rib_depth_mm']], \
                'width x height x (thickness + rib depth)'
        if fam in ('panel', 'drilled-plate'):
            return [d['width_mm'], d['height_mm'], d['thickness_mm']], 'width x height x thickness'
        if fam == 'corner-bracket':
            td = d.get('tab_depth_mm', 0.0)
            return [d['width_mm'], d['leg_b_mm'] + td, d['leg_a_mm'] + td], 'width x (leg B + tab) x (leg A + tab)'
        if fam == 'solid-round-rod':
            return [d['diameter_mm'], d['diameter_mm'], d['length_mm']], 'diameter x diameter x length'
        if fam == 'tslot-nut-sloped':
            return [d['slot_undercut_mm'], d['length_mm'], d['slot_depth_mm']], ('slot undercut x length x slot depth (an '
                                                                                 'upper bound of the body)')
        if fam in ('tslot-corner-cube-3way', 'tslot-corner-cube'):
            P = float(d.get('profile_mm') or d.get('P') or 30.0)
            k = float(d.get('key_depth_mm') or 2.5)
            return [P + k] * 3, 'profile + key depth on each axis (%g + %g)' % (P, k)
    except (KeyError, TypeError):
        return None
    return None


def _view(manager, print_limits, variants):
    """A read-only view: knob overhang / bridge rows where a machine states none (print_limits='knob', as
    mech-beam-strategy-study does) and a bbox_mm on each sizeless generated variant. Nothing is written."""
    import types
    from mech.custom.beam_strategy_study import KNOBS, flat_view
    if print_limits == 'knob':
        view, added = flat_view(manager, KNOBS['flat_overhang_deg'][0], KNOBS['flat_bridge_mm'][0])
    else:
        view, added = types.SimpleNamespace(objectTables=dict(manager.objectTables), idList=[]), []
    vt = dict(view.objectTables.get('MechPartVariant') or {})
    sized = {}
    for key, v in list(vt.items()):
        if _g(v, 'name') not in variants:
            continue
        d = _jl(v, 'dims_json', {})
        if any(k in d for k in ('bbox_mm',)) or all(k in d for k in ('L', 'width', 'height')):
            continue
        bb = recipe_bbox(v)
        if bb is None:
            continue
        fields = {k: _g(v, k) for k in ('name', 'family_ref', 'size_key', 'designation', 'axis_values_json',
                                        'length_mm', 'mass_g', 'mass_g_basis', 'source_kind', 'source_ref')}
        fields['dims_json'] = json.dumps(dict(d, bbox_mm=[round(x, 6) for x in bb[0]]), sort_keys=True)
        vt[key] = types.SimpleNamespace(**fields)
        sized[_g(v, 'name')] = dict(bbox_mm=bb[0], how=bb[1])
    view.objectTables['MechPartVariant'] = vt
    return view, added, sized


def manufacturing_report(manager, assembly='', profile='', scenarios='', print_limits='knob', **_):
    """mech-manufacturing-report (module doc)."""
    from mech.custom.profile_feasibility import part_feasibility_for_profile
    assembly, profile = str(assembly or '').strip(), str(profile or '').strip()
    print_limits = str(print_limits or 'knob').strip()
    shown = [s.strip() for s in str(scenarios or ','.join(SHOWN)).split(',') if s.strip()]
    asm = next((a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly), None)
    if asm is None:
        return dict(ok=False, status=404, knob='assembly', error='no MechAssembly named %r' % assembly)
    insts = [i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly]
    variants = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    nodes = {_g(n, 'name'): n for n in _all(manager, 'CompositionNode')}
    comps = {_g(c, 'name'): c for c in _all(manager, 'PartComponentDefinition')}
    by_var = {}
    for i in insts:
        by_var.setdefault(_g(i, 'variant_ref'), []).append(i)
    parts, gaps, fasteners = [], [], {}
    feas_cache = {}
    view, knob_rows, sized = _view(manager, print_limits, set(by_var) | {
        _g(c, 'display_name', '') for c in comps.values()})
    totals = dict(instances=len(insts), printed=0, bought=0, mass_known_g=0.0, mass_unknown=[],
                  printed_pieces={s: 0 for s in shown}, not_makeable={s: [] for s in shown})

    def feas(vname, material):
        v = variants[vname]
        key = (_g(v, 'family_ref'), _g(v, 'dims_json'), _g(v, 'source_ref', '').split(':', 1)[0], material)
        if key not in feas_cache:
            feas_cache[key] = part_feasibility_for_profile(view, variant=vname, profile=profile, material=material)
        return feas_cache[key]

    for vname in sorted(by_var):
        group = by_var[vname]
        v = variants.get(vname)
        if v is None:
            gaps.append('instance variant %s has no MechPartVariant row' % vname)
            continue
        n = len(group)
        kind = _kind(manager, v)
        mat = _material(manager, v)
        printed = kind != 'catalogue' and mat in POLYMERS
        mass = float(_g(v, 'mass_g', -1) or -1)
        line = dict(variant=vname, count=n, role=_g(group[0], 'quantity_role', 'body'), source=_g(v, 'source_ref', '')
                    or 'catalogue', kind=kind, material=mat, route='print' if printed else 'procure',
                    family=_g(v, 'family_ref', ''), mass_each_g=mass if mass >= 0 else None,
                    mass_g=round(mass * n, 3) if mass >= 0 else None, mass_basis=_g(v, 'mass_g_basis', ''),
                    size=sized.get(vname))
        if mass >= 0:
            totals['mass_known_g'] += mass * n
        else:
            totals['mass_unknown'].append('%s x %d (%s)' % (vname, n, _g(v, 'mass_g_basis', '') or 'undetermined'))
        if printed:
            totals['printed'] += n
            f = feas(vname, mat)
            if not f.get('ok'):
                line['feasibility'] = dict(ok=False, error=f.get('error'))
                gaps.append('%s: feasibility refused (%s)' % (vname, f.get('error')))
            else:
                per = {}
                for s in shown:
                    e = f['by_scenario'].get(s) or {}
                    best = e.get('best')
                    if not best:
                        per[s] = dict(makeable=False, answer=e.get('answer', ''), excluded=e.get('excluded', []))
                        totals['not_makeable'][s].append(vname)
                        continue
                    per[s] = dict(makeable=True, capability=best['capability'], pieces=best['pieces'],
                                  orientation=best.get('orientation') or '(no rule set: flat on the bed, '
                                  'envelope only)', material_condition=best.get('material_condition') or '',
                                  verdict=best['verdict'], grade=best['grade'], gaps=best.get('gaps') or [],
                                  uncited=best.get('uncited') or [], needs=best.get('needs') or [])
                    totals['printed_pieces'][s] += (best['pieces'] or 0) * n
                    if (best['pieces'] or 0) > 1 and kind != 'MechExtrusionBeam':
                        per[s]['note'] = ('%d pieces: this family has no joint design for splitting (beams are '
                                          'spliced through mech-beam-split; panels would need agg-2 tiles): counted, '
                                          'NOT designed' % best['pieces'])
                        gaps.append('%s (%s, %s): needs %d pieces but has no joint design for splitting' % (
                            vname, s, best['capability'], best['pieces']))
                    for gname in best.get('gaps') or []:
                        gaps.append('%s on %s (%s): %s' % (vname, best['capability'], s, gname))
                line['scenarios'] = per
        else:
            totals['bought'] += n
            if line['role'] == 'fastener' or kind == 'catalogue':
                sz = _fastener_size(v)
                fasteners[sz] = fasteners.get(sz, 0) + n
            line['procure'] = ('catalogue row (supplier offering rows not held: price and lead time not evaluated)'
                               if kind == 'catalogue' else
                               'bought %s cut to the recipe size (supplier offering rows not held)' % mat)
        # aggregate parts: the node of each instance
        built = []
        for i in group:
            node = nodes.get(_g(i, 'component_ref', '') or '')
            if node is None:
                continue
            members = _jl(node, 'members_json', [])
            pcs = [m for m in members if (comps.get(m['ref']) is not None and 'piece' in (_g(comps[m['ref']], 'notes', '')
                                                                                           or ''))]
            hw = [m for m in members if m not in pcs]
            built.append(dict(instance=_g(i, 'name'), node=_g(node, 'name'), pieces=len(pcs),
                              hardware=[dict(component=m['ref'], quantity=m['quantity']) for m in hw]))
            for m in hw:
                c = comps.get(m['ref'])
                hv = variants.get(_g(c, 'display_name', '')) if c is not None else None
                if hv is None:
                    gaps.append('splice hardware %s has no variant row' % m['ref'])
                    continue
                hmat = _material(manager, hv)
                hprinted = _kind(manager, hv) != 'catalogue' and hmat in POLYMERS
                hm = float(_g(hv, 'mass_g', -1) or -1)
                if hm >= 0:
                    totals['mass_known_g'] += hm * m['quantity']
                else:
                    totals['mass_unknown'].append('%s x %d (splice hardware, %s)' % (
                        _g(hv, 'name'), m['quantity'], _g(hv, 'mass_g_basis', '') or 'undetermined'))
                totals['instances'] += m['quantity']
                if hprinted:
                    totals['printed'] += m['quantity']
                    for s in shown:
                        totals['printed_pieces'][s] += m['quantity']
                else:
                    totals['bought'] += m['quantity']
                    sz = _fastener_size(hv)
                    fasteners[sz] = fasteners.get(sz, 0) + m['quantity']
        if built:
            line['as_built'] = built
            for s, e in (line.get('scenarios') or {}).items():
                if e.get('makeable') and built and e['pieces'] != built[0]['pieces']:
                    e['note'] = ('the node was split into %d pieces for its own capability; %s needs %d: splice '
                                 'hardware would scale to %d joint(s) per part' % (
                                     built[0]['pieces'], e['capability'], e['pieces'], e['pieces'] - 1))
        parts.append(line)
    joints = [j for j in _all(manager, 'MechJoint') if _g(j, 'assembly_ref') == assembly]
    invalid = [dict(joint=_g(j, 'name'), why=_g(j, 'invalid_reason')) for j in joints if _g(j, 'valid', True) is False]
    for j in invalid:
        gaps.append('invalid joint %s: %s' % (j['joint'].rsplit('/', 1)[-1], j['why'][:200]))
    for u in totals['mass_unknown']:
        gaps.append('mass undetermined: %s' % u)
    for s in shown:
        for v in totals['not_makeable'][s]:
            gaps.append('%s: %s cannot be made by any tool of %s' % (s, v, profile))
    for r in sorted(set(n.split(':', 1)[1] for n in knob_rows)):
        gaps.append('print limit %s: no machine row states it; the knob value of mech-beam-strategy-study is used '
                    '(view only, provisional)' % r)
    totals['mass_known_g'] = round(totals['mass_known_g'], 3)
    totals['mass_complete'] = not totals['mass_unknown']
    return dict(ok=True, assembly=assembly, profile=profile, scenarios=shown, parts=parts, totals=totals,
                print_limits=print_limits, knob_limit_rows=sorted(knob_rows), sized_from_recipe=sized,
                fasteners_by_size=dict(sorted(fasteners.items())), invalid_joints=invalid, gaps=gaps,
                words='%d part instances (%d printed, %d bought); printed pieces %s; known mass %.1f g%s; %d invalid '
                      'joint(s); %d gap(s)' % (
                          totals['instances'], totals['printed'], totals['bought'],
                          ', '.join('%s %d' % (s, totals['printed_pieces'][s]) for s in shown), totals['mass_known_g'],
                          '' if totals['mass_complete'] else ' (+ %d undetermined)' % len(totals['mass_unknown']),
                          len(invalid), len(gaps)))
