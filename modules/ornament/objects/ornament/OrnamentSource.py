"""
@module ornament.objects.ornament.OrnamentSource

Row class OrnamentSource of the ornament module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrnamentSource(treeObject):
    """WHERE AN ORNAMENT COMES FROM, with the proof that it is commons (Dustin 2026-12-30: "they must all have clear and transparent origins
    and be commons"): the old work or the natural fact, who made it and when they died, who holds it, the page, the licence and its own words.
    A source without an open licence, a page and quoted words or a plain reason is not used."""

    @treeObjectInit
    def __init__(self, name='', title='', culture='', made='', author='', author_died='', holder='', ref='', url='',
                 licence_ref='', licence_quote='', licence_url='', kind='', proof='', checked_on='', shows='',
                 is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.title = title
        #: people or place
        self.culture = culture
        #: when
        self.made = made
        #: unknown is said
        self.author = author
        self.author_died = author_died
        #: museum, library or book
        self.holder = holder
        #: accession number, plate, page
        self.ref = ref
        #: its own page
        self.url = url
        #: OrnamentLicence
        self.licence_ref = licence_ref
        #: the holder's words
        self.licence_quote = licence_quote
        #: where they stand
        self.licence_url = licence_url
        #: work | natural-fact | maths
        self.kind = kind
        #: confirmed: read on the page | unconfirmed: not used
        self.proof = proof
        self.checked_on = checked_on
        #: what is to be seen
        self.shows = shows
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
