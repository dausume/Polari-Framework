"""
@module polariApiServer.module_pages_seed

No-code Display PAGES for the backend modules that had APIs but no
frontend surface (FRONTEND_WORK_MAP.md section B3, Dustin 2026-07-16:
"build out UIs for ones that do not have UIs yet, no-code based
primarily if at all possible"). Every page here is PURE DATA — rows of
the two generic registered components (class-rows-table /
api-structured-panel, see polari-platform-angular
components/dashboard/generic/) — so future module pages need a seed
row, not Angular work. No api-json-panel (Dustin: "there should not
be any json showing on the screens, everything should be configured
tables, graphs, or visualizations"): every GET payload reads through
the STRUCTURED panel, with `pick`/`hide` tuned per path so nothing
lands in its JSON expander.

Routes land at /display/<pageRoute> (the aquaponics pot-geometry
pattern). Detail panels point at the modules' seeded demo rows
(demo-household, basil-loop-direct, saltwater-food-forest, …); repoint
by editing the Display row — it's a knob, not code.
"""

import json


def _table(item_id, index, segments, title, class_name, columns='',
           max_rows=0, column_formats='', description='',
           filter_field='', filter_value='', data_path='',
           select_field='', select_scope='', selected_value='', empty_text='', row_link_tab_field='',
           edit_fields='', edit_action=None, edit_enabled_field='', row_action=None, max_height=0, edit_signed_field='',
           searchable=False, search_placeholder='', row_actions=None):
    """`column_formats` = csv of `column:format` pairs, handed to
    class-rows-table as `columnFormats`. The one format so far is
    `person` (his rule D18-1): the column holds an opaque Keycloak
    subject id, so the cell shows it shortened with the whole id in the
    tooltip, and the visible rows' ids are resolved to names at RENDER
    time through the gated door `POST /api/security/people`. No name is
    ever stored in a row.

    `description` (his 2026-10-04 verdict: "many rows of data with no
    demonstratables ... do not even have proper descriptions of what
    each table is for and what its row and column logic is") is the
    ONE generic field every table (every component, in fact — see
    `item.description` on the frontend) carries: what the table is
    for, "one row = ...", and the column meanings in short — rendered
    by dashboard-renderer under the item's title, no per-component
    work needed. Callers write it from the backing class's own
    docstring/field comments, never invented.

    cpc A3/A4 (2026-12-08): `data_path` may be `solution:<name>?input=value&...#pick` - the rows a seeded solution returns
    (POST /executeSolutionStepped), `{scope:key}` filled as in any data_path; `searchable` adds a search box over the rows read.

    `filter_field`/`filter_value` push straight through to
    class-rows-table's existing filter inputs (readiness split etc.);
    `filter_value` may be a csv SET, handled there already.

    fsc-3 row interaction (all optional, generic, only written when set so every older page's seed is unchanged):
    `select_field` + `select_scope` make a row CLICKABLE: it sets the page scope key `select_scope` to the row's `select_field`
    (a second click on the selected row, or Escape, clears it); `selected_value` is normally `'{scope:<select_scope>}'` so the
    table can show which row is selected. Another table reads the same scope as `{scope:<key>}` inside ITS data_path.
    `empty_text`: shown instead of a fetch while the data_path still has an empty `param=` (a scope nothing has picked yet).
    `row_link_tab_field`: clicking a row opens the page tab whose key is that field of the row (`?tab=`).

    fsc-3 EDITING (optional, generic): `edit_fields` = csv of NUMERIC columns shown as inputs; on commit the table calls `edit_action`
    = {method, path, body_template, [then_scope]} - `{field}` in the path / body (keys and values) is that field of the row, a value
    that is exactly `"{value}"` becomes the edited number. `edit_enabled_field`: the row field that must be truthy for the row to be
    editable (otherwise it shows as plain text). `edit_signed_field` (tmp-1): the row field that, when truthy, lets that row's boxes take a
    negative number (a temperature, a temperature coefficient); otherwise a box takes 0 or more. `row_action` = {label, method, path, body_template, show_when_field, [then_scope]}:
    a button in the row's last cell (shown when that row field is truthy), same templating. `then_scope` = {key, from} sets page scope
    `key` to the response's field `from` after the call. After every successful call the table sets page scope `rev` (a counter), so
    any table whose data_path carries `rev=r{scope:rev}` fetches again.

    fsc-3b: `max_height` (px, 0 = none) caps the table's height: it scrolls INSIDE its own box and its header row stays in view - for a long list
    that must not push the rest of the page down. `column_formats` also takes `column:fixed:N` (a number shown with N decimals, default 1; the
    cell's tooltip keeps the precise value)."""
    inputs = {'className': class_name, 'columns': columns,
              'maxRows': max_rows,
              'columnFormats': column_formats,
              'filterField': filter_field,
              'filterValue': filter_value,
              'dataPath': data_path}
    for k, v in (('selectField', select_field), ('selectScope', select_scope), ('selectedValue', selected_value),
                 ('emptyText', empty_text), ('rowLinkTabField', row_link_tab_field)):
        if v:
            inputs[k] = v
    if max_height:
        inputs['maxHeight'] = int(max_height)
    if row_actions:                                  # cpc A5: more row buttons after row_action
        inputs['rowActions'] = list(row_actions)
    if searchable:                                   # cpc A4: a search box narrowing the rows already read
        inputs['searchable'] = True
        if search_placeholder:
            inputs['searchPlaceholder'] = search_placeholder
    for k, v in (('editFields', edit_fields), ('editAction', edit_action), ('editEnabledField', edit_enabled_field), ('editSignedField', edit_signed_field),
                 ('rowAction', row_action)):
        if v:
            inputs[k] = v
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'description': description,
        'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'class-rows-table',
            'inputs': inputs,
        },
        'item': None, 'nestedRows': [],
    }


