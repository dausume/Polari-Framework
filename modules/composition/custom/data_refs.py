"""
@module composition.custom.data_refs

Cross-module DATA references (PART_ARCHETYPES_PLAN §3.2 — the bizops
rule). Composition imports no domain module; material and equation
references resolve by manager lookup at runtime, and when the module
owning a table is not booted the resolver REFUSES honestly, naming
the module, in the lazy-boot style — never a silent empty.

@consumers composition.custom.part_roles, composition.node_basis,
composition.composition_seed
"""

import json

#: Where property-bearing material rows live today. Extendable as
#: data — a new property-bearing class is one entry, not an import.
MATERIAL_PROPERTY_CLASSES = ('MagneticMaterialOption', 'MechMaterialOption')


def rows(manager, class_name):
    return list(getattr(manager, 'objectTables', {}).get(
        class_name, {}).values())


def named(manager, class_name, name):
    for row in rows(manager, class_name):
        if getattr(row, 'name', None) == name:
            return row
    return None


def table_available(manager, class_name):
    """Is the class booted at all? Distinguishes 'no such row' from
    'the module that owns this table is not running'."""
    tables = getattr(manager, 'objectTables', {}) or {}
    if class_name in tables:
        return True
    typing = getattr(manager, 'objectTypingDict', None)
    return bool(typing) and class_name in typing


def resolve_named(manager, class_name, name):
    """(row, refusal) — exactly one is non-None. The refusal names
    what would fix it, per the I-do-not-know discipline."""
    if not table_available(manager, class_name):
        return None, {
            'refusal': f'{class_name} table is not booted — the '
                       f'module that owns it is gated off or not '
                       f'yet admitted',
            'kind': 'module-not-booted', 'class': class_name}
    row = named(manager, class_name, name)
    if row is None:
        return None, {
            'refusal': f'no {class_name} named "{name}"',
            'kind': 'no-such-row', 'class': class_name, 'name': name}
    return row, None


def material_prop(manager, material_ref, key, condition=''):
    """(value, provenance) for one property of a material row,
    searched across MATERIAL_PROPERTY_CLASSES. Missing anywhere =
    (None, '') — callers treat that as UNASSESSED, never a pass.

    CONDITION IS A KEY (arch-6, practice map §1.2: C11000-H02 vs
    O60 are different property rows under one material). An entry
    may carry 'conditions': {condition: {value, provenance, ...}};
    for such an entry an UNSTATED condition returns (None, '') —
    a condition-dependent property with the condition unknown is
    unknown, not the entry's headline value."""
    for class_name in MATERIAL_PROPERTY_CLASSES:
        opt = named(manager, class_name, material_ref)
        if opt is None:
            continue
        try:
            props = json.loads(
                getattr(opt, 'properties_json', '') or '{}')
        except (TypeError, ValueError):
            return None, ''
        entry = props.get(key)
        if not isinstance(entry, dict):
            return None, ''
        conditions = entry.get('conditions')
        if isinstance(conditions, dict):
            sub = conditions.get(condition)
            if not isinstance(sub, dict):
                return None, ''
            return sub.get('value'), sub.get('provenance', '')
        if condition:                         # mat-2: the core model may hold this condition (printed-Z, T6, conditioned...)
            core = _core_prop(manager, material_ref, key, condition)
            if core[0] is not None and core[1] and _core_condition_hit(manager, material_ref, key, condition):
                return core
        return entry.get('value'), entry.get('provenance', '')
    return _core_prop(manager, material_ref, key, condition)


def _core_condition_hit(manager, material_ref, key, condition):
    try:
        from materialsScience.material_view import value as core_value
        hit = core_value(manager, material_ref, key, condition=condition)
    except (ImportError, KeyError):
        return False
    return bool(hit) and hit.get('condition') == condition


def _core_prop(manager, material_ref, key, condition=''):
    """mat-2 fallback: the ONE material model (materialsScience core +
    sections). Any core material - wood/PP, glass/PU, bio-steel, waxes,
    a module's contributed rows - answers in the unit the caller's key
    spells (youngs_modulus_gpa -> GPa). Unknown key or no value =
    (None, ''), the same UNASSESSED as above."""
    try:
        from materialsScience.material_view import value as core_value
        from materialsScience.material_vocabulary import canonical
    except ImportError:                                   # core package absent: honest unassessed
        return None, ''
    c = canonical(key)
    if c is None:
        return None, ''
    try:
        hit = core_value(manager, material_ref, key, condition=condition)
    except KeyError:
        return None, ''
    if not hit:
        return None, ''
    if 'text' in hit:
        return hit['text'], 'core:%s %s' % (hit.get('basis', ''), hit.get('source', ''))
    return hit['value'] / c[2], 'core:%s %s' % (hit.get('basis', ''), hit.get('source', ''))
