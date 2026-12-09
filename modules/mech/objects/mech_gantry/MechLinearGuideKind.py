"""
@module mech.objects.mech_gantry.MechLinearGuideKind
Row class MechLinearGuideKind of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLinearGuideKind(treeObject):
    """A kind of MECHANICAL LINEAR GUIDE (arc mgt): what constrains a carriage to one axis (profile rail, round
    rod + bushing, V-wheels on extrusion, plain slide, drawer slide). Names 'mech-guide:<kind>';
    part_family_refs_json names the mech catalogue families; gaps_json states what is missing."""

    @treeObjectInit
    def __init__(self, name='', display_name='', mech_guide_contact='', part_family_refs_json='[]', precision_note='',
                 stiffness_note='', gaps_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        from mech.objects.mech_gantry._shared import MECH_GUIDE_CONTACTS
        if mech_guide_contact and mech_guide_contact not in MECH_GUIDE_CONTACTS:
            raise ValueError('mech_guide_contact %r not in %s' % (mech_guide_contact, MECH_GUIDE_CONTACTS))
        self.name = name
        self.display_name = display_name
        self.mech_guide_contact = mech_guide_contact
        self.part_family_refs_json = part_family_refs_json
        self.precision_note = precision_note
        self.stiffness_note = stiffness_note
        self.gaps_json = gaps_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
