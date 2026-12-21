"""
@module motors.objects.motor_card.MotorBaseSource
Row class MotorBaseSource of the motors module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit

#: the only three ways a third-party source may be a base (source-licence rule, D-msj-1)
SOURCE_BASES = ('open-licence', 'expired-patent', 'public-domain')


class MotorBaseSource(treeObject):
    """One open or expired-patent source used as a BASE for a motor kind (arc srf, Dustin 2026-12-21: "reference open
    source or expired patents for each of them to use as a base and be downloaded first"). It hangs under a force
    principle and a kind; flux_path repeats the kind's split (radial / axial ...) or names a material / part topic.

    basis is one of SOURCE_BASES. open-licence carries the licence read from the source's own licence file;
    expired-patent carries the patent number, priority date and anticipated full-term expiry (a one-time status check
    is still owed before commercial use, D-msj-1); public-domain carries the reason. local_path is relative to the
    mech-app checkout (incoming/motor-bases/...), empty when not downloaded."""

    @treeObjectInit
    def __init__(self, name='', title='', principle='', motor_kinds='', flux_path='', topic='', basis='', licence='',
                 patent_number='', priority_date='', expiry_date='', url='', local_path='', gives='', materials='',
                 parts='', caveats='', is_prior=True, provenance_id='', notes='', manager=None):
        if basis and basis not in SOURCE_BASES:
            raise ValueError('basis %r not in %s' % (basis, SOURCE_BASES))
        self.name = name
        self.title = title
        #: a MotorForcePrincipleDefinition name, or '' for a shared material / part source
        self.principle = principle
        #: comma-separated MotorKindDefinition names it is a base for
        self.motor_kinds = motor_kinds
        self.flux_path = flux_path
        #: what part of the machine it covers: design, drive, model, material, part, process
        self.topic = topic
        self.basis = basis
        self.licence = licence
        self.patent_number = patent_number
        self.priority_date = priority_date
        self.expiry_date = expiry_date
        self.url = url
        self.local_path = local_path
        #: what it gives us (geometry, winding, drive, FEM model, build notes ...)
        self.gives = gives
        self.materials = materials
        self.parts = parts
        self.caveats = caveats
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
