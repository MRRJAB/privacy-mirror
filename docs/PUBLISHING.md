# Publish the repository, the website and the Windows package

Nothing is published automatically. Everything below is free for a public repository: GitHub Pages, Actions and Releases.

## 1. GitHub CLI, once

```powershell
winget install --id GitHub.cli
gh auth login --web --git-protocol https --scopes workflow
gh auth status
git config user.email "<id>+<account>@users.noreply.github.com"   # from github.com/settings/emails: commits are public, with their e-mail address
```

Answer in the browser page that opens. The `workflow` permission is needed because the repository contains workflows. Open a new terminal after the installation.

## 2. Check

```powershell
scripts\test.ps1 -Browser msedge
backend\.venv\Scripts\python scripts\build_windows.py
git add . ; git status              # no data, no .env, no model, nothing from release/
```

## 3. Repository and website

```powershell
git commit -m "Privacy Mirror 0.2.0"
git branch -M main
gh repo create privacy-mirror --public --source . --push --description "Find and mask secrets in a screenshot before you share it. In the browser or on Windows, processed on your own device."
$repo = gh repo view --json nameWithOwner --jq .nameWithOwner
gh api -X POST "repos/$repo/pages" -f build_type=workflow
gh workflow run pages.yml
gh run watch
```

The address is `https://<account>.github.io/privacy-mirror/`. The links of the page follow the name of the repository by themselves.

## 4. Release

```powershell
gh release create v0.2.0 release\PrivacyMirror-0.2.0-Windows-x64.zip release\SHA256SUMS.txt --title "Privacy Mirror 0.2.0" --notes-file docs\RELEASE_NOTES.md
```

Publish the release before the website: the download button contains the version of `frontend/package.json`. The size is `PACKAGE_SIZE` in `frontend/vite.site.config.ts`.

## 5. Settings

```powershell
gh repo edit --homepage "https://<account>.github.io/privacy-mirror/" --add-topic privacy,security,redaction,ocr,local-first,screenshot
gh api -X PUT "repos/$repo/private-vulnerability-reporting"
```

- **General > Social preview**: upload `docs/assets/banner-github.png`.
- If push protection reports a secret, look at it before anything else. All examples are invented, but a real one could have been added since.
- Check the LinkedIn preview with the [Post Inspector](https://www.linkedin.com/post-inspector/).

## Next versions

Change the version in `frontend/package.json`, `backend/pyproject.toml` and `backend/app/__init__.py`, update `CHANGELOG.md` and `docs/RELEASE_NOTES.md`, then repeat 2, 4 and the Pages workflow.

## See the website locally

```powershell
cd frontend ; npm run site:build ; node tests/site/server.mjs 4180     # http://127.0.0.1:4180/privacy-mirror/
```

After a change of the detection rules in Python: `backend\.venv\Scripts\python scripts\export_web_rules.py`, then `npm test`.
Recorded examples: `backend\.venv\Scripts\python scripts\build_demo.py`. Banners: `node scripts/capture_media.mjs`.
