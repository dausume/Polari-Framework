"""
@module openmachines.openmachines_categories

mcat-1 (Dustin 2026-12-16: "sub-divide the openmachines into different categories"): a two-level tree.

- Level 1: OSE's own six GVCS categories (habitat, agriculture, industry, energy, materials, transportation).
- Level 2: the machine family, i.e. the root project with its versions and modules beneath it.

A family's category comes from the first evidence that exists, and the basis is kept on every row:
  1. gvcs-chart     the root (or a member) is on the GVCS chart with a category;
  2. wiki-category  the family's own wiki pages carry category tags (custom/wiki_categories.json, read from each
                    page's category links) that map to one category by WIKI_DOMAIN, or name a GVCS machine
                    (WIKI_MACHINE); the most votes wins, and a tie is reported, not broken;
  3. kind           a project of kind 'building' is habitat;
  4. process        a part-making process in the priority weights' tiers is industry;
  5. related        still unassigned, but the family's cited `related` projects (related_json) sit in one category;
  6. none           'unassigned', never guessed.
"""
import json
from collections import Counter

PROV = 'mcat-1'
CATEGORIES = ('habitat', 'agriculture', 'industry', 'energy', 'materials', 'transportation')
TITLES = {'habitat': 'Habitat', 'agriculture': 'Agriculture', 'industry': 'Industry', 'energy': 'Energy',
          'materials': 'Materials', 'transportation': 'Transportation', 'unassigned': 'Unassigned'}
#: wiki category tags that name a GVCS machine -> that machine's gvcs_name (its chart category is used)
WIKI_MACHINE = {'3D Printer': '3D Printer', '3D Scanner': '3D Scanner', 'Bioplastic Extruder': 'Bioplastic Extruder',
                'CEB Press': 'CEB Press', 'CNC Torch Table': 'CNC Torch Table', 'Torch Table': 'CNC Torch Table',
                'Car': 'Car', 'Cement Mixer': 'Cement Mixer', 'Drill Press': 'Drill Press',
                'Gasifier Burner': 'Gasifier Burner', 'Induction Furnace': 'Induction Furnace',
                'Industrial Robot': 'Industrial Robot', 'Ironworker': 'Ironworker', 'Laser Cutter': 'Laser Cutter',
                'LifeTrac': 'Tractor', 'Multimachine': 'Multimachine', 'Nickel-Iron Battery': 'Nickel-Iron Battery',
                'Pelletizer': 'Pelletizer', 'Plasma Cutter': 'Plasma Cutter', 'Power Cube': 'Power Cube',
                'Sawmill': 'Sawmill', 'Solar Concentrator': 'Solar Concentrator', 'Steam Engine': 'Steam Engine',
                'Universal Power Supply': 'Universal Power Supply', 'Universal Rotor': 'Universal Rotor',
                'Wind Turbine': 'Wind Turbine', 'Rototiller': 'Soil Pulverizer'}
#: wiki category tags about a domain -> GVCS category. Tags about the wiki itself (GVCS, EN, Icon, Hint, Video
#: Gallery, Product Ecology, Part Library, Specifications, Research, Status ...) are not listed and carry no vote.
WIKI_DOMAIN = {
    'energy': ('Energy', 'Biofuel', 'Battery', 'Solar Power', 'Solar CHP', 'Solar Turbine', 'Solar Fire',
               'Steam Generator', 'Wind', 'Wind energy', 'Wind turbines', 'Geothermal Energy', 'Hydrogen', 'Power',
               'Power quality', 'Microbial Fuel Cell', 'Pyrolysis Oil', 'Stoves', 'Babington Burner', 'Hydraulics'),
    'agriculture': ('Food and Agriculture', 'Farm equipment', 'Forestry', 'Soil and compost', 'Pests and weeds',
                    'Controlled-environment growing', 'Beekeeping', 'Irrigation', 'Food Storage and Processing',
                    'Holistic Aquaponics Greenhouse Toolkit', 'Incubator'),
    'habitat': ('Housing and construction', 'CEB', 'CEB Construction', 'Microhouse', 'Seed Eco-Home', 'HVAC',
                'Home fittings', 'House', 'Plumbing', 'Water', 'Waste Water Treatment', 'Earth moving', 'Earthworks',
                'Infrastructure', 'Open Building Institute'),
    'industry': ('Metalworks', 'Digital Fabrication', '3D Printing', 'Electronics', 'RepLab', 'RepLab Tools',
                 'Automation', 'Hole Puncher', 'Lathe', 'Textiles', 'Tools'),
    'materials': ('Materials', 'Bio-Petrochemistry', 'Biochar', 'Bioplastics', 'Composite Materials',
                  'FDM Filament Production', 'Lyman Filament Extruder', 'OSE Filament Extruder',
                  'Chemical engineering for OSE use', 'Waste Management'),
    'transportation': ('Transport', 'Vehicles', 'Open Source Automobile', 'Vélocar', 'Wikispeed'),
}
_DOMAIN = {t: c for c, ts in WIKI_DOMAIN.items() for t in ts}


