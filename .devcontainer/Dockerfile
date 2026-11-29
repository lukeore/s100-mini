# Development and simulation tools for the S100-Mini firmware (.devcontainer/README.md).
# Build context is the repository root; .dockerignore sends only the files copied below.
#
#   micropython   MicroPython unix port, built from the release tag
#   ironplcc      IronPLC compiler and VM, release binaries checked against their SHA-256
#   pip           mpremote and mpy-cross from firmware/requirements.txt
#
# Change a version here and in the files that name it together (firmware/requirements.txt,
# firmware/README.md, the VM's README).

ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG MICROPYTHON_VERSION=v1.29.0
ARG IRONPLC_VERSION=0.255.0
ARG IRONPLC_SHA256=e1b285c15a2d4b72b93c6ff300c1a3fcfbf610b48072db0ca8d8f1180f0a9e9c

# ---- MicroPython unix port ----
FROM debian:bookworm-slim AS micropython
ARG MICROPYTHON_VERSION
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates git pkg-config libffi-dev python3 \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch ${MICROPYTHON_VERSION} https://github.com/micropython/micropython.git /src \
    && make -C /src/mpy-cross -j"$(nproc)" \
    && make -C /src/ports/unix submodules \
    && make -C /src/ports/unix -j"$(nproc)" \
    && install -m 755 /src/ports/unix/build-standard/micropython /usr/local/bin/micropython

# ---- IronPLC release ----
FROM debian:bookworm-slim AS ironplc
ARG IRONPLC_VERSION
ARG IRONPLC_SHA256
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/ironplcc.tar.gz \
        https://github.com/ironplc/ironplc/releases/download/v${IRONPLC_VERSION}/ironplcc-x86_64-linux-musl.tar.gz \
    && echo "${IRONPLC_SHA256}  /tmp/ironplcc.tar.gz" | sha256sum -c - \
    && mkdir -p /opt/ironplc \
    && tar -xzf /tmp/ironplcc.tar.gz -C /opt/ironplc

# ---- final image ----
FROM ${PYTHON_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends git libffi8 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=micropython /usr/local/bin/micropython /usr/local/bin/micropython
COPY --from=ironplc /opt/ironplc /opt/ironplc
RUN ln -s /opt/ironplc/ironplcc /usr/local/bin/ironplcc \
    && ln -s /opt/ironplc/ironplcvm /usr/local/bin/ironplcvm

COPY firmware/requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

# Non-root user; VS Code maps its UID to yours so files in the workspace stay yours.
RUN useradd --create-home --shell /bin/bash dev
USER dev
