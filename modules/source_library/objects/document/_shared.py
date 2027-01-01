"""@module source_library.objects.document._shared: what the two row classes share."""

KINDS = ('patent', 'invention registration', 'paper', 'report', 'standard', 'book', 'web page')
#: of the document as a base for our own work; US dates only for patents
LEGAL = ('verified-expired', 'uncertain', 'openly-licensed', 'published-research')
#: yes = the file may be kept in the file store and shown to others; link only = keep the link, not the file
STORE = ('yes', 'link only')
