"""
@module magnetics.objects.magnetic_class.MagneticBehaviourClass
Row class MagneticBehaviourClass of the magnetics module: one class per file (design §7). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MagneticBehaviourClass(treeObject):
    """One magnetic behaviour class on one axis (arc mcl): ordering (dia / para / ferro / ferri / antiferro /
    superpara), coercivity (soft / semi-hard / hard) or conduction (conductor / resistive / insulator).
    Vocabularies and boundary knobs: magnetic_class._shared."""

    @treeObjectInit
    def __init__(self, name='', value='', axis='', display_name='', susceptibility_note='', ordering_temperature='',
                 description='', motor_use='', examples='', source='', is_prior=True, provenance_id='', notes='',
                 manager=None):
        from magnetics.objects.magnetic_class._shared import AXES
        if axis and (axis not in AXES or value not in AXES[axis]):
            raise ValueError('class %r not in axis %r vocabulary' % (value, axis))
        #: '<axis>:<value>' (values repeat across axes, e.g. not-applicable)
        self.name = name
        self.value = value
        self.axis = axis
        self.display_name = display_name
        self.susceptibility_note = susceptibility_note
        self.ordering_temperature = ordering_temperature
        self.description = description
        self.motor_use = motor_use
        self.examples = examples
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
