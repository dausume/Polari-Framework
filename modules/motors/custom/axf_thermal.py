"""
@module motors.custom.axf_thermal

Arc mrg (mrg-3t, D-mrg-16): the axial-flux cards' cooling as a conduction network to finned aluminium heat sinks and
fan air, instead of one lumped h over the outer surface. A design opts in with params_json 'thermal_path':

    {"potting": "<material>",        # fills the winding between turns (castable: air / epoxy / filled epoxy)
     "former": "<material>",         # SRM: former wall between coil and tooth; PM: the stator plate
     "former_wall_mm": 0.5,          # SRM only
     "bond": "<material>", "bond_mm": 0.1,          # bond line between the motor part and the heat sink
     "sink": {"material": "al-6061", "fin_h_mm": 15, "fin_t_mm": 1.5, "fin_pitch_mm": 5, "ring_w_mm": 20},
     "air_speed_m_s": 3.0}           # fan air over the fins; 0 = natural convection at h_w_m2k

Every conductivity comes from MATERIALS with its source; a material without a cited value is UNKNOWN and the card
refuses (unknown stays unknown). The fan is a wear part: the result also carries the fan-failed allowance (natural
convection on the same fins) for the derate guard (D-mrg-16).

Network (steady state, hot spot; conservative where simplified):
  winding:  homogenised round wires in a matrix (Rayleigh, wires far more conductive than the matrix):
            k_w = k_m (1 + phi) / (1 - phi), phi = copper share of the winding cross-section (enamel counted as
            matrix). Uniform heat generation, cooled on ONE face: dT = Q w / (2 k A).
  SRM:      coil (w = coil side) -> former wall -> tooth (heat entering along its height: L / 2kA) -> back disc
            (through thickness) -> bond -> finned sink on each stator's outer face.
  PM:       two paths in parallel. RADIAL: coil ring (homogenised annulus with the plate between coils, w = coil
            diameter, cooled at its outer edge) -> stator plate to the rim (ln(r2/r1) / 2 pi k t) -> bond -> finned
            rim ring. AXIAL: coil faces -> plate skin -> gap air (conduction) -> rotor discs -> natural convection.
  sink:     straight rectangular fins, efficiency tanh(mL)/(mL), m = sqrt(2 h / k t); forced h from the laminar
            flat plate, Nu = 0.664 Re^0.5 Pr^(1/3) over the flow length (valid Re < 5e5).
  NOT modelled (all conservative): air movement in the gap, the SRM coil's slot faces, the hub; radiation.
"""
import math

