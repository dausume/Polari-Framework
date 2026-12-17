"""
@module motors.custom.motor_families

Constraint-defined families of designed motors (Dustin 2026-12-17) and the cited SERVICE LIMITS of the coil-stack
materials that decide which family a design may belong to. Rows: MotorFamilyDefinition (SEED_MOTOR_FAMILIES).

  mfam-mpsrs    MPSRS, the Mostly Printed Switched Reluctance Motor Series: printed PLA formers and body, winding
                hot spot <= 50 C. The extreme-budget family; it stays.
  mfam-hot-100  no PLA anywhere; winding hot spot <= 100 C, the budget commercial motors work to. Formers of
                geopolymer, aluminium or fired ceramic; potting none or a compound whose datasheet service range
                covers 100 C.

A material has TWO limits, by role, because they are different questions:
  former   it holds the coil's shape and position: its limit is where it softens or starts to change (glass
           transition / heat deflection / dehydration), never the higher 'service range' of an encapsulant
  potting  it only fills between the turns: its limit is the maker's stated service range, or its glass transition
           where no service range is published
Availability (source licence rule: every family needs a primary option that can be MADE from materials
localizable anywhere; commercial products are optional extras, never the only route): AVAILABILITY names each
material open-make or commercial, and primary_route() refuses a family whose formers or pottings have no open-make
entry. The magnet wire's enamel is the open item: see WIRE_OPEN_NOTE.
A role with no cited limit is None = UNKNOWN: the design is refused for any family (unknown stays unknown). Limits
are hard (long-term limits are hard): a family limit above a material's limit refuses the design, never derates it.
"""
import json

PROV = 'motor-families-2026-12-17'
_KLJ = ('Kljajevic et al., Gels 8(6):333 (2022), doi:10.3390/gels8060333, CC BY 4.0 (sodium-activated metakaolin): '
        '"Up to 100 C, structural elasticity is preserved because only free water is lost"; dehydration at '
        '100-300 C shrinks and can crack it')
_PRALAT = 'Pralat et al., Polymers 14(10):2009 (2022), doi:10.3390/polym14102009, CC BY 4.0, Table 3'
_GEO_NOTE = ('limit is for a sodium-activated metakaolin geopolymer, the conductivity for a potassium one (PROXY); '
             'dry slowly before first heating (cracking depends on heating rate). NOT an electrical insulator when '
             'damp (1e4-1e5 ohm cm saturated: Celik et al., Polymers 18(14):1723, 2026): the wire enamel is the '
             'insulation, and the former must be dried and sealed')
_LEE = ('Lee Sanchez et al., Polymers 13(1):147 (2021), doi:10.3390/polym13010147, CC BY: bisphenol-F epoxy / amine '
        'hardener, Tg 86.7 C neat, 87.4 C alumina-filled (Sec. 3.6)')

