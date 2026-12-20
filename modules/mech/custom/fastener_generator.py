"""mech-fastener-generate: non-catalogue nuts and screws generated on demand from the thread math (2026-11-30, Dustin:
"we should be capable of autogenerating new custom heights and threads as needed ... the threads should have math
definitions and functions for generating new nut types").

What already existed and is REUSED (not duplicated):
  thread math     custom/fastening.py: pitch_diameter (d2 = d - 0.6495 P, basis string ISO 68-1), tensile_stress_area
                  (As = pi/4 (d - 0.9382 P)^2, basis string ISO 898-1), thread_strip_area (Machinery's Handbook form);
                  those basis strings are the module's own; the standards themselves are not held as source files.
  B-rep builders  custom/freecad/assembly_worker.py specs 'nut-hex' (d, s, m) and 'screw-iso7380' (d, L, dk, k, socket);
                  custom/assembly_geometry.variant_spec maps a variant row to them.
  catalogue rows  mech_catalog_seed (ISO 7380-1 screws, ISO 4035 / 4032 nuts) with their thread / face features.
What is ADDED here: rows for a generated part, made by COPYING a held template row (its features, its head or nut
form) and changing only the generated dimensions (nut height and across-flats; screw length). The pitch is always the
template's (a held catalogue pitch): a coarse pitch for a thread size not held is a data gap, never a guess.

A generated row is marked: family 'gen-nut-hex' / 'gen-screw-button' (no standard designation is claimed), is_prior
True (provisional), basis 'generated', and its notes JSON carries equivalent_of (the nearest held standard part),
fastener_spec, how_obtained ('custom-made', or 'cut from <held longer screw>') and the thread math used."""
import copy
import json

from mech.custom import fastener_choice as _fc
from mech.custom.library_rows import _all, _g

GEN_NUT = 'gen-nut-hex'


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def _row(manager, cls, name):
    return (manager.objectTables.get(cls) or {}).get(name) or next(
        (r for r in _all(manager, cls) if _g(r, 'name') == name), None)


def _as_dict(r):
    return dict(r) if isinstance(r, dict) else {k: v for k, v in vars(r).items() if not k.startswith('_')}


def _put(manager, cls, row):
    import types
    t = manager.objectTables.setdefault(cls, {})
    if row['name'] not in t:
        t[row['name']] = types.SimpleNamespace(**row)
    return t[row['name']]


def thread_math(d, pitch):
    """The thread numbers used, from fastening.py (no new formula)."""
    from mech.custom.fastening import pitch_diameter, tensile_stress_area
    d2 = pitch_diameter(d / 1000.0, pitch / 1000.0)
    As = tensile_stress_area(d / 1000.0, pitch / 1000.0)
    return dict(d_mm=d, pitch_mm=pitch, d2_mm=round(d2['value'] * 1000, 4), d2_basis=d2['basis'],
                As_mm2=round(As['value'] * 1e6, 4), As_basis=As['basis'])


def _copy_features(manager, src, dst, dims_patch):
    out = []
    for f in _all(manager, 'MechFeature'):
        if _g(f, 'variant_ref') != src:
            continue
        r = copy.deepcopy(_as_dict(f))
        r['name'] = dst + r['name'][len(src):]
        r['variant_ref'] = dst
        fd = _jl(r.get('dims_json'), {})
        fd.update({k: v for k, v in dims_patch.items() if k in fd})
        if r.get('kind') == 'thread' and r.get('role') == 'female' and 'engagement_available_mm' in dims_patch:
            fd['engagement_available_mm'] = dims_patch['engagement_available_mm']
            r['extent_mm'] = dims_patch['engagement_available_mm']
        if r.get('kind') == 'thread' and r.get('role') == 'male' and 'L' in dims_patch:
            r['extent_mm'] = dims_patch['L']
        r['dims_json'] = json.dumps(fd)
        r['basis'] = 'derived'
        r['is_prior'] = True
        r['provenance_id'] = 'fastener-generator'
        _put(manager, 'MechFeature', r)
        out.append(r['name'])
    return out


