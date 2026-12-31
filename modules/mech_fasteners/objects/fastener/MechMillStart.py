"""
@module mech_fasteners.objects.fastener.MechMillStart

Row class MechMillStart of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechMillStart(treeObject):
    """WHERE TO BEGIN WHEN MILLING: one line of a published table, as it stands there: material, cutter, spindle speed, feed, how wide and deep a cut, on what sort of machine. A beginning to be tried on scrap,
    never a rating. mech-mill-start carries it over to another cutter, spindle or kind of cut and says what it took along."""

    @treeObjectInit
    def __init__(self, name='', material_kind='', cutter_mm=None, flutes=None, rpm=None, feed_low_mm_min=None, feed_high_mm_min=None, wide_low_share=None, wide_high_share=None, deep_mm=None, slot_deep_share=None, slot_basis='', cooling='', machine='', source='', licence='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: aluminium | low carbon steel
        self.material_kind = material_kind
        self.cutter_mm = cutter_mm
        self.flutes = flutes
        self.rpm = rpm
        self.feed_low_mm_min = feed_low_mm_min
        #: None where the table says only 'as fast as the machine goes'
        self.feed_high_mm_min = feed_high_mm_min
        #: width of the cut as a share of the cutter
        self.wide_low_share = wide_low_share
        self.wide_high_share = wide_high_share
        self.deep_mm = deep_mm
        #: how deep a full slot goes in one pass, as a share of the cutter; the tables held give none, so it is chosen and slot_basis says so
        self.slot_deep_share = slot_deep_share
        self.slot_basis = slot_basis
        self.cooling = cooling
        self.machine = machine
        self.source = source
        self.licence = licence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
