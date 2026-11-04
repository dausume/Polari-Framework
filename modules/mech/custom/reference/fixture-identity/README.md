# Saved fixture identity audit

Run `CX035_IDENTITY_OUT=/output/path FreeCADCmd custom/freecad/fixture_identity_audit.py`
from modules/mech. The audit reads every saved object's PolariRow,
PolariVariant and PolariFeature from Document.xml, resolves nonempty identities
against that fixture's INPUT, then opens and recomputes each native document.
All three properties must belong to the Polari group, and every identity value
must survive reopening unchanged. Empty optional variant/feature fields remain
explicit; this does not assert that every construction object is a catalogue
feature or that an importer can recreate it.

All 255 mfx-1, 131 mfx-2 and 129 mfx-3 objects pass. Type counts and canonical
identity hashes are recorded. Two isolated-profile audit reports match exactly.
The initial audit exposed eight synthetic mfx-1 helper-joint names that were
not real MechJoint rows. Those constraints now reference their owning joint
and separately identify the attached fastener. It also exposed nine copied
mfx-3 support objects still carrying the source assembly's mfx-2 identity;
these now identify mfx-3-drawer-cassette.

Full rebuilds retain both fixtures' previous STEP bytes and mfx-3's three motion
CSVs. Rebuilding mfx-3 exposed and fixed a caller regression: absent recesses
were passed as zero-size cutter expressions. The caller now supplies optional
recess dimensions only when the source profile has positive recess dimensions.
Two full builds reproduce STEP and reports exactly. The mfx-1 report now also
includes the current eight Polari fit conflicts.

This is identity preservation evidence, not solved-rank DOF, physical fit,
GUI STEP equivalence or a production interchange importer.
