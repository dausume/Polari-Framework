"""
@module thermal_schematics.objects.thermal.ThermalFinWrap

Row class ThermalFinWrap of the thermal_schematics module (arc tsc-fin, 2026-12-27).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalFinWrap(treeObject):
    """What it is:
    A PART WRAPPED WITH FINS: which fin array (ThermalFinArray) stands on which surface of which part. subject_ref is
    any row's name - a motor variant, a board, an extrusion, a device; subject_kind says what kind it is. base_json is
    the bare surface the fins stand on: {"kind": "flat", "length_m" (along the fins), "width_m"} | {"kind":
    "cylinder", "diameter_m", "length_m"} | {"kind": "area", "area_m2"}. attach_json is how the array is joined to the
    part (a contact_ref of thermal_schematics CONTACT, or a bond material + thickness) - the schematic draws it as a
    contact / conduction element between the part node and the fin node. near_field: none | magnetic | electric |
    both - when the fins sit in a field, the wrap reports each fin material's permeability and resistivity (or
    unknown): fins there should be thermally conducting but field-inert. A finned-surface element names the wrap."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', subject_ref: str = '', subject_kind: str = '',
                 fin_array_ref: str = '', base_json: str = '{}', attach_json: str = '{}', near_field: str = 'none',
                 source_note: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'thermal-fin-wrap:<key>'
        self.display_name = display_name
        self.subject_ref = subject_ref
        self.subject_kind = subject_kind  #: motor | board | extrusion | device | ...
        self.fin_array_ref = fin_array_ref
        self.base_json = base_json
        self.attach_json = attach_json
        self.near_field = near_field  #: none | magnetic | electric | both
        self.source_note = source_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
