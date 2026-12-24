# Final backend regression

Source: `main` at `205a28b741e5a50ba3625356f8497ce8c0a7e7c1`, with the uncommitted Phase 11R-G/H/I source and test changes. The original local `prompts/` directory was excluded from runtime and modification scope.

## Execution

- Environment: Windows, repository virtual environment (`Python 3.14.5`).
- Command: `backend\env\Scripts\python.exe backend/tests/run_offline.py --junitxml=C:/Users/bhavy/AppData/Local/Temp/opencode/rm-closure-backend.xml`. The runner calls `python -m pytest -c <repo>/pytest.ini <repo>/backend/tests -q --tb=line -r s` in a temporary runtime directory.
- Isolation: independent SQLite databases and runtime directories for PDF staging/storage, report exports and quota state. Hosted calls and paid usage disabled, hosted/academic API keys blanked, external HTTP proxy directed to loopback. Tests named `test_live_llm_*` operate on mocks and synthetic fixtures.

**Final replay: 211 passed, 0 failed, 0 skipped, 0 warnings reported, 268.66 s (0:04:28), exit 0** against the final working tree. The suite grew from 189 to 211 tests; the 22 new regression tests cover concurrent confirmations, persistence failure boundaries, control-plane races, worker lease transfer, staged PDF extraction and negative uploads, all thirteen declared intervention payloads, post-commit resume recovery and historical-workflow project takeover. Existing suites were strengthened to the exact-approval and fenced-commit contracts.

The isolated baseline at `205a28b` passed **189 tests** in **491.48 s**. Two intermediate full replays each surfaced one failure before the final pass: rejected final-report regeneration left a blocking checkpoint (**1 failed, 206 passed**, 269.66 s), and a new historical-gap fixture omitted a required `original_automated_classification` value (**1 failed, 208 passed**, 279.09 s). Both root causes were corrected and verified through targeted reruns before the final replay.

## Verified boundaries

| Boundary | Evidence |
|---|---|
| Concurrent confirmations | Real file-backed SQLite; different sessions and overlapping threads. Same preview and different previews of the same version allow one intervention. The winner's edit is preserved; dependent stage, lineage and checkpoint changes are durable once. |
| Control-plane concurrency | Resume and project transfer contend with intervention persistence; older failed/cancelled runs cannot mutate a project subsequently controlled by another run. |
| Failure recovery | Failure before mutation, after edit, after invalidation and after checkpoint changes; retry uses the original preview after complete rollback. A failed post-commit auto-resume is followed by a successful retry without duplicating the intervention. |
| Cross-project isolation | Referenced artifacts and nested payload IDs are resolved against research-request ownership. Tests also reject foreign stage invocation and historical workflow mutation. |
| Worker fencing | A delayed actual MCP strategy-generation stage cannot commit after lease transfer; replacement execution persists the strategy. Stage attempt and owner are checked at SQL commit. |
| Final approval | Required reviewed digest and version, backend generation identity, generic approve/resume rejection, stale upstream science, critical validation, active lease, cancelled and historical cases, concurrent/repeat requests, legacy partial-completion reconciliation and report immutability. |
| PDF extraction | Real synthetic PyMuPDF document, checksum/path/ID, preserved original abstract provenance, new current full-text page-level passage, duplicate/invalid/expired/wrong-paper handling, and retry after document persistence failure. |
| Phase 9 historical results | Benchmark datasets, ground truth, formulas and histories remain in the regression scope. The changes do not rerun live benchmarking or update historical scientific outputs. |

See [safety report](FINAL_SAFETY_AND_INTEGRITY_REPORT.md) for reproduction, implementation and limits. A fresh hosted live smoke and other database engines were not exercised.
