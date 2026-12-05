"""
@cross-cutting
@module materialsScience.material_notes

orl-0 (OPEN_ROUTES_LOCALIZABILITY_PLAN §2.1d, D-orl-15): notes attached to a core material.

Dustin, 2026-12-04: "we should be capable of having notes attached to materials" — for materials only, for now.

A material can carry any number of notes. Each one is dated, authored, typed and cited, and none is ever deleted:
a replaced note is marked superseded and names its successor. The old single `notes` strings on
MaterialsScienceMaterial / MaterialSection / MaterialConstituent / MaterialPropertyValue stay as they are (standing
rule: no removal without a tested replacement).

  MaterialsScienceMaterial  name
   |- MaterialNote  '<material>:note:<n>'   optionally narrowed to one section, condition or grade

Read notes through materialsScience.material_view.notes(manager, ref, ...), which resolves aliases and module option
rows to the core material like every other material read.
"""

from objectTreeDecorators import treeObject, treeObjectInit

# What a note is. 'ruling' = a decision of Dustin's (cite the plan decision in related_refs_json).
NOTE_KINDS = ('ruling', 'warning', 'usage', 'process', 'sourcing', 'end-of-life', 'observation', 'open-question')

# Where a note's claim comes from (derive-or-cite). 'notebook' = Dustin's handwritten notes; 'ruling' = his decision.
NOTE_BASES = ('cited', 'measured', 'derived', 'ruling', 'notebook', 'undetermined')

NOTE_STATUSES = ('open', 'resolved', 'superseded')

# Order in which a reader should see notes: open warnings and rulings first.
KIND_ORDER = {k: i for i, k in enumerate(
    ('warning', 'ruling', 'open-question', 'usage', 'process', 'sourcing', 'end-of-life', 'observation'))}


class MaterialNote(treeObject):
    """One dated, authored note on a core material (optionally scoped to a section, condition or grade)."""

    @treeObjectInit
    def __init__(
        self,
        # '<material>:note:<n>' (stable id; never reused).
        name: str = '',
        # Core MaterialsScienceMaterial name the note is attached to.
        material_name: str = '',
        # Optional narrower scope: a material_vocabulary section ('magnetic', 'process', ...), '' = whole material.
        section: str = '',
        # Optional condition, as on MaterialSection ('stress-relieved', 'printed-XY', ...); '' = any.
        condition: str = '',
        # Optional grade within the material (e.g. 'non-oriented-0.35mm'); '' = every grade.
        grade: str = '',
        # NOTE_KINDS.
        kind: str = 'observation',
        # One plain-words line shown in tables.
        title: str = '',
        # The note itself, plain words.
        body: str = '',
        # Who wrote it ('dustin', 'claude', 'codex', a Keycloak sub ...).
        author: str = '',
        # ISO date written.
        created: str = '',
        # NOTE_BASES.
        basis: str = 'undetermined',
        # Citation text or URL ('' only when basis is undetermined).
        source: str = '',
        # JSON list of other rows / plan items it concerns, by name, e.g. ["D-orl-14", "RoutingDefinition:..."].
        related_refs_json: str = '[]',
        # NOTE_STATUSES.
        status: str = 'open',
        # Name of the note that replaces this one (status 'superseded').
        superseded_by: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.material_name = material_name
        self.section = section
        self.condition = condition
        self.grade = grade
        self.kind = kind
        self.title = title
        self.body = body
        self.author = author
        self.created = created
        self.basis = basis
        self.source = source
        self.related_refs_json = related_refs_json
        self.status = status
        self.superseded_by = superseded_by
        self.provenance_id = provenance_id
        self.notes = notes


def note_problems(row):
    """Plain-words problems with one note row (empty list = well formed). Used by the selftest and the seed check."""
    g = (lambda k, d='': row.get(k, d)) if isinstance(row, dict) else (lambda k, d='': getattr(row, k, d))
    out = []
    if not g('name') or not g('material_name'):
        out.append('name and material_name are required')
    if g('kind') not in NOTE_KINDS:
        out.append('kind %r not in %s' % (g('kind'), '/'.join(NOTE_KINDS)))
    if g('basis') not in NOTE_BASES:
        out.append('basis %r not in %s' % (g('basis'), '/'.join(NOTE_BASES)))
    if g('status') not in NOTE_STATUSES:
        out.append('status %r not in %s' % (g('status'), '/'.join(NOTE_STATUSES)))
    if g('basis') not in ('undetermined',) and not g('source'):
        out.append('basis %r needs a source' % g('basis'))
    if g('status') == 'superseded' and not g('superseded_by'):
        out.append('superseded note must name superseded_by')
    if not g('body'):
        out.append('body is empty')
    return out
