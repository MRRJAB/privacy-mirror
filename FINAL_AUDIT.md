# Final audit

Version 0.1.0, 2026-12-16, before the first commit. Windows 11, Intel Core i7-13620H, 32 GB, Microsoft Edge, no GPU.

The audit was done by the same assistant that wrote the code, starting again from the requirements and from the running application. It is not
an external review. Every result below comes from a command that was really run. What was not tried is listed as such.

## Summary

| Question | Answer |
|---|---|
| Does the application work? | Yes, for the journeys tested here: pictures, texts, videos, policies, statistics. Live Shield works and stays experimental |
| Tests on the final code | 225 run, 225 passed, 0 failed, 0 skipped |
| Defects found and corrected | 22, although every test was green before the audit |
| Detection, `test` split | Precision 98.4 %, recall 92.7 %. 7 % of the values are missed |
| Detection, new pages never used for tuning (set d) | Precision 100 %, recall 92.5 %. 3 values of 40 missed and still readable in the export, all person names |
| External connection during an analysis | None observed |
| Secret or personal data in the files to commit | None found |
| Ready for a first commit | Yes, with the limits below. Nothing was committed or published |

**A user must still look at the result before sharing it.** Roughly one value out of thirteen is missed on clean synthetic pictures, and real screenshots are harder.

## How it was checked

| Point | What was run |
|---|---|
| Source code | Full reading of `backend`, `frontend/src`, `scripts`, `demo`, workflows |
| Real start | `python -m app.main` and the built interface, in Edge through Playwright, with an empty data folder |
| Every control | `frontend/tests/e2e`: the buttons, lists, sliders and imports of the nine pages, each with its real effect |
| New pictures | `benchmarks/browser_set.py`: 52 web pages drawn by Edge in four sets, with other fonts, layouts and wording than the development dataset |
| Exported pictures | Comparison of the pixels of each annotated value before and after export, and a new analysis of the exported file |
| Mask edges | `label=value` words in 8 Windows fonts and 2 sizes, 80 cases |
| Video | 45 frames: a cut every two frames, a secret visible in one frame, scrolling, a cross-fade, variable frame rate. OCR on every exported frame |
| Live | 48 frames of random scenes through the real WebSocket, OCR on every frame shown. Engine killed during a real tab capture |
| Network | Connections of the server and its child processes sampled every 20 ms during the video, live, LLM and text runs. A test that refuses any non-local socket. A browser test that refuses any remote request |
| Repository | `detect-secrets`, a search for names, e-mail addresses, user paths, and the metadata of every picture |
| Dependencies | `npm audit`, `pip-audit` on the lock file, `pip check` |

## Defects found and corrected

| | Defect | Effect | Proof of the correction |
|---|---|---|---|
| 1 | AI Firewall: two quick clicks on a value could apply the older answer | **Leak**: the interface said "masked" and the copied text still held the name | E2E |
| 2 | AI Firewall: text edited during a check | The protected version of the old text was offered for copy | E2E |
| 3 | Masks started too late inside a word such as `DB_PASSWORD=Orchid…` in fixed-width fonts | **Leak**: edge of the first letter visible in 9 cases of 80, now 0 | `test_mask_covers_the_first_letter…` |
| 4 | Video: the 30 minute limit was applied only when another video was opened | The original stayed on the disk | `test_forgotten_video…` |
| 5 | Video: closing the tab did not delete it | The original stayed on the disk | E2E |
| 6 | Score of 0 when a mask had been moved away from the secret | False reassurance | E2E, unit |
| 7 | Blurred credentials counted as protected in the score | False reassurance | E2E, unit |
| 8 | A late answer could be attached to the next picture | Wrong result shown | E2E |
| 9 | Verification of the "label" style accepted original pixels | A failed mask could pass | `test_label_check…` |
| 10 | A placeholder could repeat one already present in the text | Two people under one name | `test_placeholder…` |
| 11 | Video: the export was never read again by the detectors | A missed value was not reported. 10 frames are now read again | E2E |
| 12 | Pictures turned by 90, 180 or 270 degrees gave no finding and no warning | Silent miss | `test_turned_picture…` |
| 13 | Pale text on a transparent background was not seen | Silent miss | `test_pale_text…` |
| 14 | Missed: `pass: "…"`, passwords in `docker`, `mysql`, `curl`, in a sentence, on the next line, in Arabic; some French salaries; columns of tokens | Silent miss | 13 cases |
| 15 | False alarms: integrity hashes, version numbers, IBAN digits read as a card, `getpass("Password: ")`, totals read as addresses | Needless masks | 10 cases |
| 16 | 4,800 tokens in a text: 264 s, and findings merged into 8 blocks | Unusable. Now 0.6 s and 4,800 findings | `test_list_of_tokens…` |
| 17 | The comma after an address was masked with it | Damaged text | E2E |
| 18 | Changing the policy or the mode after an analysis had no effect and no message | Misleading | E2E |
| 19 | A saved policy appeared only after the two second check of Ollama | An old version could be exported | E2E |
| 20 | Too large upload without a declared size: error 400 instead of 413 | Wrong message | `test_oversized…` |
| 21 | `scripts\test.ps1 -Llm` always failed, because PowerShell 5.1 drops an empty argument | Documented command unusable | The command itself, run below |
| 22 | The grid of the benchmark chart crossed the border of its panel | Cosmetic | Screenshot |

