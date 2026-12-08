"""
@module resources.objects.inventory.NodeInstalledTool

Row class NodeInstalledTool of the resources module, one class per file (iwd-7a, ISLE_WIDE_DEPLOY_PLAN section 9).
The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class NodeInstalledTool(treeObject):
    """ONE PROGRAM INSTALLED ON ONE DEVICE THE ORDINARY WAY (FreeCAD, Blender, ngspice ...), as it was last looked
    for there. A backend in a container cannot see the device's own programs, so the reading is taken ON the device
    (`pol resources tools --record <node>`) and kept here. It is the row form of the program paths that were written
    into source files: code that needs the tool asks for this row, and a result can name the exact install that
    made it. A tool that was found once and is gone later keeps its row (state 'missing', last_seen_at unchanged).

    What an APP needs is a different row (a manifest's requires.engines, resolved per app, e.g. MechAppEngine);
    this row is the fact about the device that such a resolution reads."""

    @treeObjectInit
    def __init__(self, name: str = '', tool: str = '', node_name: str = '', program_path: str = '',
                 version: str = '', found_by: str = '', state: str = 'missing', probe: str = '',
                 last_seen_at: str = '', checked_at: str = '', is_prior: bool = False, notes: str = '',
                 manager=None):
        #: '<tool>@<node>' (unique key).
        self.name = name
        #: The engine name a manifest uses (requires.engines[].name), e.g. 'freecad'.
        self.tool = tool
        #: PolariNodeMachine name of the device the reading was taken on.
        self.node_name = node_name
        #: Absolute path of the program on that device ('' while missing and never seen).
        self.program_path = program_path
        #: The first line the program printed when asked for its version ('' = it did not say).
        self.version = version
        #: path (on the PATH) | knob (an environment knob named it) | stated (a person gave the path)
        #: (installed_tools.FOUND_BY).
        self.found_by = found_by
        #: found | missing  (installed_tools.STATES)
        self.state = state
        #: The program name that was looked for (a manifest's requires.engines[].probe).
        self.probe = probe
        #: ISO time the program was last FOUND there ('' = never).
        self.last_seen_at = last_seen_at
        #: ISO time of the last look, found or not.
        self.checked_at = checked_at
        #: False: a reading, never a seeded assumption.
        self.is_prior = is_prior
        self.notes = notes
