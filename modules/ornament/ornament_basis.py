"""
@module ornament.ornament_basis

The INDEX of ornament rows: classes live one-per-file under objects/ornament/; this file re-exports them.
"""
from ornament.objects.ornament import OrnamentLicence, OrnamentSource, OrnamentTheme, OrnamentPattern, OrnamentPartDimensions  # noqa: F401

ORNAMENT_CLASSES = [OrnamentLicence, OrnamentSource, OrnamentTheme, OrnamentPattern, OrnamentPartDimensions]
