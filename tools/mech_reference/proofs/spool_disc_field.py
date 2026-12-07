"""Spool disc as an implicit inside-field (Polari mathshapes style: solid where the predicate holds),
every dimension a knob or derived from one. Volume by a polar grid integral (r dr dtheta dz).

The recess rule that the profile slices showed: a pocket whose ceiling is c = min(T - t, T - sqrt((rho_g+t)^2 - d^2))
(d = distance from the nearest wire-groove axis) and whose side flanks are 45 deg chamfers measured from that local
ceiling: void where z < c - max(0, r_top_in - r, r - r_top_out), r_top_in = r_b + T, r_top_out = R - T.
"""
import math
import numpy as np

from spool_disc_model import KNOBS, bore_radius, _wrap


def inside(R, th, r, z, k=KNOBS):
    """th (deg), r, z arrays (broadcast). True where material."""
    T, t = k['T'], k['t']
    out_r = R - np.maximum(0, np.maximum(k['c_o'] - z, z - (T - k['c_o'])))
    phik = np.vectorize(lambda a: bore_radius(_wrap(a, 360 / k['n_keys']), k))(th - k['key_phase_deg'])
    in_r = phik + np.maximum(0, np.maximum(k['c_bb'] - z, z - (T - k['c_bt'])))
    m = (r >= in_r) & (r <= out_r)
    dg = np.radians((th - k['groove_phase_deg'] + 180 / k['n_g']) % (360 / k['n_g']) - 180 / k['n_g'])
    d = np.abs(r * np.sin(dg))                                    # distance to the groove axis line in plan
    groove = (d * d + (T - z) ** 2 < k['rho_g'] ** 2) & (r >= k['r_b']) & (np.cos(dg) > 0)
    rib_c = T - np.sqrt(np.clip((k['rho_g'] + t) ** 2 - d * d, 0, None))
    ceil = np.where(d < k['rho_g'] + t, np.minimum(T - t, rib_c), T - t)
    flank = np.maximum(0, np.maximum(k['r_b'] + T - r, r - (R - T)))
    recess = z < ceil - flank
    return m & ~groove & ~recess


def volume(R, k=KNOBS, n_th=720, n_r=1400, n_z=250):
    sector = 120.0
    th = (np.arange(n_th) + .5) * sector / n_th
    r0, r1 = k['r_k'] - .01, R + .01
    r = r0 + (np.arange(n_r) + .5) * (r1 - r0) / n_r
    TH, RR = np.meshgrid(th, r, indexing='ij')
    phik = np.vectorize(lambda a: bore_radius(_wrap(a, 360 / k['n_keys']), k))(TH - k['key_phase_deg'])
    v = 0.0
    for j in range(n_z):
        z = (j + .5) * k['T'] / n_z
        v += (inside_fast(R, TH, RR, z, phik, k) * RR).sum()
    return v * math.radians(sector / n_th) * (r1 - r0) / n_r * k['T'] / n_z * 3


def inside_fast(R, th, r, z, phik, k):
    T, t = k['T'], k['t']
    out_r = R - max(0, k['c_o'] - z, z - (T - k['c_o']))
    in_r = phik + max(0, k['c_bb'] - z, z - (T - k['c_bt']))
    m = (r >= in_r) & (r <= out_r)
    dg = np.radians((th - k['groove_phase_deg'] + 180 / k['n_g']) % (360 / k['n_g']) - 180 / k['n_g'])
    d = np.abs(r * np.sin(dg))
    groove = (d * d + (T - z) ** 2 < k['rho_g'] ** 2) & (r >= k['r_b'])
    rib_c = T - np.sqrt(np.clip((k['rho_g'] + t) ** 2 - d * d, 0, None))
    ceil = np.minimum(T - t, rib_c)
    flank = np.maximum(0, np.maximum(k['r_b'] + T - r, r - (R - T)))
    return m & ~groove & ~(z < ceil - flank)


if __name__ == '__main__':
    for R, ref in ((27, 6866.2), (30, 8657.9), (42, 17513.4)):
        v = volume(R)
        print('D=%d  field V=%.1f  mesh V=%.1f  err %+.3f%%' % (2 * R, v, ref, 100 * (v / ref - 1)))
