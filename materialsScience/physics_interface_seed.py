"""
@module materialsScience.physics_interface_seed

mpe-0 (MULTIPHYSICS_ENGINE_PLAN.md §2.2–2.4, §3): the physics catalog and the first cells of the coverage grid.

  SEED_PHYSICS_INTERFACES — one PhysicsInterface per physics in the plan's §3 table, each declaring every dimension
                            (meaningful or not, its assumption, the slice that plans it or the gap that names it).
  CELL_TAGS               — multiphysics tags for EngineModelTemplate rows that already exist (applied by
                            engine_model_seed, additively; untagged templates are untouched).
  SEED_IMPLEMENTATION_CELLS — new EngineModelTemplate rows for engines that exist but have no ENGINE_REGISTRY key yet.
                            They are CATALOG-ONLY: `implementation_ref` names the existing function, nothing wraps it
                            yet, and model_execution refuses them honestly until mpe-1 adds the adapter. The engines
                            themselves are not touched.
  SEED_COVERAGE_ANALYSES / SEED_COVERAGE_SOLUTIONS — the coverage grid as an AnalysisDefinition + runnable solution.

Nothing here computes.
"""

import importlib.util
import json

PROV = 'mpe-0'
PLAN = 'MULTIPHYSICS_ENGINE_PLAN.md'

# Default assumption text per dimension (§2.3); a physics overrides where its own wording is clearer.
_ASSUME = {
    'analytic': 'closed form for an idealised shape',
    'lumped': 'each part is one node (one resistance, reluctance, capacitance); fringing and leakage stated as factors',
    '1d': 'variation along one axis only; cross-section uniform',
    '2d-planar': 'infinitely long in depth, nothing varies along it; results per metre of depth',
    '2d-axisymmetric': 'everything is a solid of revolution about one axis',
    '2d-plate': 'thin sheet, uniform through its thickness',
    '3d': 'none beyond the physics itself',
}


def _d(meaningful=True, assumption=None, planned='', gap='', dim=None):
    if not meaningful:
        return {'meaningful': False, 'assumption': '', 'planned': '', 'gap': ''}
    return {'meaningful': True, 'assumption': assumption or _ASSUME[dim], 'planned': planned, 'gap': gap}


def _dims(**spec):
    """spec: dimension (underscored) -> dict(meaningful/assumption/planned/gap). Undeclared = not meaningful."""
    out = {}
    for dim in ('analytic', 'lumped', '1d', '2d-planar', '2d-axisymmetric', '2d-plate', '3d'):
        entry = spec.get(dim.replace('-', '_'))
        out[dim] = _d(dim=dim, **entry) if entry is not None else _d(False)
    return json.dumps(out)


def _iface(name, display, field, equation, props, bcs, sources, outputs, provides, consumes, dims, lumped='',
           validity=(), notes=''):
    return {
        'name': name, 'display_name': display, 'description': '%s — %s' % (display, equation),
        'primary_field_json': json.dumps(field), 'equation_text': equation,
        'material_properties_json': json.dumps(props), 'boundary_condition_kinds_json': json.dumps(bcs),
        'source_kinds_json': json.dumps(sources), 'outputs_json': json.dumps(outputs),
        'provides_json': json.dumps(provides), 'consumes_json': json.dumps(consumes), 'dimensions_json': dims,
        'lumped_equivalent': lumped, 'validity_json': json.dumps(list(validity)), 'notes': notes, 'enabled': True,
        'provenance_id': PROV,
    }


def _p(key, unit, why):
    return {'key': key, 'unit': unit, 'why': why}


def _o(key, unit, description):
    return {'key': key, 'unit': unit, 'description': description}


