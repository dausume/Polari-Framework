# Canonical headless builds open correctly in the native GUI

All three fixture scripts now call native_gui.save_document. In FreeCADCmd it
adds native GuiDocument.xml visibility, native joint view-provider metadata and
a camera derived from finished-part bounds. It does not create a window, load
Qt view providers, substitute geometry or require custom proxy types when opened.
In the GUI it initializes the native view providers before the normal save.

This evidence opens fresh headless builds in a separate pinned GUI process with
a fresh user configuration and NO preparation/repair helper. Std_Export yields
valid 11/2/5-solid STEP files and no invalid joint objects. Input hashes match the
current canonical FCStd files. Screenshots are outside Git under
~/collab/mech-freecad/shots/gui-integrated-build/.

The generated STEP and COMPARE files are byte-identical to the preceding
headless builds; only FCStd GUI metadata and run provenance change. GUI/headless
STEP serialization still differs, so full byte-equality acceptance is not claimed.
See ../gui-state-audit for preservation/refusal checks on the archive writer.
