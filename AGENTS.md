# Repository Guidelines

`typ-tables` turns eager Narwhals-compatible DataFrames into Typst table
markup. The public builder is `TypTable` in `src/typ_tables/__init__.py`.

## Non-obvious environment details

- System `python` is Python 2.7; run ad-hoc Python with `uv run python`
  (or `.venv/bin/python`).
- Plain `just` runs `lint type_check test` and `lint` rewrites files
  (`ruff format`, `ruff check --fix`). Use `just lint && just check` to format,
  lint, type check, and test; `just check` alone is read-only and fails if any
  files need formatting.
- `just test` enforces 100% branch coverage after pytest, so a focused run like
  `just test -k styling` fails the coverage gate. Use
  `uv run pytest tests/ -k <expr>` for focused runs, and run full `just test`
  (or `just check`) before finishing.
- `[tool.uv] resolution = "lowest-direct"` means the locked dev environment
  uses the lowest allowed direct dependency versions; CI also reruns tests
  against the highest bounds. Don't rely on APIs newer than the declared
  minimums (for example `narwhals>=2.7.0`).

## Code style and design decisions

- Avoid `t.cast`; model resolved state with concrete typed dataclasses or
  typed helpers.
- Keep inline comments sparse and limited to non-obvious invariants. Prefer
  clear naming and docstrings over narrating each change.
- When a change involves a public API design choice, typing/refactor strategy,
  or other judgment call, present 2–3 options with trade-offs and wait for the
  user's preference before implementing.

## Codebase invariants

- Library code must depend on Narwhals for DataFrame operations, not directly
  on Polars or pandas. Tests should cover both backends when behavior differs.
- `TypTable` prepends an internal `__row_index` (`ROW_INDEX`) column. Column
  and row selectors must always resolve against the original source data
  (via `resolve_columns` / `resolve_rows`), skipping `__row_index` and
  preserving original dtypes even after a formatter replaces values with
  strings. Integer positions and dtype selectors refer to source columns, not
  rendered state.
- Formatters wrap already-rendered fragments with `formatted()`, producing
  `<typst>...</typst>` sentinels. `escape_value` preserves only well-formed
  pairs and escapes everything else; `Typst` bypasses escaping for raw markup.
  New formatting code must go through these helpers.
- Final Typst markup is assembled by the renderable dataclasses in
  `src/typ_tables/_rendering/` (`Cell`, `Content`, `Header`, `Footer`, `Table`,
  `Figure`), each with `.render()`. Put rendering logic there rather than
  concatenating markup elsewhere; `tests/test_rendering.py` tests primitives
  directly.

## Testing and snapshots

- Organize tests by module or concern, not by bug/issue/PR, and share frames
  through fixtures in `tests/conftest.py`. When fixing a bug, write a failing
  test first.
- Most end-to-end output tests assert
  `result == external("uuid:...")`, which stores readable `.typ` files under
  `tests/__inline_snapshot__/` using the custom `TypstFormat` registered in
  `tests/conftest.py`. They also pass `result` through `table_check` and assert
  no warnings: that fixture compiles the markup with the Python `typst` package
  and writes a PDF to pytest's `tmp_path`. Generated output must compile with
  zero Typst warnings, not just match text.
  Lower-level rendering tests use inline `snapshot(...)` instead.
- Update an intentionally changed external snapshot with
  `uv run pytest <node> --inline-snapshot=fix`. Create a **new** named external
  snapshot with `uv run pytest <node> --inline-snapshot=create,fix` (`create`
  alone raises `StorageLookupError` for a pre-named external; `fix` alone does
  not apply the new file). The teardown `ERROR ... incorrect values` message is
  expected while applying changes; rerun without flags and review `git diff`.
  Scope flags to one test node. `.inline-snapshot/files_using_external.txt` is
  generated; don't edit it.
- Type checking is `pyrefly` in strict mode, not mypy/pyright. Suppress errors
  with `# pyrefly: ignore [error-name]` (tests relax implicit-any-parameter).
- Coverage is enabled by pytest's `addopts` and gated in `just test`; branch
  coverage is required. Only `TYPE_CHECKING`, `@overload`, and
  `@abstractmethod` blocks are excluded in `pyproject.toml`.

## Docs, changelog, and releases

- `docs/changelog.md` is a tracked copy of the root `CHANGELOG.md`. Edit only
  `CHANGELOG.md` and run `just sync_changelog` to update the copy.
- Add user-visible changes under `## Unreleased` in `CHANGELOG.md` using Keep a
  Changelog categories. Changelog entries are user-facing only; omit internal
  tooling and dev-dependency changes. `just release X.Y.Z` promotes that
  section, commits, and tags; the release workflow requires a matching
  `## X.Y.Z ` heading.
- API docs are mkdocstrings directives in `docs/*.md` pulling from docstrings
  in `src/` (Google style). Public `TypTable` methods are listed individually
  in `docs/typ_table.md`, so add a `::: typ_tables.TypTable.<method>` entry when
  adding a public method. `skills/typ-tables/SKILL.md` is user-facing skill
  documentation summarizing the public API; keep it in sync when API behavior
  changes.

## Commits and PRs

- Use short imperative commit subjects without Conventional Commit prefixes,
  and keep each commit to one logical change.
- PR descriptions should explain what reviewers should focus on: design
  decisions, deviations from the ticket, edge cases, and test evidence — not
  just restate the ticket or docs.
- Before finishing, run `just lint && just check` and address the PR checklist
  (changelog entry, docs, tests, and snapshot updates).
