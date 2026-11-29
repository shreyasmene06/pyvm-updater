# Case study: Pastas v1.7.0 on Python 3.13

Pastas tracked its Python 3.13 migration in [issue #806](https://github.com/pastas/pastas/issues/806). The maintainers identified NumPy and Numba support as part of the upgrade. This rehearsal uses unchanged source and selected tests from [Pastas v1.7.0](https://github.com/pastas/pastas/tree/fe60338de8009d69d3486180fa5fa7fd33735397), with two added manifests. The baseline lock is reconstructed for this demo from versions around the migration. It was not published by Pastas.

| Run on Linux x86-64 with uv 0.9.8 | Result |
| --- | --- |
| CPython 3.12.12 with the baseline lock | 25 tests passed |
| CPython 3.13.9 with the baseline lock | Installation failed. `llvmlite==0.43.0` had no matching `cp313` wheel. |
| CPython 3.13.9 with the candidate lock | The same 25 tests passed |

The resolver changed three of the 20 pins: `llvmlite` from `0.43.0` to `0.44.0`, `numba` from `0.60.0` to `0.61.0`, and `numpy` from `2.0.2` to `2.1.0`. In a separate NumPy-only smoke run, `2.0.2` also failed the target wheel check directly and `2.1.0` passed an array calculation on Python 3.13.9.

## Reproduce

Run from the `pyrehearse` repository with `pyrehearse` available. The example uses an offline wheelhouse so that newer releases do not change the candidate. It downloads both CPython ABIs from PyPI, then runs selected upstream tests using the installed interpreters. The wheelhouse can take a few minutes to download.

```bash
case_dir=$(mktemp -d)
inputs="$PWD/docs/examples/pastas"
git clone --depth 1 --branch v1.7.0 https://github.com/pastas/pastas.git "$case_dir/pastas"
git -C "$case_dir/pastas" rev-parse HEAD
cp "$inputs/requirements.in" "$inputs/requirements.lock.txt" "$case_dir/pastas/"
git -C "$case_dir/pastas" add requirements.in requirements.lock.txt
git -C "$case_dir/pastas" -c user.name=Rehearsal -c user.email=rehearsal@example.invalid \
  commit -m 'Add migration inputs for the historical case study'

# Supply wheels for both runtimes. The second list is only for downloading wheels.
# pyrehearse generates its candidate from requirements.in and the baseline lock.
sed -e 's/numba==0\.60\.0/numba==0.61.0/' \
    -e 's/llvmlite==0\.43\.0/llvmlite==0.44.0/' \
    -e 's/numpy==2\.0\.2/numpy==2.1.0/' \
    "$inputs/requirements.lock.txt" > "$case_dir/target-wheels.txt"
python3.12 -m pip download --only-binary=:all: --no-deps \
  -d "$case_dir/wheels" -r "$inputs/requirements.lock.txt"
python3.13 -m pip download --only-binary=:all: --no-deps \
  -d "$case_dir/wheels" -r "$case_dir/target-wheels.txt"

pyrehearse migrate --repo "$case_dir/pastas" --from 3.12 --to 3.13 \
  --requirements requirements.in --lock requirements.lock.txt \
  --wheelhouse "$case_dir/wheels" --rehearse --json \
  -- python -m pytest -q tests/test_rfuncs.py tests/test_timeseries_utils.py \
  > "$case_dir/report.json"
```

The command exits `1` when the original target run fails, even if `candidate_status` is `verified`. The JSON contains the candidate lock, the dependency diff, and output from the three runs. Test results apply to the two selected test files, this environment, and the recorded dependency sets.
