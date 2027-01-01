"""
@module maker_kits.custom.kit_storage_keep

  keep(...)   analysis kit-storage-keep: kit-storage-search with a title, its answer kept as rows

One KitStorageDesign per title and one KitStoragePlace for every place a part has. Asked again under the same title the design row is updated and gets a new revision; places are never deleted, a page shows those of the
current one. A search that finds nothing is kept too, with its reasons.
"""
import json

from maker_kits.custom import kit_storage as K
from maker_kits.custom.kit_derive import _find, _g, _j, _persist, _put, _rev, _slug

PROV = 'kst-2'


def places(r):
    """every place of the answer, flat: trays are opened up into what lies in them"""
    trays = {t['name']: t for t in r.get('part_kits') or []}
    out = []

    def put(cells, where, tray=''):
        for c in cells:
            names = [h['part'] for h in c['holds']]
            for h in c['holds']:
                base = h['part'].rsplit(' #', 1)[0]
                if not tray and base in trays:
                    t = trays[base]
                    if t.get('places'):                                          # set out for a robot: every piece has a place and a grip of its own
                        for q in t['places']:
                            w = q['size_mm']
                            out.append(dict(where, part=q['part'], pieces=1, tray=h['part'], from_left_mm=round(q['at_mm'][0] - w[0] / 2.0, 1), from_front_mm=round(q['at_mm'][1] - w[1] / 2.0, 1), place_mm='%.1f x %.1f' % tuple(w[:2]), shares_with='',
                                            robot_grip_json=json.dumps(dict(q.get('grip') or {}, middle_mm=[round(v, 2) for v in q['at_mm']]), default=str)))
                    else:
                        put(t['cells'], where, h['part'])
                    continue
                out.append(dict(where, part=h['part'], pieces=h['pieces'], tray=tray, from_left_mm=c['at_mm'][0], from_front_mm=c['at_mm'][1], place_mm='%g x %g' % tuple(c['size_mm']),
                                shares_with=', '.join(n for n in names if n != h['part'])))
    for b, u in enumerate((r.get('best') or {}).get('units') or [], 1):
        for c, col in enumerate(u['drawers'], 1):
            for d, dr in enumerate(col, 1):
                put(dr['cells'], dict(box=b, column=c, drawer=d, high_mm=dr['high_mm'], way=dr.get('kept') or ''))
    return out


def reached(x):
    """one line on what the arm serves"""
    if not x:
        return ''
    if not x.get('judged'):
        return 'not judged: ' + x['why_not']
    o = x.get('rounds')
    line = '%s: %d of %d drawers served whole, %d of %d grips' % (x['carriage'], x['served'], x['drawers'], x['taken'], x['asked'])
    if not o:
        return line + ', locked %g times a drawer' % x['locks_mean']
    line += '; all drawers emptied once: locked %d times, things put down %s, %d trips for it' % (o['locks_all'], o['put_down'], o['trips_to_put_down'])
    if o.get('trayfuls'):
        line += ', %d trayfuls of %g kg at most' % (o['trayfuls'], o['trayful_kg_most'])
    if o['no_place_to_put']:
        line += ', %d find no place to be put down' % o['no_place_to_put']
    return line + ('; about %g min, estimated' % round(o['gantry_min'] + o['arm_min'], 1) if 'gantry_min' in o else '')


def keep(manager=None, title='', **asked):
    """analysis kit-storage-keep"""
    title = str(title or '').strip()
    if not title:
        return dict(ok=False, error='give the store a title: it is kept under it')
    asked = {a: b for a, b in asked.items() if b not in (None, '')}
    r = K.storage_search(manager, **asked)
    if not r.get('ok'):
        return dict(ok=False, error=r.get('error'))
    best, rev = r.get('best'), _rev(title, asked, r)
    name = 'store:' + _slug(title)
    cur = '%s@r%s' % (name, rev)
    P, U = places(r), (best or {}).get('units') or []
    heavy = max(U, key=lambda u: u['total_kg']) if U else {}
    outer = heavy.get('outer_mm') or [None] * 3
    written = []
    _put(manager, 'KitStorageDesign', dict(
        name=name, current_ref=cur, title=title, asked_json=_j(asked), verdict='found' if best else 'nothing passes', form=r['form'], why_this_form=r.get('why_this_form') or '', arrangement=r.get('arrangement') or '',
        material=(best or {}).get('material') or '', boxes=len(U) or None, drawers=sum(len(c) for u in U for c in u['drawers']) or None, wide_mm=outer[0], deep_mm=outer[1], high_mm=outer[2],
        empty_and_full_kg='%g empty, %g full' % (heavy['empty_kg'], heavy['total_kg']) if U else '', kinds=len({p['part'] for p in P}) or None, pieces=r.get('pieces'), total_usd=r.get('total_usd'),
        sheet_usd=(best or {}).get('sheet_usd'), trays_usd=r.get('tray_usd'), reached=reached(r.get('reach')), **{x: (r.get('work') or {}).get(x, '') for x in ('top_use', 'handover', 'assembly_ref')}, tray_place_ref=((r.get('work') or {}).get('tray_place') or {}).get('name', ''), drawers_opened=', '.join('%s: %g' % (n, h['drawers_opened']) for n, h in ((best or {}).get('handling') or {}).items()), built_by=r.get('built_by') or '',
        refused_json=json.dumps(r.get('refused') or {}, default=str), not_checked_json=json.dumps(r.get('not_checked') or [], default=str), result_json=json.dumps(r, default=str), is_prior=False, provenance_id=PROV), written)
    for i, p in enumerate(P):
        n = '%s|%04d' % (cur, i)
        if _find(manager, 'KitStoragePlace', n) is None:
            _put(manager, 'KitStoragePlace', dict({a: b for a, b in p.items() if a != 'way'}, name=n, design_ref=cur, is_prior=False, provenance_id=PROV, words='box %d, column %d, drawer %d from the bottom%s' % (p['box'], p['column'], p['drawer'], (', tray ' + p['tray'] if p['tray'] else '') + (', ' + p['way'] if p['way'] and not p['tray'] else ''))), written)
    loads = ((r.get('reach') or {}).get('rounds') or {}).get('each_trayful') or []
    for t, f in enumerate(loads, 1):
        for i, c in enumerate(f['contents']):
            n = '%s|tray%03d|%02d' % (cur, t, i)
            if _find(manager, 'KitTrayLoad', n) is None:
                _put(manager, 'KitTrayLoad', dict(name=n, design_ref=cur, place_ref=((r.get('work') or {}).get('tray_place') or {}).get('name', ''), trayful=t, thing=c['thing'], from_left_mm=c['from_left_mm'], from_front_mm=c['from_front_mm'], room_mm='%g x %g' % tuple(c['room_mm']),
                                                  grip_over_floor_mm=c['grip_over_floor_mm'], from_drawer=c['from_drawer'], is_prior=False, provenance_id=PROV), written)
    _persist(manager, 'kit-storage-keep')
    return dict(ok=True, design=name, current_ref=cur, verdict='found' if best else 'nothing passes', form=r['form'], total_usd=r.get('total_usd'), places=len(P), rows_written=len(written), refused=r.get('refused') if not best else None)
