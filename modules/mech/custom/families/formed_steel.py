"""Roll-formed angle, returned-lip channel and seam-welded hollow section in mm.

The length axis is +Z. Straight walls and concentric constant-thickness bends
are shared by the volume calculation and the CAD worker. Catalogue envelopes
and study dimensions have separate provenance. No structural rating is inferred.
"""
import hashlib
import json
import math

VERSION = 'formed-steel-1'
ANGLE = 'steel-slotted-angle'
STRUT = 'steel-strut-channel'
TUBE = 'steel-welded-tube'
SOURCES = {
    ANGLE: ('Dexion slotted angle', 'https://www.dexion.com/products/shelving/slotted-angle/',
            'Leg sizes and gauges from Dexion. Bend radius and regular punch layout are study inputs.'),
    STRUT: ('Unistrut P1000 series', 'https://dam.atkore.com/api/public/content/27a81943cea94188a6024efa04eb221f?v=4a00f311',
            'P1000 envelope and T, WT and HS punch dimensions and spacing from Atkore catalogue p.67. Lip curl, cut phase and bend radii are study inputs.'),
    TUBE: ('Steel Tube Institute, Heat Treating HSS', 'https://steeltubeinstitute.org/resources/heat-treating-hss/',
           'ERW forming routes are sourced. Both metric section sizes, wall and corner radii are study inputs.')
}
# width, height, wall, inside radius, forming route, punch pattern
SECTIONS = {
    ANGLE: {
        'equal-140-study': (36, 36, 1.75, 2, 'roll-formed-strip', 'both-legs'),
        'equal-160-study': (41, 41, 2, 2, 'roll-formed-strip', 'both-legs'),
        'unequal-260-study': (66, 44, 2.5, 2.5, 'roll-formed-strip', 'both-legs'),
        'unequal-225-study': (62, 41, 2, 2.5, 'roll-formed-strip', 'both-legs')},
    STRUT: {
        'p1000-study': (41.275, 41.275, 2.667, 2, 'roll-formed-strip', 'plain'),
        'p1000hs-study': (41.275, 41.275, 2.667, 2, 'roll-formed-strip', 'slotted-web'),
        'p1000wt-study': (41.275, 41.275, 2.667, 2, 'roll-formed-strip', 'slotted-web'),
        'p1000t-study': (41.275, 41.275, 2.667, 2, 'roll-formed-strip', 'slotted-web'),
        'back-to-back-41-study': (41, 41, 2.5, 2, 'back-to-back-welded-channels', 'plain')},
    TUBE: {
        'square-40-study': (40, 40, 2, 2, 'direct-formed-erw', 'plain'),
        'rect-60x40-study': (60, 40, 2, 2, 'round-erw-then-shaped', 'plain')},
}


