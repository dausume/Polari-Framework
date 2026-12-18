"""
@module buildings_structure.buildings_structure_basis

The INDEX of buildings_structure rows (arc bld, slice bld-6).

@consumers buildings_structure.buildings_structure_seed, buildings_homes (member cases, when this module is on), polariServer
"""
from buildings_structure.objects.structure import StructureMemberCase, StructureProof  # noqa: F401

BUILDINGS_STRUCTURE_CLASSES = [StructureProof, StructureMemberCase]
