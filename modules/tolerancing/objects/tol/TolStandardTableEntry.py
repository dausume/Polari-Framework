"""
@module tolerancing.objects.tol.TolStandardTableEntry

Row class TolStandardTableEntry of the tolerancing module (arc gdt-19: the standards' tables as rows).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolStandardTableEntry(treeObject):
    """What it is: ONE LINE OF A TolStandardTable: the values the standard prints for one key (a thread size, a part
    family, a dimension name) and, in a banded table, for one band of a size (lower < x <= upper; an empty bound is
    open). Values are as printed; nothing is interpolated between entries."""

    @treeObjectInit
    def __init__(self, name: str = '', table_ref: str = '', key: str = '', lower: str = '', upper: str = '',
                 values_json: str = '{}', order: int = 0, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<table>:<key>' (+ ':<n>' in a banded table)
        self.table_ref = table_ref  #: TolStandardTable name
        self.key = key  #: 'M5', 'iso4762', 'dk'
        self.lower = lower  #: band: over this (mm), '' = open
        self.upper = upper  #: band: up to and including this (mm), '' = open
        self.values_json = values_json  #: {column: value}
        self.order = order  #: position in the table as printed
        self.provenance_id = provenance_id
        self.notes = notes
