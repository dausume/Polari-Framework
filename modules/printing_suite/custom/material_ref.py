"""
@module printing_suite.custom.material_ref

dma-8: `PrintProfile.material` is free text ('PLA (generic)'). This reads it as a core material name through the one
material model's alias lookup (materialsScience.material_view.resolve_text: name or aliases_json, then normalised
forms with a generic qualifier dropped). The stored text is never rewritten. An unknown text resolves to nothing
and says so; it is never guessed.
"""


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def profile_material(manager, profile):
    """profile: a PrintProfile row (or dict), or the material text itself. Returns {ok, profile, text, material,
    matched_by, fdm_printing} or {ok False, profile, text, error}. fdm_printing is the coverage grade
    (valid | provisional | invalid | excluded) of the resolved material for 'fdm-printing' when it can be graded."""
    from materialsScience import material_view as mv
    text = profile if isinstance(profile, str) else (_g(profile, 'material') or '')
    name = '' if isinstance(profile, str) else (_g(profile, 'name') or '')
    r = mv.resolve_text(manager, text)
    out = dict(r, profile=name)
    if not r.get('ok'):
        return out
    try:
        from materialsScience.material_coverage import evaluate
        e = evaluate(manager, r['material'], 'fdm-printing')
        if e.get('ok'):
            out['fdm_printing'] = e['status']
            out['fdm_printing_detail'] = dict(missing=e['missing'], provisional=e['provisional'], excluded=e['excluded'])
    except ImportError:
        pass
    return out
