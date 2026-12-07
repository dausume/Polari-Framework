"""
@module mech.mech_bench_basis

The Assembly Bench's saved state as object-tree rows (custom/bench_rows), replacing the bench's private SQLite file
(custom/bench_store) once POLARI_BENCH_STORE=rows: designs (the reverse "used by" index is read from them) and generated catalog entries.
"""
from mech.objects.bench.MechBenchDesign import MechBenchDesign
from mech.objects.bench.MechBenchGeneratedPart import MechBenchGeneratedPart
