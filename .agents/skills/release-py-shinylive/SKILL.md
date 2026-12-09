---
name: release-py-shinylive
description: >
  Use when the user wants to release, prep a release of, or publish a new
  version of the shinylive Python package (posit-dev/py-shinylive) to PyPI,
  including the RC branch, CHANGELOG, version bump, GitHub Release, the
  conda-forge py-shinylive-feedstock, and syncing with r-shinylive.
---

# Release py-shinylive

Walk through a py-shinylive release one phase at a time. Stop after each phase
and wait for the user to confirm before moving on. Track the phases with a todo
list. If the user says "skip", mark the phase done and go on.

Inspired by the py-shiny release train skill. When py-shinylive ships as part of
a py-shiny release train, that skill's Phase 7 points here.

## Facts about this repo

| Item | Value |
|------|-------|
| Repo | `posit-dev/py-shinylive` |
| PyPI name | `shinylive` |
| Package version | `SHINYLIVE_PACKAGE_VERSION` in `shinylive/_version/__init__.py` |
| Default assets series | `SHINYLIVE_ASSETS_VERSION_DEFAULT` (e.g. `"0.11.*"`) in the same file |
| Known-good assets version | `SHINYLIVE_ASSETS_VERSION_FALLBACK` (e.g. `"0.11.0"`) in the same file |
| Release branch | `rc-vX.Y.Z` |
| PR title and squash commit | `release: vX.Y.Z` / `release: vX.Y.Z (#N)` |
| Tag | `vX.Y.Z` on the squash commit on `main` |
| GH Release title | `shinylive X.Y.Z` |
| Publish workflow | `.github/workflows/build.yml`, `deploy` job, on `release: published` |
| conda-forge | `conda-forge/py-shinylive-feedstock` (`recipe/recipe.yaml`) |

**The GH Release title gates the publish.** The `deploy` job publishes to PyPI
only if the title starts with `shinylive`, and to TestPyPI if it starts with
`TEST`. Any other title (`v0.9.0`, `py-shinylive 0.9.0`) skips the publish
step while the workflow still shows success. To recover, delete the GH Release
(keep the tag) and create it again with the right title. That fires
`release: published` again.

**Asset tests only run on a release in CI.** Tests marked
`skip_if_not_release` are skipped on PRs and pushes, but the `deploy` job runs
`make test` with them. A broken asset test is first seen in CI after the tag is
pushed, and it blocks the publish. So run them locally before the gate, with
`GITHUB_EVENT_NAME=release make test`. Plain `make test` still skips
`test_assets_available`.

## Phase 0: Get started

1. Find the last release and what changed since:
   ```bash
   gh release view --repo posit-dev/py-shinylive --json tagName,name,publishedAt
   git fetch origin --tags && git log --oneline <last-tag>..origin/main
   ```
2. Read `## [UNRELEASED]` in `CHANGELOG.md`. Suggest the next version:
   - patch (`0.8.13` -> `0.8.14`): only fixes or an assets patch bump;
   - minor (`0.8.13` -> `0.9.0`): new features, new options, a new default
     assets series, or a change in behavior.
   Ask the user to confirm the version.
3. List open PRs (`gh pr list --repo posit-dev/py-shinylive`) and ask if any
   should land first.
4. Scan for release markers and add each to the todo list:
   ```bash
   grep -rn "TODO: release" . | grep -v '\.git/'
   ```
5. Check whether the release touches items shared with r-shinylive (see
   AGENTS.md: the `extension` commands and their JSON, the assets cache folder
   and `versions.json`, and how the assets version is chosen):
   ```bash
   git diff --stat <last-tag>..origin/main -- shinylive/_assets.py shinylive/_assets_version.py shinylive/_version/ shinylive/_deps.py shinylive/_main.py
   ```
   The `extension` commands live in `_main.py` and build their JSON in
   `_deps.py`, so read those diffs for changes to the `extension` output.
   If yes, find the matching r-shinylive PRs and whether they are on CRAN yet
   (`gh pr list --repo posit-dev/r-shinylive --state all --limit 10`,
   `gh release view --repo posit-dev/r-shinylive`). Plan Phase 5.
6. Check for build or dependency changes that the conda-forge recipe copies
   (`git diff <last-tag>..origin/main -- pyproject.toml setup.cfg setup.py`).
   Note them for Phase 4.

## Phase 1: Check the assets version

1. Get the newest Shinylive assets releases:
   ```bash
   gh api repos/posit-dev/shinylive/releases --jq '.[:5][] | "\(.tag_name) \(.published_at)"'
   ```
2. `SHINYLIVE_ASSETS_VERSION_FALLBACK` must be the newest release in the
   `SHINYLIVE_ASSETS_VERSION_DEFAULT` series. It is the version tested at
   package release. Bump it if a newer patch exists.
3. Bump `SHINYLIVE_ASSETS_VERSION_DEFAULT` only if the user wants a new minor
   series (e.g. `0.12.*`). That is a user-facing change and needs a CHANGELOG
   bullet. Patch releases in the series are picked up without a package
   release, so a new assets patch alone does not need a package release.

## Phase 2: Prepare the RC PR

1. Branch from the latest `origin/main`: `git checkout -b rc-vX.Y.Z origin/main`.
2. Set `SHINYLIVE_PACKAGE_VERSION = "X.Y.Z"` in `shinylive/_version/__init__.py`
   (and the fallback from Phase 1, if it changed).
3. In `CHANGELOG.md`, rename `## [UNRELEASED]` to `## [X.Y.Z] - YYYY-MM-DD`
   (today). Do not leave an empty `[UNRELEASED]` header; past releases do not.
   Read the bullets once more for typos, broken links, and missing PR numbers.
