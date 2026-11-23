# E2020t inner-bracket grub contact

Run `CX035_GRUB_OUT=/output/path FreeCADCmd custom/freecad/bracket_grub_contact.py`
from modules/mech. Requires the pinned Fasteners workbench in the user profile.
The probe reads the native corner from `bracket-slot-fit.FCStd`, selects the
final recessed extrusion cuts explicitly, and adds actual ISO4026 M4×6 workbench
screws. Its spreadsheet edits screw insertion relative to the source-derived
core depth, (20 − 7.8)/2 = 6.1 mm. The two hole coordinates are derived from
the pinned bracket dimensions and offsets.

Both flat tips contact the core with no measured penetration at the source
position (gap below 1e-7 mm, overlap below 1e-7 mm³). Inserting each screw 1 mm
farther gives 9.473865 mm³ overlap. Withdrawing each 1 mm gives a 1-mm gap and
zero overlap. Restoring the spreadsheet recovers the baseline measurements.
Nominal screw/pilot overlap is recorded separately: smooth screw cylinders and
pre-tap bracket pilots intentionally overlap and do not represent thread flank
contact. No preload, clamping force, thread capacity or desk attachment is proved.

Five solids are valid before export and after STEP import. Saved model volumes
survive reopening. Two isolated user-profile runs produce identical COMPARE
and STEP bytes, with only the STEP FILE_NAME timestamp normalized. GUI
acceptance remains unverified. The reference coupon does not substitute E2020t
for the desk's specified E2020/2040 frame, nor add separate nuts to a bracket
whose fastening mechanism uses integrated female threads.
