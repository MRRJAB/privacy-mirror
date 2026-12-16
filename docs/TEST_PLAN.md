# Test plan

| Level | Where | What it proves |
|---|---|---|
| Unit | `backend/tests/test_text_detection.py`, `test_engines.py` | Validators, rules with positive and negative examples, OCR confusion, linear patterns, fusion, score, redaction |
| Invariants | `test_fusion_invariants.py` | The LLM cannot remove, shrink or downgrade a rule finding |
| Labels and reading | `test_fields.py`, `test_reading.py` | Labels in four languages, country formats, negative cases, Arabic pictures, doubts announced |
| Pipeline with real models | `test_image_pipeline.py` | Synthetic pictures through OCR, masks, export and verification. Two pictures that differ only under the masks give byte-identical files |
| API and security | `test_api.py` | Token, `Host`, `Origin`, limits, hostile files, no value in errors, logs or database, no external socket |
| Defects found by the audit | `test_audit_regressions.py` | One case per defect listed in `FINAL_AUDIT.md` |
| Video, live, LLM | `test_video_live_llm.py` | Tracking, export, frame by frame verification, cancellation, covered view on failure, injection in a document |
| Interface logic | `frontend/tests/unit` | Mask history and geometry, code points, stream reading, token renewal, translations |
| Browser | `frontend/tests/e2e` | Real backend, real analysis: every page, protect, export, import again, stale file, bad file, policy, firewall, video, live capture, no Ollama, right-to-left, phone width, no remote request. `controls.spec.ts` uses every control once, and stops the engine during a live capture |
| Quality | `scripts/run_benchmarks.py` | Precision, recall, hidden area, latency, memory on the synthetic set |
| Quality, second source | `benchmarks/browser_set.py` | The same on pages drawn by a real browser, and what stays visible in the exported file |
| Labelled data, four languages | `benchmarks/field_set.py` | Both editions on the same screens, per category and language, and what stays visible in the exported file |

Markers: `models` (real OCR and models), `video` (FFmpeg), `llm` (Ollama). A missing component gives a *skipped* test, never a passed one.

## Not covered

- Linux and macOS, Firefox and Safari. Edge on Windows 11 is the only browser used.
- Real photographs, handwriting, scripts other than Latin and Arabic.
- Sharing the protected window in Teams, Zoom, Meet or OBS. It is an ordinary browser window, but this was not tried.
- Screen reader audit, long sessions of several hours, several users at once.
