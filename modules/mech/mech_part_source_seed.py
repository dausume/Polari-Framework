"""
@module mech.mech_part_source_seed

Slices dma-1 and dma-2 of EMBEDDED_PLAN_SET_REVIEW_R1 (§2 R-12, §3.3, §4) as seeded rows:

  dma-1  MechFeatureKind rows: one per catalog._shared.FEATURE_KINDS name (names unchanged, reserved='no') plus
         RESERVED_FEATURE_KINDS (electrical_contact, wire_anchor, splice_face, snap_hook; reserved='yes').
  dma-2  the corner cube as catalogue rows: one DimensionSource (its measured source rows), one MechPartFamily
         'tslot-corner-cube', one MechPartVariant per configuration (source_kind 'generated') and their MechFeature
         rows, all made by custom/part_source.cube_rows over corner_cube.build (no second generator). Seeded mass is
         -1: a printed part's mass needs the material model, which mech-part-from-source reads when it runs.
         The analysis `mech-part-from-source` (custom/part_source.part_from_source) + its one-call solution.

Pairs ride MECH_SEED_PAIRS (mech_motion_seed.mech_seed_pairs): part_source_seed_pairs() for the kinds and the
analysis; corner_cube_rows() appended to the catalogue's own class entries there.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_vocab_selftest, mech.mech_part_source_selftest
"""
import json

from mech.mech_analysis_seed import _solution
from mech.objects.catalog._shared import FEATURE_KINDS, RESERVED_FEATURE_KINDS

#: What each kind means (MechFeature docstring, compatibility keys in mech_catalog_seed).
_MEANING = {
    'thread': 'A screw thread, male or female; key = metric thread (M5x0.8).',
    'slot': 'A slot or channel something rides in (T-slot, drawer slide channel); key = slot size.',
    'bore': 'A round hole or bore a pin, shaft or screw passes through; key = bore size or thread.',
    'shaft': 'A round shaft or pin; key = diameter.',
    'face': 'A flat face that seats on another face; key = plane.',
    'hole_pattern': 'A pattern of holes read as one mounting interface (NEMA bolt circle, rail hole row).',
    'grid_cell': 'A Gridfinity cell; key = grid pitch (grid-42).',
    'belt_tooth': 'A toothed belt or pulley engagement; key = tooth profile and width (GT2-6).',
    'rail': 'A linear guide rail or carriage track; key = rail series (rail-MGN9).',
    'pocket': 'A recess another part drops into.',
    'lip': 'A lip or ledge another part hooks or rests on.',
    'magnet': 'A magnet socket; key = magnet size (magnet-6.5x2).',
    'counterbore': 'A counterbored screw seat; key = screw size.',
    'key': 'A key or keyway that stops rotation or locates a part.',
    'bond': 'A bonded (adhesive) joint face.',
    'solder': 'A soldered joint face or pad.',
    'mount_face': 'A face a part is mounted by (motor flange, board standoff face).',
    'electrical_contact': 'RESERVED: a place current passes between parts (pin, pad, spring contact).',
    'wire_anchor': 'RESERVED: a place a wire or harness is held (clip, tie point, strain relief).',
    'splice_face': 'RESERVED: a face where pieces of one printed part are joined (aggregate parts, R-13).',
    'snap_hook': 'RESERVED: a snap-fit hook or its catch.',
}

SEED_MECH_FEATURE_KINDS = [
    dict(name=k, label=k.replace('_', ' '), reserved='no', meaning=_MEANING.get(k, ''), provenance_id='dma-1')
    for k in FEATURE_KINDS
] + [
    dict(name=k, label=k.replace('_', ' '), reserved='yes', meaning=_MEANING[k], provenance_id='dma-1')
    for k in RESERVED_FEATURE_KINDS
]

_OPS = (
    ('mech-part-from-source', 'part_from_source',
     {'source': "'MechExtrusionBeam:<name>' | 'MechExtrusionFitting:<name>' | 'tslot-corner-cube:<configuration>' | "
                "'tslot-corner-cube-3way:<configuration>' | 'parametric:<family>' | 'formed-steel:<family>'",
      'material': "core material for a corner cube or a parametric recipe ('' = the cube's default pla; a recipe "
                  "then has no mass)",
      'recipe': "parametric_parts recipe or formed-steel parameter object (section, length_mm and optional dimensions)"},
     'A generated part as a catalogue part: one MechPartVariant (source_kind generated) with its MechFeature rows '
     '(end faces, slot runs, end taps, holes, keys) and its mass, from a lattice beam, an extrusion fitting, a corner '
     'cube or a parametric_parts recipe. Geometry comes from the generator that owns the part.'),
    ('mech-beam-attachments', 'beam_attachments',
     {'host': 'MechPartVariant name or typed {object_type, name} reference to a catalog variant or evaluated MechExtrusionBeam'},
     'Resolve nominal mount plates, nut retainers and fastening hardware at the usable beam features and stations. '
     'Returns compact recipes, source fields, fit bounds, access prerequisites and action sequence.'),
)
SEED_PART_SOURCE_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=('mech.custom.beam_attachments:' if fn == 'beam_attachments' else 'mech.custom.part_source:') + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='dma-2',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 dma-2: reuses extrusion_beam.analyse, extrusion_fittings.build, '
          'corner_cube.build, parametric_parts.compile_recipe; records MechBenchGeneratedPart rows.')
    for n, fn, p, d in _OPS]
