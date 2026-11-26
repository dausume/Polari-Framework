"""
@module mechanical.mechanical_app_basis

The Mechanical assembly app's own rows (re-exported for the manifest's `classes`). They are RESULTS: written by the
app's two engines (custom/app_engine: mechanical-refresh-app, mechanical-check-design) and read by /display/mechanical
through the generic CRUDE tables, so the page needs no custom door.
"""
from mechanical.objects.app.MechAppPiece import MechAppPiece
from mechanical.objects.app.MechAppEngine import MechAppEngine
from mechanical.objects.app.MechDesignSummary import MechDesignSummary
from mechanical.objects.app.MechDesignCheck import MechDesignCheck
from mechanical.objects.app.MechDesignStep import MechDesignStep
from mechanical.objects.app.MechDesignFreedom import MechDesignFreedom

MECHANICAL_APP_CLASSES = (MechAppPiece, MechAppEngine, MechDesignSummary, MechDesignCheck, MechDesignStep,
                          MechDesignFreedom)
