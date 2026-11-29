# PyRehearse

**Test your Python upgrade before you ship it.** PyRehearse compares project tests across Python versions and verifies proposed dependency fixes. It also manages side-by-side Python installs and virtual environments.

## Overview

Formerly published as `pyvm-updater`. Use `pyrehearse` for new commands. The `pyvm` alias, existing configuration and data paths, and plugin imports remain supported. See the [release history](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/RELEASE_HISTORY.md) for older versions.

**Documentation**: [Installation Guide](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/INSTALL.md) | [Quick Start](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/QUICKSTART.md) | [Quick Reference](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/QUICK_REFERENCE.md)

## Rehearse a Python upgrade

`pyrehearse migrate` tests the same commit on two Python versions and can verify a candidate lockfile if the original pins fail. In this Pastas run, Python 3.13 was missing a compatible wheel. Changing three pins let the same 25 upstream tests pass.

![29-second Pastas demo showing 25 tests passing on Python 3.12, a wheel blocking Python 3.13, and the same tests passing after three dependency pins change.](https://raw.githubusercontent.com/shreyasmene06/pyrehearse/main/docs/examples/pastas/rehearsal.gif)

[Reproduce the Pastas run](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/examples/pastas/README.md) · [Use `pyrehearse migrate` on your project](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/MIGRATION.md)

## Features

### Interactive TUI

<img width="1914" height="1039" alt="image" src="https://github.com/user-attachments/assets/6ffc278a-752b-468b-8a57-fff4d2936677" />

- Terminal interface with keyboard and mouse support
- Three-panel layout showing installed versions, available releases, and status
- Keyboard navigation with Tab, arrows, and shortcuts
- Live installation progress updates
- Theme switching between dark and light modes

### CLI Features

- Check current Python version against latest stable release
- Install the latest Python or specific versions side-by-side
- List all available Python versions with support status
- Interactive progress spinners for network operations
- Cross-platform support for Windows, Linux, and macOS
- Virtual environment management
- Python upgrade rehearsals with locked dependencies and your project's tests ([guide](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/MIGRATION.md), [Pastas case study](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/examples/pastas/README.md))
- Configuration system for user preferences

### Safety

- Never modifies system Python defaults
- SHA256 checksum verification for all downloads
- Smart installation using mise, pyenv, conda, or system package managers
- Plugin system for custom installers (see [Plugins](#plugin-system))
- Rollback support to undo installations
- Multiple Python versions coexist without conflicts

## Plugin System

pyrehearse supports custom installation backends through a plugin system. You can add your own installers by placing Python files in `~/.config/pyvm/plugins/`.

### Security Note

> [!WARNING]
> **Custom plugins are executed as arbitrary Python code.** Only install plugins from trusted sources. pyrehearse will load and execute any `.py` file found in the plugins directory during startup.

## Installation

Already installed `pyvm-updater`? Follow the [upgrade guide](https://github.com/shreyasmene06/pyrehearse/blob/main/docs/INSTALL.md#migrating-from-pyvm-updater) before installing the new distribution.

### From PyPI (Recommended)

```bash
pip install --user pyrehearse
```

### From GitHub

```bash
git clone https://github.com/shreyasmene06/pyrehearse.git
cd pyrehearse
pip install --user .
```

### Using pipx

```bash
pipx install pyrehearse
```

**Note**: On newer Linux systems (Ubuntu 23.04+, Debian 12+), use the `--user` flag or pipx to avoid "externally-managed-environment" errors.

### Verify Installation

```bash
pyrehearse --version
pyrehearse check
```

## Quick Start

```bash
# Check your Python version
pyrehearse check

# Update to latest Python
pyrehearse update

# Launch interactive TUI
pyrehearse tui

# List available versions
pyrehearse list

# Install a specific version
pyrehearse install 3.12.8
```

## Usage

### Shell Completion

Enable tab completion for your shell:

#### Bash

Add this to `~/.bashrc`:

```bash
eval "$(_PYREHEARSE_COMPLETE=bash_source pyrehearse)"
```

#### Zsh

Add this to `~/.zshrc`:

```bash
eval "$(_PYREHEARSE_COMPLETE=zsh_source pyrehearse)"
```

#### Fish

Add this to `~/.config/fish/config.fish`:

```fish
_PYREHEARSE_COMPLETE=fish_source pyrehearse | source
```

### Interactive TUI Mode

```bash
pyrehearse tui
```

Keyboard Shortcuts:

| Key | Action |
|-----|--------|
| Tab / Shift+Tab | Switch between panels |
| Arrow Keys | Navigate within panel |
| Enter | Install selected version |
| U | Update to latest Python |
| B | Rollback last installation |
| X | Remove selected version |
| R | Refresh data |
| T | Toggle theme |
| Q | Quit |

### CLI Commands

| Command | Description |
|---------|-------------|
| `pyrehearse check` | Check Python version against latest |
| `pyrehearse list` | List available Python versions |
| `pyrehearse list --all` | Show all versions including patches |
| `pyrehearse install <version>` | Install specific Python version |
| `pyrehearse update` | Update to latest Python version |
| `pyrehearse update --version 3.12.0` | Update to specific version |
| `pyrehearse remove <version>` | Remove an installed version |
| `pyrehearse rollback` | Undo last installation |
| `pyrehearse migrate --from 3.12 --to 3.13 --lock requirements.lock.txt -- python -m pytest` | Compare the same project and dependency pins on two Python versions |
| `pyrehearse venv create <name>` | Create virtual environment |
| `pyrehearse venv list` | List virtual environments |
| `pyrehearse config` | View configuration |
| `pyrehearse info` | Show system information |

### Virtual Environment Management

```bash
# Create a new virtual environment
pyrehearse venv create myproject

# Create with specific Python version
pyrehearse venv create myproject --python 3.12

# List all managed environments
pyrehearse venv list

# Show activation command
pyrehearse venv activate myproject

# Remove an environment
pyrehearse venv remove myproject
```

### Using Installed Python Versions

After installation, the new Python is available alongside your existing version:

#### Linux/macOS

```bash
# Use the new version
python3.12 your_script.py

# Create a virtual environment
python3.12 -m venv myproject
source myproject/bin/activate
```

#### Windows

```bash
# Use Python Launcher
py -3.12 your_script.py

# List installed versions
py --list
```

## How It Works

pyrehearse uses an intelligent fallback chain for installation:

#### Linux

1. mise (if available)
2. pyenv (if available)
3. apt with deadsnakes PPA (Ubuntu/Debian)
4. dnf/yum (Fedora/RHEL)

#### macOS

1. mise (if available)
2. pyenv (if available)
3. Homebrew

#### Windows

- Downloads official installer from python.org

## Configuration

Configuration is stored at `~/.config/pyvm/config.toml`:

```toml
[general]
auto_confirm = false
verbose = false
preferred_installer = "auto"

[download]
verify_checksum = true
max_retries = 3
timeout = 120

[tui]
theme = "dark"
```

Manage configuration:

```bash
pyrehearse config           # View current settings
pyrehearse config --init    # Create default config
pyrehearse config --path    # Show config file location
```

## Data Locations (XDG Compliance)

`pyrehearse` stores configuration, data, and cache files following the [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/basedir-spec-latest.html) on Linux/macOS, and standard `LocalAppData` locations on Windows.

**Linux / macOS:**
- **Config:** `~/.config/pyvm/` (`$XDG_CONFIG_HOME`)
- **Data (Venvs/History):** `~/.local/share/pyvm/` (`$XDG_DATA_HOME`)
- **Cache (Metadata):** `~/.cache/pyvm/` (`$XDG_CACHE_HOME`)

**Windows:**
- **Config / Data / Cache:** `%LOCALAPPDATA%\pyvm\`

### Automatic Migration for Existing Users
If you are upgrading from an older installation that used legacy paths (e.g., `~/.pyvm`, `~/.pyvm_history.json`), commands such as `pyrehearse list` will **automatically move** your files and virtual environments to the new locations.

* **Logs:** If you run into issues, check your terminal output. Failed partial migrations will be retried automatically on subsequent runs until successful.

## Requirements

- Python 3.9 or higher
- Internet connection
- Admin/sudo privileges for some package manager operations

## Dependencies

Automatically installed:

- requests
- beautifulsoup4
- packaging
- click
- textual

## Troubleshooting

### "externally-managed-environment" Error

Use one of these solutions:

```bash
# Option 1: User install
pip install --user pyrehearse

# Option 2: Use pipx
pipx install pyrehearse

# Option 3: Use virtual environment
python3 -m venv venv && source venv/bin/activate
pip install pyrehearse
```

### "pyrehearse: command not found"

Add the installation directory to your PATH:

```bash
# For pip install --user
export PATH="$HOME/.local/bin:$PATH"

# For pipx
pipx ensurepath
```

### "Already installed but shows old version"

The new Python is installed alongside your existing version. Use the specific version command:

```bash
python3.12 --version    # Linux/macOS
py -3.12 --version      # Windows
```

### Permission Denied Errors

- **Cause:** The script lacks execute permissions or is trying to write to a protected folder.
- **Fix:**
  - Run the command with `sudo` (Linux/Mac) or as Administrator (Windows).
  - Ensure the script is executable: `chmod +x pyrehearse`.

### Firewall/Antivirus Blocking

- **Cause:** Security software might flag the updater as suspicious because it modifies system files.
- **Fix:** Whitelist `pyrehearse` in your antivirus settings or temporarily disable the firewall during the update process.

## 🆚 Comparison with other tools

| Feature | pyrehearse | pyenv | asdf |
|---------|------|-------|------|
| **Scope** | Python only | Python only | Multi-language |
| **Complexity** | Low (Single script) | High (Shims, builds) | High (Plugins) |
| **OS Support** | Cross-platform | Unix-focused | Unix-focused |
| **Use Case** | Quick updates & lightweight management | Deep version management | Universal dev environments |

## 📖 API Documentation

Developers can use `pyrehearse` as a Python library to manage installations programmatically.

### Installation Functions

The module provides platform-specific functions to install Python versions.

```python
from pyvm_updater import installers

# Windows: Downloads and runs the official installer
success = installers.update_python_windows("3.12.1")

# Linux: Tries mise, pyenv, then system package managers (apt/dnf)
success = installers.update_python_linux("3.12.1", build_from_source=False)

# macOS: Tries mise, pyenv, brew, then official installer
success = installers.update_python_macos("3.12.1")
```

## Development

```bash
# Clone and install in development mode
git clone https://github.com/shreyasmene06/pyrehearse.git
cd pyrehearse
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run linters
ruff check .
black --check .
mypy src/pyvm_updater
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success or up-to-date |
| 1 | Update available or error |
| 130 | Operation cancelled by user |

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](https://github.com/shreyasmene06/pyrehearse/blob/main/CONTRIBUTING.md) for guidelines.

## License

MIT License. See [LICENSE](https://github.com/shreyasmene06/pyrehearse/blob/main/LICENSE) for details.

## Author

Shreyas Mene

## Contributors

<!-- CONTRIBUTORS_START -->
<a href="https://github.com/Build-with-Akshit"><img src="https://github.com/Build-with-Akshit.png" width="50px" loading="lazy" title="Build-with-Akshit" style="border-radius:50%;margin:5px;" alt="Build-with-Akshit" /></a><a href="https://github.com/Nidzz07"><img src="https://github.com/Nidzz07.png" width="50px" loading="lazy" title="Nidzz07" style="border-radius:50%;margin:5px;" alt="Nidzz07" /></a><a href="https://github.com/ParthG2209"><img src="https://github.com/ParthG2209.png" width="50px" loading="lazy" title="ParthG2209" style="border-radius:50%;margin:5px;" alt="ParthG2209" /></a><a href="https://github.com/Pikolosan"><img src="https://github.com/Pikolosan.png" width="50px" loading="lazy" title="Pikolosan" style="border-radius:50%;margin:5px;" alt="Pikolosan" /></a><a href="https://github.com/RahilHalai7"><img src="https://github.com/RahilHalai7.png" width="50px" loading="lazy" title="RahilHalai7" style="border-radius:50%;margin:5px;" alt="RahilHalai7" /></a><a href="https://github.com/ShaikhWarsi"><img src="https://github.com/ShaikhWarsi.png" width="50px" loading="lazy" title="ShaikhWarsi" style="border-radius:50%;margin:5px;" alt="ShaikhWarsi" /></a><a href="https://github.com/Sivanesan-R"><img src="https://github.com/Sivanesan-R.png" width="50px" loading="lazy" title="Sivanesan-R" style="border-radius:50%;margin:5px;" alt="Sivanesan-R" /></a><a href="https://github.com/Sumit0919"><img src="https://github.com/Sumit0919.png" width="50px" loading="lazy" title="Sumit0919" style="border-radius:50%;margin:5px;" alt="Sumit0919" /></a><a href="https://github.com/Ved178"><img src="https://github.com/Ved178.png" width="50px" loading="lazy" title="Ved178" style="border-radius:50%;margin:5px;" alt="Ved178" /></a><a href="https://github.com/advay-demo"><img src="https://github.com/advay-demo.png" width="50px" loading="lazy" title="advay-demo" style="border-radius:50%;margin:5px;" alt="advay-demo" /></a><a href="https://github.com/amanyadavkr098-bot"><img src="https://github.com/amanyadavkr098-bot.png" width="50px" loading="lazy" title="amanyadavkr098-bot" style="border-radius:50%;margin:5px;" alt="amanyadavkr098-bot" /></a><a href="https://github.com/ashmeet-chhabra"><img src="https://github.com/ashmeet-chhabra.png" width="50px" loading="lazy" title="ashmeet-chhabra" style="border-radius:50%;margin:5px;" alt="ashmeet-chhabra" /></a><a href="https://github.com/davideciaccio"><img src="https://github.com/davideciaccio.png" width="50px" loading="lazy" title="davideciaccio" style="border-radius:50%;margin:5px;" alt="davideciaccio" /></a><a href="https://github.com/fgrabowski"><img src="https://github.com/fgrabowski.png" width="50px" loading="lazy" title="fgrabowski" style="border-radius:50%;margin:5px;" alt="fgrabowski" /></a><a href="https://github.com/ghost"><img src="https://github.com/ghost.png" width="50px" loading="lazy" title="ghost" style="border-radius:50%;margin:5px;" alt="ghost" /></a><a href="https://github.com/guitolino"><img src="https://github.com/guitolino.png" width="50px" loading="lazy" title="guitolino" style="border-radius:50%;margin:5px;" alt="guitolino" /></a><a href="https://github.com/itsdakshjain"><img src="https://github.com/itsdakshjain.png" width="50px" loading="lazy" title="itsdakshjain" style="border-radius:50%;margin:5px;" alt="itsdakshjain" /></a><a href="https://github.com/kush-mehra1"><img src="https://github.com/kush-mehra1.png" width="50px" loading="lazy" title="kush-mehra1" style="border-radius:50%;margin:5px;" alt="kush-mehra1" /></a><a href="https://github.com/lamiyacodes"><img src="https://github.com/lamiyacodes.png" width="50px" loading="lazy" title="lamiyacodes" style="border-radius:50%;margin:5px;" alt="lamiyacodes" /></a><a href="https://github.com/saksham-stack"><img src="https://github.com/saksham-stack.png" width="50px" loading="lazy" title="saksham-stack" style="border-radius:50%;margin:5px;" alt="saksham-stack" /></a><a href="https://github.com/shauryavardhan1307"><img src="https://github.com/shauryavardhan1307.png" width="50px" loading="lazy" title="shauryavardhan1307" style="border-radius:50%;margin:5px;" alt="shauryavardhan1307" /></a><a href="https://github.com/shreyasmene06"><img src="https://github.com/shreyasmene06.png" width="50px" loading="lazy" title="shreyasmene06" style="border-radius:50%;margin:5px;" alt="shreyasmene06" /></a><a href="https://github.com/swarnimbandekar"><img src="https://github.com/swarnimbandekar.png" width="50px" loading="lazy" title="swarnimbandekar" style="border-radius:50%;margin:5px;" alt="swarnimbandekar" /></a><a href="https://github.com/vishaal2002"><img src="https://github.com/vishaal2002.png" width="50px" loading="lazy" title="vishaal2002" style="border-radius:50%;margin:5px;" alt="vishaal2002" /></a><a href="https://github.com/yashstack-bot"><img src="https://github.com/yashstack-bot.png" width="50px" loading="lazy" title="yashstack-bot" style="border-radius:50%;margin:5px;" alt="yashstack-bot" /></a>
<!-- CONTRIBUTORS_END -->

## Disclaimer

This tool downloads and installs software from python.org. Always verify the authenticity of downloaded files. The authors are not responsible for any issues arising from Python installations.
