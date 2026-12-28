"""
@module mech_encoders.mech_encoders_basis

The INDEX of mech_encoders rows: classes live one-per-file under objects/encoder/; this file re-exports them.
"""
from mech_encoders.objects.encoder import (MechanicalEncoderDefinition, MechanicalEncoderSpace,  # noqa: F401
                                           MechanicalEncoderCandidate)

MECH_ENCODERS_CLASSES = [MechanicalEncoderDefinition, MechanicalEncoderSpace, MechanicalEncoderCandidate]
