"""
@module mech.custom.extrusion_rows

Configurable extrusion profiles on the object tree. AnalysisCall entry points (`fn(manager, **params) -> dict`,
seeded in mech_extrusion_seed, run through /executeSolutionStepped as mech-run-extrusion-*):

  extrusion_refresh(manager)                          systems, side kinds, support kinds and preset profiles -> rows
  extrusion_copy(manager, profile)                    a preset (or any profile) -> a new editable profile
  extrusion_set_parameter(manager, profile, key, value)   nx / ny / length_mm of an editable profile
  extrusion_set_kind(manager, profile, element, kind)     a cell support, side kind or boundary kind
  extrusion_evaluate(manager, profile)                re-check and recompute one profile
  extrusion_definition(manager, profile)              the math package (MathShape + Matrix rows) as JSON text
  extrusion_drawing(manager, profile)                 the section drawing as SVG text
  beam_new / beam_append / beam_machine / beam_toggle_cell / beam_set_length / beam_remove_segment /
  beam_set_process / beam_evaluate / beam_definition    beams: profiles placed along the axis (see extrusion_beam)
  fitting_evaluate / fitting_copy / fitting_set_parameter / fitting_set_choice / fitting_definition / beam_fittings
                                                      joining plates, end caps, slot covers (see extrusion_fittings)
  extrusion_set_material / extrusion_set_process / beam_set_material / fitting_set_material
                                                      mat-8: any core material (MaterialsScienceMaterial), mass and
                                                      E*I from its sections; process route reported

A change that breaks a requirement is kept and the profile shows status 'refused' with every failing element in
problems_json, so the page says what to change. Nothing is deleted: elements and slots that no longer exist are set
listed='no' / listed_under=''. Presets are fixed (editable='no'); copy one to change it.
"""
import datetime
import json

from mech import mech_extrusion_basis as rows
from mech.custom.families import extrusion_lattice as lattice
from mech.custom.library_rows import _all, _g, _put, _tables

PARAMS = (('nx', 'Cells across (x)', 'cells'), ('ny', 'Cells up (y)', 'cells'), ('length_mm', 'Length', 'mm'))


def _set(row, **fields):
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        elif getattr(row, k, None) != v:
            setattr(row, k, v)


def _profile(manager, name):
    return next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == name), None)


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


PROCESSES = ('extrusion', 'pultrusion', 'fdm-print', 'casting', 'machining')


def material_check(manager, ref, processes, condition=''):
    """mat-8: a part made in ANY core material. Returns {material, density, e_axial, status} - warnings, never a
    refusal: density / modulus that are not held are reported (mass / stiffness then show -1 = unassessed), and a
    missing process route says which process section the material lacks."""
    from materialsScience import material_view as mv
    m = mv.resolve(manager, ref)
    if m is None:
        return dict(material=ref, density=None, e_axial=None, status='material %r not found in the core model' % ref)
    name = _g(m, 'name')
    notes = []
    rho = mv.value(manager, name, 'density', condition=condition)
    if rho is None:
        d = mv.derive(manager, name)
        rho = d.get('derived', {}).get('density') if d.get('ok') else None
    if rho is None:
        notes.append('density not held: mass unassessed')
    el = mv.fem_elastic(manager, name, condition=condition)
    e_axial = None
    if el.get('ok'):
        e_axial = el.get('E') if el['model'] == 'isotropic' else el.get('E1')
        if el['model'] != 'isotropic':
            notes.append('orthotropic: E1 taken along the profile axis')
        if any('flexural' in str(b) for b in (el.get('basis') or {}).values()):
            notes.append('E is the flexural modulus (no tensile E held)')
        if any(str(b).startswith(('derived', 'knob')) for b in (el.get('basis') or {}).values()):
            notes.append('modulus is derived or a knob, not measured')
    else:
        notes.append('stiffness unassessed: ' + el.get('error', ''))
    from materialsScience.material_coverage import evaluate as grade
    for physics in ('mass-inertia', 'linear-elastic-orthotropic' if el.get('model') == 'orthotropic' else 'linear-elastic'):
        g = grade(manager, name, physics, condition)
        if g.get('ok') and g['status'] != 'valid':
            notes.append('%s %s' % (physics, g['status']))
    proc = mv.view(manager, name, sections=['process'])['sections'].get('process', {})
    routes = {c for c, sec in proc.items() if sec.get('status') != 'not-applicable'}
    na = {c for c, sec in proc.items() if sec.get('status') == 'not-applicable'}
    for p_ in processes:
        if p_ in na:
            reason = next((mv._g(r, 'notes') for r in mv._rows(manager, 'MaterialSection')
                           if mv._g(r, 'name') == '%s#process@%s' % (name, p_)), '') or 'declared'
            notes.append('%s not applicable to %s: %s' % (p_, name, reason))
    if 'machining' not in processes and not routes & set(processes):
        notes.append('no %s route recorded for %s (process sections: %s)' % (' / '.join(processes), name, ', '.join(sorted(routes)) or 'none'))
    return dict(material=name, density=rho and rho.get('value'), e_axial=e_axial, status='; '.join(notes) or 'ok')


