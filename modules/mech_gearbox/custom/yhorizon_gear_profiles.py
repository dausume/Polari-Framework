"""
@module mech_gearbox.custom.yhorizon_gear_profiles

Measured tooth profiles of the YHorizon-JM planetary gears (arc mdu, mdu-2): [radius mm, arc thickness mm] of one tooth.
Source: YHorizon-Robot/YHorizon-JM @ f201eae4 (CERN-OHL-S-2.0 hardware); measurements, nothing copied.
- JM1: the vector outlines of the three gear drawings mechanical/JM1/gears/*.pdf (scale 5:1 sun, 2:1 planet and ring).
  They match an involute with the stated shift: 0.905 mm at the sun pitch radius (0.924 computed), 0.621 mm at the
  planet's (0.647 computed). The kit assembly STEP draws UNSHIFTED gears 6 mm wide; the drawings are what is cut.
- JM2: circle sections of the gear STEP files at mid-face.

@consumers mech_gearbox.mech_gearbox_seed (SEED_GEARBOXES stages_json)
"""
JM1_STAGE_1 = {
    'sun': {'tip_radius_mm': 3.72, 'r_t_mm': [
        [2.55, 1.16], [2.65, 0.951], [2.75, 0.927], [2.85, 0.927], [2.95, 0.921], [3.05, 0.878],
        [3.15, 0.805], [3.25, 0.714], [3.35, 0.615], [3.45, 0.504], [3.55, 0.363], [3.65, 0.214]]},
    'planet': {'tip_radius_mm': 9.28, 'r_t_mm': [
        [8.2, 1.046], [8.3, 0.918], [8.4, 0.861], [8.5, 0.831], [8.6, 0.806], [8.7, 0.777], [8.8, 0.737],
        [8.9, 0.683], [9, 0.621], [9.1, 0.546], [9.2, 0.464]]},
    'ring': {'tip_radius_mm': 20.38, 'r_t_mm': [
        [20.4, 0.516], [20.5, 0.578], [20.6, 0.641], [20.7, 0.706], [20.8, 0.769], [20.9, 0.839], [21, 0.916],
        [21.1, 0.998], [21.2, 1.086], [21.3, 1.189]]},
}

JM2_STAGE_1 = {
    'sun': {'tip_radius_mm': 4, 'r_t_mm': [
        [2.9, 1.009], [3, 0.855], [3.1, 0.817], [3.2, 0.824], [3.3, 0.837], [3.4, 0.824], [3.5, 0.784],
        [3.6, 0.724], [3.7, 0.646], [3.8, 0.553], [3.9, 0.444]]},
    'planet': {'tip_radius_mm': 4.5, 'r_t_mm': [
        [3.4, 1.036], [3.5, 0.872], [3.6, 0.835], [3.7, 0.843], [3.8, 0.85], [3.9, 0.828], [4, 0.784],
        [4.1, 0.723], [4.2, 0.646], [4.3, 0.554], [4.4, 0.449], [4.5, 0.331]]},
    'ring': {'tip_radius_mm': 11, 'r_t_mm': [
        [11, 0.473], [11.1, 0.52], [11.2, 0.576], [11.3, 0.639], [11.4, 0.709], [11.5, 0.785], [11.6, 0.868],
        [11.7, 0.956], [11.8, 1.05], [11.9, 1.149], [12, 1.254], [12.1, 1.363]]},
}

JM2_STAGE_2 = {
    'sun': {'tip_radius_mm': 5.1, 'r_t_mm': [
        [3.79, 1.206], [3.89, 1.04], [3.99, 0.989], [4.09, 0.99], [4.19, 1.006], [4.29, 1.01], [4.39, 0.987],
        [4.49, 0.945], [4.59, 0.888], [4.69, 0.816], [4.79, 0.731], [4.89, 0.634], [4.99, 0.525]]},
    'planet': {'tip_radius_mm': 14.1, 'r_t_mm': [
        [12.79, 1.466], [12.89, 1.275], [12.99, 1.206], [13.09, 1.165], [13.19, 1.12], [13.29, 1.069],
        [13.39, 1.012], [13.49, 0.949], [13.59, 0.881], [13.69, 0.808], [13.79, 0.731], [13.89, 0.648],
        [13.99, 0.562]]},
    'ring': {'tip_radius_mm': 30.84, 'r_t_mm': [
        [30.84, 0.493], [30.94, 0.554], [31.04, 0.618], [31.14, 0.684], [31.24, 0.753], [31.34, 0.824],
        [31.44, 0.897], [31.54, 0.973], [31.64, 1.051], [31.74, 1.131], [31.84, 1.213], [31.94, 1.297],
        [32.04, 1.383], [32.14, 1.471], [32.24, 1.561]]},
}