SEED_PHYSICS_INTERFACES = [
    _iface('magnetostatics', 'Magnetostatics',
           {'symbol': 'A', 'name': 'magnetic vector potential', 'unit': 'Wb/m', 'kind': 'vector'},
           'curl(nu curl A) = J, B = curl A (2-D planar: scalar A_z; axisymmetric: A_phi)',
           [_p('mu_r', '1', 'linear permeability'), _p('bh_curve', 'T vs A/m', 'nonlinear iron'),
            _p('Br_T', 'T', 'permanent magnets')],
           ['magnetic-insulation', 'fixed-potential', 'symmetry', 'periodic'],
           ['coil-current-density', 'permanent-magnetisation'],
           [_o('B_T', 'T', 'flux density'), _o('H_A_m', 'A/m', 'field strength'),
            _o('inductance_H', 'H', 'flux linkage / current'), _o('force_N', 'N', 'Maxwell stress or virtual work'),
            _o('energy_J', 'J', 'stored magnetic energy')],
           ['magnetic_force_N', 'inductance_H', 'B_T'], ['current_density_A_m2', 'temperature_K'],
           _dims(analytic={'assumption': 'dipole / straight wire / long solenoid in air'},
                 lumped={'assumption': 'reluctance network: R = l/(mu A) per element (Hopkinson analogy)'},
                 **{'2d_planar': {}, '2d_axisymmetric': {}, '3d': {'planned': 'mpe-5'}}),
           lumped='magnetic circuit (MagneticCircuitDefinition)',
           validity=[{'quantity': 'peak_B_over_Bsat', 'max': 0.8, 'applies_to_linearity': 'linear',
                      'why': 'linear magnetics ignores saturation'}]),
    _iface('magnetoquasistatics', 'Eddy currents (magnetoquasistatics)',
           {'symbol': 'A', 'name': 'magnetic vector potential', 'unit': 'Wb/m', 'kind': 'vector'},
           'sigma dA/dt + curl(nu curl A) = J_source',
           [_p('mu_r', '1', 'permeability'), _p('sigma_S_m', 'S/m', 'conductivity carries the eddy currents')],
           ['magnetic-insulation', 'symmetry'], ['coil-current-waveform'],
           [_o('J_eddy_A_m2', 'A/m^2', 'eddy current density'), _o('loss_W', 'W', 'eddy loss'),
            _o('skin_depth_m', 'm', 'penetration depth')],
           ['joule_heat_W_m3', 'loss_W'], ['current_waveform_A', 'temperature_K'],
           _dims(analytic={'assumption': 'thin sheet t << skin depth: P = pi^2 t^2 f^2 B^2 / (6 rho)',
                           'planned': 'mpe-13'},
                 lumped={'gap': 'no lumped eddy model yet'},
                 **{'1d': {'planned': 'mpe-7'}, '2d_planar': {'planned': 'mpe-7'},
                    '2d_axisymmetric': {'planned': 'mpe-7'}, '3d': {'planned': 'mpe-7'}}),
           lumped='a loss resistance in parallel with the winding inductance',
           validity=[{'quantity': 'thickness_over_skin_depth', 'max': 1.0, 'applies_to_dimension': 'analytic',
                      'why': 'the thin-sheet formula assumes the field fully penetrates'}]),
    _iface('electric-current', 'Electric current (DC conduction)',
           {'symbol': 'V', 'name': 'electric potential', 'unit': 'V', 'kind': 'scalar'},
           'div(sigma grad V) = 0, J = -sigma grad V',
           [_p('sigma_S_m', 'S/m', 'conductivity'), _p('rho_ohm_m', 'ohm m', 'resistivity (1/sigma)')],
           ['fixed-potential', 'insulated', 'current-in'], ['current-injection'],
           [_o('J_A_m2', 'A/m^2', 'current density'), _o('resistance_ohm', 'ohm', 'V / I'),
            _o('joule_heat_W_m3', 'W/m^3', 'J^2 / sigma')],
           ['joule_heat_W_m3', 'resistance_ohm', 'current_density_A_m2'], ['temperature_K'],
           _dims(analytic={'assumption': 'bar R = rho L / A; washer R = rho ln(b/a) / (2 pi t)'},
                 **{'2d_planar': {'assumption': 'uniform through the depth'},
                    '2d_axisymmetric': {'assumption': 'a solid of revolution, currents in the (r, z) plane'},
                    '2d_plate': {'gap': 'no sheet-conduction cell yet'}, '3d': {'planned': 'mpe-5'}}),
           lumped='the circuit physics (PhysicsInterface circuit)'),
    _iface('heat-conduction', 'Heat conduction (steady)',
           {'symbol': 'T', 'name': 'temperature', 'unit': 'K', 'kind': 'scalar'},
           '-div(k grad T) = q',
           [_p('k_W_mK', 'W/(m K)', 'thermal conductivity'), _p('h_W_m2K', 'W/(m^2 K)', 'surface film coefficient')],
           ['fixed-temperature', 'heat-flux', 'convection', 'insulated'], ['volumetric-heat', 'surface-heat'],
           [_o('T_K', 'K', 'temperature'), _o('heat_flux_W_m2', 'W/m^2', 'conducted flux'),
            _o('thermal_resistance_K_W', 'K/W', 'rise per watt')],
           ['temperature_K', 'thermal_resistance_K_W'], ['joule_heat_W_m3', 'loss_W'],
           _dims(analytic={'assumption': 'slab dT = q L / k; cylinder wall R = ln(r2/r1) / (2 pi k L)'},
                 lumped={'assumption': 'thermal resistance network (steady Rth)'},
                 **{'1d': {'assumption': 'layers in series along one coordinate (slab, cylinder or sphere)'},
                    '2d_planar': {},
                    '2d_axisymmetric': {'assumption': 'a solid of revolution, heat flow in the (r, z) plane'},
                    '2d_plate': {}, '3d': {'planned': 'mpe-5'}}),
           lumped='thermal resistance (thermal_rc steady Rth)'),
    _iface('heat-transient', 'Heat conduction (transient)',
           {'symbol': 'T', 'name': 'temperature', 'unit': 'K', 'kind': 'scalar'},
           'rho c dT/dt - div(k grad T) = q(t)',
           [_p('k_W_mK', 'W/(m K)', 'conductivity'), _p('rho_kg_m3', 'kg/m^3', 'density'),
            _p('cp_J_kgK', 'J/(kg K)', 'specific heat')],
           ['fixed-temperature', 'heat-flux', 'convection', 'insulated'], ['volumetric-heat(t)'],
           [_o('T_K', 'K', 'temperature over time'), _o('time_to_steady_s', 's', 'settling time')],
           ['temperature_K'], ['joule_heat_W_m3', 'loss_W'],
           _dims(analytic={'assumption': 'lumped cooling exp(-t/tau) (Bi < 0.1); semi-infinite erfc'},
                 lumped={'assumption': 'Foster / Cauer RC network'},
                 **{'1d': {'planned': 'mpe-3'}, '2d_planar': {'planned': 'mpe-3'},
                    '2d_axisymmetric': {'planned': 'mpe-3'}, '2d_plate': {}, '3d': {'planned': 'mpe-5'}}),
           lumped='Foster / Cauer network (thermal_rc, thermal_cauer)'),
    _iface('linear-elasticity', 'Linear elasticity',
           {'symbol': 'u', 'name': 'displacement', 'unit': 'm', 'kind': 'vector'},
           '-div(sigma(u)) = f, sigma = C : eps(u), small strain',
           [_p('E_Pa', 'Pa', "Young's modulus"), _p('nu', '1', "Poisson's ratio"),
            _p('yield_Pa', 'Pa', 'for the stress verdict')],
           ['fixed', 'roller', 'traction', 'pressure'], ['body-force', 'point-load'],
           [_o('u_m', 'm', 'displacement'), _o('sigma_vm_Pa', 'Pa', 'von Mises stress'),
            _o('sigma_max_principal_Pa', 'Pa', 'max principal stress')],
           ['displacement_m', 'stress_Pa'], ['body_force_N_m3', 'magnetic_force_N', 'temperature_K'],
           _dims(analytic={'assumption': 'beam / plate / thick-cylinder closed forms'},
                 **{'2d_planar': {'assumption': 'plane stress or plane strain'},
                    '2d_axisymmetric': {'assumption': 'a solid of revolution under axisymmetric loads'},
                    '2d_plate': {'gap': 'G5 (plate bending element missing)'}, '3d': {'planned': 'mpe-5'}}),
           validity=[{'quantity': 'max_strain', 'max': 0.01, 'applies_to_linearity': 'linear',
                      'why': 'small-strain assumption'}]),
    _iface('thermal-expansion', 'Thermal expansion -> stress',
           {'symbol': 'u', 'name': 'displacement', 'unit': 'm', 'kind': 'vector'},
           'sigma = C : (eps(u) - alpha dT I)',
           [_p('alpha_1_K', '1/K', 'expansion coefficient'), _p('E_Pa', 'Pa', 'modulus'), _p('nu', '1', 'Poisson')],
           ['fixed', 'free'], ['temperature-field'],
           [_o('sigma_vm_Pa', 'Pa', 'thermal stress'), _o('u_m', 'm', 'thermal displacement')],
           ['stress_Pa'], ['temperature_K'],
           _dims(analytic={'assumption': 'free bar sigma = 0; clamped bar sigma = -E alpha dT'},
                 **{'2d_planar': {'planned': 'mpe-6'}, '2d_axisymmetric': {'planned': 'mpe-6'},
                    '2d_plate': {'gap': 'needs plate bending (G5)'}, '3d': {'planned': 'mpe-7'}})),
    _iface('porous-flow', 'Porous (Darcy) flow',
           {'symbol': 'h', 'name': 'hydraulic head', 'unit': 'm', 'kind': 'scalar'},
           'div(K grad h) = source (the conduction operator with K for k)',
           [_p('K_m_s', 'm/s', 'hydraulic conductivity')],
           ['fixed-head', 'no-flow', 'seepage'], ['recharge'],
           [_o('h_m', 'm', 'head'), _o('Q_m3_s', 'm^3/s', 'flow')],
           ['flow_m3_s'], [],
           _dims(analytic={'assumption': '1-D column Q = K A dh / L'},
                 **{'2d_planar': {}, '2d_axisymmetric': {'gap': 'no axisymmetric darcy cell'},
                    '3d': {'gap': 'no 3-D darcy cell'}}),
           notes='Same operator as heat-conduction (darcy_engine docstring); shares an implementation by analogy.'),
    _iface('homogenisation', 'Homogenisation (effective properties)',
           {'symbol': 'k_eff', 'name': 'effective property tensor', 'unit': 'as the property', 'kind': 'scalar'},
           'solve the cell problem on a representative volume; average flux over average gradient',
           [_p('phase_properties', 'as the property', 'each phase value'), _p('volume_fraction', '1', 'mix')],
           ['periodic'], [],
           [_o('effective_value', 'as the property', 'k_eff, mu_eff, sigma_eff')],
           ['material_property'], [],
           _dims(analytic={'assumption': 'Voigt / Reuss / Hashin-Shtrikman bounds; layers exact'},
                 **{'2d_planar': {}, '3d': {'planned': 'mpe-13 (sfepy on the msci worker: installed, no route yet)'}}),
           notes='Feeds material properties (hand-off H5) to every field physics; lamination stacks use it (W3).'),
    _iface('electro-thermal', 'Electro-thermal (self-heating)',
           {'symbol': 'V,T', 'name': 'potential and temperature', 'unit': 'V, K', 'kind': 'scalar'},
           'div(sigma(T) grad V) = 0 with q = J^2 / sigma feeding -div(k grad T) = q',
           [_p('sigma_S_m', 'S/m', 'conductivity'), _p('alpha_R_1_K', '1/K', 'resistivity temperature coefficient'),
            _p('k_W_mK', 'W/(m K)', 'conductivity')],
           ['fixed-potential', 'convection'], ['current-injection'],
           [_o('T_K', 'K', 'settled temperature'), _o('resistance_ohm', 'ohm', 'hot resistance')],
           ['temperature_K'], [],
           _dims(lumped={'assumption': 'circuit heats the board, board temperature changes the circuit'},
                 **{'2d_planar': {'planned': 'mpe-6'}, '2d_axisymmetric': {'planned': 'mpe-6'},
                    '2d_plate': {'gap': 'needs sheet conduction'}, '3d': {'planned': 'mpe-7'}})),
    _iface('electromechanical', 'Electromechanical (coil, force, motion)',
           {'symbol': 'i,x', 'name': 'current and position', 'unit': 'A, m', 'kind': 'scalar'},
           'L(x) di/dt = v - R i - i dL/dx dx/dt;  m d2x/dt2 = (1/2) i^2 dL/dx - loads',
           [_p('resistance_ohm', 'ohm', 'winding'), _p('inductance_H', 'H', 'L or L(x)')],
           ['drive-voltage'], ['voltage-waveform'],
           [_o('current_A', 'A', 'over time'), _o('position_m', 'm', 'over time'), _o('force_N', 'N', 'over time')],
           ['current_waveform_A', 'position_m'], ['inductance_H', 'magnetic_force_N'],
           _dims(lumped={'assumption': 'constant L or tabulated L(x), F(x, i) from a field solve'},
                 **{'2d_axisymmetric': {'planned': 'mpe-8 (via force/inductance tables)'},
                    '3d': {'planned': 'mpe-8'}})),
    _iface('circuit', 'Electric circuits (lumped, SPICE)',
           {'symbol': 'v,i', 'name': 'node voltages and branch currents', 'unit': 'V, A', 'kind': 'scalar'},
           'Kirchhoff current/voltage laws over element models (MNA): DC operating point, AC, transient, noise',
           [_p('device_models', 'model cards', 'BSIM4 / compact / Verilog-A (OSDI) device models'),
            _p('temperature_K', 'K', 'temperature-dependent models'),
            _p('corner', 'tt/ff/ss/...', 'process corner and mismatch')],
           ['ground', 'supply'], ['voltage-source', 'current-source', 'pwl-waveform', 'iec-61000-4-2-discharge'],
           [_o('v_V', 'V', 'node voltages'), _o('i_A', 'A', 'branch currents'),
            _o('power_W', 'W', 'element dissipation'), _o('delay_s', 's', 'timing')],
           ['power_W', 'current_waveform_A'], ['resistance_ohm', 'inductance_H', 'temperature_K'],
           _dims(analytic={'assumption': 'RC/RL/RLC closed forms'},
                 lumped={'assumption': 'every element is a node-to-node model; no fields, no geometry'}),
           lumped='itself (circuits are the lumped level)',
           notes='A large existing family: ngspice decks from Polari rows (pcb.kicad_spice), temperature sweeps '
                 '(pcb.spice_temperature, TEMPERATURE_PLAN), IEC ESD events (pcb.esd_events, DRIVERS_AND_ESD_PLAN), '
                 'sky130 BSIM4 device and cell runs with corner + mismatch files (computelod.lod3_devices), '
                 'compiled Verilog-A models via OpenVAF/OSDI with a numerical-equivalence regression (cntfet.cnt_osdi), '
                 'the shared-library runner (electrodevice.ngspice_shared). Above circuits, the abstraction levels '
                 '(cells, logic, RTL, ISA, firmware) live on the ComputeLOD ladder (COMPUTE_LOD_TENSOR_PLAN F1), not '
                 'in this grid.'),
    _iface('semiconductor-device', 'Semiconductor devices (FET physics)',
           {'symbol': 'U,n', 'name': 'band-edge potential and carrier density', 'unit': 'eV, 1/m', 'kind': 'scalar'},
           'gate electrostatics + carrier transport along the channel (analytical -> compact -> top-of-barrier '
           '-> NEGF fidelity ladder)',
           [_p('bandgap_eV', 'eV', 'band structure'), _p('m_eff', 'm0', 'effective mass'),
            _p('mobility_cm2_Vs', 'cm^2/(V s)', 'scattered transport'), _p('eps_r', '1', 'gate dielectric')],
           ['gate-bias', 'drain-bias', 'contacts'], ['bias-sweep'],
           [_o('I_d_A', 'A', 'drain current'), _o('SS_mV_dec', 'mV/dec', 'subthreshold slope'),
            _o('U_eV', 'eV', 'band edge along the channel'), _o('n_1_m', '1/m', 'carrier density along the channel')],
           ['device_model_card'], ['temperature_K'],
           _dims(analytic={'assumption': 'band structure and gate electrostatics closed forms (F0)'},
                 lumped={'assumption': 'compact model: terminal currents only (F1 VS-CNFET-derived; silicon MOSFET rows)'},
                 **{'1d': {'assumption': 'variation along the channel only (F2 top-of-barrier, F3 NEGF)'},
                    '2d_planar': {'gap': 'no 2-D TCAD cell'}, '3d': {'gap': 'no 3-D TCAD cell'}}),
           lumped='compact model card (VS model / BSIM4), compiled to OSDI for ngspice',
           notes='CNT-FET fidelity ladder F0-F4 (CNT_FET_SIMULATION_PLAN; cntfet.cnt_capability reports it live). '
                 'Monte Carlo over process distributions already exists (cntfet.cnt_montecarlo).'),
    _iface('rigid-motion', 'Rigid-body motion',
           {'symbol': 'q', 'name': 'generalised coordinate', 'unit': 'm or rad', 'kind': 'scalar'},
           'M q_dd = F_drive - F_friction - F_load (1-DOF); multi-body later',
           [_p('mass_kg', 'kg', 'inertia'), _p('mu_friction', '1', 'friction')],
           ['hard-stop', 'limit'], ['drive-force', 'drive-torque'],
           [_o('q', 'm or rad', 'position over time'), _o('v', 'm/s', 'velocity')],
           ['position_m'], ['magnetic_force_N'],
           _dims(analytic={'assumption': 'constant force from rest x = F t^2 / (2 m)'},
                 **{'1d': {'assumption': 'one degree of freedom'},
                    '3d': {'gap': 'G1-G8 (multi-body contact dynamics)'}})),
    _iface('contact', 'Contact mechanics',
           {'symbol': 'p', 'name': 'contact pressure', 'unit': 'Pa', 'kind': 'scalar'},
           'Hertz contact; press and snap fits (closed forms)',
           [_p('E_Pa', 'Pa', 'modulus'), _p('nu', '1', 'Poisson'), _p('mu_friction', '1', 'friction')],
           [], ['normal-load'],
           [_o('p_max_Pa', 'Pa', 'peak contact pressure'), _o('insertion_force_N', 'N', 'assembly force')],
           ['contact_force_N'], [],
           _dims(analytic={'assumption': 'Hertz point/line; thin-walled press fit; cantilever snap fit'},
                 **{'2d_planar': {'gap': 'cft-9 (contact in scikit-fem)'}, '3d': {'gap': 'G1/G13'}})),
]


