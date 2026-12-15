"""
@module motors.objects.motor_variant.MotorVariantRun

Row class MotorVariantRun of the motors module, one class per file. Arc mrg (mrg-3v). The class docstring below is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorVariantRun(treeObject):
    """ONE EVALUATED COMBINATION of variant-axis options on a base motor design: the resolved params, the card's
    headline results, and its status. Every combination of a sweep keeps its row: status 'unknown' (an input is not
    cited), 'refused' (the model refuses it, with the reason) or 'error' stay visible next to the 'ok' ones. An 'ok'
    run also writes its MotorModelEntry card (model_entry_ref) so drive sizing can choose among all variants."""

    @treeObjectInit
    def __init__(self, name='', base_design_ref='', sweep_ref='', axis_values_json='{}', variant_code='',
                 params_json='{}', status='ok', reason='', holding_torque_nm=0.0, rated_current_a=0.0,
                 allowed_loss_w=0.0, fan_failed_current_a=-1.0, peak_power_w=0.0, peak_power_rps=0.0,
                 valid_speed_max_rps=0.0, limiting_edge='', mass_kg=0.0, availability='', results_json='{}',
                 model_entry_ref='', provenance_id='', notes='', loss_basis='', manager=None):
        #: 'axfv-<base>-<variant code>'.
        #: what the loss total rests on: complete | extrapolated (a term past its fit domain) | lower-bound (a term
        #: missing). Only complete runs may dominate others (review 2026-12-15 item 4).
        self.loss_basis = loss_basis
        self.name = name
        #: MotorDesignDefinition the variant patches.
        self.base_design_ref = base_design_ref
        #: Free label of the sweep that produced it (analysis call), for grouping.
        self.sweep_ref = sweep_ref
        #: {axis_key: option value}.
        self.axis_values_json = axis_values_json
        #: Compact code of the option choices, e.g. 'pot=aln-epoxy-52.frm=aln.cool=fins-fan.sheet=0.25'.
        self.variant_code = variant_code
        #: The resolved design params (base deep-merged with every option patch).
        self.params_json = params_json
        #: _shared.RUN_STATUS
        self.status = status
        #: Why not ok (the refusal or the unknown input), '' when ok.
        self.reason = reason
        self.holding_torque_nm = holding_torque_nm
        self.rated_current_a = rated_current_a
        #: Allowed loss (W) from the thermal model at the winding limit.
        self.allowed_loss_w = allowed_loss_w
        #: Rated current with the fan stopped (-1 = no fan in this variant).
        self.fan_failed_current_a = fan_failed_current_a
        #: Highest shaft power on the card curve, and the speed it occurs at.
        self.peak_power_w = peak_power_w
        self.peak_power_rps = peak_power_rps
        self.valid_speed_max_rps = valid_speed_max_rps
        #: The regime edge that ends the curve.
        self.limiting_edge = limiting_edge
        self.mass_kg = mass_kg
        #: The least-open availability among the chosen options (_shared.AVAILABILITY order of concern).
        self.availability = availability
        #: Fuller card extract: curve, thermal breakdown, steel, gaps.
        self.results_json = results_json
        #: MotorModelEntry written for this variant ('' unless ok and written).
        self.model_entry_ref = model_entry_ref
        self.provenance_id = provenance_id
        self.notes = notes
