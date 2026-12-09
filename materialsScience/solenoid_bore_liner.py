"""
@module materialsScience.solenoid_bore_liner

A bought METAL bore liner instead of the printed spool tube (arc swa, Dustin 2026-12-07: "a brass or stainless liner
tube would be a good idea"). Printed PLA under the sustained winding pressure creeps (relaxes 11-14 % in 500 s at room
temperature, Bertocco 2022), and creep on that timescale is a failure (Dustin's rule). A metal tube carries the hoop
load without creep; the printed flanges (and the outer half shells) sit on it.

The liner is the plunger's guide tube: the plunger runs in its bore, the winding is laid on its outside (no printed
groove: a metal tube has none; the first layer lies on the plain tube). It is non-magnetic and is a closed conducting
loop round the plunger (an eddy shorted turn: its time constant is checked by the winding assembly).

Sources (copies + text extractions in the swa scratchpad liner/):
  ONLINEMETALS  OnlineMetals "7mm OD x 0.45mm Wall Round Brass Tube 260/272" (K&S Precision Metals), listings
                mp-00000815 (1 m x 4) / mp-00000871 (300 mm x 2); no mill test report offered.
  CONCAST       Wieland Concast C26000 datasheet (concast.com/files/C26000.pdf): E 16000 ksi (110317 MPa), electrical
                conductivity 28 % IACS (0.162 MS/cm), thermal conductivity 121.2 W/mK; ASTM B927 rod minimum yield
                (0.5 % ext.) H01: 205 / 170 / 140 MPa by size range.
  KTUBE         K-Tube "316/316L Stainless Steel Data Sheet": E 28000 ksi, resistivity 74 microohm-cm, magnetic
                permeability (annealed) 1.008; tube OD capability <= 0.200 in (too small for this bore: no stock).
ASSUMED (labelled): the K&S tube's temper is not stated, so the LOWEST listed C26000 yield (140 MPa) is used; alloy 272
(also sold under the listing) is taken as C26000 for E and conductivity; a Cu-Zn alloy is non-magnetic (mu_r = 1, no
cited value); a copper alloy at 40 C is far below its creep range (homologous temperature 313 K / 1189 K = 0.26).
"""
import copy

SRC_OM = 'OnlineMetals 7mm OD x 0.45mm wall round brass tube 260/272 (K&S), listings mp-00000815 / mp-00000871'
SRC_CONCAST = 'Wieland Concast C26000 datasheet (E, conductivity, thermal conductivity; ASTM B927 rod yield minimums)'
SRC_KTUBE = 'K-Tube 316/316L stainless steel tube data sheet'

MATERIALS = {
    'brass-c26000': {'E_pa': 110317e6, 'yield_pa': 140e6, 'sigma_S_m': 0.162e6 * 100, 'k_W_mK': 121.2, 'mu_r': 1.0,
                     'T_melt_K': 916 + 273.15, 'source': SRC_CONCAST,
                     'notes': 'yield = lowest ASTM B927 H01 rod minimum (temper of the K&S tube not stated: ASSUMED); '
                              'mu_r 1 for Cu-Zn (no cited value: ASSUMED)'},
    'stainless-316': {'E_pa': 28000 * 6.894757e6, 'yield_pa': None, 'sigma_S_m': 1 / 74e-8, 'k_W_mK': None,
                      'mu_r': 1.008, 'source': SRC_KTUBE, 'notes': 'annealed; yield not on the data sheet'},
}

# stock tubes that are actually sold (one listing each); key -> dimensions + material + source
STOCK = {
    'brass-7x0.45': {'material': 'brass-c26000', 'od_m': 7.0e-3, 'wall_m': 0.45e-3, 'source': SRC_OM},
}

MIN_RUNNING_CLEARANCE_M = 0.03e-3   # KNOB, ASSUMED: smallest radial plunger-to-liner clearance accepted


def liner(key):
    s = STOCK.get(key)
    if s is None:
        return None
    m = MATERIALS[s['material']]
    return dict(s, key=key, id_m=s['od_m'] - 2 * s['wall_m'], props=m)


def apply(design, key):
    """The design with the printed tube replaced by the stock liner `key`: bore clearance and tube wall come from the
    tube; no printed groove. -> (design, checks) or (None, why). The plunger is not resized here (it must fit)."""
    L = liner(key)
    if L is None:
        return None, 'no stock liner %r (known: %s)' % (key, sorted(STOCK))
    d = copy.deepcopy(design)
    clear = L['id_m'] / 2 - d['plunger_r_m']
    checks = [{'check': 'bore liner %s (%s): plunger %.2f mm in a %.2f mm bore, radial clearance %.3f mm >= %.3f mm '
                        '(KNOB)' % (key, L['source'][:40], 2 * d['plunger_r_m'] * 1e3, L['id_m'] * 1e3, clear * 1e3,
                                    MIN_RUNNING_CLEARANCE_M * 1e3), 'ok': clear >= MIN_RUNNING_CLEARANCE_M - 1e-12}]
    if clear < MIN_RUNNING_CLEARANCE_M - 1e-12:
        return None, checks[0]['check']
    d['bore_clearance_m'] = clear
    d['spool_wall_m'] = L['wall_m']
    d['bore_liner'] = {'key': key, 'material': L['material'], 'od_m': L['od_m'], 'id_m': L['id_m'],
                       'wall_m': L['wall_m'], 'source': L['source'], 'props': L['props']}
    sp = d.get('spool')
    if isinstance(sp, dict):
        sp = dict(sp)
        sp['groove'] = dict(sp.get('groove') or {}, printable=False, depth_m=0.0,
                            why='metal bore liner: no printed groove (first layer on the plain tube)')
        sp['construction'] = ('bought %s tube (%s) as the bore liner; printed %s flanges (rings) bonded onto it; '
                              'the winding is laid directly on the tube' % (
                                  L['material'], key, sp.get('material', 'polymer')))
        d['spool'] = sp
    d['title'] = d.get('title', 'design') + ' + %s bore liner' % key
    return d, checks


def eddy_tau_s(L):
    """Time constant of the liner as a thin closed conducting cylinder round the plunger: mu0 sigma t r / 2."""
    import math
    r = (L['od_m'] + L['id_m']) / 4
    return 4e-7 * math.pi * L['props']['sigma_S_m'] * L['wall_m'] * r / 2
