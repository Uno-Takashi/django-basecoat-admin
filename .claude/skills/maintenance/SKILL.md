---
name: maintenance
description: Periodic maintenance of django-basecoat-admin. Fixes known vulnerabilities first, then updates the Dev Container, the GitHub Actions (pinned to commit SHAs), the Python tools and the vendored assets (Basecoat, Tailwind CSS, Lucide, Chart.js), repairs what an update breaks, looks for new Django and Python versions for the test matrix, and merges small pull requests once CI is green. Asks whether to publish a patch release afterwards. Use when asked for "maintenance", "update the dependencies", "security patches", "upgrade", or when called by bulk-maintenance.
metadata:
  internal: "true"
---

# maintenance: security fixes, dependencies, new versions of Django and Python

Read `docs/development.md` and `.specify/memory/constitution.md` first; their rules apply here.

- Everything runs in the Dev Container. Notes and logs go to `.maintenance/` (git-ignored).
- `<D>` is today's date (`date +%F`), used in branch names.
- **Ask** only where this file says **ask** (`AskUserQuestion`; as a subagent of bulk-maintenance, stop there and return
  the question as "waiting for the user"). Decide everything else and explain it in the pull request.
- One small pull request per section, from a fresh `origin/main`. Never push to `main`.
- **Merging**: `gh pr merge --merge` once every CI check is green. Never merge a red or undecided pull request.
- Only versions that were published at least a day ago, like the `cooldown` of Dependabot.
- CI stays on Linux.

**The limits in `pyproject.toml` belong to the users.** `dependencies` and `requires-python` get no upper limits, and their
lower limits do not rise because something newer exists. Only `[dependency-groups]` follows the newest versions.

## 1. Prepare

1. `git status` is clean on `main`, then `git pull --ff-only`. If it is not clean, **ask** and leave it alone.
2. `mkdir -p .maintenance`, and write the present versions to `.maintenance/before.md`: `uv tree --outdated --depth 1
   --all-groups`, `npm --prefix frontend outdated`, `.devcontainer/devcontainer-lock.json`, every `uses:` in
   `.github/workflows/`.
3. `gh pr list --state open`. Take a pull request of Dependabot in its section below: merge it when CI is green, or close it
   with "included in #N" when yours replaces it. Leave those of people alone.

## 2. Security (`fix/security-<D>`)

```bash
uv export -q --frozen --no-hashes --no-emit-project --all-groups --format requirements-txt > .maintenance/req.txt
uvx pip-audit -r .maintenance/req.txt
npm --prefix frontend audit
gh api repos/{owner}/{repo}/dependabot/alerts --jq '.[] | select(.state=="open") | [.security_advisory.severity, .dependency.package.name] | @tsv'
```

The last one fails while the alerts of the repository are off; say so in the report.

Upgrade what has a fix (`uv lock --upgrade-package NAME`, or the version in `frontend/package.json`), run §6 and merge this
before anything else. Judge by where the code runs: Chart.js and Basecoat are shipped to browsers, Python tools and the other
npm packages only run here. **A problem in a shipped file calls for a release (§8).** Report what has no fix yet.

A vulnerability of Django itself is not ours to fix: projects choose their Django. Update `uv.lock` for the tests.

## 3. Dev Container and CI (`ci/maintenance-<D>`)

1. `npx --yes @devcontainers/cli upgrade --workspace-folder .` updates the lock file. For a new major version of a feature,
   or a newer Ubuntu image, read the release notes, use a pull request of its own, and merge it only after `devcontainer
   build --workspace-folder <checkout>` has passed on the host.
2. Actions are pinned to commits, with the version as a comment. For each `uses:` take the newest release (`gh api
   repos/OWNER/ACTION/releases/latest --jq .tag_name`) and its commit (`gh api repos/OWNER/ACTION/commits/TAG --jq .sha`), and
   change it in both workflows. Read the notes for renamed inputs.
3. gitleaks is an image with a fixed version and digest in `ci.yml`, which Dependabot does not see: compare it with `gh api
   repos/gitleaks/gitleaks/releases/latest --jq .tag_name`, and change `docs/development.md` with it. If it finds a real key,
   stop and **ask**: the key has to be revoked before anything else.
