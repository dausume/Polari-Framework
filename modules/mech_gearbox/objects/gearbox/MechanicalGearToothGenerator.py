"""
@module mech_gearbox.objects.gearbox.MechanicalGearToothGenerator

Row class MechanicalGearToothGenerator of the mech_gearbox module, one class per file. Arc mdg (Dustin 2026-12-28:
"generate multiple types of ... teeth using different ... teeth generators"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearToothGenerator(treeObject):
    """ONE WAY OF GENERATING A GEAR TOOTH: which function draws the gear, which function gives the tooth's thickness
    for the strength check, what it takes, and what it refuses. The gear generator, the gearbox check and the sizing
    search name a row of this class (tooth_generator) instead of holding one tooth shape in code, so a second way of
    cutting a tooth is a second row, and a way not built yet is a row that says so."""

    @treeObjectInit
    def __init__(self, name='', label='', tooth_kind='', applies_to_json='[]', member_ref='', profile_ref='', fit_ref='',
                 parameters_json='{}', refuses='', status='not-built', is_default=False, source='', gaps_json='[]',
                 basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mgt-<what>'.
        self.name = name
        self.label = label
        #: involute | cycloidal | ... the family of the tooth form.
        self.tooth_kind = tooth_kind
        #: which members it can make: ["external"], ["internal"] or both.
        self.applies_to_json = applies_to_json
        #: 'package.module:function' drawing one gear -> (member dict, None) or (None, why).
        self.member_ref = member_ref
        #: 'package.module:function' giving thickness against radius, as gears.custom.gear_strength rates it.
        self.profile_ref = profile_ref
        #: 'package.module:function' checking that a planetary stage of such teeth runs together.
        self.fit_ref = fit_ref
        #: {parameter: {default, meaning, basis}}: the knobs of this generator beyond teeth, module, shift and angle.
        self.parameters_json = parameters_json
        #: what it will not make, in words.
        self.refuses = refuses
        #: built | not-built.
        self.status = status
        #: the one used when none is named.
        self.is_default = is_default
        self.source = source
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
