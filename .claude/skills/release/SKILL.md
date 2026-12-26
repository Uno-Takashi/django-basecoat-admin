---
name: release
description: Publish a new version of django-basecoat-admin on PyPI and GitHub. Chooses the version, prepares the release pull request (version, dated changelog entry, README), rehearses the release workflow, publishes the GitHub release that uploads to PyPI through trusted publishing, and checks that the files on PyPI and in the release are the same and install. Asks before anything is published. Use when asked to "release", "publish a version", "put it on PyPI", or when maintenance decides on a patch release.
metadata:
  internal: "true"
---

# release: publish X.Y.Z

The steps are those of "A release" in `docs/development.md`. **A version on PyPI can never be replaced**, so **ask** before §4
and stop when anything is unclear. Commands run in the Dev Container.

## 1. Choose the version

```bash
git switch main && git pull --ff-only && git fetch --tags
git log --oneline --first-parent "$(git describe --tags --abbrev=0 2>/dev/null || git rev-list --max-parents=0 HEAD)"..HEAD
```

[Semantic Versioning](https://semver.org/). The public interface is
`specs/001-basecoat-admin-theme/contracts/public-api.md`, and also the names of icons and of the template blocks.

| Change | Before 1.0 | From 1.0 |
|---|---|---|
| Something is removed, renamed or behaves differently | minor | major |
| New options, components, versions of Django or Python | minor | minor |
| Fixes, updated assets | patch | patch |

Say which one you chose and why. **Ask** if two of them are defensible.

## 2. The release pull request (`release/X.Y.Z`)

1. `__version__` in `src/basecoat_admin/__init__.py`. It is the only place.
2. `CHANGELOG.md`: "Unreleased" becomes `## X.Y.Z (YYYY-MM-DD)`. The workflow looks for exactly this form. Compare the entries
   with the log of §1, write them for users, and mark what they have to change.
3. `README.md` and `docs/`: status, installation, versions.
4. ```bash
   uv run ruff check . && uv run ruff format --check . && npm --prefix frontend run check
   uv run pytest && uv run nox -s package
   ```
5. Open the pull request and merge it with `gh pr merge --merge` when every check is green.

## 3. Rehearse

```bash
git switch main && git pull --ff-only
gh run list --workflow ci.yml --branch main --commit "$(git rev-parse HEAD)"    # then: gh run watch ID --exit-status
gh workflow run release.yml --ref main          # builds and checks, publishes nothing
gh run list --workflow release.yml --limit 1    # then: gh run watch ID --exit-status
```

Both have to succeed. The release stops by itself when CI has not passed for this commit on `main`.

## 4. Publish (ask)

Write the notes to a file: the entry of the changelog, `pip install django-basecoat-admin`, and links to the documentation of the tag.

**Ask** "Publish django-basecoat-admin X.Y.Z on PyPI and GitHub?" and show the notes. Only on a yes:

```bash
gh release create vX.Y.Z --target "$(git rev-parse HEAD)" --title X.Y.Z --notes-file NOTES.md
gh run list --workflow release.yml --event release --limit 1    # then: gh run watch ID --exit-status
```

If the workflow stops before the upload to PyPI, nothing is public there: fix the cause, and **ask** before you delete the
release and its tag to try again. After the upload, only a new version helps. Withdrawing one (*yank*) is up to the user.

## 5. Check what was published

```bash
dir=$(mktemp -d) && gh release download vX.Y.Z --dir "$dir" && ls "$dir"        # one wheel, one .tar.gz
curl -fsS https://pypi.org/pypi/django-basecoat-admin/X.Y.Z/json | jq -r '.urls[] | "\(.digests.sha256)  \(.filename)"' | (cd "$dir" && sha256sum -c -)
cd "$dir" && uv run --no-project --isolated --refresh --with django-basecoat-admin==X.Y.Z python -c 'import basecoat_admin; print(basecoat_admin.__version__)'
```

PyPI can take a minute to show a new version. Then look at <https://pypi.org/project/django-basecoat-admin/>: the pictures of the README load
and its links lead to the tag.

## 6. Report

The version, both addresses, the result of each check in §5, and what users have to change.
