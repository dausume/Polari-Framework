"""
@module ornament.objects.ornament.OrnamentPattern

Row class OrnamentPattern of the ornament module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrnamentPattern(treeObject):
    """ONE ORNAMENT OF THE CATALOGUE: a drawing of our own (a motif with its numbers) after one or more sources. Drawn on request, never kept."""

    @treeObjectInit
    def __init__(self, name='', display_name='', theme_ref='', source_refs_json='[]', motif='', picture='', picture_sha256='', picture_finest=None, params_json='{}',
                 sort='', repeat_mm=None, line_mm=None, follows='', care='', is_prior=False, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.theme_ref = theme_ref
        #: OrnamentSource names
        self.source_refs_json = source_refs_json
        #: ornament.custom.motifs; empty for a picture
        self.motif = motif
        #: a small line picture made from the source's own open image: a file in ornament/pictures, black = drawing
        self.picture = picture
        self.picture_sha256 = picture_sha256
        #: its finest strokes and gaps as a share of its width: all but 15 % of the drawing is at least this wide
        self.picture_finest = picture_finest
        #: of the motif
        self.params_json = params_json
        #: band | all-over | single
        self.sort = sort
        #: a good repeat
        self.repeat_mm = repeat_mm
        #: a good width of line
        self.line_mm = line_mm
        #: how close the drawing is to its source, and what is ours
        self.follows = follows
        #: what to mind: meaning to living people, look-alikes
        self.care = care
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
