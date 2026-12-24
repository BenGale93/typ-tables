---
name: typ-tables-testing
description: Write and verify typ-tables tests, choose appropriate assertions and snapshots, and maintain the repository's coverage and Typst compilation gates.
---

Use this skill when adding or changing tests for typ-tables. Read `AGENTS.md`
and the relevant test module before editing.

## Choose the test style deliberately

- Organize tests by module or concern, and reuse frames from
  `tests/conftest.py` rather than creating issue-specific fixtures.
- For a bug fix, write a failing test first and confirm that it fails before
  implementing the fix. Do not bless the current buggy output as the expected
  result.
- Prefer direct assertions when the behavior is the point and the expected
  result is small: check the relevant transformed string, label, escaped value,
  selector result, or error. Use precise equality when the whole value matters.
- Use end-to-end external snapshots when the complete rendered table is the
  behavior under test. Most such tests assert
  `result == external("uuid:...")`; the readable `.typ` files live under
  `tests/__inline_snapshot__/`.
- Pass end-to-end markup through `table_check` and assert that it returns no
  warnings. This compiles the markup with the Python `typst` package and writes
  a PDF to pytest's `tmp_path`; matching text alone is not sufficient.
- Use inline `snapshot(...)` for lower-level rendering primitives, with
  `tests/test_rendering.py` as the model.
- Avoid redundant assertions. Each assertion should protect a distinct
  requirement or edge case, including important failure paths. Cover Polars and
  pandas when behavior differs between backends.

## Run tests without tripping the coverage gate

- Use `uv run python` for ad-hoc Python; system `python` is Python 2.7.
- For a focused run, use `uv run pytest tests/ -k <expr>`; avoid `just test -k
  <expr>`, which enforces the 100% branch-coverage gate after a partial suite.
- Before finishing, run the full gate with `just lint && just check`.
  `just lint` rewrites files; `just check` is read-only and fails if formatting
  is needed. `just test` is the command that runs the full suite plus the
  coverage gate.

## Update external snapshots safely

- For an intentionally changed existing external snapshot, run the affected
  test node with:

  ```bash
  uv run pytest <test-node> --inline-snapshot=fix
  ```

- For a new named external snapshot, use:

  ```bash
  uv run pytest <test-node> --inline-snapshot=create,fix
  ```

  `create` alone raises `StorageLookupError` for a pre-named external snapshot;
  `fix` alone does not apply the new file.
- Scope snapshot flags to one test node. The teardown
  `ERROR ... incorrect values` message is expected while applying changes.
  Rerun without flags and review `git diff` before accepting the result.
- Never edit `.inline-snapshot/files_using_external.txt` manually; it is
  generated.
