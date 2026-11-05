# Native GUI archive metadata audit

Run FreeCADCmd on custom/freecad/gui_state_audit.py with CX035_GUI_AUDIT_OUT set.
For each canonical fixture, it makes a temporary copy without GuiDocument.xml,
adds native GUI metadata, and checks every original archive member byte-for-byte.
Only GuiDocument.xml may be added. A second write must refuse existing metadata
and leave the entire archive hash unchanged. Temporary models are discarded.

REFERENCE records engine/revision, script/helper hashes, current input hashes,
per-member hashes, generated GUI XML hash and refusal results. No canonical
input is changed. The reader schema and native proxy encodings were taken from
pinned 1.1.4 GUI-generated documents; native GUI reopening is verified separately
in ../gui-integrated-build, including the required trailing Camera element.
