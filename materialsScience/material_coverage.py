"""
@cross-cutting
@module materialsScience.material_coverage

mat-9 (MATERIALS_UNIFICATION_PLAN): a material definition may be incomplete, but nothing may be silently missing.
Every vocabulary property of every material is one of:

  held            a MaterialPropertyValue with a basis (measured | cited | derived | knob | undetermined, maybe prior)
  not-applicable  declared deliberately absent: a value of kind 'not-applicable', or a whole MaterialSection with
                  status 'not-applicable' (e.g. process@casting for a thermoset), with the reason in its notes
  unaccounted     neither: a GAP. `gaps()` lists every one, by section.

Each kind of physics or check declares what it needs (PHYSICS_REQUIREMENTS -> MaterialPhysicsRequirement rows).
`evaluate()` grades a material against one of them:

  valid        every slot held by a measured / cited, non-prior value of the preferred property
  provisional  every slot held, but some only by a derived / knob / prior value or a stand-in alternative
               (flexural modulus used as E); each is listed with why
  invalid      some slot not held and not derivable: the missing properties are named
  excluded     the material declares a required property or section not-applicable: the physics must not use it

`assert_valid()` is what a program calls before trusting a material (ok / provisional with reasons, or a refusal).
`refresh_coverage()` (an AnalysisCall) writes one MaterialCoverage row per material and physics, plus a
'<material>@*' row with the whole-vocabulary gaps, so pages and programs can read validity without recomputing it.
"""
import datetime
import json

from materialsScience import material_view as mv
from materialsScience.material_vocabulary import SECTIONS, VOCAB

