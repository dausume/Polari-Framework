"""
@module engineered_items.objects.item.EngineeredItemLinkRule

Row class EngineeredItemLinkRule of the engineered_items module - one class per file (design §7); arc eit.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemLinkRule(treeObject):
    """What it is: HOW A FACET LEAF IS FOUND, as data (no join in code). Two kinds:
    `root` - every row of `target_class` matching `target_filter_json` IS an item (it creates the item; e.g. every
      MotorCatalogEntry). `item_name_template` names it, `archetype_template` / `level` type it; templates read the
      row's fields as {field} or {field.json_key}; `parent_template` names the parent item the same way (a feedstock's
      parent is 'item:material:{material_name}': the physical tree).
    `join` - a row of `target_class` (filtered) belongs to an item when target `target_path` == root `root_path`
      (paths read fields and JSON keys: 'dims_json.motor_ref', 'axis_values_json.series'); `root_transform` maps the
      root value first ('nema-number': NEMA17 -> 17 ... only named transforms in item_view.TRANSFORMS).
      A rule with `constant_ref` points every item of `applies_to_root_class` at one row (the archetype).
    `state_rule` how the found row's state is judged ('defined', or 'partial-if-estimate' = PriceCitation
    is_estimate -> partial). `many` True: several rows -> numbered leaves under one aspect.
    `match` 'equals' (default) or 'in-list': the target value is a list (JSON list, or comma-separated text) and the
    root value must be a member; `list_key` reads that key from each list element when they are objects
    (ChipLadderEntry.boards_json [{board: ...}]). `use_aliases` True: the root value OR any EngineeredItemAlias of it
    matches (eit-2, Dustin 2026-12-08: renames deferred). `root_alias_path` names a list ON THE ROOT row whose
    values match too (MaterialsScienceMaterial.aliases_json - the core already states its other names).
    `via_rule` makes a two-hop join: the values to match are read at `root_path` from the rows ANOTHER rule found
    for this item (material -> its MagneticMaterialOption -> .item_ref -> PriceCitation); comma-separate several.
    """

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = 'join', applies_to_root_class: str = '',
                 discipline: str = '', aspect: str = '', target_class: str = '', target_filter_json: str = '{}',
                 target_path: str = 'name', root_path: str = 'name', root_transform: str = '',
                 constant_ref: str = '', item_name_template: str = '', archetype_template: str = '',
                 level: str = '', state_rule: str = 'defined', many: bool = False, basis: str = 'derived',
                 match: str = 'equals', list_key: str = '', use_aliases: bool = False,
                 root_alias_path: str = '', via_rule: str = '', parent_template: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.kind = kind                                #: root | join
        self.applies_to_root_class = applies_to_root_class
        self.discipline = discipline
        self.aspect = aspect
        self.target_class = target_class
        self.target_filter_json = target_filter_json    #: {path: value} all must match
        self.target_path = target_path
        self.root_path = root_path
        self.root_transform = root_transform
        self.constant_ref = constant_ref
        self.item_name_template = item_name_template
        self.archetype_template = archetype_template
        self.level = level
        self.state_rule = state_rule
        self.many = many
        self.basis = basis
        self.match = match                              #: equals | in-list | qualified
        self.list_key = list_key
        self.use_aliases = use_aliases
        self.root_alias_path = root_alias_path
        self.via_rule = via_rule
        self.parent_template = parent_template
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
