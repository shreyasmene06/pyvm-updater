# PyRehearse

**Find out what breaks before you upgrade Python.**

PyRehearse compares your current and target Python versions using the same commit, dependency pins, and test command. If dependency setup fails on the target, it can resolve a candidate lockfile and verify it by running your tests again.

[![PyPI version](https://img.shields.io/pypi/v/pyrehearse)](https://pypi.org/project/pyrehearse/) [![Python versions](https://img.shields.io/pypi/pyversions/pyrehearse)](https://pypi.org/project/pyrehearse/) [![MIT license](https://img.shields.io/badge/license-MIT-blue)](https://github.com/shreyasmene06/pyrehearse/blob/main/LICENSE)

[Install](#install) · [Rehearse an upgrade](#rehearse-your-own-upgrade) · [Interactive workspace](#interactive-workspace) · [Manage Python runtimes](#manage-python-runtimes)

## A real upgrade rehearsal

![Pastas v1.7.0 on Python 3.12 and 3.13. The original pins pass 25 tests on 3.12 but fail to install on 3.13. The same 25 tests pass on 3.13 after three pins change.](https://raw.githubusercontent.com/shreyasmene06/pyrehearse/main/docs/examples/pastas/rehearsal.gif)

This run uses Pastas v1.7.0, a reconstructed lockfile, and 25 selected upstream tests. The wheel installer found no compatible CPython 3.13 wheel for `llvmlite==0.43.0`. PyRehearse reported candidate changes to `llvmlite`, `numba`, and `numpy`, then ran the same tests again.

| Run | Python | Result |
| --- | --- | --- |
| Baseline with original pins | 3.12.12 | 25 tests passed |
| Target with original pins | 3.13.9 | Dependency installation failed |
| Target with candidate pins | 3.13.9 | The same 25 tests passed |

[Reproduce the Pastas run](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/examples/pastas/README.md)

## Install

```bash
pipx install pyrehearse
pyrehearse --version
```

The CLI requires Python 3.9 or newer. With an active virtual environment, you can also use `python -m pip install pyrehearse`. [Installation guide](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/INSTALL.md)

Already using `pyvm-updater`? Follow the [upgrade steps](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/INSTALL.md#migrating-from-pyvm-updater). PyRehearse still supports the `pyvm` command, existing config and data paths, and plugin imports. [Release history](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/RELEASE_HISTORY.md)

## Rehearse your own upgrade

1. Install Git, uv, and both standard CPython runtimes on a Linux x86-64 machine. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)
2. Commit a lockfile with unconditional `name==version` pins for all dependencies, including your test tools. To try candidate pins, also commit a `requirements.in` with your direct dependencies.
3. From the repository, run the same test command you use to verify the project.

```bash
pyrehearse migrate --from 3.12 --to 3.13 \
  --lock requirements.lock.txt \
  --requirements requirements.in --rehearse \
  -- python -m pytest -q
```

Each run uses the same committed source and a fresh virtual environment. PyRehearse keeps the checkout and original lockfile intact. Omit `--requirements requirements.in --rehearse` to compare just the original pins.

Add `--json` for a CI artifact with the Git commit, runtime versions, results, and any candidate lockfile. Exit status `0` means the original pins passed on both runtimes. Status `1` means the original pins failed on the target after the baseline passed, even when the candidate succeeds. Status `2` means the result is inconclusive. [Migration guide](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/MIGRATION.md)

## Interactive workspace

![PyRehearse TUI comparing Python 3.12 and 3.14. The original pins fail to install on 3.14, then the candidate pins pass the same smoke test. The demo opens the candidate lock and test output.](docs/tui-demo.gif)

Run `pyrehearse tui` from your project. Enter the baseline and target versions, the committed lockfile, and your test command. Press **Ctrl+R** to run the comparison. The report shows the outcome, stage output, and any candidate pin changes. Use **F2** to open runtime tools and **Esc** to return.

## Manage Python runtimes

Use the CLI or interactive terminal interface on Linux, macOS, and Windows.

| To do this | Run |
| --- | --- |
| Check your current version against the latest release | `pyrehearse check` |
| Browse available versions | `pyrehearse list` |
| Install another Python version | `pyrehearse install 3.13.9` |
| Create a virtual environment with that runtime | `pyrehearse venv create project --python 3.13` |
| Find your configuration file | `pyrehearse config --path` |

[Quick start](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/QUICKSTART.md) · [Command reference](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/QUICK_REFERENCE.md) · [Contributing](https://github.com/shreyasmene06/pyrehearse/blob/main/CONTRIBUTING.md)

## Contributors

<!-- CONTRIBUTORS_START -->
<a href="https://github.com/Build-with-Akshit"><img src="https://github.com/Build-with-Akshit.png" width="50px" loading="lazy" title="Build-with-Akshit" style="border-radius:50%;margin:5px;" alt="Build-with-Akshit" /></a><a href="https://github.com/Nidzz07"><img src="https://github.com/Nidzz07.png" width="50px" loading="lazy" title="Nidzz07" style="border-radius:50%;margin:5px;" alt="Nidzz07" /></a><a href="https://github.com/ParthG2209"><img src="https://github.com/ParthG2209.png" width="50px" loading="lazy" title="ParthG2209" style="border-radius:50%;margin:5px;" alt="ParthG2209" /></a><a href="https://github.com/Pikolosan"><img src="https://github.com/Pikolosan.png" width="50px" loading="lazy" title="Pikolosan" style="border-radius:50%;margin:5px;" alt="Pikolosan" /></a><a href="https://github.com/RahilHalai7"><img src="https://github.com/RahilHalai7.png" width="50px" loading="lazy" title="RahilHalai7" style="border-radius:50%;margin:5px;" alt="RahilHalai7" /></a><a href="https://github.com/ShaikhWarsi"><img src="https://github.com/ShaikhWarsi.png" width="50px" loading="lazy" title="ShaikhWarsi" style="border-radius:50%;margin:5px;" alt="ShaikhWarsi" /></a><a href="https://github.com/Sivanesan-R"><img src="https://github.com/Sivanesan-R.png" width="50px" loading="lazy" title="Sivanesan-R" style="border-radius:50%;margin:5px;" alt="Sivanesan-R" /></a><a href="https://github.com/Sumit0919"><img src="https://github.com/Sumit0919.png" width="50px" loading="lazy" title="Sumit0919" style="border-radius:50%;margin:5px;" alt="Sumit0919" /></a><a href="https://github.com/Ved178"><img src="https://github.com/Ved178.png" width="50px" loading="lazy" title="Ved178" style="border-radius:50%;margin:5px;" alt="Ved178" /></a><a href="https://github.com/advay-demo"><img src="https://github.com/advay-demo.png" width="50px" loading="lazy" title="advay-demo" style="border-radius:50%;margin:5px;" alt="advay-demo" /></a><a href="https://github.com/amanyadavkr098-bot"><img src="https://github.com/amanyadavkr098-bot.png" width="50px" loading="lazy" title="amanyadavkr098-bot" style="border-radius:50%;margin:5px;" alt="amanyadavkr098-bot" /></a><a href="https://github.com/ashmeet-chhabra"><img src="https://github.com/ashmeet-chhabra.png" width="50px" loading="lazy" title="ashmeet-chhabra" style="border-radius:50%;margin:5px;" alt="ashmeet-chhabra" /></a><a href="https://github.com/davideciaccio"><img src="https://github.com/davideciaccio.png" width="50px" loading="lazy" title="davideciaccio" style="border-radius:50%;margin:5px;" alt="davideciaccio" /></a><a href="https://github.com/fgrabowski"><img src="https://github.com/fgrabowski.png" width="50px" loading="lazy" title="fgrabowski" style="border-radius:50%;margin:5px;" alt="fgrabowski" /></a><a href="https://github.com/ghost"><img src="https://github.com/ghost.png" width="50px" loading="lazy" title="ghost" style="border-radius:50%;margin:5px;" alt="ghost" /></a><a href="https://github.com/guitolino"><img src="https://github.com/guitolino.png" width="50px" loading="lazy" title="guitolino" style="border-radius:50%;margin:5px;" alt="guitolino" /></a><a href="https://github.com/itsdakshjain"><img src="https://github.com/itsdakshjain.png" width="50px" loading="lazy" title="itsdakshjain" style="border-radius:50%;margin:5px;" alt="itsdakshjain" /></a><a href="https://github.com/kush-mehra1"><img src="https://github.com/kush-mehra1.png" width="50px" loading="lazy" title="kush-mehra1" style="border-radius:50%;margin:5px;" alt="kush-mehra1" /></a><a href="https://github.com/lamiyacodes"><img src="https://github.com/lamiyacodes.png" width="50px" loading="lazy" title="lamiyacodes" style="border-radius:50%;margin:5px;" alt="lamiyacodes" /></a><a href="https://github.com/saksham-stack"><img src="https://github.com/saksham-stack.png" width="50px" loading="lazy" title="saksham-stack" style="border-radius:50%;margin:5px;" alt="saksham-stack" /></a><a href="https://github.com/shauryavardhan1307"><img src="https://github.com/shauryavardhan1307.png" width="50px" loading="lazy" title="shauryavardhan1307" style="border-radius:50%;margin:5px;" alt="shauryavardhan1307" /></a><a href="https://github.com/shreyasmene06"><img src="https://github.com/shreyasmene06.png" width="50px" loading="lazy" title="shreyasmene06" style="border-radius:50%;margin:5px;" alt="shreyasmene06" /></a><a href="https://github.com/swarnimbandekar"><img src="https://github.com/swarnimbandekar.png" width="50px" loading="lazy" title="swarnimbandekar" style="border-radius:50%;margin:5px;" alt="swarnimbandekar" /></a><a href="https://github.com/vishaal2002"><img src="https://github.com/vishaal2002.png" width="50px" loading="lazy" title="vishaal2002" style="border-radius:50%;margin:5px;" alt="vishaal2002" /></a><a href="https://github.com/yashstack-bot"><img src="https://github.com/yashstack-bot.png" width="50px" loading="lazy" title="yashstack-bot" style="border-radius:50%;margin:5px;" alt="yashstack-bot" /></a>
<!-- CONTRIBUTORS_END -->
