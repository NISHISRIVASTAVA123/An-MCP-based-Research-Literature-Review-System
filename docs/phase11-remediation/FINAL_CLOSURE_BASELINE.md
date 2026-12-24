# Phase 11R-G/H/I initial isolated baseline

Source: `205a28b741e5a50ba3625356f8497ce8c0a7e7c1` (`main`). Git status before changes showed only the untracked `prompts/` directory. Backend and browser runtime executed from a temporary `git archive HEAD` checkout. The checkout had no local `.env`; hosted LLM was explicitly disabled (`LLM_ENABLED=false`, `LLM_ALLOW_PAID_USAGE=false`, empty hosted API key). E2E used the existing deterministic provider stubs. The three `test_live_llm_*.py` files are mocked client, quota, and evaluation tests; they are part of the offline suite.

Local toolchain: Python 3.14.5 from `backend/env/Scripts/python.exe`, Node 22.12.0, npm 11.16.0. Frontend tests and build used the current checkout with unchanged frontend source at baseline. The built `dist` was copied into the isolated browser checkout.

| Command | Passed | Failed | Skipped | Warnings | Reported duration | Exit |
|---|---:|---:|---:|---|---:|---:|
| `python -m pytest backend/tests/ -q --tb=line -r s` using the Windows virtual environment interpreter | 189 | 0 | 0 | 0 | 491.48 s | 0 |
| `npm.cmd run test` | 31 | 0 | 0 | 1 React `act(...)` warning in `milestone11j_hitl.test.tsx` | 19.69 s | 0 |
| `npm.cmd run build` | TypeScript and Vite passed | — | — | 1 Vite chunk-size warning | Vite 10.65 s; command 39.42 s | 0 |
| `npm.cmd run test:e2e` | 3 | 0 | 0 | 0 reported | 45.7 s | 0 |

Vite 6.4.6 main chunk: **524.69 kB**, **146.81 kB gzip**. Browser assertions did not report console errors, page exceptions, or unexpected HTTP 5xx responses.

The baseline suite passed, but the new file-backed regression run against this revision reproduced two double-apply cases and three partially committed intervention cases: **5 failed, 1 passed, 4 deselected** in **4.64 s**, exit **1**. The before-mutation failure was the only injected failure that rolled back as expected.
