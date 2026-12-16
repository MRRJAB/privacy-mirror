# Deployment report

Version 0.1.0, 2026-12-16. State: **published as a Public Beta.** This report describes that version and its measurements. Since 2026-12-17 the website and the web edition are version 0.2.0. The Windows package is still 0.1.0.

- Website: <https://mrrjab.github.io/privacy-mirror/>
- Web edition: <https://mrrjab.github.io/privacy-mirror/app/>
- Windows package: <https://github.com/MRRJAB/privacy-mirror/releases/tag/v0.1.0>

## What was added

| Part | Choice | Reason |
|---|---|---|
| Website | Static pages built by Vite, for GitHub Pages | Free, no server |
| Privacy Mirror Web | The screenshot studio of the application, with another engine: Tesseract.js in a worker, and the Python rules exported to TypeScript | One interface and one source of rules |
| Windows package | ZIP file with the official embeddable Python, the pinned packages, the interface and a start file | See below |
| Optional parts | Name model and FFmpeg, downloaded from the settings page, pinned by SHA-256 | Explicit consent, smaller package |

PyInstaller and Tauri were considered. Both produce an unsigned executable, and Tauri still needs the Python engine beside it. The
embeddable Python is signed by the Python Software Foundation, and the result is a folder that anyone can read.

## Tests that were run

| Check | Result |
|---|---|
| Browser rules against the Python rules, 37 invented texts | Same findings, same ranges |
| Production website served from `/privacy-mirror/`, Edge and Chrome | 8 of 8 tests in each |
| Real OCR, detection, opaque masks, export, verification | Every mask pixel of the exported PNG has the fill colour. No metadata block |
| Network isolation | Only GET requests to the site itself. A second analysis works offline. The security policy refuses other sites, in the page and in a worker |
| Storage | Display settings only. No cookie, cache or database |
| Windows package: clean folder with a space and accents, empty profile, PATH limited to Windows | Starts in 7 s, opens the browser, uses the next port when 8765 is taken, stops without leaving a process |
| Windows package: existing interface suite, video and Live Shield included | 23 of 23 |
| Windows package: libraries | The Visual C++ runtime is loaded from the package, not from the computer |
| FFmpeg download from the settings page | Real download, checked and installed in 59 s |
| Package with the mark of an Internet download, Smart App Control on | **Blocked by Windows**: "dangerous file extension from the web" |

## Accuracy of the web edition

Measured once on pictures that were never used to adjust it, with the metrics of the desktop benchmark.

| Pictures | Precision | Recall | Credentials fully hidden | Median time |
|---|---|---|---|---|
| `test` split, 68 pictures, 261 values | 97.4 % | 86.6 % | 42 of 44 | 1.1 s |
| Control set, 14 web pages, 40 values | 100 % | 82.5 % | 9 of 9 | 1.1 s |

The first analysis also loads the engine, about 7 MB. The misses are mostly names. Faces and QR codes are never found.

## Not done, or not verified

- **A clean Windows computer.** Neither Windows Sandbox nor a virtual machine was available. The clean folder and empty profile come close, not further.
- The name model was copied for the package test instead of downloaded again. Its address and SHA-256 are those of the development setup.
- Windows without Smart App Control, and the SmartScreen warning it can show.
- Firefox, Safari, phones (only the layout was checked at 375 px), and real screenshots.
- GitHub Pages cannot send security headers: the policy is in the page, and framing by another site cannot be refused.
- A publisher signature. [SignPath Foundation](https://signpath.org/) signs open source projects for free, on application.
