# Dev container

A Linux image with the tools to develop, test and simulate the firmware, at pinned versions:

| Tool | Version | Used for |
|---|---|---|
| Python | 3.12 | firmware tests, simulators, repository scripts |
| `micropython` | v1.29.0, unix port (built from the tag) | firmware tests on real MicroPython: `micropython tests/run.py` |
| `ironplcc`, `ironplcvm` | IronPLC 0.255.0 | compiling Structured Text to `.iplc`; running it on the reference VM |
| mpremote, mpy-cross | `firmware/requirements.txt` | `.mpy` builds (`firmware/tools/build_mpy.py`) |

## Opening it

VS Code with the Dev Containers extension and Docker: **Dev Containers: Reopen in Container**. The first build takes a few minutes, mostly to compile MicroPython. On first start it runs `git submodule update --init --recursive`.

On Windows, the container is quicker with the repository cloned inside WSL (or with **Dev Containers: Clone Repository in Container Volume**) than with a clone under `C:\` or OneDrive.

Without VS Code:

```bash
docker build -f .devcontainer/Dockerfile -t s100-dev .
docker run --rm -it -v "$PWD":/work -w /work -p 8000:8000 s100-dev bash
```

## Using it

```bash
cd firmware/application
python tests/run.py                  # CPython
micropython tests/run.py             # MicroPython v1.29.0

ironplcc compile program.st --output plcapp.iplc
python firmware/simulator/serve.py --no-browser --host 0.0.0.0    # then http://localhost:8000/simulator/
```

## The board stays on the host

USB serial does not reach a container reliably on Windows, so run `mpremote` (copying files, the REPL) on the host as in `firmware/README.md`. Files built in the container, such as `firmware/build/mpy/` or a compiled `.iplc`, are in the shared workspace and can be copied from there.

## Changing a version

The versions are build arguments at the top of the `Dockerfile`. IronPLC also needs its release SHA-256 (the `.sha256` file published next to `ironplcc-x86_64-linux-musl.tar.gz`). Keep MicroPython in step with the board firmware, `firmware/requirements.txt` and the web simulator.
