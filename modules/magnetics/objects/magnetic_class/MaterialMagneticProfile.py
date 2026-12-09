"""
@module magnetics.objects.magnetic_class.MaterialMagneticProfile
Row class MaterialMagneticProfile of the magnetics module: one class per file (design §7). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialMagneticProfile(treeObject):
    """Which magnetic ORDERING a magnetics MagneticMaterialOption's material has, and its ordering temperature
    (Curie / Neel) with basis and source (arc mcl). Coercivity and conduction classes are NOT stored: they are
    derived from the option's h_c and sigma so they cannot drift. A composite option names its active phase and
    matrix ordering."""

    @treeObjectInit
    def __init__(self, name='', option_ref='', material_name='', ordering='', active_phase_ordering='', matrix_ordering='',
                 ordering_source='', ordering_temp_kind='', ordering_temp_c=-1.0, ordering_temp_basis='undetermined',
                 ordering_temp_source='', anisotropy='', alignment='',
                 microstructure='', functional_json='[]', mechanism='', is_prior=True, provenance_id='', notes='', manager=None):
        from magnetics.objects.magnetic_class._shared import ORDERING
        from magnetics.objects.magnetic_class._shared import AXES
        import json as _json
        for v in (ordering, active_phase_ordering, matrix_ordering):
            if v and v not in ORDERING:
                raise ValueError('ordering %r not in %s' % (v, ORDERING))
        for axis, v in (('anisotropy', anisotropy), ('alignment', alignment), ('microstructure', microstructure),
                        ('mechanism', mechanism)):
            if v and v not in AXES[axis]:
                raise ValueError('%s %r not in %s' % (axis, v, AXES[axis]))
        for v in _json.loads(functional_json or '[]'):
            if v not in AXES['functional']:
                raise ValueError('functional effect %r not in %s' % (v, AXES['functional']))
        self.name = name
        #: the MagneticMaterialOption; '' for a REFERENCE profile (a cited example material with no option yet)
        self.option_ref = option_ref
        self.material_name = material_name
        self.ordering = ordering
        self.active_phase_ordering = active_phase_ordering
        self.matrix_ordering = matrix_ordering
        self.ordering_source = ordering_source
        #: Curie | Neel | freezing | blocking | critical (Tc) | helical ordering
        self.ordering_temp_kind = ordering_temp_kind
        self.ordering_temp_c = ordering_temp_c
        self.ordering_temp_basis = ordering_temp_basis
        self.ordering_temp_source = ordering_temp_source
        self.anisotropy = anisotropy
        self.alignment = alignment
        self.microstructure = microstructure
        #: JSON list of coupled functional effects (FUNCTIONAL vocabulary)
        self.functional_json = functional_json
        #: the weak-response mechanism for non-ordered materials (MECHANISM vocabulary)
        self.mechanism = mechanism
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
