# CX-035 requirement/evidence checkpoint

Run from the framework root:

    PYTHONPATH=.:modules python3 modules/mech/custom/freecad/handoff_audit.py

CX035_SUITE may select the companion suite checkout. The script verifies indexed
artifacts and matrix dependency hashes, records scoped requirements, and runs the
four existing mech suites plus manifest conformance. Test output is preserved in
catalog/assembly/motion/analysis.txt, hashed in REFERENCE.json.

A successful process exit means those integrity/tests checks passed. It does NOT
mean the handoff is accepted: acceptance_complete remains false and unmet gates
are explicit. This audit does not rerun all geometric probes or convert prior
measurements into new observations. Source-document hashes describe the snapshot
read during this run. The primary indexed-file count excludes many historical
artifacts; this is not an assertion that every historical reference was rechecked.

Recorded field/profile and scope differences are not silently made equal. Physical
prototype limitations are kept separate from new fabrication-certification gates.
Native solver reporting, exact STEP reproduction and literal bracket requirements
must be resolved within the original scope before completion can be asserted.
