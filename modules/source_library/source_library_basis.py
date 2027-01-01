"""
@module source_library.source_library_basis

The INDEX of source_library rows: classes live one per file under objects/document/.
"""
from source_library.objects.document._shared import KINDS, LEGAL, STORE  # noqa: F401
from source_library.objects.document.SourceDocument import SourceDocument  # noqa: F401
from source_library.objects.document.SourceDocumentUse import SourceDocumentUse  # noqa: F401

SOURCE_LIBRARY_CLASSES = [SourceDocument, SourceDocumentUse]
