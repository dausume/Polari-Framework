"""
@module gears.objects.gear.GearRatingBasis

Row class GearRatingBasis of the gears module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class GearRatingBasis(treeObject):
    """WHAT A GEAR CHECK IS RATED AGAINST: a tooth material (elastic constants, a bending fatigue limit at a stated
    stress ratio) or a lubricant (viscosity). Each value carries its source, and `standing` says how far it applies:
    cited (that material), proxy (a similar one, measured), knob (an assumption to vary). A missing value stays
    missing: the check then reports the stress and no margin."""

    @treeObjectInit
    def __init__(self, name='', display_name='', kind='tooth-material', props_json='{}', standing='knob',
                 source='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: 'tooth-material' | 'lubricant'
        self.kind = kind
        #: tooth-material: {e_mpa, nu, bending_fatigue_limit_mpa, stress_ratio, cycles}; lubricant: {viscosity_cp}
        self.props_json = props_json
        #: 'cited' | 'proxy' | 'knob'
        self.standing = standing
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
