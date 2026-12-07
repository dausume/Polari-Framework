"""
@module mech.custom.frame_corner_compare

Bracket corner (EMBEDDED_PLAN_SET_REVIEW_R1 §8; Dustin 2026-11-28: two structural options for the box-frame corner).
One AnalysisCall entry point, seeded in mech_frame_corner_seed as `mech-frame-corner-comparison`:

  frame_corner_comparison(manager, width_mm, depth_mm, height_mm, profile_mm=30, ...)

For one set of frame parameters it builds (or, when the same parameters were run before, reads: the assembly name is
the parameter hash) the open frame with corner='three-way' and with corner='bracket', and returns the facts side by
side, read back from each assembly's own rows and its mech-assembly-dof count:
  part counts by kind, fastener count (instances with quantity_role 'fastener'), total mass with every part whose
  mass is unknown NAMED (variant and how many; an unknown mass is never added as zero), beam lengths, mobility,
  bodies not connected to the ground (the count does not add their freedom; it is given separately, 6 per body),
  invalid joints, friction-held joints (body pairs held by one fastener with nothing else stopping the turn about it),
  and printed versus bought parts (printed = a generated variant: beams, cubes, recipe brackets; bought = a catalogue
  variant: screws, T-nuts, catalogue brackets).
No score and no winner. It edits no existing row.
"""
from mech.custom.library_rows import _all, _g

OPTIONS = ('three-way', 'bracket')
#: variant family -> part kind (anything else is 'other', named in the result)
KINDS = (('tslot-extrusion-beam', 'beam'), ('tslot-corner-cube', 'corner cube'), ('corner-bracket', 'bracket'),
         ('bracket-', 'bracket'), ('tnut-', 't-nut'), ('iso', 'screw'))


def _kind(family):
    for prefix, k in KINDS:
        if (family or '').startswith(prefix):
            return k
    return 'other'


def frame_facts(manager, assembly, generated=None):
    """The comparison facts of one written assembly, from its rows."""
    from mech.custom import dof_solver as ds
    head = next((a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly), None)
    if head is None:
        return dict(ok=False, error='no MechAssembly %r' % assembly)
    variants = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    insts = [i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly]
    joints = [j for j in _all(manager, 'MechJoint') if _g(j, 'assembly_ref') == assembly]
    by_kind, mass, unknown, printed, bought = {}, 0.0, {}, 0, 0
    for i in insts:
        v = variants.get(_g(i, 'variant_ref'))
        q = int(_g(i, 'quantity') or 1)
        k = _kind(_g(v, 'family_ref') if v is not None else '')
        by_kind[k] = by_kind.get(k, 0) + q
        m = float(_g(v, 'mass_g') or -1) if v is not None else -1.0
        if m >= 0:
            mass += m * q
        else:
            unknown[_g(i, 'variant_ref')] = unknown.get(_g(i, 'variant_ref'), 0) + q
        if v is not None and _g(v, 'source_kind') == 'generated':
            printed += q
        else:
            bought += q
    fasteners = sum(int(_g(i, 'quantity') or 1) for i in insts if _g(i, 'quantity_role') == 'fastener')
    dof = ds.solve_dof(head, manager)
    # friction-held: per body pair, the solver's own aggregate (dof_solver._pair_aggregate), valid joints only
    by_name = {_g(i, 'name'): i for i in insts}
    pairs = {}
    for j in joints:
        ok, _why = ds.validate_joint(j, by_name)
        if ok:
            pairs.setdefault(frozenset((_g(j, 'instance_a'), _g(j, 'instance_b'))), []).append(j)
    friction = sorted(n for js in pairs.values() if ds._pair_aggregate(js)['friction_held'] for n in
                      (_g(j, 'name') for j in js))
    floating = [u['instance'] for u in dof.get('under_constrained', [])
                if 'floating' in u['why'] or 'not connected' in u['why']]
    lengths = sorted({float(_g(variants[_g(i, 'variant_ref')], 'length_mm')) for i in insts
                      if _kind(_g(variants.get(_g(i, 'variant_ref')), 'family_ref')) == 'beam'})
    gen = generated or {}
    return dict(
        ok=True, assembly=assembly, corner=gen.get('corner', ''), parts_by_kind=dict(sorted(by_kind.items())),
        instances=sum(by_kind.values()), fasteners=fasteners,
        mass_g=round(mass, 2), mass_unknown=dict(sorted(unknown.items())),
        mass_basis='sum of mass_g over the parts whose mass is known; the parts in mass_unknown are NOT in it, nor '
                   'are parts_not_placed (fasteners a joint needs but no row could supply)',
        beam_lengths_mm=gen.get('beam_lengths_mm', {}), beam_length_set_mm=lengths,
        mobility=dof.get('assembly_mobility'), rigid_groups=len(dof.get('groups', [])),
        unconnected_bodies=len(floating),
        unconnected_free_dof=6 * len(floating),
        invalid_joints=len(dof.get('invalid_joints', [])), friction_held_joints=friction,
        printed_parts=printed, bought_parts=bought,
        fasteners_required=gen.get('fastening', {}).get('required') if gen.get('corner') == 'bracket' else None,
        parts_not_placed=({k: n - by_kind.get({'screws': 'screw', 'tnuts': 't-nut'}[k], 0)
                           for k, n in gen.get('fastening', {}).get('required', {}).items()}
                          if gen.get('corner') == 'bracket' else {}),
        fastening_problems=gen.get('fastening', {}).get('problems', []) if gen.get('corner') == 'bracket' else [],
        dof_note=dof.get('note', ''))


def frame_corner_comparison(manager, width_mm=400, depth_mm=300, height_mm=350, profile_mm=30, kind='frame',
                            beam_material='', tnut_variant='', screws_per_leg=2, bracket_tab_mm=0,
                            bracket_material='pla', **_):
    """mech-frame-corner-comparison: the three-way-cube frame and the bracket frame for one parameter set."""
    from mech.custom.furniture_frames import open_frame
    common = dict(width_mm=width_mm, depth_mm=depth_mm, height_mm=height_mm, profile_mm=profile_mm, kind=kind,
                  beam_material=beam_material)
    out = {}
    for corner in OPTIONS:
        extra = dict(tnut_variant=tnut_variant, screws_per_leg=screws_per_leg, bracket_tab_mm=bracket_tab_mm,
                     bracket_material=bracket_material) if corner == 'bracket' else {}
        gen = open_frame(manager, corner=corner, **dict(common, **extra))
        if not gen.get('ok'):
            out[corner] = dict(ok=False, error=gen.get('error'), suggestion=gen.get('suggestion'))
            continue
        out[corner] = dict(frame_facts(manager, gen['assembly'], gen), created=gen['created'])
    return dict(ok=all(v.get('ok') for v in out.values()), parameters=dict(common, tnut_variant=tnut_variant,
                                                                           screws_per_leg=screws_per_leg,
                                                                           bracket_tab_mm=bracket_tab_mm),
                options=list(OPTIONS), frames=out,
                note='facts only, read from each assembly\'s rows; no score and no winner. Mobility is the '
                     'mech-assembly-dof count (a count, not a rank test); bodies not connected to the ground are '
                     'reported separately and their freedom is not in that number.')
