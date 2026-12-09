"""
@cross-cutting
@module materialsScience.material_feedstocks

orl-feed (OPEN_ROUTES_LOCALIZABILITY_PLAN §2.4b, D-orl-16; Dustin 2026-12-08 "go ahead on building that out first"):
a MATERIAL FEEDSTOCK is one core material in one prepared form - what is bought, made, priced and fed to a process.

  MaterialsScienceMaterial  'pla'
   |- MaterialFeedstock  'pla@filament'           (aliases: filament-pla, pla-filament)
   |- MaterialFeedstock  'copper@magnet-wire'     (aliases: magnet-wire-copper, opt-copper-magnet-wire)

Why a row: modules name feedstocks, not materials, each in its own words (supplychain 'filament-pla', casting
'pla-filament', magnetics 'magnetite-powder-def'). Those names go in `aliases_json`, each one STATED by the row that
uses it (a price row, a casting feedstock with material_ref, a powder definition) - never guessed - so a price or a
process row joins its material through the feedstock.

The module feedstock rows (casting MasterFeedstockDefinition, waxprint WaxFeedstockDefinition, magnetics
MagneticPowderDefinition) stay as they are (no removal without a tested replacement); the feedstock names them.
Routes that MAKE a feedstock from other feedstocks (raw / recycled / commercial-feedstock origins, the machines per
step) come next (D-orl-17, D-orl-20); this row is what they take in and put out.

Read through materialsScience.material_view.feedstocks(manager, ref) / feedstock(manager, ref).
"""

from objectTreeDecorators import treeObject, treeObjectInit

#: prepared forms (the word after '@'); a new form is added here, not typed free
FEEDSTOCK_FORMS = ('filament', 'pellet', 'flake', 'powder', 'granule', 'sheet', 'foil', 'plate', 'bar', 'rod',
                   'wire', 'magnet-wire', 'block', 'ingot', 'wafer', 'resin', 'solution', 'liquid', 'scrap', 'fibre',
                   'fabric')
#: where the feedstock's identity / values come from (derive-or-cite); 'ruling' = Dustin's stated plan
FEEDSTOCK_BASES = ('cited', 'measured', 'derived', 'ruling', 'undetermined')


class MaterialFeedstock(treeObject):
    """One core material in one prepared form (a feedstock), with the names other modules already use for it."""

    @treeObjectInit
    def __init__(
        self,
        # '<material>@<form>' or '<material>@<form>-<spec>' (spec only when a row states it, e.g. a thickness).
        name: str = '',
        display_name: str = '',
        # The core MaterialsScienceMaterial name.
        material_name: str = '',
        # FEEDSTOCK_FORMS.
        form: str = '',
        # Cited form parameters only: {"diameter_mm": ..., "thickness_mm": ..., "awg": ..., "particle_um": ...}.
        form_params_json: str = '{}',
        # Material condition as delivered ('annealed', 'enamelled', 'undoped' ...), '' = unstated.
        condition: str = '',
        # Names other rows use for THIS feedstock (supply item_ref, module feedstock rows); each stated in `source`.
        aliases_json: str = '[]',
        # FEEDSTOCK_BASES.
        basis: str = 'cited',
        # Where each alias / value is stated (row names, files, Dustin's words for 'ruling').
        source: str = '',
        is_prior: bool = True,
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.material_name = material_name
        self.form = form
        self.form_params_json = form_params_json
        self.condition = condition
        self.aliases_json = aliases_json
        self.basis = basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def feedstock_problems(row, material_names=None):
    """-> [str]: what is wrong with one feedstock row (dict or object); [] = fine."""
    g = (lambda k: row.get(k)) if isinstance(row, dict) else (lambda k: getattr(row, k, None))
    out = []
    name, mat, form = g('name') or '', g('material_name') or '', g('form') or ''
    if form not in FEEDSTOCK_FORMS:
        out.append('form %r not in FEEDSTOCK_FORMS' % form)
    if not (name == '%s@%s' % (mat, form) or name.startswith('%s@%s-' % (mat, form))):
        out.append('name %r is not <material>@<form>[-spec] for %s / %s' % (name, mat, form))
    if material_names is not None and mat not in material_names:
        out.append('material %r is not a core material' % mat)
    if (g('basis') or '') not in FEEDSTOCK_BASES:
        out.append('basis %r unknown' % g('basis'))
    if g('basis') != 'undetermined' and not (g('source') or '').strip():
        out.append('no source for basis %r' % g('basis'))
    import json
    try:
        al = json.loads(g('aliases_json') or '[]')
        if not isinstance(al, list):
            out.append('aliases_json is not a list')
    except ValueError:
        out.append('aliases_json is not JSON')
    return out