def _elements(manager, profile_name, spec):
    keep = set()
    items = [('cell', k, 'cell ' + k, spec['cells'][k]) for k in lattice.cell_keys(spec)]
    items += [('side', k, 'side %s %s' % (k.rsplit(',', 1)[0], k.rsplit(',', 1)[1]), v) for k, v in sorted(spec['sides'].items())]
    items += [('boundary', k, 'boundary %s -> %s' % (k.rsplit(',', 1)[0], k.rsplit(',', 1)[1]), v)
              for k, v in sorted(spec['boundaries'].items())]
    items += [('core', k, 'core ' + k, v) for k, v in sorted((spec.get('cores') or {}).items())]
    items += [('junction', k, 'junction at vertex ' + k, v) for k, v in sorted((spec.get('junctions') or {}).items())]
    for n, (etype, key, label, kind) in enumerate(items):
        name = '%s|%s:%s' % (profile_name, etype, key)
        keep.add(name)
        _put(manager, rows.MechExtrusionElement, dict(name=name, profile_ref=profile_name, element_type=etype, element=key,
                                                      element_key='%s:%s' % (etype, key),
                                                      label=label, kind_ref=kind, listed='yes',
                                                      listed_under='%s:%s' % (profile_name, etype), position=n))
    for r in _all(manager, 'MechExtrusionElement'):
        if _g(r, 'profile_ref') == profile_name and _g(r, 'name') not in keep:
            _set(r, listed='no', listed_under='')


def _parameters(manager, profile_name, spec, editable):
    for key, label, unit in PARAMS:
        _put(manager, rows.MechExtrusionParameter, dict(name='%s|%s' % (profile_name, key), profile_ref=profile_name, key=key,
                                                        label=label, value=float(spec[key]), unit=unit,
                                                        editable='yes' if editable else 'no'))


def _evaluate_row(manager, row):
    spec = json.loads(_g(row, 'spec_json') or '{}')
    name = _g(row, 'name')
    spec = lattice.complete(spec) if isinstance(spec.get('nx'), int) and isinstance(spec.get('ny'), int) else spec
    problems = lattice.check(spec) if spec else [dict(rule='spec', element='', message='No configuration.')]
    fields = dict(spec_json=json.dumps(spec, sort_keys=True), problems_json=json.dumps(problems), evaluated_at=_now(),
                  system_ref=spec.get('system', ''), nx=spec.get('nx', 0), ny=spec.get('ny', 0),
                  length_mm=float(spec.get('length_mm') or 0))
    if spec.get('system') in lattice.SYSTEMS and all(isinstance(spec.get(k), int) and 1 <= spec[k] <= lattice.MAX_CELLS
                                                     for k in ('nx', 'ny')):
        _elements(manager, name, spec)                 # listed even when refused, so the failing element can be fixed
    _parameters(manager, name, spec, _g(row, 'editable') == 'yes')
    if problems:
        _set(row, status='refused', **fields)
        return dict(ok=True, profile=name, status='refused', problems=problems)
    d = lattice.build(lattice.FAMILY, spec, emit_equations=False)
    s = d['section']
    keep = set()
    for f in d['features']['slots'] + d['features']['channels']:
        i, j = f['cell']
        sname = '%s|%s' % (name, f['id'])
        keep.add(sname)
        _put(manager, rows.MechExtrusionSlot, dict(name=sname, profile_ref=name, listed_under=name, element='%d,%d,%s' % (i, j, f['side']),
                                                   kind=f['kind'], face_x_mm=round(f['face_centre_mm'][0], 3),
                                                   face_y_mm=round(f['face_centre_mm'][1], 3), outward=f['side'],
                                                   opening_mm=f['opening_mm'], depth_mm=f['depth_mm'], undercut_mm=f['undercut_mm']))
    for r in _all(manager, 'MechExtrusionSlot'):
        if _g(r, 'profile_ref') == name and _g(r, 'name') not in keep:
            _set(r, listed_under='')
    mc = material_check(manager, _g(row, 'material_ref') or 'aluminium-6060', [_g(row, 'process') or 'extrusion'])
    e = mc['e_axial']
    _set(row, material_status=mc['status'], e_axial_gpa=round(e / 1e9, 4) if e else -1.0,
         ei_x_nm2=round(e * s['ixx_mm4'] * 1e-12, 3) if e else -1.0, ei_y_nm2=round(e * s['iyy_mm4'] * 1e-12, 3) if e else -1.0)
    _set(row, status='valid', width_mm=d['outline_mm']['width'], height_mm=d['outline_mm']['height'], area_mm2=s['area_mm2'],
         mass_kg_per_m=round(s['area_mm2'] * mc['density'] / 1e6, 4) if mc['density'] else -1.0,
         ixx_mm4=s['ixx_mm4'], iyy_mm4=s['iyy_mm4'], wx_mm3=s['wx_mm3'], wy_mm3=s['wy_mm3'],
         slot_count=len(d['features']['slots']), bore_count=len(d['features']['bores']), end_tap=d['system']['end_tap'],
         identity=d['identity'], **fields)
    return dict(ok=True, profile=name, status='valid', section=s)


