# Security policy

## Report a vulnerability

Use **Security > Report a vulnerability** on the repository page (GitHub private reporting). Do not open a public issue, and never include real
personal data or a working credential. This is a volunteer project: there is no guaranteed response time and no bounty.

Most useful reports: a way to recover masked content from an exported file, a website reaching the local engine, a detected value in a log or in the
database, a network connection during an analysis, a file outside the data folder being read or deleted, an original frame shown by Live Shield.

A missed detection is a quality problem, not a vulnerability: use the *Missed or wrong detection* issue form, with invented values.

## What the application enforces

- The server listens on `127.0.0.1`. `Host` and `Origin` are checked against an allow-list, CORS is off, and every call needs a token drawn at start-up.
- Pictures and texts stay in memory. Videos use a random folder under `data/tmp`, deleted on close, cancel, failure, expiry, start-up and shutdown.
- Detected values are never logged, stored or returned in reports. Validation errors do not repeat the input.
- File types are checked by content. Size, resolution, duration and time are limited.
- FFmpeg runs without a shell, with fixed arguments and local file protocols only.
- The optional language model is reached on a loopback address only, has no tools, and cannot remove a finding.
- The page has a strict content security policy and loads nothing from another host.

## What it does not protect against

Other programs running under your account, a compromised computer, a malicious browser extension, recovery of deleted temporary videos from the disk, and
values that the detectors miss. Details: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

Only the latest version receives fixes.
