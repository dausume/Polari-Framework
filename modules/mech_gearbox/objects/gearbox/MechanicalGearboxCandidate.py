"""
@module mech_gearbox.objects.gearbox.MechanicalGearboxCandidate

Row class MechanicalGearboxCandidate of the mech_gearbox module, one class per file. Arc mdg. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearboxCandidate(treeObject):
    """ONE GEARBOX AS IT ANSWERS A LOAD, in the same shape whether it was published, drawn or sized by the search:
    ratio, stages, tooth margins, efficiency, diameter, length, mass, inertia at the input, and what is left out.
    Written by the mech-gearbox analyses when given a name to save under; never seeded, never hand-edited. A value
    nobody can give is null and named in gaps_json."""

    @treeObjectInit
    def __init__(self, name='', gearbox_ref='', space_ref='', status='unknown', ratio=None, stages_json='[]',
                 load_json='{}', check_json='{}', dims_json='{}', masses_json='{}', inertia_at_input_kg_m2=None,
                 materials_json='{}', gaps_json='[]', basis='', is_prior=False, provenance_id='', notes='',
                 manager=None):
        self.name = name
        #: MechanicalGearboxDefinition it answers for; '' = sized by a search.
        self.gearbox_ref = gearbox_ref
        #: MechanicalGearboxSpace the search looked in; '' = not from a search.
        self.space_ref = space_ref
        #: ok | not-met | refused | unknown.
        self.status = status
        self.ratio = ratio
        #: as MechanicalGearboxDefinition.stages_json.
        self.stages_json = stages_json
        #: {input_torque_nm, input_speed_rad_s, min_bending_margin, envelope}.
        self.load_json = load_json
        #: {output_torque_nm, efficiency, min_bending_margin, stages [...]}.
        self.check_json = check_json
        #: {outer_d_mm, length_mm, per stage, basis}.
        self.dims_json = dims_json
        #: {gears_kg, carriers_kg, total_kg, basis}.
        self.masses_json = masses_json
        self.inertia_at_input_kg_m2 = inertia_at_input_kg_m2
        #: {tooth_material, lubricant, standing}.
        self.materials_json = materials_json
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
