---
name: release
description: Publish a new version of django-basecoat-admin on PyPI and GitHub. Chooses between patch, minor and major, completes the changelog, rehearses the release workflow, starts it to upload to PyPI and to publish the release on GitHub, and checks that the files on PyPI and in the release are the same and install. Asks before anything is published. Use when asked to "release", "publish a version", "put it on PyPI", or when maintenance decides on a patch release.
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

| Change | Version |
|---|---|
| Something is removed, renamed or behaves differently | major |
| New options, components, versions of Django or Python | minor |
| Fixes, updated assets | patch |

Say which one you chose and why. **Ask** if two of them are defensible.

## 2. Prepare `main`

1. `CHANGELOG.md` needs an entry `## Unreleased` above the newest version. Compare it with the log of §1, write it for
   users, and mark what they have to change. It becomes the notes of the release.
2. `README.md` and `docs/`: status, installation, versions.
3. If something is missing, open a pull request and merge it with `gh pr merge --merge` when every check is green.

The version and the date are the work of the workflow.

## 3. Rehearse

```bash
git switch main && git pull --ff-only
gh run list --workflow ci.yml --branch main --commit "$(git rev-parse HEAD)"    # then: gh run watch ID --exit-status
gh workflow run release.yml -f bump=BUMP -f target=nowhere                      # builds and checks, publishes nothing
gh run list --workflow release.yml --limit 1                                    # then: gh run watch ID --exit-status
```

Both have to succeed. The step "Version, changelog and notes" shows the changes and the notes.

## 4. Publish (ask)

**Ask** "Publish django-basecoat-admin X.Y.Z on PyPI and GitHub?" and show the notes. Only on a yes:

```bash
gh workflow run release.yml -f bump=BUMP -f target=PyPI
gh run list --workflow release.yml --limit 1    # then: gh run watch ID --exit-status
```

The workflow stops by itself when CI has not passed for this commit on `main`. If it stops before "Commit and tag",
nothing has changed: fix the cause and start again. If a later job fails, `gh run rerun ID --failed` goes on from there.
After the upload, only a new version helps. Withdrawing one (*yank*) is up to the user.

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