def extrusion_refresh(manager, **_):
    """mech-extrusion-refresh: the choice rows and the preset profiles (each evaluated)."""
    for key, sysd in lattice.SYSTEMS.items():
        _put(manager, rows.MechExtrusionSystem, dict(name=key, **{k: v for k, v in sysd.items()}))
    for key, kd in lattice.SIDE_KINDS.items():
        _put(manager, rows.MechExtrusionSideKind, dict(name=key, label=kd['label'], slotted='yes' if kd['slotted'] else 'no',
                                                       channel='yes' if kd['channel'] else 'no', requires=kd['requires']))
    for r in support_kind_rows():
        _put(manager, rows.MechExtrusionSupportKind, r)
    out = []
    for key, p in lattice.presets().items():
        row = _put(manager, rows.MechExtrusionProfile, dict(name=key, label=p['label'], like=p['like'], listed='yes',
                                                           editable='no', spec_json=json.dumps(p['spec'], sort_keys=True)))
        out.append(_evaluate_row(manager, row)['status'])
    fittings = fittings_refresh(manager)
    return dict(ok=True, systems=len(lattice.SYSTEMS), presets=len(out), valid=out.count('valid'), fittings=fittings)


def support_kind_rows():
    """Every choice that is not a side kind, one row each (cell supports keep their bare names)."""
    from mech.custom.families import extrusion_beam as beam
    out = [dict(name=k, applies_to='cell', label=v['label'], requires=v['requires']) for k, v in lattice.CELL_SUPPORTS.items()]
    for applies, table in (('boundary', lattice.BOUNDARY_KINDS), ('core', lattice.CORE_KINDS), ('junction', lattice.JUNCTION_KINDS)):
        out += [dict(name='%s-%s' % (applies, k), applies_to=applies, label=v['label'], requires=v['requires']) for k, v in table.items()]
    out += [dict(name='process-' + k, applies_to='process', label=k, requires=v) for k, v in beam.PROCESSES.items()]
    out += [dict(name='profile-process-' + k, applies_to='profile-process', label=k,
                 requires='the material should hold a process section for %s (reported, not enforced)' % k) for k in PROCESSES]
    return out


def extrusion_evaluate(manager, profile='', **_):
    row = _profile(manager, profile)
    if row is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    return _evaluate_row(manager, row)


def extrusion_copy(manager, profile='', **_):
    """mech-extrusion-copy: a new editable profile with the same configuration."""
    src = _profile(manager, profile)
    if src is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    names = {_g(r, 'name') for r in _all(manager, 'MechExtrusionProfile')}
    n = 1
    while 'custom-%d' % n in names:
        n += 1
    name = 'custom-%d' % n
    row = _put(manager, rows.MechExtrusionProfile, dict(name=name, label='Copy of ' + (_g(src, 'label') or profile), like=_g(src, 'like'),
                                                       listed='yes', editable='yes', spec_json=_g(src, 'spec_json')))
    out = _evaluate_row(manager, row)
    out['profile'] = name
    return out


def _editable(manager, profile):
    row = _profile(manager, profile)
    if row is None:
        return None, dict(ok=False, status=404, error='Unknown profile.')
    if _g(row, 'editable') != 'yes':
        return None, dict(ok=False, status=409, error='Presets are fixed: use "Copy as editable" first.')
    return row, None


def extrusion_set_parameter(manager, profile='', key='', value=None, **_):
    row, err = _editable(manager, profile)
    if err:
        return err
    if key not in ('nx', 'ny', 'length_mm'):
        return dict(ok=False, status=400, error='Only nx, ny and length_mm are numeric controls.')
    spec = json.loads(_g(row, 'spec_json'))
    try:
        v = float(value)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, error='A number is required.')
    if key in ('nx', 'ny'):
        if not v.is_integer() or not 1 <= v <= lattice.MAX_CELLS:
            return dict(ok=False, status=400, error='Cells must be a whole number 1..%d.' % lattice.MAX_CELLS)
        spec[key] = int(v)
    else:
        spec[key] = v
    _set(row, spec_json=json.dumps(spec, sort_keys=True))
    return _evaluate_row(manager, row)