def _api(item_id, index, segments, title, path):
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'api-json-panel',
            'inputs': {'path': path},
        },
        'item': None, 'nestedRows': [],
    }


def _component(item_id, index, segments, title, component_name, inputs, description=''):
    """wb-2: ANY registered generic component as a display item - `{type:'component', componentProps:{componentName, inputs}}`. The wb-1 kinds `cards`,
    `picker-button` and `steps` use it (their `inputs` shapes are documented in class-rows-cards.ts); `{scope:key}` inside `inputs` (nested too) is filled by the
    page. `description` - see `_table`."""
    return {'id': item_id, 'index': index, 'type': 'component', 'rowSegmentsUsed': segments, 'gridColumnStart': None, 'title': title, 'description': description,
            'visible': True, 'collapsed': False, 'cssClass': '', 'componentProps': {'componentName': component_name, 'inputs': inputs}, 'item': None, 'nestedRows': []}


def _sapi(item_id, index, segments, title, path, pick='', hide='',
          description=''):
    """A GET payload through the generic STRUCTURED reading (chips /
    prose / tables / key-value) — never a JSON wall (Dustin: "there
    should not be any json showing on the screens"). `pick` = dot-path
    into the payload to render instead of the whole; `hide` = csv of
    top-level keys to drop — tuned per path so no key is left for the
    panel's JSON expander (dict-of-dicts and empty dicts land there).
    `description` — see `_table`."""
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'description': description,
        'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'api-structured-panel',
            'inputs': {'path': path, 'pick': pick, 'hideKeys': hide,
                       'title': ''},
        },
        'item': None, 'nestedRows': [],
    }


def _svg_panel(item_id, index, segments, title, data_path, description='', markers_path=''):
    """demo1b (his 2026-10-04 verdict: "many rows of data with no demonstratables"): the ONE generic drawing
    mechanism, reused on /display/board-layout (per-layer SVGs), /display/board-schematic (the schematic SVG)
    and /display/boards (the generated pin-map SVG) — never a per-page image component. `data_path` is a GET
    that returns EITHER `{ok, items:[{label, url}]}` (a selector over several SVGs — layers, or several boards'
    schematics) or `{ok, url}` (one SVG), or the raw `<svg …>` document itself (the generated pinmap route).
    `markers_path` is an optional second GET of `{ok, items:[{x, y, label, severity}]}` (DRC/ERC findings'
    x_mm/y_mm) drawn as circles over the image when the loaded SVG's own viewBox can be read — never required."""
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'description': description,
        'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'api-svg-panel',
            'inputs': {'dataPath': data_path, 'markersPath': markers_path},
        },
        'item': None, 'nestedRows': [],
    }


