<p align="center"><img src="docs/assets/banner-github.png" alt="Privacy Mirror: think before you share" width="100%"></p>

# Privacy Mirror

**Public Beta.** [Website](https://mrrjab.github.io/privacy-mirror/) · [Try it in your browser](https://mrrjab.github.io/privacy-mirror/app/) · [Download for Windows](../../releases/latest)

A local privacy firewall for what you are about to share. Privacy Mirror finds keys, accounts, names and faces in a
screenshot, a screen recording or an AI prompt, masks them, and checks the exported file again.

It runs on your computer, on the processor alone, with no account, no paid service and no telemetry.

![A synthetic screenshot is analysed, masked and compared](docs/assets/demo.gif)

*Recorded from the real application on a synthetic picture. Every value is invented.*

## Use it

| | Privacy Mirror Web | Privacy Mirror Desktop |
|---|---|---|
| Start | [Open the web edition](https://mrrjab.github.io/privacy-mirror/app/) | [Download the ZIP file](../../releases/latest), extract it, open `Start Privacy Mirror.cmd` |
| Runs on | A recent browser. Tested with Edge and Chrome on Windows 11 | Windows 11, 64 bits. No Python, Node.js or administrator right |
| Screenshots | Yes, with fewer detectors: no faces, no QR codes, fewer names | Yes |
| AI prompts, videos, Live Shield, own policies | No | Yes |
| Text languages | English, French, German. Arabic is partial | English, French, German. Arabic is weaker |
| Recall on the same 68 test pictures | 92.3 % | 96.2 % |
| Recall on 120 screens in four languages | 93.4 % | 94.1 % |

Both process your files on your own device. The start file of the desktop edition is not signed: **Windows refuses it when Smart App
Control is on.** Keep that protection, and use the web edition or the source code instead. Details:
[release notes](docs/RELEASE_NOTES.md), [deployment report](docs/DEPLOYMENT_REPORT.md).

## What works today, in the desktop edition

| | State | What it does |
|---|---|---|
| Smart Screenshot | Working | Detects, lets you edit the masks, rewrites the pixels, exports a new file without metadata, verifies that file |
| AI Firewall | Working | Replaces sensitive values with stable placeholders such as `[PERSON_001]`. You copy the result, nothing is sent |
| Video Protection | Working, slow | Checks every frame, follows moving values, exports a new MP4, decodes it again to verify it |
| Live Shield | Experimental | Shows a protected copy of a window that you can share. New scenes take 1 to 3 seconds |
| Privacy policies | Working | Six built-in policies, plus your own words, domains and priorities. Import and export as JSON |
| Local language model | Optional | Second opinion through Ollama. Can only add findings, never remove one |

## Measured results

68 synthetic pictures, 261 annotated values, `test` split never used for tuning, Intel Core i7-13620H, no GPU.

| Analysis | Precision | Recall | F1 | Credentials fully hidden | Median time |
|---|---|---|---|---|---|
| OCR + rules | 98.3 % | 89.3 % | 93.6 % | 100.0 % | 1.29 s |
| OCR + rules + name model | 98.4 % | 95.0 % | 96.7 % | 100.0 % | 1.18 s |
| **OCR + rules + name model + vision + context** (default) | 97.3 % | 96.2 % | 96.7 % | 100.0 % | 1.24 s |

**Read these numbers with care.** The pictures are synthetic, clean, few, and drawn by the same author as the detectors.
Real screenshots are more varied: expect lower results. On a second set, 120 screens in English, French, German and Arabic that were never used for
tuning, the desktop edition found 94.1 % of the values and 93.8 % of the passwords, keys and cards. The web edition found 93.4 % and 87.5 %.
Arabic is the weakest language (88.5 %). Our target of 95 % for clearly labelled credentials was not reached on this set. Method, per-category results, video, live and LLM measurements:
[benchmarks/BENCHMARK_REPORT.md](benchmarks/BENCHMARK_REPORT.md).

## Run from the source code

You need Python 3.12 or 3.13, Node.js 22 or later, and about 1 GB of disk. FFmpeg is needed for videos only.

**Windows** (tested on Windows 11)

```powershell
git clone https://github.com/MRRJAB/privacy-mirror.git
cd privacy-mirror
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

**Linux and macOS** (scripts provided, not tested by the author yet)

```bash
scripts/setup.sh
scripts/start.sh
```

The application opens at <http://127.0.0.1:8765>. If the port is taken, use `start.ps1 -Port 8766` or `start.sh 8766`.

### What is downloaded, and when

Only during the installation:

| What | Size | From | Optional |
|---|---|---|---|
| Python and npm packages, pinned and checked by hash | about 700 MB on disk | pypi.org, npmjs.com | no |
| Name recognition model | 135 MB | huggingface.co | yes, asked first |
| Face detection model | 0.2 MB | github.com | yes, asked first |
| Arabic text recognition model | 8 MB | modelscope.cn | yes, asked first |

The other text recognition models come with the Python package. The models are pinned by SHA-256 and none of them executes
remote code. After that, the application works offline.

### Optional local language model

```bash
ollama pull qwen2.5:7b
```

Then choose *Advanced (local LLM)*. On our small subset it hid slightly more sensitive area, made more false alerts and was
about twice as slow, so it is not the default.

## How it works

![Architecture](docs/assets/architecture.svg)

1. The browser page sends the picture to a server that listens on `127.0.0.1` only.
2. OCR reads the text. Rules with checksums, context rules, a name model, a face detector and a code reader look for sensitive values.
3. Overlapping findings are merged. A merge can enlarge a mask, never shrink it.
4. You review, change or draw masks. Nothing is exported without your action.
5. Pixels are overwritten and a new file is encoded from the pixel array, so no metadata or thumbnail can follow.
6. The exported file is analysed again from scratch.

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md). What is detected, partial or unsupported: [docs/DETECTION.md](docs/DETECTION.md).

## Know the limits

- **No detector finds everything.** Look at the result before you share it. A score of 0 means that the checks found nothing, not that the file is safe.
- A value without any context, such as an unlabelled code name, cannot be recognised. Add it to a custom policy.
- In a recording, a secret typed without a label is recognised only once it is long enough. Its first characters can appear in the frames before.
- Identity, passport and account numbers need a label, such as `CIN` or `Compte`. A number alone is not reported, to avoid false alerts.
- Arabic works with standard fonts. It is weaker than the other languages, and partial in the web edition. Handwriting is not read.
- A picture turned by 90 degrees is read. A recording or a shared window that is turned is not.
- Vehicle plates are found only when OCR reads them as text. There is no plate detector for photographs.
- Blur and pixelation can sometimes be reversed. Use the opaque mask.
- Sound is not analysed, and is removed from exported videos by default. PDF and Word files are not supported.
- Live Shield cannot protect a window that you share directly from another application.
- A privacy policy in this application is a set of priorities. It is not a GDPR or any other compliance certificate.

## Develop

```powershell
scripts\test.ps1 -Browser msedge      # every check, with an installed browser
scripts\test.ps1 -Fast                # without the real models and the browser
cd frontend ; npm run site:dev        # website and web edition
```

[FINAL_AUDIT.md](FINAL_AUDIT.md) (what was checked, fixed, and what is still missing), [CONTRIBUTING.md](CONTRIBUTING.md), [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md),
[ROADMAP.md](ROADMAP.md), [SECURITY.md](SECURITY.md).

## Licence

[Apache-2.0](LICENSE). Third-party components: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
