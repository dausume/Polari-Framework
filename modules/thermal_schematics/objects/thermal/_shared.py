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
KNOBS = {'cte_near_fraction': 0.2,
         # fin field check (arc tsc-fin): labelled knobs, not from a source - a fin material above this relative
         # permeability is called magnetic; below this resistivity it is called electrically conductive (eddy
         # currents in an AC field, not modelled)
         'fin_magnetic_mu_r': 1.05, 'fin_conductive_ohm_m': 1e-3}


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
    _kind('finned-surface', 'Finned surface (a part wrapped with fins) to a fluid node', 'conductance',
          'G = h A_base (f_exposed + eta a_fin): the fin array\'s exposed base fraction plus its fin area per base '
          'area at fin efficiency eta (materialsScience.engines.fin_array; eta depends on h, so it is re-evaluated '
          'each iterate); h stated, or from a correlation as the convection kind',
          {'fin_wrap': 'ThermalFinWrap name (fin array + base surface)', 'h_W_m2K': 'stated h on every fin face (wins)',
           'correlation': 'as convection, or natural-fin-channel-vertical', 'length_m': 'as convection (along the fins for forced flow)',
           'velocity_m_s': 'forced air speed', 'tip': 'corrected (default) | legacy-area'},
          'fins', 'one-dimensional fin equation (arc tsc-fin). correlation natural-fin-channel-vertical counts the '
          'channel between vertical fins (Bar-Cohen & Rohsenow, via Kirincic et al. 2025, CC BY); a plain plate '
          'correlation on every fin face ignores it: an UPPER bound, said on the run'),
    _kind('heat-source', 'Heat put into a node', 'source', 'P into node_a',
          {'P_W': 'power dissipated (losses, friction, a part\'s power)'}, 'source'),
    _kind('heater', 'Heater on a thermostat', 'heater',
          'up to P_max into node_a; holds sense_node at set_C when P_max suffices (steady); switches with hysteresis '
          'band_K (transient)',
          {'P_max_W': 'heater power', 'set_C': 'thermostat set point', 'band_K': 'hysteresis (transient)'}, 'heater'),
]


def _shape(key, display, law, dims, bases, basis):
    return dict(name='thermal-fin-shape:' + key, display_name=display, shape_key=key, law=law,
                dims_doc_json=json.dumps(dims, sort_keys=True), base_kinds=bases, basis_note=basis, is_prior=True,
                provenance_id='tsc-fin', notes='arc tsc-fin (Dustin 2026-12-27: general fin wrapping, Thermal Bench)')


_D = 'derived from the one-dimensional fin equation d2theta/dx2 = m^2 theta, m = sqrt(hP / kA_c) (mathematics)'
SEED_THERMAL_FIN_SHAPES = [
    _shape('straight', 'Straight plate fins on a flat base', 'eta = tanh(m Lc) / (m Lc), m = sqrt(2h / kt), '
           'Lc = H + t/2', {'fin_height_m': 'H', 'fin_thickness_m': 't', 'pitch_m': 'centre to centre'}, 'flat', _D),
    _shape('pin', 'Pin fins on a flat base (square pitch)', 'eta = tanh(m Lc) / (m Lc), m = sqrt(4h / kD), '
           'Lc = H + D/4', {'fin_height_m': 'H', 'pin_diameter_m': 'D', 'pitch_m': 'square pitch'}, 'flat', _D),
    _shape('annular', 'Annular (ring) fins round a cylinder', 'exact Bessel-function efficiency at the corrected tip '
           'radius r1 + H + t/2', {'fin_height_m': 'H (radial)', 'fin_thickness_m': 't', 'pitch_m': 'axial pitch'},
           'cylinder', _D + ' in radial coordinates'),
    _shape('longitudinal', 'Longitudinal fins along a cylinder (an extruded housing)', 'as straight fins, pitch '
           'measured round the base circumference', {'fin_height_m': 'H (radial)', 'fin_thickness_m': 't',
                                                     'pitch_m': 'round the base'}, 'cylinder', _D),
]