def _tag(physics, dimension, tier, linearity='linear', time_mode='static', reference=None):
    return {'physics_interface': physics, 'dimension': dimension, 'tier': tier, 'linearity': linearity,
            'time_mode': time_mode, 'reference_check_json': json.dumps(reference or {})}


#: tags for templates that already exist (engine_model_seed applies them additively, by template name)
CELL_TAGS = {
    'fem-steady-conduction': _tag('heat-conduction', '2d-planar', 'T1', reference={
        'kind': 'analytic', 'case': 'unit square, Dirichlet 0, uniform source', 'status': 'owed (mpe-0 selftest '
        'checks the tag only)'}),
    'fem-elasticity-2d': _tag('linear-elasticity', '2d-planar', 'T1', reference={
        'kind': 'analytic', 'case': '180x30 mm PLA cantilever vs Timoshenko', 'status': 'passed -0.9 % '
        '(PHYSICS_ENGINE_GAPS G5 row)'}),
    'fem-effective-conductivity': _tag('homogenisation', '2d-planar', 'T1', reference={
        'kind': 'analytic', 'case': 'inside Hashin-Shtrikman bounds', 'status': 'owed'}),
    'fem-effective-permeability': _tag('homogenisation', '2d-planar', 'T1', reference={
        'kind': 'analytic', 'case': 'k <-> mu Laplace analogy of the conductivity cell', 'status': 'owed'}),
    'percolation-conductivity': _tag('homogenisation', 'analytic', 'T0', linearity='nonlinear-material'),
}


