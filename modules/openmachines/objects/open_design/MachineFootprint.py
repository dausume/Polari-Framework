"""
@module openmachines.objects.open_design.MachineFootprint

Row class MachineFootprint of the openmachines module (arc mpm, mpm-5).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineFootprint(treeObject):
    """What it is: HOW MANY BYTES SOMETHING TAKES STORED AS REFERENCES, against the alternatives, computed from the
    seeded rows (mpm-5). Bytes are the compact sorted JSON of each row as seeded: a proxy for storage that is
    the same for every row, not a database page count.

    scope 'machine': a decomposed machine (its BOM lines, unique parts, sharing, its references vs one flat row per
    BOM line vs its CAD files in the store). scope 'module-group': a shared module stored once vs copied into every
    machine that uses it. scope 'class': where a stored class's bytes go, field by field, and what interning its
    repeated source URLs would leave."""

    @treeObjectInit
    def __init__(self, name: str = '', scope: str = '', subject_ref: str = '', rows: int = 0, bytes: int = 0,
                 bom_lines: int = 0, unique_parts: int = 0, parts_shared: int = 0, stocks: int = 0,
                 stocks_shared: int = 0, parts_with_recipe: int = 0, flat_bytes: int = 0, cad_files: int = 0,
                 cad_bytes: int = 0, cad_basis: str = '', users: int = 0, copied_bytes: int = 0,
                 field_bytes_json: str = '{}', distinct_sources: int = 0, source_bytes: int = 0,
                 interned_bytes: int = 0, is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name                    #: 'mfp:<scope>:<subject>'
        self.scope = scope                  #: machine | module-group | class
        self.subject_ref = subject_ref      #: OpenDesignProject / MachineModuleGroup / class name
        self.rows = rows                    #: rows counted
        self.bytes = bytes                  #: as stored: references (machine: uses + its share of parts and stocks)
        self.bom_lines = bom_lines
        self.unique_parts = unique_parts
        self.parts_shared = parts_shared    #: parts also used by another machine
        self.stocks = stocks
        self.stocks_shared = stocks_shared  #: stock sections also used by another machine
        self.parts_with_recipe = parts_with_recipe
        self.flat_bytes = flat_bytes        #: one row per BOM line with its part and stock copied in
        self.cad_files = cad_files          #: OpenDesignFile rows of the project with a measured size
        self.cad_bytes = cad_bytes
        self.cad_basis = cad_basis
        self.users = users                  #: module-group: machines that use it (achieved / design / target)
        self.copied_bytes = copied_bytes    #: module-group: if every user stored its own copy
        self.field_bytes_json = field_bytes_json  #: class: {field: bytes}
        self.distinct_sources = distinct_sources  #: class: distinct source URLs
        self.source_bytes = source_bytes    #: class: bytes spent on the source field
        self.interned_bytes = interned_bytes  #: class: bytes if each source were a short ref to one source row
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
