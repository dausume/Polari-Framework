"""
@module material_standards.objects.standard.MaterialUseStandard

Row class MaterialUseStandard of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseStandard(treeObject):
    """What it is: ONE STANDARD OR REGULATION THAT LIMITS WHICH MATERIALS MAY BE USED WHERE (a food-equipment materials
    standard, a food-contact plastics regulation, a lubricant hygiene standard, a material specification that fixes a
    grade's composition). The document identity only; its dated editions are MaterialUseStandardEdition rows and what
    it asks of a material is MaterialUseRequirement rows. NOT LEGAL ADVICE: every edition names its source."""

    @treeObjectInit
    def __init__(self, name: str = '', designation: str = '', title: str = '', issuer: str = '', kind: str = '',
                 jurisdiction: str = '', domains_json: str = '[]', home_url: str = '', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: kebab id, e.g. 'nsf-ansi-51'
        self.designation = designation      #: as the issuer prints it, e.g. 'NSF/ANSI 51'
        self.title = title
        self.issuer = issuer                #: NSF / ANSI, US FDA, European Commission, ISO, ASTM ...
        self.kind = kind                    #: STANDARD_KINDS
        self.jurisdiction = jurisdiction    #: 'US', 'EU', 'international', 'Council of Europe' ...
        self.domains_json = domains_json    #: ['food-equipment', 'food-contact-plastics', 'lubricants', ...]
        self.home_url = home_url            #: the issuer's page for the document
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
