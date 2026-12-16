# Privacy Mirror: working rules

Local-first privacy firewall. Python engine in `backend/`, React interface in `frontend/`, served together on `127.0.0.1:8765`.
Read `docs/IMPLEMENTATION_STATUS.md` for the current state and `docs/ARCHITECTURE.md` for the structure.

## Permanent constraints

- No paid service, account, API key, telemetry or remote call during an analysis.
- Never log, store or return a detected value outside the response that needs it. No original file is kept.
- Only synthetic data in code, tests, pictures and issues. Fake credentials are assembled at run time (`tests/conftest.py`, `datasets/generator/values.py`).
- No decorative button, invented result, silently ignored exception, or disabled test.
- Never claim full security, compliance or a platform that was not tested. Windows 11 is the only tested one.
- The LLM only adds findings. `tests/test_fusion_invariants.py` protects this rule.
- Live Shield never shows a captured frame. On doubt, cover the view.
- Ask before a commit, a push, a publication, a system-wide installation or a model download.

## Commands

```powershell
scripts\setup.ps1 ; scripts\start.ps1          # install, run
scripts\test.ps1 -Browser msedge               # everything except the LLM test
scripts\test.ps1 -Fast                         # seconds, no real models
cd backend; .venv\Scripts\python -m pytest -q -m llm      # needs Ollama
cd backend; .venv\Scripts\ruff check . ..\scripts ..\datasets ..\benchmarks --config pyproject.toml
backend\.venv\Scripts\python scripts\run_benchmarks.py --split dev --modes C --details
cd frontend; npm run site:build; npm run site:test       # website and web edition, production files in a subfolder
backend\.venv\Scripts\python scripts\build_windows.py  # ZIP file and SHA-256 in release/
backend\.venv\Scripts\python benchmarks\web_edition.py --set dev --details
backend\.venv\Scripts\python benchmarks\field_set.py --set eval --edition desktop --details   # labelled data, 4 languages. Set final is closed
backend\.venv\Scripts\python benchmarks\browser_set.py --set a --details   # pages drawn by Edge. Set d is the control set
```

## Conventions

- Contracts live in `backend/app/models/schemas.py`. After a change: `scripts/export_openapi.py`, then `npm run types`. Never edit `frontend/src/types/api.ts`.
- Text offsets are Python code points. In TypeScript, slice with `Array.from(text)` (`features/codepoints.ts`).
- Labels and entity types live in `backend/app/detectors/spec/entities.json`. `detectors/fields.py` and `frontend/src/web/fields.ts` must stay equivalent.
- After a change of the Python rules: `scripts/export_web_rules.py`. Never edit `frontend/src/web/rules.json`.
- Patterns need bounded or possessive quantifiers, and a negative test.
- Interface texts use short sentences and no promise. Colours come from the tokens in `styles/index.css`. Severity is never shown by colour alone.
- Detectors are tuned on the `dev` split only. `--details` is refused on `test`. A new detector version needs a new full benchmark run before any number is published.
- After a dependency change: `uv pip compile pyproject.toml --extra dev --universal --generate-hashes -o requirements.lock`.

## Traps already met

- Windows Smart App Control blocks unsigned native libraries (spaCy's `thinc`, some `uvx` launchers). Choose another library, do not change the setting.
- Windows slows down background processes (EcoQoS). `app/core/platform.py` opts out, otherwise OCR is 5 to 7 times slower.
- PowerShell 5.1 drops an empty string given as an argument, and removes double quotes in arguments passed to `python -c`.