#: thermal conductivity W/m K with source. value None = not cited yet -> unknown.
MATERIALS = {
    'air': dict(k=0.0261, source='NBS Circular 564 (Hilsenrath et al. 1955), dry air 1 atm, interpolated to 25 C '
                                 '(public domain)'),
    'epoxy': dict(k=0.3, source='MG Chemicals 832C epoxy potting compound TDS (ASTM E1461, 25 C), as cited in '
                                'mech material_printing (epoxy-832c)'),
    'pla': dict(k=0.182, source='Tychanicz-Kwiecien et al. 2019, Z-PLA 100 % infill, ASTM E1530, 22 C, as cited in '
                                'mech material_printing'),
    'alumina-epoxy-31': dict(k=0.98, source='Lee Sanchez et al., Polymers 13:147 (2021) and Mai et al., Polymers '
                                            '11:597 (2019), CC BY: alumina-filled epoxy ~31 vol %, measured, room T',
                             note='pourable; viscosity rises steeply above ~23 vol %'),
    'alumina-epoxy-55': dict(k=1.51, source='same papers (CC BY): alumina-filled epoxy ~55 vol %, measured',
                             note='very viscous: vacuum degassing + pressure filling; flow lost above ~74.5 vol %'),
    'aln-epoxy-52': dict(k=6.83, source='Lee Sanchez et al., Polymers 14:2950 (2022), CC BY: AlN-filled epoxy '
                                        '~52 vol % (55 um spheres), measured, room T',
                         note='111 Pa s; viscosity rises sharply above ~26 vol %: vacuum + pressure filling'),
    'epoxy-832ht': dict(k=0.3, source='MG Chemicals 832HT high-temperature epoxy TDS Ver. 6.2 (18 June 2026), '
                                      'https://mgchemicals.com/downloads/tds/tds-832ht-2parts.pdf: 0.3 W/(m K) at 25 C'),
    'geopolymer-mk-fireclay': dict(k=0.64, source='Pralat et al., Polymers 14(10):2009 (2022), CC BY 4.0, Table 3: '
                                                 'metakaolin + potassium silicate, fireclay filler 1:1, dried 48 h '
                                                 'at 60 C: 0.64-0.65 W/(m K) (0.85-1.06 damp); low end taken'),
    'geopolymer-mk-sand': dict(k=0.96, source='Pralat et al., Polymers 14(10):2009 (2022), CC BY 4.0, Table 3: '
                                             'metakaolin + potassium silicate, sand filler 1:1, dried 48 h at '
                                             '60 C: 0.96-0.97 W/(m K) (1.38-1.75 damp); low end taken'),
    'alumina': dict(k=26.0, source='Wikipedia "List of thermal conductivities" (CC BY-SA), Al2O3 26-40 W/m K at 293 K '
                                   '(NBS note: 99.5 %, 98 % dense); low end taken',
                    note='NIST SRD 30 evaluates 33 +- 2 (licence flagged, not used); 96 % alumina: no open value'),
    'aln': dict(k=120.0, source='Kim et al., Materials 15:8125 (2022), CC BY: sintered AlN, 4 wt % Y2O3, 1850 C N2, '
                                'from powder with 1.47 wt % O (160 at 0.85 wt % O); measured',
                note='the higher-oxygen end, as a locally made carbothermal powder is likely to give; Tang et al., '
                     'Materials 17:2010 (2024, CC BY): 157-168'),
    'silica-xerogel': dict(k=0.154, source='Ding et al., Molecules 23:1178 (2018), CC BY: unfired silica xerogel '
                                           '969 kg/m3, 25 C, measured',
                           note='sol-gel undensified is an INSULATOR: thin electrical coats only, never the heat path'),
    'steel-low-carbon': dict(k=52.0, source='Carollo et al., Materials 12:2579 (2019), CC BY: AISI 1045 at 25 C, '
                                            'measured (PROXY: no open value for 1010/1018)'),
    'steel-electrical': dict(k=21.0, source='Cousineau et al., NREL, IJHMT 2019 (OSTI 1476248): non-oriented '
                                            'electrical steel in-plane 20.6-23.0, measured',
                             note='licence flagged: DOE public-access manuscript, no CC licence stated'),
    'al-6061': dict(k=154.0, source='NIST Cryogenic Material Properties, 6061-T6 fit at 293 K (public domain); used '
                                    'slightly above its 300 K range'),
}
#: STEEL THERMAL CONDUCTIVITY BY GRADE (review 2026-12-15 item 4). Keyed by the B-H curve / grade the design names,
#: never by "is it M400 or not": an Fe-Si grade used to fall back to the low-carbon value (52 x 0.9 = 46.8 W/m K) while
#: M400-50A got 21 x 0.9 = 18.9, a lookup artefact read as a material result. Status: measured (this grade) | proxy
#: (a measured value of another grade / class, named) | missing (no open value: the thermal path is UNKNOWN).
STEEL_K = {
    'M400-50A': dict(material='steel-electrical', status='proxy',
                     note='NREL measurement is non-oriented electrical steel, grade not stated; not M400-50A itself'),
    'frohlich-fesi-3': dict(material='steel-electrical', status='proxy',
                            note='same NREL non-oriented electrical steel class (~3 % Si); grade not stated'),
    'frohlich-iron': dict(material='steel-low-carbon', status='proxy',
                          note='AISI 1045 measured; no open value for 1010 / 1018'),
    'frohlich-fe-pure': dict(material=None, status='missing',
                             note='no open measured value cited here for (annealed) pure iron'),
    'frohlich-fesi-1': dict(material=None, status='missing',
                            note='no open value for ~1 % Si steel; k falls steeply with Si, so neither the low-carbon '
                                 'nor the 3 % Si value stands in'),
    'frohlich-fesi-6.5': dict(material=None, status='missing',
                              note='no open value for 6.5 % Si steel'),
}