4. Run the checks locally. Do not pipe through `tail`; the pipe hides the exit
   code.
   ```bash
   make check
   GITHUB_EVENT_NAME=release make test   # also runs the release-only tests
   ```
5. Commit with `release: vX.Y.Z`, push, and open the PR titled
   `release: vX.Y.Z` against `main`.
6. Wait for CI. Report the state of every check, not a sample:
   ```bash
   gh pr checks <N> --json name,state,link \
     --jq '.[] | select(.state != "SUCCESS" and .state != "SKIPPED")'
   ```
   An empty result means all checks passed.
7. Confirm the PR has only the release commit:
   `gh pr view <N> --json commits --jq '.commits[].messageHeadline'`.

## Phase 3: Pre-release gate, merge, tag, publish

**Before merging, tagging, or creating the GH Release, stop and show the
user:**

- package and version, PR link, CI result;
- the assets default series and fallback version;
- the CHANGELOG section for this version;
- any `TODO: release` markers left (there must be none, or the user deferred
  them);
- the r-shinylive status from Phase 0.

Then ask: "Ready to release **shinylive vX.Y.Z**? This tags `main` and
publishes to PyPI." Do not go on until the user says yes.

After the user says yes:

1. Squash merge the PR. Subject: `release: vX.Y.Z (#N)`.
   ```bash
   gh pr merge <N> --squash --subject "release: vX.Y.Z (#N)"
   ```
2. Tag the squash commit by its SHA. Do not `git checkout main`; in a git
   worktree it fails when another worktree has `main` checked out.
   ```bash
   sha=$(gh pr view <N> --json mergeCommit --jq .mergeCommit.oid)
   git fetch origin && git log -1 --oneline "$sha"   # must be `release: vX.Y.Z (#N)`
   git tag vX.Y.Z "$sha" && git push origin vX.Y.Z
   ```
3. Create the GH Release. The body is the CHANGELOG section for this version,
   without its header. Check the format of past releases first
   (`gh api repos/posit-dev/py-shinylive/releases --jq '.[:3][] | .body'`).
   ```bash
   git show origin/main:CHANGELOG.md \
     | awk '/^## \[X.Y.Z\]/{f=1;next} /^## \[/{if(f)exit} f' > notes.md
   gh release create vX.Y.Z --title "shinylive X.Y.Z" --notes-file notes.md --latest --verify-tag
   ```
4. Watch the `Build and test` run for the release event, and confirm the
   `Deploy to PyPI` job ran its `Publish to PyPI` step (not skipped):
   ```bash
   gh run list --workflow build.yml --event release --limit 1
   gh run watch <run-id> --exit-status
   ```
5. Poll PyPI itself; its index can lag a few minutes behind the workflow:
   ```bash
   curl -s https://pypi.org/pypi/shinylive/json | jq -r .info.version
   ```

If the publish fails: find the cause with `gh run view <run-id> --log-failed`.
If the code must change, delete the GH Release and the tag
(`gh release delete vX.Y.Z --cleanup-tag`), fix on `main`, and redo Phase 3.

## Phase 4: conda-forge

About a few hours after PyPI, the conda-forge bot opens a version bump PR on
`conda-forge/py-shinylive-feedstock`.

1. Find it: `gh pr list --repo conda-forge/py-shinylive-feedstock`. Read
   comments on open and recent PRs before you debug anything.
2. The bot only bumps `version` and `sha256`. If Phase 0 found build or
   dependency changes, edit `recipe/recipe.yaml` on the bot PR to match:
   - `requirements.host` must hold the build backend from `[build-system]` in
     `pyproject.toml` (e.g. `hatchling` instead of `setuptools`), because the
     build runs with `--no-build-isolation`;
   - `requirements.run` must match `[project] dependencies` (conda names use
     `_`, e.g. `typing_extensions`).
   If the edit is needed, open an issue on the feedstock right after the
   PyPI publish that says what to change, so it is not lost before the bot
   PR arrives.
3. Wait for its CI, then merge (or ask a maintainer to).

## Phase 5: Downstream follow-ups

Ask which apply:

- **r-shinylive.** If Phase 0 found shared changes, r-shinylive must be
  released to CRAN at about the same time. Otherwise a Quarto document with
  both `shinylive-python` and `shinylive-r` blocks can fail to render. Tell
  the user, and link the r-shinylive PRs or open an issue there.
- **`actions/v1` tag.** If `.github/workflows/deploy-app.yaml` or `examples/`
  changed since the last release, move the tag (see
  `memory-bank/ciAndTooling.md`):
  ```bash
  git tag -f actions/v1 && git push --force origin refs/tags/actions/v1
  ```
- **quarto-ext/shinylive.** If the `extension` commands or their JSON
  changed, check whether the Quarto extension needs an update.
- **py-shiny docs.** If this release is part of a py-shiny release train,
  return to that skill's next phase.

## Common mistakes

| Mistake | What happens | Fix |
|---------|--------------|-----|
| GH Release title `vX.Y.Z` or `py-shinylive X.Y.Z` | Publish step skipped, workflow green, nothing on PyPI | Delete the GH Release (keep the tag), create it with `shinylive X.Y.Z` |
| Tagging the RC branch commit | Tag points at a commit not on `main` | Tag the squash commit on `main` |
| Running plain `make test` locally | `test_assets_available` is skipped; it fails only in the release run and blocks publish | Run `GITHUB_EVENT_NAME=release make test` before the gate |
| Reporting CI from `gh pr checks \| head` | A failing check is hidden | Filter to non-passing checks |
| Merging the bot PR on the feedstock as is after a build backend change | conda build fails with a missing backend | Update `requirements.host` |
| Releasing py-shinylive alone after a shared change | Mixed Quarto documents break | Release r-shinylive at about the same time |
