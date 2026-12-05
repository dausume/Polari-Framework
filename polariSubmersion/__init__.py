"""
polariSubmersion - submersible isles, as custom code in the core of Polari.

The user's ruling S6 (2026-12-04): this is critical core functionality, so it is defined as custom code in the core,
not as a module and not as generated rows.  Plan: AI-Notes/plans/SUBMERSIBLE_ISLES_PLAN.md.

  ledger.py  row identity and version, the change record written in the save transaction, the submersion stack
             (sub-1, sub-2).  managedDB calls it from both of its write paths.
  marks.py   every module marked submersible or constant; what blocks turning submersion on; which isles hold a
             class, so which isles a change is owed to (sub-3).
"""
