"""
@module materialsScience.physics_interface

mpe-0 (MULTIPHYSICS_ENGINE_PLAN.md §2.2–2.4): PhysicsInterface — what one physics IS, independent of dimension and
solver. One row per physics (magnetostatics, heat conduction, linear elasticity, ...), written the way the textbook
states it: its primary field, governing equation, the material properties it reads, its boundary-condition and source
kinds, its outputs, what it can hand to / take from other physics (coupling quantities), and, per dimension, whether
that dimension is meaningful and what it assumes.

The IMPLEMENTATIONS of a physics are EngineModelTemplate rows tagged (physics_interface, dimension, tier, linearity,
time_mode). The coverage grid (multiphysics_coverage) is those rows grouped by physics x dimension. Nothing here
computes; it is the map.

`dimensions_json` — one entry per DIMENSIONS value:
    {"2d-axisymmetric": {"meaningful": true,
                         "assumption": "everything is a solid of revolution",
                         "planned": "mpe-3", "gap": ""}, ...}
    `planned` names the slice that will add an implementation; `gap` names a known gap id (e.g. "G5") when nothing is
    planned. A dimension with an implementation needs neither.
`validity_json` — the regime ranges a run checks its own operating point against (accountability point AP6):
    [{"quantity": "peak_B_over_Bsat", "max": 0.8, "applies_to_linearity": "linear",
      "why": "linear magnetics ignores saturation"}]
"""

import json

from objectTreeDecorators import treeObject, treeObjectInit

#: the dimension ladder (§2.3), coarsest first
DIMENSIONS = ('analytic', 'lumped', '1d', '2d-planar', '2d-axisymmetric', '2d-plate', '3d')
#: solver tiers (§2.4): T0 analytic/lumped, T1 scikit-fem in the backend, T2 sfepy on the msci worker,
#: T3 FEniCSx + Gmsh worker, X external cross-check only
TIERS = ('T0', 'T1', 'T2', 'T3', 'X')
LINEARITY = ('linear', 'nonlinear-material', 'nonlinear-geometric')
TIME_MODES = ('static', 'transient', 'frequency')

_JSON_FIELDS = ('primary_field_json', 'material_properties_json', 'boundary_condition_kinds_json',
                'source_kinds_json', 'outputs_json', 'provides_json', 'consumes_json', 'dimensions_json',
                'validity_json')


class PhysicsInterface(treeObject):
    """One physics, dimension- and solver-independent (see module docstring). Identified by `name`."""

    @treeObjectInit
    def __init__(
        self,
        name: str = '',
        display_name: str = '',
        description: str = '',
        primary_field_json: str = '{}',        # {"symbol", "name", "unit", "kind": scalar|vector}
        equation_text: str = '',
        material_properties_json: str = '[]',  # [{"key", "unit", "why"}] — MaterialPropertyValue keys
        boundary_condition_kinds_json: str = '[]',
        source_kinds_json: str = '[]',
        outputs_json: str = '[]',              # [{"key", "unit", "description"}]
        provides_json: str = '[]',             # coupling quantities it can hand on, e.g. "joule_heat_W_m3"
        consumes_json: str = '[]',             # coupling quantities it can take, e.g. "temperature_K"
        dimensions_json: str = '{}',
        lumped_equivalent: str = '',           # the 0-D model of the same physics, in words
        validity_json: str = '[]',
        notes: str = '',
        enabled: bool = True,
        provenance_id: str = '',
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.primary_field_json = primary_field_json
        self.equation_text = equation_text
        self.material_properties_json = material_properties_json
        self.boundary_condition_kinds_json = boundary_condition_kinds_json
        self.source_kinds_json = source_kinds_json
        self.outputs_json = outputs_json
        self.provides_json = provides_json
        self.consumes_json = consumes_json
        self.dimensions_json = dimensions_json
        self.lumped_equivalent = lumped_equivalent
        self.validity_json = validity_json
        self.notes = notes
        self.enabled = enabled
        self.provenance_id = provenance_id


def _get(row, key, default=''):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def interface_problems(row):
    """Everything wrong with one PhysicsInterface row (dict or object). [] = well formed."""
    problems = []
    if not _get(row, 'name'):
        problems.append('name is required')
    if not _get(row, 'equation_text'):
        problems.append('equation_text is required (state the physics)')
    parsed = {}
    for field in _JSON_FIELDS:
        try:
            parsed[field] = json.loads(_get(row, field) or ('{}' if field.endswith('field_json') or
                                                            field == 'dimensions_json' else '[]'))
        except (TypeError, ValueError):
            problems.append('%s is not valid JSON' % field)
    field = parsed.get('primary_field_json') or {}
    for key in ('symbol', 'unit', 'kind'):
        if key not in field:
            problems.append('primary_field_json needs %s' % key)
    if field.get('kind') not in (None, 'scalar', 'vector'):
        problems.append('primary_field_json.kind must be scalar or vector')
    dims = parsed.get('dimensions_json') or {}
    for dim in dims:
        if dim not in DIMENSIONS:
            problems.append('unknown dimension %r' % dim)
    for dim in DIMENSIONS:
        entry = dims.get(dim)
        if entry is None:
            problems.append('dimension %s not declared (say meaningful true/false)' % dim)
            continue
        if entry.get('meaningful') and not entry.get('assumption'):
            problems.append('dimension %s is meaningful but states no assumption' % dim)
    return problems


def template_cell_problems(row, interface_names=()):
    """Problems with an EngineModelTemplate's multiphysics tags. Untagged templates (no physics_interface) are not
    cells and have no problems here."""
    physics = _get(row, 'physics_interface')
    if not physics:
        return []
    problems = []
    if interface_names and physics not in interface_names:
        problems.append('unknown physics_interface %r' % physics)
    if _get(row, 'dimension') not in DIMENSIONS:
        problems.append('dimension %r not in the ladder' % _get(row, 'dimension'))
    if _get(row, 'tier') not in TIERS:
        problems.append('tier %r not in %s' % (_get(row, 'tier'), TIERS))
    if _get(row, 'linearity') not in LINEARITY:
        problems.append('linearity %r not in %s' % (_get(row, 'linearity'), LINEARITY))
    if _get(row, 'time_mode') not in TIME_MODES:
        problems.append('time_mode %r not in %s' % (_get(row, 'time_mode'), TIME_MODES))
    if not (_get(row, 'engine_key') or _get(row, 'implementation_ref')):
        problems.append('a cell needs engine_key (runnable) or implementation_ref (catalog-only)')
    return problems