def _firmware_panel(item_id, index, segments, title, solutions_path, description='', initial=''):
    """fs-1 item 2: the ONE new generic component this slice adds — `firmware-solution-panel`. A configured table
    cannot host a solution picker, the three-part canvas (task list / schedule lanes / register map), or the pin-map
    drag (D-fs-2). `solutions_path` lists FirmwareSolutions (GET {ok, solutions}); the panel derives the per-solution
    GET (`{solutions_path}/{name}`, fs-0's shape: solution/schedule/assignments/validation) and the assign door
    (`{solutions_path}/{name}/assign`) from the same base, and fetches the board's own pinmap.svg
    (`/api/board/{board}/pinmap.svg`) by the solution's `board_resolved`. `initial` preselects a solution name."""
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'description': description,
        'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'firmware-solution-panel',
            'inputs': {'solutionsPath': solutions_path, 'initial': initial},
        },
        'item': None, 'nestedRows': [],
    }


def _layout_view(item_id, index, segments, title, description='', mode='build', data_path='/api/layout/{config}', steps_path='/api/layout/steps',
                 config='uno-light', board='{scope:board}', scheme='{scope:scheme}', session=''):
    """lay-2: the N-board layout renderer (`hardware-layout-view`) - the second sanctioned d3 component (D-ptv-1). `data_path` is the layout door (`{config}` is filled by the
    component from the page's `?config=`, else `config`), `steps_path` the steps door (build mode), `mode` build|bench; `board`, `scheme` and `session` are page-scope
    placeholders (`{scope:..}`) the page re-substitutes in place. The component announces the page scopes `config`, `board`, `scheme`, `component` and `net` so the tables beside it can follow (and it follows `component` when another view sets it)."""
    return {
        'id': item_id, 'index': index, 'type': 'component',
        'rowSegmentsUsed': segments, 'gridColumnStart': None,
        'title': title, 'description': description,
        'visible': True, 'collapsed': False,
        'cssClass': '',
        'componentProps': {
            'componentName': 'hardware-layout-view',
            'inputs': {'dataPath': data_path, 'stepsPath': steps_path, 'mode': mode, 'config': config, 'board': board, 'scheme': scheme, 'session': session,
                       'component': '{scope:component}', 'net': '{scope:net}'},
        },
        'item': None, 'nestedRows': [],
    }


def _row(index, items, min_height=320, css_class=''):
    """`css_class='side-by-side'` (fsc-3b): the row's panels sit in ONE line on a wide page and stack, one under the other, when the page body is narrow."""
    return {
        'index': index, 'rowSegments': 12,
        'minRowHeight': min_height, 'maxRowHeight': 0,
        'autoHeight': True, 'cssClass': css_class, 'items': items,
    }


def _tab(key, title, rows, description=''):
    """fsc-3: one STATIC tab of a tabbed page: `key` (the `?tab=` value), `title` (the label) and `rows` exactly as a page's rows
    (built with `_row` / `_table`). `description` is a plain-words line under the tab strip while the tab is open."""
    tab = {'key': key, 'title': title, 'rows': rows}
    if description:
        tab['description'] = description
    return tab


def _tabs_from(data_path, key_field, title_field, rows_template, insert_at=None):
    """fsc-3: GENERATED tabs - one tab per row of the list door `data_path` (GET returning {rows: [...]} or a bare list). The tab's key
    is the row's `key_field`, its label the row's `title_field`; `rows_template` is page rows in which every `{key}` (and `{title}`) is
    replaced by that tab's key (title) - typically inside a table's data_path. `insert_at` = how many static tabs come BEFORE the
    generated ones (default None = after every static tab)."""
    out = {'data_path': data_path, 'key_field': key_field, 'title_field': title_field, 'rows_template': rows_template}
    if insert_at is not None:
        out['insert_at'] = insert_at
    return out


