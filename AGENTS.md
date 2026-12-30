# AGENTS.md — Developer Guide for `physicslab`

Python library for Quantum-Physics experiments and community APIs.

## Reference

| Area | Entry point |
|---|---|
| Circuit / celestial / electromagnetism experiments | `physicslab/circuit/`, `physicslab/celestial/`, `physicslab/electromagnetism/` |
| Community APIs, iterators, thread pool | `physicslab/web/` |
| Publishing | `physicslab/publish.py` |
| Local app integration | `physicslab/quantum_physics.py` |
| Tests and CI | [tests/](./tests/), [test workflow](./.github/workflows/test.yml) |
| Dependencies and tooling | [pyproject.toml](./pyproject.toml), `uv.lock` |
| User documentation | [docs/](./docs/), `mkdocs.yml` |

## Mandatory rules

- **Git writes require explicit human instruction.** Do not stage, commit, push, create branches, open PRs/issues, or perform other Git/remote writes without it.
- **The index is human-owned shared state.** Leave unexpected staged changes alone and report them. Before an authorized commit, inspect staged and unstaged changes; include only authorized content.
- **Report incorrect premises or harmful approaches.** Give evidence and propose a correction rather than silently complying or changing the task.
- Never expose or commit credentials. Prefer mocks or anonymous reads; do not use personal credentials or perform remote mutations without authorization.

## Environment and commands

Use Python 3.14+ and [uv](https://docs.astral.sh/uv/), from the repository root:

```sh
uv sync
uv build                         # dist/
uv run mkdocs build              # site/
uv run mkdocs serve              # http://127.0.0.1:8000
```

## Workflow

1. Read the relevant implementation, callers, and tests.
2. Make focused changes; add regression tests for behavior changes.
3. Format changed Python files, not the whole tree:
   ```sh
   uv run ruff format <changed-python-files>
   uv run ruff format --check <changed-python-files>
   ```
4. Run affected tests, then the full suite before delivery. Follow the validation limits below.
5. Independently review substantive changes when a subagent is available.
6. Inspect the final diff; report changes, exact checks/results, and anything unverified. Git writes remain subject to authorization.

## Tests and static analysis

### Full suite

```sh
uv run coverage run -m unittest tests -v
uv run coverage report
```

This includes live network tests. Historical scans can take more than ten minutes and grow with server data; allow sufficient time.

### Focused checks

Offline transport and iterator regressions:

```sh
uv run python -m unittest discover -s tests -p test_web_regressions.py -v
uv run python -m unittest discover -s tests -p test_web_iterators.py -v
```

These do **not** cover all local functionality. Module/case selection is available, but is not necessarily offline:

```sh
uv run python -m unittest tests.test_celestial_experiment -v
uv run python -m unittest tests.test_celestial_experiment.TestCelestialExperiment.test_merge -v
```

- `tests/__init__.py` imports network tests and their login fixture; importing `tests.*` may authenticate. Selecting experiment modules also runs their app-download tests. There is currently no documented complete offline runner.
- Network, auth, pagination, and iterator changes require affected offline regressions **and** the full live suite. If credentials, connectivity, or time prevent completion, report that limit; do not silently skip failures or weaken assertions.
- Distinguish offline/mocked checks from live integration checks. Report timeouts, failures, and unrun checks explicitly; partial success is not a full pass. CI is not a substitute for reporting local validation gaps.

### Static analysis

```sh
uv run mypy physicslab
uv run ruff check physicslab tests
uv run ruff format --check physicslab tests
```

Tools are installed by `uv sync`; versions and project settings are in `pyproject.toml`. Ruff may inherit parent configuration. The tree is not lint-clean: avoid new findings in changed code, but do not expand scope to fix unrelated debt.

Documentation-only changes need link/command checks and `git diff --check`, not code tests.

## Independent read-only review

For substantive behavior, public API, concurrency, network/security, or refactoring changes, request an independent subagent review when available. Documentation-only, formatting-only, and obviously mechanical changes are exempt.

- Provide the request, applicable rules, exact changes, and validation results; distinguish unrelated user edits.
- The reviewer must remain read-only and check correctness, regressions, edge cases, and test gaps. Findings need severity, location, evidence, and a triggering example where practical; otherwise summarize the checked scope.
- Validate findings, fix confirmed issues, and rerun affected tests and formatting. Repeat review for high-severity fixes or material design changes. Report unavailable review; never claim it passed.

Review does not replace tests; the primary agent remains responsible.

## Coding conventions

- Follow existing style and types; keep related declarations, helpers, and tests together.
- Preserve compatibility unless intentionally changing behavior. Discuss new external dependencies first.
- Deduplicate shared knowledge, not matching text; extract only when a clear contract justifies coupling.
- Keep imports free of network side effects. Perform I/O on explicit calls and close resources reliably.
- Comments must be in English and explain intent, constraints, or rationale rather than restating code. Use objective language.
- One-line docstrings end with a period. Multi-line docstrings put the summary on the opening line, then a blank line before the body and before closing quotes:

```python
def foo(bar: int) -> str:
    """Format *bar*.

    Args:
        bar: The input value.

    Returns:
        The formatted value.

    """
```

## Commit messages and attribution

When a commit is authorized, use `<type>(<optional-scope>): <subject>`: lowercase imperative subject, no trailing period, at most 72 columns. Use `feat`, `fix`, `refactor`, `perf`, `style`, `docs`, `test`, `build`, `ci`, `chore`, or `revert`; an optional body explains why.

If model-produced code, tests, documentation, or other material is included, add one trailer per participating model:

```text
Assisted-by: <model name> [<version if known>]
```

Use the exact identity supplied by the environment; omit unknown versions, never guess. For example, Git 2.32+ supports `git commit --trailer "Assisted-by: ..."`.

Do not add attribution for brainstorming, search, or review alone when no produced material is incorporated, or for entirely human-written content. `Assisted-by` is provenance metadata, not GitHub co-authorship; reserve `Co-authored-by` for human collaborators.
