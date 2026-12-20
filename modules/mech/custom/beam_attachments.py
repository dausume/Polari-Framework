"""Read-only candidate junctions for resident MechPartVariant and MechFeature rows.

Each result describes a single host interface. Joint instances and world placements
belong to the assembly that selects the candidate. Dimensions are millimetres.
"""
from mech.custom import fastener_choice as _fc
import hashlib
import json
import math

from mech.custom import frame_brackets, parametric_parts as parts
from mech.custom.compatibility import features_compatible
from mech.custom.families import formed_steel as steel
from mech.custom.fit_checks import SLOT_THREADS
from mech.custom.library_rows import _all, _g

RULE = 'beam-attachment-1'
# Polari study choices, not manufacturer allowances.
ALLOWANCE = dict(side_clearance_mm=0.5, nut_flat_clearance_mm=0.2, floor_mm=2.,
                 plate_mm=3., tip_clearance_mm=0.5, hole_edge_mm=2.)


def ref(kind, name):
    return {'object_type': kind, 'name': name}


def recipe(family, parameters, features=()):
    return parts.normalize(dict(schema=parts.SCHEMA, family=family, units='mm',
                                parameters=parameters, features=list(features)))


def plate(width, xs, ys, hole, thickness=None):
    features = [dict(id='hole-%d' % i, kind='through-hole', x_mm=x, y_mm=y, diameter_mm=hole)
                for i, (x, y) in enumerate(zip(xs, ys))]
    return recipe('drilled-plate', dict(width_mm=width, height_mm=2*max(map(abs,ys))+hole+4,
                                        thickness_mm=thickness or ALLOWANCE['plate_mm']), features)


def hardware(manager):
    variants = {_g(v,'name'): v for v in _all(manager,'MechPartVariant')}
    nuts, screws = {}, {}
    for feature in _all(manager,'MechFeature'):
        name = _g(feature,'variant_ref')
        variant = variants.get(name)
        if variant is None or _g(feature,'kind') != 'thread':
            continue
        if _g(feature,'role') == 'female':
            nuts[name] = feature
        elif _g(variant,'family_ref') == 'iso4762' and _g(feature,'role') == 'male':
            screws.setdefault(_g(feature,'key'), []).append((variant, feature))
    return variants, nuts, screws


def choose_screw(thread, screws, seat, engagement, limit, hole):
    eligible = []
    for screw, male in screws.get(_g(thread,'key'), []):
        dims = json.loads(_g(screw,'dims_json'))
        length = _g(screw,'length_mm')
        if (features_compatible(thread, male) and seat+engagement <= length <= limit
                and length-_g(male,'extent_mm') <= seat and dims['dw'] > hole):
            eligible.append((length,_g(screw,'name'),_g(male,'name')))
    return min(eligible) if eligible else None


def carrier(width, nut, hole):
    track = nut['s_nom'] + ALLOWANCE['nut_flat_clearance_mm']
    corners = 2*nut['s_nom']/math.sqrt(3)
    if track >= corners or width < track + 2 or hole >= nut['dw']:
        return None
    return recipe('hex-nut-carrier', dict(width_mm=width, length_mm=corners+2,
                  track_width_mm=track, thickness_mm=ALLOWANCE['floor_mm']+nut['m'],
                  floor_mm=ALLOWANCE['floor_mm'], hole_mm=hole))


