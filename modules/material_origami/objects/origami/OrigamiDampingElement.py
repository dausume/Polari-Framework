"""
@module material_origami.objects.origami.OrigamiDampingElement

Row class OrigamiDampingElement of the material_origami module (arc mor-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiDampingElement(treeObject):
    """What it is:
    ONE FOLDED (WOOD) UNIT USED TO DAMP A RINGING METAL ASSEMBLY, for one mode: its placement on the load path (parallel
    or shear layer; series is refused), the share of the mode's strain energy it carries (stated, or from the
    parallel stiffness ratio), its loss factor band with the moisture / temperature range it was measured over, the
    metal's loss factor band, and its cyclic stress. 0 = not held; every value carries its source."""

    @treeObjectInit
    def __init__(self, name: str = '', assembly_ref: str = '', unit_ref: str = '', placement: str = 'parallel',
                 mode_label: str = '', strain_energy_fraction: float = 0.0, k_element_N_per_mm: float = 0.0,
                 k_metal_N_per_mm: float = 0.0, eta_low: float = 0.0, eta_high: float = 0.0,
                 eta_source: str = '', eta_mc_range_json: str = '[]', eta_temp_range_json: str = '[]',
                 eta_metal_low: float = 0.0, eta_metal_high: float = 0.0, eta_metal_source: str = '',
                 target_eta: float = 0.0, stress_amplitude_MPa: float = 0.0, mor_MPa: float = 0.0,
                 service_cycles: float = 0.0, is_prior: bool = False, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'damper:<kebab>'
        self.assembly_ref = assembly_ref
        self.unit_ref = unit_ref  #: unit instance id in the assembly
        self.placement = placement  #: LOAD_PATHS minus 'primary'
        self.mode_label = mode_label  #: which mode (e.g. 'frame bending 1, 140 Hz')
        self.strain_energy_fraction = strain_energy_fraction  #: U_element / U_mode (FE / measured), 0 = not stated
        self.k_element_N_per_mm = k_element_N_per_mm  #: parallel element stiffness along the mode
        self.k_metal_N_per_mm = k_metal_N_per_mm  #: metal path stiffness along the same deformation
        self.eta_low = eta_low  #: element loss factor band
        self.eta_high = eta_high
        self.eta_source = eta_source
        self.eta_mc_range_json = eta_mc_range_json  #: [lo, hi] % MC the band was measured over
        self.eta_temp_range_json = eta_temp_range_json  #: [lo, hi] C
        self.eta_metal_low = eta_metal_low
        self.eta_metal_high = eta_metal_high
        self.eta_metal_source = eta_metal_source
        self.target_eta = target_eta  #: loss factor the mode should reach (0 = report only)
        self.stress_amplitude_MPa = stress_amplitude_MPa  #: reversed-bending stress amplitude in the wood
        self.mor_MPa = mor_MPa  #: static bending strength of the wood element
        self.service_cycles = service_cycles  #: cycles over the service life (0 = not stated)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
