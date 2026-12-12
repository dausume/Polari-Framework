"""
@module maker_projects.objects.project.ToolAcquisitionOption

Row class ToolAcquisitionOption of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ToolAcquisitionOption(treeObject):
    """What it is:
    ONE WAY TO GET A TOOL that a project lacks, against an OPEN REFERENCE TOOL (reference_capability, e.g.
    voron-0.2-fdm): route (Dustin 2026-12-12, in his order of preference after recruiting) kit-open, assembled-open,
    commercial-open-flashable (preferred among commercial), commercial-closed-superset; the product, its maker and
    page, its price as read (price_stated False = not known), the design and firmware licences, whether it can run
    open firmware, its vendor specs and how it compares with the reference (equal / near / better / superset /
    lesser). Facts are cited with the date read.
    A COMMERCIAL product (D-prj-6) carries none of the specs / comparison: only meets_json, the checklist of open
    reference tools it meets the standard of ({reference: yes | unclear | no}), plus page, price and flashability."""

    @treeObjectInit
    def __init__(self, name: str = '', reference_capability: str = '', process: str = '', route: str = '',
                 product: str = '', maker: str = '', url: str = '', price: float = 0.0, price_stated: bool = False,
                 currency: str = 'USD', price_read_on: str = '', design_licence: str = '', firmware: str = '',
                 open_flashable: str = 'unknown', specs_json: str = '{}', vs_reference: str = '',
                 comparison_note: str = '', assembly_hours: float = 0.0, assembly_hours_stated: bool = False,
                 meets_json: str = '{}', source: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<reference>|<route>|<product-key>'
        self.reference_capability = reference_capability
        self.process = process
        self.route = route  #: ACQUISITION_ROUTES
        self.product = product
        self.maker = maker
        self.url = url
        self.price = price
        self.price_stated = price_stated
        self.currency = currency
        self.price_read_on = price_read_on  #: ISO date
        self.design_licence = design_licence
        self.firmware = firmware  #: with its licence
        self.open_flashable = open_flashable  #: yes | partial | no | unknown
        self.specs_json = specs_json  #: vendor claims
        self.vs_reference = vs_reference  #: COMPARISONS
        self.comparison_note = comparison_note
        self.assembly_hours = assembly_hours
        self.assembly_hours_stated = assembly_hours_stated
        self.meets_json = meets_json  #: commercial rows: {reference_capability: MEETS}
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
