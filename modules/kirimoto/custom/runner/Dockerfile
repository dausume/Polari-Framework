# Kiri:Moto that slices with no person and no screen: the built Kiri:Moto image, plus what its bundled browser engine
# (Electron, already in node_modules) needs to run headless, plus the script that drives upstream's engine API.
# Built by kirimoto.custom.build_image.runner_build_command(); used by printing_suite.custom.slicers.
ARG KIRIMOTO_IMAGE
FROM ${KIRIMOTO_IMAGE}
RUN apt-get -y update && apt-get -y install --no-install-recommends \
      libglib2.0-0 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdbus-1-3 libcairo2 libgtk-3-0 libpango-1.0-0 \
      libx11-6 libxcomposite1 libxdamage1 libxext6 libxfixes3 libxrandr2 libgbm1 libxcb1 libxkbcommon0 libasound2 libatspi2.0-0 \
      xvfb xauth \
    && rm -rf /var/lib/apt/lists/*
COPY kiri_run.js /opt/polari/kiri_run.js