# slot = list of alternatives (property, direction); first = preferred. required sections: 'section' or 'section@condition'.
PHYSICS_REQUIREMENTS = {
    'mass-inertia': dict(display='Mass and inertia', consumers='beam / profile mass, rigid-body dynamics, motion runs',
                         slots=[[('density', '')]]),
    'linear-elastic': dict(display='Linear elasticity (isotropic)', consumers='fem_engine.solve_elasticity_2d, E*I',
                           slots=[[('youngsModulus', ''), ('flexuralModulus', '')], [('poissonsRatio', '')]]),
    'linear-elastic-orthotropic': dict(display='Linear elasticity (orthotropic, 1-2 plane)',
                                       consumers='fem_engine.solve_elasticity_2d(orthotropic=...)',
                                       # wood keys as alternatives, the same aliases _fem_elastic reads (1 = L, 2 = R)
                                       slots=[[('youngsModulus', '1'), ('youngsModulus', 'L')],
                                              [('youngsModulus', '2'), ('youngsModulus', 'R')],
                                              [('poissonsRatio', '12'), ('poissonsRatio', 'LR')],
                                              [('shearModulus', '12'), ('shearModulus', 'LR')]]),
    'strength-ductile': dict(display='Ductile strength check (von Mises)', consumers='motor_stress verdicts, beam checks',
                             slots=[[('yieldStrength', '')], [('tensileStrength', '')]]),
    'strength-brittle': dict(display='Brittle strength check (max principal)', consumers='motor_stress verdicts',
                             slots=[[('tensileStrength', ''), ('flexuralStrength', '')], [('compressiveStrength', '')]]),
    'fatigue': dict(display='Fatigue screening', consumers='fatigue checks',
                    slots=[[('enduranceLimitRatio', ''), ('fatigueClass', '')]]),
    'thermal-conduction': dict(display='Steady heat conduction', consumers='fem_engine.solve_steady_conduction',
                               slots=[[('thermalConductivity', '')]]),
    'thermal-transient': dict(display='Transient heat conduction', consumers='fem_plate_transient',
                              slots=[[('thermalConductivity', '')], [('density', '')], [('specificHeat', '')]]),
    'thermoelastic': dict(display='Thermal stress', consumers='thermo-mechanical coupling',
                          slots=[[('youngsModulus', ''), ('flexuralModulus', '')], [('poissonsRatio', '')],
                                 [('thermalExpansion', '')], [('thermalConductivity', '')]]),
    'service-temperature': dict(display='Service temperature limit', consumers='thermal derating checks',
                                slots=[[('maxServiceTemperature', ''), ('heatDeflection', ''), ('vicatSoftening', ''),
                                        ('glassTransition', ''), ('meltingPoint', ''), ('solidus', '')]]),
    'contact-friction': dict(display='Contact and friction', consumers='mech joints, slides, motion contacts',
                             slots=[[('frictionTable', ''), ('frictionCoefficient', '')]]),
    'magnetostatic': dict(display='Magnetostatics', consumers='fem effective permeability, motors',
                          slots=[[('relativePermeability', '')]], optional=['remanence', 'coercivity']),
    'electrostatic': dict(display='Electrostatics / dielectric', consumers='dielectric / insulation checks',
                          slots=[[('relativePermittivity', '')]], optional=['dissipationFactor']),
    'electrical-conduction': dict(display='Electrical conduction', consumers='current-carrying roles',
                                  slots=[[('electricalResistivity', ''), ('electricalConductivity', '')]],
                                  optional=['surfaceResistance']),
    # mat-3 (magnetics): what the magnetic designs and motor checks read
    'soft-magnetic-core': dict(display='Soft-magnetic flux path', consumers='magnetics flux-path roles, motor stator / core '
                                                                            'reluctance (mag-3 circuits)',
                               slots=[[('relativePermeability', '')], [('saturationFluxDensity', '')]],
                               optional=['coercivity', 'electricalConductivity']),
    'permanent-magnet': dict(display='Permanent magnet', consumers='motor rotor / torque-magnet roles, Maxwell pull (motor_stress)',
                             slots=[[('remanence', '')], [('coercivity', '')], [('relativePermeability', '')]],
                             optional=['curieTemperature', 'maxEnergyProduct']),
    'core-loss': dict(display='Core loss (Steinmetz + eddy)', consumers='AC magnetics: motor / inductor core loss',
                      slots=[[('steinmetzCoefficient', '')], [('steinmetzFrequencyExponent', '')], [('steinmetzFluxExponent', '')],
                             [('electricalConductivity', ''), ('electricalResistivity', '')]],
                      optional=['saturationFluxDensity']),
    'failure-criterion': dict(display='Failure criterion (brittle or ductile)', consumers='motor_stress verdicts (Rankine vs '
                                                                                         'von Mises)',
                              slots=[[('failureClass', '')]], optional=['weibullModulus', 'crackGrowthExponent']),
    'casting': dict(display='Casting / solidification', consumers='casting module, mold fill',
                    slots=[[('liquidus', ''), ('meltingPoint', '')], [('solidus', ''), ('meltingPoint', '')],
                           [('pourTemperature', '')], [('solidificationShrinkage', '')]], sections=['process@casting']),
    'fdm-printing': dict(display='FDM printing', consumers='printing_suite, waxprint',
                         slots=[[('nozzleTemperature', '')]], sections=['process@fdm-print'], optional=['bedTemperature', 'printSpeed']),
    'creep': dict(display='Sustained load (creep)', consumers='long-term deflection and rupture of loaded polymer parts '
                                                              '(shelves, brackets); pfp-3',
                  slots=[[('creepModulus', '')], [('creepRuptureStrength', '')]]),
    'extrusion-process': dict(display='Made by extrusion', consumers='extrusion profiles and beams',
                              slots=[], sections=['process@extrusion']),
    'rendering-pbr': dict(display='Physically based rendering', consumers='mech rendering, simSpace3D',
                          slots=[[('baseColorSrgb', '')], [('roughness', '')], [('metallic', '')]]),
    'fire-safety': dict(display='Fire classification', consumers='enclosure / building checks', slots=[[('flameClass', '')]]),
    'hazard-screen': dict(display='Feedstock hazard screen', consumers='material preference / Polari status',
                          slots=[[('worstFeedstockIarc', '')], [('polariStatus', '')]]),
    # mat-4: what the waxprint melt / bead model and the casting master gates read (no existing requirement covered them)
    'wax-auger-printing': dict(display='Wax pellet (auger) printing', consumers='waxprint auger_melt / bead model / melt gate '
                                                                               '(WaxFeedstockDefinition columns)',
                               slots=[[('meltingPoint', '')], [('density', '')], [('specificHeat', '')],
                                      [('latentHeatFusion', '')], [('thermalConductivity', '')], [('maxMeltTemperature', '')],
                                      [('meltViscosity', '')], [('meltViscosityTemperature', '')],
                                      [('meltViscosityActivation', '')]],
                               sections=['process@wax-print'], optional=['minMeltTemperature', 'pelletDiameter']),
    'lost-wax-master': dict(display='Sacrificial casting master', consumers='casting wax_feasibility / chain_analysis / '
                                                                           'pour_loading (MasterFeedstockDefinition columns)',
                            slots=[[('softeningPoint', '')], [('compressiveStrength', '')], [('removalTemperature', '')]],
                            sections=['process@lost-wax-cast'], optional=['removalRoute', 'density', 'meltingPoint']),
    'melt-processing-window': dict(display='No-volatiles melt window', consumers='thermal_windows.processing_window / '
                                                                                 'printable_verdict / machinable_verdict',
                                   slots=[[('smokePoint', '')]], optional=['meltingPoint']),
}

