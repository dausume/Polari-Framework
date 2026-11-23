"""Opt-in BOM shim identity; distinct from the source CAD's larger washers.

No seed mutation, quantity allocation, manufactured tolerance or standard claim.
"""
import hashlib
import json
import re
from pathlib import Path
from .. import catalog_import as catalog
from .square_nut_catalog import refuse_collisions, seed_rows

BOM_SHA = '93b912151c0c6791cc4f6f7e84e8c5ba76adca3bbc26aab2aa000a8739bd8fcf'
SOURCE = 'voron-website:bom_0.2.js:shim'
FAMILY = 'bom-annular-shim'
VARIANT = 'bom-shim-3x6x0p5'
NOTE = ('Nominal BOM dimensions, ideal sharp annulus. Source idler washers '
        'measure3.2x7x0.5 and are different. No standard, clearance fit, '
        'material, pressure, friction or load certification.')


def catalog_rows(*, bom_path, existing_rows=None):
    path = Path(bom_path)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != BOM_SHA:
        raise ValueError('Pinned BOM hash mismatch')
    configs = {name: json.loads(body) for name, body in
               re.findall(r'var\s+(\w+)\s*=\s*(\{.*?\});', data.decode(), re.S)}
    key = '3x6x0.5 Shim Washer'
    if (configs['bom']['Fasteners'][key], configs['upgrade_bom']['Fasteners'][key]) != (50, 15):
        raise ValueError('BOM scope mismatch')
    source = dict(name=SOURCE, display_name='Voron website V0.2 shim BOM snapshot',
                  url='https://vorondesign.com/js/bom_0.2.js', commit='', path='',
                  sha256=BOM_SHA, bytes=len(data), fetched='', license_spdx='NONE',
                  license_url='', license_statement='', verification_method='not-checked',
                  rows_imported=1, rows_rejected_json='[]', is_prior=True,
                  provenance_id='bom-shim-1',
                  notes='License not established by this adapter. Snapshot is bundled externally; historical CAD revision not inferred. Dimensions parsed as ID/OD/thickness. '+NOTE)
    dims = dict(inner_diameter_mm=3, outer_diameter_mm=6, thickness_mm=.5)
    features = [catalog._feature(VARIANT, 'bore', 'bore', 'bore-3-nominal', 'socket',
                    extent=.5, dims={'d':3, 'depth':.5, 'tolerance':'unspecified'},
                    dof=('tz','rz'), notes='Nominal bore only. Deliberately not a thread-pair key; fit with an M3 screw is unverified.'),
                catalog._plane(VARIANT, 'face-bottom', (0,0,0), (0,0,-1), dims, notes=NOTE),
                catalog._plane(VARIANT, 'face-top', (0,0,.5), (0,0,1), dims, notes=NOTE)]
    family = catalog._family(FAMILY, 'BOM annular shim', 'fastener', 'at-washer', '',
                 ['inner_diameter','outer_diameter','thickness'], '<ID>x<OD>x<thickness>',
                 {'3x6x0.5':dims}, {'kind':'none'}, [], SOURCE, 'washer', notes=NOTE)
    for field in ('material_default_ids_json','material_alternative_ids_json','material_legacy_ids_json'):
        family[field] = '[]'
    variant = catalog._variant(VARIANT, FAMILY, '3x6x0.5', '3x6x0.5 nominal shim',
                  dims, dims, .5, features, notes=NOTE)
    rows = dict(DimensionSource=[source], MechPartFamily=[family],
                MechPartVariant=[variant], MechFeature=features)
    for records in rows.values():
        for row in records: row['provenance_id'] = 'bom-shim-1'
    refuse_collisions(rows, seed_rows())
    if existing_rows is not None: refuse_collisions(rows, existing_rows)
    return dict(schema='polari.opt-in-catalog-bundle.v1', rows=rows, units='mm',
                source_quantity_context={'full_build':50,'upgrade_alternative':15,'add_counts':False},
                installed_instances=[], quantity_rows=[], canonical_seed_changed=False,
                geometry_generator_registered=False, fit_approved=False,
                source_geometry_equivalence=False, limits=NOTE)
