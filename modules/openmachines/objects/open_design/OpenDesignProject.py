"""
@module openmachines.objects.open_design.OpenDesignProject

Row class OpenDesignProject of the openmachines module (arc ose, ose-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OpenDesignProject(treeObject):
    """What it is: ONE OPEN DESIGN as its publisher presents it - a GVCS machine (the CEB Press), one of its versions
    (CEB Press v17.08), a module of it (a LifeTrac 6 wheel unit), a part library or a building (Seed Eco-Home) - with
    the page it is read from, the licence finding, the stage the publisher states (quoted), and its place in the
    publisher's tree (`parent`: a version's parent is its machine). Its stated figures are OpenDesignSpec rows; its
    reference CAD files are OpenDesignFile rows. A machine that makes things also has a mech ManufacturingCapability
    whose tool_ref names this row ('openmachines.OpenDesignProject:<name>').
    Nothing here is our assessment: `stage` is the GVCS chart's colour, `status_stated` the page's own words."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = 'machine', publisher: str = 'ose',
                 parent: str = '', gvcs_category: str = '', stage: str = '', status_stated: str = '',
                 summary: str = '', page_url: str = '', page_revision: str = '', read_on: str = '',
                 licence: str = '', licence_basis: str = '', repos_json: str = '[]', related_json: str = '[]',
                 capability_ref: str = '', warning: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name                    #: 'ose:ceb-press', 'ose:ceb-press-v17.08'
        self.display_name = display_name
        self.kind = kind                    #: one of PROJECT_KINDS
        self.publisher = publisher          #: one of PUBLISHERS
        self.parent = parent                #: the OpenDesignProject this is a version / module of ('' = top)
        self.gvcs_category = gvcs_category  #: one of GVCS_CATEGORIES ('' = not a GVCS machine)
        self.stage = stage                  #: one of GVCS_STAGES, from the GVCS chart ('' = not placed)
        self.status_stated = status_stated  #: the page's own words, quoted, with the page
        self.summary = summary              #: what it is, in our words (no figures)
        self.page_url = page_url
        self.page_revision = page_revision  #: MediaWiki revision id read ('' = not known)
        self.read_on = read_on              #: ISO date the page was read
        self.licence = licence              #: 'CC BY-SA 4.0', 'GPL-3.0', 'MIT', ...
        self.licence_basis = licence_basis  #: where the licence finding comes from (footer, LICENSE file, D-ose-1)
        self.repos_json = repos_json        #: [{repo, url, commit}] source repositories
        self.related_json = related_json    #: [page URL] pages read for this row beyond page_url
        self.capability_ref = capability_ref  #: mech ManufacturingCapability name when it makes things ('' = none)
        self.warning = warning              #: a ruling's warning the row must carry (D-ose-3)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