def steel_options(family, dims, feature, all_parts, nuts):
    """Yield plate, retainer, mating nut and the permissible screw stack."""
    width,height,wall = (dims[k] for k in ('width_mm','height_mm','wall_mm'))
    fd = json.loads(_g(feature,'dims_json'))
    channel = _g(feature,'role') == 'channel'
    tube_clamp = family == steel.TUBE and _g(feature,'name').endswith(':end-start')
    if not (channel or tube_clamp or _g(feature,'kind') == 'hole_pattern'):
        return
    if not channel and not tube_clamp and dims['route']=='back-to-back-welded-channels' and fd['face']=='web':
        return  # second web occupies the rear bearing face
    if channel:
        opening = fd['opening_mm']
        depth = dims['curl_inside_radius_mm'] + wall + dims['return_mm']
        span = width
        stations = None
    elif not tube_clamp:
        opening = fd['width_mm']
        span = width if fd['face']=='web' else height
        depth = wall
        stations = fd['stations_mm']
    for name, female in nuts.items():
        v = all_parts[name]
        if _g(v,'family_ref') != _fc.nut_family(None, 'through-bolt'):
            continue
        nut = json.loads(_g(v,'dims_json'))
        hole = frame_brackets._iso273_medium(nut['d'])
        if hole <= 0:
            continue
        if tube_clamp:
            # Two external bridge plates and two bolts around the tube, at any clear station.
            spacing = width + hole + 2*ALLOWANCE['side_clearance_mm']
            bridge = plate(spacing+hole+4, [-spacing/2,spacing/2], [0,0], hole)
            half = bridge['parameters']['height_mm']/2
            if dims['length_mm'] < 2*half:
                continue
            yield dict(part=bridge, backing=bridge, nut=name, seat=height+2*ALLOWANCE['plate_mm'],
                       engagement=nut['m'], limit=height+2*ALLOWANCE['plate_mm']+nut['m']+nut['d'],
                       positions=dict(range_mm=[half,dims['length_mm']-half],axis='host +Z'),
                       route='external-saddle', count=2, hole=hole, access='opposing faces and bolt sides clear')
            continue
        if hole > opening:
            continue
        offset = span/2 if channel else fd['transverse_mm']
        room = 2*(min(offset,span-offset)-wall-dims['inside_radius_mm']-ALLOWANCE['side_clearance_mm'])
        shoe = carrier(room,nut,hole)
        if not shoe or room < opening+2*wall:
            continue
        rear = height if channel or fd.get('face')=='web' else width
        max_depth = rear-wall if family != steel.ANGLE else depth+shoe['parameters']['thickness_mm']+nut['d']
        if depth+shoe['parameters']['thickness_mm'] >= max_depth:
            continue
        plate_width = width if channel else room
        front = plate(plate_width,[0],[0],hole)
        if channel:
            # Plate bridges both lips. The backing shoe slides under the returns from an open end.
            half = max(front['parameters']['height_mm'],shoe['parameters']['length_mm'])/2
            if dims['length_mm'] < 2*half:
                continue
            positions = dict(range_mm=[half,dims['length_mm']-half])
        else:
            half = max(front['parameters']['height_mm'],shoe['parameters']['length_mm'])/2
            usable = [s for s in stations if half <= s <= dims['length_mm']-half]
            if not usable:
                continue
            positions = dict(stations_mm=usable)
        yield dict(part=front, backing=shoe, nut=name, seat=ALLOWANCE['plate_mm']+depth+ALLOWANCE['floor_mm'],
                   engagement=nut['m'], limit=ALLOWANCE['plate_mm']+max_depth-ALLOWANCE['tip_clearance_mm'],
                   positions=positions, route='channel-slide' if channel else 'pierced-wall', count=1,
                   hole=hole, access='open end and clear insertion path' if channel or family in (steel.TUBE,steel.STRUT)
                   else 'access behind the punched wall')


