"""
@module motors.custom.winding_insulation

How the turns of a winding are kept apart (Dustin 2026-12-17). Two PHYSICALLY DIFFERENT routes, modelled in
different places:

  wire-coat       the wire carries a flexible enamel (a wire-enamel material row, mech.custom.material_enamels).
                  The model takes ONLY the enamel's add-on to the wire diameter: a thicker coat means fewer turns
                  in the same window (winding_process.fit). Its thermal class must cover the winding limit.
  spool-embedded  BARE wire laid into a spool whose own structure and potting keep the turns apart: geopolymer,
                  epoxy or sodium silicate baked in as the insulation. Nothing is added to the wire; the spool sets
                  the turn spacing (bare wire + a separation wall) and its matrix material is both the former and
                  the fill between turns. The matrix's limit AS A STRUCTURE (its former-role limit in
                  motor_families) must cover the winding limit.

A design names one entry of INSULATIONS as its 'insulation' choice. With none, the winding is the earlier nominal
bought magnet wire (build motor_winding.ENAMEL_BUILD_MM, class not stated): unchanged results.

Film builds (added to the bare diameter, mm): MWS Wire copper magnet wire data ("derived from NEMA MW1000-2020"),
nominal overall diameters AWG 22 bare .0253 / single .0266 / heavy .0276 in, AWG 24 bare .0201 / single .0213 /
heavy .0223 in. The home-made oleoresinous coat uses the 1910 handbook's upper figure, 2 mils. The spool-embedded
separation is a KNOB (0.2 mm, the printed-groove layer already used here), NOT a cited or tested value.
"""
IN = 25.4
SRC_BUILD = ('MWS Wire, copper magnet wire data (https://mwswire.com/wp-content/uploads/2024/01/'
             'MWS-copper-magnet-wire-data.pdf): nominal overall diameters, derived from NEMA MW1000-2020')
BUILD_MM = {'single': {22: round((0.0266 - 0.0253) * IN, 4), 24: round((0.0213 - 0.0201) * IN, 4)},
            'heavy': {22: round((0.0276 - 0.0253) * IN, 4), 24: round((0.0223 - 0.0201) * IN, 4)}}
SEPARATION_KNOB_MM = 0.2


def _coat(material, cls_c, build, availability, note=''):
    return dict(route='wire-coat', material_ref=material, thermal_class_c=float(cls_c), build=build,
                availability=availability, note=note)


def _embed(matrix, availability, note=''):
    return dict(route='spool-embedded', matrix=matrix, separation_mm=SEPARATION_KNOB_MM, availability=availability,
                note=note)


INSULATIONS = {
    'oleoresinous-105': _coat('wire-enamel-oleoresinous', 105, 0.0508, 'open-make',
                              'home-made baked oil + resin coat, 2 mils on the diameter (Lobben 1910 p. 466: 1-2 '
                              'mils); UNTESTED: breakdown voltage and life unknown'),
    'polyvinyl-formal-105-heavy': _coat('wire-enamel-polyvinyl-formal', 105, 'heavy', 'commercial'),
    'polyurethane-155-single': _coat('wire-enamel-polyurethane-155', 155, 'single', 'commercial'),
    'polyurethane-155-heavy': _coat('wire-enamel-polyurethane-155', 155, 'heavy', 'commercial'),
    'polyester-imide-180-heavy': _coat('wire-enamel-polyester-imide-180', 180, 'heavy', 'commercial'),
    'polyimide-240-heavy': _coat('wire-enamel-polyimide-240', 240, 'heavy', 'commercial'),
    'embedded-geopolymer-mk-fireclay': _embed('geopolymer-mk-fireclay', 'open-make',
                                              'dried and sealed: damp geopolymer conducts'),
    'embedded-geopolymer-mk-sand': _embed('geopolymer-mk-sand', 'open-make',
                                          'dried and sealed: damp geopolymer conducts'),
    'embedded-epoxy-832ht': _embed('epoxy-832ht', 'commercial',
                                   'a potting compound cast as the spool: above its Tg (89 C) at 100 C'),
    'embedded-sodium-silicate': _embed('sodium-silicate', 'open-make',
                                       'US 2,384,542 (1945) bakes a silicate film on copper; no conductivity or '
                                       'limit is cited here: unknown'),
}


def resolve(name, awg):
    """-> dict(ok, route, od_add_mm, od_basis, potting?, former?, thermal_class_c?, notes) for a design's choice.
    name None = the nominal bought magnet wire (no change). ok False carries 'why' (unknown name / no build)."""
    if not name:
        return dict(ok=True, route='nominal', od_add_mm=None, od_basis=None, notes=[])
    ent = INSULATIONS.get(name)
    if ent is None:
        return dict(ok=False, why='unknown winding insulation %r' % name)
    if ent['route'] == 'wire-coat':
        b = ent['build']
        add = b if isinstance(b, float) else BUILD_MM[b].get(int(awg))
        if add is None:
            return dict(ok=False, why='no %s film build tabulated for AWG %s' % (b, awg))
        return dict(ok=True, route='wire-coat', name=name, od_add_mm=add, thermal_class_c=ent['thermal_class_c'],
                    material_ref=ent['material_ref'], availability=ent['availability'],
                    od_basis='%s coat, +%.4f mm on the diameter (%s)' % (
                        name, add, 'Lobben 1910' if isinstance(b, float) else SRC_BUILD),
                    notes=[ent['note']] if ent['note'] else [])
    return dict(ok=True, route='spool-embedded', name=name, od_add_mm=ent['separation_mm'], matrix=ent['matrix'],
                potting=ent['matrix'], former=ent['matrix'], availability=ent['availability'],
                od_basis='BARE wire embedded in a %s spool, turn separation %.2f mm (KNOB: not cited or tested)' % (
                    ent['matrix'], ent['separation_mm']),
                notes=['spool-embedded insulation: the %.2f mm turn separation is an adjustable value, not a cited '
                       'or tested one' % ent['separation_mm']] + ([ent['note']] if ent['note'] else []))
