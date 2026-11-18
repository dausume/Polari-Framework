# SPDX-License-Identifier: GPL-3.0-or-later
# Analytic field adaptation of NopSCADlib extrusion.scad, Chris Palmer2020.
"""Executable material field for the pinned Nop MakerbeamXL abstraction only.

Supported box+custom AnchoredOffset and actual Matrix rows; not a new shape
family. Public dimensions mm, shape coordinates cm. Not exact Voron geometry,
not a true Euclidean signed-distance field, fit or manufacturing certification.
"""
import json
import math
from types import SimpleNamespace
from .makerbeam_xl import profile_spec

VERSION='nop-makerbeam-xl-field-1'
NOTE='Pinned Nop MakerbeamXL analytic material field; corner centres±5.175mm. Distinct from exact Voron±5mm profile/fillets; no material, tapping, fit or true-distance claim.'


def _j(value):return json.dumps(value,sort_keys=True,allow_nan=False)

def manager_from_rows(rows):
    return SimpleNamespace(objectTables={k:{r['name']:SimpleNamespace(**r) for r in values} for k,values in rows.items()})


def _combine(op,items):
    if len(items)==1:return items[0]
    mid=len(items)//2
    return f'{op}({_combine(op,items[:mid])},{_combine(op,items[mid:])})'


def _rect(x,y,cx,cy,hx,hy):
    return f'lmax(abs(({x})-({cx}))-({hx}),abs(({y})-({cy}))-({hy}))'


def _circle(x,y,cx,cy,r):
    return f'sqrt((({x})-({cx}))*(({x})-({cx}))+(({y})-({cy}))*(({y})-({cy})))-({r})'


def _rotate_inverse(degrees):
    c=math.cos(math.radians(degrees));s=math.sin(math.radians(degrees))
    c=0. if abs(c)<1e-14 else c;s=0. if abs(s)<1e-14 else s
    return f'({c!r}*u+{s!r}*v)',f'({-s!r}*u+{c!r}*v)'


def field_rows(length_mm,*,name,units):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    if units!='mm':raise ValueError('Public length units must explicitly be mm; rows use cm')
    if not isinstance(name,str) or not name.strip():raise ValueError('Nonempty row name required')
    spec=profile_spec(length_mm);d=spec['dimensions_mm'];L=d['L']/10
    params={'width':d['W']/10,'core':d['sq']/10,'wall':d['t']/10,'spar':d['st']/10,'fillet':d['f']/10,
            'cornerSpan':(d['W']-d['cw'])/20,'innerSpan':(d['W']-d['cwi'])/20,
            'centerRadius':abs(d['d1'])/20,'cornerRadius':abs(d['d2'])/20,
            'sparLength':(d['W']/math.sqrt(2)-(d['W']-d['cwi'])/math.sqrt(2)-d['sq']/2+d['st']*(1+math.tan(math.pi/8)))/10}
    parts=[_rect('u','v','0','0','core/2','core/2')]
    for angle in (45,135,225,315):
        x,y=_rotate_inverse(angle)
        parts.append(_rect(x,y,'core/2-spar/2+sparLength/2','0','sparLength/2','spar/2'))
    for angle in (0,90,180,270):
        x,y=_rotate_inverse(angle)
        corner=_combine('lmin',[
            _rect(x,y,'-width/2+fillet+(cornerSpan-fillet)/2','-width/2+wall/2','(cornerSpan-fillet)/2','wall/2'),
            _rect(x,y,'-width/2+wall/2','-width/2+fillet+(cornerSpan-fillet)/2','wall/2','(cornerSpan-fillet)/2'),
            _circle(x,y,'-width/2+fillet','-width/2+fillet','fillet'),
            _rect(x,y,'-width/2+fillet+(innerSpan-fillet)/2','-width/2+fillet+(innerSpan-fillet)/2','(innerSpan-fillet)/2','(innerSpan-fillet)/2')])
        bore=_circle(x,y,'-width/2+innerSpan/2','-width/2+innerSpan/2','cornerRadius')
        # Preserve source constructive ordering: bore only its corner before union.
        parts.append(f'lmax(({corner}),-({bore}))')
    section=f'lmax(({_combine("lmin",parts)}),-({_circle("u","v","0","0","centerRadius")}))'
    blank=dict(name=name+'-blank',family='primitive',primitive_kind='box',parameters_json=_j({'size':[d['W']/10,d['H']/10,L],'center':[0,0,L/2]}),notes=NOTE,provenance_id=VERSION)
    anchor=dict(name=name+'-axis',shape_ref=blank['name'],ray_origin_json='[0,0,-1]',ray_dir_json='[0,0,1]',hit_json='[0,0,0]',normal_json='[0,0,-1]',reference='away',basis='exact',notes=NOTE)
    offset=dict(name=name+'-profile',anchor_ref=anchor['name'],mode='custom',extent_json=_j({'w':[0,L]}),surface_eq_json=_j({'expr':section,'operands':{}}),parameters_json=_j(params),op='intersect',result_shape_ref='',approx_reason='',notes=NOTE,provenance_id=VERSION)
    rows={'MathShapeDefinition':[blank],'ShapeAnchor':[anchor],'AnchoredOffset':[offset]}
    emitted=offset_equation_rows(manager_from_rows(rows),offset['name'])
    if not emitted.get('ok'):raise ValueError('Makerbeam field emission refused: '+str(emitted))
    rows.update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    return {'schema':'polari.nop-makerbeam-xl-material-field.v1','version':VERSION,'profile_spec':spec,'shape_units':'cm','mm_per_shape_unit':10,'datum':'Local section centreXY0; beam extendsZ0..L; no source-printer placement assigned','rows':rows,'field_ref':emitted['equationRefs']['field'],'offset_ref':offset['name'],'construction':'union(square core,4diagonal spars,4locally bored rounded corner unions), subtractcentralbore, intersectfinitebox','representation':NOTE,'fit_certified':False}
