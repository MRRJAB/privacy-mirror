# Contributing

Thank you for helping. Three rules come before everything else:

1. **Invented data only.** No real screenshot, name, account or credential in issues, tests, pictures or commits. Tests assemble fake credentials at run time so that no scanner, and no reader, can mistake them for real ones.
2. **Nothing leaves the computer.** No telemetry, no remote call during an analysis, no detected value in a log.
3. **Honest results.** Tune on the `dev` split only. Do not change the `test` split to improve a score. Report what got worse.

## Set up

Run `scripts/setup.ps1` or `scripts/setup.sh`, then `scripts/test.ps1` or `scripts/test.sh`.

For the interface with live reload, start the backend (`backend/.venv/Scripts/python -m app.main` from `backend/`), then `npm run dev` in `frontend/`, and open <http://127.0.0.1:5173>.

## Add a detection rule

1. Write a failing test in `backend/tests/test_text_detection.py`, with positive and **negative** examples.
2. Add the rule in `backend/app/detectors`. Bound every quantifier: a test checks that the patterns stay linear on hostile input.
3. Measure: `python scripts/generate_dataset.py`, then `python scripts/run_benchmarks.py --split dev --modes C --details`.
4. A new category also needs a severity in `backend/app/policies/builtin.py` and a name in `frontend/src/components/ui.tsx`.

## Change the API

Edit `backend/app/models/schemas.py`, run `python scripts/export_openapi.py`, then `npm run types` in `frontend/`. The TypeScript types are generated, do not edit them.

By contributing you agree that your work is licensed under Apache-2.0.
