"""
@module openmachines.openmachines_parts

mpm-3 (arc mpm): machine BOMs decomposed into shared stock sections, parts and part uses (custom/bom_parts.json,
built by ~/mech-app/ose-tools/bom_parts.py from LifeTrac v25's generated BOM and the wiki's Power Cube VII BOM).
A stock section and a part are each stored once, however many machines use them; `compression()` reports what that
saves.
"""
import json

PROV = 'mpm-3'
#: stock family -> mech parametric_parts family that generates its geometry (mpm-4). plate and flat bar are a
#: drilled-plate, a round tube with a stated wall an annular-spacer whose thickness is the length, rebar a
#: solid-round-rod at its nominal diameter (deformations not modelled). Expanded metal is a mesh, not a solid: none.
MECH_FAMILIES = {'rectangular-tube': 'rectangular-tube', 'solid-round-rod': 'solid-round-rod',
                 'angle-section': 'angle-section', 'plate': 'drilled-plate', 'flat-bar': 'drilled-plate',
                 'round-tube': 'annular-spacer', 'rebar': 'solid-round-rod'}
MAPPING_NOTES = {'rebar': 'nominal diameter only; rebar deformations are not modelled',
                 'round-tube': 'annular-spacer with thickness = tube length',
                 'plate': 'drilled-plate; the cut outline is the DXF, a rectangle only where stated',
                 'flat-bar': 'drilled-plate: width = bar width, height = cut length, thickness = bar thickness'}
#: the source each project's BOM came from (for the README / plan); notes on the project link
BOM_NOTES = {'ose:tractor': 'LifeTrac v25 (OpenSourceEcology/LifeTrac, LifeTrac-v25/DESIGN-STRUCTURAL)',
             'ose:ceb-press-v17.08': 'CEB Press v17.08 BOM sheet linked from the wiki page (revision 255957), CSV fetched '
                                     '2026-12-17 sha1 8fd16b260e; read row by row, vendor contacts never copied (mpm-6)',
             'ose:ceb-press': 'CEB press v2509P, the most recent version (OpenSourceEcology/CEB-Press v2509P, commit '
                              '329a1f9a0a; OpenSCAD blanks from vars.scad, counts from the assembly model) (mpm-7)',
             'ose:lifetrac-6': 'LifeTrac 6, the stable version ("In active use."): the steel order sheet its Parts Order '
                               'page links; quantities are per order, machines per order not printed (mpm-7)',
             'ose:power-cube-v17.11': 'Power Cube v17.11, the most recent complete Power Cube with a BOM: the sheet its '
                                      'wiki page embeds (revision 175501), per cube (mpm-8)',
             'ose:d3d-pro-v20.07': 'D3D Pro v20.07, the stable release ("Stable Release Version - D3D Pro v20.07", '
                                   '3D_Printer_Genealogy): the BOM sheet D3D_Pro_v20.07_BOM embeds (revision 255090), '
                                   'per machine; tools not parts (mpm-9)',
             'ose:d3d-pro-v23.12': 'D3D Pro v23.12, the most recent D3D Pro (3D_Printer_Genealogy, newest on top): the BOM '
                                   'sheet D3D_Pro_v23.12_BOM links, per machine; tools, packaging, filament and stickers '
                                   'not parts (mpm-9)',
             'ose:universal-axis': 'Universal Axis (8 mm), ONE axis: the D3D Mega v23.05 BOM sheet (D3D_Mega_v23.05_BOM, '
                                   'revision 289536) states 11 axes; only rows it ties to the axes, each total / 11 '
                                   '(exact). Belt length is the equation eq-om-ua-belt-length (mpm-9)',
             'ose:seed-eco-home-4': 'Seed Eco-Home 4, the stable house ("OSE\'s first Production Model"): the "Final" sheet '
                                    'its BOM page links (Seed_Eco-Home_4_BOM, revision 307303), CSV fetched 2026-12-18 '
                                    'sha1 fe34819e2a. The sheet states no unit for its counts, and it is the buy list of more than '
                                    'one house ("both houses", "for 3 houses", "150 R2000, 114 R1300"): a count is not '
                                    'the count for one Seed Eco-Home 4. Each line keeps its Purpose note (mpm-16)',
             'ose:quick-attach-plate': 'Bobcat-standard Quick Attach V3 (Oct 07, 2017), MALE side, ONE attach = 2 modules: '
                                       'read from the stored shapes of the CAD Bobcat_Standard_Quick_Attach links (revision '
                                       '160121); no BOM is printed. FEMALE side (lines qa-female): the '
                                       'current file, 23 October 2017, 42 in wide for the MicroTrac. Embedded licence field "All rights reserved", the wiki '
                                       'is CC BY-SA 4.0 (D-ose-1) (mpm-10, mpm-11)'}