def extrusion_set_kind(manager, profile='', element='', kind='', **_):
    """element = 'cell:i,j' | 'side:i,j,S' | 'boundary:i,j,E' (the element row's element_type:element)."""
    row, err = _editable(manager, profile)
    if err:
        return err
    etype, _, key = (element or '').partition(':')
    if '|' in etype:                                             # accept the element row name too
        etype = etype.split('|', 1)[1]
    table = {'cell': ('cells', lattice.CELL_SUPPORTS), 'side': ('sides', lattice.SIDE_KINDS),
             'boundary': ('boundaries', lattice.BOUNDARY_KINDS), 'core': ('cores', lattice.CORE_KINDS),
             'junction': ('junctions', lattice.JUNCTION_KINDS)}.get(etype)
    if table is None:
        return dict(ok=False, status=400, error='Pick a cell, side, boundary, core or junction first.')
    if etype in ('boundary', 'core', 'junction') and kind.startswith(etype + '-'):
        kind = kind[len(etype) + 1:]
    if kind not in table[1]:
        return dict(ok=False, status=400, error='%r is not a %s kind.' % (kind, etype))
    spec = json.loads(_g(row, 'spec_json'))
    spec.setdefault(table[0], {})
    spec = lattice.complete(spec)
    if key not in spec[table[0]]:
        return dict(ok=False, status=404, error='This profile has no %s %s.' % (etype, key))
    spec[table[0]][key] = kind
    _set(row, spec_json=json.dumps(lattice.complete(spec), sort_keys=True))
    return _evaluate_row(manager, row)


def extrusion_definition(manager, profile='', **_):
    row = _profile(manager, profile)
    if row is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    try:
        d = lattice.build(lattice.FAMILY, json.loads(_g(row, 'spec_json')))
    except ValueError as exc:
        return dict(ok=False, status=409, error=str(exc))
    return dict(ok=True, filename='extrusion-%s.json' % profile, content_type='application/json', text=json.dumps(d))


def extrusion_drawing(manager, profile='', **_):
    row = _profile(manager, profile)
    if row is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    try:
        text = lattice.svg(json.loads(_g(row, 'spec_json')))
    except ValueError as exc:
        return dict(ok=False, status=409, error=str(exc))
    return dict(ok=True, filename='extrusion-%s.svg' % profile, content_type='image/svg+xml', text=text)


# ---------------------------------------------------------------------------------------------------------------
# Beams: segments along the axis. beam_json = {units, process, segments: [{length_mm, profile_ref} |
# {length_mm, machined: {from, remove_cells}}]}. Profile segments reference profile rows by name (live: editing the
# profile changes every beam that uses it at its next evaluation).

def _beam(manager, name):
    return next((r for r in _all(manager, 'MechExtrusionBeam') if _g(r, 'name') == name), None)


def _resolve_beam(manager, bj):
    segs, missing = [], []
    for seg in bj.get('segments') or []:
        if 'machined' in seg:
            segs.append(dict(length_mm=seg['length_mm'], machined=seg['machined']))
            continue
        prow = _profile(manager, seg.get('profile_ref', ''))
        if prow is None:
            missing.append(seg.get('profile_ref', ''))
            segs.append(dict(length_mm=seg['length_mm'], profile={}))
        else:
            segs.append(dict(length_mm=seg['length_mm'], profile=json.loads(_g(prow, 'spec_json'))))
    return dict(units='mm', process=bj.get('process', 'printed'), segments=segs), missing


