"""@module mech.custom.freecad.desk_validation
Dimensional admissibility for the CX-035 desk prototype, not load certification.
Pure arithmetic used by the FreeCAD export worker; no routes or project proxies.
"""
import math

RANGES={'DeskWidth':(600,2000),'DeskDepth':(400,900),'DeskHeight':(600,1000),
        'GridX':(1,6),'GridY':(1,6),'CassetteRows':(1,6),'HeightUnits':(3,12)}
COUNTS={'GridX','GridY','CassetteRows','HeightUnits'}
SELECTORS=('FrameFamily','SlideFamily','TopMaterial','BoxMaterial')
POSITIVE=('TopThickness','RowClearance','RunnerWidth','RunnerHeight','RunningClearance',
          'CassetteMargin','FrontThickness','BaseClearance','BinWall','MagnetDiameter','MagnetDepth','ScrewDiameter','ScrewDepth','RunnerClearance')
FIXED={'Pitch':42,'PlateHeight':4.75,'SlideLength':300,'BearingWidth':12.7,'SlideHeight':45,
       'RunnerRailWidth':20,'RunnerHeadWidth':8,'RunnerHeadThickness':1,'RunnerShoeWidth':14,'RunnerShoeThickness':2.5}
INPUT_NAMES=tuple(RANGES)+SELECTORS+POSITIVE+tuple(FIXED)


def validate(values):
    """Return named violations and measured margins. Empty issues means these checks pass."""
    issues=[];margins={}
    def issue(code,message):issues.append({'code':code,'message':message})
    for name in INPUT_NAMES:
        if name not in values or not isinstance(values[name],(int,float)) or not math.isfinite(values[name]):issue('invalid-number',name+' must be a finite number')
    if issues:return {'issues':issues,'margins_mm':margins}
    for name,(lo,hi) in RANGES.items():
        if not lo<=values[name]<=hi:issue('range',f'{name} must be within {lo}..{hi}')
        if name in COUNTS and values[name]!=int(values[name]):issue('integer-count',name+' must be an integer')
    for name in SELECTORS:
        if values[name] not in (0,1):issue('selector',name+' must be 0 or 1')
    for name in POSITIVE:
        if values[name]<=0:issue('positive',name+' must be positive')
    for name,wanted in FIXED.items():
        if abs(values[name]-wanted)>1e-9:issue('fixed-profile',f'{name} is fixed at {wanted} for the current catalogue profile')
    if not .25<=values['RunnerClearance']<=.5:issue('runner-clearance','RunnerClearance must be within the measured prototype range 0.25..0.5 mm')
    if abs(values['RunnerWidth']-(values['RunnerRailWidth']+values['RunnerClearance']+values['RunnerShoeThickness']))>1e-9:issue('runner-stack','RunnerWidth must equal rail width + clearance + shoe thickness')
    if abs(values['RunnerHeight']-values['RunnerRailWidth'])>1e-9:issue('runner-height','RunnerHeight must equal the 2020 rail height')
    if issues:return {'issues':issues,'margins_mm':margins}
    v=values;wall=3 if v['BoxMaterial']==0 else 6;sw=v['BearingWidth'] if v['SlideFamily']==0 else v['RunnerWidth'];fd=20 if v['FrameFamily']==0 else 40
    width=v['Pitch']*v['GridX']+2*wall+2*v['RunningClearance'];depth=v['Pitch']*v['GridY']+2*wall+2*v['RunningClearance']
    height=v['HeightUnits']*7+v['PlateHeight']+wall;pitch=height+v['RowClearance'];leg=v['DeskHeight']-v['TopThickness']
    margins={'cassette_right_to_frame':v['DeskWidth']-20-(40+width+2*sw+v['CassetteMargin']),
             'cassette_top_to_desktop':leg-(120+pitch*v['CassetteRows']),
             'slide_rear_to_frame':v['DeskDepth']-fd-(40+v['SlideLength']),
             'drawer_rear_to_frame':v['DeskDepth']-fd-(40+depth),
             'drawer_depth_within_cassette':v['SlideLength']-depth,
             'bin_top_to_next_drawer_floor':pitch-wall-(v['HeightUnits']*7+4),
             'bin_wall_to_half_cell':(v['Pitch']-0.5)/2-v['BinWall']}
    for name,margin in margins.items():
        if margin<0 or (name=='bin_wall_to_half_cell' and margin==0):issue('fit:'+name,f'{name}: {margin:g} mm clearance')
    if v['BaseClearance']>(v['Pitch']-41.5)/2:issue('plate-mouth-overlap','BaseClearance exceeds half the 0.5-mm cell gap; adjacent pocket mouths overlap')
    if leg<=0:issue('frame-height','Top thickness leaves no positive leg length')
    return {'issues':issues,'margins_mm':margins,'scope':'dimension/domain checks only; no stiffness, fastener capacity, runner capture or fabrication approval'}
