"""Catalogue and part-from-source adapter for structural steel stock."""
import json
from mech.custom.families import formed_steel as fs
from mech.custom.part_source import _density, _feature


def steel_rows(family, options, manager=None):
    model = fs.build(family, options)
    rev, p = model['identity'], model['parameters']
    L, w, h, t = (p[k] for k in ('length_mm','width_mm','height_mm','wall_mm'))
    name = '%s-%s@%s' % (family,p['section'],rev[:12])
    feats = [_feature(name, 'end-'+tag, 'face', 'plane', 'plane', [0,0,z], [0,0,sign])
             for tag,z,sign in [('start',0,-1),('end',L,1)]]
    if family == fs.STRUT:
        throat = w-4*(p['curl_inside_radius_mm']+t)
        feats.append(_feature(name, 'channel', 'slot', 'strut-throat-%g' % throat, 'channel', [w/2,h,0],
                              [0,0,1], L, dict(opening_mm=throat), ('tz',),
                              notes='Channel nut fit and lip bearing require a mating fitting and tolerance check.'))
    for index, row in enumerate(model['punches']):
        if not row['stations_mm']:
            continue
        web = row['face'] == 'web'
        mid, start = row['transverse_mm'], row['stations_mm'][0]
        width = row.get('width_mm', p.get('slot_width_mm'))
        length = row.get('length_mm', p.get('slot_length_mm'))
        key = ('obround-%gx%g-p%g' % (width,length,p['pitch_mm']) if p['pattern'] != 'explicit'
               else 'pierced-%gx%g' % (width,length))
        tag = row['face']+'-punches' + ('-%d' % index if p['pattern']=='explicit' else '')
        feats.append(_feature(name, tag,'hole_pattern',
                              key,
                              'socket', [mid,0,start] if web else [0,mid,start], [0,1,0] if web else [1,0,0],
                              t, dict(row,width_mm=width,length_mm=length)))
    if model['copies'] == 2:
        # Back-to-back channel uses a second copy rotated 180 degrees about Z.
        for feature in list(feats[2:]):
            x,y,z = json.loads(feature['origin_json'])
            ax,ay,az = json.loads(feature['axis_json'])
            feats.append(dict(feature,name=feature['name']+'-back',origin_json=json.dumps([w-x,-y,z]),
                              axis_json=json.dumps([-ax,-ay,az])))
    volume = model['volume_mm3']
    density = _density(manager,'steel')[0] if manager else None
    axes = dict(profile_series=p['section'],cut_length=L,forming_route=p['route'],punch_pattern=p['pattern'])
    variant = dict(name=name,family_ref=family,size_key=rev[:12],designation='%s %s L%g' % (family,p['section'],L),
                   axis_values_json=json.dumps(axes),dims_json=json.dumps(dict(p,volume_mm3=volume)),
                   length_mm=L,mass_g=round(volume*density/1e6,2) if density else -1,
                   mass_g_basis='derived' if density else 'undetermined',source_kind='generated',
                   source_ref='formed-steel:'+family,interfaces_json=json.dumps([f['name'] for f in feats]),
                   is_prior=True,provenance_id=fs.VERSION,notes=fs.SOURCES[family][2])
    return variant, feats, rev


def catalogue_rows():
    sources, families, variants, features = [], [], [], []
    for family, sections in fs.SECTIONS.items():
        title,url,notes = fs.SOURCES[family]
        source = 'formed-steel:'+family
        sources.append(dict(name=source,display_name=title,url=url,verification_method='not-checked',
                            rows_imported=len(sections),notes=notes,provenance_id=fs.VERSION))
        if family == fs.STRUT:
            sources[-1]['notes'] += (' Metric 41 x 41 x 2.5 paired envelope: '
                'https://www.atkore.com/en-eu/products/metal-framing-and-fittings/p1001 . '
                'Weld nuggets, spacing and strength unresolved.')
        table = {}
        for section in sections:
            v, ff, _ = steel_rows(family,dict(section=section))
            variants.append(v)
            features.extend(ff)
            table[section] = {key:value for key,value in json.loads(v['dims_json']).items()
                              if key.endswith('_mm') and key != 'length_mm'}
        families.append(dict(name=family,display_name=family.replace('-',' ').title(),category='frame',
                             variant_axes_json=json.dumps(['profile_series','cut_length','forming_route','punch_pattern']),
                             dimension_table_json=json.dumps(table),dimension_source_ref=source,
                             interfaces_json=json.dumps([dict(kind='face', key='plane', role='plane', count=2)] +
                                 ([dict(kind='hole_pattern',role='socket',key='obround-{slot_width_mm}x{slot_length_mm}-p{pitch_mm}',
                                       count_rule='one per punched wall with stations',notes='on each punched wall')]
                                  if family != fs.TUBE else [dict(kind='hole_pattern',role='socket',key='pierced-{width_mm}x{length_mm}',
                                      count_rule='one per explicit pierced row')]) +
                                 ([dict(kind='slot',role='channel',key='strut-throat-{opening_mm}',
                                       count_rule='one per channel',notes='one opening per returned-lip channel')]
                                  if family == fs.STRUT else [])),
                             size_key_rule='section and resolved recipe revision',length_rule_json=json.dumps(
                                 dict(kind='continuous',min=0.01,max=10000,step=0.01,
                                      notes='Millimetres. Cut length must clear the punch pattern.')),
                             generator='mech.custom.families.formed_steel.build',generator_version=fs.VERSION,
                             material_default_ids_json='["steel"]',is_prior=True,provenance_id=fs.VERSION,notes=notes))
    return sources,families,variants,features