def aluminium_options(manager, host, feature, nuts):
    fd = json.loads(_g(feature,'dims_json'))
    axes = json.loads(_g(host,'axis_values_json'))
    from mech.custom.families import extrusion_lattice
    system = extrusion_lattice.SYSTEMS.get(axes.get('series'), {})
    lip = fd.get('slot_lip_mm',fd.get('slot_top',system.get('slot_lip_mm')))
    pitch = fd.get('pitch_mm',system.get('pitch_mm',axes.get('series')))
    if not lip or not isinstance(pitch,(float,int)) or not {'opening','depth','inner_width'} <= fd.keys():
        return
    sysd = dict(slot_opening_mm=fd['opening'],slot_depth_mm=fd['depth'],slot_undercut_mm=fd['inner_width'],
                slot_lip_mm=lip,pitch_mm=pitch,slot_lip_underside_deg=fd.get('lip_underside_deg',0))
    start = json.loads(_g(feature,'origin_json'))[2]
    for fit in frame_brackets.tnut_candidates(manager,sysd):
        if not fit['ok'] or fit['variant'] not in nuts:
            continue
        if 'closed' in fd.get('ends','') and 'slide' in fit['insertion']:
            continue
        hole = frame_brackets._iso273_medium(float(fit['thread'][1:]))
        if hole <= 0:
            continue
        front = plate(pitch,[0],[0],hole)
        half = max(fit['length_mm'],front['parameters']['height_mm'])/2
        if 2*half > _g(feature,'extent_mm'):
            continue
        # Flat T-nut's top is recessed by lip minus stem; screw must engage the available length.
        recess = lip-fit['stem_mm']
        seat = ALLOWANCE['plate_mm']+recess
        if 'screw_min_depth_mm' in fit:
            seat = ALLOWANCE['plate_mm']+fit['screw_min_depth_mm']-fit['thread_depth_mm']
        yield dict(part=front, backing=None, nut=fit['variant'], seat=seat,
                   engagement=fit['thread_depth_mm'], limit=ALLOWANCE['plate_mm']+fd['depth'],
                   positions=dict(range_mm=[start+half,start+_g(feature,'extent_mm')-half]),
                   route='extrusion-slot', count=1, hole=hole, fit=fit, access=fit['insertion'])

    # End-loaded thin hex nut: orient opposite flats across the slot. At the
    # deepest nut plane, the narrower of the cavity and 45-degree flanks governs.
    if sysd['slot_lip_underside_deg'] or 'closed' in fd.get('ends',''):
        return
    for nut in _all(manager,'MechPartVariant'):
        name = _g(nut,'name')
        if name not in nuts or _g(nut,'family_ref') != _fc.nut_family(manager):
            continue
        nd = json.loads(_g(nut,'dims_json'))
        opening, depth = fd['opening'],fd['depth']
        bottom = lip + nd['m']
        across = min(fd['inner_width'], opening + 2*(depth-bottom))
        flats, corners = nd['s_nom'], 2*nd['s_nom']/math.sqrt(3)
        if 'M%g' % nd['d'] not in SLOT_THREADS.get(frame_brackets.slot_threads_key(sysd), ()):
            continue
        hole = frame_brackets._iso273_medium(nd['d'])
        if not 0 < hole <= opening:
            continue
        # The carrier's deepest corners must also clear the lower flanks.
        shoe_bottom = bottom + ALLOWANCE['floor_mm']
        room = min(fd['inner_width'],opening+2*(depth-shoe_bottom))-2*ALLOWANCE['side_clearance_mm']
        shoe = carrier(room,nd,hole)
        if shoe and room >= opening+1 and shoe_bottom < depth:
            front = plate(pitch,[0],[0],hole)
            half = max(shoe['parameters']['length_mm'],front['parameters']['height_mm'])/2
            if 2*half <= _g(feature,'extent_mm'):
                yield dict(part=front,backing=shoe,nut=name,seat=ALLOWANCE['plate_mm']+lip+ALLOWANCE['floor_mm'],
                           engagement=nd['m'],limit=ALLOWANCE['plate_mm']+depth-ALLOWANCE['tip_clearance_mm'],
                           positions=dict(range_mm=[start+half,start+_g(feature,'extent_mm')-half]),
                           route='extrusion-carrier',count=1,hole=hole,access='end-load carrier beneath both lips',
                           fit=dict(available_width_mm=room,deepest_plane_mm=shoe_bottom,
                                    opening_mm=opening,side_kind=fd.get('side_kind','catalog slot')))
        if not (bottom < depth and opening < flats and flats+.2 <= across < corners):
            continue
        hole = frame_brackets._iso273_medium(nd['d'])
        if not 0 < hole <= opening:
            continue
        # Extra half-millimetre stand-off leaves room for catalogued screw increments.
        thickness = ALLOWANCE['plate_mm'] + ALLOWANCE['side_clearance_mm']
        front = plate(pitch,[0],[0],hole,thickness)
        half = max(corners,front['parameters']['height_mm'])/2
        if 2*half > _g(feature,'extent_mm'):
            continue
        yield dict(part=front, backing=None, nut=name, seat=thickness+lip, engagement=nd['m'],
                   limit=thickness+depth-ALLOWANCE['tip_clearance_mm'],
                   positions=dict(range_mm=[start+half,start+_g(feature,'extent_mm')-half]),
                   route='extrusion-thin-hex', count=1, hole=hole, access='slide flats first from an open end',
                   fit=dict(opening_mm=opening,nut_flats_mm=flats,available_width_mm=across,
                            nut_corners_mm=corners,underside_depth_mm=lip,model='nominal 45-degree flank'))


