"""
@module mech.custom.solenoid_assembly

mpe-9 (Dustin 2026-12-06: "go ahead", register the generated solenoid in mech-parametric-assembly): the
`solenoid-actuator` GENERATORS entry (custom/parametric_assembly). From a design name of
materialsScience.solenoid_geometry it writes one MechAssembly with a MechPartInstance per solid generated part and the
MechJoint rows that hold them:

  every solid part      part_from_source('solenoid:<design>/<part>') -> MechPartVariant + MechFeature rows
                        (families/revolved_parts: the same MathShape rows the FreeCAD export builds)
  placement             the part's own rect: origin (0, 0, z0) mm in the study frame (axis +Z), no rotation
  fixed joints          housing (ground) <- top-plate, bottom-plate; top-plate <- pole, spool-tube;
                        spool-tube <- both flanges, winding
  slider joint          plunger shaft in the bottom-plate bore, travel +Z 0..stroke (limits_json), the return spring
                        in the notes (preload, rate)

A joint is valid only if the generated geometry makes the contact it names (coplanar faces with overlapping radial
bands, or a shaft inside a bore with the stated clearance); otherwise it is kept with valid=False and the measured
reason, never forced. The physics (fields, transient, heating) is the study (solenoid_actuator_case); this is the
mechanical / catalogue / CAD view of the same generated parts, keyed by the same part refs.
"""
import json

from mech.custom.parametric_assembly import ParametricAssembly, revision

GENERATOR = 'solenoid-actuator'
VERSION = 'mpe-9-solenoid-actuator-1'
PROV = 'mpe-9'
#: (child, child feature, parent, parent feature, contact kind) - contact checked against the rects
FIXED = [
    ('top-plate', 'top', 'housing', 'top', 'coplanar'),
    ('bottom-plate', 'bottom', 'housing', 'bottom', 'coplanar'),
    ('pole', 'top', 'top-plate', 'bottom', 'face-to-face'),
    ('spool-tube', 'top', 'top-plate', 'bottom', 'face-to-face'),
    ('spool-flange-lower', 'bottom', 'spool-tube', 'bottom', 'coplanar'),
    ('spool-flange-upper', 'top', 'spool-tube', 'top', 'coplanar'),
    ('winding', 'axis', 'spool-tube', 'outer', 'on-tube'),
]
TOL_M = 1e-9


def _contact(kind, a, b):
    """-> (ok, measured reason) for the rects a (child) and b (parent), metres."""
    def band(x, y):
        return min(x['r1'], y['r1']) - max(x['r0'], y['r0'])
    if kind == 'coplanar':
        dz = min(abs(a['z0'] - b['z0']), abs(a['z1'] - b['z1']))
        return dz < TOL_M and band(a, b) > -TOL_M, 'end faces %.3g m apart' % dz
    if kind == 'face-to-face':
        dz = min(abs(a['z1'] - b['z0']), abs(a['z0'] - b['z1']))
        return dz < TOL_M and band(a, b) > TOL_M, 'faces %.3g m apart, radial overlap %.3g m' % (dz, band(a, b))
    if kind == 'on-tube':
        dr = abs(a['r0'] - b['r1'])
        return dr < TOL_M, 'winding bore %.6g m vs tube outer %.6g m' % (a['r0'], b['r1'])
    raise ValueError(kind)