def _cell(physics, dimension, tier, impl, display, capability, time_mode='static', linearity='linear',
          reference=None, notes=''):
    from materialsScience.multiphysics_adapters import key_for_ref
    mod, fn = impl.split(':')
    name = 'cell:%s:%s:%s.%s' % (physics, dimension, mod.split('.')[-1], fn)
    key = key_for_ref(impl)                     # mpe-1: '' = no registry adapter (the reason is in multiphysics_adapters)
    row = {
        'name': name, 'display_name': display,
        'description': ('%s, %s, tier %s. Runnable through ENGINE_REGISTRY key %s (mpe-1 adapter).' % (
            physics, dimension, tier, key)) if key else ('%s, %s, tier %s. Catalog-only: runs through its own '
                                                          "module's analyses (no registry adapter; mpe-1)." % (
                                                              physics, dimension, tier)),
        'engine_kind': 'fem' if tier in ('T1', 'T2', 'T3') else 'analytic',
        'engine_key': key, 'parameter_schema_json': '[]', 'section_map_json': '{}', 'outputs_json': '[]',
        'cost_class': 'cheap', 'capability_requirements_json': json.dumps(capability),
        'notes': notes or 'Existing engine; implementation_ref names it.', 'enabled': True,
        'implementation_ref': impl,
        '_converge': ('engine_key', 'description'),   # an instance seeded by mpe-0 picks up its mpe-1 adapter key
    }
    row.update(_tag(physics, dimension, tier, linearity, time_mode, reference))
    return row