def _beam_evaluate_row(manager, row):
    from mech.custom.families import extrusion_beam as eb
    name = _g(row, 'name')
    bj = json.loads(_g(row, 'beam_json') or '{}')
    beam, missing = _resolve_beam(manager, bj)
    a = eb.analyse(beam)
    problems = [dict(rule='profile-ref', element='', message='Unknown profile %r.' % m) for m in missing] + a['problems']
    keep = {'MechExtrusionSegment': set(), 'MechExtrusionTransition': set(), 'MechExtrusionSlotRun': set(),
            'MechExtrusionSegmentCell': set()}
    sections = {}
    if not problems:
        d = eb.build(eb.FAMILY, beam, emit_equations=False)
        sections = {s['segment']: s for s in d['sections']}
    for seg, info in zip(bj.get('segments') or [], a['segments']):
        n = info['index']
        sname = '%s|%02d' % (name, n)
        keep['MechExtrusionSegment'].add(sname)
        sec = sections.get(n, {})
        m = seg.get('machined') or {}
        _put(manager, rows.MechExtrusionSegment, dict(
            name=sname, beam_ref=name, listed_under=name, position=n, kind=info['kind'], profile_ref=seg.get('profile_ref', ''),
            machined_from=int(m.get('from') or 0), removed_cells=' '.join(m.get('remove_cells') or []), start_mm=info['start_mm'],
            length_mm=info['length_mm'], area_mm2=float(sec.get('area_mm2', 0.0)), ixx_mm4=float(sec.get('ixx_mm4', 0.0)),
            iyy_mm4=float(sec.get('iyy_mm4', 0.0)), valid='yes' if info['valid'] else 'no'))
        if m:                                            # the stock's cells, each kept or machined away
            stock = (bj['segments'][m['from'] - 1] if isinstance(m.get('from'), int) and 1 <= m['from'] <= len(bj['segments']) else {})
            prow = _profile(manager, stock.get('profile_ref', ''))
            spec = json.loads(_g(prow, 'spec_json')) if prow is not None else {}
            for c in lattice.cell_keys(spec) if spec else []:
                if spec['cells'].get(c) == 'open':
                    continue
                cname = '%s|%s' % (sname, c)
                keep['MechExtrusionSegmentCell'].add(cname)
                _put(manager, rows.MechExtrusionSegmentCell, dict(
                    name=cname, beam_ref=name, segment=n, listed_under=sname, cell=c, editable='yes',
                    state='machined away' if c in (m.get('remove_cells') or []) else 'kept'))
    for t in a['transitions']:
        tname = '%s|t%02d' % (name, t['index'])
        keep['MechExtrusionTransition'].add(tname)
        _put(manager, rows.MechExtrusionTransition, dict(
            name=tname, beam_ref=name, listed_under=name, position=t['index'], at_mm=t['at_mm'],
            continuous_cells=' '.join(t['continuous_cells']), overlap_mm2=t['overlap_mm2'], overlap_fraction=t['overlap_fraction'],
            ok='yes' if t['ok'] else 'no', changes='; '.join(t['changes']) or 'no change'))
    for r in a['slot_runs']:
        rname = '%s|%s|%g' % (name, r['side'], r['start_mm'])
        keep['MechExtrusionSlotRun'].add(rname)
        _put(manager, rows.MechExtrusionSlotRun, dict(name=rname, beam_ref=name, listed_under=name, side=r['side'], kind=r['kind'],
                                                      start_mm=r['start_mm'], end_mm=r['end_mm'], ends=r['ends']))
    for cls, names in keep.items():
        for r in _all(manager, cls):
            if _g(r, 'beam_ref') == name and _g(r, 'name') not in names:
                _set(r, listed_under='')
    fields = dict(length_mm=a.get('length_mm', 0.0), segment_count=len(bj.get('segments') or []), process=beam['process'],
                  problems_json=json.dumps(problems), evaluated_at=_now(), through_cells=' '.join(a['through_cells']),
                  stock_segment=int(a['stock_segment'] or 0),
                  end_taps='start: %s / end: %s' % (', '.join(sorted({b['end_tap'] for b in a['end_bores']['start']})) or 'none',
                                                    ', '.join(sorted({b['end_tap'] for b in a['end_bores']['end']})) or 'none'))
    if problems:
        _set(row, status='refused', **fields)
        return dict(ok=True, beam=name, status='refused', problems=problems)
    routes = ['extrusion', 'pultrusion'] if beam['process'] == 'machined-from-stock' else list(PROCESSES)
    mc = material_check(manager, _g(row, 'material_ref') or 'aluminium-6060', [r for r in routes if r != 'machining'])
    e = mc['e_axial']
    mass = sum(sec['area_mm2'] * sec['length_mm'] for sec in d['sections']) * mc['density'] / 1e9 if mc['density'] else -1.0
    _set(row, status='valid', mass_kg=round(mass, 4) if mass >= 0 else -1.0, min_ixx_mm4=float(d['governing']['min_ixx_mm4']),
         min_iyy_mm4=float(d['governing']['min_iyy_mm4']), identity=d['identity'], material_status=mc['status'],
         min_ei_x_nm2=round(e * float(d['governing']['min_ixx_mm4']) * 1e-12, 3) if e else -1.0,
         min_ei_y_nm2=round(e * float(d['governing']['min_iyy_mm4']) * 1e-12, 3) if e else -1.0, **fields)
    return dict(ok=True, beam=name, status='valid', mass_kg=_g(row, 'mass_kg'), material_status=mc['status'])


def _beam_save(manager, row, bj):
    _set(row, beam_json=json.dumps(bj, sort_keys=True))
    return _beam_evaluate_row(manager, row)


def beam_new(manager, profile='', **_):
    """mech-extrusion-beam-new: a new beam of one segment of `profile` (at the profile's length)."""
    prow = _profile(manager, profile)
    if prow is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    names = {_g(r, 'name') for r in _all(manager, 'MechExtrusionBeam')}
    n = 1
    while 'beam-%d' % n in names:
        n += 1
    L = float(json.loads(_g(prow, 'spec_json')).get('length_mm') or 1000.0)
    bj = dict(units='mm', process='printed', segments=[dict(length_mm=L, profile_ref=profile)])
    row = _put(manager, rows.MechExtrusionBeam, dict(name='beam-%d' % n, label='Beam from ' + (_g(prow, 'label') or profile),
                                                    listed='yes', beam_json=json.dumps(bj)))
    out = _beam_evaluate_row(manager, row)
    out['beam'] = 'beam-%d' % n
    return out


def _beam_edit(manager, beam):
    row = _beam(manager, beam)
    if row is None:
        return None, None, dict(ok=False, status=404, error='Pick a beam first.')
    return row, json.loads(_g(row, 'beam_json') or '{}'), None


def beam_append(manager, beam='', profile='', length_mm=100.0, **_):
    """mech-extrusion-beam-append: add a profile segment at the end of the beam."""
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    if _profile(manager, profile) is None:
        return dict(ok=False, status=404, error='Unknown profile.')
    bj['segments'].append(dict(length_mm=float(length_mm or 100.0), profile_ref=profile))
    return _beam_save(manager, row, bj)


