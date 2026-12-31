"""
@module maker_kits.objects.kit.KitBenchArm

Row class KitBenchArm of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitBenchArm(treeObject):
    """AN ARM AS A BENCH FEELS IT: weight, reach, how hard it jolts and presses, and what it lifts. The arm itself is its MechArmBuild."""

    @treeObjectInit
    def __init__(self, name='', build_ref='', is_default=False, lifts_kg=0.0, kg=0.0, moving_kg=0.0, reach_mm=0.0, held_kg=0.0, jolt_n=0.0, jam_n=0.0, motors='', not_yet='', basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: MechArmBuild (mech_pulleys)
        self.build_ref = build_ref
        #: taken when no arm is named
        self.is_default = is_default
        #: held in its worst pose with margin 1.3 (mech-arm-suite), or stated by its maker
        self.lifts_kg = lifts_kg
        #: whole weight
        self.kg = kg
        self.moving_kg = moving_kg
        self.reach_mm = reach_mm
        #: load the bench is reckoned with
        self.held_kg = held_kg
        #: hardest jolt at full reach
        self.jolt_n = jolt_n
        #: lasting push at full reach when stuck
        self.jam_n = jam_n
        self.motors = motors
        #: why this arm is not to be built as it is; empty = nothing against it
        self.not_yet = not_yet
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