SEED_IMPLEMENTATION_CELLS = [
    _cell('magnetostatics', 'analytic', 'T0', 'magnetics.custom.field_views:dipole_field',
          'Magnetostatics — exact dipole and straight-wire fields', ['always'],
          notes='Exact closed forms (also wire_field). Air only, no iron.'),
    _cell('magnetostatics', 'analytic', 'T0', 'magnetics.custom.field_views:wire_field',
          'Magnetostatics — exact infinite straight-wire field (vector)', ['always'],
          reference={'kind': 'analytic', 'case': '|B| = mu0 I / (2 pi d)', 'status': 'is the closed form'}),
    _cell('magnetostatics', 'lumped', 'T0', 'magnetics.magnetic_netlist_seed:solve_network',
          'Magnetostatics — magnetic circuit (reluctance network)', ['always']),
    _cell('magnetostatics', '2d-planar', 'T1', 'materialsScience.engines.fem_engine:solve_magnetostatic_2d',
          'Magnetostatics — 2-D planar, linear, inductance', ['fem'],
          reference={'kind': 'analytic', 'case': 'straight round wire B inside/outside', 'status': 'owed'},
          notes='Linear only; rectangle regions; inductance_mesh_convergence exists.'),
    _cell('magnetostatics', '2d-axisymmetric', 'T1',
          'materialsScience.engines.fem_axisym_magnetostatic:solve_axisym_magnetostatic',
          'Magnetostatics — 2-D axisymmetric, linear (A_phi), inductance and axis field', ['fem'],
          reference={'kind': 'analytic', 'case': 'finite solenoid: centre B (Biot-Savart sheet) and L (Lorenz / '
                                                  'Nagaoka)', 'status': 'passed (selftest_axisym_magnetostatic)'},
          notes='mpe-3. Linear only; rectangle sections; the box confines the flux (grow it and watch L settle).'),
    _cell('linear-elasticity', '2d-axisymmetric', 'T1',
          'materialsScience.engines.fem_axisym_elasticity:solve_axisym_elasticity',
          'Linear elasticity — 2-D axisymmetric tube / cylinder under pressure (P2)', ['fem'],
          reference={'kind': 'analytic', 'case': 'Lame thick cylinder, open / closed / plane-strain ends',
                     'status': 'passed (selftest_axisym_elasticity)'},
          notes='mpe-3. Isotropic, small strain; rectangle section [r_in, r_out] x [0, length].'),
    _cell('heat-conduction', '2d-axisymmetric', 'T1', 'materialsScience.engines.fem_scalar_field:solve_axisym_heat',
          'Heat — 2-D axisymmetric steady conduction (P2; temperature, convection, flux edges)', ['fem'],
          reference={'kind': 'analytic', 'case': 'cylinder wall ln(b/a); heated rod q R^2 / 4k; film q R / 2h',
                     'status': 'passed (selftest_scalar_field)'},
          notes='mpe-3. Edge flows from the consistent residual (balance to round-off).'),
    _cell('electric-current', '2d-axisymmetric', 'T1',
          'materialsScience.engines.fem_scalar_field:solve_axisym_current',
          'Electric current — 2-D axisymmetric DC conduction (P2; electrodes, resistance, Joule heat)', ['fem'],
          reference={'kind': 'analytic', 'case': 'tube wall R = ln(b/a) / (2 pi sigma L); rod R = L / (sigma A)',
                     'status': 'passed (selftest_scalar_field)'},
          notes='mpe-3. Provides joule_heat_W_m3 per cell for the heat cell (coupling, mpe-6).'),
    _cell('heat-conduction', '1d', 'T1', 'materialsScience.engines.fem_scalar_field:solve_1d_heat',
          'Heat — 1-D layered wall (slab, cylinder, sphere; P2)', ['fem'],
          reference={'kind': 'analytic', 'case': 'series resistances t/k, ln(b/a)/(2 pi k L), (1/a - 1/b)/(4 pi k); '
                                                  'heated slab and sphere', 'status': 'passed (selftest_scalar_field)'},
          notes='mpe-3. Perfect contact between layers (no contact resistance).'),
    _cell('electric-current', '2d-planar', 'T1', 'materialsScience.engines.fem_scalar_field:solve_planar_current',
          'Electric current — 2-D planar DC conduction (P2)', ['fem'],
          reference={'kind': 'analytic', 'case': 'bar R = L / (sigma w t)', 'status': 'passed (selftest_scalar_field)'},
          notes='mpe-3. Uniform through the depth.'),
    _cell('heat-conduction', '2d-plate', 'T1', 'materialsScience.engines.fem_plate_thermal:solve_plate_conduction_2d',
          'Heat — thin plate, steady', ['fem'],
          reference={'kind': 'analytic', 'case': 'long fin cosh profile', 'status': 'owed'}),
    _cell('heat-transient', '2d-plate', 'T1', 'materialsScience.engines.fem_plate_transient:solve_plate_transient_2d',
          'Heat — thin plate, transient', ['fem'], time_mode='transient'),
    _cell('heat-conduction', 'lumped', 'T0', 'materialsScience.engines.thermal_rc:rth',
          'Heat — steady thermal resistance of a Foster network', ['always']),
    _cell('heat-transient', 'lumped', 'T0', 'materialsScience.engines.thermal_rc:junction_trajectory',
          'Heat — Foster network over time', ['always'], time_mode='transient'),
    _cell('porous-flow', '2d-planar', 'T1', 'materialsScience.engines.darcy_engine:solve_head_field',
          'Porous flow — 2-D Darcy head field', ['darcy']),
    _cell('circuit', 'lumped', 'T0', 'electrodevice.custom.ngspice_shared:run',
          'Circuit — ngspice (shared library or executable)', ['ngspice'],
          notes='Generic runner: executable or shared library (econ has libngspice.so.0, no executable).'),
    _cell('circuit', 'lumped', 'T0', 'pcb.custom.spice_temperature:sweep',
          'Circuit — temperature sweep of a board deck built from Polari rows', ['ngspice'],
          notes='TEMPERATURE_PLAN tmp-1/2; decks from pcb.custom.kicad_spice.'),
    _cell('circuit', 'lumped', 'T0', 'pcb.custom.esd_events:run_event',
          'Circuit — IEC 61000-4-2 ESD event on a board circuit', ['ngspice'], time_mode='transient',
          notes='DRIVERS_AND_ESD_PLAN esd-0..6.'),
    _cell('circuit', 'lumped', 'T0', 'computelod.custom.lod3_devices:run',
          'Circuit — sky130 BSIM4 devices and cells (corner + mismatch files)', ['ngspice.cntfet-ladder'],
          notes='Corner and mismatch model files are the existing precedent for tolerance corners (mpe §2.13).'),
    _cell('semiconductor-device', 'analytic', 'T0', 'cntfet.custom.cnt_bandstructure:derive_material_values',
          'Semiconductor device — CNT band structure and gate electrostatics (F0)', ['always']),
    _cell('semiconductor-device', 'lumped', 'T0', 'cntfet.custom.cnt_vs_model:iv_family',
          'Semiconductor device — VS-CNFET-derived compact model (F1)', ['always'],
          notes='Verilog-A twin compiled to OSDI for ngspice must match it (cntfet.cnt_osdi).'),
    _cell('semiconductor-device', 'lumped', 'T0', 'sifet.custom.si_device:si_device_model',
          'Semiconductor device — silicon MOSFET compact model rows', ['always']),
    _cell('semiconductor-device', '1d', 'T0', 'cntfet.custom.cnt_tob:tob_iv',
          'Semiconductor device — top-of-the-barrier quasi-ballistic (F2)', ['always']),
    _cell('semiconductor-device', '1d', 'T2', 'cntfet.custom.cnt_kwant:f3_oracle',
          'Semiconductor device — kwant NEGF oracle (F3)', ['kwant'],
          notes='Runs in its own venv / worker (kwant_worker); not always present.'),
    _cell('electro-thermal', 'lumped', 'T0', 'pcb.custom.electrothermal:settle',
          'Electro-thermal — circuit heats board, board heats circuit', ['ngspice'], linearity='nonlinear-material'),
    # mpe-8 / mpe-9 (built 2026-12-05): the plunger L(x) sweep reduces the axisymmetric field solve to a lumped
    # table; the actuator transient steps circuit + motion + coil heat with it (solenoid_actuator_case runs both)
    _cell('magnetostatics', 'lumped', 'T1', 'materialsScience.engines.lookup_tables:solenoid_inductance_table',
          'Magnetostatics — plunger inductance table L(x) and force per A^2 (axisymmetric sweep)', ['fem'],
          reference={'kind': 'analytic', 'case': 'dL/dx = mu0 n^2 (mu_r - 1) pi a^2, finite-coil factor',
                     'status': 'passed (selftest_lookup_tables, within 1 % at mu_r 1.1)'},
          notes='Linear material only; F = 1/2 I^2 dL/dx (virtual work).'),
    _cell('electromechanical', 'lumped', 'T0', 'materialsScience.engines.solenoid_actuator:simulate_actuator',
          'Electromechanical — solenoid actuator: circuit + plunger motion + coil heat from an L(x) table',
          ['always'], time_mode='transient',
          reference={'kind': 'analytic', 'case': 'RL step, constant-force pull-in, held-coil R(T) equilibrium',
                     'status': 'passed (selftest_solenoid_actuator)'},
          notes='Energy balance reported per run; stops hard and inelastic; linear magnetics from the table.'),
    _cell('rigid-motion', '1d', 'T0', 'mech.custom.motion_engine:integrate',
          'Rigid motion — Polari 1-DOF engine', ['always'], time_mode='transient',
          reference={'kind': 'analytic', 'case': 'constant force from rest', 'status': 'passed (mech selftests)'}),
    _cell('contact', 'analytic', 'T0', 'mech.custom.contact_forces:hertz_point',
          'Contact — Hertz point contact (also line, press fit, snap fit)', ['always']),
]



