"""
@module maker_projects.objects.project.ToolAcquisitionOption

Row class ToolAcquisitionOption of the maker_projects module (arc prj, AI-Notes/plans/MAKER_PROJECTS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ToolAcquisitionOption(treeObject):
    """What it is:
    ONE WAY TO GET A TOOL that a project lacks. route (Dustin 2026-12-12, in his order of preference after the people
    routes): kit-open, assembled-open, commercial-open-flashable (preferred among commercial),
    commercial-closed-superset; the product, its maker and page, its price as read (price_stated False = not known),
    the licences and whether it can run open firmware.
    OPEN routes are offers of an OPEN TOOL itself: tool_ref names it (a first-class ManufacturingCapability with its
    own limits, simulated in time); a kit and a built unit of one design are the same tool; specs_json holds only
    where this offer differs from the design.
    COMMERCIAL routes (D-prj-6) are only a checklist, meets_json: which open tools the product meets the standard of
    ({tool: yes | unclear | no}). No specs, comparison or simulation is kept for them."""

    @treeObjectInit
    def __init__(self, name: str = '', tool_ref: str = '', process: str = '', route: str = '',
                 product: str = '', maker: str = '', url: str = '', price: float = 0.0, price_stated: bool = False,
                 currency: str = 'USD', price_read_on: str = '', design_licence: str = '', firmware: str = '',
                 open_flashable: str = 'unknown', specs_json: str = '{}', assembly_hours: float = 0.0,
                 assembly_hours_stated: bool = False, meets_json: str = '{}', source: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<open tool>|<route>|<product-key>' or 'commercial|<product-key>'
        self.tool_ref = tool_ref  #: open routes: the open tool offered (ManufacturingCapability)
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
        self.specs_json = specs_json  #: open routes: only where this offer differs from the open tool's design
        self.assembly_hours = assembly_hours
        self.assembly_hours_stated = assembly_hours_stated
        self.meets_json = meets_json  #: commercial rows: {open tool: MEETS}
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
