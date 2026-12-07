"""A configurable hydroponic use of a parametric vessel and its mechanical parts."""

from objectTreeDecorators import treeObject, treeObjectInit


class PotFlowVariant(treeObject):
    @treeObjectInit
    def __init__(
        self,
        name="",
        display_name="",
        pot_name="demo-herb-pot",
        root_feed="wick",
        interfaces_json='["manual"]',
        size_scale=1.0,
        inlet_fraction=0.12,
        outlet_fraction=0.17,
        wick_diameter_mm=10.0,
        mesh_aperture_mm=0.30,
        manager=None,
        cover_scope="rim",
    ):
        self.cover_scope = cover_scope
        self.name = name
        self.display_name = display_name
        self.pot_name = pot_name
        self.root_feed = root_feed
        self.interfaces_json = interfaces_json
        self.size_scale = size_scale
        self.inlet_fraction = inlet_fraction
        self.outlet_fraction = outlet_fraction
        self.wick_diameter_mm = wick_diameter_mm
        self.mesh_aperture_mm = mesh_aperture_mm
