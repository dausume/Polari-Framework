"""
@module motors.custom.axf_srm_waveform

Arc mrg (mrg-3b): the SRM current-waveform simulation, the successor named by the card's flat-topped-current edge.

Model:
- FLUX LINKAGE vs rotor angle: psi(theta, i) = psi_u(i) + (psi_a(i) - psi_u(i)) f(theta) from the FEM aligned and
  unaligned curves. f is the classical idealised overlap profile (a trapezoid): it ramps 0 -> 1 linearly while a
  rotor segment slides under a tooth (over beta_s), stays 1 while fully overlapped (beta_r - beta_s) and 0 in the
  unaligned region. Fringing rounds the corners in a real machine (it is not modelled: intermediate-position FEM
  is a gap). Co-energy W'(theta, i) has the same form, so torque T = (W'_a(i) - W'_u(i)) f'(theta).
- DRIVE: asymmetric half bridge, +V_bus to magnetise, -V_bus after turn-off until the flux is zero (no switch or
  diode drops). While on, the current is held at I_ref (an AVERAGE model of hysteresis chopping: the regulator
  needs no more than +V_bus; ripple not resolved).
- RATING: per speed, turn-on / turn-off angles are searched and I_ref is set so the RMS copper loss of all phases
  equals the allowed loss (the card's thermal rating, lumped or network). Average torque is m x one phase's.
- Energy check: over a cycle, electrical energy in = copper loss + mechanical work (stored energy returns to 0).
"""
import math

import numpy as np


def overlap_profile(beta_s, beta_r, nr):
    """f(phi), f'(phi) over one rotor pole pitch, phi = rotor angle from ALIGNED (rad), phi in (-pitch/2, pitch/2]."""
    pitch = 2 * math.pi / nr
    flat = (beta_r - beta_s) / 2            # half of the fully-overlapped flat
    ramp = beta_s

    def f(phi):
        a = np.abs((np.asarray(phi, float) + pitch / 2) % pitch - pitch / 2)
        return np.clip((flat + ramp - a) / ramp, 0.0, 1.0)

    def df(phi):
        p = (np.asarray(phi, float) + pitch / 2) % pitch - pitch / 2
        a = np.abs(p)
        inside = (a > flat) & (a < flat + ramp)
        return np.where(inside, -np.sign(p) / ramp, 0.0)
    return f, df, dict(pitch=pitch, flat_half=flat, ramp=ramp)


class FluxModel:
    def __init__(self, currents, psi_a, psi_u, beta_s, beta_r, nr, n_grid=240):
        i = np.asarray(currents, float)
        self.i_max = float(i[-1])
        self.ig = np.linspace(0.0, self.i_max, n_grid)
        self.pa = np.interp(self.ig, i, psi_a)
        self.pu = np.interp(self.ig, i, psi_u)
        # co-energy W'(i) = integral psi di (trapezoid on the fine grid of the piecewise-linear psi)
        self.wa = np.concatenate([[0.0], np.cumsum(0.5 * (self.pa[1:] + self.pa[:-1]) * np.diff(self.ig))])
        self.wu = np.concatenate([[0.0], np.cumsum(0.5 * (self.pu[1:] + self.pu[:-1]) * np.diff(self.ig))])
        self.f, self.df, self.geo = overlap_profile(beta_s, beta_r, nr)
        self.nr = nr

    def psi(self, phi, i):
        fv = float(self.f(phi))
        return float(np.interp(i, self.ig, self.pu + (self.pa - self.pu) * fv))

    def current(self, phi, psi):
        fv = float(self.f(phi))
        return float(np.interp(psi, self.pu + (self.pa - self.pu) * fv, self.ig))

    def torque(self, phi, i):
        dw = float(np.interp(i, self.ig, self.wa - self.wu))
        return dw * float(self.df(phi))


def simulate(model, R, V, omega, i_ref, phi_on, phi_off, steps=720, cycles=3):
    """One phase over `cycles` rotor pole pitches at speed omega (rad/s, mechanical); the last cycle is reported.
    phi = rotor angle from aligned (rad, mechanical); conduction from phi_on to phi_off (phi_on < phi_off <= ~0 for
    motoring). Returns mean torque of ONE phase, mean i^2, energies of the last cycle, peak current."""
    pitch = model.geo['pitch']
    dphi = pitch / steps
    dt = dphi / omega
    psi = 0.0
    out = None
    span = (phi_off - phi_on) % pitch
    for c in range(cycles):
        T_sum = i2_sum = e_in = e_cu = w_mech = 0.0
        i_pk = 0.0
        for k in range(steps):
            phi = -pitch / 2 + (k + 0.5) * dphi
            on = ((phi - phi_on) % pitch) < span
            i = model.current(phi, psi) if psi > 0 else 0.0
            if on:
                target = model.psi(phi, i_ref)
                v = V
                dpsi = (v - R * i) * dt
                if psi + dpsi >= target:          # the regulator holds I_ref (needs <= +V: checked by the branch)
                    v = max((target - psi) / dt + R * i, -V)
                    dpsi = (v - R * i) * dt
            else:
                v = -V if psi > 0 else 0.0
                dpsi = (v - R * i) * dt
                if psi + dpsi < 0:
                    dpsi = -psi
                    v = dpsi / dt + R * i
            psi_new = psi + dpsi
            i_new = model.current(phi + dphi / 2, psi_new) if psi_new > 0 else 0.0
            im = 0.5 * (i + i_new)
            T = model.torque(phi, im)
            T_sum += T
            i2_sum += im * im
            e_in += v * im * dt
            e_cu += R * im * im * dt
            w_mech += T * dphi
            i_pk = max(i_pk, im)
            psi = psi_new
        out = dict(T_mean=T_sum / steps, i2_mean=i2_sum / steps, e_in=e_in, e_cu=e_cu, w_mech=w_mech, i_peak=i_pk,
                   psi_end=psi)
    return out


def rate_at_speed(model, R, V, omega, m, p_allow, i_cap, angles=None, steps=360):
    """Best mean torque at this speed with all-phase RMS copper loss = p_allow (and I_ref <= i_cap)."""
    pitch = model.geo['pitch']
    ramp_start = -(model.geo['flat_half'] + model.geo['ramp'])
    best = None
    if angles is None:
        ons = [ramp_start - a for a in np.radians([0, 4, 8, 12, 18, 26])]
        dwells = np.radians([20, 26, 30, 34, 40])
        angles = [(on, on + d) for on in ons for d in dwells if on + d < pitch / 2]
    for (on, off) in angles:
        lo, hi = 0.0, i_cap
        res_hi = simulate(model, R, V, omega, hi, on, off, steps=steps, cycles=2)
        if m * R * res_hi['i2_mean'] <= p_allow:
            res, iref = res_hi, hi
        else:
            res, iref = None, 0.0
            for _ in range(7):
                mid = 0.5 * (lo + hi)
                r_ = simulate(model, R, V, omega, mid, on, off, steps=steps, cycles=2)
                if m * R * r_['i2_mean'] <= p_allow:
                    lo, res, iref = mid, r_, mid
                else:
                    hi = mid
        if res is None:
            continue
        T = m * res['T_mean']
        if best is None or T > best['torque_nm']:
            best = dict(torque_nm=T, i_ref_a=iref, phi_on_deg=math.degrees(on), phi_off_deg=math.degrees(off),
                        loss_w=m * R * res['i2_mean'], i_peak_a=res['i_peak'],
                        energy_balance=(res['e_in'] - res['e_cu'] - res['w_mech']) / max(abs(res['e_in']), 1e-12))
    return best