def _page(name, route, description, source_class, rows, title='', tabs=None, tabs_from=None, scope_query=None):
    """`title` (optional) is the readable page title the header shows; it rides in the definition JSON (`title`). Without it the header
    humanizes `name` ("pin-view" -> "Pin view").

    fsc-3 TABS (optional; a page without them renders exactly as before): `tabs` = list of `_tab(...)` (static tabs, in order) and
    `tabs_from` = one `_tabs_from(...)` (generated tabs, spliced in at its `insert_at`). `rows` still render above the tab strip and are
    shared by every tab. The open tab is kept in the URL (`?tab=<key>`) so a shared link opens it; no `?tab=` opens the first tab.

    fst-1 `scope_query` (optional): page-scope keys seeded from the URL's query string — `scope_query=['config', 'session']` makes
    `/display/firmware-state?config=uno-light` fill `{scope:config}` before the first render (and again when the query changes), so a plain
    configured-tables page can be bound by a link, with no component announcing the scope."""
    definition = {'rows': rows}
    if scope_query:
        definition['scope_from_query'] = list(scope_query)
    if title:
        definition['title'] = title
    if tabs:
        definition['tabs'] = tabs
    if tabs_from:
        definition['tabs_from'] = tabs_from
    return {
        'name': name,
        'description': description,
        'source_class': source_class,
        'isPage': True,
        'pageRoute': route,
        'linkedSolutions': '[]',
        'definition': json.dumps(definition),
    }


