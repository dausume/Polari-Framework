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