def attachment_variants(choices, dims):
    for choice in choices:
        yield choice
        # Adapt the extrusion corner bracket to a particular pair of punched stations.
        # Only its first leg is bound here. A second member has its own junction.
        stations = choice['positions'].get('stations_mm', [])
        run = choice['positions'].get('range_mm')
        if len(stations) < 2 and (not run or choice['route']=='external-saddle'):
            continue
        plate_dims = choice['part']['parameters']
        hole, thickness = choice['hole'], plate_dims['thickness_mm']
        first = thickness + hole + ALLOWANCE['hole_edge_mm']
        end_margin = hole/2 + ALLOWANCE['hole_edge_mm']
        by_pitch = {}
        for a,b in zip(stations,stations[1:]):
            pitch = b-a
            if (a < first or b+end_margin > dims['length_mm'] or
                    pitch <= max(hole+.02,choice['backing']['parameters']['length_mm'])):
                continue
            by_pitch.setdefault(pitch,[]).append([a,b])
        placements = {pitch:dict(station_pairs_mm=pairs) for pitch,pairs in by_pitch.items()}
        if run:
            # One face width between centres is the plate-lattice design rule. Both
            # fasteners and the projecting bracket leg must stay inside the same run.
            pitch = plate_dims['width_mm']
            shoe_length = (choice['backing']['parameters']['length_mm'] if choice['backing']
                          else choice.get('fit',{}).get('length_mm',0))
            lo,hi = run[0]+first,run[1]-end_margin-pitch
            if pitch > max(hole+.02,shoe_length) and lo <= hi:
                placements[pitch] = dict(first_station_range_mm=[lo,hi],second_station_offset_mm=pitch)
        for pitch,placement in placements.items():
            leg = first+pitch+end_margin
            bracket = recipe('corner-bracket',dict(width_mm=plate_dims['width_mm'],leg_a_mm=leg,leg_b_mm=leg,
                thickness_mm=thickness,hole_diameter_mm=hole,hole_first_mm=first,hole_pitch_mm=pitch,
                tab_width_mm=0,tab_depth_mm=0))
            yield dict(choice,part=bracket,count=2,positions=dict(placement,
                       member_holes=['hole-a1','hole-a2'],second_leg='requires separate host'))