SEED_MODULE_PAGE_DISPLAYS = [
    _page(
        'nutrition-home', 'nutrition',
        'Household nutrition: foods + nutrient contents, person/'
        'household daily needs, and garden-plan coverage — the '
        'harvest-to-meal ledger.',
        'FoodItem',
        [
            _row(0, [
                _table('nutrition-foods', 0, 6, 'Foods', 'FoodItem'),
                _table('nutrition-nutrients', 1, 6, 'Dietary nutrients',
                       'DietaryNutrient'),
            ]),
            _row(1, [
                # /persons/{name}/needs is POST-only (405 on GET) —
                # the GET surface for one person's daily needs is the
                # thresholds report: calorie target + DGA limits +
                # AMDR tables (the per-nutrient map is on the profile
                # page).
                _sapi('nutrition-person-needs', 0, 6,
                      'Daily needs — demo-alex (calorie target, DGA '
                      'limits, AMDR)',
                      '/api/nutrition/persons/demo-alex/thresholds'
                      '?period=day', hide='thresholds'),
                _sapi('nutrition-household-needs', 1, 6,
                      'Household needs — demo-household (week totals '
                      'per nutrient)',
                      '/api/nutrition/households/demo-household/needs',
                      pick='totals'),
            ]),
        ]),
    # ── nmp-8: the meal-planning pages (all pure data) ────────
    _page(
        'nutrition-profile', 'nutrition/profile',
        'nmp-8: one person, honestly — obesity screening (with its '
        'caveats), the healthy calorie envelope + per-slot bands, '
        'per-nutrient thresholds with derivations, and the Hall '
        'weight trajectory vs observations.',
        'PersonProfile',
        [
            _row(0, [
                _table('nmp-profiles', 0, 6, 'People', 'PersonProfile'),
                _sapi('nmp-obesity', 1, 6,
                      'Obesity screening — demo-alex (with caveats)',
                      '/api/nutrition/persons/demo-alex/obesity'),
            ]),
            _row(1, [
                _sapi('nmp-envelope', 0, 4,
                      'Calorie envelope + slot bands — demo-alex',
                      '/api/nutrition/persons/demo-alex/envelope'),
                # the per-nutrient map is {nutrient: {min,max,…}} —
                # picked, every nutrient renders as its own key/value
                # block; the day-level limits ride beside it.
                _sapi('nmp-thresholds', 1, 4,
                      'Thresholds (day) — demo-alex, per nutrient',
                      '/api/nutrition/persons/demo-alex/thresholds',
                      pick='thresholds'),
                _sapi('nmp-thresholds-limits', 2, 4,
                      'Thresholds (day) — demo-alex: calorie target, '
                      'DGA limits, AMDR',
                      '/api/nutrition/persons/demo-alex/thresholds',
                      hide='thresholds'),
            ]),
            _row(2, [
                _sapi('nmp-trajectory', 0, 12,
                      'Weight trajectory (Hall model; own profile '
                      'only by default) — projection, band, '
                      'observations',
                      '/api/nutrition/persons/demo-alex/trajectory'),
            ]),
        ]),
    _page(
        'nutrition-meals', 'nutrition/meals',
        'nmp-8: meal templates (gate-checked), variations, plans and '
        'their rollups vs thresholds — warnings name symptoms, '
        'suggestions never auto-edit.',
        'MealTemplate',
        [
            _row(0, [
                _table('nmp-templates', 0, 6, 'Meal templates',
                       'MealTemplate'),
                _table('nmp-variations', 1, 6, 'Variations',
                       'VariationDefinition'),
            ]),
            _row(1, [
                _sapi('nmp-template-gate', 0, 4,
                      'The authoring gate — chicken-bowl-dinner '
                      '(refusals, warnings, named gaps)',
                      '/api/nutrition/templates/chicken-bowl-dinner'
                      '/validate'),
                _sapi('nmp-template-rollup', 1, 4,
                      'Per-meal rollup — chicken-bowl-dinner, per '
                      'nutrient',
                      '/api/nutrition/templates/chicken-bowl-dinner'
                      '/rollup', pick='perMeal'),
                _sapi('nmp-template-gl', 2, 4,
                      'Glycemic load — chicken-bowl-dinner (foods '
                      'without a GI named)',
                      '/api/nutrition/templates/chicken-bowl-dinner'
                      '/rollup', hide='perMeal'),
            ]),
            _row(2, [
                _table('nmp-plans', 0, 6, 'Meal plans',
                       'MealPlanDefinition'),
                _table('nmp-entries', 1, 6, 'Plan entries',
                       'MealEntry'),
            ]),
        ]),
    _page(
        'nutrition-recipes', 'nutrition/recipes',
        'nmp-8: recipes with the retention/yield engine — '
        'per-serving nutrition labels with raw-vs-cooked provenance; '
        'the tolerance table with citations and confidence grades.',
        'Recipe',
        [
            _row(0, [
                _table('nmp-recipes', 0, 6, 'Recipes', 'Recipe'),
                _table('nmp-lines', 1, 6, 'Ingredient lines',
                       'IngredientLine'),
            ]),
            _row(1, [
                _sapi('nmp-recipe-nutrition', 0, 4,
                      'Per-serving label — chicken-rice-bowl, per '
                      'nutrient (raw-vs-cooked provenance)',
                      '/api/nutrition/recipes/chicken-rice-bowl'
                      '/nutrition', pick='perServing'),
                _sapi('nmp-recipe-lines', 1, 4,
                      'Recipe lines — chicken-rice-bowl (mass, '
                      'retention method per line)',
                      '/api/nutrition/recipes/chicken-rice-bowl'
                      '/nutrition', hide='perServing,total'),
                _sapi('nmp-tolerances', 2, 4,
                      'Tolerance table (cited, confidence-graded)',
                      '/api/nutrition/tolerances', pick='tolerances'),
            ]),
        ]),
    _page(
        'nutrition-activity', 'nutrition/activity',
        'nmp-8: activity (Compendium METs, verbatim + attributed), '
        'logged weeks, the day timeline with timing evaluations, and '
        'the honest fasted-exercise page.',
        'ActivityDefinition',
        [
            _row(0, [
                _table('nmp-activities', 0, 6, 'Activities '
                       '(2024 Adult Compendium, values unaltered)',
                       'ActivityDefinition'),
                _table('nmp-activity-logs', 1, 6, 'Activity logs',
                       'ActivityLog'),
            ]),
            _row(1, [
                _sapi('nmp-activity-week', 0, 6,
                      'Logged week — demo-alex (minutes by band, '
                      'sessions, kcal)',
                      '/api/nutrition/persons/demo-alex/activity-week'),
                _sapi('nmp-fasted', 1, 6,
                      'Fasted exercise — honestly (does / does not '
                      'do, caveats, citations)',
                      '/api/nutrition/fasted-exercise'),
            ]),
        ]),
    _page(
        'nutrition-garden', 'nutrition/garden',
        'nmp-8: the garden loop — coverage of a meal plan or '
        'household from the hydroponic garden, gaps named, '
        'uncoverable nutrients pointed at their real source.',
        'GardenPlanDefinition',
        [
            _row(0, [
                _table('nmp-gardens', 0, 4, 'Garden plans',
                       'GardenPlanDefinition'),
                _sapi('nmp-coverage', 1, 4,
                      'Coverage — starter-garden (week), per nutrient',
                      '/api/nutrition/garden-plans/starter-garden'
                      '/coverage', pick='coverage'),
                _sapi('nmp-coverage-harvests', 2, 4,
                      'Coverage — starter-garden: harvests + the '
                      'limiting nutrient',
                      '/api/nutrition/garden-plans/starter-garden'
                      '/coverage', hide='coverage'),
            ]),
            _row(1, [
                _sapi('nmp-garden-suggest', 0, 12,
                      'Planting suggestions (arithmetic shown) + '
                      'uncoverable nutrients and their real source',
                      '/api/nutrition/garden-plans/starter-garden'
                      '/suggest'),
            ]),
        ]),
    _page(
        'vermicompost-home', 'vermicompost',
        'aqp-7 worm-compost enrichment loops: bins, profiles, loops, '
        'and the direct-vs-periodic mode comparison for the demo '
        'basil loop.',
        'CompostLoopDefinition',
        [
            _row(0, [
                _table('vc-loops', 0, 6, 'Compost loops',
                       'CompostLoopDefinition'),
                _table('vc-bins', 1, 6, 'Compost bins',
                       'CompostBinDefinition'),
            ]),
            _row(1, [
                _sapi('vc-compare', 0, 6,
                      'Mode comparison — basil-loop-direct (direct vs '
                      'periodic, recommendation + why)',
                      '/api/aquaponics/compost-loops/basil-loop-direct/'
                      'compare-modes'),
                _sapi('vc-enriched', 1, 6,
                      'Enriched water — basil-loop-direct (base / '
                      'uplift / enriched mg per L)',
                      '/api/aquaponics/compost-loops/basil-loop-direct/'
                      'enriched-water'),
            ]),
        ]),
    _page(
        'tanks-home', 'tanks',
        'Freshwater/saltwater tank systems: substrates, species, '
        'systems, and the demo saltwater food forest balance + yield.',
        'TankSystemDefinition',
        [
            _row(0, [
                _table('tanks-systems', 0, 7, 'Tank systems',
                       'TankSystemDefinition'),
                _table('tanks-substrates', 1, 5, 'Substrates',
                       'TankSubstrateDefinition'),
            ]),
            _row(1, [
                _sapi('tanks-balance', 0, 6,
                      'Balance — saltwater-food-forest (N/P per day, '
                      'substrate beds, roles present)',
                      '/api/tanks/systems/saltwater-food-forest/balance'),
                _sapi('tanks-yield', 1, 6,
                      'Yield — saltwater-food-forest (per species + '
                      'nutrients supplied)',
                      '/api/tanks/systems/saltwater-food-forest/yield'),
            ]),
        ]),
    _page(
        'biomining-home', 'biomining',
        'Biomining / bioextraction: bacteria+algae agents, mineral '
        'products, systems, and the demo iron-ferrite biomine yield.',
        'BiomineSystemDefinition',
        [
            _row(0, [
                _table('bm-agents', 0, 6, 'Bioextraction agents',
                       'BioextractionAgent'),
                _table('bm-products', 1, 6, 'Biomineral products',
                       'BiomineralProduct'),
            ]),
            _row(1, [
                _table('bm-systems', 0, 6, 'Biomine systems',
                       'BiomineSystemDefinition'),
                _sapi('bm-yield', 1, 6,
                      'Yield — iron-ferrite-biomine (per agent, '
                      'refined product)',
                      '/api/biomining/systems/iron-ferrite-biomine/yield'),
            ]),
        ]),
    _page(
        'microalgae-home', 'microalgae',
        'Microalgae photobioreactors: strains, reactors, integrated '
        'loops, and the demo chlorella reactor sustainability + '
        'decarbonization verdicts.',
        'AlgaeReactorDefinition',
        [
            _row(0, [
                _table('ma-strains', 0, 6, 'Algae strains',
                       'AlgaeStrain'),
                _table('ma-reactors', 1, 6, 'Reactors',
                       'AlgaeReactorDefinition'),
            ]),
            _row(1, [
                _sapi('ma-sustainability', 0, 6,
                      'Sustainability — chlorella-hydro-reactor',
                      '/api/microalgae/reactors/chlorella-hydro-reactor/'
                      'sustainability'),
                _sapi('ma-decarb', 1, 6,
                      'Decarbonization — chlorella-hydro-reactor',
                      '/api/microalgae/reactors/chlorella-hydro-reactor/'
                      'decarbonization'),
            ]),
        ]),
    _page(
        'waxsupply-home', 'wax-supply',
        'Bio wax sources: every registered source with hydroponic '
        'compatibility and the for-use suitability report.',
        'WaxSourceDefinition',
        [
            _row(0, [
                _table('wax-sources', 0, 7, 'Wax sources',
                       'WaxSourceDefinition'),
                _sapi('wax-for-use', 1, 5,
                      'Suitability by use (ranked; recommended)',
                      '/api/wax/for-use'),
            ]),
        ]),
    _page(
        'supplychain-home', 'supply-chain',
        'Supply chains: nodes, flows, and the demo household bio-chain '
        'inventory, carbon ledger, and dependency report.',
        'SupplyChainDefinition',
        [
            _row(0, [
                _table('sc-nodes', 0, 6, 'Supply nodes', 'SupplyNode'),
                _table('sc-flows', 1, 6, 'Supply flows', 'SupplyFlow'),
            ]),
            _row(1, [
                # inventory: the per-resource rate maps are dict-of-
                # dicts ({resource: {ratePerYear, unit}}) — the JSON-
                # expander shape — so they are hidden; the counts and
                # the per-module roll-up render. Flattening those maps
                # into record rows is an API follow-up (chain_analysis).
                _sapi('sc-inventory', 0, 4,
                      'Inventory — household-bio-chain (counts, '
                      'nodes per module)',
                      '/api/supplychain/chains/household-bio-chain/'
                      'inventory', hide='materials,foods,carbon,nutrients'),
                _sapi('sc-carbon', 1, 4,
                      'Carbon — household-bio-chain (contributions, '
                      'net sink verdict)',
                      '/api/supplychain/chains/household-bio-chain/carbon'),
                _sapi('sc-deps', 2, 4,
                      'Dependencies — household-bio-chain',
                      '/api/supplychain/chains/household-bio-chain/'
                      'dependencies'),
            ]),
        ]),
    _page(
        'morphology-home', 'plant-morphology',
        'Plant morphology: organ models, root systems, and the demo '
        'sweet-basil geometry + pot-confinement reports.',
        'OrganModel',
        [
            _row(0, [
                _table('morph-organs', 0, 6, 'Organ models',
                       'OrganModel'),
                _table('morph-roots', 1, 6, 'Root systems',
                       'RootSystemModel'),
            ]),
            _row(1, [
                _sapi('morph-geometry', 0, 6,
                      'Geometry — sweet-basil (per organ, canopy '
                      'envelope)',
                      '/api/morphology/plants/sweet-basil/geometry'),
                _sapi('morph-confinement', 1, 6,
                      'Confinement — sweet-basil in demo-herb-pot',
                      '/api/morphology/plants/sweet-basil/confinement'
                      '?pot=demo-herb-pot'),
            ]),
        ]),
    _page(
        'zones-home', 'zones',
        'AR zone capture: sites, zones, placed points, and the demo '
        'zones\' live estimate + 0.25 m cube packing reports.',
        'ZoneDefinition',
        [
            _row(0, [{
                'id': 'zones-board-item', 'index': 0,
                'type': 'component', 'rowSegmentsUsed': 12,
                'gridColumnStart': None,
                'title': 'Rooms / zones board',
                'visible': True, 'collapsed': False, 'cssClass': '',
                'componentProps': {'componentName': 'zones-board',
                                   'inputs': {}},
                'item': None, 'nestedRows': [],
            }]),
            _row(1, [
                _table('zones-zones', 0, 7, 'Zones', 'ZoneDefinition',
                       'name,site_name,room_label,zone_role,'
                       'simulation_ref,capture_mode,status'),
                _table('zones-sites', 1, 5, 'Sites', 'SiteDefinition'),
            ]),
            _row(2, [
                _table('zones-points', 0, 6, 'Placed points',
                       'ZonePoint',
                       'zone_name,index,kind,x,y,z,confidence', 60),
                _sapi('zones-site-summary', 1, 6,
                      'House summary — demo-house (0.25 m cubes; '
                      'rooms + totals)',
                      '/api/sites/demo-house/summary?cube_size_m=0.25'),
            ]),
            _row(3, [
                _sapi('zones-room-summary', 0, 6,
                      'Room summary — demo-room-zone (room volume vs '
                      'selected volumes, per selection)',
                      '/api/zones/demo-room-zone/room-summary'
                      '?cube_size_m=0.25', pick='selections'),
                _sapi('zones-air-estimate', 1, 6,
                      'Estimate — demo-air-shape (direct-3D hull)',
                      '/api/zones/demo-air-shape/estimate'),
            ]),
        ]),
    _page(
        'authority-home', 'authority',
        'Group/instance authority: who holds primary/shared authority, '
        'which group↔instance bindings are active on both sides, and '
        'every term-availability signal with its admission verdict.',
        'GroupAuthorityGrant',
        [
            _row(0, [
                _table('auth-group-grants', 0, 6, 'Group authority',
                       'GroupAuthorityGrant',
                       'name,group_name,username,role,status'),
                _table('auth-instance-grants', 1, 6,
                       'Instance authority', 'InstanceAuthorityGrant',
                       'name,instance_name,username,role,status'),
            ]),
            _row(1, [
                _table('auth-bindings', 0, 6, 'Bindings',
                       'GroupInstanceBinding',
                       'name,group_name,instance_name,counterparty,'
                       'status'),
                _table('auth-signals', 1, 6,
                       'Term-availability signals',
                       'TermAvailabilitySignal',
                       'term_name,context_name,group_name,'
                       'instance_name,status'),
            ]),
        ]),
]