def _segment_index(bj, segment):
    try:
        n = int(str(segment).rsplit('|', 1)[-1])
    except ValueError:
        return None
    return n if 1 <= n <= len(bj['segments']) else None


def beam_machine(manager, beam='', segment='', **_):
    """mech-extrusion-beam-machine: add a machined copy of a profile segment (nothing removed yet) at the end."""
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    n = _segment_index(bj, segment)
    if n is None or 'machined' in bj['segments'][n - 1]:
        return dict(ok=False, status=400, error='Pick a profile segment as the stock.')
    bj['segments'].append(dict(length_mm=100.0, machined={'from': n, 'remove_cells': []}))
    return _beam_save(manager, row, bj)


def beam_toggle_cell(manager, beam='', segment=0, cell='', **_):
    """mech-extrusion-beam-toggle-cell: machine a cell away over a machined segment, or restore it."""
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    n = _segment_index(bj, segment)
    if n is None or 'machined' not in bj['segments'][n - 1]:
        return dict(ok=False, status=400, error='Only machined segments have cells to machine away.')
    cells = bj['segments'][n - 1]['machined'].setdefault('remove_cells', [])
    if cell in cells:
        cells.remove(cell)
    else:
        cells.append(cell)
        cells.sort()
    return _beam_save(manager, row, bj)


def beam_set_length(manager, beam='', segment=0, value=None, **_):
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    n = _segment_index(bj, segment)
    try:
        v = float(value)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, error='A number is required.')
    if n is None or not 1 <= v <= 12000:
        return dict(ok=False, status=400, error='Pick a segment; length must be 1..12000 mm.')
    bj['segments'][n - 1]['length_mm'] = v
    return _beam_save(manager, row, bj)


def beam_remove_segment(manager, beam='', segment=0, **_):
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    n = _segment_index(bj, segment)
    if n is None or len(bj['segments']) == 1:
        return dict(ok=False, status=400, error='Pick a segment; a beam keeps at least one.')
    if any((s.get('machined') or {}).get('from') == n for s in bj['segments']):
        return dict(ok=False, status=409, error='Machined segments use this one as their stock: remove them first.')
    del bj['segments'][n - 1]
    for s in bj['segments']:
        m = s.get('machined')
        if m and m.get('from', 0) > n:
            m['from'] -= 1
    return _beam_save(manager, row, bj)


def beam_set_process(manager, beam='', process='', **_):
    from mech.custom.families import extrusion_beam as eb
    row, bj, err = _beam_edit(manager, beam)
    if err:
        return err
    process = process[len('process-'):] if process.startswith('process-') else process
    if process not in eb.PROCESSES:
        return dict(ok=False, status=400, error='Unknown process.')
    bj['process'] = process
    return _beam_save(manager, row, bj)


def beam_evaluate(manager, beam='', **_):
    row = _beam(manager, beam)
    if row is None:
        return dict(ok=False, status=404, error='Unknown beam.')
    return _beam_evaluate_row(manager, row)


def beam_definition(manager, beam='', **_):
    from mech.custom.families import extrusion_beam as eb
    row = _beam(manager, beam)
    if row is None:
        return dict(ok=False, status=404, error='Unknown beam.')
    resolved, missing = _resolve_beam(manager, json.loads(_g(row, 'beam_json') or '{}'))
    try:
        if missing:
            raise ValueError('Unknown profile(s): ' + ', '.join(missing))
        d = eb.build(eb.FAMILY, resolved)
    except ValueError as exc:
        return dict(ok=False, status=409, error=str(exc))
    return dict(ok=True, filename='beam-%s.json' % beam, content_type='application/json', text=json.dumps(d))


# ---------------------------------------------------------------------------------------------------------------
# Fittings: joining plates, end caps and slot covers (custom/families/extrusion_fittings).

PLATE_CHOICES = {'shape': ('straight', 'l', 't', 'x', 'rect'), 'material': ('steel', 'aluminium', 'printed'),
                 'fit': ('fine', 'medium'), 'head': ('plain', 'countersunk'), 'hull': ('yes', 'no')}
PLATE_PARAMS = (('a', 'Pads (first arm / length)', 'pads'), ('b', 'Pads (second arm / width)', 'pads'),
                ('w', 'Arm width', 'pads'), ('corner_radius_mm', 'Corner radius', 'mm'), ('thickness_mm', 'Thickness (0 = table)', 'mm'))


def choice_rows():
    out = []
    for key, values in PLATE_CHOICES.items():
        for v in values:
            out.append(dict(name='plate-%s-%s' % (key, v), applies_to='plate-' + key, label='%s: %s' % (key, v),
                            requires={'head': 'countersunk needs plate thickness >= countersink depth + 0.2 mm (DIN 7991 head)',
                                      'hull': 'fills between arm ends (gusset / corner-plate form); no holes in the fill',
                                      'fit': 'ISO 273 fine (OpenBuilds, 8020) or medium (Misumi)',
                                      'material': 'sets the thickness table and the mass',
                                      'shape': 'pad layout on the system pitch'}[key]))
    return out


