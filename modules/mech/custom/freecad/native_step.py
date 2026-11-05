"""@module mech.custom.freecad.native_step
Deterministic geometry-only STEP export of regenerated, identified native solids.
The writer receives fixed metadata and product identities before serialization;
no output text normalization, geometry rounding, or colored assembly claim.
"""
from pathlib import Path
import hashlib


def regenerate(doc):
    """Rebuild native features instead of exporting restored shape caches."""
    for obj in doc.Objects:
        if hasattr(obj, 'Shape'):
            obj.touch()
    doc.recompute()


def export_shapes(items, path):
    """Export ordered (stable identity, world-space shape) pairs, then validate."""
    import Part
    from OCC.Core.BRepTools import breptools
    from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCC.Core.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCC.Core.TCollection import TCollection_HAsciiString
    from OCC.Core.Interface import Interface_Static
    from OCC.Core.IFSelect import IFSelect_RetDone
    from OCC.Core.StepBasic import StepBasic_Product

    items = list(items)
    identities = [identity for identity, _ in items]
    if not items or len(set(identities)) != len(items) or any(not isinstance(i, str) or not i for i in identities):
        raise ValueError('STEP requires unique nonempty product identities')
    if any(s.isNull() or not s.isValid() or len(s.Solids) != 1 for _, s in items):
        raise ValueError('STEP requires one valid solid per identified product')
    path = Path(path)
    temporary = path.with_name(path.stem + '.pending' + path.suffix)
    writer = STEPControl_Writer()
    settings = {key: Interface_Static.CVal(key) for key in ['write.step.schema', 'write.step.unit', 'write.step.product.name']}
    try:
        for key, value in [('write.step.schema', 'AP214IS'), ('write.step.unit', 'MM')]:
            if not Interface_Static.SetCVal(key, value):
                raise RuntimeError('Cannot configure STEP writer: ' + key)
        for identity, shape in items:
            start = writer.Model().NbEntities()
            if writer.Transfer(breptools.ReadFromString(shape.exportBrepToString()), STEPControl_AsIs) != IFSelect_RetDone:
                raise RuntimeError('STEP transfer failed: ' + identity)
            products = []
            for index in range(start + 1, writer.Model().NbEntities() + 1):
                entity = writer.Model().Value(index)
                if entity.DynamicType().Name() == 'StepBasic_Product':
                    products.append(StepBasic_Product.DownCast(entity))
            if len(products) != 1:
                raise RuntimeError('STEP product identity mapping is ambiguous')
            # OCCT otherwise appends a process-global product counter.
            products[0].SetId(TCollection_HAsciiString(identity))
            products[0].SetName(TCollection_HAsciiString(identity))
        header = APIHeaderSection_MakeHeader(writer.Model())
        header.SetName(TCollection_HAsciiString('Polari identified solids'))
        header.SetTimeStamp(TCollection_HAsciiString('2000-01-01T00:00:00'))
        header.Apply(writer.Model())
        if writer.Write(str(temporary)) != IFSelect_RetDone:
            raise RuntimeError('STEP serialization failed')
        restored = Part.Shape()
        restored.read(str(temporary))
        if not restored.isValid() or len(restored.Solids) != len(items):
            raise RuntimeError('STEP reimport lost valid solids')
        expected = sorted(s.Volume for _, s in items)
        actual = sorted(s.Volume for s in restored.Solids)
        errors = [abs(a - b) / a for a, b in zip(expected, actual)]
        if max(errors) > 0.001:
            raise RuntimeError('STEP per-solid volume error exceeds 0.1%')
        temporary.replace(path)
        return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    products=identities, per_solid_relative_volume_errors=errors,
                    schema='AP214IS', units='mm', timestamp='2000-01-01T00:00:00',
                    normalization='none; writer metadata set before serialization',
                    scope='Identified world-space solids; no colors or assembly hierarchy')
    finally:
        temporary.unlink(missing_ok=True)
        for key, value in settings.items():
            Interface_Static.SetCVal(key, value)