4. `uvx --from actionlint-py actionlint .github/workflows/*.yml && uvx zizmor --offline .github/workflows`

`release.yml` runs only for a release. After a change to it, rehearse it on `main` with
`gh workflow run release.yml -f bump=patch -f target=nowhere`, which publishes nothing. It needs an entry `## Unreleased` in
`CHANGELOG.md`.

## 4. Python tools (`build/python-<D>`)

`uv lock --upgrade && uv sync --frozen`. After an update of Playwright, install its browsers again: `uv run playwright install
--with-deps --only-shell chromium firefox webkit`. A newer Ruff may format differently; keep that in a commit of its own.

## 5. Assets (`build/assets-<D>`)

These versions are exact in `frontend/package.json`, and the built files are committed.

| Package | What it does here |
|---|---|
| `basecoat-css` | The look: its styles and components |
| `tailwindcss`, `@tailwindcss/node`, `@tailwindcss/oxide` | Build the stylesheet and give the colour scales. Always the same version for all three |
| `lucide-static` | The icons |
| `chart.js` | The charts, shipped as it is |

1. Change the version, `npm --prefix frontend install`, `npm --prefix frontend run build`. The build also renews
   `THIRD_PARTY_NOTICES.md`.
2. Basecoat gets a pull request of its own. Read its changelog, take pictures before and after with `scripts/screenshot.py` (light,
   dark, `--mobile`, `--language ar`) and **look at them**. If the look changes, the pictures go into the pull request with
   `gh pr-artifact publish`. A clear change of the look: **ask**.
3. `git grep -n "OLD VERSION"` finds where the documents name it.
4. An icon that disappears breaks projects that use its name. Compare the names in `src/basecoat_admin/data/`, and list missing ones in
   `CHANGELOG.md`.

## 6. Checks

Run them at the same time where the computer allows it, and fix the cause until all pass:

```bash
uv run ruff check . && uv run ruff format --check .
npm --prefix frontend run check
uv run pytest -m "not e2e"
for browser in chromium firefox webkit; do E2E_BROWSER=$browser uv run pytest tests/e2e -n 4; done
uv run nox -s lowest package
```

CI runs all combinations of Django and Python.

## 7. New versions of Django and Python (`feat/django-X.Y`, `feat/python-X.Y`)

Compare the matrix with <https://www.djangoproject.com/download/#supported-versions> and `uv python list --only-downloads`.

- **A new Django**, from its first release candidate: run the tests with it, put differences into `compat.py`, and compare its
  admin templates with ours (`django/contrib/admin/templates`): new blocks, ids and classes have to be here too.
- **A new Python**, once Django supports it.
- The versions are in `noxfile.py` (`MATRIX`, `e2e`, `package`), `.github/workflows/ci.yml`, the classifiers in `pyproject.toml`,
  `README.md`, `docs/` and `CHANGELOG.md`. `git grep -nE "6\.1|3\.15"` finds them, with the newest versions of today.
- **Dropping** a version that has reached its end of life takes it away from users: **ask**.

## 8. Release (ask)

Did something that users install change (a shipped file, a fix, a new Django or Python)? Then **ask** "Publish X.Y.Z with these
updates?", and on a yes follow [the release skill](../release/SKILL.md). Updates of tools need no release.

## 9. Report and clean up

```markdown
## maintenance <D>
- Security: fixed <packages / none>; left <package, severity, where it runs, why / none>
- Merged: #N title …
- Left open: #N title, reason
- Versions: Basecoat <a> → <b> · Chart.js · icons · Django and Python in the matrix · Actions (majors)
- Visible changes: <what, with pictures / none>
- Release: <X.Y.Z / no, why>
- Checks: ruff · assets · tests · Chromium, Firefox, WebKit · lowest · package · CI (name what failed or was skipped)
- For you to do: …
```

Go back to `main`, delete merged local branches and `artifacts/`, and keep `.maintenance/`.