def _analytic_cells():
    """mpe-1: the closed-form reference engines (materialsScience.engines.analytic_references) as T0 analytic cells.
    Each is its own reference check: the formula, derived in the function's docstring."""
    from materialsScience.engines.analytic_references import ANALYTIC_CELLS, PARAMS
    rows = []
    for key, (fn, physics, dim) in sorted(ANALYTIC_CELLS.items()):
        impl = 'materialsScience.engines.analytic_references:%s' % fn.__name__
        doc = (fn.__doc__ or '').strip().split('\n')[0].rstrip('.')
        row = _cell(physics, dim, 'T0', impl, '%s — %s' % (physics.capitalize(), doc), ['always'],
                    reference={'kind': 'analytic', 'case': doc, 'status': 'is the closed form (derived in its docstring)'},
                    notes='Closed form; also the reference a numerical cell of this physics is checked against.')
        params = PARAMS[fn.__name__]
        row.update(engine_key=key, description='%s, %s, tier T0. Closed-form reference cell, ENGINE_REGISTRY key %s.'
                   % (physics, dim, key),
                   parameter_schema_json=json.dumps([
                       {'section': path.split('.')[0], 'key': k, 'type': 'number', 'unit': unit, 'required': req,
                        'description': '%s (%s)' % (k, unit)} for k, path, unit, req in params]),
                   section_map_json=json.dumps({k: path for k, path, _u, _r in params}),
                   _converge=('engine_key', 'description', 'parameter_schema_json', 'section_map_json'))
        rows.append(row)
    return rows


SEED_IMPLEMENTATION_CELLS += _analytic_cells()

#: mpe-2: the study inputs of the 2-D planar magnetostatic cell, so a study naming (magnetostatics, 2d-planar) resolves to
#: it and runs (its field then leaves a FieldResultSet). Named regions per §2.5: domain.box, materials.regions (iron
#: rectangles with mu_r), sourceTerms.coil (turns, current, the conductor windows). Keys are the engine's own parameter
#: names (fem_engine.solve_magnetostatic_2d).
MAGNETOSTATIC_2D_STUDY = [
    ('width', 'domain.box.width_m', 'number', 'm', True, None),
    ('height', 'domain.box.height_m', 'number', 'm', True, None),
    ('depth', 'domain.depth_m', 'number', 'm', False, None),
    ('regions', 'materials.regions', 'list', '[{x0,y0,x1,y1 (m), mu_r}]', False, None),
    ('coils', 'sourceTerms.coil.windows', 'list', '[{x0,y0,x1,y1 (m), sign}]', True, None),
    ('turns', 'sourceTerms.coil.turns', 'number', '1', True, None),
    ('current', 'sourceTerms.coil.current_a', 'number', 'A', True, None),
    ('flux_cut', 'solver.flux_cut', 'list', '[[x,y],[x,y]] (m)', False, None),
    ('refine', 'mesh.refine', 'integer', '1', False, 3),
    ('include_field', 'solver.include_field', 'boolean', '', False, True),
]


def _with_study(cells, ref, entries):
    for row in cells:
        if row['implementation_ref'] == ref:
            row.update(parameter_schema_json=json.dumps([
                dict({'section': path.split('.')[0], 'key': k, 'type': t, 'unit': unit, 'required': req,
                      'description': '%s (%s)' % (k, unit)}, **({'default': d} if d is not None else {}))
                for k, path, t, unit, req, d in entries]),
                section_map_json=json.dumps({k: path for k, path, *_rest in entries}),
                _converge=('engine_key', 'description', 'parameter_schema_json', 'section_map_json'))
    return cells


_with_study(SEED_IMPLEMENTATION_CELLS, 'materialsScience.engines.fem_engine:solve_magnetostatic_2d',
            MAGNETOSTATIC_2D_STUDY)

#: mpe-3: the axisymmetric magnetostatic cell's study inputs. The section box and every rectangle are in the study's
#: (r, z) section metres; domain.reduction.axis (required by study_problems) places that section in the world.
AXISYM_MAGNETOSTATIC_STUDY = [
    ('r_max', 'domain.box.r_max_m', 'number', 'm', True, None),
    ('z_max', 'domain.box.z_max_m', 'number', 'm', True, None),
    ('regions', 'materials.regions', 'list', '[{r0,z0,r1,z1 (m), mu_r}]', False, None),
    ('coils', 'sourceTerms.coil.sections', 'list', '[{r0,z0,r1,z1 (m), sign}]', True, None),
    ('turns', 'sourceTerms.coil.turns', 'number', '1', True, None),
    ('current', 'sourceTerms.coil.current_a', 'number', 'A', True, None),
    ('refine', 'mesh.refine', 'integer', '1', False, 8),
    ('include_field', 'solver.include_field', 'boolean', '', False, True),
]
_with_study(SEED_IMPLEMENTATION_CELLS, 'materialsScience.engines.fem_axisym_magnetostatic:solve_axisym_magnetostatic',
            AXISYM_MAGNETOSTATIC_STUDY)

