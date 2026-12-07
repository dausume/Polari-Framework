"""Export a parametric bench assembly through FreeCAD using native millimetre placements."""

from pathlib import Path
from .bench_catalog import fixture_params, fixture_ids


def freecad_macro(assembly, builders_source):
    fixture_source = (Path(__file__).parent / "families/fixture_parts.py").read_text()
    records = []
    for occ in assembly.design["parts"]:
        part = occ["part"]
        spec = assembly.variants.get(part)
        params = fixture_params(part)
        records.append(
            dict(
                name=occ["id"],
                variant=part,
                family=spec["family"] if spec else "printed-fixture",
                dimensions=spec["dimensions"] if spec else params,
                fixture_index=fixture_ids(params).index(part) if params else None,
                placement=occ["placement"],
            )
        )
    return (
        fixture_source
        + "\n"
        + builders_source
        + "\n"
        + f"PARTS = {records!r}\n"
        + """
doc=App.newDocument('ParametricAssembly')
cache={}
for row in PARTS:
    key=row['variant']
    if key not in cache:
        if row['family']=='printed-fixture':
            if 'fixture-pair' not in cache:
                cache['fixture-pair']={}
            dims=row['dimensions']
            dkey=tuple(sorted(dims.items()))
            if dkey not in cache['fixture-pair']:
                cache['fixture-pair'][dkey]=threaded_pair(**dims)
            shape=cache['fixture-pair'][dkey][row['fixture_index']]
        else:
            shape=component_shape(row['family'],row['dimensions'])
        if not shape.isValid() or len(shape.Solids)!=1:
            raise ValueError('Invalid solid: '+key)
        cache[key]=shape
    obj=doc.addObject('Part::Feature','Part')
    obj.Label=row['name']
    obj.addProperty('App::PropertyString','VariantId')
    obj.VariantId=key
    obj.Shape=cache[key].copy()
    pose=row['placement']
    w,x,y,z=pose['rotation']
    obj.Placement=App.Placement(App.Vector(*pose['origin']),App.Rotation(x,y,z,w)).multiply(obj.Placement)
doc.recompute()
if App.GuiUp:
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
"""
    )
