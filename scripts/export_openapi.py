"""Write docs/openapi.json; the TypeScript types are generated from it (npm run types)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402
from app.models import schemas  # noqa: E402

spec = app.openapi()
# Models that travel inside multipart fields are not referenced by any route: publish them too.
for model in (schemas.ImageRedactionRequest, schemas.VerificationRequest):
    full = model.model_json_schema(ref_template="#/components/schemas/{model}", mode="validation")
    spec["components"]["schemas"].update(full.pop("$defs", {}) | {model.__name__: full})
target = ROOT / "docs" / "openapi.json"
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"wrote {target}")