def steel_k(P):
    """(k along the sheets x stacking factor, record) for the design's steel grade; raises Unknown when the grade
    has no cited (or named proxy) value. Heat runs ALONG the sheets (radial-normal stack)."""
    bh = P.get('steel_bh') or 'frohlich-iron'
    ent = STEEL_K.get(bh)
    if ent is None or ent['material'] is None:
        raise Unknown('thermal conductivity of steel grade %r is missing (%s)' % (
            bh, (ent or {}).get('note', 'no entry')))
    k_sheet = k_of(ent['material'])
    sf = float(P.get('steel_stacking_factor', 1.0) or 1.0)
    return k_sheet * sf, dict(grade=bh, k_sheet_w_mk=k_sheet, stacking_factor=sf, k_stack_along_w_mk=k_sheet * sf,
                              direction='in-plane, along the sheets (sheet normal radial)', status=ent['status'],
                              value_of=ent['material'], source=MATERIALS[ent['material']]['source'], note=ent['note'])


#: dry air near 25 C: k W/m K, kinematic viscosity m2/s, Prandtl
AIR = dict(k=0.0261, nu=1.552e-5, pr=0.709, source='NBS Circular 564 (Hilsenrath et al. 1955), Tables 2-8..2-10, '
                                                   '25 C interpolated, nu from ideal-gas density (public domain)')


class Unknown(Exception):
    pass


def k_of(name):
    m = MATERIALS.get(name)
    if m is None:
        raise Unknown('material %r is not in the thermal table' % name)
    if m['k'] is None:
        raise Unknown('thermal conductivity of %r is not cited yet (unknown)' % name)
    return float(m['k'])


def k_winding(k_matrix, phi):
    """Rayleigh / Maxwell for parallel cylinders far more conductive than the matrix."""
    return k_matrix * (1 + phi) / (1 - phi)


def h_forced(v, flow_len):
    if AIR['k'] is None:
        raise Unknown('air properties not cited yet')
    re = v * flow_len / AIR['nu']
    if re >= 5e5:
        raise Unknown('Re %.0f is past the laminar flat-plate range' % re)
    return 0.664 * math.sqrt(re) * AIR['pr'] ** (1 / 3) * AIR['k'] / flow_len, re


def sink_resistance(A_base, flow_len, fin_area_per_base, sink, h):
    """R (K/W) of a finned base: exposed base + fin area at efficiency eta. The fin law is the general one
    (materialsScience.engines.fin_array, arc tsc-fin), straight fins with the tip counted as before (tip
    'legacy-area': eta from the corrected length, fin area 2H/pitch) so the motor cards' numbers are unchanged.
    fin_area_per_base is kept for the callers; it must be the straight-fin 2H/pitch (checked)."""
    from materialsScience.engines import fin_array as FA
    kf = k_of(sink.get('material', 'al-6061'))
    t = float(sink.get('fin_t_mm', 1.5)) * 1e-3
    hf = float(sink.get('fin_h_mm', 15.0)) * 1e-3
    pitch = float(sink.get('fin_pitch_mm', 5.0)) * 1e-3
    if hf <= 0:
        return 1.0 / (h * A_base), dict(eta=None, fin_area_m2=0.0)
    c = FA.cell('straight', h, kf, dict(fin_height_m=hf, fin_thickness_m=t, pitch_m=pitch), tip='legacy-area')
    if abs(fin_area_per_base(hf, pitch) - c['fin_area_per_base']) > 1e-9 * max(1.0, c['fin_area_per_base']):
        raise Unknown('fin area per base %r is not the straight-fin 2H/pitch the fin law uses' % fin_area_per_base)
    a_fin = c['fin_area_per_base'] * A_base
    return 1.0 / (h * A_base * c['multiplier']), dict(eta=round(c['eta'], 3), fin_area_m2=round(a_fin, 5))


