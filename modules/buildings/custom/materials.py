"""
@module buildings.custom.materials

bld-2 (D-bld-3, Dustin 2026-12-18: "building material specific values and properties are tracked as a sub-object of a
standard polari material"): buildings keeps no material table. A building material is a core MaterialsScienceMaterial;
its values are MaterialSection / MaterialPropertyValue rows contributed by 'buildings', in the core vocabulary's keys and
units, read back through materialsScience.material_view like every other module's.

Wood values come from the Wood Handbook's Table 5-3a (wood_handbook_5_3a.json beside this file, read by a tool). Only species a
seeded building uses become materials; the data file holds the whole table.

What is NOT taken from the table, and why:
  specific gravity             ovendry weight over volume at the stated moisture: not a density, and the vocabulary has no key
  compression perpendicular    "fiber stress at proportional limit": not an ultimate strength
  tension perpendicular, side hardness, work to maximum load, impact bending   no vocabulary key
"""
import json
import os
import re

PROV = 'bld-2'
HERE = os.path.dirname(os.path.abspath(__file__))
WOOD_SOURCE = 'bsrc-wood-handbook-2021'
PS20_SOURCE = 'bsrc-ps-20-25'
AXES = 'L along the grain, R radial, T tangential'
#: Table 5-3a column -> (vocabulary key, section, factor to the canonical unit, note)
TAKEN = (
    ('modulus_of_rupture_kPa', 'flexuralStrength', 'strength', 1e3, 'modulus of rupture, static bending'),
    ('compression_parallel_kPa', 'compressiveStrength', 'strength', 1e3,
     'compression parallel to grain ("also called maximum crushing strength")'),
    ('shear_parallel_kPa', 'shearStrength', 'strength', 1e3, 'shear parallel to grain ("maximum shearing strength")'),
    ('modulus_of_elasticity_MPa', 'flexuralModulus', 'elastic', 1e6,
     'static bending modulus as measured, span to depth 14/1; "To correct for shear deflection, the modulus can be '
     'increased by 10%." Not converted here'),
)
#: moisture state of the table -> (section condition, conditions of each value)
STATES = {'12%': ('', {'moisture_content_pct': 12}), 'Green': ('green', {'moisture': 'green'})}

with open(os.path.join(HERE, 'wood_handbook_5_3a.json')) as _f:
    WOOD = json.load(_f)
with open(os.path.join(HERE, 'ps20_table3.json')) as _f:
    PS20 = json.load(_f)


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def species_material_name(group, species):
    """'Oak, red' + 'Northern red' -> wood-oak-red-northern-red; '' + 'Basswood, American' -> wood-basswood-american."""
    return 'wood-' + slug((group + ' ' if group else '') + species)


def _cite(row):
    return 'Wood Handbook FPL-GTR-282 (2021), Table 5-3a: "%s"' % row['printed']


def species_rows(group, species):
    """(material, [sections], [values]) for one species of Table 5-3a, or raise if it is not in the table."""
    from materialsScience.material_view import section_seed_rows
    rows = [r for r in WOOD['rows'] if (r['group'], r['species']) == (group, species)]
    if not rows:
        raise KeyError('not in Table 5-3a: %r / %r' % (group, species))
    name = species_material_name(group, species)
    label = ('%s (%s)' % (species, group) if group else species)
    material = dict(
        name=name, display_name='%s, clear wood' % label, material_kind='pure', category='structural',
        description='%s, a %s. Values are for small clear straight-grained specimens, not for graded lumber: a design '
                    'value needs the grade rules, which are not read. Source: Wood Handbook FPL-GTR-282, Table 5-3a.'
                    % (label, rows[0]['klass'][:-1]),
        tags_json=json.dumps(['wood', rows[0]['klass'][:-1], 'building']), aliases_json='[]', element_symbols_json='[]',
        provenance_id=PROV)
    sections, values = [], []
    for state, (cond, conditions) in STATES.items():
        r = next((x for x in rows if x['moisture'] == state), None)
        for section, model in (('elastic', 'orthotropic'), ('strength', '')):
            vals = [dict(property=key, value=r[col] * f, direction='L', conditions=conditions, basis='cited',
                         source=_cite(r), notes=note)
                    for col, key, sec, f, note in TAKEN if sec == section and r and r[col] is not None]
            if not vals:
                continue
            s, v = section_seed_rows(name, section, vals, condition=cond, model=model, contributed_by='buildings',
                                     source=_cite(r), axes_note=AXES, provenance_id=PROV)
            sections.append(s)
            values += v
    return material, sections, values


def group_rows(group, name, display_name, why):
    """A commercial group sold under one name ('red oak'): a range over the group's species in the table, marked
    derived. The range says what the name can mean; it is not a value of any board."""
    rows = [r for r in WOOD['rows'] if r['group'] == group]
    kinds = sorted({r['species'] for r in rows})
    return _range_rows(rows, name, display_name, 'group "%s"' % group, ['species-group'],
                       '%s Species of this group in the Wood Handbook\'s Table 5-3a: %s. Each value is the lowest and '
                       'highest of those species, for small clear specimens.' % (why, ', '.join(kinds)))


