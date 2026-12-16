# Project plan

## Goal

Let someone check, in a few seconds and without sending anything, what a screenshot, a recording or a prompt reveals, and share a copy without it.

## Priorities, in order

Confidentiality and security, real functioning, reliability, code quality, detection quality, user experience, performance, visual impact, visibility.

## Phases

| Phase | Content | State |
|---|---|---|
| 0 | Environment audit, licences, architecture, contracts | done |
| 1 | Smart Screenshot: detection, masks, export, verification | done |
| 2 | AI Firewall | done |
| 3 | Interface: studio, policies, analytics, settings, status | done |
| 4 | Video Protection | done |
| 5 | Live Shield | done, experimental |
| 6 | Synthetic dataset, benchmark, report | done |
| 7 | Scripts, CI, documentation, static demo, visuals | done. CI has not run yet, because nothing was pushed |

## Definition of done

A feature is done when it works in the running application, has tests that use the real engine where it matters, fails visibly, and has its limits written down.

## Risks

| Risk | Answer |
|---|---|
| Results on real screenshots are lower than on the synthetic set | Stated next to every number. First item of the roadmap |
| A user trusts a score of 0 | Explained under the score, and in the verification report |
| A dependency changes its licence or disappears | Versions and hashes are locked |
