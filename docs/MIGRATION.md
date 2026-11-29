# Rehearse a Python upgrade

`pyrehearse migrate` tests the same committed source on two Python runtimes, with the exact same dependency pins. If the baseline passes and dependencies fail on the target, `--rehearse` asks uv for a candidate lock and reruns the tests with it. The original checkout and its lockfile stay intact.

You need Linux x86-64, Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), and both standard CPython runtimes already installed. The command was tested with uv 0.9.8. Your tests must run from the source checkout using the dependencies already installed for that run. Include test dependencies such as pytest in the lock.

```bash
pyrehearse migrate --from 3.12 --to 3.13 \
  --lock requirements.lock.txt \
  --requirements requirements.in --rehearse \
  -- python -m pytest -q
```

Omit `--requirements` and `--rehearse` for a comparison with the existing pins only. The test executable comes from each temporary venv. `python -m pytest` and `pytest` both work when pytest is in the lock. Pick a different committed revision with `--ref`, or a different repository with `--repo`. Use `--from-python` and `--to-python` for specific executable paths. The report includes the actual patch versions used.

The lock uses one unconditional `name==version` entry per line, including the transitive dependencies. `requirements.in` describes the direct dependencies as one PEP 508 requirement per line. Both files can have comments and must be committed. Includes, direct URLs, editable installs, hashes, index directives, and lockfile markers are outside this format. The source snapshot comes from `git archive`, so uncommitted files and submodule contents are absent. Commits with archived symlinks are rejected.

## Read the result

| Exit code | Meaning |
| --- | --- |
| `0` | The original pins install and the supplied tests pass on both runtimes. |
| `1` | The baseline passed and the original pins failed on the target at dependency installation, dependency checking, or testing. This remains `1` if the candidate passes, because the committed lock still fails. |
| `2` | The result is inconclusive. Check the inputs, interpreter setup, baseline result, or subprocess timeout. |

A candidate is **verified on target** only when installation, dependency checking, and the supplied tests pass there. Read the dependency diff before adopting it, then run the candidate with any older runtime you still support. A wheel-only install can fail even when a source build would work. The install log shows the package and the reason provided by uv.

Add `--json` for one versioned report containing the Git commit, host platform, actual Python and uv versions, subprocess commands and output tails, and any candidate lock. Persist that report as a CI artifact if you want to review changes later. Temporary paths recorded in subprocess commands are removed after the run. Re-run the top-level command from the same commit with the same interpreter versions and wheelhouse to reproduce them.

## Running safely

Run migrations only for repositories and dependencies you trust. Tests execute with your OS user permissions. A temporary virtual environment does not restrict filesystem access, credentials accessible on disk, or network access. Use an isolated CI job or container if you need those restrictions.

The runner uses fresh checkouts, venvs, and home directories, uses an argument list for the test command, and keeps the caller's environment variables out of that process. Dependency installs use only wheels from PyPI by default and ignore project and ambient uv configuration. `--wheelhouse /path/to/wheels` uses those local wheels instead and disables uv's network access. A per-subprocess timeout stops the process group. The lockfile pins versions. Independently control and verify the wheelhouse if your workflow requires artifact integrity guarantees.

## Real project case study

The [Pastas v1.7.0 case study](examples/pastas/README.md) shows a Python 3.12 → 3.13 upgrade that fails with the original NumPy and Numba pins, then passes selected upstream tests with a candidate dependency set.