def bindings_for(choice):
    """Machine-addressable field paths alongside their derivation rule, in mm."""
    is_corner = choice['part']['family']=='corner-bracket'
    holes = (['recipes.attachment.recipe.parameters.hole_diameter_mm'] if is_corner else
             ['recipes.attachment.recipe.features.%d.diameter_mm' % i for i in range(len(choice['part']['features']))])
    bindings = {path: ('nut_dimensions.d','ISO 273 medium clearance') for path in holes}
    bindings['thread_pair'] = ('thread_key','equal male and female feature keys')
    bindings['screw'] = ('minimum_length_mm,maximum_length_mm,screw_dimensions',
                         'shortest catalog length in the window with thread at the nut and bearing at the head')
    bindings['recipes.attachment.recipe.parameters.thickness_mm'] = (
        'design_allowances.plate_mm,design_allowances.side_clearance_mm' if choice['route']=='extrusion-thin-hex'
        else 'design_allowances.plate_mm',
        'plate plus stand-off' if choice['route']=='extrusion-thin-hex' else 'plate design thickness')
    if choice['route']=='external-saddle':
        for i,sign in enumerate(('-', '+')):
            bindings['recipes.attachment.recipe.features.%d.x_mm' % i] = (
                'host_dimensions.width_mm,clearance_hole_mm,design_allowances.side_clearance_mm',
                sign+'(width + hole + 2 * clearance) / 2')
        bindings['derivation.thread_start_mm'] = ('host_dimensions.height_mm,design_allowances.plate_mm','height + 2 * plate')
    elif choice['backing']:
        bindings['recipes.backing.recipe.parameters.track_width_mm'] = ('nut_dimensions.s_nom,design_allowances.nut_flat_clearance_mm','sum')
        bindings['recipes.backing.recipe.parameters.thickness_mm'] = ('nut_dimensions.m,design_allowances.floor_mm','sum')
        bindings['recipes.backing.recipe.parameters.length_mm'] = ('nut_dimensions.s_nom','2 * flats / sqrt(3) + 2 mm')
        bindings['recipes.backing.recipe.parameters.width_mm'] = ('host_dimensions,feature_dimensions,design_allowances.side_clearance_mm',
                                        '2 * (nearest side distance - wall - inside bend radius - side clearance)')
    if choice['route']=='extrusion-carrier':
        bindings['recipes.backing.recipe.parameters.width_mm'] = ('feature_dimensions,slot_fit.deepest_plane_mm,design_allowances.side_clearance_mm',
                                        'min(inner_width, opening + 2 * (depth - deepest_plane)) - 2 * clearance')
    if choice['part']['family']=='corner-bracket':
        bindings['recipes.attachment.recipe.parameters.hole_pitch_mm'] = (('feature_dimensions.stations_mm','difference of adjacent stations')
            if 'station_pairs_mm' in choice['positions'] else ('attachment_width_mm','one face width'))
    return {target:dict(source_paths=['derivation.'+p for p in paths.split(',')],rule=rule) for target,(paths,rule) in bindings.items()}