def _h(path, P, flow_len):
    v = float(path.get('air_speed_m_s', 0.0) or 0.0)
    if v > 0:
        h, re = h_forced(v, flow_len)
        return h, 'forced, %.1f m/s, Re %.0f, laminar flat plate over %.0f mm' % (v, re, flow_len * 1e3)
    hn = float(P.get('h_w_m2k', 10.0))
    return hn, 'natural convection h %g W/m2K (assumed, as the lumped card)' % hn


def srm_allowed_loss(g, P, path, dT, phi, fan=True):
    """g: axf_srm.geometry; phi: copper share of the coil window. Returns (P_allow W, breakdown)."""
    km = k_of(path.get('potting', 'air'))
    kw = k_winding(km, phi)
    kf = k_of(path.get('former', 'pla'))
    # heat runs ALONG the sheets (radial-normal stack): in-plane k of THIS grade x stacking factor
    ks, k_rec = steel_k(P)
    kb = k_of(path.get('bond', path.get('potting', 'epoxy')))
    tw = float(path.get('former_wall_mm', 0.5)) * 1e-3
    tb_bond = float(path.get('bond_mm', 0.1)) * 1e-3
    ws = g['bs'] * g['rm']
    A_c = 2 * (ws + g['depth']) * g['ch']                 # coil face against the tooth (all four sides)
    R_coil = g['cw'] / (2 * kw * A_c)
    R_former = tw / (kf * A_c)
    R_tooth = g['ht'] / (2 * ks * ws * g['depth'])
    rs = float(P.get('stator_d_mm', 2 * g['ro'] / 1e-3 + 10)) * 1e-3 / 2
    A_face = math.pi * rs * rs                            # one stator's outer face
    R_disc = g['tb'] / (ks * A_face / g['ns'])
    per_coil = R_coil + R_former + R_tooth + R_disc       # one coil to the sink base
    R_bond = tb_bond / (kb * A_face)
    sink = path.get('sink') or {}
    flow = math.pi * rs / 2                               # mean chord of the disc face
    p_ = dict(path, air_speed_m_s=path.get('air_speed_m_s', 0.0) if fan else 0.0)
    h, hb = _h(p_, P, flow)
    R_sink, si = sink_resistance(A_face, flow, lambda hf, pitch: 2 * hf / pitch, sink, h)
    # all coils share the loss equally over a revolution (one phase on at a time); two stators in parallel
    n = 2 * g['ns']
    R_tot = per_coil / n + (R_bond + R_sink) / 2
    return dT / R_tot, dict(
        k_winding=round(kw, 3), k_potting=km, k_former=kf, k_steel=ks, k_steel_record=k_rec,
        copper_share=round(phi, 3),
        R_K_W=dict(coil=round(R_coil / n, 3), former=round(R_former / n, 3), tooth=round(R_tooth / n, 3),
                   disc=round(R_disc / n, 3), bond=round(R_bond / 2, 3), sink=round(R_sink / 2, 3),
                   total=round(R_tot, 3)),
        h_w_m2k=round(h, 2), h_basis=hb, fins=si, fan=fan)


