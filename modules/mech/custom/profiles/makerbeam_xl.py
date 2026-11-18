# SPDX-License-Identifier: GPL-3.0-or-later
# Profile data adapted from NopSCADlib, Copyright Chris Palmer 2020.
"""MakerBeam XL design dimensions, interface frames and opt-in mech rows.

Units are mm unless named otherwise. This is a mathematical profile specification,
a NopSCADlib mathematical abstraction, not exact Voron master geometry,
not a purchased stock identity or a claim that a vendor's current part matches it.
No unsupported MathShapeDefinition family is emitted: current mathshapes only
supports primitive/quadric/CSG in cm, not a named slotted extrusion profile.
"""
import hashlib
import json
import math
from pathlib import Path

VERSION = 'makerbeam-xl-profile-1'
PROFILE_KEY = 'makerbeam-xl'
SOURCE_COMMIT = '00ec2898c0a2cdebd446f0175671b633d5ae7d5f'
SOURCE_PATH = 'custom/upstream/nopscadlib-00ec289/vitamins/extrusions.scad'
SOURCE_SHA256 = '63cad768d99c770215e83b3c2b71b01a9c2e4e5109afed1c9ae7fea0eb06ecd1'
GEOMETRY_PATH = 'custom/upstream/nopscadlib-00ec289/vitamins/extrusion.scad'
GEOMETRY_SHA256 = '55f8be03d8fa0b9e40853b7003ff02dab4c6d85136848290ace91aeb8b513c7e'
_DIMS = dict(W=15., H=15., d1=-2.55, d2=-2.55, sq=5., cw=3., cwi=5.7,
             t=1.1, st=2., f=.25)
ROOT = Path(__file__).resolve().parents[2]


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + ' must be a positive finite number')
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + ' must be a positive finite number')
    return value


def _basis(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + ' must explicitly identify evidence')
    return value.strip()


def source_record():
    """Verify the retained source bytes before declaring provenance."""
    if hashlib.sha256((ROOT / GEOMETRY_PATH).read_bytes()).hexdigest() != GEOMETRY_SHA256:
        raise ValueError('Pinned MakerBeam XL geometry source hash mismatch')
    path = ROOT / SOURCE_PATH
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError('Pinned MakerBeam XL dimension source hash mismatch')
    return dict(name='nopscadlib:makerbeam-xl-profile', display_name='MakerBeam XL profile tuple',
                url=f'https://github.com/nophead/NopSCADlib/blob/{SOURCE_COMMIT}/vitamins/extrusions.scad',
                commit=SOURCE_COMMIT, path=SOURCE_PATH, sha256=SOURCE_SHA256, bytes=len(raw),
                fetched='2026-11-03', license_spdx='GPL-3.0-or-later',
                license_url='custom/upstream/nopscadlib-00ec289/COPYING',
                license_statement='NopSCADlib header: GNU General Public License version 3 or later.',
                verification_method='header', rows_imported=1, rows_rejected_json='[]',
                notes='MakerbeamXL tuple line24. Hole sign semantics from vitamins/extrusion.scad: negative circular diameter, positive square side.',
                is_prior=True, provenance_id=VERSION)


def profile_spec(length_mm):
    """Return independent serializable parameters; length is an explicit design knob."""
    length = _positive(length_mm, 'length_mm')
    dims = dict(_DIMS, L=length)
    corner = dims['W']/2 - (dims['W']-dims['cwi'])/4
    bores = [{'center_xy_mm':[0., 0.], 'diameter_mm':abs(dims['d1'])}]
    bores += [{'center_xy_mm':[x*corner, y*corner], 'diameter_mm':abs(dims['d2'])}
              for x in (-1, 1) for y in (-1, 1)]
    # Right-handed frames: x cross y = z, with slot z along beam.
    frames = [dict(name='end:0', kind='face', key=PROFILE_KEY+'/end',
                   origin_mm=[0.,0.,0.], x_axis=[1,0,0], y_axis=[0,-1,0], z_axis=[0,0,-1]),
              dict(name='end:L', kind='face', key=PROFILE_KEY+'/end',
                   origin_mm=[0.,0.,length], x_axis=[1,0,0], y_axis=[0,1,0], z_axis=[0,0,1])]
    for side, normal in [('+x',[1,0,0]),('-x',[-1,0,0]),('+y',[0,1,0]),('-y',[0,-1,0])]:
        frames.append(dict(name='slot:'+side, kind='slot', key=PROFILE_KEY+'/slot',
                           origin_mm=[7.5*normal[0],7.5*normal[1],0.],
                           x_axis=normal, y_axis=[-normal[1],normal[0],0], z_axis=[0,0,1],
                           outward_normal=normal, extent_mm=length))
    return dict(schema='polari.profile-spec.v1', profile_key=PROFILE_KEY, version=VERSION,
                dimensions_mm=dims, recess=False, corner_holes=True, bores=bores,
                datum='cross-section center at end0; beam extends along +z', frames=frames,
                source=source_record(), geometry_source={'path':GEOMETRY_PATH, 'sha256':GEOMETRY_SHA256,
                    'commit':SOURCE_COMMIT, 'license_spdx':'GPL-3.0-or-later'}, stock_identity=None, material=None,
                machining={'end_taps':None,'access_holes':None,'basis':'not specified'},
                limitations=['NopSCADlib mathematical abstraction, not exact Voron/vendor profile: independently measured section areas differ (Nop109.74088972803452 vs Voron112.7802069123462 mm2); corner centers ±5.175 vs ±5.0 mm.',
                             'Interface keys and frames classify nominal references only; no physical compatibility or fit guarantee.',
                             'No load ratings, tolerances, tap threads or vendor stock identity inferred.',
                             'Not E1515, not slot-B6/15; bores describe source subtraction primitives, not a fit guarantee.',
                             'Corner bores subtract from corner unions before merging spars, per source CSG order.'])


