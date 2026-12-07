"""@module mech.objects.extrusion.MechExtrusionParameter

One numeric control of an editable profile (cells across, cells up, length)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionParameter(treeObject):
    """One numeric control of an editable profile (cells across, cells up, length)."""

    @treeObjectInit
    def __init__(self, name='', profile_ref='', key='', label='', value=0.0, unit='', editable='no', manager=None):
        self.name = name  #: profile|key
        self.profile_ref = profile_ref  #: MechExtrusionProfile
        self.key = key  #: nx | ny | length_mm
        self.label = label  #: title
        self.value = value  #: current value
        self.unit = unit  #: unit
        self.editable = editable  #: 'yes' when the profile is editable
