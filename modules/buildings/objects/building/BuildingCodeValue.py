"""
@module buildings.objects.building.BuildingCodeValue

Row class BuildingCodeValue of the buildings module (arc bld, slice bld-5).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class BuildingCodeValue(treeObject):
    """What it is: ONE VALUE A BUILDING CODE PRINTS: a least live load for a use, a deflection limit for a kind of
    member, or the longest span a table allows for one size, spacing, species group and grade.
    Related concepts: BuildingSource (the code and edition it was read from). Codes are held side by side; a row says
    what one edition prints and never which edition governs a site.
    How it is measured or derived: read from the code's table, with the cell as printed kept in `as_printed` and
    `printed_unit`. `value` is the same figure in the suite's unit (kPa, mm, or a bare span/deflection ratio), turned
    with the code's own stated factor, which `conversion_quote` holds. `conditions_json` holds what the cell depends on
    (size, spacing, species group, grade, dead load, live load), each in the code's words and in mm or kPa."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_ref: str = '',
                 clause: str = '',
                 subject: str = '',
                 applies_to: str = '',
                 value: float = 0.0,
                 unit: str = '',
                 as_printed: str = '',
                 printed_unit: str = '',
                 conversion_quote: str = '',
                 conditions_json: str = '',
                 footnotes: str = '',
                 page: str = '',
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_ref = source_ref
        self.clause = clause  #: 'Table R301.5'
        self.subject = subject  #: CODE_SUBJECTS
        self.applies_to = applies_to  #: the table's own row label
        self.value = value
        self.unit = unit  #: CODE_UNITS
        self.as_printed = as_printed
        self.printed_unit = printed_unit
        self.conversion_quote = conversion_quote
        self.conditions_json = conditions_json
        self.footnotes = footnotes
        self.page = page
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