def class_rows(klass, name, display_name, why):
    """Every species of one class of the table ('softwoods'): the widest range a name like "softwood lumber" allows
    (Dustin 2026-12-18: "take the lower and upper bounds of different variants of that species and test using all of
    both kinds"). It bounds what the wood can be; it is not a value of any piece, and not a design value."""
    rows = [r for r in WOOD['rows'] if r['klass'] == klass]
    n = len({(r['group'], r['species']) for r in rows})
    return _range_rows(rows, name, display_name, 'all %s' % klass, ['species-class'],
                       '%s Each value is the lowest and highest of the %d %s in the Wood Handbook\'s Table 5-3a, for '
                       'small clear specimens; the species at each end is named on the value. The table holds species '
                       'that are not sold as framing lumber, so the range is wider than any lumber yard\'s.'
                       % (why, n, klass))


def _full_name(r):
    return ('%s, %s' % (r['group'], r['species'])) if r['group'] else r['species']


def _range_rows(rows, name, display_name, label, tags, description):
    from materialsScience.material_view import section_seed_rows
    material = dict(
        name=name, display_name=display_name, material_kind='reference', category='structural', description=description,
        tags_json=json.dumps(['wood', rows[0]['klass'][:-1], 'building'] + tags), aliases_json='[]',
        element_symbols_json='[]', provenance_id=PROV)
    source = 'Wood Handbook FPL-GTR-282 (2021), Table 5-3a, %s' % label
    sections, values = [], []
    for state, (cond, conditions) in STATES.items():
        rs = [r for r in rows if r['moisture'] == state]
        for section, model in (('elastic', 'orthotropic'), ('strength', '')):
            vals = []
            for col, key, sec, f, note in TAKEN:
                got = [(r[col], r['species'] if label.startswith('group') else _full_name(r)) for r in rs if r[col] is not None]
                if sec != section or not got:
                    continue
                lo, hi = min(got), max(got)
                vals.append(dict(property=key, kind='range', low=lo[0] * f, high=hi[0] * f, direction='L',
                                 conditions=conditions, basis='derived',
                                 source=source,
                                 notes='%s; lowest %s, highest %s, of %d species' % (note.split(';')[0], lo[1], hi[1], len(got))))
            if vals:
                s, v = section_seed_rows(name, section, vals, condition=cond, model=model, contributed_by='buildings',
                                         source=source,
                                         axes_note=AXES, provenance_id=PROV)
                sections.append(s)
                values += v
    return material, sections, values


def unspecified(name, display_name, why):
    """A material the source names no closer. It has no values: a value needs a species."""
    return dict(name=name, display_name=display_name, material_kind='reference', category='structural',
                description=why + ' No property values: none can be cited without a species.',
                tags_json=json.dumps(['wood', 'building', 'not-specified']), aliases_json='[]', element_symbols_json='[]',
                provenance_id=PROV)


def softwood_not_specified():
    """The one material every softwood cross-section points at when its list names a size and no species. Shared by the
    sub-modules, so the row reads the same whichever of them seeds it first."""
    return unspecified('wood-softwood-not-specified', 'Softwood lumber (species and grade not stated)',
                       'Framing lines that name a size only (for example "2x6x9 precut studs", "2x12x16", '
                       '"2\" x 8\" x 16\'"). No species, species group or grade is printed with them, so no strength can '
                       'be given for them.')


def core_pairs(materials, sections, values):
    """Seed pairs of the CORE material classes for rows buildings contributes."""
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    from materialsScience.materials_basis import MaterialsScienceMaterial
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, materials),
            ('MaterialSection', MaterialSection, sections), ('MaterialPropertyValue', MaterialPropertyValue, values)]


# ---- sources and standard sizes -------------------------------------------------------------------------------
def source_rows():
    w, p = WOOD['provenance'], PS20['provenance']
    return [
        dict(name=WOOD_SOURCE, display_name='Wood Handbook: Wood as an Engineering Material (FPL-GTR-282, 2021)',
             source_kind='handbook', publisher=w['publisher'], edition='%s, %d' % (w['report'], w['year']), url=w['url'],
             file_sha1=w['pdf_sha1'], licence_note='A work of the United States Government.',
             what_read=w['table'] + ', every row.',
             not_read='Every other chapter and table: shrinkage (chapter 4), elastic ratios and Poisson ratios '
                      '(Tables 5-1, 5-2), density by moisture content (Table 4-6), thermal properties, design values.',
             is_prior=True, provenance_id=PROV, notes=w['footnotes']),
        dict(name=PS20_SOURCE, display_name='American Softwood Lumber Standard (PS 20-25)', source_kind='product-standard',
             publisher=p['publisher'], edition='%s, %s' % (p['standard'], p['date']), url=p['url'], file_sha1=p['pdf_sha1'],
             licence_note='A Voluntary Product Standard published by a United States Government agency.',
             what_read=p['table'] + ': the boards and dimension rows; clause 6.2.3.1 on shrinkage.',
             not_read='The timbers rows of Table 3; Tables 1, 2 and 4 (finish, siding, worked lumber); grading; lengths. '
                      'The standard covers softwood only.',
             is_prior=True, provenance_id=PROV,
             notes='"The values given in imperial units are the units of record for the purposes of this standard. The '
                   'metric units are given for information and comparison only."'),
    ]


