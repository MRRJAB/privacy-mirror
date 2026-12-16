# Architecture

![Components](assets/architecture.svg)

## Overview

One Python process serves the built interface and a versioned API on `127.0.0.1`. There is no database of content, no queue and no second service.

| Folder | Role |
|---|---|
| `backend/app/api` | HTTP and WebSocket routes. No detection logic |
| `backend/app/detectors` | One module per source of evidence: secrets, personal data, context, names, local LLM, OCR, faces, codes |
| `backend/app/engines` | Detection pipeline and fusion, risk score, redaction, verification |
| `backend/app/services` | Files, metadata, jobs, video, live sessions, local store |
| `backend/app/policies` | Base severities and built-in policies |
| `backend/app/models/schemas.py` | Every contract. Source of `docs/openapi.json` and of the TypeScript types |
| `frontend/src` | React interface: `pages`, `features`, `components`, `services`, `i18n` |
| `datasets`, `benchmarks` | Synthetic data generator, metrics, report |
| `frontend/src/web`, `frontend/site` | Privacy Mirror Web and the website |
| `backend/app/desktop.py`, `scripts/build_windows.py` | Start of the Windows package, and its construction |
| `demo` | Static page that replays recorded results, published with the website |

## Analysis of a picture

1. `services/image/loader.py` checks the real format and the limits, applies the EXIF orientation, removes transparency and returns a pixel array.
2. RapidOCR returns lines with boxes. A picture whose text is turned by 90, 180 or 270 degrees is turned for reading, and the boxes are turned back. `ocr/layout.py` rebuilds lines, columns and character positions.
3. `detectors/document.py` builds one text document in which every character knows its rectangle. An OCR-tolerant shadow of the text lets
   rules match `0` and `O` without changing offsets.
   Lines in Arabic letters are read again by a second recognition model (`ocr/arabic.py`) and put back in reading order.
   `detectors/fields.py` looks for the labels of `detectors/spec/entities.json` in four languages, then for a value of the right kind beside the
   label, under it, or in its column. Labels are compared after `detectors/folding.py` removed case, accents and usual reading errors.
4. Rules, context and names each return spans: category, range, confidence and the *kind* of that confidence.
5. `engines/detection/fusion.py` merges overlaps. The covered range never shrinks, and a rule is always described by the strongest evidence.
6. Faces and codes are added. The policy sets the severity. `engines/detection/reading.py` describes how well the text was read. The score is computed.

The stream endpoint sends an event when each stage really starts and ends, which is what the interface animates.

## Privacy Mirror Web

`frontend/vite.site.config.ts` builds the website and replaces `services/api` by `web/engine.ts`. The screenshot page does not know the
difference. Tesseract.js reads the picture in a worker, after `web/ocr.ts` has turned it into dark text on white. `web/detect.ts` applies
`web/rules.json`, which `scripts/export_web_rules.py` generates from the Python patterns; a test compares both editions on the same texts.
`web/fields.ts` is the same label search as in Python. The Arabic language data is loaded only when the first reading leaves doubtful areas.
The canvas overwrites the pixels and encodes a new PNG or JPEG. Workers, WebAssembly and language data come from the site itself, and the
content security policy of the page refuses every other address.

## Windows package

A folder with the embeddable Python of python.org, the pinned packages and the built interface. `app/desktop.py` takes a free port from 8765
to 8774, opens the browser, refuses a second copy, and stops on *Quit* or after one hour without a request. Data and optional
parts go to `%LOCALAPPDATA%\PrivacyMirror`. `services/components.py` downloads a part on request only, and checks its SHA-256 before use.

## Score

`100 × (1 − Π(1 − wᵢ))`, with wᵢ = severity weight (0.05, 0.15, 0.35, 0.65) × (0.6 + 0.4 × confidence), plus a fixed penalty for each detector
that failed or is missing. One critical finding is enough for the *Critical* level. Text that was hard to read, not readable or incomplete adds a
penalty too. Zero is possible only when nothing was found and nothing failed, and it is shown in a neutral colour, with an advice to look at the picture.

## Video

FFmpeg decodes to raw frames through a pipe. Each frame is compared with the last one that was read, at full resolution. An identical frame
reuses the result, otherwise the changed rows are read again. Tracks join findings over time, fill short gaps and mask slightly more than what was seen.
The output is a new H.264 file without metadata and, by default, without sound. Every exported frame is then decoded and its masks are checked. Ten of them are also read again by all the detectors.

## Live Shield

The browser captures after its own permission dialog. One JPEG frame at a time goes through a local WebSocket. The server answers with a rewritten frame, or with
a refusal that covers the view. The page never displays the captured frame. The protected window receives only rewritten frames, and covers itself after 10 seconds
without a new one.

## Decisions

| Decision | Reason |
|---|---|
| ONNX Runtime only, no PyTorch | Smaller, works on any processor, one runtime to audit |
| RapidOCR instead of Tesseract or PaddleOCR | Plain pip install on Windows, models included, Apache-2.0 |
| DistilBERT ONNX with a small tokenizer instead of spaCy, Presidio or GLiNER | On the development computer, Windows Smart App Control blocked an unsigned library needed by spaCy. Security settings were not changed. Presidio depends on spaCy, GLiNER on PyTorch |
| Stateless picture and text routes | Nothing to delete, nothing to leak between requests |
| Polling for video jobs | Simpler than a second channel, and a job lasts seconds or minutes |
| SQLite for counters and custom policies only | No content is ever stored |
| One fixed slate colour for masks | Visible on light and dark pictures, and independent of the content |
| Opt-out of Windows power throttling for our own process | In the background, Windows made OCR 5 to 7 times slower |
