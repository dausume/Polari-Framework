"""
@module mech_screw.objects.screw.MechThreadForm

Row class MechThreadForm of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechThreadForm(treeObject):
    """What it is: ONE THREAD PROFILE FAMILY (ISO metric 60 deg, Unified 60 deg, Acme 29 deg, trapezoidal 30
    deg, ball groove), with the factors that turn a size (d, P) into its diameters: pitch diameter d2 = d - k2 P, minor
    d1 = d - k1 P, basic depth h = kh P, flat = kf P. `factors_verified` False marks a relation taken by inference
    (D-msr-3: trapezoidal depth 0.5P and d2 = d - 0.5P until an open source confirms them)."""

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = '', display_name: str = '', flank_angle_deg: float = 0.0, pitch_dia_factor: float = 0.0, minor_dia_factor: float = 0.0, depth_factor: float = 0.0, flat_factor: float = 0.0, crest_clearance_json: str = '{}', factors_verified: bool = True, equation_refs_json: str = '[]', basis_kind: str = '', basis_ref: str = '', basis_status: str = 'allowed', basis_note: str = '', status_checked_on: str = '', uspto_confirmed: bool = False, licence: str = '', source: str = '', source_label: str = 'V', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thread-form:iso-metric-60', ...
        self.kind = kind  #: THREAD_FORM_KINDS
        self.display_name = display_name
        self.flank_angle_deg = flank_angle_deg  #: included angle
        self.pitch_dia_factor = pitch_dia_factor  #: k2
        self.minor_dia_factor = minor_dia_factor  #: k1 (external)
        self.depth_factor = depth_factor  #: kh
        self.flat_factor = flat_factor  #: kf
        self.crest_clearance_json = crest_clearance_json  #: [[d_min, d_max, a_c mm], ...]
        self.factors_verified = factors_verified
        self.equation_refs_json = equation_refs_json
        self.basis_kind = basis_kind  #: BASIS_KINDS
        self.basis_ref = basis_ref
        self.basis_status = basis_status  #: BASIS_STATUSES
        self.basis_note = basis_note  #: priority / expiry / why excluded
        self.status_checked_on = status_checked_on
        self.uspto_confirmed = uspto_confirmed  #: D-msj-1: one-time USPTO check owed before commercial use
        self.licence = licence
        self.source = source  #: URL
        self.source_label = source_label  #: SOURCE_LABELS
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
