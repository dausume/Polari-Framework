"""
@module mech.custom.fastener_choice

Which screw a joint uses, read from rows (arc gdt-18b). Nothing about a screw family is written in a builder:

  the family      MechFastenerPreference: the row of the joint kind, else the row of kind 'default'; a builder's
                  screw_family parameter overrides it for one assembly
  its head        the family row's head-seat interface (MechPartFamily.interfaces_json): seat ('flat',
                  'countersunk-90'), head_envelope (a dims key, or {'across_corners_of': key} for a hexagon),
                  head_height and drive_size (dims keys)
  a variant name  the family's size_key_rule ('<thread>x<nominal_length>'), as the catalogue names its variants

Live tables first; where a table is not loaded (a selftest's hand-built manager) the seed rows answer, as
mech.custom.library_rows does elsewhere. With neither, the answer is None and the builder says what is missing.
"""
import json
import math

from mech.custom.library_rows import _all, _g


def _jl(row, key, default):
    try:
        v = json.loads(_g(row, key) or 'null')
    except (TypeError, ValueError):
        return default
    return default if v is None else v


def _preferences(manager):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and 'MechFastenerPreference' in tables:
        return list((tables.get('MechFastenerPreference') or {}).values())
    from mech.mech_part_source_seed import SEED_MECH_FASTENER_PREFERENCES
    return list(SEED_MECH_FASTENER_PREFERENCES)


def preference(manager, joint_kind='default', role='screw'):
    """the MechFastenerPreference row answering for joint_kind and part role (its own row, else the 'default' row of
    that role), or None. A row with no part_role is a screw row."""
    rows = [r for r in _preferences(manager) if (_g(r, 'part_role') or 'screw') == role]
    for kind in (joint_kind, 'default'):
        hit = next((r for r in rows if _g(r, 'joint_kind') == kind and _g(r, 'screw_family_ref')), None)
        if hit is not None:
            return hit
    return None


def family_for(manager, role, joint_kind='default', override=''):
    """-> (family name or '', where it came from) for one part role of a joint: 'screw', 'nut' or 'washer'"""
    if override:
        return override, 'the %s_family parameter' % role
    row = preference(manager, joint_kind, role)
    if row is None:
        return '', 'no MechFastenerPreference row of role %r for joint kind %r or for default' % (role, joint_kind)
    return _g(row, 'screw_family_ref'), 'MechFastenerPreference %s' % _g(row, 'name')


def screw_family(manager, joint_kind='default', override=''):
    """-> (family name or '', where it came from)"""
    return family_for(manager, 'screw', joint_kind, override)


def nut_family(manager, joint_kind='default'):
    return family_for(manager, 'nut', joint_kind)[0]


def washer_family(manager, joint_kind='default'):
    return family_for(manager, 'washer', joint_kind)[0]


def sized_variant(manager, role, joint_kind, thread):
    """the catalogue name of the preferred nut or washer of one thread: '<family>-<thread>'"""
    return '%s-%s' % (family_for(manager, role, joint_kind)[0], thread)


def _families(manager):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and 'MechPartFamily' in tables:
        return list((tables.get('MechPartFamily') or {}).values())
    from mech.mech_catalog_seed import SEED_PART_FAMILIES      # table not loaded here: the seed rows answer
    return list(SEED_PART_FAMILIES)


def family_row(manager, family):
    return next((f for f in _families(manager) if _g(f, 'name') == family), None)


def head_description(manager, family):
    """the head-seat interface of a screw family -> dict(seat, head_envelope, head_height, drive_size, standard) or
    None when the family is not held or its row does not describe a head seat"""
    fam = family_row(manager, family)
    if fam is None:
        return None
    seat = next((i for i in _jl(fam, 'interfaces_json', []) if isinstance(i, dict) and i.get('seat')), None)
    if seat is None:
        return None
    return dict(seat=seat['seat'], head_envelope=seat.get('head_envelope'), head_height=seat.get('head_height'),
                drive_size=seat.get('drive_size'), standard=_g(fam, 'standard') or family)


def families_with_seat(manager, seat):
    """names of the screw families whose row states this seat"""
    return sorted(_g(f, 'name') for f in _families(manager)
                  if _g(f, 'archetype_ref') == 'at-screw' and (head_description(manager, _g(f, 'name')) or {}).get('seat') == seat)


def variant_name(manager, family, thread, length):
    """the catalogue name of one screw: the family name + '-' + its size_key_rule filled in"""
    fam = family_row(manager, family)
    rule = (_g(fam, 'size_key_rule') if fam is not None else '') or '<thread>x<nominal_length>'
    return '%s-%s' % (family, rule.replace('<thread>', str(thread)).replace('<nominal_length>', '%g' % float(length)))


