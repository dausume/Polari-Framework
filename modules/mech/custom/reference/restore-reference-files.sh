#!/bin/sh
# restore-reference-files.sh: bring the FreeCAD and STEP reference files back into this working copy.
#
# The 118 files (42 .FCStd, 76 .step, about 45 MB) were tracked up to the commit named below. They are no
# longer tracked: parts are defined as Polari rows and such files are generated on demand, so stored CAD
# files stay out of new commits. They are still in history, which is where this script reads them from.
# What it writes is ignored by .gitignore, so the files never return to a commit by accident.
#
# A working copy LOSES the files when it moves from a commit that tracked them to one that does not
# (a pull, a merge, a checkout). Run this once afterwards. It needs no network.
#
#   sh modules/mech/custom/reference/restore-reference-files.sh          restore the files
#   sh modules/mech/custom/reference/restore-reference-files.sh --count  only say how many are present
set -eu
LAST=bf689390f3b2711cdc951d1fbfbd9a92842974a5      # the last commit that tracked them
REF=modules/mech/custom/reference
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
present() { find "$REF" -type f \( -name '*.FCStd' -o -name '*.step' \) | wc -l; }
if [ "${1:-}" = "--count" ]; then
    echo "reference files present: $(present) of 118"
    exit 0
fi
if ! git cat-file -e "$LAST^{commit}" 2>/dev/null; then
    echo "commit $LAST is not in this clone (a shallow clone?): fetch full history first" >&2
    exit 1
fi
git restore --source="$LAST" --worktree -- ":(glob)$REF/**/*.FCStd" ":(glob)$REF/**/*.step"
echo "reference files present: $(present) of 118"