def _blank_recipe(stock, cut):
    """The mech recipe of a cut-stock part's BLANK, where the section and the cut fully state it; else None.
    Holes are on the drawing and are not in the recipe (the part notes say how many). Build-time only."""
    from mech.custom.parametric_parts import SCHEMA
    sec, fam, L = json.loads(stock['section_json']), stock['family'], cut.get('length_mm')
    if not isinstance(L, (int, float)) or L <= 0:
        return None
    need = {'angle-section': ('leg_a_mm', 'leg_b_mm', 'thickness_mm'), 'rectangular-tube': ('width_mm', 'height_mm', 'wall_mm'),
            'solid-round-rod': ('diameter_mm',), 'rebar': ('diameter_mm',), 'round-tube': ('outer_diameter_mm', 'wall_mm')}
    if not all(isinstance(sec.get(k), (int, float)) for k in need.get(fam, ('?',))):
        return None                                         # a section number is not printed: no recipe
    if fam == 'angle-section':
        par = dict(leg_a_mm=sec['leg_a_mm'], leg_b_mm=sec['leg_b_mm'], thickness_mm=sec['thickness_mm'], length_mm=L)
    elif fam == 'rectangular-tube':
        par = dict(width_mm=sec['width_mm'], height_mm=sec['height_mm'], wall_mm=sec['wall_mm'], length_mm=L)
    elif fam in ('solid-round-rod', 'rebar'):
        par = dict(diameter_mm=sec['diameter_mm'], length_mm=L)
    elif fam == 'round-tube' and 'wall_mm' in sec:
        par = dict(inner_diameter_mm=round(sec['outer_diameter_mm'] - 2 * sec['wall_mm'], 6),
                   outer_diameter_mm=sec['outer_diameter_mm'], thickness_mm=L)
    else:
        return None
    return dict(schema=SCHEMA, family=MECH_FAMILIES[fam], units='mm', parameters=par, features=[])


def attach_recipes(data):
    """Build-time only (~/mech-app/ose-tools/bom_parts.py): put each cut-stock part's blank mech recipe and revision
    into the data. It imports mech; the seed never does (selftest check 8), it only copies these fields."""
    from mech.custom import parametric_parts as pp
    sby = {s['name']: s for s in data.get('stocks', [])}
    for p in data.get('parts', []):
        p['mech_recipe_json'], p['mech_recipe_revision'] = '', ''
        if not p['stock_ref']:
            continue
        cut = json.loads(p['cut_json'])
        rec = _blank_recipe(dict(sby[p['stock_ref']]), cut)
        if rec:
            rec = pp.normalize(rec)
            p['mech_recipe_json'], p['mech_recipe_revision'] = pp.canonical_json(rec), pp.revision(rec)
            if cut.get('holes') and 'holes are on the drawing' not in p.get('notes', ''):
                p['notes'] = (p['notes'] + '; ' if p.get('notes') else '') + \
                    'recipe is the blank: %d holes are on the drawing, not in the recipe' % cut['holes']
    return data


def part_rows(data, project_names):
    stocks = [dict(s, mech_family_ref=MECH_FAMILIES.get(s['family'], '') if not (
                   s['family'] == 'round-tube' and 'wall_mm' not in json.loads(s['section_json'])) else '',
                   notes='; '.join(x for x in (s.get('notes', ''), MAPPING_NOTES.get(s['family'], '') if s['family']
                                               != 'round-tube' or 'wall_mm' in json.loads(s['section_json']) else
                                               'wall not stated: no mech family until it is') if x),
                   is_prior=True, provenance_id=PROV)
              for s in data.get('stocks', [])]
    parts = [dict(p, mass_each_kg=p.get('mass_each_kg') or 0.0, mech_recipe_json=p.get('mech_recipe_json', ''),
                  mech_recipe_revision=p.get('mech_recipe_revision', ''), is_prior=True, provenance_id=PROV)
             for p in data.get('parts', [])]
    uses = [dict(u, is_prior=True, provenance_id=PROV,
                 notes=' '.join(x for x in (u.get('notes', ''), BOM_NOTES.get(u['project_ref'], '')) if x))
            for u in data.get('uses', []) if u['project_ref'] in project_names]
    return stocks, parts, uses


def compression(stocks, parts, uses):
    """Rows stored vs one row per BOM line; stock sections shared by more than one machine."""
    by_stock = {}
    pmap = {p['name']: p for p in parts}
    for u in uses:
        s = pmap[u['part_ref']]['stock_ref']
        if s:
            by_stock.setdefault(s, set()).add(u['project_ref'])
    return dict(bom_lines=len(uses), parts=len(parts), stock_sections=len(stocks),
                shared_stock=sorted(s for s, ps in by_stock.items() if len(ps) > 1),
                cut_lines=sum(1 for u in uses if pmap[u['part_ref']]['stock_ref']),
                cut_lines_per_section=round(sum(1 for u in uses if pmap[u['part_ref']]['stock_ref'])
                                            / max(1, len(stocks)), 2),
                with_mech_family=sorted(s['name'] for s in stocks if s['mech_family_ref']),
                with_recipe=sum(1 for p in parts if p.get('mech_recipe_revision')),
                distinct_recipes=len({p['mech_recipe_revision'] for p in parts if p.get('mech_recipe_revision')}))
