"""
@module controlspace.objects.control.ControlProgramPart

Row class ControlProgramPart of the controlspace module, one class per file (cs-12). Its fields are exactly
controlspace.custom.control_vm.PART_FIELDS (the selftest holds them equal).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlProgramPart(treeObject):
    """What it is: ONE PART OF A CONTROL PROGRAM ON ITS WAY TO A DEVICE. A no-code ControlDesign is compiled to a
    program (controlspace.custom.control_vm.image) that a device's interpreter runs; the program reaches the device as
    these objects, in order: `begin` (the whole length), `data` parts (an offset and up to 48 bytes each), `commit`.
    The device keeps running what it has until a complete, checked program is committed, and it commits only while
    its loop is off. This Polari object is what travels, in the standing generated wire format, to a real board, to
    the twin and to simReal alike; nothing is hand-written per transport.

    Fields: `name` is the loop on its device. `command_id` numbers the part as a command (1..65535): the device
    answers each by number, like any command, so a part that was not heard is sent again (a repeat changes nothing).
    `design` and `design_rev` say which ControlDesign the program was compiled from. `step` is begin | data | commit.
    `total` (begin) is the program's length in bytes; `offset` and `data` (data) are the bytes and where they go.

    Coming UP from a device the same object is its ANSWER to the part numbered `command_id`: `result` (ok | repeat |
    busy: the loop is on | not-begun | too-large | gap | past | incomplete | program | malformed), with `reason` when
    the program itself was refused (what the interpreter or this loop cannot run), `total` the length being loaded
    and `offset` how many of its bytes the device now holds.

    THE KEPT LIBRARY (cs-12c). A device with storage that survives a restart keeps several programs in numbered slots.
    `keep` in place of commit stores the program just sent in `slot` (checked first, written only where a byte differs,
    read back before it counts as kept); the device answers `storing` at once and `ok` when it is done. `select` runs
    what `slot` holds, with the loop off, after checking it again; `slot` asks what a slot holds (the answer's `design`,
    `design_rev` and `total`). Selecting writes nothing, so it costs the storage no wear.

    THE CORE (cs-12d). A device's firmware also has one controller COMPILED IN, its core: `use-core` puts the loop on it
    and `use-program` back on the program, each holding where the loop stands. While the core runs the program can be
    replaced with the loop on, and a program whose arithmetic fails leaves the loop on the core, holding.

    Related concepts: ControlDesign (what is compiled); ControlLoopState (the loop's commands and reports, which say
    which design now runs).
    """

    @treeObjectInit
    def __init__(self, name: str = '', command_id: int = 0, design: str = '', design_rev: int = 0, step: str = '',
                 total: int = 0, offset: int = 0, data: bytes = b'', result: str = '', reason: str = '', slot: int = 0,
                 manager=None):
        self.name = name  # the loop's name on its device (the Push match key)
        self.command_id = command_id  # the number of this part as a command (1..65535)
        self.design = design  # the ControlDesign the program was compiled from
        self.design_rev = design_rev  # that design's revision
        self.step = step  # begin | data | commit | keep | select | slot | use-core | use-program
        self.total = total  # begin: the length of the whole program in bytes
        self.offset = offset  # data: where these bytes go in the program
        self.data = data  # data: the bytes
        self.result = result  # UP only: the device's answer to the part numbered command_id
        self.reason = reason  # UP only, with result program: why this device cannot run it
        self.slot = slot  # keep | select | slot: which slot of the device's kept library (from 0)
