"""
@module buildings_ground.buildings_ground_basis

The INDEX of buildings_ground rows (arc bld, slice bld-7).

@consumers buildings_ground.buildings_ground_seed, polariServer
"""
from buildings_ground.objects.ground import GroundProof  # noqa: F401

BUILDINGS_GROUND_CLASSES = [GroundProof]