# reg-1: the module registrar's page — every module's state, what is
# missing, the unified health summary. Configured tables/panels only.
SEED_MODULE_PAGE_DISPLAYS += [
    _page('module-health', 'module-health',
          'Module health — the registrar: declared → loading → verified (online/degraded) / failed / invalid / put-away',
          'ModuleRegistration', [
              _row(0, [_sapi('module-health-summary', 0, 12, 'Health summary', '/api/modules/health', pick='ok,counts,unhealthy')], min_height=160),
              _row(1, [_table('module-health-rows', 0, 12, 'Modules on this instance', 'ModuleRegistration',
                              columns='module_name,state,source,app_kind,phase,error,selftest_status,verified_at')]),
          ]),
]


# fs-2 (FILE_STORE_PLAN §5): the file store browsed THROUGH Polari, as the signed-in person. The store's own
# browser UI is closed (no login); these panels read /object-storage/browse, which exchanges the caller's realm
# token for temporary store keys — the store applies the caller's roles, anonymous gets 401. Configured panels only.
SEED_MODULE_PAGE_DISPLAYS += [
    _page('file-store', 'file-store',
          'File store — your buckets and objects, as the store sees you (realm roles → store policy); links expire',
          'ObjectStorageAPI', [
              _row(0, [_sapi('file-store-who', 0, 12, 'Who you are to the store', '/object-storage/browse', pick='who,bucket_count,note')], min_height=140),
              _row(1, [_sapi('file-store-buckets', 0, 4, 'Buckets', '/object-storage/browse', pick='buckets'),
                       _sapi('file-store-objects', 4, 8, 'Objects (every bucket, capped; each link is a time-limited signed URL)',
                             '/object-storage/browse?objects=1&limit=200', pick='objects,truncated_buckets,denied_buckets')]),
          ]),
]
