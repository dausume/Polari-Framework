"""@module mech_protection.objects.protection._shared - vocabularies of the machine-protection rows (arc mpr).

Dustin 2026-12-11: one-time crush fuses, shear pins and the other machine fault systems in one place. A guard caps
what the protected member sees; a sacrificial guard must also stop the machine once it has gone (a shear pin
disconnects the drive, a crushed fuse shortens; neither stops the motor by itself).
"""
import json

PROV = 'mpr-1'
#: how a guard comes back after a trip
RESETS = ('replace', 'manual', 'auto')
#: what a guard trips on (its quantity's unit is the guard row's `unit`)
TRIPS_ON = ('force', 'torque', 'pressure', 'current', 'temperature', 'position', 'time')
#: how the machine learns a guard tripped and is kept from running:
#:   break-wire      a coded conductor across the sacrificial part, in series in the HARDWARE enable loop
#:   geometry-lock   a spent guard keeps the machine from reaching its working / home position
#:   motion-mismatch commanded vs measured motion compared (firmware: needs watchdog + timeout, firmwarefaults)
#:   contact         an auxiliary contact on the device (breaker aux, switch) wired into the enable loop
#:   inherent        the device itself stops the energy (a fuse or breaker opens; a switch in the loop opens)
DETECTIONS = ('break-wire', 'geometry-lock', 'motion-mismatch', 'contact', 'inherent', 'none')
GUARD_STATES = ('intact', 'tripped', 'replaced', 'unknown')
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')


def loads(text, default):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