def _fitting(manager, name):
    return next((r for r in _all(manager, 'MechExtrusionFitting') if _g(r, 'name') == name), None)


def _fitting_evaluate_row(manager, row):
    from mech.custom.families import extrusion_fittings as ef
    cfg = json.loads(_g(row, 'config_json') or '{}')
    if _g(row, 'editable') == 'yes' and cfg.get('kind') == 'plate':
        for key, label, unit in PLATE_PARAMS:
            _put(manager, rows.MechExtrusionParameter, dict(name='%s|%s' % (_g(row, 'name'), key), profile_ref=_g(row, 'name'), key=key,
                                                            label=label, value=float(cfg.get(key) or 0), unit=unit, editable='yes'))
    try:
        d = ef.build(ef.FAMILY, cfg, emit_equations=False)
    except (ValueError, KeyError, TypeError) as exc:
        _set(row, status='refused', problems_json=json.dumps([dict(rule='fitting', element=_g(row, 'name'), message=str(exc))]),
             evaluated_at=_now())
        return dict(ok=True, fitting=_g(row, 'name'), status='refused', error=str(exc))
    f = d['fitting']
    default = {'steel': 'steel-sphc', 'aluminium': 'aluminium-6105-t5', 'printed': 'pla'}.get(f.get('material', ''), 'pla')
    ref = _g(row, 'material_ref') or default
    cond = 'printed-XY' if f.get('material') == 'printed' or ref == 'pla' else ''
    mc = material_check(manager, ref, ['fdm-print', 'casting', 'machining'] if cfg.get('kind') == 'plate' else ['fdm-print', 'casting'], condition=cond)
    if mc['density']:
        f['mass_g'] = round(f['volume_mm3'] * mc['density'] / 1e6, 2)
    _set(row, material_status=mc['material'] + ': ' + mc['status'])
    system = cfg.get('system') or (cfg.get('profile') or {}).get('system', '')
    _set(row, status='valid', problems_json='[]', system_ref=system, thickness_mm=float(f.get('thickness_mm') or 0.0),
         hole_mm=float(f.get('hole_mm') or 0.0), screw=f.get('screw', ''), head=f.get('head', ''),
         hole_count=len(f.get('holes_mm') or []) or int(f.get('screws') or 0), volume_mm3=float(f['volume_mm3']),
         mass_g=float(f['mass_g']), material=f.get('material', ''), identity=d['identity'], evaluated_at=_now())
    return dict(ok=True, fitting=_g(row, 'name'), status='valid', fitting_info=f)


def fittings_refresh(manager):
    from mech.custom.families import extrusion_fittings as ef
    for r in choice_rows():
        _put(manager, rows.MechExtrusionSupportKind, r)
    n = 0
    for key, p in ef.presets().items():
        row = _put(manager, rows.MechExtrusionFitting, dict(name=key, label=p['label'], listed='yes', listed_under='catalogue',
                                                           editable='no', kind=p['cfg']['kind'], reference=p['reference'],
                                                           config_json=json.dumps(p['cfg'], sort_keys=True)))
        n += _fitting_evaluate_row(manager, row)['status'] == 'valid'
    return n


def fitting_evaluate(manager, fitting='', **_):
    row = _fitting(manager, fitting)
    if row is None:
        return dict(ok=False, status=404, error='Unknown fitting.')
    return _fitting_evaluate_row(manager, row)


def fitting_copy(manager, fitting='', **_):
    src = _fitting(manager, fitting)
    if src is None:
        return dict(ok=False, status=404, error='Unknown fitting.')
    names = {_g(r, 'name') for r in _all(manager, 'MechExtrusionFitting')}
    n = 1
    while 'fitting-%d' % n in names:
        n += 1
    row = _put(manager, rows.MechExtrusionFitting, dict(name='fitting-%d' % n, label='Copy of ' + _g(src, 'label'), listed='yes',
                                                       listed_under='catalogue', editable='yes', kind=_g(src, 'kind'),
                                                       reference='edited copy of ' + _g(src, 'name'), config_json=_g(src, 'config_json')))
    out = _fitting_evaluate_row(manager, row)
    out['fitting'] = 'fitting-%d' % n
    return out


def _fitting_edit(manager, fitting):
    row = _fitting(manager, fitting)
    if row is None:
        return None, None, dict(ok=False, status=404, error='Unknown fitting.')
    if _g(row, 'editable') != 'yes':
        return None, None, dict(ok=False, status=409, error='Catalogue fittings are fixed: use "Copy as editable" first.')
    return row, json.loads(_g(row, 'config_json')), None


def fitting_set_parameter(manager, fitting='', key='', value=None, **_):
    row, cfg, err = _fitting_edit(manager, fitting)
    if err:
        return err
    try:
        v = float(value)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, error='A number is required.')
    if key in ('a', 'b', 'w'):
        if not v.is_integer():
            return dict(ok=False, status=400, error='Pads are whole numbers.')
        cfg[key] = int(v)
    elif key in ('corner_radius_mm', 'thickness_mm', 'length_mm'):
        cfg[key] = v
    else:
        return dict(ok=False, status=400, error='Unknown parameter.')
    _set(row, config_json=json.dumps(cfg, sort_keys=True))
    return _fitting_evaluate_row(manager, row)


