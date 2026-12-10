"""cpc-4 (Dustin 2026-12-08: convert the bespoke pages to configured Polari pages): the pot-flow study's work as seeded
analyses, run through the generic /executeSolutionStepped door by the configured /display/pot-flow page. Each wraps the same
functions the /api/aquaponics/pot-flow door calls (kept until this replacement is proven live). Every analysis returns a dict
with `ok`; a refusal is `{ok: False, error}` with the model's own words - never a silent fallback.

Rows come back flat (one dict per table row) so a configured class-rows-table shows them without a page component.
"""
# a pure read: runs without the single-writer lease (Dustin 2026-12-10, polariNoCode.analysis_calls)
from polariNoCode.analysis_calls import read_only
import json
from pathlib import Path

from aquaponics.custom.pot_flow_geometry import geometry, hydraulic_family, named, rows
from aquaponics.custom.tower_flow import compare

# The pot-flow study's own starting inputs (pot-flow-study.component, "illustrative retention parameters"): not measured
# media properties. The page says so beside the result.
PULSE_ILLUSTRATIVE = {'medium': 'coir-perlite-mix', 'initial_vol': 0.30, 'residual_vol': 0.06, 'alpha_per_mm': 0.012,
                      'n': 1.65, 'hours': 12}
PULSE_AQUEDUCT_BOUNDARY = {'dose_ml': 120, 'delivery_hours': 1, 'outlet_path_mm': 40}


def _refuse(exc):
    return {'ok': False, 'error': str(exc)}


def _json(value, default):
    if value in (None, ''):
        return default
    if isinstance(value, str):
        return json.loads(value)
    return value


def _scenario(manager, scenario):
    row = named(manager, 'PotFlowScenario', scenario)
    return (json.loads(row.scenario_json), json.loads(row.candidates_json), row.objective or 'worst_nutrient')


def _candidate_row(rank, ranked):
    c, r = ranked['candidate'], ranked['result']
    return {'rank': rank, 'variant': c.get('variant', ''), 'knobs': json.dumps(c.get('knobs') or {}, sort_keys=True),
            'plants': ' -> '.join(c.get('plants') or []), 'worst_water': r.get('worst_water'),
            'worst_nutrient': r.get('worst_nutrient'), 'catch_l': r.get('catch_l'),
            'water_residual_l': r.get('water_residual_l')}


@read_only
def pot_flow_compare(manager, scenario='', rank='', objective='', **_):
    """Rank a saved PotFlowScenario's candidates (tower_flow.compare). `ranked` = one row per candidate, best first;
    `tiers` = the per-tier result of candidate `rank` (1 = best; default 1)."""
    try:
        if not scenario:
            raise ValueError('Pick a scenario.')
        spec, candidates, default_objective = _scenario(manager, scenario)
        ranked = compare(manager, spec, candidates, objective or default_objective)
        rows_out = [_candidate_row(i + 1, r) for i, r in enumerate(ranked)]
        pick = int(rank or 1)
        if not 1 <= pick <= len(ranked):
            raise ValueError('No candidate ranked %s.' % rank)
        tiers = [{'tier': i + 1, 'plant': t.get('plant', ''), 'water_served': t.get('water_served'),
                  'overflow_l': t.get('overflow_l'),
                  'nutrient_served': ', '.join('%s %.0f%%' % (k, 100 * v) for k, v in sorted((t.get('nutrient_served') or {}).items()))}
                 for i, t in enumerate(ranked[pick - 1]['result'].get('tiers') or [])]
        return {'ok': True, 'scenario': scenario, 'objective': objective or default_objective, 'ranked': rows_out,
                'candidate': rows_out[pick - 1], 'tiers': tiers}
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _refuse(exc)


@read_only
def pot_flow_soil_pulse(manager, variant='', spec=None, **_):
    """Soil wetting after one dose (soil_pulse.simulate) for a bottom-feed or through-soil variant. `spec` overrides the
    study's illustrative starting inputs; a bottom-feed channel's own soil values come from its geometry, as at the door."""
    try:
        from aquaponics.custom.soil_pulse import simulate
        if not variant:
            raise ValueError('Pick a variant.')
        v = named(manager, 'PotFlowVariant', variant)
        family = hydraulic_family(v.root_feed)
        base = dict(PULSE_ILLUSTRATIVE, **({'primed': True} if family == 'bottom-feed' else PULSE_AQUEDUCT_BOUNDARY))
        full = dict(base, **_json(spec, {}))
        g = geometry(manager, v, full.get('knobs'))
        if 'channel' in g:
            defaults = {k: g['channel'][k] for k in ('initial_vol', 'medium', 'residual_vol', 'alpha_per_mm', 'n')}
            full = {'primed': True, **defaults, **full}     # as the door: the inputs sent override the channel's
        medium = named(manager, 'SoilDefinition', full['medium'])
        out = simulate(g, medium, full)
        return dict(out, ok=True, variant=variant, inputs_basis='illustrative retention parameters (not measured)')
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _refuse(exc)


def _hardware(manager, variant, knobs):
    from moduleService.module_loading import feature_available
    if not feature_available('mech'):
        raise ValueError('Enable the mech module to generate an assembly.')
    from aquaponics.custom.pot_components import build
    return build(manager, named(manager, 'PotFlowVariant', variant), _json(knobs, None))


@read_only
def pot_flow_cad(manager, variant='', knobs=None, **_):
    """The variant (with a candidate's knobs) as a FreeCAD macro file `{filename, content_type, text}`."""
    try:
        _, a = _hardware(manager, variant, knobs)
        from mech.custom.assembly_cad import freecad_macro
        text = freecad_macro(a, (Path(__file__).parent / 'pot_flow_cad.py').read_text())
        return {'ok': True, 'filename': a.design['id'] + '.FCMacro', 'content_type': 'text/plain', 'text': text}
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _refuse(exc)


@read_only
def pot_flow_assembly(manager, variant='', knobs=None, **_):
    """The variant's compiled assembly (geometry + mechanical rows) as a JSON file."""
    try:
        g, a = _hardware(manager, variant, knobs)
        body = dict(geometry=g, **a.compile(manager))
        return {'ok': True, 'filename': a.design['id'] + '.json', 'content_type': 'application/json',
                'text': json.dumps(body, indent=1, default=str)}
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _refuse(exc)


def pot_flow_to_bench(manager, variant='', knobs=None, key='', **_):
    """Save the variant as an Assembly Bench design named `key` (then open it on /display/mech-bench)."""
    try:
        if not key:
            raise ValueError('Name the bench design.')
        _, a = _hardware(manager, variant, knobs)
        out = a.save_copy(manager, key)
        return dict(out if isinstance(out, dict) else {}, ok=True, design=key)
    except Exception as exc:      # RevisionConflict lives in mech; any refusal is reported, never swallowed
        return _refuse(exc)


@read_only
def variants_with_family(manager, **_):
    """PotFlowVariant rows with their hydraulic model (which wetting study applies)."""
    return {'ok': True, 'variants': [
        {'name': v.name, 'title': v.display_name, 'pot': v.pot_name, 'root_feed': v.root_feed,
         'hydraulic_model': hydraulic_family(v.root_feed)} for v in rows(manager, 'PotFlowVariant')]}
