"""
@module material_origami.objects.origami.OrigamiLinePattern

Row class OrigamiLinePattern of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiLinePattern(treeObject):
    """What it is: ONE WAY A FOLD LINE IS PREPARED IN A FLAT SHEET before folding: plain (no cut), a straight slot
    row, Durney lanced straps, a kerf hinge in plywood. `params_json` holds its geometry rules IN MULTIPLES OF THE
    SHEET THICKNESS t (min / max / preferred), so one row serves every thickness. Every row carries its basis
    (D-plw-13): an expired patent, prior art, an open licence or public domain."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', sheet_kinds_json: str = '[]',
                 description: str = '', params_json: str = '{}', bridge_fraction_default: float = 1.0,
                 basis_kind: str = '', basis_ref: str = '', basis_status: str = 'allowed', basis_note: str = '',
                 status_checked_on: str = '', uspto_confirmed: bool = False, licence: str = '', source: str = '',
                 source_label: str = 'V', equation_refs_json: str = '[]', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                        #: 'line-plain', 'line-slot-row', 'line-lanced-strap', ...
        self.display_name = display_name
        self.kind = kind                        #: LINE_PATTERN_KINDS
        self.sheet_kinds_json = sheet_kinds_json  #: ['metal'] / ['plywood']
        self.description = description
        self.params_json = params_json          #: {'kerf_t': {'max': 0.3}, 'strap_t': {'min': 0.5, 'pref': [0.7, 2.5]}}
        self.bridge_fraction_default = bridge_fraction_default  #: phi: uncut fraction of the line (1 = plain)
        self.basis_kind = basis_kind            #: BASIS_KINDS
        self.basis_ref = basis_ref              #: 'US6481259B1', 'prior-art: Hackaday 2016-05-18', ...
        self.basis_status = basis_status        #: BASIS_STATUSES
        self.basis_note = basis_note            #: priority / expiry / why excluded
        self.status_checked_on = status_checked_on
        self.uspto_confirmed = uspto_confirmed  #: D-msj-1: one-time USPTO check owed before commercial use
        self.licence = licence
        self.source = source                    #: URL of the rule's source
        self.source_label = source_label        #: SOURCE_LABELS
        self.equation_refs_json = equation_refs_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
