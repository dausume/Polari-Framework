"""
@module tolerancing.tolerancing_gdt11_seed

arc gdt, gdt-11: one ESTIMATE row (Dustin 2026-12-18: "attempt to find specs for what drawn stuff like that should
have as tolerances and make a guess"). basis 'knob': capability_tolerance never applies a knob, so this row changes no
verdict and no stack; only gdt-position-estimate reads it, and labels its result an estimate.

What was looked for and found (2026-12-18):
- a spec for the hole itself: IS 1821:1987 (= ISO 273) gives the clearance hole of each series and, for information,
  its tolerance field (fine H12, medium H13, coarse H14). Already held; used by the estimate.
- an openly licensed MEASURED hole-position capability for desktop material extrusion: not found. Guerrero-Vacas et
  al., J. Manuf. Mater. Process. 10(8) 265 (2026), doi:10.3390/jmmp10080265 (MDPI, CC BY per the journal) measure
  GD&T conformity of PLA parts and report coaxiality of two cylinders from 258.50 to 865.00 um in their worst
  half-scale, 80 mm/s conditions - a location-type error that includes form, not a hole pattern's position. One data
  set with pin / hole centre positions on FDM parts exists but is CC BY-NC-ND, so it is not used or stored here. The
  NIST test artifact paper (public domain) reports position on a metal powder-bed machine, not material extrusion.
So the +/- 0.1 mm below is a guess, not a citation: half the cited +/- 0.2 mm SIZE tolerance, on the reasoning that a
hole's size error on a print comes mostly from how the perimeter is laid (the hole closes up) while its centre is
set by the motion system. It is to be replaced by a coupon measured on the printer.
"""
SEED_GDT11_CAPABILITIES = [
    dict(name='process:fdm-print:position', display_name='FDM print: hole-centre accuracy per axis (ESTIMATE)',
         process='process:fdm-print:position', machine_ref='', it_grade=0, plus_minus_mm='0.1', basis='knob',
         evidence_ref='estimate gdt-11, not measured and not cited: see tolerancing_gdt11_seed (no openly licensed '
                      'measured hole-position capability for material extrusion was found on 2026-12-18)',
         is_prior=True, provenance_id='gdt-11',
         notes='A guess asked for by Dustin 2026-12-18. Replace with a measured row from a printed hole-pattern '
               'coupon; a measured or cited row with this name overrides it.'),
]
