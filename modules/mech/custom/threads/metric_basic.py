"""60-degree metric BASIC reference profile, not manufacturing geometry.

Public lengths are explicitly mm. Actual MathShapes/offset fields use cm.
The same basic boundary separates ideal external solid and internal cavity;
zero-clearance coincidence is not evidence of a usable fit. External rounded
roots, runout, chamfers, ISO965 allowances, tolerance classes and manufacturing
process are deliberately unresolved. No new unsupported shape family is used.
"""
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

VERSION='metric-basic-1'
PROFILE='metric-60deg-basic-flat-reference'
SIZES={'M2':(2.,.4),'M3':(3.,.5)}
ROOT=Path(__file__).resolve().parents[2]
TABLE='custom/upstream/fasteners-wb-fddd07a/FsData/iso4762def.csv'
TABLE_HASH='b7620e4ac90cac13bc713236cfff37aced0dd7cabd674f8a3474a76f9e2a27da'
NOTE=('Basic flat-truncated60deg reference only: unspecified fit, no clearance, '
      'rounded external design root, thread runout, strength, torque or manufacture certification.')


def _j(v):return json.dumps(v,sort_keys=True,allow_nan=False)

def _number(value,name,positive=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or (positive and value<=0):
        raise ValueError(name+' must be '+('positive ' if positive else '')+'finite numeric')
    return float(value)


def thread_spec(size,*,pitch_mm,length_mm,gender,handedness,units,fit_class='unspecified'):
    if units!='mm':raise ValueError('Public input units must explicitly be mm; rows convert to cm')
    if size not in SIZES:raise ValueError('Supported nominal sizes are M2 and M3')
    d,p=SIZES[size]
    pitch=_number(pitch_mm,'pitch_mm',True)
    if pitch!=p:raise ValueError('Pitch does not match supported pinned coarse series')
    length=_number(length_mm,'length_mm',True)
    if gender not in ('internal','external'):raise ValueError('gender must be internal or external')
    if handedness not in ('RH','LH'):raise ValueError('handedness must be RH or LH')
    if fit_class!='unspecified':raise ValueError('Tolerance/fit geometry not implemented; fit_class must be unspecified')
    source=ROOT/TABLE
    if hashlib.sha256(source.read_bytes()).hexdigest()!=TABLE_HASH:raise ValueError('Pinned thread-pitch table hash mismatch')
    h=math.sqrt(3)*pitch/2
    return dict(version=VERSION,size=size,diameter_mm=d,pitch_mm=pitch,length_mm=length,
                gender=gender,handedness=handedness,starts=1,lead_mm=pitch,units=units,
                fit_class=fit_class,profile=PROFILE,H_mm=h,radial_basic_depth_mm=5*h/8,
                basic_minor_diameter_mm=d-5*h/4,basic_pitch_diameter_mm=d-3*h/4,
                external_basic_crest_flat_mm=pitch/8,external_basic_root_flat_mm=pitch/4,
                phase_convention='crest at z=0,theta=0; +theta counterclockwise about +z; z-hand*P*theta/(2pi), RH hand=+1',
                source={'pitch_table':TABLE,'sha256':TABLE_HASH,'commit':'fddd07af422b7d3a69098b32333711c5eeae184c',
                        'table_license':'GPL-2.0-only',
                        'basic_profile_diagram':'https://www.metricmcc.com/images/m_screw_thread-basic_profile.pdf',
                        'diagram_basis':'Supplier2000 basic-profile reference citing ISO68:1973; P/8 crest,P/4 root,5H/8 depth; not current ISO design-profile certification.',
                        'current_standard_scope':'https://www.iso.org/standard/85107.html'},limitations=NOTE)


def _validate(spec):
    rebuilt=thread_spec(spec['size'],pitch_mm=spec['pitch_mm'],length_mm=spec['length_mm'],
                       gender=spec['gender'],handedness=spec['handedness'],units=spec['units'],fit_class=spec['fit_class'])
    for key in ('diameter_mm','starts','lead_mm','profile'):
        if spec.get(key)!=rebuilt[key]:raise ValueError('Unsupported or inconsistent '+key)
    return rebuilt


def boundary_radius_mm(spec,theta_rad,z_mm):
    s=_validate(spec);theta=_number(theta_rad,'theta_rad');z=_number(z_mm,'z_mm')
    p=s['pitch_mm'];hand=1 if s['handedness']=='RH' else -1
    phase=((z-hand*p*theta/(2*math.pi))/p+.5)%1-.5
    cut=min(s['radial_basic_depth_mm'],max(0,math.sqrt(3)*(abs(phase)*p-p/16)))
    return s['diameter_mm']/2-cut


def engagement_kinematics(external,internal,rotation_rad,*,units):
    """Ideal screw coordinate relation only, never mechanical fit certification."""
    if units!='rad':raise ValueError('rotation units must explicitly be rad')
    a,b=_validate(external),_validate(internal)
    if a['gender']!='external' or b['gender']!='internal':raise ValueError('External/internal ordered pair required')
    for key in ('size','pitch_mm','handedness','profile','units','starts'):
        if a[key]!=b[key]:raise ValueError('Incompatible '+key)
    theta=_number(rotation_rad,'rotation_rad');hand=1 if a['handedness']=='RH' else -1
    return {'rotation_rad':theta,'axial_advance_mm':hand*a['pitch_mm']*theta/(2*math.pi),
            'fit_certified':False,'fit_class':'unspecified','basis':'single-start ideal helix relation; insertion depth/contact/clearance not assessed'}


def manager_from_rows(rows):
    return SimpleNamespace(objectTables={k:{v['name']:SimpleNamespace(**v) for v in vv} for k,vv in rows.items()})


def shape_rows(spec,*,name,outer_radius_mm=None):
    """Emit actual supported blank/anchor/offset and executable matrix rows.

    Internal profile requires an explicit cylindrical envelope radius: this is
    a mathematical test coupon, not an invented nut exterior or material.
    External uses intersect(blank, threaded solid); internal subtracts cavity.
    """
    from mathshapes.custom.shape_anchor import offset_equation_rows
    s=_validate(spec)
    if not isinstance(name,str) or not name.strip():raise ValueError('Explicit nonempty row name required')
    internal=s['gender']=='internal'
    if internal:
        outer=_number(outer_radius_mm,'outer_radius_mm',True)
        if outer<=s['diameter_mm']/2:raise ValueError('Internal envelope must exceed major radius')
    else:
        if outer_radius_mm is not None:raise ValueError('External blank envelope is defined by major radius')
        outer=s['diameter_mm']/2
    length=s['length_mm']/10;p=s['pitch_mm']/10;r=s['diameter_mm']/20
    # n=-z at bottom cap, ray along+z, reference away => local u=x,v=y,w=z.
    blank=dict(name=name+'-blank',family='primitive',primitive_kind='cylinder',
               parameters_json=_j({'radius':outer/10,'height':length,'axis':'z','center':[0,0,length/2]}),
               notes=NOTE,provenance_id=VERSION)
    anchor=dict(name=name+'-axis',shape_ref=blank['name'],ray_origin_json='[0,0,-1]',ray_dir_json='[0,0,1]',
                hit_json='[0,0,0]',normal_json='[0,0,-1]',reference='away',basis='exact',notes=NOTE)
    # Clipped triangular radial wave: crest flat P/8, root flat P/4.
    expr='sqrt(u*u+v*v) - (R-lmin(depth,lmax(0,sqrt(3)*(abs(frac((w-hand*P*atan2(v,u)/(2*pi))/P+0.5)-0.5)*P-P/16))))'
    offset=dict(name=name+'-thread',anchor_ref=anchor['name'],mode='custom',
                extent_json=_j({'w':[0,length]}),surface_eq_json=_j({'expr':expr,'operands':{}}),
                parameters_json=_j({'R':r,'P':p,'depth':s['radial_basic_depth_mm']/10,'hand':1 if s['handedness']=='RH' else -1}),
                op='subtract' if internal else 'intersect',result_shape_ref='',approx_reason='',notes=NOTE,provenance_id=VERSION)
    rows={'MathShapeDefinition':[blank],'ShapeAnchor':[anchor],'AnchoredOffset':[offset]}
    emitted=offset_equation_rows(manager_from_rows(rows),offset['name'])
    if not emitted.get('ok'):raise ValueError('MathShapes field emission refused: '+str(emitted))
    rows.update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    return {'spec':s,'shape_units':'cm','mm_per_shape_unit':10,'outer_radius_mm':outer,
            'field_ref':emitted['equationRefs']['field'],'offset_ref':offset['name'],'rows':rows,
            'representation':'Supported custom AnchoredOffset composed field; no direct MathShapeDefinition thread primitive.','fit_certified':False}


def main():
    """Export opt-in examples; never import into a live manager."""
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',required=True)
    args=parser.parse_args();out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    examples=[]
    for size,(_,pitch) in SIZES.items():
        for gender in ('external','internal'):
            for hand in ('RH','LH'):
                s=thread_spec(size,pitch_mm=pitch,length_mm=3,gender=gender,handedness=hand,units='mm')
                name=f'{size.lower()}-{gender}-{hand.lower()}-basic'
                bundle=shape_rows(s,name=name,**({'outer_radius_mm':2.} if gender=='internal' else {}))
                path=out/(name+'.json');path.write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n')
                examples.append({'path':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                                 'field_ref':bundle['field_ref'],'fit_certified':False})
    (out/'EXAMPLES.json').write_text(json.dumps({'version':VERSION,'examples':examples,'limitations':NOTE},indent=2)+'\n')

if __name__=='__main__':main()
