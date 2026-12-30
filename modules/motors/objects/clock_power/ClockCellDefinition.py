"""
@module motors.objects.clock_power.ClockCellDefinition
Row class ClockCellDefinition of the motors module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ClockCellDefinition(treeObject):
    """One battery cell a clock runs from DIRECTLY (no regulator), with the values a battery-life and a supply-corner
    calculation need. Every number is from the maker's datasheet named in source_json (document, where); a value the
    datasheet does not state is -1, never a guess. The closed-circuit range (ccv_low_v..ccv_high_v) is the supply
    the coil drive sees under load and becomes the campaign's supply corners; the capacity range is what the maker
    states over temperature and load, so a life is reported at both ends.

    Licence: maker datasheet values are cited facts for a bought consumable with no open alternative (source licence
    rule D-mbl-7 class); the PDFs are kept under ~/mech-app/incoming/clock-electronics (keep-sources rule)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', chemistry='', form='', rechargeable=False, ocv_v=-1.0,
                 ccv_low_v=-1.0, ccv_high_v=-1.0, cutoff_v=-1.0, capacity_mah=-1.0, capacity_rate_ma=-1.0,
                 capacity_low_mah=-1.0, capacity_high_mah=-1.0, max_continuous_ma=-1.0, max_pulse_ma=-1.0,
                 max_pulse_s=-1.0, self_discharge_frac_per_year=-1.0, operating_low_c=-999.0,
                 operating_high_c=-999.0, mass_g=-1.0, source_json='{}', basis_json='{}', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.chemistry = chemistry
        #: size / format, e.g. AA (14505)
        self.form = form
        self.rechargeable = rechargeable
        self.ocv_v = ocv_v
        #: closed-circuit voltage range under load, V (the supply corners)
        self.ccv_low_v = ccv_low_v
        self.ccv_high_v = ccv_high_v
        #: the end voltage the nominal capacity is stated to
        self.cutoff_v = cutoff_v
        #: nominal capacity at capacity_rate_ma, mAh
        self.capacity_mah = capacity_mah
        self.capacity_rate_ma = capacity_rate_ma
        #: the maker's capacity range over temperature and load, mAh
        self.capacity_low_mah = capacity_low_mah
        self.capacity_high_mah = capacity_high_mah
        self.max_continuous_ma = max_continuous_ma
        self.max_pulse_ma = max_pulse_ma
        self.max_pulse_s = max_pulse_s
        #: an upper bound when the maker states "less than"
        self.self_discharge_frac_per_year = self_discharge_frac_per_year
        self.operating_low_c = operating_low_c
        self.operating_high_c = operating_high_c
        self.mass_g = mass_g
        #: {document, where, maker, part, fetched, url}
        self.source_json = source_json
        #: per value: cited | derived | knob, with the quote or the arithmetic
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
