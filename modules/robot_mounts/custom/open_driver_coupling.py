"""
@module robot_mounts.custom.open_driver_coupling

THE CLUTCH OF OUR SCREWDRIVER, A MAGNETIC ONE: two flat discs of ferrite magnets facing each other over an air gap, between the motor's shaft and the FIRST sun. They turn together up to a pull-out torque; above it the magnets slip past each other and the heavy rotors are cut off from the screw.
Why there and not before the spindle: behind 384 : 1 a clutch must hold 39 N m, before the gears a tenth of one; and the front of the tool stays free for the rods of offset_head_guard. The magnets do not touch; the limit does not drift with use, but falls as they get warm.
AS IT FITS THE DRAWN GEARBOX (econ, 2027-01-02): the motor's shaft end, 5 across, runs on through disc 2 into the first sun, both turn on it as on a plain bush while it slips. A thrust washer 0.8 thick between the discs sets the gap and takes their pull, so no bearing sees it. Its friction (washer_nm) damps the discs' swinging on the magnets' spring: of 36 long runs with the weakest to strongest magnets 5 slipped without it, 2 with (open_driver_seat); those 2 at 80 degrees, where the control must ask less (command_most).

  shear(...)     the greatest mean shear stress between the discs, flat (unrolled) at the middle radius: magnets of depth h on iron, air gap, pole length. Derived here: scalar potential between two iron planes, first harmonic
  field_check(...)  the same by finite differences on a grid, ALL harmonics, nothing of the formula used
  pull_nm(...)   over the ring of magnets; ends_share: what the real, round, short coupling has of the flat one
  spread(...)    least and most pull-out torque over temperature and the magnets' tolerance
  pull_n, long_mm, kg, inertia   what the bearings, the case and the control get from it
NOT here: losses while slipping, demagnetising when very cold, bursting, grease and wear of the washer. NOT checked against a measured coupling: the paper found (Lubin, Mezani, Rezzoug 2012) could not be read.
mm, N m, T, degrees C; pure.
"""
import math

MU0 = 4e-7 * math.pi
#: Br of sintered hexaferrite as in Polari's magnet row (opt-sintered-hexaferrite), at 20 degrees; change with warmth, percent per degree (makers' data sheets); tolerance of Br ASSUMED from the width of a grade
BR, BR_PER_K, BR_TOL = 0.39, -0.002, 0.03
#: as drawn for the two-motor block: discs in the space the motor's shaft leaves. arc: share of a pole that is magnet. ends_share ASSUMED. Between 10 and 80 degrees: the front cap of a motor block at full work without end stands some 50 over the room (econ)
DISC = dict(r_out=17.0, r_in=8.0, magnet_mm=2.0, gap_mm=0.8, pairs=4, arc=0.9, iron_mm=1.0)
ENDS_SHARE = 0.8


def shear(magnet_mm, gap_mm, pole_mm, arc, br):
    """Pa. Each magnet layer counts as a sheet of magnetic charge on its face; its other face lies on iron. k: of the first harmonic along the discs"""
    k = math.pi / pole_mm
    m = 4.0 / math.pi * br / MU0 * math.sin(arc * math.pi / 2.0)
    return MU0 * m * m / 2.0 * math.sinh(k * magnet_mm) ** 2 / math.sinh(k * (2.0 * magnet_mm + gap_mm))


def attract(magnet_mm, gap_mm, pole_mm, arc, br):
    """Pa pulling the discs together when they stand face to face (north to south), first harmonic"""
    k = math.pi / pole_mm
    m = 4.0 / math.pi * br / MU0 * math.sin(arc * math.pi / 2.0)
    h, full = magnet_mm, 2.0 * magnet_mm + gap_mm
    # field in the middle of the gap, both sheets
    b = MU0 * 2.0 * m * math.sinh(k * h) * math.cosh(k * full / 2.0) / math.sinh(k * full)
    return b * b / 4.0 / MU0