def beam_attachments(manager, host='', **_):
    """Accept a MechPartVariant, its typed reference or its resident name. Writes no rows."""
    name = host if isinstance(host,str) else _g(host,'name')
    kind = _g(host,'object_type') or ('MechExtrusionBeam' if _g(host,'beam_json') else 'MechPartVariant')
    variants, nuts, screws = hardware(manager)
    if kind == 'MechExtrusionBeam':
        beam = next((r for r in _all(manager,kind) if _g(r,'name')==name),None)
        revision = _g(beam,'identity') if beam else None
        if not revision or _g(beam,'status') != 'valid':
            return dict(ok=False,error='Beam requires evaluation before resolving attachments')
        source = 'MechExtrusionBeam:'+name
        name = 'gen-beam-%s@%s' % (name,revision[:12])
        if name not in variants or _g(variants[name],'source_ref')!=source:
            return dict(ok=False,error='Current beam revision has no catalog variant',source=source,
                        prerequisite=ref('AnalysisDefinition','mech-part-from-source'))
    elif kind != 'MechPartVariant':
        return dict(ok=False,error='Expected MechPartVariant or MechExtrusionBeam')
    if not isinstance(name,str) or name not in variants:
        return dict(ok=False,error='Unknown MechPartVariant')
    host = variants[name]
    family = _g(host,'family_ref')
    try:
        dims = json.loads(_g(host,'dims_json') or '{}')
    except (TypeError,ValueError):
        return dict(ok=False,error='Invalid MechPartVariant dimensions')
    output = []
    gaps = []
    if family in steel.SECTIONS:
        try:
            model = steel.build(family,{k:v for k,v in dims.items() if k!='volume_mm3'})
        except (ValueError,TypeError) as exc:
            return dict(ok=False,error='Invalid steel host dimensions: '+str(exc))
        if _g(host,'size_key') != model['identity'][:12]:
            return dict(ok=False,error='Steel host dimensions differ from the stored variant revision')
    for f in _all(manager,'MechFeature'):
        if _g(f,'variant_ref') != name:
            continue
        if family in steel.SECTIONS:
            choices = steel_options(family,dims,f,variants,nuts)
        elif _g(f,'kind') == 'slot' and _g(f,'role') == 'channel':
            choices = aluminium_options(manager,host,f,nuts)
        else:
            continue
        before = len(output)
        for choice in attachment_variants(choices,dims):
            female = nuts[choice['nut']]
            screw = choose_screw(female,screws,choice['seat'],choice['engagement'],choice['limit'],choice['hole'])
            if screw is None:
                continue
            length, bolt, male = screw
            recipes = {k:dict(source='parametric:'+r['family'],recipe=r,revision=parts.revision(r))
                       for k,r in [('attachment',choice['part']),('backing',choice['backing'])] if r}
            identity = [RULE,name,_g(f,'name'),choice['route'],choice['positions'],
                        {k:r['revision'] for k,r in recipes.items()},choice['nut'],bolt]
            candidate_id = hashlib.sha256(parts.canonical_json(identity).encode()).hexdigest()
            output.append(dict(candidate_id=candidate_id, host_feature=ref('MechFeature',_g(f,'name')), route=choice['route'],recipes=recipes,
                nut=ref('MechPartVariant',choice['nut']),screw=ref('MechPartVariant',bolt),
                thread_pair=[ref('MechFeature',_g(female,'name')),ref('MechFeature',male)],
                fasteners_each=choice['count'],
                quantities=dict(attachment=1,nut=choice['count'],screw=choice['count'],
                                backing=(1 if choice['route']=='external-saddle' else choice['count']) if choice['backing'] else 0),
                positions=choice['positions'],required_access=choice['access'],
                derivation=dict(host_dimensions=dims, feature_dimensions=json.loads(_g(f,'dims_json')),
                    attachment_width_mm=choice['part']['parameters']['width_mm'],
                    thread_key=_g(female,'key'), nut_dimensions=json.loads(_g(variants[choice['nut']],'dims_json')), design_allowances=dict(ALLOWANCE),
                    screw_dimensions=json.loads(_g(variants[bolt],'dims_json')),
                    screw_length_mm=length,minimum_length_mm=choice['seat']+choice['engagement'],
                    maximum_length_mm=choice['limit'],thread_start_mm=choice['seat'],clearance_hole_mm=choice['hole'],
                    slot_fit=choice.get('fit')),
                action_refs=[ref('SolutionDefinition','mech-run-step-slide' if choice['route']=='channel-slide'
                                 or choice['route'].startswith('extrusion') else 'mech-run-step-subassembly'),
                             ref('SolutionDefinition','mech-run-step-fasten')],
                parameter_bindings=bindings_for(choice),actions=['position backing and nut','seat attachment','insert and tighten screw']))
        if before == len(output) and _g(f,'kind') in ('slot','hole_pattern'):
            gaps.append(dict(host_feature=ref('MechFeature',_g(f,'name')),
                             reason='No supported fitting and held screw satisfy this feature, access mode and stack'))
    return dict(ok=True, schema='polari.mech.attachment-candidates.v1',gaps=gaps,host=ref('MechPartVariant',name),
                resolver=ref('AnalysisDefinition','mech-beam-attachments'),rule=RULE,candidates=output,
                qualification='Nominal dimensional candidates; installed access, preload, strength and load capacity unresolved.')
