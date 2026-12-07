"""
@module mech.custom.fastener_classes

cft-2 (CONTACT_AND_FASTENING_PLAN §3, decision K-4): the screw-strength numbers the fastening check may use, and
nothing else. Two small tables, every entry with its standard and table as its source:

  PROPERTY_CLASSES   property class -> the stress limit the screw-tension check compares against
                     steel        ISO 898-1   nominal stress under proof load S_p,nom
                     stainless    ISO 3506-1  0.2 % proof stress R_p0.2 min (ISO 3506-1 gives no S_p; R_p0.2 is
                                              the yield-type limit it does give, used in the same place)
  PRODUCT_CLASSES    product standard -> the property classes that standard allows, by material group. This is
                     what K-4 needs: with an unknown class the check uses the LOWEST class the product standard
                     allows for the screw's possible materials.

Classes NOT in PROPERTY_CLASSES (deliberately): 4.6, 4.8, 5.6, 5.8, 6.8, 9.8 (not needed by the seeded product
standards), A2-80 / A4-80, A4-50, A3-70, A5-70, every non-ferrous class (CU2, CU3 ...), and the "0"-prefixed
reduced-loadability classes (08.8 ...), which by ISO 898-1 carry no guaranteed proof load. A class missing here
is a named gap on the result, never a guess.

Product standards NOT in PRODUCT_CLASSES: ISO 7380-1, ISO 10642, ISO 4026 and every nut / washer standard. Their
class lists were not established here with a citation, so an unknown-class screw of those standards gets
`not-evaluated` for screw tension, naming the missing list.

Scope: the stainless entries are applied only up to d = 12 mm (the largest seeded screw). That is a limit of this
table, not of ISO 3506-1: the standard's size limits per class are not encoded here, so a larger screw is refused
by name rather than assumed.

Pure data + two lookups, no rows, no manager.

@consumers mech.custom.joint_fastening, mech.mech_joint_fastening_selftest
"""

_ISO898 = ('ISO 898-1:2013, Table 3 (mechanical and physical properties of bolts, screws and studs), '
           'nominal stress under proof load S_p,nom')
_ISO3506 = ('ISO 3506-1:2009, Table 3 (mechanical properties of bolts, screws and studs, austenitic grades), '
            '0.2 % proof stress R_p0.2 min')