#: mpe-3: the axisymmetric elasticity cell's study inputs (a tube: bore, outside, length; E and nu of the wall material)
AXISYM_ELASTICITY_STUDY = [
    ('r_in', 'domain.tube.r_inner_m', 'number', 'm', True, None),
    ('r_out', 'domain.tube.r_outer_m', 'number', 'm', True, None),
    ('length', 'domain.tube.length_m', 'number', 'm', True, None),
    ('youngs_modulus', 'materials.wall.E_Pa', 'number', 'Pa', True, None),
    ('poisson_ratio', 'materials.wall.nu', 'number', '1', True, None),
    ('p_inner', 'sourceTerms.pressure.bore_Pa', 'number', 'Pa', False, None),
    ('p_outer', 'sourceTerms.pressure.outside_Pa', 'number', 'Pa', False, None),
    ('ends', 'domain.tube.ends', 'string', 'open | closed | plane-strain', False, 'open'),
    ('refine', 'mesh.refine', 'integer', '1', False, 4),
    ('include_field', 'solver.include_field', 'boolean', '', False, True),
]
_with_study(SEED_IMPLEMENTATION_CELLS, 'materialsScience.engines.fem_axisym_elasticity:solve_axisym_elasticity',
            AXISYM_ELASTICITY_STUDY)

#: mpe-3: the scalar-field cells (fem_scalar_field). Edge conditions are named boundary regions under domain.edges
#: ({inner | outer | bottom | top: {temperature_K | h_W_m2K + T_inf_K | flux_W_m2 | potential_V |
#: current_density_A_m2, span?}}); the boundaryConditions section stays the typed list the FEM validation reads.
_SECTION_RZ = [('r_in', 'domain.section.r_inner_m', 'number', 'm', True, None),
               ('r_out', 'domain.section.r_outer_m', 'number', 'm', True, None),
               ('length', 'domain.section.length_m', 'number', 'm', True, None)]
_TAIL = [('edges', 'domain.edges', 'object', '{edge: condition}', True, None),
         ('refine', 'mesh.refine', 'integer', '1', False, 4),
         ('include_field', 'solver.include_field', 'boolean', '', False, True)]
AXISYM_HEAT_STUDY = _SECTION_RZ + [
    ('k', 'materials.body.k_W_mK', 'number', 'W/(m K)', True, None),
    ('regions', 'materials.regions', 'list', '[{r0,z0,r1,z1 (m), k}]', False, None),
    ('sources', 'sourceTerms.heat', 'list', '[{r0,z0,r1,z1 (m), q_W_m3}]', False, None)] + _TAIL
AXISYM_CURRENT_STUDY = _SECTION_RZ + [
    ('sigma', 'materials.body.sigma_S_m', 'number', 'S/m', True, None),
    ('regions', 'materials.regions', 'list', '[{r0,z0,r1,z1 (m), sigma}]', False, None)] + _TAIL
PLANAR_CURRENT_STUDY = [
    ('width', 'domain.section.width_m', 'number', 'm', True, None),
    ('height', 'domain.section.height_m', 'number', 'm', True, None),
    ('depth', 'domain.depth_m', 'number', 'm', True, None),
    ('sigma', 'materials.body.sigma_S_m', 'number', 'S/m', True, None),
    ('regions', 'materials.regions', 'list', '[{x0,y0,x1,y1 (m), sigma}]', False, None)] + _TAIL
#: the 1-D wall (domain.shape is the 2-D validator's key, so the 1-D geometry is domain.geometry_1d)
HEAT_1D_STUDY = [
    ('layers', 'materials.layers', 'list', '[{thickness_m, k_W_mK, q_W_m3?}]', True, None),
    ('left', 'domain.ends.left', 'object', '{temperature_K | h_W_m2K + T_inf_K | flux_W_m2} or {}', True, None),
    ('right', 'domain.ends.right', 'object', '{temperature_K | h_W_m2K + T_inf_K | flux_W_m2} or {}', True, None),
    ('shape', 'domain.geometry_1d', 'string', 'slab | cylinder | sphere', False, 'slab'),
    ('r_start', 'domain.r_start_m', 'number', 'm', False, None),
    ('area_m2', 'domain.area_m2', 'number', 'm2', False, None),
    ('length_m', 'domain.length_m', 'number', 'm', False, None),
    ('elements_per_layer', 'mesh.elements_per_layer', 'integer', '1', False, 8),
]
for _fn, _study in (('solve_1d_heat', HEAT_1D_STUDY), ('solve_axisym_heat', AXISYM_HEAT_STUDY), ('solve_axisym_current', AXISYM_CURRENT_STUDY),
                    ('solve_planar_current', PLANAR_CURRENT_STUDY)):
    _with_study(SEED_IMPLEMENTATION_CELLS, 'materialsScience.engines.fem_scalar_field:' + _fn, _study)
# Codex's stepper engine (motors.custom.stepper_dynamics) is listed once it is in the tree: until Codex commits it a
# cell naming it would be a dangling reference (CLAUDE-CODEX-WORK-SPLIT.md). Without it electromechanical x lumped is a gap.
if importlib.util.find_spec('motors') is not None and importlib.util.find_spec('motors.custom.stepper_dynamics'):
    SEED_IMPLEMENTATION_CELLS.append(
        _cell('electromechanical', 'lumped', 'T0', 'motors.custom.stepper_dynamics:simulate',
              'Electromechanical — two-phase PM stepper (constant L)', ['always'], time_mode='transient'))

# --- the coverage grid as a runnable analysis (no custom API) ---

_COVERAGE_PARAMS = {'physics': "PhysicsInterface name ('' = every physics)",
                    'probe_workers': "'1' to probe worker/binary capability live (default '1')"}

