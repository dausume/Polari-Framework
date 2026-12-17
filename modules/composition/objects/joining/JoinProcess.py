"""
@module composition.objects.joining.JoinProcess

Row class JoinProcess of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinProcess(treeObject):
    """What it is: ONE WAY TO JOIN TWO PARTS (stick, MIG, rotary friction, friction stir, ...). How two members of a
    composition InterfaceDefinition are held: `retention_scheme` is the word that interface uses."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 family: str = '',
                 retention_scheme: str = '',
                 melts: str = '',
                 separable: bool = False,
                 adds_material: str = '',
                 summary: str = '',
                 state_basis: str = '',
                 source_refs_json: str = '[]',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.family = family  #: JOIN_FAMILIES
        self.retention_scheme = retention_scheme  #: composition RETENTION_SCHEMES
        self.melts = melts  #: yes | no: is the base metal melted
        self.separable = separable  #: comes apart without destroying a part
        self.adds_material = adds_material  #: yes | no | optional (filler, flux, adhesive)
        self.summary = summary
        self.state_basis = state_basis  #: where these facts are stated
        self.source_refs_json = source_refs_json  #: JoinSource names
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
