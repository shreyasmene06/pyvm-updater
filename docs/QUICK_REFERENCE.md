# Quick Reference

Command reference for PyRehearse.

## CLI Commands

### Version Check

```bash
pyrehearse check
```

Check your current Python version against the latest stable release.

### List Versions

```bash
# Show active release series
pyrehearse list

# Show all versions including patches
pyrehearse list --all
```

### Install Python

```bash
# Install specific version
pyrehearse install 3.12.8

# Install without confirmation
pyrehearse install 3.12.8 -y
```

### Update Python

```bash
# Update to latest
pyrehearse update

# Update to specific version
pyrehearse update --version 3.12.0

# Update without confirmation
pyrehearse update --auto
```

### Rehearse a Python Upgrade

```bash
pyrehearse migrate --from 3.12 --to 3.13 --lock requirements.lock.txt -- python -m pytest -q
```

See the [migration guide](MIGRATION.md) for supported lockfiles, candidate dependency changes, and JSON reports.

### Remove Python

```bash
# Remove specific version
pyrehearse remove 3.11.5

# Remove without confirmation
pyrehearse remove 3.11.5 -y
```

### Rollback

```bash
# Undo last installation
pyrehearse rollback

# Rollback without confirmation
pyrehearse rollback -y
```

### System Information

```bash
pyrehearse info
```

### Configuration

```bash
# View configuration
pyrehearse config

# Create default config file
pyrehearse config --init

# Show config file path
pyrehearse config --path
```

### Virtual Environments

```bash
# Create environment
pyrehearse venv create myproject

# Create with specific Python
pyrehearse venv create myproject --python 3.12

# List environments
pyrehearse venv list

# Show activation command
pyrehearse venv activate myproject

# Remove environment
pyrehearse venv remove myproject
```

### Interactive TUI

```bash
pyrehearse tui
```

Run the same upgrade comparison as `migrate` from the Setup pane. Enable **Try candidate pins** and provide the committed direct requirements file to try a candidate after a target dependency failure. Review the outcome in **Summary**, stage logs in **Output**, and dependency changes and the candidate lock in **Pins**.

| Key | Rehearsal action |
|-----|------------------|
| Tab / Shift+Tab | Move between fields and controls |
| Ctrl+R | Run the comparison |
| F6 | Switch between Setup and Report |
| F8 | Cancel the comparison |
| F2 | Open runtime tools |
| Ctrl+Q | Quit |

### Runtime shortcuts

| Key | Action |
|-----|--------|
| Tab | Next panel |
| Shift+Tab | Previous panel |
| Arrow Keys | Navigate in panel |
| Enter | Install selected version |
| 1 | Jump to Installed panel |
| 2 | Jump to Available panel |
| U | Update to latest Python |
| B | Rollback last installation |
| X | Remove selected version |
| R | Refresh data |
| T | Toggle theme |
| ? | Show help |
| Esc | Return to rehearsal |
| Ctrl+Q | Quit |

## Global Options

```bash
# Show version
pyrehearse --version
pyrehearse -v

# Show help
pyrehearse --help

# Enable verbose output
pyrehearse --verbose check
pyrehearse -V check

# Suppress non-essential output
pyrehearse --quiet check
pyrehearse -q check
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success or up-to-date |
| 1 | Update available or error |
| 130 | Cancelled by user (Ctrl+C) |

## Configuration File

Location: `~/.config/pyvm/config.toml`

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

## Installation Priority

pyrehearse uses this order when installing Python:

Linux:
1. mise
2. pyenv
3. apt (Ubuntu/Debian with deadsnakes PPA)
4. dnf/yum (Fedora/RHEL)

macOS:
1. mise
2. pyenv
3. Homebrew

Windows:
- Official python.org installer

## Using Installed Versions

Linux/macOS:
```bash
python3.12 script.py
python3.12 -m venv myenv
```

Windows:
```bash
py -3.12 script.py
py --list
```

## Common Tasks

### Check if update available

```bash
pyrehearse check
# Exit code 0 = up-to-date
# Exit code 1 = update available
```

### Automated update in scripts

```bash
if ! pyrehearse check; then
    pyrehearse update --auto
fi
```

### Install and create venv

```bash
pyrehearse install 3.12.8
pyrehearse venv create myproject --python 3.12
```

## Files and Locations

| File | Purpose |
|------|---------|
| `~/.config/pyvm/config.toml` | User configuration |
| `~/.pyvm_history.json` | Installation history |
| `~/.local/share/pyvm/venvs/` | Managed virtual environments |

## Troubleshooting

### Command not found

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Permission denied

```bash
pip install --user pyrehearse
```

### externally-managed-environment

```bash
pip install --user pyrehearse
# or
pipx install pyrehearse
```