def build(family, options):
    """Resolve a reproducible nominal cut. Reject a cut through a punch in this first model."""
    if family not in SECTIONS or not isinstance(options, dict):
        raise ValueError('Expected a formed-steel family and a JSON object')
    section = options.get('section', next(iter(SECTIONS[family])))
    if not isinstance(section, str) or section not in SECTIONS[family]:
        raise ValueError('Unknown section for ' + family)
    w, h, t, r, route, pattern = SECTIONS[family][section]
    params = dict(section=section, width_mm=w, height_mm=h, wall_mm=t, inside_radius_mm=r,
                  length_mm=300, route=route, pattern=pattern)
    if family == STRUT:
        params.update(return_mm=4, curl_inside_radius_mm=2.5)
    if family != TUBE:
        params.update(slot_width_mm=14.2875 if family == STRUT else 8,
                      slot_length_mm=28.575 if family == STRUT else 16,
                      pitch_mm=50.8 if family == STRUT else 25, first_mm=25.4 if family == STRUT else 12.5)
    # Atkore pierced options, catalogue p.67. Cut phase is a study choice.
    if section in ('p1000wt-study', 'p1000hs-study'):
        width, length, pitch = ((17.4625, 50.8, 76.2) if section == 'p1000wt-study'
                                else (14.2875, 14.2875, 47.625))
        params.update(slot_width_mm=width, slot_length_mm=length, pitch_mm=pitch, first_mm=pitch/2)
    if 'punch_rows' in options:
        params['punch_rows'] = []
        params['pattern'] = 'explicit'
    if set(options) - set(params):
        raise ValueError('Unknown section parameters: ' + ', '.join(sorted(set(options) - set(params))))
    params.update(options)
    for key, val in params.items():
        if key.endswith('_mm'):
            if type(val) not in (float, int) or not math.isfinite(val) or not 0 < val <= 10000:
                raise ValueError(key + ' must be finite and in (0,10000] mm')
            params[key] = float(val)
    w,h,t,r,L = (params[k] for k in ('width_mm','height_mm','wall_mm','inside_radius_mm','length_mm'))
    if L < 0.01:
        raise ValueError('Cut length must be at least 0.01 mm')
    pattern = params['pattern']
    permitted = {ANGLE: ('both-legs','web-only','side-only'), STRUT: ('plain','slotted-web'), TUBE: ('plain',)}
    routes = ('round-erw-then-shaped','direct-formed-erw') if family == TUBE else ('roll-formed-strip',)
    if family == STRUT:
        routes += ('back-to-back-welded-channels',)
    if params['route'] not in routes or pattern not in permitted[family] + ('explicit',):
        raise ValueError('Forming route or punch pattern incompatible with section')
    # Rectangular wall patches (x, y, width, height) and concentric bends
    # (centre x, centre y, inside radius, start angle in degrees, sweep).
    R = r + t
    rects, bends = [], []
    if family == ANGLE:
        rects.extend([(R,0,w-R,t),(0,R,t,h-R)])
        bends.append((R,R,r,180,90))
    elif family == TUBE:
        rects.extend([(R,0,w-2*R,t),(R,h-t,w-2*R,t),(0,R,t,h-2*R),(w-t,R,t,h-2*R)])
        bends.extend([(R,R,r,180,90),(w-R,R,r,270,90),(w-R,h-R,r,0,90),(R,h-R,r,90,90)])
    else:
        curl, lip = params['curl_inside_radius_mm'] + t, params['return_mm']
        if 4*curl >= w or h-curl-lip <= R:
            raise ValueError('Channel returns must clear the web bends and leave an open throat')
        rects.extend([(R,0,w-2*R,t),(0,R,t,h-curl-R),(w-t,R,t,h-curl-R),
                      (2*curl-t,h-curl-lip,t,lip),(w-2*curl,h-curl-lip,t,lip)])
        bends.extend([(R,R,r,180,90),(w-R,R,r,270,90),
                      (curl,h-curl,curl-t,0,180),(w-curl,h-curl,curl-t,0,180)])
    if any(dx <= 0 or dy <= 0 for x,y,dx,dy in rects):
        raise ValueError('Walls and bend radii must leave a straight section')
    area = sum(dx*dy for x,y,dx,dy in rects) + sum(
        math.radians(sweep)*((ri+t)**2-ri**2)/2 for x,y,ri,start,sweep in bends)
    punches = []
    if ('punch_rows' in params) != (pattern == 'explicit'):
        raise ValueError('Explicit patterns require punch_rows and replace the repeating layout')
    if pattern == 'explicit':
        punches = explicit_rows(params['punch_rows'], family, w, h, L, R, params)
        params['punch_rows'] = punches
    elif pattern != 'plain':
        width,length,pitch,first = (params[k] for k in ('slot_width_mm','slot_length_mm','pitch_mm','first_mm'))
        if length < width or pitch <= length or not length/2 < first <= pitch:
            raise ValueError('Invalid obround width, length, pitch or first station')
        count = max(0, math.floor((L-length/2-first)/pitch)+1)
        if first+(count-1)*pitch+length/2 == L or first+count*pitch-length/2 <= L or first-pitch+length/2 >= 0:
            raise ValueError('Cut intersects a punch; select a different cut phase or length')
        if count > 2000:
            raise ValueError('A single member supports up to 2000 stations per wall')
        for face in ('web','side'):
            if (face == 'web' and pattern == 'side-only') or (face == 'side' and pattern not in ('side-only','both-legs')):
                continue
            span = w if face == 'web' else h
            if span/2-width/2 <= R:
                raise ValueError('Punch must clear the bend tangent')
            punches.append(dict(face=face, transverse_mm=span/2, stations_mm=[first+i*pitch for i in range(count)]))

    copies = 2 if params['route'] == 'back-to-back-welded-channels' else 1
    volume = area*L - sum(len(row['stations_mm']) * punch_area(row.get('width_mm', params.get('slot_width_mm')),
                                                          row.get('length_mm', params.get('slot_length_mm'))) * t
                          for row in punches)
    revision = hashlib.sha256(json.dumps([VERSION,family,params],sort_keys=True,allow_nan=False).encode()).hexdigest()
    return dict(family=family, parameters=params, identity=revision, rectangles=rects, bends=bends,
                punches=punches, copies=copies, area_mm2=area*copies, volume_mm3=volume*copies)