TRUSTED = ('measured', 'cited')


def requirement_rows():
    return [dict(name=k, display_name=v['display'], consumers=v['consumers'],
                 slots_json=json.dumps([[list(a) for a in slot] for slot in v['slots']]),
                 required_sections_json=json.dumps(v.get('sections', [])), optional_json=json.dumps(v.get('optional', [])),
                 description='%d slot(s)%s' % (len(v['slots']), (', needs ' + ', '.join(v['sections'])) if v.get('sections') else ''),
                 provenance_id='mat-9-coverage') for k, v in PHYSICS_REQUIREMENTS.items()]


def _requirements(manager):
    """Live rows (admin-editable) when present, else the code table."""
    rows = mv._rows(manager, 'MaterialPhysicsRequirement')
    if rows:
        out = {}
        for r in rows:
            out[mv._g(r, 'name')] = dict(slots=[[tuple(a[:2]) for a in slot] for slot in mv._loads(mv._g(r, 'slots_json'), [])],
                                         sections=mv._loads(mv._g(r, 'required_sections_json'), []),
                                         optional=mv._loads(mv._g(r, 'optional_json'), []))
        return out
    return PHYSICS_REQUIREMENTS


def _not_applicable(manager, name):
    """(set of 'property[:direction]' declared n/a, {section@condition: reason}, {section: reason})"""
    props, sections, whole = set(), {}, {}
    rows = {mv._g(s, 'name'): s for s in mv._rows(manager, 'MaterialSection') if mv._g(s, 'material_name') == name}
    for s in rows.values():
        if mv._g(s, 'status') == 'not-applicable':
            key = mv._g(s, 'section') + ('@' + mv._g(s, 'condition') if mv._g(s, 'condition') else '')
            sections[key] = mv._g(s, 'notes') or 'declared not applicable'
            if not mv._g(s, 'condition'):
                whole[mv._g(s, 'section')] = sections[key]
    for v in mv._rows(manager, 'MaterialPropertyValue'):
        if mv._g(v, 'material_name') == name and mv._g(v, 'kind') == 'not-applicable':
            props.add(mv._g(v, 'property') + (':' + mv._g(v, 'direction') if mv._g(v, 'direction') else ''))
    return props, sections, whole


