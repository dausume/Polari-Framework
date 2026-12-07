"""
@module mech.custom.bom_cost

mech-bom-cost (Dustin 2026-11-29: "we should be able to calculate the BOM cost as well (in terms of raw materials
cost, not energy and time for manufacturing things ourselves)"): the RAW MATERIAL cost of one assembly, line by line
from mech-manufacturing-report (custom/manufacturing_report), priced from dated PriceCitation rows (the supplychain
module's class, read here by CLASS NAME through manager.objectTables; mech imports nothing from supplychain).

WHAT IS PRICED
  printed lines   mass x price per kg of the feedstock. The mass is the report's mass_g: the SOLID part volume x the
                  core density (materialsScience.material_view), so it is an UPPER BOUND on the filament actually
                  laid down (real prints have shells + sparse infill). Two stated knobs, default solid and no waste:
                    infill_fraction  fraction of the solid mass actually printed (1.0 = solid, the default)
                    waste_fraction   extra feedstock lost (purge, supports, failed prints) as a fraction (0.0 default)
                  consumed_g = mass_g x infill_fraction x (1 + waste_fraction). A knob other than the default grades
                  the result provisional (an uncited figure).
  bought lines    count x unit price, unit price = pack price / pack amount (pieces); the whole packs needed and the
                  pack-rounded purchase cost are a SECOND figure.
  purchase cost   printed feedstock rounded up to whole spools per material (ceil(total kg / spool kg) x spool
                  price), bought parts rounded up to whole packs per line.
EXCLUDED, always said: energy, machine time, labour, shipping, tax, tooling.

PRICE ROWS (item_ref convention, documented here and in supplychain.mech_parts_sourcing_seed): plain kebab item names
as the rest of the supplychain vocabulary uses ('soy-wax', 'bearing-608'):
  feedstock      '<form>-<core material>'  e.g. 'filament-pla' (form = the `feedstock_form` knob, default 'filament')
  bought part    the MechPartVariant name   e.g. 'iso7380-1-M8x12', 'iso4035-M5'
amount_unit: 'kg' | 'g' | 'lb' for feedstock, 'pcs' for parts. Several rows for one item: a listed (not is_estimate)
price is preferred, then the latest observed_at; the others are listed as alternatives.

GRADE (the coverage words of capability_coverage):
  valid        every line priced by a listed price with a citation URL and date, default knobs
  provisional  every line priced, but some price is_estimate / lacks a URL or date, a knob is not the default, or
               the lines are in more than one currency (no single total: reported per currency, never converted)
  invalid      some line has no price row (each one a named gap; never a 0)

PRINT TIME, A SEPARATE ACCOUNT (Dustin 2026-11-29: "estimating the printer-time costs as a separate time unit
accounting, based on the amount of filament mass needed"): per printed line time_h = consumed_g / rate (g/h), an
AVERAGE deposition rate for the material (not a per-part slice), in hours, reported beside the money totals and
NEVER added to them. The solid-mass caveat and the infill knob apply the same way. The rate is looked up, most
specific first (print_rate):
  1 measured time for this part on this device   no row class exists yet; none recorded (the level is named)
  2 device rate for the material                 a ManufacturingLimit of the line's capability (the report's 'now'
                                                 capability, or `capability`) with key 'deposition_rate_g_per_h',
                                                 material_scope = the material (or empty = any), in the limit
                                                 group `rate` (added 2026-11-29, Dustin "go with your
                                                 recommendations"); a row with that key in another group is still
                                                 read (rows written before the group existed), after the `rate`
                                                 rows; its basis decides the grade. No device rate is seeded.
  3 material average                             no such value in the material vocabulary; none held (named)
  4 knob                                         rate_g_per_h_json {"<material>": g/h}: stated, uncited (provisional)
No device seed holds a deposition rate or a volumetric flow limit, and no manufacturer page fetched 2026-11-29
stated one for the Prusa CORE One (prusa3d.com high-flow nozzle page: "significantly boost ... volumetric flow" with
no figure), so today only levels 2 (test fixtures), 4 and 5 have data.
  5 default                                      DEFAULT_RATE_G_PER_H = 8 g/h for every material (Dustin 2026-11-29:
                                                 "Just set a default of 8 grams per hour unless the machine has a
                                                 more specific print rate"): a stated value, not measured or cited,
                                                 so the time grades provisional and the result says the default
                                                 was used.

AnalysisCall entry point (seeded in mech_cost_stowage_seed as `mech-bom-cost`):
  bom_cost(manager, assembly, profile='', currency='', infill_fraction=1.0, waste_fraction=0.0,
           feedstock_form='filament', capability='', rate_g_per_h_json='')
  currency: when given, only rows in that currency are used (a line priced only in another currency is a gap).
"""
import math