def fitting_set_choice(manager, fitting='', choice='', **_):
    row, cfg, err = _fitting_edit(manager, fitting)
    if err:
        return err
    if cfg.get('kind') != 'plate':
        return dict(ok=False, status=400, error='Choices apply to plates.')
    parts = (choice or '').split('-', 2)
    if len(parts) != 3 or parts[0] != 'plate' or parts[1] not in PLATE_CHOICES or parts[2] not in PLATE_CHOICES[parts[1]]:
        return dict(ok=False, status=400, error='Unknown plate choice.')
    cfg[parts[1]] = parts[2] == 'yes' if parts[1] == 'hull' else parts[2]
    _set(row, config_json=json.dumps(cfg, sort_keys=True))
    return _fitting_evaluate_row(manager, row)


def fitting_definition(manager, fitting='', **_):
    from mech.custom.families import extrusion_fittings as ef
    row = _fitting(manager, fitting)
    if row is None:
        return dict(ok=False, status=404, error='Unknown fitting.')
    try:
        d = ef.build(ef.FAMILY, json.loads(_g(row, 'config_json')))
    except ValueError as exc:
        return dict(ok=False, status=409, error=str(exc))
    return dict(ok=True, filename='fitting-%s.json' % fitting, content_type='application/json', text=json.dumps(d))


def beam_fittings(manager, beam='', **_):
    """mech-extrusion-beam-fittings: an end cap for each end face and a flush cover for every slot run of the beam."""
    from mech.custom.families import extrusion_beam as eb
    from mech.custom.families import extrusion_fittings as ef
    row = _beam(manager, beam)
    if row is None:
        return dict(ok=False, status=404, error='Unknown beam.')
    resolved, missing = _resolve_beam(manager, json.loads(_g(row, 'beam_json') or '{}'))
    a = eb.analyse(resolved)
    if missing or a['problems']:
        return dict(ok=False, status=409, error='Evaluate the beam and fix its problems first.')
    ends = [a['_resolved'][0]['spec'], a['_resolved'][-1]['spec']]
    keep, made = set(), 0
    for n, f in enumerate(ef.fittings_for_beam(a, [{k: v for k, v in e.items() if k != '_machined'} for e in ends])):
        name = '%s|%s|%02d' % (beam, f['kind'], n)
        keep.add(name)
        cfg = {k: v for k, v in f.items() if k != 'at'}
        r = _put(manager, rows.MechExtrusionFitting, dict(name=name, label='%s for %s' % (f['kind'], beam), listed='yes', listed_under=beam,
                                                         editable='no', kind=f['kind'], at=f['at'], reference='rules only',
                                                         config_json=json.dumps(cfg, sort_keys=True)))
        made += _fitting_evaluate_row(manager, r)['status'] == 'valid'
    for r in _all(manager, 'MechExtrusionFitting'):
        if _g(r, 'listed_under') == beam and _g(r, 'name') not in keep:
            _set(r, listed_under='', listed='no')
    return dict(ok=True, beam=beam, fittings=len(keep), valid=made)



# ---------------------------------------------------------------------------------------------------------------
# mat-8: make any profile / beam / fitting in any core material

def _core_name(manager, material):
    from materialsScience import material_view as mv
    m = mv.resolve(manager, material)
    return _g(m, 'name') if m is not None else None


def extrusion_set_material(manager, profile='', material='', **_):
    row, err = _editable(manager, profile)
    if err:
        return err
    name = _core_name(manager, material)
    if name is None:
        return dict(ok=False, status=404, error='No core material %r.' % material)
    _set(row, material_ref=name)
    return _evaluate_row(manager, row)


def extrusion_set_process(manager, profile='', process='', **_):
    row, err = _editable(manager, profile)
    if err:
        return err
    process = process[len('profile-process-'):] if process.startswith('profile-process-') else process
    if process not in PROCESSES:
        return dict(ok=False, status=400, error='Process must be one of ' + ', '.join(PROCESSES))
    _set(row, process=process)
    return _evaluate_row(manager, row)


def beam_set_material(manager, beam='', material='', **_):
    row = _beam(manager, beam)
    if row is None:
        return dict(ok=False, status=404, error='Unknown beam.')
    name = _core_name(manager, material)
    if name is None:
        return dict(ok=False, status=404, error='No core material %r.' % material)
    _set(row, material_ref=name)
    return _beam_evaluate_row(manager, row)


def fitting_set_material(manager, fitting='', material='', **_):
    row, cfg, err = _fitting_edit(manager, fitting)
    if err:
        return err
    name = _core_name(manager, material)
    if name is None:
        return dict(ok=False, status=404, error='No core material %r.' % material)
    _set(row, material_ref=name)
    return _fitting_evaluate_row(manager, row)