def head_dims(manager, family, size):
    """head dims of one thread size from the catalogue rows of `family` (all lengths share them) + its lengths ->
    dict(size, d, dk, k, s, family, standard, seat, lengths) or None. dk is the head's envelope diameter."""
    desc = head_description(manager, family)
    if desc is None:
        return None
    rows = [v for v in _all(manager, 'MechPartVariant') if _g(v, 'family_ref') == family and _g(v, 'size_key') == size]
    if not rows:
        return None
    d = _jl(rows[0], 'dims_json', {})
    env = desc['head_envelope']
    try:
        if isinstance(env, dict):
            dk = round(2.0 * float(d[env['across_corners_of']]) / math.sqrt(3.0), 6)
        else:
            dk = float(d[env])
        return dict(size=size, d=float(d['d']), dk=dk, k=float(d[desc['head_height']]), s=float(d[desc['drive_size']]) if desc['drive_size'] else None,
                    family=family, standard=desc['standard'], seat=desc['seat'],
                    lengths=sorted(float(_jl(r, 'dims_json', {})['L']) for r in rows))
    except (KeyError, TypeError, ValueError):
        return None


#: variants a generator made carry this prefix and have no family row of their own (mech.custom.fastener_generator)
GENERATED_SCREW_PREFIX = 'gen-screw-'
_PREFIXES = {}


def headed_screw_prefixes(manager=None):
    """the variant-name prefixes of every screw with a head: '<family>-' of each MechPartFamily row of archetype
    at-screw whose row states a head seat, plus the generated-screw prefix"""
    fams = _families(manager)
    key = (id(manager), len(fams))
    if key not in _PREFIXES:
        _PREFIXES[key] = tuple(sorted(
            _g(f, 'name') + '-' for f in fams if _g(f, 'archetype_ref') == 'at-screw'
            and any(isinstance(i, dict) and i.get('seat') for i in _jl(f, 'interfaces_json', []))
        )) + (GENERATED_SCREW_PREFIX,)
    return _PREFIXES[key]


def is_headed_screw(variant, manager=None):
    """whether a variant name is a screw with a head, by the family rows (no family is named in code)"""
    return bool(variant) and str(variant).startswith(headed_screw_prefixes(manager))



#: variants a generator made (mech.custom.fastener_generator), by role; they have no family row of their own
GENERATED_PREFIX = {'screw': GENERATED_SCREW_PREFIX, 'nut': 'gen-nut-', 'washer': None}
ARCHETYPE_OF_ROLE = {'nut': 'at-nut', 'washer': 'at-washer'}


def families_of_role(manager, role):
    """names of the MechPartFamily rows of one role's archetype (at-nut, at-washer), in catalogue order"""
    return [_g(f, 'name') for f in _families(manager) if _g(f, 'archetype_ref') == ARCHETYPE_OF_ROLE[role]]


def role_prefixes(manager, role):
    key = (role, id(manager), len(_families(manager)))
    if key not in _PREFIXES:
        gen = GENERATED_PREFIX[role]
        _PREFIXES[key] = tuple(f + '-' for f in families_of_role(manager, role)) + ((gen,) if gen else ())
    return _PREFIXES[key]


def is_nut(variant, manager=None):
    """a hexagon nut (a family row of archetype at-nut, or a generated nut); a T-slot nut is not one"""
    return bool(variant) and str(variant).startswith(role_prefixes(manager, 'nut'))


def is_washer(variant, manager=None):
    return bool(variant) and str(variant).startswith(role_prefixes(manager, 'washer'))


def family_of(manager, variant):
    """the family of a variant row, '' when the variant is not held"""
    v = next((x for x in _all(manager, 'MechPartVariant') if _g(x, 'name') == variant), None)
    return (_g(v, 'family_ref') or '') if v is not None else ''


def generated_family(manager, family):
    """the family name a generated (cut or custom-made) screw of this head family carries: the one its family row
    states (head-seat interface, generated_family), else GENERATED_SCREW_PREFIX + the family name"""
    fam = family_row(manager, family)
    seat = next((i for i in _jl(fam, 'interfaces_json', []) if isinstance(i, dict) and i.get('seat')), {}) if fam is not None else {}
    return seat.get('generated_family') or (GENERATED_SCREW_PREFIX + family)


def head_family_of(manager, family):
    """the catalogue screw family whose head a (possibly generated) screw family has; '' when none is held"""
    held = [_g(f, 'name') for f in _families(manager) if _g(f, 'archetype_ref') == 'at-screw']
    if family in held:
        return family
    return next((f for f in held if generated_family(manager, f) == family), '')


def base_family_of(manager, family):
    """the catalogue family whose row describes a fastener family: itself when held, the head family of a generated
    screw, the preferred nut family for a generated nut; '' when none is held"""
    if family_row(manager, family) is not None:
        return family
    if str(family).startswith(GENERATED_PREFIX['nut']):
        return nut_family(manager)
    return head_family_of(manager, family)


def family_material(manager, family):
    """-> (material id or '', basis): the first default material on the row of the family (or of the catalogue
    family a generated one stands for). The list starts with the base material (steel_carbon for the screws, nuts and
    washers); the coatings after it are finishes, not what the part is made of."""
    base = base_family_of(manager, family)
    row = family_row(manager, base) if base else None
    ids = _jl(row, 'material_default_ids_json', []) if row is not None else []
    if not ids:
        return '', 'no default material on a family row for %s' % family
    return ids[0], 'MechPartFamily %s material_default_ids_json[0]%s' % (
        base, '' if base == family else ' (%s stands for %s)' % (family, base))