def evaluate(manager, material, physics, condition=''):
    """Grade one material against one physics requirement."""
    reqs = _requirements(manager)
    if physics not in reqs:
        return dict(ok=False, error='Unknown physics %r (known: %s).' % (physics, ', '.join(sorted(reqs))))
    m = mv.resolve(manager, material)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % material)
    name = mv._g(m, 'name')
    req = reqs[physics]
    na_props, na_sections, na_whole = _not_applicable(manager, name)
    missing, provisional, excluded = [], [], []
    present_sections = {k for k in (mv._g(s, 'section') + ('@' + mv._g(s, 'condition') if mv._g(s, 'condition') else '')
                                    for s in mv._rows(manager, 'MaterialSection')
                                    if mv._g(s, 'material_name') == name and mv._g(s, 'status') not in ('planned', 'not-applicable'))}
    for sec in req.get('sections', []):
        if sec in na_sections or sec.split('@')[0] in na_whole:
            excluded.append(dict(what=sec, reason=na_sections.get(sec) or na_whole.get(sec.split('@')[0])))
        elif sec not in present_sections:
            missing.append(dict(property='', section=sec, message='%s has no %s section' % (name, sec)))
    # process slots live in the section of their process kind (condition = 'fdm-print' for 'process@fdm-print')
    proc_cond = next((s_.split('@', 1)[1] for s_ in req.get('sections', []) if s_.startswith('process@')), '')

    def _cond(prop):
        return proc_cond if VOCAB[prop][0] == 'process' and proc_cond else condition
    derived = None
    for slot in req['slots']:
        hit = None
        for i, (prop, direction) in enumerate(slot):
            sec = VOCAB[prop][0]
            if sec in na_whole:
                continue
            v = mv.value(manager, name, prop, direction=direction, condition=_cond(prop))
            if v is not None:
                hit = (i, prop, direction, v)
                break
            if prop == 'shearModulus' and direction:                 # isotropic: G = E / 2(1 + nu)
                e_, n_ = mv.value(manager, name, 'youngsModulus'), mv.value(manager, name, 'poissonsRatio')
                if e_ and n_ and not e_.get('direction') and 'value' in e_ and 'value' in n_:
                    hit = (i, prop, direction, dict(basis='derived', direction='', iso_g=True))
                    break
        if hit is None:
            na = [p for p, d in slot if (p + (':' + d if d else '')) in na_props or VOCAB[p][0] in na_whole]
            if na and len(na) == len(slot):
                excluded.append(dict(what=' / '.join(na), reason='declared not applicable'))
                continue
            if derived is None:
                d = mv.derive(manager, name)
                derived = d.get('derived', {}) if d.get('ok') else {}
            key = slot[0][0] + (':' + slot[0][1] if slot[0][1] else '')
            if key in derived:
                provisional.append(dict(property=key, why='derived: ' + derived[key]['source']))
                continue
            missing.append(dict(property=key, section=VOCAB[slot[0][0]][0],
                                message='%s holds no %s%s' % (name, ' or '.join(p + (':' + d if d else '') for p, d in slot),
                                                               ' (%s)' % condition if condition else '')))
            continue
        i, prop, direction, v = hit
        reasons = []
        if i > 0:
            reasons.append('stand-in: %s used for %s' % (prop, slot[0][0]))
        if direction and not v.get('direction'):
            reasons.append('isotropic: G = E / 2(1 + nu)' if v.get('iso_g') else 'isotropic value used for direction %s' % direction)
        if v.get('basis') not in TRUSTED:
            reasons.append('basis %s' % v.get('basis'))
        if v.get('is_prior'):
            reasons.append('prior (verify)')
        if v.get('condition') != _cond(prop) and _cond(prop):
            reasons.append('condition %r not held; default used' % _cond(prop))
        if reasons:
            provisional.append(dict(property=prop + (':' + direction if direction else ''), why='; '.join(reasons)))
    status = 'excluded' if excluded else 'invalid' if missing else 'provisional' if provisional else 'valid'
    return dict(ok=True, material=name, physics=physics, condition=condition, status=status, missing=missing,
                provisional=provisional, excluded=excluded, optional_held=[o for o in req.get('optional', [])
                                                                          if mv.value(manager, name, o, condition=_cond(o)) is not None])


def assert_valid(manager, material, physics, condition='', allow_provisional=True):
    """For programs: ok True (with any provisional reasons to echo) or ok False naming what makes it invalid."""
    e = evaluate(manager, material, physics, condition)
    if not e.get('ok'):
        return e
    if e['status'] == 'valid' or (e['status'] == 'provisional' and allow_provisional):
        return dict(ok=True, status=e['status'], provisional=e['provisional'])
    why = e['missing'] or e['excluded'] or e['provisional']
    return dict(ok=False, status=e['status'], error='%s is %s for %s: %s' % (
        e['material'], e['status'], physics, '; '.join(x.get('message') or x.get('reason') or x.get('why', '') for x in why)),
        missing=e['missing'], excluded=e['excluded'], provisional=e['provisional'])