## Results on the final code

### Tests

`scripts\test.ps1 -Llm -Browser msedge`

| Suite | Run | Passed | Failed | Skipped |
|---|---|---|---|---|
| Backend, with the real OCR, name, face and video engines and a real local LLM | 186 | 186 | 0 | 0 |
| Interface logic | 16 | 16 | 0 | 0 |
| Browser, real backend | 23 | 23 | 0 | 0 |

Backend line coverage 95 %. Ruff, ESLint and TypeScript: no finding. `npm audit` and `pip-audit`: no known vulnerability on this date.

### Detection

| Set | Pictures / values | Precision | Recall | Credentials and cards found | Harmless pictures with an alert |
|---|---|---|---|---|---|
| `test` split, generator of the project | 68 / 261 | 98.4 % | 92.7 % | 44 of 44, all fully hidden | 0 of 16 |
| Set d, pages drawn by Edge, never used for tuning | 14 / 40 | 100.0 % | 92.5 % | 9 of 9 | 0 of 4 |

Before the corrections, the first browser set gave a recall of 90.8 % and the second 84.1 %, with only 6 of 11 credentials found in the second.
Set d was measured once after the last change of a detection rule, then a second time after correction 3, which only widens masks: the findings were the same.
Its three misses were not corrected. All sets were written by the author of the detectors, and they are small.
Details: [benchmarks/BENCHMARK_REPORT.md](benchmarks/BENCHMARK_REPORT.md).

### Video, live, network

| Check | Result |
|---|---|
| Frames of the test video where OCR reads a credential, an account or a contact: source / export | 24 of 45 / **0 of 45** |
| Live frames shown where OCR reads one of these values | **0 of 48** |
| New live scene, benchmark: median / maximum | 1.3 s / 2.5 s |
| Engine killed during a capture | Both windows covered, reason displayed |
| 16 busy processes on 16 logical cores | Analysis in 2.2 to 3.6 s, live in 1.0 to 1.9 s, no refusal |
| Addresses contacted by the server and its child processes | `127.0.0.1` only |
| Analysed values in the log / in the database | None / none |
| Files left after the deletion of a video | None |
| Call without token, from another origin, with another `Host` | Refused (403). WebSocket closed |

### Repository

`detect-secrets` reported 15 files. Each alert was read: category names, invented examples, regular expressions, and the SHA-256 of the models. No real
credential, name, e-mail address, user path or identifying picture metadata was found in the files that Git would add. `gitleaks`, used by the CI, was **not** run here.

## What is missing or partial

| Subject | State |
|---|---|
| Vehicle plates | **Partial.** Recognised as text only. No detector for photographs. Not measured |
| Professional badges | **Partial.** Only through their text, their code or a face. Never tested on a badge |
| Faces | Tested on drawn faces only, not on photographs |
| Names without context, BIC, identity numbers | Weak: 83 %, 0 of 4 and 4 of 8 on the `test` split |
| Video | 3.6 frames per second when everything moves. Final detection on 10 exported frames, not on all. A turned recording is not read. No LLM. The first characters of a secret typed without a label can appear |
| Video files after a killed process | The temporary copy stays until the next start of the application |
| Live Shield | Experimental. Not tried with Teams, Zoom, Meet or OBS. A value that the detectors miss is shown |
| Sound | Not analysed. Removed by default |
| PDF and Word files | Not supported. Optional in the requirements |
| French, German, Arabic | Main journey only. Not reviewed by native speakers |
| Linux, macOS, Firefox, Safari | Scripts exist, **never tried** |
| Continuous integration, GitHub Pages | Written, **never executed** |
| Accessibility | Keyboard tested. No audit with a screen reader |
| Real screenshots and real videos | **Never tested.** Only synthetic content was used, as required |
| LinkedIn video | Script written, not recorded. A real GIF exists |
| External security review | Not done |

