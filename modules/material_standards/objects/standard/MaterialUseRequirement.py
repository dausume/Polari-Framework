"""
@module material_standards.objects.standard.MaterialUseRequirement

Row class MaterialUseRequirement of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseRequirement(treeObject):
    """What it is: ONE THING AN EDITION ASKS OF A MATERIAL IN A CONTEXT, in a checkable form.

    `applies_json` picks the materials: {"materials": [...], "tags": [...], "categories": [...]} (any match).
    `check_kind` (CHECK_KINDS) with `target` and `limit` / `unit`:
      composition-min/max  target = element symbol, limit in mass %       (reads massFraction:<element>)
      property-min/max     target = a material_vocabulary property          (reads the material's value)
      use-max/min          target = a use condition key (temperature_c)     (compares the part's stated use)
      declaration          a supplier / test declaration must be on file   (MaterialUseEvidence)
      listed / prohibited  the material must / must not be on `list_json`
      process              a step the part's process must include (verdict: needs-review)
      qualitative          a wording judgement (verdict: needs-review)
    `exemption` is the standard's own carve-out, shown with the verdict. `wording` says quoted or paraphrased, and
    `edition_ref` is the edition the wording was READ from."""

    @treeObjectInit
    def __init__(self, name: str = '', edition_ref: str = '', context_ref: str = '', clause: str = '',
                 applies_json: str = '{}', check_kind: str = '', target: str = '', limit: float = 0.0,
                 unit: str = '', list_json: str = '[]', exemption: str = '', requirement: str = '',
                 wording: str = 'paraphrased', basis: str = 'cited', source: str = '', confirm_in_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: '<standard>:<short>', e.g. 'nsf-ansi-51:food-zone-stainless-cr'
        self.edition_ref = edition_ref      #: the edition the wording was read from
        self.context_ref = context_ref      #: MaterialUseContext it applies in (and every context implying it)
        self.clause = clause                #: section / clause number as printed ('' = not established)
        self.applies_json = applies_json
        self.check_kind = check_kind
        self.target = target
        self.limit = limit
        self.unit = unit
        self.list_json = list_json
        self.exemption = exemption
        self.requirement = requirement      #: the requirement in words
        self.wording = wording              #: WORDING
        self.basis = basis
        self.source = source
        self.confirm_in_ref = confirm_in_ref  #: a newer edition to confirm the wording against ('' = read edition is current)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