def gaps(manager, material):
    """Whole-vocabulary accounting: per section, the keys held, declared not-applicable, and unaccounted."""
    m = mv.resolve(manager, material)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % material)
    name = mv._g(m, 'name')
    na_props, _, na_whole = _not_applicable(manager, name)
    held = {(mv._g(v, 'property')) for v in mv._rows(manager, 'MaterialPropertyValue')
            if mv._g(v, 'material_name') == name and mv._g(v, 'kind') != 'not-applicable'}
    na_bare = {p.split(':')[0] for p in na_props}
    out, counts = {}, dict(held=0, not_applicable=0, unaccounted_count=0)
    for key, (sec, *_rest) in VOCAB.items():
        if key in held:
            counts['held'] += 1
        elif key in na_bare or sec in na_whole:
            counts['not_applicable'] += 1
        else:
            counts['unaccounted_count'] += 1
            out.setdefault(sec, []).append(key)
    return dict(ok=True, material=name, unaccounted=out, **counts)


# ---------------------------------------------------------------------------------------------------------------

def _put(manager, cls_name, fields):
    table = manager.objectTables.setdefault(cls_name, {})
    row = next((r for r in table.values() if mv._g(r, 'name') == fields['name']), None)
    if row is None:
        if type(manager).__name__ == 'SimpleNamespace':
            table[fields['name']] = dict(fields)
            return
        from materialsScience.material_sections import MaterialCoverage
        MaterialCoverage(manager=manager, **fields)
        return
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        elif getattr(row, k, None) != v:
            setattr(row, k, v)


def refresh_coverage(manager, material='', **_):
    """AnalysisCall: grade every material (or one) against every physics requirement - in its default state and in
    every condition it holds for that physics (finish, temper, orientation ...) - and write MaterialCoverage rows.
    by_physics counts each material once, by its best condition."""
    names = [mv._g(m, 'name') for m in mv._rows(manager, 'MaterialsScienceMaterial')]
    if material:
        m = mv.resolve(manager, material)
        if m is None:
            return dict(ok=False, status=404, error='Unknown material %r.' % material)
        names = [mv._g(m, 'name')]
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    summary = {}
    for name in names:
        g = gaps(manager, name)
        _put(manager, 'MaterialCoverage', dict(
            name='%s@*' % name, material_name=name, physics='*', status='complete' if not g['unaccounted'] else 'partial',
            gaps_json=json.dumps(g['unaccounted'], sort_keys=True), held_count=g['held'], not_applicable_count=g['not_applicable'],
            unaccounted_count=g['unaccounted_count'], evaluated_at=now, provenance_id='mat-9-coverage'))
        reqs = _requirements(manager)
        held_conditions = {}
        for sec in mv._rows(manager, 'MaterialSection'):
            if mv._g(sec, 'material_name') == name and mv._g(sec, 'condition') and mv._g(sec, 'status') not in ('planned', 'not-applicable') \
                    and mv._g(sec, 'section') != 'process':
                held_conditions.setdefault(mv._g(sec, 'section'), set()).add(mv._g(sec, 'condition'))
        for physics, req in reqs.items():
            used = {VOCAB[p][0] for slot in req['slots'] for p, _d in slot}
            conditions = [''] + sorted({c for sec in used for c in held_conditions.get(sec, ())})
            for cond in conditions:
                e = evaluate(manager, name, physics, cond)
                _put(manager, 'MaterialCoverage', dict(
                    name='%s@%s' % (name, physics) + ('@%s' % cond if cond else ''), material_name=name, physics=physics,
                    condition=cond, status=e['status'], missing_json=json.dumps(e['missing']),
                    provisional_json=json.dumps(e['provisional']), excluded_json=json.dumps(e['excluded']), evaluated_at=now,
                    provenance_id='mat-9-coverage'))
            best = min((evaluate(manager, name, physics, c)['status'] for c in conditions),
                       key=['valid', 'provisional', 'excluded', 'invalid'].index)
            summary.setdefault(physics, {}).setdefault(best, 0)
            summary[physics][best] += 1
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='mat-9 material coverage')
    except Exception:
        pass
    return dict(ok=True, materials=len(names), by_physics=summary)
