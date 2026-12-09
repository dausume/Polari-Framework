"""
@module magnetics.objects.magnetic_class.MagneticCompositeRule
Row class MagneticCompositeRule of the magnetics module: one class per file (design §7). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MagneticCompositeRule(treeObject):
    """What happens when two ordering classes are composited (arc mcl): coupling scale, what the composite
    TUNES, the effective-property rule, process hazards and a default verdict. Compositing does not amplify
    beyond the constituents: permeability lies within the Hashin-Shtrikman bounds, saturation is the volume
    average."""

    @treeObjectInit
    def __init__(self, name='', class_a='', class_b='', coupling_scale='', tunes_json='[]', effective_rule='',
                 process_hazards='', default_verdict='conditional', description='', source='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.class_a = class_a
        self.class_b = class_b
        self.coupling_scale = coupling_scale
        self.tunes_json = tunes_json
        self.effective_rule = effective_rule
        self.process_hazards = process_hazards
        self.default_verdict = default_verdict
        self.description = description
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
