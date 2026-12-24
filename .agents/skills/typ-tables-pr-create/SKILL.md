---
name: typ-tables-pr-create
description: Prepare and create or update a typ-tables pull request safely, with a useful description and verified test evidence.
---

Use this skill when the user explicitly asks to commit, push, create a PR, or
update an existing PR. Do not perform those remote actions for an
implementation or review request alone.

## Prepare the branch and evidence

1. Read `AGENTS.md`, `CONTRIBUTING.md`, and
   `.github/pull_request_template.md`. Inspect the current branch, working
   tree, and the ticket supplied in the request.
2. Follow the requested branch convention; this repository uses `master` as
   its base branch. If work starts on `master` or `main`, pull first and
   create the appropriate feature or fix branch; do not silently switch away
   from an unrelated branch.
3. Complete the required tests, snapshots, changelog, and documentation. Edit
   only the root `CHANGELOG.md` and run `just sync_changelog` to update its
   tracked copy.
4. Run `just lint && just check` before committing. Report any missing check or
   CI result honestly; do not claim that CI passed on a new head when it has
   not run there.
5. Commit only the files for one logical change, using a short imperative
   subject without a Conventional Commit prefix. If the user has not yet
   authorized committing, stop and report the reviewed changes instead.

## Check before creating a PR

Check whether the current branch already has a PR before running the create
command. For example, derive the branch from git and inspect it with:

```bash
BRANCH=$(git branch --show-current)
gh pr list --head "$BRANCH" --state all --json number,url,state
```

If a PR already exists, report it and update it only when the user has asked
for that update. Do not create a duplicate PR.

## Write a safe, reviewer-focused description

- Write the PR body to a temporary file and pass that file to `gh`; do not
  interpolate backticks or other shell-sensitive text into an inline command.
- Follow `.github/pull_request_template.md`. Use `Closes`, `Fixes`, or
  `Resolves` only when merging should close the issue; use `Refs` otherwise.
- Explain what reviewers should focus on: design decisions, deviations from
  the ticket, edge cases, and test evidence. Do not merely restate the ticket
  or documentation.
- Include the commands run and their results in the test-evidence section.
- Push the branch and create the PR with the body file, for example:

  ```bash
  gh pr create --title "$PR_TITLE" --body-file "$BODY_FILE" --base master --head "$BRANCH"
  ```

  Set `PR_TITLE` and `BODY_FILE` from the prepared values rather than embedding
  the body in the shell command.
- For an authorized update to an existing PR, use `gh pr edit` with the same
  body-file approach.
- Remove the temporary body file, report the PR URL, and do not merge, approve,
  or otherwise modify the remote PR beyond what the user authorized.
