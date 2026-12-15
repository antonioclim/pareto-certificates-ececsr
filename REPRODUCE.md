# Reproducing the calculations

## 1. Prepare a clean copy

Use the complete source ZIP for version 1.2.0. Check its SHA-256 against a value obtained through a trusted channel before opening the archive. Extract it into an empty directory, preserving the original file names and bytes. Start in the directory containing this guide and `SHA256SUMS.txt`.

Every supplied file except `SHA256SUMS.txt` must appear exactly once in the manifest. Extra files, empty directories, symbolic links, caches, virtual environments, Git administration files and local edits cause the check to fail. Keep output files, redirected logs and new scripts outside this directory. The working directory for a temporary run must also be outside it.

When working from a Git commit, export the tracked files into a clean directory first. The following commands run from the repository root in a POSIX shell and exclude local changes.

~~~sh
target="$(mktemp -d)"
git archive --format=tar HEAD | tar -xf - -C "$target"
cd "$target"
~~~

Run the [standalone inventory check](verify.py) with Python 3.11 or later before installing the scientific dependencies.

~~~sh
python -I -B verify.py
~~~

The manifest detects discrepancies in the extracted files. An independently obtained digest is necessary to detect replacement of both the files and the manifest. The inventory check alone establishes no mathematical result.

The Python module declares Python 3.11 or later and its runtime dependencies in [pyproject.toml](pyproject.toml). The complete verification uses the scripts, data, evidence and illustrations in this directory. Building a wheel or a Python source distribution packages the module alone. The tests depend on scripts from the complete distribution and are excluded from both Python packages.

## 2. Prepare the reference environment

The [reference snapshot](metadata/environment_snapshot.json) records Python 3.12.16 on Linux x86-64, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8 and Pillow 13.0.0. [requirements-lock.txt](requirements-lock.txt) lists the versions used for replay. The optional setup below creates a separate virtual environment in a temporary directory on a POSIX system. Installation may require access to a package index. Keep the environment outside the extracted distribution.

~~~sh
envdir="$(mktemp -d)"
python3.12 -m venv "$envdir/venv"
. "$envdir/venv/bin/activate"
python -m pip install -r requirements-lock.txt
~~~

On Windows with the Python launcher, the following PowerShell commands create a separate environment and run the complete verification. The recorded reference environment is Linux. Use a new directory for the environment.

~~~powershell
$envDir = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
py -3.12 -m venv $envDir
$python = Join-Path $envDir 'Scripts\python.exe'
& $python -m pip install -r requirements-lock.txt
& $python -B scripts/reproduce.py
~~~

Once the dependencies are installed, verification uses local files. Run Python without `-O` or `PYTHONOPTIMIZE`. The `-B` option suppresses bytecode caches. The test runner uses `unittest` from the standard library. The scientific tests need the dependencies above. Pytest is optional.

## 3. Check and reproduce

For a complete numerical and graphical replay, run the following command. It uses a fresh temporary directory and removes it on exit.

~~~sh
python -B scripts/reproduce.py
~~~

To keep the outputs instead, use a new directory outside the source. Its parent must already exist. The script refuses an existing output directory.

~~~sh
python -B scripts/reproduce.py --output ../pareto-run
~~~

For checks of the inventory, stored records and mathematical evidence without running the experiments, run the next command. If you have an independently obtained SHA-256 for `SHA256SUMS.txt`, append `--manifest-sha256` followed by that digest to any of these three commands. The ZIP and its internal manifest have different digests.

~~~sh
python -B scripts/reproduce.py --preflight-only
~~~

The initial checks cover the source inventory, version declarations, eight stored logs and all eight raw input digests. The reader rejects duplicate JSON keys, non-finite numbers, missing records and altered reference values or types. The verifier then recomputes the mathematical evidence from the stored inputs. The full run proceeds only after these checks pass.

The runner checks the identities of all 89 tests and requires every test to pass. The replay runs the unit tests and endpoint enumeration, regenerates eight logs and compares the new results with the stored and historical records. It reconstructs the evidence again, exercises negative controls, evaluates the price profiles and repeats eleven supplementary calculations. After reporting the numerical outcome it regenerates both figures, compares the four PNG and SVG files byte for byte and checks the source inventory again.

The full run must finish with a zero exit status. The message `Scientific checks passed. Checking four figure files next.` marks an intermediate result. Wait for the final line.

~~~text
PASS: computation, evidence, negative controls, supplementary checks, figures and integrity.
~~~

A retained run contains `archived_evidence.json` from the initial check, `results/`, `evidence.json` and `figures/`. Standard output and errors go to the terminal unless redirected separately. The first failing check returns a non-zero status. Inspect the first difference and verify the environment and source copy. Keep the supplied references unchanged.

## 4. Check the interactive illustration separately

Open [price_explorer.html](figures/price_explorer.html) locally in a browser with JavaScript enabled. Choose the catalogue with G and compare ceilings of €16,500 and €16,750. For the offline script and control checks, use Node.js. The reference run used Node.js 24.24.0 with no npm packages.

~~~sh
node figures/test_explorer.cjs
~~~

The Node check uses small substitutes for DOM elements. It exercises calculations and control handlers. Browser layout, native keyboard dispatch and assistive technology require separate testing.

## Focused checks

Use these commands individually from the clean source root. The optional report path in the fourth command must be new.

~~~sh
python -B scripts/check_integrity.py
python -B scripts/validate_reproduction.py
python -B scripts/check_exports.py
python -B scripts/verify_witnesses.py --results results --out ../local_evidence.json
python -B scripts/check_mutations.py --results results
python -B scripts/check_integrity_mutations.py
python -B -S price/check_profile.py
python -B research/check_research.py
~~~

The [price guide](price/README.md) also shows how to verify one proof using an independently supplied catalogue. The following check of the €16,750 example requires only Python’s standard library.

~~~sh
python -B -S src/pareto_certificates/price_verify.py price/examples/plusG_16750_trusted.json price/examples/plusG_16750_proof.json
~~~

## Small support example

Paste these lines into a Python session started with `python -B` in the source directory. The middle image has a single supporting first weight of 1/3.

~~~python
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "src")
from pareto_certificates import certify_explicit_support
answer = certify_explicit_support([(0, 2), (2, 1), (4, 0)], 1)
assert answer["lam_exact"] == ["1/3", "2/3"]
assert answer["certified"] and answer["claim"] == "pareto_efficient"
print(answer)
~~~

## An efficient bid without linear support

In the next example the rows represent A, B, D and E. Price is in thousands of euros and delivery time in days. For D to match or beat A, the first normalised weight must be at most $1/5$. To match or beat B, it must be at least $3/5$. The two requirements are incompatible even though no row dominates D.

~~~python
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "src")
from pareto_certificates import certify_explicit_support
rows = [(10, 5), (16, 1), (14, 4), (11, 6)]
answer = certify_explicit_support(rows, 2, include_dominator=True)
assert answer["reason"] == "finite_witness_refusal"
assert answer["dominating_rival_index"] is None
print(answer["witness_indices"])
~~~

When extending an example, keep the original records intact. Save the new inputs, parameters, code and outputs separately so that the comparison domain and the order of the rows can be reconstructed. The [price guide](price/README.md) describes the additional fields required for a catalogue and proof.
