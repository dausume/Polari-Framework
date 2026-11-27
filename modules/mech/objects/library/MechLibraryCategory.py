"""@module mech.objects.library.MechLibraryCategory

One purely mechanical part category (fasteners, extrusions, ...) with its pinned-inventory counts; the row form of one entry of the old GET /api/mech/part-categories."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechLibraryCategory(treeObject):
    """One purely mechanical part category (fasteners, extrusions, ...) with its pinned-inventory counts; the row form of one entry of the old GET /api/mech/part-categories."""

    @treeObjectInit
    def __init__(self, name='', title='', priority=0, description='', listed='no', part_count=0, source_definition_count=0, definition_status='', in_scope_json='[]', excluded_json='[]', generator_ids_json='[]', next_work_json='[]', manager=None):
        self.name = name  #: category id
        self.title = title  #: heading
        self.priority = priority  #: order on the overview (1 first)
        self.description = description  #: one line
        self.listed = listed  #: 'yes' while the last refresh listed it
        self.part_count = part_count  #: occurrences of included source parts
        self.source_definition_count = source_definition_count  #: distinct included source parts
        self.definition_status = definition_status  #: inventory-not-configured | source-inventory-only | definitions-available
        self.in_scope_json = in_scope_json  #: what the category covers
        self.excluded_json = excluded_json  #: what it never covers
        self.generator_ids_json = generator_ids_json  #: part generators that make parts of it
        self.next_work_json = next_work_json  #: open work