SEED_PART_SOURCE_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def corner_cube_rows():
    """(sources, families, variants, features) for every corner cube configuration."""
    from mech.custom.families import corner_cube as cc
    from mech.custom.part_source import CUBE_MATERIAL, cube_rows
    configs = cc.configurations()
    sources = [dict(
        name='mech-family:corner_cube', display_name='corner_cube.py source rows (Malawey corner20 / corner30 STEP)',
        url='', commit='', path='custom/families/corner_cube.py', sha256='', bytes=-1, fetched='2026-11-28',
        license_spdx='NONE', license_url='',
        license_statement='Not checked here. The 2020 and 3030 rows were measured from the author STEP files '
                          '(corner20-1, corner30-1); no geometry from those files is stored, only the measured values.',
        verification_method='not-checked', rows_imported=len(configs), rows_rejected_json='[]', is_prior=True,
        provenance_id='dma-2',
        notes='source-measured rows: 2020, 3030 (FreeCAD B-rep of the author STEP, 2026-11-28); every other row is '
              'derived by corner_cube.derive_configuration and is a new design, not a source claim.')]
    table = {k: {key: r[key] for key in cc.ROW_KEYS} for k, r in configs.items()}
    families = [dict(
        name=cc.FAMILY, display_name='T-slot corner cube (two counterbored end screws, one slot key)',
        category='frame', archetype_ref='', standard='', standard_url='',
        variant_axes_json=json.dumps(['profile_series']), size_key_rule='<profile_series>',
        dimension_table_json=json.dumps(table, sort_keys=True), length_rule_json=json.dumps({'kind': 'none'}),
        interfaces_json=json.dumps([
            {'kind': 'face', 'key': 'plane', 'role': 'plane', 'count': 2, 'notes': '+X and +Y mating faces'},
            {'kind': 'counterbore', 'key': '{screw}', 'role': 'socket', 'count': 2, 'notes': 'screw-x, screw-y'},
            {'kind': 'key', 'key': 'slot-{slot_width_mm}/{profile_mm}', 'role': 'rider', 'count': 1,
             'notes': 'one anti-rotation key, on +X only'}]),
        generator='mech.custom.families.corner_cube.build', generator_version=cc.VERSION,
        dimension_source_ref='mech-family:corner_cube', material_default_ids_json=json.dumps([CUBE_MATERIAL]),
        material_alternative_ids_json='[]', material_legacy_ids_json='[]', is_prior=True, provenance_id='dma-2',
        notes='printed part; geometry regenerated by corner_cube.build from the configuration row.')]
    variants, features = [], []
    for k in sorted(configs):
        d = cc.build(cc.FAMILY, dict(units='mm', configuration=k), emit_equations=False)
        v, feats, _identity = cube_rows(d)
        variants.append(dict(v, source_kind='generated', source_ref='%s:%s' % (cc.FAMILY, k),
                             interfaces_json=json.dumps([f['name'] for f in feats]), item_ref='', is_prior=True,
                             provenance_id='dma-2'))
        features += feats
    return sources, families, variants, features


