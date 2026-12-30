# Tests

Use Python 3.14+ and `uv sync`. Run commands from the repository root.

## Layout

| Path | Purpose |
|---|---|
| `unit/` | Offline experiments, utilities, transport, login, and pagination regressions |
| `integration/` | Real community APIs, synchronous iterators, and app downloads |
| `integration/_session.py` | Lazy shared anonymous login; no personal credentials |
| `support.py` | Temporary app-save directory fixture |
| `_constant.py`, `data/` | Local save-file fixtures |
| `thread_pool/` | Manual blocking reproductions; not automated tests |

Package initializers have no test imports or side effects. Discovery, not wildcard re-exports, selects tests. The legacy `_user.py` is unused and is never imported by either suite.

## Commands

Offline suite:

```sh
uv run coverage run -m unittest discover -s tests/unit -t . -v
```

Live suite, appending to the offline coverage data:

```sh
uv run coverage run --append -m unittest discover -s tests/integration -t . -v
uv run coverage report
```

For an independent live coverage run, omit `--append`. To run both suites at once:

```sh
uv run coverage run -m unittest discover -s tests -t . -v
```

Use `-t .` so discovery imports `tests.unit.*` and `tests.integration.*`, not ambiguous top-level modules. Do not use the old `python -m unittest tests` aggregator; it no longer collects tests.

Select a module or case:

```sh
uv run python -m unittest tests.unit.test_web_iterators -v
uv run python -m unittest tests.unit.test_celestial_experiment.TestCelestialExperiment.test_merge -v
uv run python -m unittest tests.integration.test_web_iterators -v
```

CI runs offline and live suites in separate steps on Windows and Linux, with combined coverage. Login/network failures fail the live suite; they are not silently skipped. Existing platform-specific skips remain visible.

## Adding tests

- Put deterministic local/mocked tests in `unit/`; real HTTP tests belong in `integration/`. Import via package paths; never change `sys.path` or import a login fixture at module scope.
- Keep sync iterators in `unittest.TestCase` and awaited API tests in `unittest.IsolatedAsyncioTestCase`.
- In live test classes, call `integration._session.get_user()` in `setUpClass`; one anonymous session is shared per process. Do not read personal credentials or mutate remote data.
- Local experiment tests that use save-by-name or generated paths inherit `support.SaveDirectoryTestCase`. It patches the app save root to a fresh temporary directory and restores it even after failures.
- Keep exact counts and UTC `[start, end)` windows in live history regressions. Do not replace them with rolling windows or allow empty results to stand in for completeness. Counts depend on retained server data; investigate changes rather than automatically updating expectations.
- Historical scans still grow as newer records accumulate. This reorganization preserves the existing fixed dates/counts and does not add request budgets or shorten other traversals.
