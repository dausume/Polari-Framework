# PrusaSlicer as Debian ships it, for command-line slicing (no window is ever opened).
# A separate program in its own container: Polari sends it a model and a config and reads the file it writes
# (AGPL-3.0-or-later; nothing of it is linked or copied into Polari — AI-Notes/evaluations/PRINTER_STACK_GATE.md).
# Built by kirimoto.custom.build_image.prusaslicer_build_command(); used by printing_suite.custom.slicers.
FROM debian:trixie-slim
ARG PRUSASLICER_VERSION
RUN apt-get -y update && apt-get -y install --no-install-recommends "prusa-slicer=${PRUSASLICER_VERSION}*" \
    && rm -rf /var/lib/apt/lists/* \
    && prusa-slicer --help >/dev/null && test -f /usr/share/PrusaSlicer/profiles/PrusaResearch.ini