def pm_allowed_loss(dims, P, path, dT, phi, fan=True):
    """dims: rc, ro (coil radius), ca (coil axial), st (plate), rs (stator radius), n_coils. Coreless PM."""
    km = k_of(path.get('potting', 'air'))
    kw = k_winding(km, phi)
    kp = k_of(path.get('former', 'pla'))                  # the stator plate
    kb = k_of(path.get('bond', path.get('potting', 'epoxy')))
    rc, ro, ca, st, rs, nc = (dims[k] for k in ('rc', 'ro', 'ca', 'st', 'rs', 'n_coils'))
    ri, gap = dims.get('ri', 0.0), dims['gap']
    share = min(nc * 2 * ro / (2 * math.pi * rc), 1.0)    # coil share of the ring's circumference
    k_ring = share * kw + (1 - share) * kp                # parallel, radial heat flow
    R_ring = (2 * ro) / (2 * k_ring * 2 * math.pi * rc * ca)
    r1 = rc + ro
    if rs <= r1:
        raise Unknown('the stator rim (r %.1f mm) is inside the coil ring (%.1f mm)' % (rs * 1e3, r1 * 1e3))
    R_plate = math.log(rs / r1) / (2 * math.pi * kp * st)
    sink = path.get('sink') or {}
    W = float(sink.get('ring_w_mm', 20.0)) * 1e-3
    A_rim = 2 * math.pi * rs * W
    R_bond = float(path.get('bond_mm', 0.1)) * 1e-3 / (kb * 2 * math.pi * rs * st)
    p_ = dict(path, air_speed_m_s=path.get('air_speed_m_s', 0.0) if fan else 0.0)
    h, hb = _h(p_, P, W)
    R_sink, si = sink_resistance(A_rim, W, lambda hf, pitch: 2 * hf / pitch, sink, h)
    R_rad = R_ring + R_plate + R_bond + R_sink
    # AXIAL path, in parallel: coil faces (slab cooled on both faces: t / 8kA) -> plate skin each side -> gap air
    # (still-air conduction: conservative, the rotor stirs it) -> rotor discs -> natural convection on their outer
    # faces (the fan is aimed at the rim fins; rotation would only help)
    A_face = min(nc * math.pi * (ro * ro - ri * ri), 4 * math.pi * rc * ro)    # per side, capped at the ring
    skin = max((st - ca) / 2, 0.0)
    R_cax = ca / (8 * kw * A_face)
    R_skin = skin / (kp * 2 * A_face)
    R_gap = gap / (AIR['k'] * 2 * A_face)
    R_rot = 1.0 / (float(P.get('h_w_m2k', 10.0)) * 2 * math.pi * rs * rs)
    R_ax = R_cax + R_skin + R_gap + R_rot
    R_tot = 1.0 / (1.0 / R_rad + 1.0 / R_ax)
    return dT / R_tot, dict(
        k_winding=round(kw, 3), k_potting=km, k_plate=kp, copper_share=round(phi, 3), coil_ring_share=round(share, 3),
        R_K_W=dict(radial=dict(coil_ring=round(R_ring, 3), plate=round(R_plate, 3), bond=round(R_bond, 3),
                               sink=round(R_sink, 3), total=round(R_rad, 3)),
                   axial=dict(coil=round(R_cax, 3), plate_skin=round(R_skin, 3), gap_air=round(R_gap, 3),
                              rotor_to_air=round(R_rot, 3), total=round(R_ax, 3)),
                   total=round(R_tot, 3)),
        paths='radial (to the finned rim) and axial (across the gap to the rotors) in parallel from the hot spot: '
              'an approximation (the two share the coil interior)',
        h_w_m2k=round(h, 2), h_basis=hb, fins=si, fan=fan)


def sources(path):
    out = {}
    for key in ('potting', 'former', 'bond'):
        if path.get(key):
            out[path[key]] = MATERIALS.get(path[key], {}).get('source', '')
    sm = (path.get('sink') or {}).get('material', 'al-6061')
    out[sm] = MATERIALS.get(sm, {}).get('source', '')
    out['air'] = AIR['source']
    return out