def punch_area(width, length):
    return width * (length - width) + math.pi * (width / 2)**2


def explicit_rows(rows, family, w, h, length, bend, params):
    """Local web (y=0) and side (x=0) rows, z from the cut start. Check capsule overlap."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError('Expected 1..64 punch rows')
    accepted = []
    prior = {'web': [], 'side': []}
    for row in rows:
        fields = {'face', 'width_mm', 'length_mm', 'transverse_mm', 'stations_mm'}
        if not isinstance(row, dict) or set(row) != fields or row['face'] not in ('web','side'):
            raise ValueError('Invalid punch row')
        face = row['face']
        width, overall, offset = (row[k] for k in ('width_mm','length_mm','transverse_mm'))
        stations = row['stations_mm']
        if not isinstance(stations, list) or not stations or len(prior[face])+len(stations)>2000:
            raise ValueError('Expected 1..2000 stations per wall')
        if any(type(n) not in (int,float) or not math.isfinite(n) for n in [width, overall, offset, *stations]):
            raise ValueError('Punch coordinates must be finite mm')
        span = w if face == 'web' else h
        far = span if family == ANGLE else span - bend
        if family == STRUT and face == 'side':
            far = h - params['curl_inside_radius_mm'] - params['wall_mm']
        if not (0 < width <= overall and bend < offset-width/2 and offset+width/2 < far):
            raise ValueError('Punch outside straight wall')
        for z in sorted(stations):
            if not overall/2 < z < length-overall/2:
                raise ValueError('Punch intersects cut end')
            half = (overall-width)/2
            for x, station, straight, radius in prior[face]:
                gap = max(0, abs(z-station)-half-straight)
                if math.hypot(offset-x, gap) <= width/2+radius:
                    raise ValueError('Touching or overlapping punches')
            prior[face].append((offset,z,half,width/2))
        accepted.append(dict(face=face, width_mm=float(width), length_mm=float(overall),
                             transverse_mm=float(offset), stations_mm=sorted(map(float,stations))))
    return sorted(accepted, key=lambda r: (r['face'],r['transverse_mm'],r['stations_mm']))


def native_shape(model):
    """Exact analytic B-rep of the ideal section, with axial obround punches."""
    import FreeCAD as App
    import Part
    V = App.Vector
    p = model['parameters']
    L,t = p['length_mm'],p['wall_mm']
    solids = [Part.makeBox(dx,dy,L,V(x,y,0)) for x,y,dx,dy in model['rectangles']]
    for x,y,r,start,sweep in model['bends']:
        centre = V(x,y,0)
        sector = Part.makeCylinder(r+t,L,centre,V(0,0,1),sweep).cut(Part.makeCylinder(r,L,centre))
        sector.rotate(centre,V(0,0,1),start)
        solids.append(sector)
    shape = solids[0].multiFuse(solids[1:]).removeSplitter()
    for row in model['punches']:
        web = row['face'] == 'web'
        axis = V(0,1,0) if web else V(1,0,0)
        half = row.get('width_mm', p.get('slot_width_mm'))/2
        straight = row.get('length_mm', p.get('slot_length_mm'))-2*half
        mid = row['transverse_mm']
        for z in row['stations_mm']:
            def centre(dz):
                return V(mid,-1,z+dz) if web else V(-1,mid,z+dz)
            cutter = Part.makeCylinder(half,t+2,centre(-straight/2),axis)
            if straight:
                end = Part.makeCylinder(half,t+2,centre(straight/2),axis)
                bridge = (Part.makeBox(2*half,t+2,straight,V(mid-half,-1,z-straight/2)) if web else
                          Part.makeBox(t+2,2*half,straight,V(-1,mid-half,z-straight/2)))
                cutter = cutter.fuse(bridge).fuse(end)
            shape = shape.cut(cutter)
    shape = shape.removeSplitter()
    if model['copies'] == 2:
        # Both webs are present; the weld nugget dimensions and spacing are unknown.
        other = shape.copy()
        other.rotate(V(p['width_mm']/2,0,0),V(0,0,1),180)
        return Part.makeCompound([shape, other])
    return shape
