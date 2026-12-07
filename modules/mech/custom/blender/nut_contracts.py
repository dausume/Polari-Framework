"""Final-field-bound nut display meshes; no physical left-handed asset inferred."""
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'modules'))
from mech.custom.threads.metric_basic import boundary_radius_mm,manager_from_rows
from matrices.matrix_equation_executor import evaluate_equation


def validate_nut_bundle(bundle,physical_asset=False):
    if bundle['shape_units']!='cm' or bundle['mm_per_shape_unit']!=10:raise ValueError('Nut math units mismatch')
    nut=bundle['nut_spec'];thread=bundle['spec']
    if nut['units']!='mm' or nut['phase_units']!='rad' or nut['thread']!=thread:raise ValueError('Nut/thread coordinate contract mismatch')
    if thread['gender']!='internal' or thread['handedness'] not in ('RH','LH'):raise ValueError('Unsupported nut thread')
    if physical_asset and thread['handedness']=='LH':raise ValueError('No left-handed physical asset supplied')
    if nut['profile'] not in ('hex','square') or nut['sides']!={'hex':6,'square':4}[nut['profile']]:raise ValueError('Polygon identity mismatch')
    for key in ('af_mm','height_mm'):
        if type(nut[key]) not in (int,float) or not math.isfinite(nut[key]) or nut[key]<=0:raise ValueError('Invalid nut dimensions')
    if not math.isfinite(nut['phase_rad']):raise ValueError('Invalid polygon phase')
    if bundle['field_ref']!=bundle['offset_ref']+'--field':raise ValueError('Must consume final polygon/thread field, not blank')
    equations={r['name']:r for r in bundle['rows']['MatrixEquationDefinition']}
    if bundle['field_ref'] not in equations:raise ValueError('Final field absent')
    return bundle


def nut_mesh(bundle,segments=96,levels=72):
    validate_nut_bundle(bundle);nut=bundle['nut_spec'];vertices=[];faces=[]
    apothem=nut['af_mm']/2;phase=nut['phase_rad'];sides=nut['sides'];height=nut['height_mm']
    for outer in (False,True):
        for j in range(levels+1):
            z=height*j/levels
            for i in range(segments):
                angle=2*math.pi*i/segments
                radius=apothem/max(math.cos(angle-phase-k*2*math.pi/sides) for k in range(sides)) if outer else boundary_radius_mm(bundle['spec'],angle,z)
                vertices.append((radius*math.cos(angle)*.001,radius*math.sin(angle)*.001,z*.001))
    stride=(levels+1)*segments
    for layer in (0,1):
        for j in range(levels):
            for i in range(segments):
                a=layer*stride+j*segments+i;b=layer*stride+j*segments+(i+1)%segments
                quad=(a,b,b+segments,a+segments)
                faces.append(tuple(reversed(quad)) if layer==0 else quad)
    for i in range(segments):
        k=(i+1)%segments
        faces.append((i,stride+i,stride+k,k))
        a=levels*segments+i;b=levels*segments+k
        faces.append((a,b,stride+b,stride+a))
    return vertices,faces


def probe_final_field(bundle):
    """Probe actual supplied MatrixEquation rows against independent boundaries."""
    validate_nut_bundle(bundle);nut=bundle['nut_spec'];mgr=manager_from_rows(bundle['rows'])
    field=mgr.objectTables['MatrixEquationDefinition'][bundle['field_ref']];count=0
    def check(point,inside):
        nonlocal count
        value=float(evaluate_equation(field,{'p':[v/10 for v in point]+[1.]},manager=mgr))
        if not math.isfinite(value) or (value<0)!=inside:raise ValueError('Final field disagrees with display boundary')
        count+=1
    for i in range(24):
        theta=i*math.pi/6;z=.15+(nut['height_mm']-.3)*i/23;r=boundary_radius_mm(bundle['spec'],theta,z)
        for delta in (-.005,.005):check([(r+delta)*math.cos(theta),(r+delta)*math.sin(theta),z],delta>0)
    for k in range(nut['sides']):
        theta=nut['phase_rad']+2*math.pi*k/nut['sides']
        for delta in (-.005,.005):
            r=nut['af_mm']/2+delta;check([r*math.cos(theta),r*math.sin(theta),nut['height_mm']/2],delta<0)
    for z in (-.005,nut['height_mm']+.005):check([2,0,z],False)
    return dict(final_field_ref=bundle['field_ref'],membership_probes=count,passed=True,field_magnitude_is_distance=False)
