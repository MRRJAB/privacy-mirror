# Requirements

State: **done** (implemented and tested), **partial**, **not done**.

## Functional

| | Requirement | State | Proof |
|---|---|---|---|
| F1 | Import a PNG, JPEG or WebP by file, drop or paste | done | E2E |
| F2 | Detect credentials, personal, financial and medical data, faces, QR codes | done | Backend tests, benchmark |
| F3 | Detect vehicle plates | partial | Rule on the text format only. Not measured |
| F4 | Edit masks: add, move, resize, delete, undo, redo, keyboard | done | E2E and unit tests |
| F5 | Opaque, label, pixelate and blur styles, with a warning | done | Backend tests |
| F6 | Export without metadata, then verify the exported file | done | Backend tests, E2E |
| F7 | Text firewall with stable placeholders | done | Backend tests, E2E |
| F8 | Video: every frame, tracking, timeline, export, verification | done | Backend tests, E2E |
| F9 | Draw extra masks on a video, for a chosen period | done | Backend tests, E2E |
| F10 | Live protection | done, experimental | E2E with a real tab capture in Edge |
| F11 | Built-in and custom policies, JSON import and export | done | Backend tests, E2E |
| F12 | Local LLM, optional | done | Tested with qwen2.5:7b |
| F13 | Local statistics and benchmark view | done | Backend tests |
| F14 | English, French, German, Arabic with right-to-left layout | partial | Main journey only |

## Constraints

| | Constraint | State |
|---|---|---|
| C1 | No paid service, account or key | done |
| C2 | No external connection during an analysis | done. Backend test that blocks sockets, E2E that rejects any remote request |
| C3 | Works offline after installation | done for the engine, see C2 |
| C4 | No telemetry, no detected value in logs or in the database | done, tested |
| C5 | Originals not kept | done, tested |
| C6 | Works on the processor alone | done, measured |
| C7 | Windows first, Linux and macOS portable | Windows 11 tested. The others are **not tested** |
| C8 | Accessible: keyboard, contrast, reduced motion | partial. Designed for it, no audit with a screen reader |
