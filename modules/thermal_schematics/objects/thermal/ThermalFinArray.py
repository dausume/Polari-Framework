"""
@module thermal_schematics.objects.thermal.ThermalFinArray

Row class ThermalFinArray of the thermal_schematics module (arc tsc-fin, 2026-12-27).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalFinArray(treeObject):
    """What it is:
    ONE FIN ARRAY DESIGN, independent of what it cools: its shape (ThermalFinShape), its dimensions (dims_json in
    metres: fin_height_m, fin_thickness_m or pin_diameter_m, pitch_m) and what the fins are made of. layers_json lists
    the fin's layers across its thickness - one layer for a plain fin, more for a skin of a better conductor on a
    printed or cheap core: [{"material": core material key, "k_W_mK": stated k (wins), "thickness_m", "source"}].
    A layer's k is read from its core material's thermalConductivity when not stated; a layer with neither is unknown
    and the array is refused. Fins meant to sit near magnetic or electric fields should be made of a material that is
    neither magnetic nor (for AC fields) electrically conductive - the wrap checks it (ThermalFinWrap.near_field)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', shape_ref: str = '', dims_json: str = '{}',
                 layers_json: str = '[]', make_note: str = '', source_note: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-fins:<key>'
        self.display_name = display_name
        self.shape_ref = shape_ref  #: ThermalFinShape
        self.dims_json = dims_json
        self.layers_json = layers_json
        self.make_note = make_note  #: how it is made (extruded, machined, printed + skin...)
        self.source_note = source_note  #: where the dimensions came from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