def solenoid_actuator(manager, design='latch-12v-6mm-r2', winding_model='pack', core_material='', **_):
    """mech-parametric-assembly generator 'solenoid-actuator' (see module doc)."""
    from materialsScience import solenoid_geometry as sg
    from mech.custom.part_source import part_from_source
    if design not in sg.DESIGNS:
        return dict(ok=False, error='unknown solenoid design %r' % design,
                    suggestion=dict(knob='design', evidence=sorted(sg.DESIGNS)))
    gen = sg.generate(design, winding_model=winding_model)
    if not gen.get('ok'):
        return dict(ok=False, error=gen.get('error'), suggestion=dict(knob='design / winding_model'))
    params = dict(design=design, winding_model=winding_model, core_material=core_material)
    rev = revision(params)
    name = 'solenoid-actuator-%s@%s' % (design, rev[:12])
    pa = ParametricAssembly(name, gen['params']['title'])
    solids = {p['id']: p for p in gen['parts'] if p.get('rect')}
    variants, feats = {}, {}
    for pid, p in solids.items():
        mat = core_material if p['magnetic'] else ''
        out = part_from_source(manager, source='solenoid:%s/%s' % (design, pid), material=mat,
                               recipe=json.dumps(dict(winding_model=winding_model)) if winding_model != 'pack' else '')
        if not out.get('ok'):
            return dict(ok=False, error='part %s: %s' % (pid, out.get('error')), detail=out)
        variants[pid] = out['variant']
        feats[pid] = {f.split(':')[-1]: f for f in out['features']}
        pa.part(pid, '', {}, '', placement=(0.0, 0.0, p['rect']['z0'] * 1e3), existing=out['variant'])
    invalid = []
    for child, fc, parent, fp, kind in FIXED:
        if child not in solids or parent not in solids:
            continue
        ok, why = _contact(kind, solids[child]['rect'], solids[parent]['rect'])
        pa.fasten('%s-on-%s' % (child, parent), 'fixed', child, feats[child].get(fc, ''), parent,
                  feats[parent].get(fp, ''), valid=ok, invalid_reason='' if ok else why,
                  notes='%s contact (%s), checked against the generated rects: %s' % (kind, fc + '/' + fp, why))
        if not ok:
            invalid.append(dict(joint=child + '-on-' + parent, why=why))
    pl, bp = solids['plunger']['rect'], solids['bottom-plate']['rect']
    clearance = bp['r0'] - pl['r1']
    stroke_mm = gen['params']['stroke_m'] * 1e3
    ok = clearance > 0
    pa.fasten('plunger-slide', 'slider', 'plunger', feats['plunger']['axis'], 'bottom-plate',
              feats['bottom-plate']['axis'], origin=(0.0, 0.0, pl['z0'] * 1e3), valid=ok,
              invalid_reason='' if ok else 'plunger radius %.6g m >= bore %.6g m' % (pl['r1'], bp['r0']),
              limits=dict(axis=[0, 0, 1], travel_mm=[0.0, stroke_mm], q_meaning='q = plunger travel from rest, mm '
                                                                                 '(study motion: z = z_rest + q/1000)'),
              notes='plunger in the bottom-plate bore, radial clearance %.3g mm; return spring preload %g N, rate '
                    '%g N/m (design %s); end gap at full stroke %.3g mm'
                    % (clearance * 1e3, gen['params']['preload_N'], gen['params']['spring_N_m'], design,
                       gen['params']['end_gap_m'] * 1e3))
    if not ok:
        invalid.append(dict(joint='plunger-slide', why='no bore clearance'))
    note = ('Generated by materialsScience.solenoid_geometry (%s, winding %s); parts from part_source '
            '\'solenoid:\' (families/revolved_parts). Study frame: axis +Z, metres in the study, mm here.'
            % (design, winding_model))
    written = pa.write_rows(manager, name, kind='generic', ground='housing', parameters=params, generator=GENERATOR,
                            generator_version=VERSION, notes=note, provenance_id=PROV)
    rows = written['rows']
    from mech.custom.library_rows import _all, _g
    vrows = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    mass, undetermined = 0.0, []
    for i in rows['MechPartInstance']:
        m = float(_g(vrows[i['variant_ref']], 'mass_g') or -1)
        if m >= 0:
            mass += m
        else:
            undetermined.append(i['name'])
    return dict(ok=True, assembly=name, created=written['created'], generator=GENERATOR, version=VERSION,
                revision=rev, parameters=params, variants=variants,
                counts=dict(instances=len(rows['MechPartInstance']), joints=len(rows['MechJoint']),
                            invalid_joints=len(invalid)),
                invalid=invalid, mass_g=round(mass, 3),
                mass_basis='sum of variant mass_g; %d instance(s) with undetermined mass excluded' % len(undetermined),
                mass_undetermined=undetermined, ground=rows['MechAssembly'][0]['ground_instance'],
                study_part_refs={pid: p['partRef'] for pid, p in solids.items()}, notes=note)