def volume_and_mass(length_mm, *, area_mm2, area_basis, density_kg_m3=None, density_basis=None):
    """Integrate a caller-validated uniform section; no invented area or material.

    area_basis must identify a validated 2D/CAD section measurement. No second
    moments are inferred from area alone. Density is optional but requires basis.
    """
    length = _positive(length_mm, 'length_mm')
    area = _positive(area_mm2, 'area_mm2')
    if area >= _DIMS['W']*_DIMS['H']:
        raise ValueError('area_mm2 must be below the profile bounding rectangle')
    result = dict(area_mm2=area, area_basis=_basis(area_basis, 'area_basis'),
                  volume_mm3=area*length, mass_kg=None,
                  second_moments_mm4=None, basis='uniform section area * length; caller-supplied validated area')
    if not math.isfinite(result['volume_mm3']):
        raise ValueError('volume overflow')
    if density_kg_m3 is None:
        if density_basis is not None:
            raise ValueError('density_basis without density_kg_m3')
    else:
        density = _positive(density_kg_m3, 'density_kg_m3')
        result.update(density_kg_m3=density, density_basis=_basis(density_basis,'density_basis'),
                      mass_kg=result['volume_mm3']*1e-9*density)
        if not math.isfinite(result['mass_kg']):
            raise ValueError('mass overflow')
    return result


def opt_in_rows(length_mm):
    """Row dictionaries for explicit caller review/import; no manager or DB writes."""
    spec = profile_spec(length_mm)
    length = spec['dimensions_mm']['L']
    # repr preserves distinct finite float lengths; no rounded identity collisions.
    suffix = repr(length).removesuffix('.0')
    name = 'extrusion-makerbeam-xl-L'+suffix
    j = lambda x: json.dumps(x, sort_keys=True, allow_nan=False)
    features = []
    for frame in spec['frames']:
        slot = frame['kind']=='slot'
        dims = ({'opening':3., 'inner_width':5.7, 'tab_thickness':1.1,
                 'spar_thickness':2., 'outward_normal':frame['outward_normal']}
                if slot else {'W':15., 'H':15., 'normal':frame['z_axis']})
        dims['frame_x_axis'] = frame['x_axis']
        dims['frame_y_axis'] = frame['y_axis']
        features.append(dict(name=name+':'+frame['name'], variant_ref=name,
                             kind=frame['kind'], key=frame['key'], role='channel' if slot else 'plane',
                             origin_json=j(frame['origin_mm']), axis_json=j(frame['z_axis']),
                             extent_mm=length if slot else -1., dims_json=j(dims),
                             dof_free_json=j(['tz'] if slot else ['tx','ty','rz']),
                             load_rating_json='{}', basis='derived', is_prior=True,
                             provenance_id=VERSION, notes='NopSCADlib abstraction frame classification only; no physical compatibility, load or fit guarantee.'))
    family = dict(name='extrusion-makerbeam-xl', display_name='MakerBeam XL mathematical profile',
                  category='frame', dimension_source_ref=spec['source']['name'],
                  variant_axes_json=j(['profile_series','cut_length']), size_key_rule='makerbeam-xl-L<cut_length>',
                  dimension_table_json=j({PROFILE_KEY:_DIMS}),
                  length_rule_json=j({'kind':'continuous','min':0,'min_exclusive':True,'units':'mm'}),
                  generator='', interfaces_json='[]', provenance_id=VERSION,
                  notes='Opt-in design dimensions, not a procurement stock row; positive finite cut length. Geometry generator binding remains explicit.')
    variant = dict(name=name, family_ref=family['name'], size_key='makerbeam-xl-L'+suffix,
                   designation='MakerBeam XL design profile, '+suffix+' mm',
                   axis_values_json=j({'profile_series':PROFILE_KEY,'cut_length':length}),
                   dims_json=j(spec['dimensions_mm']), length_mm=length, mass_g=-1., mass_g_basis='undetermined',
                   interfaces_json=j([f['name'] for f in features]), item_ref='', provenance_id=VERSION,
                   notes='Material, stock identity and machining unresolved; raw signed d1/d2 follow upstream hole semantics.')
    return {'DimensionSource':[spec['source']], 'MechPartFamily':[family],
            'MechPartVariant':[variant], 'MechFeature':features}
