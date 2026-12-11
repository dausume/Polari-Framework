"""
@module materialsScience.element_availability_seed

Seed rows of the element availability metrics and the scorecard knob (D-orl-25, Dustin 2026-12-10).

Crustal abundance: all 92 elements with a value in the "Abundance (ppm)" column of Wikipedia's "Abundance of elements in
Earth's crust" (revision 1389721172, read 2026-12-10). That column cites the CRC Handbook of Chemistry and Physics, 97th
edition (2016-2017), sec. 14 p. 17, "Abundance of Elements in the Earth's Crust and in the Sea". Values are copied as
printed; the CRC book itself was not opened. Pu and Np have no value there and get no row.

Geographic concentration: no rows yet. The USGS Mineral Commodity Summaries PDFs refuse automated fetches (HTTP 403,
2026-12-10), so those values wait for downloaded copies or another cited source. Until then the scorecard reports the
term as missing and grades provisional.
"""
import json

from materialsScience.element_availability import METRIC_KINDS  # noqa: F401

PROV = 'orl-card'
WHEN = '2026-12-10'
CRC_SOURCE = ('CRC Handbook of Chemistry and Physics, 97th ed. (2016-2017), sec. 14 p. 17, "Abundance of Elements in the '
              "Earth's Crust and in the Sea\", read through Wikipedia \"Abundance of elements in Earth's crust\" (revision "
              '1389721172)')
CRC_URL = 'https://en.wikipedia.org/wiki/Abundance_of_elements_in_Earth%27s_crust'

_CRC_PPM = """
O,461000
Si,282000
Al,82300
Fe,56300
Ca,41500
Na,23600
Mg,23300
K,20900
Ti,5650
H,1400
P,1050
Mn,950
F,585
Ba,425
Sr,370
S,350
C,200
Zr,165
Cl,145
V,120
Cr,102
Rb,90
Ni,84
Zn,70
Ce,66.5
Cu,60
Nd,41.5
La,39
Y,33
Co,25
Sc,22
Li,20
Nb,20
N,19
Ga,19
Pb,14
B,10
Th,9.6
Pr,9.2
Sm,7.05
Gd,6.2
Dy,5.2
Er,3.5
Ar,3.5
Yb,3.2
Hf,3.0
Cs,3.0
Be,2.8
U,2.7
Br,2.4
Sn,2.3
Ta,2.0
Eu,2.0
As,1.8
Ge,1.5
Ho,1.3
W,1.25
Mo,1.2
Tb,1.2
Tl,0.85
Lu,0.8
Tm,0.52
I,0.45
In,0.25
Sb,0.2
Cd,0.15
Hg,0.085
Ag,0.075
Se,0.05
Pd,0.015
Bi,0.0085
He,0.008
Ne,0.005
Pt,0.005
Au,0.004
Os,0.0015
Te,0.001
Ru,0.001
Ir,0.001
Rh,0.001
Re,0.0007
Kr,0.0001
Xe,3e-5
Pa,1.4e-6
Ra,9e-7
Ac,5.5e-10
Po,2e-10
Rn,4e-13
Tc,3e-15
Pm,2e-23
Fr,1e-24
At,3e-27
"""


def _abundance_rows():
    out = []
    for line in _CRC_PPM.strip().splitlines():
        sym, ppm = line.split(',')
        out.append(dict(name='metric:%s:crustal-abundance' % sym, symbol=sym, kind='crustal-abundance', value=float(ppm),
                        unit='ppm', reservoir='continental crust', basis='cited', source=CRC_SOURCE, source_url=CRC_URL,
                        edition='CRC Handbook 97th edition', year=2016, retrieved=WHEN, is_prior=False,
                        provenance_id=PROV, notes=''))
    return out


SEED_ELEMENT_METRICS = _abundance_rows()

#: the scorecard knob. Ruled: the 30 ppm pseudo-abundant cutoff. Everything else is a PROPOSAL until Dustin sets it.
SEED_LOCALIZABILITY_WEIGHTS = [dict(
    name='default',
    weights_json=json.dumps({'crustal-abundance': 0.7, 'geographic-concentration': 0.3}),
    params_json=json.dumps({'abundant_min_ppm': 1000, 'pseudo_abundant_max_ppm': 30, 'rare_max_ppm': 5, 'floor_ppm': 1, 'saturate_ppm': 10000,
                            'element_aggregate': 'weakest', 'min_mass_pct_counted': 0.0}),
    status_json=json.dumps({'pseudo_abundant_max_ppm': 'ruled 2026-12-10 (D-orl-25)',
                            'abundant_min_ppm': 'ruled 2026-12-10 (D-orl-28)', 'rare_max_ppm': 'ruled 2026-12-10 (D-orl-28)',
                            'crustal-abundance': 'proposed', 'geographic-concentration': 'proposed',
                            'floor_ppm': 'proposed', 'saturate_ppm': 'proposed', 'element_aggregate': 'proposed',
                            'min_mass_pct_counted': 'proposed'}),
    basis='ruling', source='Dustin 2026-12-10: "Let\'s define 30 or below as the cut-off for pseudo-abundant" (D-orl-25); '
                           'weights and scale parameters proposed, not ruled',
    is_prior=True, provenance_id=PROV, notes='abundance score: log scale, floor_ppm -> 0, the cutoff -> 0.5, '
                                             'saturate_ppm -> 1; concentration score = 1 - HHI')]
