"""@module magnetics.objects.magnet._shared — what the magnet row classes share (constants, seeds, helpers); split from magnet_basis.py (sap-2c)."""

REALIZATION_LEVELS = ('theoretical', 'literature-demonstrated',
                      'recipe-seeded', 'made-and-measured')
OPTION_FAMILIES = ('soft-magnetic', 'hard-magnetic',
                   # pms-1 (2026-12-22): SRM cores and hard-soft hybrids are their own sections (a filing, never a
                   # gate: any material is used wherever its physics checks pass)
                   'switched-reluctance-core', 'hybrid-magnetic',
                   'electric-conductor', 'containment-structural',
                   'reference')
MATERIAL_FORMS = ('powder', 'castable-block', 'mortar', 'wire', 'sheet', 'ribbon',
                  'potting', 'sintered-part', 'trace')
