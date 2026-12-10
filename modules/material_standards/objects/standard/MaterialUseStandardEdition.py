"""
@module material_standards.objects.standard.MaterialUseStandardEdition

Row class MaterialUseStandardEdition of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseStandardEdition(treeObject):
    """What it is: ONE DATED EDITION OF A STANDARD, with the year it came from and the source that states it (Dustin
    2026-12-10: "cited years for when the standards came from and a source for those standards"). `status` is its
    standing on `status_checked`; `read_status` says how much of THIS edition's text was read - requirement wording is
    taken only from an edition that was read, and a requirement read from an older edition says so."""

    @treeObjectInit
    def __init__(self, name: str = '', standard_ref: str = '', edition: str = '', year: int = 0, published: str = '',
                 status: str = 'unverified', status_checked: str = '', supersedes_ref: str = '', source_url: str = '',
                 source_note: str = '', read_status: str = 'not-read', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: '<standard>@<edition>', e.g. 'nsf-ansi-51@2025'
        self.standard_ref = standard_ref    #: the MaterialUseStandard
        self.edition = edition              #: as printed: '2025', '2006 (confirmed 2020)', 'A276/A276M-25'
        self.year = year                    #: the edition year (0 = not established)
        self.published = published          #: exact date when a source gives it ('' = year only)
        self.status = status                #: EDITION_STATUSES
        self.status_checked = status_checked  #: date the status was checked
        self.supersedes_ref = supersedes_ref  #: the edition this one replaces ('' = first / unknown)
        self.source_url = source_url        #: where the edition and its year are stated
        self.source_note = source_note      #: what that source says (one line)
        self.read_status = read_status      #: READ_STATUSES
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
