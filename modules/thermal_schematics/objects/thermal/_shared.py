"""@module thermal_schematics.objects.thermal._shared - the words and constants the thermal_schematics rows share (arc tsc)."""
import json

PROV = 'tsc-1'
#: what an element does in the network
ROLES = ('conductance', 'stream', 'source', 'heater')
#: why a temperature range is required
PURPOSES = ('operate', 'charge', 'discharge', 'store', 'hold-fit', 'process')
#: where a window's band comes from (derived bases are computed on each run, never typed)
WINDOW_BASES = ('datasheet', 'limit', 'standard', 'material', 'cte-clearance', 'knob')
BOUNDARIES = ('', 'ambient', 'fixed')
#: a window's grade on one case (as mech_faults: unknown is never a pass)
STATUSES = ('occurs', 'near', 'clear', 'unknown')
STATUS_RANK = {'occurs': 0, 'near': 1, 'unknown': 2, 'clear': 3}
#: labelled knobs (not from a source): a CTE fit whose remaining clearance is below this fraction of the clearance is
#: graded near; the default near margin of a band window in K is on the row (near_margin_K)
KNOBS = {'cte_near_fraction': 0.2}


def loads(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def _kind(key, display, role, law, params, symbol, basis=''):
    return dict(name='thermal-el:' + key, display_name=display, role=role, law=law,
                params_doc_json=json.dumps(params, sort_keys=True), symbol_key=symbol, basis_note=basis,
                is_prior=True, provenance_id=PROV, notes='arc tsc (Dustin 2026-12-12)')


SEED_THERMAL_ELEMENT_KINDS = [
    _kind('conduction', 'Conduction through a layer', 'conductance', 'G = k A / t',
          {'area_m2': 'cross-section the heat crosses', 'thickness_m': 'path length',
           'k_W_mK': 'conductivity; blank = thermalConductivity of material', 'material': 'core material of the layer'},
          'resistor', 'Fourier\'s law, one-dimensional'),
    _kind('contact', 'Contact between two parts', 'conductance', 'G = h_c A, or 1 / R',
          {'h_W_m2K': 'contact conductance', 'contact_ref': 'or a cited joint: bare-metal | silicone-grease | '
           'thermal-pad', 'area_m2': 'contact area', 'R_K_W': 'or the contact resistance'},
          'contact'),
    _kind('resistance', 'Stated thermal resistance', 'conductance', 'G = 1 / R',
          {'R_K_W': 'a datasheet Rth (a heat sink, a part case-to-sink)'}, 'resistor'),
    _kind('convection', 'Convection from a surface to a fluid node', 'conductance',
          'G = h A; h stated, or from a correlation (natural: vertical / horizontal-up / horizontal-down plate; '
          'forced: flat plate at a velocity) at the film temperature',
          {'area_m2': 'wetted area', 'h_W_m2K': 'stated h (wins)', 'correlation': 'natural-vertical | '
           'natural-horizontal-up | natural-horizontal-down | forced-plate', 'length_m': 'characteristic length: '
           'vertical = plate height; horizontal-up = area / perimeter; horizontal-down = half the shorter side; '
           'forced-plate = length along the flow',
           'velocity_m_s': 'forced-plate air speed'}, 'convection'),
    _kind('radiation', 'Radiation between two surfaces', 'conductance',
          'G = eps F sigma A (Ta^2 + Tb^2)(Ta + Tb), temperatures in K (exact, not linearised)',
          {'area_m2': 'radiating area', 'emissivity': 'surface emissivity (grey body)',
           'emissivity_ref': 'or a cited surface (objects/thermal/_data.py EMISSIVITY)',
           'view_factor': 'fraction of the view that is the other node (1 = a small body in a large room)'},
          'radiation', 'Stefan-Boltzmann law'),
    _kind('airflow', 'Air (or fluid) stream moved by a fan or pump', 'stream',
          'G = rho c_p Vdot from node_a (upstream) into node_b; the heat it carries is reported in W and BTU/h',
          {'flow_m3_h': 'volume flow', 'flow_cfm': 'or in ft3/min', 'fluid': 'air (default) | water'}, 'fan'),
    _kind('heat-source', 'Heat put into a node', 'source', 'P into node_a',
          {'P_W': 'power dissipated (losses, friction, a part\'s power)'}, 'source'),
    _kind('heater', 'Heater on a thermostat', 'heater',
          'up to P_max into node_a; holds sense_node at set_C when P_max suffices (steady); switches with hysteresis '
          'band_K (transient)',
          {'P_max_W': 'heater power', 'set_C': 'thermostat set point', 'band_K': 'hysteresis (transient)'}, 'heater'),
]
