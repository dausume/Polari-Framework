"""Analytic spool-disc model (David Malawey spool_v1 discs 54/60/84) - every dimension a named knob,
no fitted constant. Volume by exact radial intervals integrated over (theta, z).

Knobs (mm): R outer radius (the only size driver), T thickness, t wall (one constraint used 4 ways),
r_b bore, r_k key face, key_half_deg flank ray, rho_f key fillets, c_o / c_bb / c_bt chamfers,
rho_g wire-groove radius (axis on the top face), n_g grooves, groove phase.
"""
import math

KNOBS = dict(T=5.0, t=3.0, r_b=16.35, r_k=13.35, key_half_deg=20.0, rho_f=1.5, n_keys=3, key_phase_deg=90.0,
             c_o=0.6, c_bb=0.6, c_bt=0.8, rho_g=1.0, n_g=6, groove_phase_deg=30.0)


def derived(R, k=KNOBS):
    """The constraint chain: every secondary dimension written from knobs."""
    t, T = k['t'], k['T']
    d_c = (k['r_b'] + k['r_k']) / 2                              # fillet centres sit mid-key: 14.85
    return dict(
        recess_depth=T - t,                                       # floor under the recess = t
        recess_r_in_0=k['r_b'] + t,                               # hub wall = t
        recess_r_out_0=R - t,                                     # rim wall = t
        flank_slope=1.0,                                          # 45 deg recess flanks
        rib_radius=k['rho_g'] + t,                                # wall under every groove = t
        fillet_centre_r=d_c,
        fillet_offset_deg=math.degrees(math.asin(k['rho_f'] / d_c)),  # 5.80 deg: flank ray tangent to both fillets
        key_height=k['r_b'] - k['r_k'],                           # = 2 rho_f: flank is two tangent arcs, no straight
    )


def bore_radius(phi_deg, k=KNOBS):
    """Keyed bore boundary r(phi), phi = angle from the nearest key centre."""
    d = (k['r_b'] + k['r_k']) / 2
    rho = k['rho_f']
    off = math.degrees(math.asin(rho / d))
    a1 = k['key_half_deg'] - off                                  # convex fillet centre angle
    a2 = k['key_half_deg'] + off                                  # concave fillet centre angle
    phi = abs(phi_deg)
    if phi <= a1:
        return k['r_k']
    if phi <= k['key_half_deg']:
        a = math.radians(phi - a1)
        return d * math.cos(a) - math.sqrt(max(0.0, rho * rho - (d * math.sin(a)) ** 2))
    if phi <= a2:
        b = math.radians(a2 - phi)
        return d * math.cos(b) + math.sqrt(max(0.0, rho * rho - (d * math.sin(b)) ** 2))
    return k['r_b']


def _wrap(a, period):
    return (a + period / 2) % period - period / 2


def _sub(intervals, lo, hi):
    out = []
    for a, b in intervals:
        if hi <= a or lo >= b:
            out.append((a, b))
            continue
        if a < lo:
            out.append((a, lo))
        if hi < b:
            out.append((hi, b))
    return out


def _add(intervals, lo, hi, clip):
    """union with [lo,hi] clipped to the base interval clip."""
    lo, hi = max(lo, clip[0]), min(hi, clip[1])
    if hi <= lo:
        return intervals
    pts = sorted(intervals + [(lo, hi)])
    out = [pts[0]]
    for a, b in pts[1:]:
        if a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def radial_material(R, theta_deg, z, k=KNOBS):
    T, t = k['T'], k['t']
    dz = derived(R, k)
    r_out = R - max(0.0, k['c_o'] - z, z - (T - k['c_o']))
    phi_k = _wrap(theta_deg - k['key_phase_deg'], 360 / k['n_keys'])
    r_in = bore_radius(phi_k, k) + max(0.0, k['c_bb'] - z, z - (T - k['c_bt']))
    base = (r_in, r_out)
    mat = [base]
    dg = math.radians(_wrap(theta_deg - k['groove_phase_deg'], 360 / k['n_g']))
    s = abs(math.sin(dg))
    near = abs(dg) < math.pi / 2
    if z < dz['recess_depth']:                                    # recess, 45 deg flanks
        lo, hi = dz['recess_r_in_0'] + z, dz['recess_r_out_0'] - z
        mat = _sub(mat, lo, hi)
        h2 = dz['rib_radius'] ** 2 - (T - z) ** 2                 # rib = cylinder rho_g + t about the groove axis
        if near and h2 > 0:
            rmax = math.sqrt(h2) / s if s > 1e-12 else 1e9
            mat = _add(mat, lo, min(hi, rmax), (lo, hi))
    h2 = k['rho_g'] ** 2 - (T - z) ** 2                           # wire groove, axis on the top face, r >= r_b
    if near and h2 > 0:
        rmax = math.sqrt(h2) / s if s > 1e-12 else 1e9
        mat = _sub(mat, k['r_b'], rmax)
    return mat


def volume(R, k=KNOBS, n_theta=2400, n_z=400):
    """Integrate over one symmetry sector (lcm of keys and grooves = 120 deg here) and multiply."""
    sector = 360 / math.gcd(int(k['n_keys']), int(k['n_g']))
    dth, dzz = sector / n_theta, k['T'] / n_z
    v = 0.0
    for i in range(n_theta):
        th = (i + 0.5) * dth
        for j in range(n_z):
            z = (j + 0.5) * dzz
            v += sum((b * b - a * a) / 2 for a, b in radial_material(R, th, z, k))
    return v * math.radians(dth) * dzz * (360 / sector)


if __name__ == '__main__':
    print('derived(R=27):', {k: round(v, 3) for k, v in derived(27).items()})
    for R, ref in ((27, 6866.2), (30, 8657.9), (42, 17513.4)):
        v = volume(R)
        print('D=%d  model V=%.1f  mesh V=%.1f  err %+.3f%%' % (2 * R, v, ref, 100 * (v / ref - 1)))