#: class -> list of size bands {d_min_mm (exclusive), d_max_mm (inclusive), limit_pa, quantity, source}.
#: A size outside every band is a named gap.
PROPERTY_CLASSES = {
    '8.8': dict(material_group='steel', standard='ISO 898-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=16.0, limit_pa=580e6, quantity='S_p,nom', source=_ISO898 + ', d <= 16 mm'),
        dict(d_min_mm=16.0, d_max_mm=39.0, limit_pa=600e6, quantity='S_p,nom', source=_ISO898 + ', d > 16 mm')]),
    '10.9': dict(material_group='steel', standard='ISO 898-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=39.0, limit_pa=830e6, quantity='S_p,nom', source=_ISO898)]),
    '12.9': dict(material_group='steel', standard='ISO 898-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=39.0, limit_pa=970e6, quantity='S_p,nom', source=_ISO898)]),
    'A2-70': dict(material_group='stainless', standard='ISO 3506-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=12.0, limit_pa=450e6, quantity='R_p0.2 min', source=_ISO3506)]),
    'A4-70': dict(material_group='stainless', standard='ISO 3506-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=12.0, limit_pa=450e6, quantity='R_p0.2 min', source=_ISO3506)]),
    'A2-50': dict(material_group='stainless', standard='ISO 3506-1', bands=[
        dict(d_min_mm=0.0, d_max_mm=12.0, limit_pa=210e6, quantity='R_p0.2 min', source=_ISO3506)]),
}

#: product standard (MechPartFamily.standard) -> {material group: allowed classes}, with its source.
PRODUCT_CLASSES = {
    'ISO 4762': dict(
        classes={'steel': ('8.8', '10.9', '12.9'),
                 'stainless': ('A2-70', 'A3-70', 'A4-70', 'A5-70'),
                 'non-ferrous': ('CU2', 'CU3')},
        source='ISO 4762:2004, Table 2 (specifications and reference International Standards): steel 8.8, 10.9, '
               '12.9 (ISO 898-1); stainless A2-70, A3-70, A4-70, A5-70 (ISO 3506-1); non-ferrous CU2, CU3 '
               '(ISO 8839)'),
}

#: MechMaterialOption name -> (material group, the grade prefixes it can be). A body material the table does not
#: map is a named gap (the class it could be is unknown).
OPTION_GROUPS = {
    'steel_carbon': ('steel', None),
    'stainless_a2_a4': ('stainless', ('A2-', 'A4-')),
}


def class_limit(strength_class, d_mm):
    """{ok, class, limit_pa, quantity, standard, source} for one class at one size, or {ok False, why}."""
    entry = PROPERTY_CLASSES.get(strength_class)
    if entry is None:
        return dict(ok=False, strength_class=strength_class,
                    why='property class %r is not in PROPERTY_CLASSES (no cited limit held)' % strength_class)
    for band in entry['bands']:
        if band['d_min_mm'] < d_mm <= band['d_max_mm']:
            return dict(ok=True, strength_class=strength_class, limit_pa=band['limit_pa'],
                        quantity=band['quantity'], standard=entry['standard'], source=band['source'],
                        material_group=entry['material_group'])
    return dict(ok=False, strength_class=strength_class,
                why='property class %s has no band for d = %g mm in PROPERTY_CLASSES' % (strength_class, d_mm))


def lowest_class(product_standard, material_options, d_mm):
    """K-4: the lowest-limit class the product standard allows for the screw's possible materials.

    material_options  the MechMaterialOption names the screw may be made of ([] = unknown: every material group
                      the standard allows). Coatings are the caller's to drop.
    -> {ok True, class, limit_pa, ..., candidates, why} or {ok False, missing [names], why}.
    """
    std = PRODUCT_CLASSES.get(product_standard)
    if std is None:
        return dict(ok=False, missing=['allowed property classes of %s' % (product_standard or 'an unnamed standard')],
                    why='the property classes %s allows are not in PRODUCT_CLASSES (not established with a '
                        'citation), so the lowest class cannot be stated' % (product_standard or 'this screw'))
    allowed = std['classes']
    candidates, unmapped = [], []
    if not material_options:
        for group in allowed.values():
            candidates.extend(group)
        basis = 'screw material unknown: every class %s allows' % product_standard
    else:
        for opt in material_options:
            g = OPTION_GROUPS.get(opt)
            if g is None:
                unmapped.append(opt)
                continue
            group, prefixes = g
            for c in allowed.get(group, ()):
                if prefixes is None or c.startswith(prefixes):
                    candidates.append(c)
        basis = 'classes %s allows for the screw materials %s' % (product_standard, ', '.join(material_options))
    if unmapped:
        return dict(ok=False, missing=['property-class group of material %s' % o for o in unmapped],
                    why='material %s maps to no property-class group in OPTION_GROUPS' % ', '.join(unmapped))
    candidates = list(dict.fromkeys(candidates))
    limits = [class_limit(c, d_mm) for c in candidates]
    gaps = [l['strength_class'] for l in limits if not l['ok']]
    if gaps:
        return dict(ok=False, missing=['proof stress of class %s' % c for c in gaps], candidates=candidates,
                    why='%s; the lowest cannot be stated because %s hold no cited limit here' % (
                        basis, ', '.join(gaps)))
    low = min(limits, key=lambda l: l['limit_pa'])
    return dict(low, candidates=candidates, product_standard=product_standard, product_source=std['source'],
                why='%s: %s; lowest is %s (%s %.0f MPa)' % (
                    basis, ', '.join(candidates), low['strength_class'], low['quantity'], low['limit_pa'] / 1e6))