## Compliance matrix

**Done**: implemented and proven by a test or a measurement. **Partial**: the limit is given. **Different**: another solution was chosen, with the reason.
**Not tried**: exists, but was never executed. Section numbers are those of the initial request.

### 3. Constraints

| Requirement | State | Evidence or limit |
|---|---|---|
| No paid service, account or key | Done | No such dependency. Everything here ran without one |
| Licences checked | Done | `THIRD_PARTY_NOTICES.md`. The name model is AFL-3.0 and is not redistributed |
| Processor only, GPU optional | Done | All measurements, except the optional LLM managed by Ollama |
| Heavy models loaded on first use, memory limited | Done | Peak 957 MB in default mode |
| Mode without LLM, optional mode with LLM | Done | E2E without Ollama, test with qwen2.5:7b |
| Windows first, portable | Partial | Windows 11 only. Others not tried |
| No transfer, telemetry or tracking | Done | Network checks above |
| Originals not stored, values not logged | Done | Tests, log and database searched |
| Temporary files deleted | Done | Corrections 4 and 5. Limit: killed process |
| Offline after installation | Done | Sockets refused in a test. The computer itself was not disconnected |
| No decorative button, invented result or disabled test | Done | `controls.spec.ts`. Conditional skips exist only for missing components, none was used |

### 4 to 6. Preparation, architecture, structure

| Requirement | State | Evidence or limit |
|---|---|---|
| Planning and status documents, `CLAUDE.md` | Done | Root and `docs/` |
| `ARCHITECTURE.md` and `IMPLEMENTATION_STATUS.md` at the root | Different | In `docs/`, to keep the root readable |
| React, strict TypeScript, Vite, Tailwind, Lucide, Recharts | Done | `package.json` |
| FastAPI, Pydantic, Uvicorn, Pillow, OpenCV, NumPy | Done | `requirements.lock` |
| PaddleOCR or Tesseract | Different | PaddleOCR models, run by RapidOCR on ONNX Runtime |
| Presidio, spaCy, GLiNER | Different | DistilBERT on ONNX and own rules. Windows Smart App Control blocked a library needed by spaCy |
| MediaPipe or light face model | Done | YuNet |
| SQLite without sensitive values | Done | `stats_hold_no_value`. Words of a custom policy are stored, and the page says so |
| Docker | Not done | Optional |
| Requested folder structure | Done | |

### 7. Smart Screenshot

| Requirement | State | Evidence or limit |
|---|---|---|
| Drop, file, paste. PNG, JPEG, WebP | Done | E2E, API tests |
| Preview, progress, framed areas, classification | Done | Progress follows the real stages |
| Choose, add, move, resize, delete areas | Done | E2E |
| Text, word positions, confidence | Done | Positions inside a word are estimated |
| Coordinates after resize, zoom, rotation | Done | Tests, set a to d at 1 to 2 times density |

### 8 and 9. Detection and context

| Requirement | State | Evidence or limit |
|---|---|---|
| Names, e-mail, phone, address, birth date, identity numbers | Done | Weak on names and identity numbers, see above |
| IBAN, card (Luhn), salary, amounts | Done | Checksums tested |
| BIC | Partial | Needs a label. 0 of 4 on the `test` split, 2 of 2 on the browser sets |
| Keys, tokens, JWT, GitHub, AWS, passwords, connection strings, private keys, sessions, internal addresses | Done | 100 % of 44 and of 9 on the two control sets. Not a promise for other formats |
| Faces, QR codes, barcodes | Partial | Drawn faces only |
| Vehicle plates, badges | Partial | See above |
| Confidential, customer, HR, medical, project information | Partial | Needs a visible cue |
| Merge, deduplication, reason, documented confidence | Done | `test_fusion_invariants.py`, `docs/ARCHITECTURE.md` |
| Three modes | Done | Benchmark A to D |
| LLM: validated JSON, no tool, cannot remove a finding, resists instructions in a document | Done | Invariant and real model tests. Other phrasings of an attack may behave differently |

### 10 to 13. Score, masks, metadata, policies

