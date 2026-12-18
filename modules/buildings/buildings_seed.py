"""
@module buildings.buildings_seed

bld-1 seeds: the building systems only. Buildings and their buy lists are seeded by the sub-module of their kind.
bld-2 adds the two sources and the lumber size table of PS 20-25; products and materials are seeded by the sub-module
that uses them.
"""
from buildings import buildings_materials as M
from buildings.buildings_basis import BuildingSource, BuildingStandardSize, BuildingSystem
from buildings.objects.building._shared import PROV

_S = (
    ('site', 'Site and grading', 'clearing, grading and drainage of the ground'),
    ('site-utilities', 'Utility hookups', 'sewer, water and service connections from the street to the building'),
    ('foundation', 'Foundation', 'forms, concrete, gravel and anchors'),
    ('framing', 'Framing and insulation', 'studs, joists, sheathing and the insulation bought with them'),
    ('envelope', 'Envelope', 'siding, exterior trim, roof membrane, gutters, doors and windows'),
    ('exterior-structures', 'Attached structures', 'garage, terrace, deck, trellis'),
    ('plumbing-drain', 'Drain, waste and vent', 'pipe and fittings that carry waste water away'),
    ('plumbing-supply', 'Water supply', 'supply pipe, valves, water heaters'),
    ('electrical', 'Electrical', 'service entrance, panels, breakers, wiring, outlets and lights'),
    ('pv', 'Solar', 'panels, inverter, mounting and their wiring'),
    ('hvac', 'Heating, cooling and ventilation', 'heat pump and fans'),
    ('fixtures-appliances', 'Fixtures and appliances', 'kitchen and bathroom fittings, cooker, washers'),
    ('interior-finish', 'Interior finish', 'trim, flooring, stairs, doors, paint'),
    ('landscape', 'Hardscape and landscaping', 'pavers, block, plants'),
    ('fasteners', 'Fasteners and rigging', 'screws, nails, hangers and lifting gear bought for the whole build'),
)
SEED_BUILDING_SYSTEMS = [dict(name='bsys-' + k, display_name=t, summary=s, order_index=i + 1, is_prior=True,
                              provenance_id=PROV) for i, (k, t, s) in enumerate(_S)]

SEED_BUILDING_SOURCES = M.source_rows()
SEED_STANDARD_SIZES = M.standard_size_rows()

BUILDINGS_SEED_PAIRS = [('BuildingSystem', BuildingSystem, SEED_BUILDING_SYSTEMS),
                        ('BuildingSource', BuildingSource, SEED_BUILDING_SOURCES),
                        ('BuildingStandardSize', BuildingStandardSize, SEED_STANDARD_SIZES)]