def field_check(magnet_mm, gap_mm, pole_mm, arc, br, n=60):
    """one period (two poles) on a square grid, the discs half a pole apart; potential by Fourier along x and a tridiagonal solve across; stress in the middle of the gap"""
    import numpy as np
    d = pole_mm / n
    ny = int(round((2 * magnet_mm + gap_mm) / d))
    d_y, x = (2 * magnet_mm + gap_mm) / ny, (np.arange(2 * n) + 0.5) * d
    wave = lambda s: np.where(np.abs(((x - s) % (2 * pole_mm)) - pole_mm / 2) < arc * pole_mm / 2, 1.0, np.where(np.abs(((x - s) % (2 * pole_mm)) - 1.5 * pole_mm) < arc * pole_mm / 2, -1.0, 0.0)) * br / MU0
    y = (np.arange(ny + 1)) * d_y
    low = np.clip((magnet_mm - (y[:-1])) / d_y, 0, 1)                 # share of each cell between grid lines that is magnet
    up = low[::-1]
    my = low[:, None] * wave(0.0)[None] + up[:, None] * wave(pole_mm / 2.0)[None]
    rho = np.fft.rfft((my[1:] - my[:-1]) / d_y, axis=1)               # div M at the inner lines
    kx = (2.0 - 2.0 * np.cos(2 * np.pi * np.arange(n + 1) / (2 * n))) / d ** 2
    phi = np.zeros((ny + 1, n + 1), complex)
    a = np.diag(np.full(ny - 1, -2.0 / d_y ** 2)) + np.diag(np.full(ny - 2, 1.0 / d_y ** 2), 1) + np.diag(np.full(ny - 2, 1.0 / d_y ** 2), -1)
    for j in range(1, n + 1):
        phi[1:-1, j] = np.linalg.solve(a - kx[j] * np.eye(ny - 1), rho[:, j])
    p = np.fft.irfft(phi, 2 * n, axis=1)
    j = ny // 2
    hx = -(np.roll(p[j], -1) - np.roll(p[j], 1)) / (2 * d)
    hy = -(p[j + 1] - p[j - 1]) / (2 * d_y)
    return abs(float(np.mean(MU0 * hx * hy)))


def pull_nm(c=None, br=BR, ends_share=ENDS_SHARE):
    c = dict(DISC, **(c or {}))
    pole = math.pi * (c['r_out'] + c['r_in']) / 2.0 / c['pairs']
    return ends_share * shear(c['magnet_mm'], c['gap_mm'], pole, c['arc'], br) * 2.0 * math.pi / 3.0 * (c['r_out'] ** 3 - c['r_in'] ** 3) * 1e-9


def pull_n(c=None, br=BR):
    c = dict(DISC, **(c or {}))
    pole = math.pi * (c['r_out'] + c['r_in']) / 2.0 / c['pairs']
    return attract(c['magnet_mm'], c['gap_mm'], pole, c['arc'], br) * math.pi * (c['r_out'] ** 2 - c['r_in'] ** 2) * 1e-6


def spread(cold, warm, c=None, ends_share=ENDS_SHARE):
    at = lambda t, s: BR * (1.0 + BR_PER_K * (t - 20.0)) * (1.0 + s * BR_TOL)
    return pull_nm(c, at(warm, -1), ends_share), pull_nm(c, at(cold, 1), ends_share)


def command_most(cap_c, peak_nm, spare=1.1, c=None, lag_c=10.0):
    """share of full torque the control may ask with the cap at cap_c degrees, so that the weakest magnets still hold the motor's peak `spare` times; half the washer's drag counted. The sensor sits in the cap's rim, not at the magnets: they may be lag_c warmer, ASSUMED"""
    return min(1.0, (spread(cap_c + lag_c, cap_c + lag_c, c)[0] + washer_nm(c) / 2.0) / (spare * peak_nm))


def washer_nm(c=None, friction=0.1, mid_r=3.5):
    """the washer's own drag, on top of the magnets' torque; friction ASSUMED"""
    return pull_n(c) * friction * mid_r / 1000.0


def long_mm(c=None):
    c = dict(DISC, **(c or {}))
    return 2.0 * (c['magnet_mm'] + c['iron_mm']) + c['gap_mm']


def kg(c=None):
    c = dict(DISC, **(c or {}))
    ring = math.pi * (c['r_out'] ** 2 - c['r_in'] ** 2)
    return 2e-6 * (ring * c['arc'] * c['magnet_mm'] * 4.9 + math.pi * c['r_out'] ** 2 * c['iron_mm'] * 7.85)


def inertia(c=None):
    """of ONE disc, kg m2: what stays behind the coupling with the screw"""
    c = dict(DISC, **(c or {}))
    return math.pi / 2.0 * ((c['r_out'] ** 4 - c['r_in'] ** 4) * c['magnet_mm'] * 4.9e-6 * c['arc'] + c['r_out'] ** 4 * c['iron_mm'] * 7.85e-6) * 1e-6
