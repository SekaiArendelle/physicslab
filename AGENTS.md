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

### Suites

Run from the repository root; `-t .` preserves package-qualified imports:

```sh
# Offline: local data and mocked services, no login.
uv run coverage run -m unittest discover -s tests/unit -t . -v
# Live: anonymous read-only integration checks; append to offline coverage.
uv run coverage run --append -m unittest discover -s tests/integration -t . -v
uv run coverage report
```

Or run both in one command:

```sh
uv run coverage run -m unittest discover -s tests -t . -v
```

Focused module/case selection:

```sh
uv run python -m unittest tests.unit.test_web_iterators -v
uv run python -m unittest tests.unit.test_celestial_experiment.TestCelestialExperiment.test_merge -v
```

See [tests/README.md](./tests/README.md) for layout and fixture rules. Collection must not log in, access credentials, or mutate `sys.path`; live sessions are created only during test setup. Local experiment tests isolate the app save directory.

- Network, auth, pagination, and iterator changes require affected offline regressions **and** the live suite. Fixed historical windows still grow more expensive as newer data accumulates; allow sufficient time.
- Report timeouts, failures, skips, and unrun checks explicitly. Partial/mocked success is not a full/live pass; CI does not excuse local validation gaps. Do not silently skip failures or weaken assertions.

### Static analysis

```sh
uv run pyright
uv run ruff check physicslab tests
uv run ruff format --check physicslab tests
```

Ruff and Pyright are development-only tools installed by `uv sync`; versions and project settings are explicit in `pyproject.toml`. CI checks lint, formatting, and types independently of live tests. Pyright checks Python 3.14 code and reports non-exhaustive matches. The small Ruff per-file exceptions preserve intentional public re-exports, electrical pin names, and manual reproductions; do not add blanket exclusions to hide new findings.

See [typing and runtime validation](./docs/typing.md) for the migration contract. Keep standard types imported directly from `typing` / `collections.abc`, modern unions/containers/type aliases, and truthful async result annotations. `tests/typing/` contains static-only contracts; the package ships `py.typed`. Use closed types and exhaustive `match` for finite internal choices, not a custom unreachable helper. Do not duplicate annotated argument types with runtime checks or type-only assertions. Preserve value/domain constraints, external-data validation, and semantic type dispatch; invalid argument types no longer promise a custom `TypeError`. Strengthen strict checking module by module without hiding findings behind `Any`, casts, or blanket ignores.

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
