"""
@module motors.objects.drive_unit.MechanicalMotorCandidate

Row class MechanicalMotorCandidate of the motors module, one class per file. Arc mdg (mdg-1, Dustin 2026-12-27:
"independent engines for the 3"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorCandidate(treeObject):
    """ONE MOTOR AS THE MOTOR ENGINE ANSWERS, in the same shape whatever its family, so a drive can be put together
    without knowing which family it holds. Written by the analysis motors-engine-motor when it is given a name to save
    under; never seeded, never hand-edited. A value the family's model cannot give is null and named in gaps_json."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', patch_json='{}', request_ref='', topology='', model_ref='', detail='',
                 status='unknown', conditions_json='{}', dims_json='{}', masses_json='{}', rotor_inertia_kg_m2=None,
                 materials_json='{}', winding_json='{}', limits_json='{}', curve_json='[]', gaps_json='[]', basis='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        #: MotorDesignDefinition it starts from.
        self.design_ref = design_ref
        #: design params changed from that row, as a MotorVariantAxis option patch.
        self.patch_json = patch_json
        #: MechanicalDriveRequest it was made for; '' = none.
        self.request_ref = request_ref
        self.topology = topology
        self.model_ref = model_ref
        #: card (analytic, copper heat only) | field (2-D field, steel loss counted).
        self.detail = detail
        #: ok | bound | refused | unknown.
        self.status = status
        #: {cooling, bus_v, limit_c, ambient_c, case_d_mm, case_l_mm}: the answer holds for these only.
        self.conditions_json = conditions_json
        #: {outer_d_mm, bore_d_mm, active_length_mm, length_over_end_turns_mm, end_turn_basis}.
        self.dims_json = dims_json
        #: {stator_steel_kg, copper_kg, magnet_kg, rotor_steel_kg, active_kg, basis}.
        self.masses_json = masses_json
        self.rotor_inertia_kg_m2 = rotor_inertia_kg_m2
        #: {magnet, conductor, stator, reference_only, ...}.
        self.materials_json = materials_json
        #: {turns_per_coil, coils, pole_pairs, phases, copper_share, r_ph_20c_ohm, l_ph_h, kt_nm_a_peak, basis}.
        self.winding_json = winding_json
        #: {driver_i_max_a_peak, rated_speed_rad_s, no_load_speed_rad_s, voltage_peak_v, demag_margin, demag_area_share}.
        self.limits_json = limits_json
        #: [{speed_rad_s, continuous_torque_nm, limited_by, current_a_peak, heat_w {copper, stator_steel, rotor},
        #:   efficiency, peak_torque_nm}], standstill to no-load; limited_by = heat | driver | voltage.
        self.curve_json = curve_json
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