#: material -> role limits C (None = not cited: unknown), conductive (electrically), sources, notes
SERVICE_LIMITS = {
    'air': dict(former=None, potting=1e9, source='no potting: nothing to limit', notes=''),
    'pla': dict(former=50.0, potting=None,
                source='campaign limit 50 C under the heat-deflection values cited in mech material_printing '
                       '(PLA 55-60 C, PLA+ 53-59 C)', notes=''),
    'epoxy': dict(former=53.0, potting=140.0,
                  source='MG Chemicals 832C TDS as cited in mech material_printing (epoxy-832c): Tg 53 C, service '
                         'temperature range -40 to 140 C',
                  notes='above 53 C it is rubbery (CTE 161 ppm/C): a potting, never a former'),
    'epoxy-832ht': dict(former=89.0, potting=225.0,
                        source='MG Chemicals 832HT TDS Ver. 6.2 (18 June 2026), '
                               'https://mgchemicals.com/downloads/tds/tds-832ht-2parts.pdf: Tg 89 C, service '
                               'temperature range -40 to 225 C, 0.7 % weight loss after 600 h at 155 C',
                        notes='at 100 C it is above Tg (CTE 152 ppm/C): a potting, never a former; commercial'),
    'alumina-epoxy-31': dict(former=87.0, potting=87.0, source=_LEE,
                             notes='the cited resin system has no published service range above its Tg; a '
                                   'higher-Tg resin with the same filler needs its own citation'),
    'alumina-epoxy-55': dict(former=87.0, potting=87.0, source=_LEE,
                             notes='Tg falls above 70 wt % filler (no number given): 87 C is not conservative there'),
    'aln-epoxy-52': dict(former=None, potting=None, source='', notes='no Tg or service range cited'),
    'silica-xerogel': dict(former=None, potting=None, source='', notes='no limit cited'),
    'geopolymer-mk-fireclay': dict(former=100.0, potting=None, source=_KLJ, notes=_GEO_NOTE),
    'geopolymer-mk-sand': dict(former=100.0, potting=None, source=_KLJ, notes=_GEO_NOTE),
    'al-6061': dict(former=150.0, potting=None, conductive=True,
                    source='Summers et al., Fire Science Reviews 4:3 (2015), doi:10.1186/s40038-015-0007-5, '
                           'CC BY 4.0: 6061-T651 yield falls linearly from ~320 MPa at room temperature to '
                           '~240 MPa at 150 C; lasting loss only from 250-300 C',
                    notes='electrically conductive: the former must be slit (no closed turn round the tooth) and '
                          'lined; the liner\'s thermal resistance and the loss induced in the former are NOT '
                          'modelled'),
    'alumina': dict(former=700.0, potting=None,
                    source='Wikipedia "Aluminium oxide" (CC BY-SA): refractory, melting point 2072 C; no service '
                           'limit is cited, 700 C is entered as a floor far above any winding',
                    notes='fired at ~1500-1600 C before winding; brittle'),
    'aln': dict(former=700.0, potting=None,
                source='Wikipedia "Aluminium nitride" (CC BY-SA): surface oxidation in air above 700 C',
                notes='hard to make locally'),
}
WIRE_CLASS_SOURCE = ('MWS Wire "Magnet Wire Insulation Guide" (2025): 105 C plain enamel / Formvar, 155 C '
                     'polyurethane, 180 C polyester-imide, 200 C polyester + amide-imide, 240 C polyimide; '
                     'Wikipedia "Magnet wire" (CC BY-SA): the class is the temperature of a 20 000 h life')


#: how each coil-stack material can be had. open-make = makeable from widely available raw materials (route named)
AVAILABILITY = {
    'air': ('open-make', 'no potting'),
    'pla': ('open-make', 'printed; PLA from plant starch (bought filament today)'),
    'geopolymer-mk-fireclay': ('open-make', 'calcined kaolin clay + alkali silicate + fired-clay grog'),
    'geopolymer-mk-sand': ('open-make', 'calcined kaolin clay + alkali silicate + sand'),
    'al-6061': ('open-make', 'aluminium is abundant; cast or machined (alloying to 6061 is a bought-alloy step today)'),
    'alumina': ('open-make', 'fired alumina ceramic, ~1500-1600 C kiln'),
    'aln': ('open-make', 'carbothermal powder + ~1800 C nitrogen sintering: hard'),
    'epoxy': ('commercial', 'MG Chemicals 832C: bought product, petrochemical resin'),
    'epoxy-832ht': ('commercial', 'MG Chemicals 832HT: bought product, petrochemical resin'),
    'alumina-epoxy-31': ('commercial', 'bought epoxy + alumina powder'),
    'alumina-epoxy-55': ('commercial', 'bought epoxy + alumina powder'),
}
WIRE_OPEN_NOTE = ('OPEN ITEM: no locally makeable wire enamel is cited yet. Thermal class 105 ("plain enamel") is the '
                  'oldest and simplest class and covers a 100 C winding; classes 155 and up are synthetic polymers '
                  '(polyurethane, polyester-imide), commercial only. A cited open route to a class-105 enamel, or '
                  'an inorganic wrap, is owed before the hot series is locally makeable end to end.')


def primary_route(fam):
    """does the family have an open-make former AND an open-make potting option? -> dict(ok, formers, pottings)"""
    cons = fam.get('constraints') or json.loads(fam.get('constraints_json') or '{}')
    open_ = {k: [m for m in cons.get(k, []) if AVAILABILITY.get(m, ('unknown',))[0] == 'open-make']
             for k in ('formers', 'pottings')}
    return dict(ok=all(open_.values()), **open_)


def _f(name, title, t_max, constraints, basis, description, notes=''):
    return dict(name=name, display_name=title, t_winding_max_c=float(t_max), constraints_json=json.dumps(constraints),
                basis=basis, description=description, is_prior=True, provenance_id=PROV, notes=notes)


