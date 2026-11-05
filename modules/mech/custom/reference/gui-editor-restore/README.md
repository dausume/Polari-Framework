# GUI document restored headlessly

Run pinned FreeCADCmd with `custom/freecad/gui_relay_restore.py`, setting
CX035_GUI_RESTORE_INPUT to ../gui-relay and CX035_GUI_RESTORE_OUT to a fresh
output directory. For the native editor document use input ../gui-editor and
CX035_GUI_RESTORE_FILE=editor-relay.FCStd. Capture stderr alongside REFERENCE.

Both restored documents reproduce 32 frames and exactly match their recorded
GUI observations. Both emit the QtCore NameError retained in stderr.txt, leaving
Simulation/Motion proxies None. Kinematics and proxy restoration have separate
verdicts. A zero process exit alone is not proof of successful proxy restoration.
The input file is never saved or modified by this probe.
