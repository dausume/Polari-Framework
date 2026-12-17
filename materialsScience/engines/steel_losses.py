"""Steel core loss terms beyond the classical eddy loss (arc mrg, mrg-3h): HYSTERESIS per grade.

Bertotti / Steinmetz hysteresis term  p_h = k_h f B^alpha  (W/kg; f in Hz, B peak in T), per B-H curve name. Values
come only from open sources; a grade with no open coefficients is UNKNOWN (returns None) and the caller must say its
loss total is a lower bound, never treat the missing term as zero.

Cold work: rolling (or punching) without a final anneal raises hysteresis. ANNEAL_FACTOR is the unannealed /
annealed ratio of the hysteresis loss from Lopez-Granados et al., Metals 12(7) 1211 (2022), CC BY 4.0: 6.7 W/kg
after 20 % cold strain vs 3.4 W/kg before (and 2.1-2.2 W/kg after an 850 C anneal). Taken as x 2.0 for sheet that
is rolled or cut and not re-annealed; the real factor depends on strain and cut edge (Paltanea et al., Materials
17(6) 1345, 2024, CC BY 4.0: punching ~2 x the hysteresis energy of waterjet cutting).
"""

HYSTERESIS = {
    'M400-50A': {
        'k_h': 2.01e-2, 'alpha': 1.87, 'density_kg_m3': 7650.0, 'status': 'derived',
        'source': 'Bertotti fit (k_h f B^alpha + k_e f^2 B^2 + k_exc f^1.5 B^1.5, RMS 7 %, f <= 400 Hz, B <= 1.5 T) '
                  'made here to pyleecan M400-50A.json LossData (Apache-2.0; the file does not state the origin of '
                  'its points); its fitted classical term 1.52e-4 agrees with the sheet formula 1.17e-4',
        'range': 'f <= 400 Hz, B <= 1.5 T', 'domain': {'f_max_hz': 400.0, 'b_max_t': 1.5}},
    'frohlich-fesi-3': {
        'k_h': 2.20e-2, 'alpha': 2.0, 'density_kg_m3': 7650.0, 'status': 'cited',
        'source': 'M270-35A (0.35 mm non-oriented ~3 % Si) Bertotti K_h with alpha = 2: Wang Q. et al., Supercond. '
                  'Sci. Technol. (2025) doi:10.1088/1361-6668/ada830, CC BY 4.0 (fit range not stated); M235-35A '
                  '2.00e-2 and M330-35A 2.62e-2 in the same paper bracket it. Density: Wikipedia (3 % Si 7.65 g/cm3)',
        'range': 'not stated by the source'},
    # no open coefficients found (2026-12-13 search): pure iron, low-carbon steel, 1 % Si; 6.5 % Si only from NETL
    # datasheets whose licence is unclear (not used)
    'frohlich-iron': {'status': 'unknown', 'density_kg_m3': 7870.0,
                      'source': 'no open hysteresis coefficients for low-carbon steel'},
    'frohlich-fe-pure': {'status': 'unknown', 'density_kg_m3': 7874.0,
                         'source': 'no open coefficients; H_c 52 A/m measured on H2-annealed iron (Satpute et al., '
                                   'Materials 15(7) 2630, 2022, CC BY 4.0) is recorded but a loop area is not '
                                   'derived from it'},
    'frohlich-fesi-1': {'status': 'unknown', 'density_kg_m3': 7700.0,
                        'source': 'no open coefficients for ~1 % Si steel'},
    'frohlich-fesi-6.5': {'status': 'unknown', 'density_kg_m3': 7490.0,
                          'source': 'only NETL 6.5 % Si datasheet coefficients (k 6.64e-3, alpha 1.154, beta 1.803), '
                                    'licence unclear: not used'},
}

ANNEAL_FACTOR = 2.0
ANNEAL_SOURCE = ('Lopez-Granados et al., Metals 12(7) 1211 (2022), CC BY 4.0: hysteresis loss 3.4 -> 6.7 W/kg after '
                 '20 % cold strain; Paltanea et al., Materials 17(6) 1345 (2024), CC BY 4.0')


def hysteresis_spec(curve):
    return HYSTERESIS.get(curve) or {'status': 'unknown', 'source': 'no hysteresis entry for curve %r' % curve}


def hysteresis_w(curve, f_hz, b_vol, annealed=True):
    """Hysteresis loss (W) of steel regions [(B_peak_T, volume_m3)] cycled at f_hz, or None when the grade's
    coefficients are unknown. annealed=False multiplies by ANNEAL_FACTOR (rolled / cut, not re-annealed)."""
    h = hysteresis_spec(curve)
    if h.get('status') == 'unknown':
        return None
    k = h['k_h'] * (1.0 if annealed else ANNEAL_FACTOR)
    return sum(k * f_hz * float(b) ** h['alpha'] * h['density_kg_m3'] * v for b, v in b_vol if b)


def hysteresis_domain(curve, f_max_hz, b_max_t):
    """Where an evaluation sits against the grade's FIT domain (review 2026-12-15 item 4):
    'missing' (no coefficients) | 'domain-not-stated' (the source gives no range) | 'in-fit-domain' |
    'extrapolated' (f or B beyond the fit; the value is reported, flagged, and is not a cited number)."""
    h = hysteresis_spec(curve)
    if h.get('status') == 'unknown':
        return 'missing'
    d = h.get('domain')
    if not d:
        return 'domain-not-stated'
    return 'extrapolated' if (f_max_hz > d['f_max_hz'] or b_max_t > d['b_max_t']) else 'in-fit-domain'
