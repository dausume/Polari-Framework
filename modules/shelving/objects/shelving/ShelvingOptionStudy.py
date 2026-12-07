"""
@module shelving.objects.shelving.ShelvingOptionStudy

Row class ShelvingOptionStudy of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingOptionStudy(treeObject):
    """ONE OPTION STUDY OF ONE PANEL OF ONE DESIGN REVISION (mech-panel-option-study + mech-panel-hybrid-ladder). name =
    '<design row>:options:<panel>@r<revision>'. Its option and ladder results are ShelvingOptionResult rows naming it in
    study_ref."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', revision='', panel='', masses_kg_json='[]', capability='',
                 tiers_json='{}', best_printed='', best_printed_kg=-1.0, as_generated_kg=-1.0, rail_study_ref='',
                 result_refs_json='[]', words='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: sha256[:12] of the inputs and results
        self.revision = revision
        #: panel occurrence
        self.panel = panel
        #: JSON: the loads the sag is reported at
        self.masses_kg_json = masses_kg_json
        #: the capability the ladder's rail study used
        self.capability = capability
        #: JSON: counts per tier (printed, hybrid, non-printed; ranked / not evaluated)
        self.tiers_json = tiers_json
        #: key of the best all-printed option
        self.best_printed = best_printed
        #: its allowable
        self.best_printed_kg = best_printed_kg
        #: the as-generated panel allowable
        self.as_generated_kg = as_generated_kg
        #: the MechBeamStudy row the ladder used (mech keeps it)
        self.rail_study_ref = rail_study_ref
        #: JSON list of the ShelvingOptionResult names
        self.result_refs_json = result_refs_json
        #: one line
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
