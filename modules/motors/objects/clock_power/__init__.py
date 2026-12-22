"""
@module motors.objects.clock_power

The clock power rows of motors (arc cjg, Dustin 2026-12-22: "how long they would last using the 3.5 volt batteries
directly" and "solved for using normal electronics without needing a microcontroller"), one class per file:
ClockCellDefinition (a cell, every value cited) and ClockDriverCircuitDefinition (the discrete-logic drive).
"""
from motors.objects.clock_power.ClockCellDefinition import ClockCellDefinition  # noqa: F401
from motors.objects.clock_power.ClockDriverCircuitDefinition import ClockDriverCircuitDefinition  # noqa: F401
