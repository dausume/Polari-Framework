"""
@module maker_kits.objects.kit.KitSheetMaterial

Row class KitSheetMaterial of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitSheetMaterial(treeObject):
    """A SHEET MATERIAL THE SHOP BUILDS STORAGE FROM: the thicknesses held, its price, what it bears and the largest piece our tools take. kit-storage-search reads every row; a new material is a new row."""

    @treeObjectInit
    def __init__(self, name='', floors_mm_json='[]', wall_mm=0.0, usd_m2_mm=0.0, rho=0.0, plan_mpa=0.0, e_mpa=0.0, years=1.0, blank_mm_json='[]', body_json='null', grain='', basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: JSON: thicknesses held
        self.floors_mm_json = floors_mm_json
        self.wall_mm = wall_mm
        #: a square metre of one millimetre, waste included
        self.usd_m2_mm = usd_m2_mm
        #: kg/m3
        self.rho = rho
        #: planning stress
        self.plan_mpa = plan_mpa
        #: stiffness along the grain
        self.e_mpa = e_mpa
        #: share of the stiffness left after years
        self.years = years
        #: JSON: largest piece
        self.blank_mm_json = blank_mm_json
        #: JSON: largest cabinet body in one piece on the laser; null = no such limit
        self.body_json = body_json
        self.grain = grain
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