SEED_MOTOR_FAMILIES = [
    _f('mfam-mpsrs', 'MPSRS - Mostly Printed Switched Reluctance Motor Series', 50.0,
       dict(forbidden_materials=[], formers=['pla'], pottings=['air', 'epoxy', 'alumina-epoxy-31'],
            wire_class_c_min=105, body='printed PLA hub, formers and case'),
       'printed PLA formers and body hold shape to about 50 C',
       'The extreme-budget family (Dustin 2026-12-17): nearly every non-magnetic part is printed. Low torque for '
       'its size because the winding may only reach 50 C; kept as its own series, not replaced by hotter families.'),
    _f('mfam-hot-100', 'Hot series: no PLA, 100 C winding', 100.0,
       dict(forbidden_materials=['pla'],
            formers=['geopolymer-mk-fireclay', 'geopolymer-mk-sand', 'al-6061', 'alumina', 'aln'],
            pottings=['air', 'epoxy', 'epoxy-832ht'], wire_class_c_min=105,
            primary_route='geopolymer or aluminium former, unpotted (air); the epoxies are optional commercial extras',
            body='hub and case of aluminium or the former material, never PLA', body_density_kg_m3=2700.0,
            body_density_source='Wikipedia "6061 aluminium alloy" (CC BY-SA): 2.70 g/cm3'),
       'the winding budget commercial motors work to; set here by the formers (geopolymer 100 C)',
       'Aims at commercial-motor winding temperatures (Dustin 2026-12-17). Every coil-stack material needs a cited '
       'limit at or above 100 C. Magnet wire of thermal class 105 or higher (%s). %s' % (WIRE_CLASS_SOURCE,
                                                                                           WIRE_OPEN_NOTE),
       notes='the hub / case mass uses aluminium density; their own heat paths are not modelled'),
]


def family(name, manager=None):
    """the family record (row fields + parsed constraints) or None for no / an unknown name"""
    if not name:
        return None
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MotorFamilyDefinition') or {}).values())
    recs = [{k: getattr(r, k, None) for k in ('name', 'display_name', 't_winding_max_c', 'constraints_json',
                                              'basis')} for r in rows] or SEED_MOTOR_FAMILIES
    rec = next((r for r in recs if r['name'] == name), None)
    if rec is None:
        return None
    return dict(rec, constraints=json.loads(rec.get('constraints_json') or '{}'))


def limit_of(material, role):
    ent = SERVICE_LIMITS.get(material)
    return None if ent is None else ent.get(role)


def check(family_name, stack, t_winding_max_c, manager=None, structural_potting=False):
    """gate a coil stack {former, potting} against a family (or, with no family, against the bare winding limit
    for the pilot's PLA rule). -> dict(family, gates=[{gate, ok, why}], notes=[limit notes for the result])"""
    fam = family(family_name, manager)
    if family_name and fam is None:
        return dict(family=family_name, notes=[], gates=[dict(gate='family', ok=False,
                                                              why='unknown motor family %r' % family_name)])
    t_lim = float(fam['t_winding_max_c']) if fam else float(t_winding_max_c)
    cons = (fam or {}).get('constraints', {})
    gates, notes = [], []
    for role, key in (('former', 'formers'), ('potting', 'pottings')):
        mat = stack.get(role)
        if fam is None and role == 'potting':
            continue                               # the pilot (no family) never gated its pottings: unchanged
        # spool-embedded insulation: the fill between turns is the spool itself, judged as a structure
        embedded = structural_potting and role == 'potting'
        lim = limit_of(mat, 'former' if embedded else role)
        ent = SERVICE_LIMITS.get(mat) or {}
        if mat in cons.get('forbidden_materials', ()):
            gates.append(dict(gate='family ' + role, ok=False, why='%s is not allowed in %s' % (mat, fam['name'])))
        elif lim is None:
            gates.append(dict(gate='family ' + role, ok=False,
                              why='%s has no cited service limit as a %s: unknown' % (mat, role)))
        elif lim < t_lim:
            gates.append(dict(gate='family ' + role, ok=False,
                              why='%s is limited to %g C as a %s, below the %g C winding limit (%s)' % (
                                  mat, lim, role, t_lim, ent.get('source', ''))))
        elif fam and cons.get(key) and mat not in cons[key] and not embedded:
            gates.append(dict(gate='family ' + role, ok=False,
                              why='%s is not in the %s list of %s' % (mat, role, fam['name'])))
        else:
            gates.append(dict(gate='family ' + role, ok=True,
                              why='%s: %s limit %s C >= %g C' % (mat, role, 'none' if lim >= 1e8 else '%g' % lim,
                                                                 t_lim)))
            if ent.get('conductive') and role == 'former':
                notes.append('conductive former (%s): liner resistance and induced former loss not modelled - '
                             'the rating is an UPPER bound' % mat)
    return dict(family=fam['name'] if fam else None, gates=gates, notes=notes)
