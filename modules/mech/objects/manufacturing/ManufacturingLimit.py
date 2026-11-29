"""
@module mech.objects.manufacturing.ManufacturingLimit

Row class ManufacturingLimit of the mech module, one class per file. EMBEDDED_PLAN_SET_REVIEW_R1 R-7: one row per
limit, like materialsScience's MaterialPropertyValue, so an uncited limit grades `provisional` exactly as an
uncited material value does. Slice dma-3. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ManufacturingLimit(treeObject):
    """ONE LIMIT OF ONE CAPABILITY: a material it can process, an envelope axis, a minimum wall, a tolerance, a
    lead time. Value, unit, an optional material / condition scope, a basis and a source. A limit with no row is
    a named gap (mech-capability-coverage reports it), never a zero."""

    @treeObjectInit
    def __init__(self, name='', capability_ref='', group='', key='', kind='value', value=0.0, low=0.0, high=0.0,
                 text_value='', unit='', material_scope='', condition_scope='', basis='undetermined', source='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        #: '<capability>:<group>:<key>' plus '@<material>' and/or '#<condition>' when scoped.
        self.name = name
        #: ManufacturingCapability name.
        self.capability_ref = capability_ref
        #: material | dimension | scale | tolerance | lead-time | force-torque | rate  (_shared.LIMIT_GROUPS)
        self.group = group
        #: Limit key within its group, e.g. build_x, min_wall, nozzle_diameter, hole_diameter_tol, processes.
        self.key = key
        #: value | range | text  (value uses `value`; range uses `low` / `high`; text uses `text_value`)
        self.kind = kind
        self.value = value
        self.low = low
        self.high = high
        self.text_value = text_value
        #: Unit of value / low / high, e.g. mm, deg, day, N*m ('' for text).
        self.unit = unit
        #: Core material name this limit applies to ('' = every material the tool processes).
        self.material_scope = material_scope
        #: Material condition or orientation it applies to, e.g. printed-XY ('' = any).
        self.condition_scope = condition_scope
        #: cited | measured | derived | knob | undetermined  (_shared.BASES)
        self.basis = basis
        #: Citation text or URL. A cited / measured limit with no source counts as uncited.
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