def _slug(name):
    return name.split(':', 1)[1]


def category_rows(projects, wiki_categories, process_tiers, makes, capabilities):
    """-> (SEED_MACHINE_CATEGORIES, SEED_CATEGORY_ASSIGNMENTS). One assignment per project; one category row per
    level-1 category and per family (level 2)."""
    by = {p['name']: p for p in projects}
    chart = {p['gvcs_name']: p['gvcs_category'] for p in projects if p.get('gvcs_name') and p.get('gvcs_category')}

    def root(n):
        seen = set()
        while by.get(n, {}).get('parent') in by and n not in seen:
            seen.add(n)
            n = by[n]['parent']
        return n
    families = {}
    for p in projects:
        families.setdefault(root(p['name']), []).append(p['name'])
    caps_proc = {}
    for c in capabilities:
        caps_proc.setdefault(c.get('tool_ref') or c.get('project_ref') or '', []).append(c.get('process', ''))

    def wiki_votes(names):
        v, ev = Counter(), []
        for n in names:
            for t in wiki_categories.get(n, []):
                c = _DOMAIN.get(t) or chart.get(WIKI_MACHINE.get(t, ''))
                if c:
                    v[c] += 1
                    ev.append('%s: %s' % (n, t))
        return v, ev

    decided = {}
    for r, members in sorted(families.items()):
        rp = by[r]
        basis, cat, ev, note = 'none', 'unassigned', [], ''
        gv = [(n, by[n]['gvcs_category']) for n in [r] + sorted(members) if by[n].get('gvcs_category')]
        if gv:
            basis, cat, ev = 'gvcs-chart', gv[0][1], ['%s on the GVCS chart: %s' % gv[0]]
        else:
            v, wev = wiki_votes([r] + sorted(set(members) - {r}))
            top = v.most_common()
            if top and (len(top) == 1 or top[0][1] > top[1][1]):
                basis, cat, ev = 'wiki-category', top[0][0], wev
            elif top:
                note = 'wiki tags tie between %s; not broken' % ', '.join('%s %d' % kv for kv in top if kv[1] == top[0][1])
                ev = wev
            if cat == 'unassigned' and any(by[n]['kind'] == 'building' for n in members):
                basis, cat, ev = 'kind', 'habitat', ['kind building']
            if cat == 'unassigned':
                hits = sorted({x for n in members for x in
                               [((makes.get(n) or {}).get('process') or '')] + caps_proc.get(n, []) if x in process_tiers})
                if hits:
                    basis, cat, ev = 'process', 'industry', ['part-making process: %s' % ', '.join(hits)]
        decided[r] = [cat, basis, ev, note]
    fam_of = {n: r for r, ms in families.items() for n in ms}
    for r, members in sorted(families.items()):
        if decided[r][0] != 'unassigned':
            continue
        rel = Counter()
        rev = []
        for n in members:
            for x in json.loads(by[n].get('related_json') or '[]'):
                c = decided.get(fam_of.get(x), ['unassigned'])[0]
                if c != 'unassigned':
                    rel[c] += 1
                    rev.append('%s related to %s (%s)' % (n, x, c))
        if len(rel) == 1:
            decided[r][:3] = [next(iter(rel)), 'related', rev]
        elif rel:
            decided[r][3] = (decided[r][3] + '; ' if decided[r][3] else '') + 'related projects disagree: %s' % dict(rel)
    assign, cats = [], {}
    for r, members in sorted(families.items()):
        rp = by[r]
        cat, basis, ev, note = decided[r]
        fam = 'mcat:%s/%s' % (cat, _slug(r))
        cats.setdefault('mcat:' + cat, dict(name='mcat:' + cat, level=1, parent_ref='', title=TITLES[cat],
                                            root_project_ref='', member_count=0, is_prior=True, provenance_id=PROV,
                                            notes=''))
        cats[fam] = dict(name=fam, level=2, parent_ref='mcat:' + cat, title=rp.get('display_name') or _slug(r),
                         root_project_ref=r, member_count=len(members), is_prior=True, provenance_id=PROV, notes=note)
        cats['mcat:' + cat]['member_count'] += len(members)
        for n in sorted(members):
            own, _ = wiki_votes([n])
            other = sorted(set(own) - {cat})
            assign.append(dict(name='mcata:%s' % n, project_ref=n, category_ref='mcat:' + cat, family_ref=fam,
                               basis=basis, evidence_json=json.dumps(ev[:12]), also_json=json.dumps(other),
                               is_prior=True, provenance_id=PROV, notes=note))
    return sorted(cats.values(), key=lambda c: c['name']), assign