SEED_COVERAGE_ANALYSES = [{
    'name': 'msci-multiphysics-coverage', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.multiphysics_coverage:coverage_analysis',
    'description': 'The multiphysics map: every PhysicsInterface x every dimension, each cell runnable / '
                   'catalog-only / needs-capability / planned / gap / not-meaningful, with the implementing '
                   'templates, their tier and reference check (%s §2.4, mpe-0).' % PLAN,
    'params_json': json.dumps(_COVERAGE_PARAMS), 'enabled': True, 'is_prior': False, 'provenance_id': PROV,
    'notes': '',
}, {
    'name': 'msci-multiphysics-resolve', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.multiphysics_resolver:resolve_analysis',
    'description': 'Which cell runs (physics, dimension): the cheapest live one (T0 < T1 < T2 < T3, capability met, '
                   'linearity and time mode able to solve the study), or a refusal that names the gap (planned slice, '
                   'gap, not meaningful, missing capability, catalog-only) (%s §2.5, mpe-1).' % PLAN,
    'params_json': json.dumps({'physics': 'PhysicsInterface name', 'dimension': 'one of the dimension ladder',
                               'linearity': 'what the study needs (default linear)',
                               'time_mode': 'static / transient / frequency (default static)',
                               'probe_workers': "'1' to probe worker/binary capability live (default '1')"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-1', 'notes': '',
}, {
    'name': 'msci-field-fixtures', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.field_fixtures:fixtures_analysis',
    'description': 'Write the five producer field fixtures (FEM magnetic vector, thermal gradient with a tolerance '
                   'band, uniform Cartesian vector, axisymmetric azimuthal and radial) as VTU + manifest, each '
                   'passing the viewer contract refusal list (%s §2.9, mpe-2).' % PLAN,
    'params_json': json.dumps({'out_dir': "directory to write into ('' = POLARI_FIELD_RESULTS_DIR/fixtures)"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-2', 'notes': '',
}, {
    'name': 'msci-solenoid-actuator', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.solenoid_actuator_case:actuator_analysis',
    'description': 'The solenoid linear actuator chain (%s mpe-9): axisymmetric L(x) sweep with a field result per '
                   'plunger position, the coupled circuit + motion + coil-heat transient per core material, the '
                   'wire-diameter corner band, eddy-loss line (refused without a cited resistivity), all written as '
                   'files + FieldResultSet rows for the actuator renders.' % PLAN,
    'params_json': json.dumps({'spec_json': "actuator spec as JSON ('' = the demo spec, values marked assumed)",
                               'out_dir': "directory ('' = POLARI_FIELD_RESULTS_DIR/actuator)",
                               'write_fields': "'1' to write a field result per plunger position (default)"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-9', 'notes': '',
}, {
    'name': 'msci-solenoid-frame-compare', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.solenoid_frame_compare:frame_comparison_analysis',
    'description': 'The demo solenoid actuator open-core vs inside an iron frame (return sleeve, cap, pole, lower '
                   'washer; provisional fixture) for both core materials (%s mpe-9): same drive, positions and '
                   'mesh, with mesh and domain sensitivity, region-mean |B| against the knee (PROVISIONAL past it), '
                   'region_id per cell mapped to part refs.' % PLAN,
    'params_json': json.dumps({'out_dir': "directory ('' = POLARI_FIELD_RESULTS_DIR/actuator-frame-compare)",
                               'write_fields': "'1' to write field results at the field positions (default)"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-9', 'notes': '',
}, {
    'name': 'msci-solenoid-saturation-compare', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.solenoid_frame_compare:saturation_comparison_analysis',
    'description': 'The demo solenoid actuator, open vs framed, both cores, with SATURATING magnetics (%s mpe-9): '
                   'nonlinear B-H solves on a position x current grid (M400-50A from pyleecan, Apache-2.0; '
                   'low-carbon steel as a labelled Frohlich model), Maxwell-stress forces as the co-energy slopes, '
                   'the transient per core, and one-way derived loads (J x B, Joule heat, Maxwell stress tensor, '
                   'part tractions) at the field positions, not fed back.' % PLAN,
    'params_json': json.dumps({'out_dir': "directory ('' = POLARI_FIELD_RESULTS_DIR/actuator-saturation-compare)",
                               'write_fields': "'1' to write field results at the field positions (default)",
                               'linear_comparison': "path to a linear frame-comparison.json for side-by-side "
                                                    "columns ('' = none)"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-9', 'notes': '',
}, {
    'name': 'msci-cross-solver-axisym', 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.engines.cross_solver_axisym:cross_solver_analysis',
    'description': 'Cross-solver validation of the axisymmetric magnetostatics (%s W1/W2/W14): one Gmsh mesh with '
                   'named regions solved by scikit-fem (production), FEniCSx dolfinx P1/P2 (Docker, capped) and '
                   'GetDP, on an air solenoid (exact on-axis B), a linear iron plunger and a saturating Frohlich '
                   'plunger; low current must equal linear. Missing engines are reported as skipped, never passed.'
                   % PLAN,
    'params_json': json.dumps({'out_dir': "directory ('' = POLARI_FIELD_RESULTS_DIR/cross-solver-axisym)",
                               'cases': "comma list of air-solenoid, iron-plunger, iron-frohlich ('' = all)",
                               'engines': "comma list of skfem, dolfinx-p1, dolfinx-p2, getdp ('' = all)"}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-w2-w14', 'notes': '',
}]


def _solution(analysis_name, params, description):
    from polariNoCode import graph_builder as gb
    name = analysis_name.replace('msci-', 'msci-run-')
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name,
                                         'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis result dict'}],
                'executionRights': 'invoker'}),
            'category': ''}


def coverage_seed_rows():
    """(analyses, solutions) — solutions built lazily so importing this module never needs polariNoCode."""
    return SEED_COVERAGE_ANALYSES, [_solution(a['name'], json.loads(a['params_json']), a['description'])
                                    for a in SEED_COVERAGE_ANALYSES]


def physics_seed_pairs():
    """Seed pairs for polariServer (registered 2026-12-05 after Codex confirmed the shared-file edits; plan Progress)."""
    from materialsScience.engine_model_template import EngineModelTemplate
    from materialsScience.physics_interface import PhysicsInterface
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
    analyses, solutions = coverage_seed_rows()
    # the five existing templates, again, with their cell tags as code-owned fields: an instance whose DB already holds
    # them gets the tags (the seed loop's `_converge`); every other field stays as the instance has it.
    tag_keys = sorted({k for tags in CELL_TAGS.values() for k in tags})
    retag = [dict(t, _converge=tuple(k for k in tag_keys if k in t))
             for t in SEED_ENGINE_MODEL_TEMPLATES if t['name'] in CELL_TAGS]
    return [('PhysicsInterface', PhysicsInterface, SEED_PHYSICS_INTERFACES),
            ('EngineModelTemplate', EngineModelTemplate, retag + SEED_IMPLEMENTATION_CELLS),
            ('AnalysisDefinition', AnalysisDefinition, analyses),
            ('SolutionDefinition', SolutionDefinition, solutions)]
