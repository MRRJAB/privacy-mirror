# Third-party notices

Privacy Mirror is licensed under Apache-2.0. It relies on the components below. None of them requires a payment or an
account. Versions are those of the lock files.

## Models

| Model | Licence | How it is obtained |
|---|---|---|
| PP-OCRv6 small (PaddleOCR), converted to ONNX | Apache-2.0 | Inside the `rapidocr` package |
| arabic_PP-OCRv5_rec_mobile (PaddleOCR), ONNX conversion by RapidOCR | Apache-2.0 | Downloaded on request from modelscope.cn, pinned by SHA-256. Included in the Windows package |
| YuNet `face_detection_yunet_2023mar` (OpenCV Zoo) | MIT | Downloaded on request, pinned by SHA-256 |
| `distilbert-base-multilingual-cased-ner-hrl` (Davlan), int8 ONNX conversion by Xenova | **AFL-3.0** | Downloaded on request, pinned by SHA-256, **not redistributed here** |
| qwen2.5:7b or another Ollama model | Apache-2.0 for qwen2.5:7b, check the others | Installed by the user, optional |

If you redistribute Privacy Mirror with the models included, read the AFL-3.0 licence first.

## Python, used at run time

FastAPI 0.168 (MIT), Starlette 1.10 (BSD-3-Clause), Uvicorn 0.57 (BSD-3-Clause), websockets 17 (BSD-3-Clause), Pydantic 2.14 (MIT),
python-multipart (Apache-2.0), Pillow 13 (MIT-CMU), NumPy 2.5 (BSD-3-Clause and others), OpenCV headless 5.1 (Apache-2.0),
ONNX Runtime 1.32 (MIT), RapidOCR 3.10 (Apache-2.0), zxing-cpp 3.2 (Apache-2.0), HTTPX 0.29 (BSD-3-Clause), psutil 7 (BSD-3-Clause),
Shapely 2.2 (BSD-3-Clause), pyclipper 1.4 (MIT), OmegaConf 2.4 (BSD).

The OpenCV wheel contains FFmpeg libraries under LGPL-2.1. Privacy Mirror does not use them.

## Interface, included in the build

React 19 (MIT), Recharts 3 (MIT), Lucide icons (ISC), Geist and Geist Mono fonts (SIL OFL 1.1, licence text in `demo/fonts`).

## Privacy Mirror Web, served with the website

Tesseract.js 7 and tesseract.js-core 7 (Apache-2.0), which contain Tesseract (Apache-2.0) and Leptonica (BSD-2-Clause). English, French, German
and Arabic language data from `@tesseract.js-data/eng`, `fra`, `deu` and `ara` (MIT packages, Tesseract data under Apache-2.0).

## Windows package

Python 3.12 embeddable package (PSF-2.0), Microsoft Visual C++ runtime from the `msvc-runtime` package (Microsoft redistributable terms),
and the Python packages above. The licence files stay in `runtime` and in `packages\*.dist-info`. The FFmpeg library of the
OpenCV wheel is removed.

## Development only

Vite, Vitest, Tailwind CSS, ESLint, typescript-eslint, Testing Library, jsdom, openapi-typescript, pytest, Ruff (MIT); TypeScript, Playwright,
pip-audit (Apache-2.0); Matplotlib (PSF-based), whose DejaVu fonts (Bitstream Vera licence) draw the synthetic pictures.

## External program

FFmpeg is started as a separate program for videos. It is not distributed with this project. The settings page of the
Windows package can download the "essentials" build of gyan.dev (GPL-3.0). Another build can have another licence.

## Data

The dataset, the demo scenes and the drawn face were created for this project. They contain no real person and no third-party picture.