def corner_cube3_rows():
    """(sources, families, variants, features) for every seeded THREE-WAY corner cube (custom/families/corner_cube_3way):
    a separate family next to the two-way one, made by part_source.cube3_rows over corner_cube_3way.build. A new
    Polari design, never a source claim. mech_seed_pairs appends these after corner_cube_rows()."""
    from mech.custom.families import corner_cube_3way as c3
    from mech.custom.part_source import CUBE_MATERIAL, cube3_rows
    configs = c3.configurations()
    unfit = {k: v['problems'] for k, v in c3.fit_table().items() if not v['ok']}
    sources = [dict(
        name='mech-family:corner_cube_3way', display_name='corner_cube_3way.py (Polari design, 2026-11-28)',
        url='', commit='', path='custom/families/corner_cube_3way.py', sha256='', bytes=-1, fetched='2026-11-28',
        license_spdx='NONE', license_url='',
        license_statement='A new Polari design: no external geometry. Screw dimensions are the catalogue ISO 7380-1 '
                          'rows (fasteners-wb iso7380def.csv); slot and end tap values are the lattice system rows.',
        verification_method='not-checked', rows_imported=len(configs), rows_rejected_json=json.dumps(sorted(unfit)),
        is_prior=True, provenance_id='dma-2',
        notes='every row is derived by corner_cube_3way.fit and is a new design, not a source claim. Geometry '
              '(one solid, no screw / driver / key collisions, overhang) checked by custom/freecad/corner3_probe.py; '
              'not load-qualified. Sizes that do not fit: ' + '; '.join('%s: %s' % (k, ' '.join(v)) for k, v in sorted(unfit.items())))]
    table = {k: {key: r[key] for key in ('lattice_system', 'screw') + c3.ROW_KEYS} for k, r in configs.items()}
    families = [dict(
        name=c3.FAMILY, display_name='T-slot three-way corner cube (three counterbored end screws, three slot keys)',
        category='frame', archetype_ref='', standard='', standard_url='',
        variant_axes_json=json.dumps(['profile_series']), size_key_rule='<profile_series>',
        dimension_table_json=json.dumps(table, sort_keys=True), length_rule_json=json.dumps({'kind': 'none'}),
        interfaces_json=json.dumps([
            {'kind': 'face', 'key': 'plane', 'role': 'plane', 'count': 3, 'notes': '+X, +Y and +Z mating faces'},
            {'kind': 'counterbore', 'key': '{screw}', 'role': 'socket', 'count': 3,
             'notes': 'screw-x, screw-y, screw-z; each driven from the opposite back face'},
            {'kind': 'key', 'key': 'slot-{slot_width_mm}/{profile_mm}', 'role': 'rider', 'count': 3,
             'notes': 'one anti-rotation key per mating face (+X toward -Y, +Y toward -Z, +Z toward -X)'}]),
        generator='mech.custom.families.corner_cube_3way.build', generator_version=c3.VERSION,
        dimension_source_ref='mech-family:corner_cube_3way', material_default_ids_json=json.dumps([CUBE_MATERIAL]),
        material_alternative_ids_json='[]', material_legacy_ids_json='[]', is_prior=True, provenance_id='dma-2',
        notes='printed part, new design; printed on its (-X,-Y,-Z) corner flat. Regenerated by corner_cube_3way.build.')]
    variants, features = [], []
    for k in sorted(configs):
        d = c3.build(c3.FAMILY, dict(units='mm', configuration=k), emit_equations=False)
        v, feats, _identity = cube3_rows(d)
        variants.append(dict(v, source_kind='generated', source_ref='%s:%s' % (c3.FAMILY, k),
                             interfaces_json=json.dumps([f['name'] for f in feats]), item_ref='', is_prior=True,
                             provenance_id='dma-2'))
        features += feats
    return sources, families, variants, features


#: arc gdt-18b: the screw family a kind of joint uses. One starting row: the family every builder used while the
#: choice was still written in code, so existing assemblies keep their names and parts. Add a row per joint kind
#: ('bracket-to-slot', 'corner-cube', 'panel-to-rail', 'beam-splice', 'unit-joint', 'foot') to change one of them.
def _pref(role, kind, family, reason, prov):
    return dict(name='mech-fastener:%s%s' % ('' if role == 'screw' else role + ':', kind),
                display_name='%s family of %s' % (role.capitalize(), 'a joint (default)' if kind == 'default' else 'a %s joint' % kind),
                joint_kind=kind, part_role=role, screw_family_ref=family, reason=reason, is_prior=True,
                provenance_id=prov, notes='')


SEED_MECH_FASTENER_PREFERENCES = [
    _pref('screw', 'default', 'iso7380-1',
          'the hexagon socket button head screw every builder used before the choice became a row; its dimensions '
          'have no open tolerance source (gdt-parts-coverage names the covered alternatives)', 'gdt-18b'),
    # gdt-18c: the nut and washer families the builders named in code, unchanged
    _pref('nut', 'default', 'iso4035', 'the thin hexagon nut held captive in printed parts and slots', 'gdt-18c'),
    _pref('nut', 'through-bolt', 'iso4032', 'the regular hexagon nut of a bolt through a hollow section', 'gdt-18c'),
    _pref('washer', 'default', 'iso7093', 'the large-series washer that spreads load on printed and wood parts',
          'gdt-18c'),
    _pref('washer', 'through-bolt', 'iso7089', 'the normal-series washer under a through-bolt nut', 'gdt-18c'),
]


def part_source_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_catalog_basis import MechFastenerPreference, MechFeatureKind
    # The corner cube rows (corner_cube_rows) are NOT returned here: mech_seed_pairs appends them to the
    # catalogue's own DimensionSource / MechPartFamily / MechPartVariant / MechFeature entries, so every
    # class appears once among the catalogue pairs (selftests build their tables by class name).
    return [
        ('MechFeatureKind', MechFeatureKind, SEED_MECH_FEATURE_KINDS),
        ('MechFastenerPreference', MechFastenerPreference, SEED_MECH_FASTENER_PREFERENCES),
        ('AnalysisDefinition', AnalysisDefinition, SEED_PART_SOURCE_ANALYSES),
        ('SolutionDefinition', SolutionDefinition, SEED_PART_SOURCE_SOLUTIONS),
    ]
