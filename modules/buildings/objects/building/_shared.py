"""@module buildings.objects.building._shared - the words the buildings rows share (arc bld)."""
PROV = 'bld-1'
#: one sub-module per kind: buildings_homes, buildings_greenhouses
BUILDING_KINDS = ('home', 'greenhouse')
#: 'as printed' = the sheet states no unit for the count
ORDER_UNITS = ('as printed', 'ton')
#: bld-2
SOURCE_KINDS = ('handbook', 'product-standard', 'building-code', 'design-aid', 'engineering-manual')
PRODUCT_KINDS = ('dimension-lumber', 'board', 'moulding')
SIZE_BASES = ('standard-minimum', 'printed-actual', 'not-stated')
#: bld-5: what a building code prints
CODE_SUBJECTS = ('live-load', 'deflection-limit', 'max-span')
CODE_UNITS = ('kPa', 'span/deflection', 'mm')