def size_name(item, dimension, nominal):
    return 'ps20:%s:%s:%s' % (item, dimension, nominal)


def standard_size_rows():
    return [dict(name=size_name(s['item'], s['dimension'], s['nominal_in']), source_ref=PS20_SOURCE, table='Table 3',
                 item=s['item'], dimension=s['dimension'], nominal_in=s['nominal_in'], dry_mm=s['dry_mm'], dry_in=s['dry_in'],
                 green_mm=s['green_mm'], green_in=s['green_in'], is_minimum=True, quote=s['printed'], is_prior=True,
                 provenance_id=PROV) for s in PS20['sizes']]


SHRINK_NOTE = ('PS 20-25 6.2.3.1: shrinkage or expansion after dressing to standard dry size "shall be recognized through '
               'the allowance of a tolerance below or above minimum standard dry sizes on a basis of 1 percent shrinkage '
               'or expansion for each four percentage points of moisture content change".')


def lumber_product(item, thickness, width):
    """A softwood cross-section by its nominal name, with the standard's least sizes. The species is not part of it."""
    t = next(s for s in PS20['sizes'] if (s['item'], s['dimension'], s['nominal_in']) == (item, 'thickness', thickness))
    wd = next(s for s in PS20['sizes'] if (s['item'], s['dimension'], s['nominal_in']) == (item, 'width', width))
    label = '%sx%s' % (thickness, width)
    return dict(
        name='lumber:softwood:%s' % label, display_name='Softwood %s %s' % ('dimension lumber' if item == 'dimension' else 'board', label),
        product_kind='dimension-lumber' if item == 'dimension' else 'board', material_ref='wood-softwood-not-specified',
        material_stated=False, nominal_label=label, thickness_size_ref=size_name(item, 'thickness', thickness),
        width_size_ref=size_name(item, 'width', width), size_basis='standard-minimum',
        actual_thickness_mm=t['dry_mm'], actual_width_mm=wd['dry_mm'], actual_size_stated=True, length_mm=0.0,
        length_stated=False, moisture_state='dry', source_ref=PS20_SOURCE,
        quote='thickness: %s | width: %s' % (t['printed'], wd['printed']), is_prior=True, provenance_id=PROV,
        notes='Sizes are the minimum dressed DRY sizes (%s in by %s in); green minimum %s mm by %s mm. A piece may be '
              'larger. %s' % (t['dry_in'], wd['dry_in'], t['green_mm'], wd['green_mm'], SHRINK_NOTE))


def size_tolerance_rows(product):
    """tolerancing rows for a product's two cross-section sizes (D-bld-4). A standard minimum is a one-sided limit,
    said so with limit='min' (tolerancing gdt-8; Dustin 2026-12-18 "go ahead"): lower deviation 0, no greatest size. A printed actual size carries no tolerance: both are left empty."""
    out = []
    for dim, mm in (('thickness', product['actual_thickness_mm']), ('width', product['actual_width_mm'])):
        if not product['actual_size_stated']:
            continue
        least = product['size_basis'] == 'standard-minimum'
        out.append(dict(
            name='%s:%s' % (product['name'], dim), display_name='%s, %s' % (product['display_name'], dim),
            feature_ref=product['name'], kind='other', nominal_mm=mm, tolerance_class='',
            lower_dev_um='0' if least else '', upper_dev_um='', limit='min' if least else '',
            _converge=('limit',), source_ref=product['source_ref'], is_prior=True,
            provenance_id=PROV,
            notes=('Least size by the standard, dry: nothing below it is allowed, and no greatest size is set. ' + SHRINK_NOTE)
            if least else 'Actual size as the seller prints it. No tolerance is stated, so a fit against it is unknown.'))
    return out


def tolerance_pairs(products):
    """[] when tolerancing is not enabled on this instance (its class would not exist)."""
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('tolerancing'):
            return []
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    import importlib
    try:
        cls = importlib.import_module('tolerancing.tolerancing_basis').TolSizeTolerance
    except ModuleNotFoundError:                             # an older checkout without the class: no rows, as when off
        return []
    return [('TolSizeTolerance', cls, [r for p in products for r in size_tolerance_rows(p)])]