from mech.custom.library_rows import _all, _g

LB_KG = 0.45359237           # the international avoirdupois pound (exact, by definition)
_MASS_UNITS = {'kg': 1.0, 'g': 1e-3, 'lb': LB_KG}
_PIECE_UNITS = ('pcs', 'pc', 'piece', 'pieces', 'each', 'ea')


def _num(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def citations_for(manager, item_ref, currency=''):
    rows = [c for c in _all(manager, 'PriceCitation') if _g(c, 'item_ref') == item_ref
            and (not currency or (_g(c, 'currency') or '') == currency)]
    rows.sort(key=lambda c: (bool(_g(c, 'is_estimate', False)), _invert(_g(c, 'observed_at') or '')))
    return rows


def _invert(s):
    return ''.join(chr(0x10FFFF - ord(ch)) for ch in s)          # descending string sort key


def price_view(c, per='kg'):
    """One citation as {name, per-unit price, pack price, pack amount, currency, observed, url, estimate} (per 'kg'
    or 'pcs'); None when its unit does not fit."""
    unit = str(_g(c, 'amount_unit') or '').strip().lower()
    amt, price = _num(_g(c, 'amount')), _num(_g(c, 'price'))
    if not amt or price is None or amt <= 0:
        return None
    if per == 'kg':
        if unit not in _MASS_UNITS:
            return None
        pack_kg = amt * _MASS_UNITS[unit]
        unit_price, pack = price / pack_kg, pack_kg
    else:
        if unit not in _PIECE_UNITS:
            return None
        unit_price, pack = price / amt, amt
    return dict(citation=_g(c, 'name'), source=_g(c, 'source_ref') or '', item_ref=_g(c, 'item_ref'),
                unit_price=unit_price, per=per, pack_price=price, pack_amount=pack, pack_unit=per,
                stated_amount='%g %s' % (amt, unit), currency=_g(c, 'currency') or '',
                observed_at=_g(c, 'observed_at') or '', url=_g(c, 'citation_url') or '',
                note=_g(c, 'citation_note') or '', is_estimate=bool(_g(c, 'is_estimate', False)))


def best_price(manager, item_ref, per, currency=''):
    """(chosen price_view or None, alternatives, why-not text)."""
    views = [v for v in (price_view(c, per) for c in citations_for(manager, item_ref, currency)) if v]
    if not views:
        n_any = len(citations_for(manager, item_ref))
        why = ('no PriceCitation row with item_ref %r' % item_ref if not n_any else
               '%d PriceCitation row(s) for %r, none usable (currency %s / unit per %s)' % (
                   n_any, item_ref, currency or 'any', per))
        return None, [], why
    return views[0], views[1:], ''


def _cited(pv):
    return pv is not None and not pv['is_estimate'] and bool(pv['url']) and bool(pv['observed_at'])


RATE_KEY = 'deposition_rate_g_per_h'
RATE_GROUP = 'rate'                      # mech.objects.manufacturing._shared.LIMIT_GROUPS
#: Dustin 2026-11-29: the rate used when the machine holds no more specific one (stated, not measured or cited).
DEFAULT_RATE_G_PER_H = 8.0


def time_display(hours):
    """How an hours figure is SHOWN (Dustin 2026-11-29: "If it is over 24 hours, convert the units to days"): hours
    when hours <= 24 (exactly 24 stays "24 h"), else days = hours / 24 to 2 decimals. A day here is 24 h of
    continuous printing, not a working day. Hours stay the stored number everywhere; this is display only.
    -> dict(value, unit, text) or None for None."""
    if hours is None:
        return None
    h = float(hours)
    if h > 24.0:
        d = round(h / 24.0, 2)
        return dict(value=d, unit='days', text='%.2f days' % d,
                    note='1 day = 24 h of continuous printing (not a working day); %.2f h' % h)
    return dict(value=round(h, 2), unit='h', text='%g h' % round(h, 2), note='')


def print_rate(manager, material, capability='', knobs=None):
    """(rate g/h or None, level, basis dict) by the lookup order of the module doc."""
    knobs = knobs or {}
    if capability:
        rows = [r for r in _all(manager, 'ManufacturingLimit') if _g(r, 'capability_ref') == capability
                and _g(r, 'key') == RATE_KEY and (_g(r, 'material_scope') or '') in (material, '')]
        rows.sort(key=lambda r: (0 if (_g(r, 'group') or '') == RATE_GROUP else 1,
                                 0 if (_g(r, 'material_scope') or '') == material else 1))
        if rows:
            r = rows[0]
            v = _num(_g(r, 'value'))
            if v and v > 0:
                return v, 'device', dict(row=_g(r, 'name'), capability=capability, basis=_g(r, 'basis') or '',
                                         group=_g(r, 'group') or '',
                                         source=_g(r, 'source') or '', is_prior=bool(_g(r, 'is_prior', False)),
                                         scope=_g(r, 'material_scope') or '(any material)')
    if material in knobs:
        v = _num(knobs[material])
        if v and v > 0:
            return v, 'knob', dict(basis='knob', source='rate_g_per_h_json (stated, uncited)')
    return DEFAULT_RATE_G_PER_H, 'default', dict(
        basis='stated', source='default %g g/h stated by Dustin 2026-11-29 (no %s limit on capability %s, no knob '
                               'for %s); not measured or cited' % (DEFAULT_RATE_G_PER_H, RATE_KEY,
                                                                   capability or '(none)', material))


def bom_cost(manager, assembly='', profile='', currency='', infill_fraction=1.0, waste_fraction=0.0,
             feedstock_form='filament', capability='', rate_g_per_h_json='', **_):
    """mech-bom-cost (module doc)."""
    from materialsScience import material_view as mv
    from mech.custom.manufacturing_report import manufacturing_report
    currency = str(currency or '').strip()
    form = str(feedstock_form or 'filament').strip()
    try:
        infill, waste = float(infill_fraction), float(waste_fraction)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, knob='infill_fraction / waste_fraction', error='not numbers')
    if not (0.0 < infill <= 1.0) or waste < 0.0:
        return dict(ok=False, status=400, knob='infill_fraction / waste_fraction',
                    error='infill_fraction must be in (0, 1] and waste_fraction >= 0')
    import json as _json
    try:
        rate_knobs = _json.loads(rate_g_per_h_json) if rate_g_per_h_json else {}
    except (TypeError, ValueError):
        return dict(ok=False, status=400, knob='rate_g_per_h_json', error='not a JSON object')
    rep = manufacturing_report(manager, assembly=assembly, profile=profile, scenarios='now')
    if not rep.get('ok'):
        return dict(ok=False, status=rep.get('status', 400), knob='assembly', error=rep.get('error'))
    lines, gaps, used = [], [], {}
    provisional = []
    knobs = []
    if infill != 1.0:
        knobs.append('infill_fraction = %g (stated, uncited; 1.0 = solid)' % infill)
    if waste != 0.0:
        knobs.append('waste_fraction = %g (stated, uncited)' % waste)
    feed = {}                                     # (material, currency) -> dict(kg, pv)
    for p in rep['parts']:
        line = dict(variant=p['variant'], count=p['count'], route=p['route'], material=p['material'],
                    mass_each_g=p['mass_each_g'], mass_g=p['mass_g'])
        if p['route'] == 'print':
            rho = mv.value(manager, p['material'], 'density')
            rho_g_cm3 = float(rho['value']) / 1000.0 if rho and rho.get('value') is not None else None
            line['density_g_cm3'] = rho_g_cm3
            line['volume_cm3'] = round(p['mass_g'] / rho_g_cm3, 4) if (p['mass_g'] is not None and rho_g_cm3) else None
            if line['volume_cm3'] is None:
                gaps.append('%s: volume not derived (%s)' % (p['variant'], 'mass undetermined' if p['mass_g'] is None
                                                             else 'no density for %s' % p['material']))
            item = '%s-%s' % (form, p['material'])
            line['item_ref'] = item
            pv, alts, why = best_price(manager, item, 'kg', currency)
            if p['mass_g'] is None:
                line.update(cost=None, unpriced='mass undetermined')
                gaps.append('%s x %d: mass undetermined, cannot be costed' % (p['variant'], p['count']))
            elif pv is None:
                line.update(cost=None, unpriced=why)
                gaps.append('%s x %d (%s, %.1f g): unpriced - %s' % (p['variant'], p['count'], p['material'],
                                                                     p['mass_g'], why))
            else:
                consumed = p['mass_g'] * infill * (1.0 + waste)
                line.update(consumed_g=round(consumed, 4), price_per_kg=round(pv['unit_price'], 6),
                            currency=pv['currency'], cost=round(consumed / 1000.0 * pv['unit_price'], 4),
                            citation=pv['citation'], alternatives=[a['citation'] for a in alts],
                            formula='%.3f g x %g x (1 + %g) / 1000 x %.4f %s/kg' % (
                                p['mass_g'], infill, waste, pv['unit_price'], pv['currency']))
                used[pv['citation']] = pv
                k = (p['material'], pv['currency'])
                feed.setdefault(k, dict(kg=0.0, pv=pv))['kg'] += consumed / 1000.0
                if not _cited(pv):
                    provisional.append('%s priced by %s (%s)' % (p['variant'], pv['citation'], 'estimate'
                                                                 if pv['is_estimate'] else 'no URL or date'))
            # the time account (separate; never in the money totals)
            cap = str(capability or '').strip() or ((p.get('scenarios') or {}).get('now') or {}).get('capability', '')
            rate, level, basis = print_rate(manager, p['material'], cap, rate_knobs)
            if p['mass_g'] is None or rate is None:
                line['print_time'] = dict(hours=None, level=None, missing=basis.get('missing') or 'mass undetermined')
            else:
                g_used = p['mass_g'] * infill * (1.0 + waste)
                line['print_time'] = dict(hours=round(g_used / rate, 4), rate_g_per_h=rate, level=level, basis=basis,
                                          capability=cap, formula='%.3f g / %g g/h' % (g_used, rate),
                                          display=time_display(g_used / rate))
        else:
            line['volume_cm3'] = None
            line['volume_note'] = 'bought part: no volume held'
            item = p['variant']
            line['item_ref'] = item
            pv, alts, why = best_price(manager, item, 'pcs', currency)
            if pv is None:
                line.update(cost=None, unpriced=why)
                gaps.append('%s x %d (bought): unpriced - %s' % (p['variant'], p['count'], why))
            else:
                packs = int(math.ceil(p['count'] / pv['pack_amount'] - 1e-9))
                line.update(unit_price=round(pv['unit_price'], 6), currency=pv['currency'],
                            cost=round(p['count'] * pv['unit_price'], 4), packs=packs, pack_amount=pv['pack_amount'],
                            pack_price=pv['pack_price'], purchase_cost=round(packs * pv['pack_price'], 4),
                            citation=pv['citation'], alternatives=[a['citation'] for a in alts],
                            formula='%d x %.4f / %g = %.4f %s; packs ceil(%d / %g) = %d x %.2f' % (
                                p['count'], pv['pack_price'], pv['pack_amount'], p['count'] * pv['unit_price'],
                                pv['currency'], p['count'], pv['pack_amount'], packs, pv['pack_price']))
                used[pv['citation']] = pv
                if not _cited(pv):
                    provisional.append('%s priced by %s (%s)' % (p['variant'], pv['citation'], 'estimate'
                                                                 if pv['is_estimate'] else 'no URL or date'))
        lines.append(line)
    # totals per currency
    totals = {}
    for ln in lines:
        if ln.get('cost') is None:
            continue
        t = totals.setdefault(ln['currency'], dict(materials_cost=0.0, purchase_cost=0.0, printed_cost=0.0,
                                                   bought_cost=0.0, spools=[]))
        t['materials_cost'] += ln['cost']
        if ln['route'] == 'print':
            t['printed_cost'] += ln['cost']
        else:
            t['bought_cost'] += ln['cost']
            t['purchase_cost'] += ln['purchase_cost']
    for (mat, cur), f in sorted(feed.items()):
        pv = f['pv']
        n = int(math.ceil(f['kg'] / pv['pack_amount'] - 1e-9))
        totals[cur]['purchase_cost'] += n * pv['pack_price']
        totals[cur]['spools'].append(dict(material=mat, consumed_kg=round(f['kg'], 6), spool_kg=pv['pack_amount'],
                                          spools=n, spool_price=pv['pack_price'],
                                          cost=round(n * pv['pack_price'], 4), citation=pv['citation']))
    for t in totals.values():
        for k in ('materials_cost', 'purchase_cost', 'printed_cost', 'bought_cost'):
            t[k] = round(t[k], 4)
    if len(totals) > 1:
        gaps.append('lines are priced in %d currencies (%s): not converted, no single total' % (
            len(totals), ', '.join(sorted(totals))))
        provisional.append('mixed currencies')
    vol = [ln['volume_cm3'] for ln in lines if ln['route'] == 'print']
    pl = [ln for ln in lines if ln['route'] == 'print']
    t_known = [ln['print_time'] for ln in pl if (ln.get('print_time') or {}).get('hours') is not None]
    t_missing = ['%s (%s)' % (ln['variant'], ln['print_time']['missing']) for ln in pl
                 if (ln.get('print_time') or {}).get('hours') is None]
    t_prov = [ln['variant'] for ln in pl if (ln.get('print_time') or {}).get('level') in ('knob', 'default')
              or ((ln.get('print_time') or {}).get('basis') or {}).get('basis') not in (None, 'cited', 'measured')
              and (ln.get('print_time') or {}).get('hours') is not None]
    t_default = [ln['variant'] for ln in pl if (ln.get('print_time') or {}).get('level') == 'default']
    time_account = dict(
        default_rate_lines=t_default,
        unit='h', total_h=round(sum(x['hours'] for x in t_known), 4) if t_known else None,
        display=time_display(sum(x['hours'] for x in t_known)) if t_known else None,
        display_rule='shown in hours up to 24 h, in days (24 h of continuous printing each) above; stored in hours',
        complete=not t_missing, missing=t_missing,
        grade='valid' if (t_known and not t_missing and not t_prov and not knobs) else 'provisional',
        lookup_order=['measured part time on the device (none recorded)', 'device rate: ManufacturingLimit %s:%s' %
                      (RATE_GROUP, RATE_KEY), 'material average (none held)', 'knob rate_g_per_h_json',
                      'default %g g/h (stated by Dustin 2026-11-29)' % DEFAULT_RATE_G_PER_H],
        note='an AVERAGE deposition rate per material, not a per-part slice; mass is the solid upper bound%s; this '
             'account is separate from money and never added to it' % (
                 '' if not knobs else ' (with the stated knobs)'))
    for m_ in t_missing:
        gaps.append('print time not estimated: %s' % m_)
    unpriced = [ln['variant'] for ln in lines if ln.get('cost') is None]
    grade = 'invalid' if unpriced else ('provisional' if (provisional or knobs) else 'valid')
    cites = [dict(citation=k, item_ref=v['item_ref'], source=v['source'], price=v['pack_price'],
                  amount='%s' % v['stated_amount'], currency=v['currency'], observed_at=v['observed_at'],
                  url=v['url'], is_estimate=v['is_estimate'], note=v['note']) for k, v in sorted(used.items())]
    excluded = 'energy, machine time, labour, shipping, tax and tooling are not included (raw materials only)'
    tot_words = '; '.join('%s %.2f as consumed, %.2f purchased in whole spools / packs' % (
        c, t['materials_cost'], t['purchase_cost']) for c, t in sorted(totals.items())) or 'nothing priced'
    words = ('%s: raw material cost %s%s; printed volume %s cm3 (solid: an upper bound on filament%s); %d line(s), '
             '%d unpriced; grade %s. %s.' % (
                 assembly, tot_words, '' if not unpriced else ' (PARTIAL: %d line(s) unpriced)' % len(unpriced),
                 '%.1f' % sum(v for v in vol if v) if vol else '0',
                 '' if not knobs else '; ' + ', '.join(knobs), len(lines), len(unpriced), grade, excluded))
    words += (' Print time (separate account): %s.' % (
        '%s%s' % (time_account['display']['text'], '' if time_account['complete'] else ' for the lines with a rate, '
                      '%d line(s) without' % len(t_missing)) + (
            ' (%d line(s) at the stated default %g g/h)' % (len(t_default), DEFAULT_RATE_G_PER_H) if t_default else '')
        if time_account['total_h'] is not None else
        'not estimated (no deposition rate held: a named gap)'))
    return dict(ok=True, assembly=assembly, profile=profile, lines=lines, totals=totals, print_time=time_account,
                printed_volume_cm3=round(sum(v for v in vol if v), 4),
                printed_mass_g=round(sum(ln['mass_g'] for ln in lines if ln['route'] == 'print' and ln['mass_g']), 4),
                mass_basis='solid part volume x core density (manufacturing report mass_g): an UPPER BOUND on the '
                           'filament; infill_fraction %g, waste_fraction %g' % (infill, waste),
                knobs=knobs, unpriced=unpriced, gaps=gaps, provisional=provisional, grade=grade, citations=cites,
                excluded=excluded, item_ref_convention="feedstock '<form>-<core material>' (e.g. 'filament-pla'); "
                                                       "bought parts: the MechPartVariant name",
                words=words)