def generate_nut(manager, template='', height=None, across_flats=None, material_class='steel',
                 how='custom-made'):
    """A hex nut of the template's thread and pitch, with a generated height m and across-flats s. With no template
    the preferred nut family's M5 (MechFastenerPreference, role nut) is the template."""
    template = template or _fc.sized_variant(manager, 'nut', 'default', 'M5')
    t = _row(manager, 'MechPartVariant', template)
    if t is None:
        return dict(ok=False, error='template %s not held' % template)
    td = _jl(_g(t, 'dims_json'), {})
    m = float(height if height is not None else td['m'])
    s = float(across_flats if across_flats is not None else td['s_nom'])
    d, P = float(td['d']), float(td['P'])
    wall = round((s - d) / 2.0, 4)
    if wall <= 0:
        return dict(ok=False, error='across-flats %g leaves no wall around the M%g thread (%g)' % (s, d, wall))
    name = '%s-M%g-s%g-m%g' % (GEN_NUT, d, s, m)
    dims = dict(d=d, P=P, m=m, s_nom=s, material_class=material_class)
    math_ = thread_math(d, P)
    note = dict(generated=True, equivalent_of=template, fastener_spec=dict(thread='M%gx%g' % (d, P), m=m, s=s),
                how_obtained=how, thread_math=math_, thread_wall_mm=wall,
                thread_wall_limit='not held (no sourced minimum nut wall around the thread): a named gap, provisional',
                material_class_basis='stated design value (as the catalogue steel nuts)')
    row = dict(name=name, family_ref=GEN_NUT, size_key='M%g' % d, designation='generated hex nut M%g s %g m %g '
               '(non-catalogue)' % (d, s, m), axis_values_json=json.dumps(dict(thread='M%g' % d, generated=True)),
               dims_json=json.dumps(dims), length_mm=-1, mass_g=-1, mass_g_basis='undetermined',
               interfaces_json=json.dumps([name + ':thread']), item_ref='', is_prior=True,
               provenance_id='fastener-generator', notes=json.dumps(note))
    _put(manager, 'MechPartVariant', row)
    feats = _copy_features(manager, template, name, dict(engagement_available_mm=m))
    return dict(ok=True, variant=name, dims=dims, features=feats, **note)


def generate_screw(manager, template='', length=None, how=''):
    """A screw of the template's head form, thread and pitch with a generated length L. With no template the
    preferred screw family's M5x14 is the template. The generated family is the one the template's family row
    states (fastener_choice.generated_family), so any head form can be generated."""
    template = template or _fc.variant_name(manager, _fc.screw_family(manager)[0], 'M5', 14)
    t = _row(manager, 'MechPartVariant', template)
    if t is None:
        return dict(ok=False, error='template %s not held' % template)
    td = _jl(_g(t, 'dims_json'), {})
    L = float(length)
    d, P = float(td['d']), float(td['P'])
    gen_family = _fc.generated_family(manager, _g(t, 'family_ref'))
    head_std = (_fc.head_description(manager, _g(t, 'family_ref')) or {}).get('standard', _g(t, 'family_ref'))
    head_name = (_g(_fc.family_row(manager, _g(t, 'family_ref')), 'display_name') or '').split(' ', 2)[-1].split(',')[0].lower()
    name = '%s-M%gx%g' % (gen_family, d, L)
    dims = dict(td, L=L)
    held = sorted(float(_jl(_g(v, 'dims_json'), {}).get('L', 0)) for v in _all(manager, 'MechPartVariant')
                  if _g(v, 'family_ref') == _g(t, 'family_ref') and float(_jl(_g(v, 'dims_json'), {}).get('d', 0)) == d)
    longer = [x for x in held if x > L]
    src = next((_g(v, 'name') for v in _all(manager, 'MechPartVariant') if _g(v, 'family_ref') == _g(t, 'family_ref')
                and float(_jl(_g(v, 'dims_json'), {}).get('d', 0)) == d
                and float(_jl(_g(v, 'dims_json'), {}).get('L', 0)) == longer[0]), None) if longer else None
    how = how or ('cut from the next longer held standard screw %s (L %g -> %g)' % (src, longer[0], L) if src else
                  'custom-made (no longer held standard length)')
    note = dict(generated=True, equivalent_of=src or template, fastener_spec=dict(thread='M%gx%g' % (d, P), L=L),
                how_obtained=how, thread_math=thread_math(d, P), head_from=template)
    row = dict(name=name, family_ref=gen_family, size_key='M%g' % d,
               designation='generated %s M%gx%g (non-catalogue; head form as %s)' % (
                   head_name or head_std + ' screw', d, L, template),
               axis_values_json=json.dumps(dict(thread='M%g' % d, nominal_length=L, generated=True)),
               dims_json=json.dumps(dims), length_mm=L, mass_g=-1, mass_g_basis='undetermined',
               interfaces_json=json.dumps([name + ':thread', name + ':head-seat']), item_ref='', is_prior=True,
               provenance_id='fastener-generator', notes=json.dumps(note))
    _put(manager, 'MechPartVariant', row)
    feats = _copy_features(manager, template, name, dict(L=L, thread_length=L))
    return dict(ok=True, variant=name, dims=dims, features=feats, **note)


def fastener_generate(manager, kind='nut', template='', height='', across_flats='', length='', **_):
    """mech-fastener-generate (analysis entry)."""
    if kind == 'nut':
        return generate_nut(manager, template, float(height) if height != '' else None,
                            float(across_flats) if across_flats != '' else None)
    if kind == 'screw':
        return generate_screw(manager, template, float(length))
    return dict(ok=False, error='kind must be nut or screw')
