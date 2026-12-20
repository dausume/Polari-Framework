"""@module mech.objects.catalog.MechFastenerPreference

Which screw family a kind of joint uses, as a row (arc gdt-18b, 2026-12-19). Before this the family was written in the
builders' code; now a builder asks for the row of its joint kind and falls back to the row of joint kind 'default'."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFastenerPreference(treeObject):
    """The screw (or, by part_role, nut or washer) family one kind of joint uses. A builder asks by joint kind ('bracket-to-slot', 'corner-cube',
    'panel-to-rail', 'beam-splice', 'unit-joint', 'foot'); with no row for that kind the row of kind 'default'
    answers. A builder's own screw_family parameter overrides the row for one assembly. The family must be a
    MechPartFamily whose head-seat interface states a seat the joint can take (flat, countersunk-90)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', joint_kind='default', screw_family_ref='', reason='',
                 part_role='screw',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name  #: 'mech-fastener:<joint_kind>'
        self.display_name = display_name  #: title
        self.joint_kind = joint_kind  #: the kind of joint this row answers for; 'default' answers for the rest
        self.screw_family_ref = screw_family_ref  #: a MechPartFamily name ('iso7380-1', 'iso4762', 'iso4017')
        self.reason = reason  #: why this family, in plain words
        #: which fastener of the joint the row answers for: 'screw' | 'nut' | 'washer'. screw_family_ref then names a
        #: family of that kind (the field keeps its first name; arc gdt-18c)
        self.part_role = part_role
        self.is_prior = is_prior  #: True = seeded starting choice, not a decision someone made for a project
        self.provenance_id = provenance_id  #: slice that seeded the row
        self.notes = notes
