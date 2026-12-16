"""@module openmachines.objects.open_design._shared - vocabularies the open-design rows share (arc ose, ose-4).

Open designs are recorded as POINTERS: the project page, the licence finding, the stage the publisher states, the
figures the publisher states (each with its quote), and one row per reference CAD file (origin URL, sha1, size and
what FreeCAD measured). The CAD bytes are never committed; they live in the reference geometry store (D-ose-2), whose
location is a deployment setting, never a path in code.
"""

PROV = 'ose-4'

#: Who publishes the design. 'ose' = Open Source Ecology (wiki, GitHub org OpenSourceEcology).
PUBLISHERS = ('ose', 'precious-plastic', 'farm-hack', 'other')

#: The GVCS chart's six categories (wiki GVCS_List); '' = not one of the 50 GVCS machines.
GVCS_CATEGORIES = ('', 'habitat', 'agriculture', 'industry', 'energy', 'materials', 'transportation')

#: The GVCS chart's colour key (wiki GVCS_List): Design, Planning, Prototype, Almost done, Full Release.
#: '' = the chart does not place it. The stage is the publisher's own word, never our assessment.
GVCS_STAGES = ('', 'planning', 'design', 'prototype', 'almost-done', 'full-release')

#: What kind of project row this is.
PROJECT_KINDS = ('machine', 'machine-version', 'module', 'part-library', 'building', 'software', 'program')

#: Which way a design is published.
FILE_ORIGINS = ('repo', 'wiki')

#: File formats of the reference store.
FILE_FORMATS = ('fcstd', 'step', 'stl', 'scad', 'dxf', 'skp', 'blend', 'svg', 'other')

#: Figure kinds (the same as mech's ManufacturingLimit kinds) and bases.
SPEC_KINDS = ('value', 'range', 'text')
SPEC_BASES = ('cited', 'derived')

#: FreeCAD assessment outcome of a reference file ('' = not assessed: not a FreeCAD file, or not run).
ASSESS_STATES = ('', 'opens-clean', 'opens-with-errors', 'fails-to-open')

# ---- arc gas (D-gas-1, Dustin 2026-12-16): the gas / fuel streams of open designs ---------------------------------
PROV_GAS = 'gas-1'

#: What a machine does with a gas or fuel stream (suite GAS_HANDLING_PLAN §3).
GAS_ROLES = ('produce', 'condition', 'convert', 'split', 'store', 'use')

#: Which way the stream runs: out = the machine makes / delivers it; in = it takes / consumes it.
GAS_DIRECTIONS = ('in', 'out')

#: Shared gas and fuel names (plan §4.3). econ names its materials; these are the names both sides meet on.
#: 'other:<kebab>' is allowed for anything outside this list, with notes.
GAS_NAMES = ('hydrogen', 'oxygen', 'nitrogen', 'carbon-monoxide', 'carbon-dioxide', 'methane', 'water-vapour',
             'hydrogen-sulfide', 'ozone', 'acetylene', 'propane', 'syngas', 'producer-gas', 'biogas', 'pyrolysis-gas',
             'natural-gas', 'lpg', 'flue-gas', 'gasoline', 'diesel', 'biodiesel', 'vegetable-oil', 'ethanol',
             'methanol', 'dme', 'pyrolysis-oil', 'kerosene', 'waste-oil', 'compressed-air')

#: Proposed econ RefinementPhysics names (plan §4.3); '' = no hint.
GAS_PHYSICS = ('', 'gasification', 'pyrolysis', 'anaerobic-digestion', 'fermentation', 'water-electrolysis',
               'carbide-hydrolysis', 'gas-cleaning', 'gas-drying', 'h2s-removal', 'water-gas-shift', 'steam-reforming',
               'methanation', 'co-disproportionation', 'transesterification', 'distillation',
               'pressure-swing-adsorption', 'membrane-separation', 'absorption-scrubbing', 'cryogenic-separation',
               'compression', 'liquefaction', 'gas-holder', 'combustion', 'fuel-cell-oxidation')

#: How firmly the page states the stream: achieved (a built unit), design, target (a goal), mentioned (could).
GAS_STATUSES = ('achieved', 'design', 'target', 'mentioned')