| Requirement | State | Evidence or limit |
|---|---|---|
| Five levels, score from 0 to 100, published formula, failed detectors counted | Done | `docs/ARCHITECTURE.md`. Corrections 6 and 7 |
| Four mask styles, warning on blur and pixelation | Done | |
| Protect all, selection, undo, redo, comparison, margin | Done | E2E |
| Pixels really replaced, no hidden layer | Done | Two pictures that differ only under the masks give identical files |
| Export analysed again, remaining risks reported | Done | |
| EXIF, GPS, device, author, comments, thumbnail, XMP, IPTC | Done | Listed by category, never with their value |
| Six modes, custom words, domains, levels, JSON | Done | E2E |
| No claim of legal compliance | Done | Stated on the page |

### 14 and 15. Video and Live Shield

| Requirement | State | Evidence or limit |
|---|---|---|
| MP4, MOV, WebM in, protected MP4 out | Done | 180 s, 300 MB |
| Every frame checked, tracking, timeline, progress, cancel, comparison | Done | Identical frames reuse the result, and the interface counts them |
| One-frame secret, quick cuts, moving areas | Done | Tests and the 45 frame video |
| Sound and metadata removed | Done | `ffprobe` on the exported file |
| Verification | Partial | Masks on all frames, detectors on 10 |
| Capture only after consent, immediate stop | Done | Dialog of the browser. The automated test selects the tab by itself |
| No unverified frame, cover on failure or delay | Done | Tests, engine killed. No mask reused on a new scene |
| Measured rate and delay | Done | Shown on the page |
| Protected window for OBS and meetings | Partial | The window works. These applications were not tried |

### 16 and 17. AI Firewall and interface

| Requirement | State | Evidence or limit |
|---|---|---|
| Analyse, explain, replace, copy, export, stable pseudonyms | Done | Corrections 1, 2 and 10 |
| Text and pictures | Done | UTF-8 and UTF-16 |
| Nine pages | Done | [docs/screenshots](docs/screenshots) |
| Dark, light, responsive, keyboard, error messages | Done | Edge only |
| Scan animation linked to the real analysis | Done | |
| English first, French, German, Arabic with right-to-left | Partial | Main journey |

### 18 to 20. Dataset, benchmark, API

| Requirement | State | Evidence or limit |
|---|---|---|
| About 100 annotated examples, seed, 13 scenarios, harmless pictures | Done | 136 pictures, separate templates for `dev` and `test` |
| Difficulty levels | Partial | All present, but overlapping areas appear in 2 pictures only |
| Modes A to D, all requested measures, charts, dashboard | Done | Mode D on 17 pictures. 0 frames refused |
| Versioned API, OpenAPI, generated types, limits, cancellation | Done | `docs/openapi.json` |

### 21 to 25. Security, tests, installation, open source

| Requirement | State | Evidence or limit |
|---|---|---|
| Threat model, 15 listed threats | Done | `docs/THREAT_MODEL.md` |
| Local only, token, `Host` and `Origin`, no CORS | Done | Refusals above |
| Real content checked, limits, FFmpeg without shell | Done | API and video tests |
| Unit, integration, E2E, edge cases, privacy tests, coverage of 80 % | Done | 225 tests, 95 % |
| Setup, start, test and data scripts, locked versions | Done | Windows. Installation from a clean copy was tried before this audit, not again. The `.sh` scripts were not tried |
| Workflows, templates, community files | Not tried | The files exist. Nothing ran on GitHub |

### 26 to 30. Demo, brand, report

| Requirement | State | Evidence or limit |
|---|---|---|
| Static demo, five scenes, presented as a recording, no import | Done | Opened locally, no error, no remote request. Not published |
| Logo, palette, banners, diagram, GIF, texts | Done | `docs/` |
| 45 to 60 s video | Partial | Script only |
| Final report | Done | This file and `docs/IMPLEMENTATION_STATUS.md` |

## Reproduce

```powershell
scripts\test.ps1 -Llm -Browser msedge                                   # every test. Without Ollama, leave out -Llm
backend\.venv\Scripts\python scripts\run_benchmarks.py --llm-examples 17
backend\.venv\Scripts\python benchmarks\browser_set.py --set d
scripts\start.ps1                                                       # then: node scripts\capture_pages.mjs
```

## Recommended before publication

1. Try the application on your own screenshots, and look for what it misses.
2. Let the CI run on a private repository first. It includes `gitleaks`.
3. Try Live Shield with the meeting application you use, before relying on it.
4. Ask someone else to review the code and the masks.
