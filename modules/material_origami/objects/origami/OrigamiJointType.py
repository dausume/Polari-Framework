"""
@module material_origami.objects.origami.OrigamiJointType

Row class OrigamiJointType of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiJointType(treeObject):
    """What it is: ONE WAY TWO FOLDED UNITS ARE JOINED: a seam (Pittsburgh, grooved, standing), a tab (tab-and-slot,
    twist tab), a clinch, a bought rivet or bolt, a plywood finger or TIE joint. It holds the geometry rules (in
    multiples of t or as stated allowances), which materials and thicknesses it suits, whether it seals, whether it
    comes apart, whether it adds material, and its basis. Fold-formed joints come first; rivets and bolts are
    fallbacks (D-msj-2). `hand_route` / `machine_route` name the jig strategy for each route (D-plw-12); '' = not
    designed yet. `retention_scheme` maps onto composition.InterfaceDefinition."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', family: str = '', retention_scheme: str = '',
                 description: str = '', geometry_rules_json: str = '{}', materials_json: str = '[]',
                 t_min_mm: float = 0.0, t_max_mm: float = 0.0, sheet_kinds_json: str = '[]', sealing: str = 'none',
                 separable: bool = False, adds_material: bool = False, fold_formed: bool = True,
                 basis_kind: str = '', basis_ref: str = '', basis_status: str = 'allowed', basis_note: str = '',
                 status_checked_on: str = '', uspto_confirmed: bool = False, licence: str = '', source: str = '',
                 source_label: str = 'V', hand_route: str = '', machine_route: str = '', standards_json: str = '[]',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'joint-pittsburgh-lock', 'joint-round-clinch', ...
        self.display_name = display_name
        self.family = family                    #: JOINT_FAMILIES
        self.retention_scheme = retention_scheme
        self.description = description
        self.geometry_rules_json = geometry_rules_json
        self.materials_json = materials_json    #: [{'material_key', 'tempers': [...], 'allowed': bool, 'why'}]
        self.t_min_mm = t_min_mm                #: 0 = no stated bound
        self.t_max_mm = t_max_mm
        self.sheet_kinds_json = sheet_kinds_json
        self.sealing = sealing                  #: 'none' / 'shed' / 'sealant' / 'gas-tight (vendor)'
        self.separable = separable
        self.adds_material = adds_material      #: rivets, bolts, sealant
        self.fold_formed = fold_formed          #: formed from the sheets themselves (D-msj-2 default)
        self.basis_kind = basis_kind
        self.basis_ref = basis_ref
        self.basis_status = basis_status
        self.basis_note = basis_note
        self.status_checked_on = status_checked_on
        self.uspto_confirmed = uspto_confirmed
        self.licence = licence
        self.source = source
        self.source_label = source_label
        self.hand_route = hand_route
        self.machine_route = machine_route
        self.standards_json = standards_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
