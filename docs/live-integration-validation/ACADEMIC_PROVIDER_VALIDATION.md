# Track L1 — Academic Provider Live Connectivity, Deduplication & Resilience Report

**Track ID:** `L1`  
**Status:** `PASSED_WITH_FINDINGS` (`LIVE-DEF-01` fixed & verified in Stage D; `LIVE-DEF-05` documented as external provider limitation)  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (+ `criteria_evaluator.py` `LIVE-DEF-01` fix)  
**Evidence Sources:**
- [`stage_b_l1.json`](../../test-artifacts/live-validation/provider-results/stage_b_l1.json)
- [`http_audit.jsonl`](../../test-artifacts/live-validation/provider-results/http_audit.jsonl)
- [`http_audit_stage_d.jsonl`](../../test-artifacts/live-validation/provider-results/http_audit_stage_d.jsonl)
- [`stage_d_summary.json`](../../test-artifacts/live-validation/stage_d_summary.json)

---

## 1. Cumulative Provider Execution Telemetry (Stages B + C + D: `57 / 120` HTTP)

| Host | Stage B + C HTTP | Stage D HTTP | Combined Total | HTTP 200 | HTTP 429 / 403 | Notes |
|---|---:|---:|---:|---:|---:|---|
| `api.openalex.org` | 10 | 6 | **16** | 16 | 0 | 100% reliable search & DOI resolution |
| `api.semanticscholar.org` | 17 | 3 | **20** | 1 | 19 (`429`) | Public tier rate-limited without `S2_API_KEY`; 1 CE `200 OK` |
| `api.crossref.org` | 3 | 0 | **3** | 3 | 0 | Reliable metadata retrieval (`~6.7s` avg) |
| `export.arxiv.org` | 6 | 7 | **13** | 13 | 0 | Fast API (`< 1s`); Stage B phrase-quote quirk noted |
| `ieeexplore.ieee.org` | 1 | 0 | **1** | 1 | 0 | Stage B OA PDF (`2.54 MB`, 20p) |
| `arxiv.org` | 2 | 1 | **3** | 3 | 0 | Stage C + Stage D OA PDFs (`2006.16789v2`, `2112.14466v2`, `2107.03178v1`) |
| `www.sciencedirect.com` | 0 | 1 | **1** | 0 | 1 (`403`) | Paywalled publisher link cleanly respected without bypass |
| **Total** | **39 / 80** | **18 / 40** | **57 / 120** | **37** | **20** | Zero unauthorized requests |

---

## 2. Stage B + C Retrieval & Deduplication Behavior

- **Stage B Smoke:** OpenAlex (`4`), Crossref (`4`), arXiv (`0` due to exact multi-word phrase quoting in direct provider call), S2 (`429` after 3 retries). `8` raw deduplicated to `6` canonical works; OpenAlex DOI lookup verified (`10.1109/icicds70526.2026.11604744`).
- **Stage C Autonomous:** `14` raw retrieved (`arXiv 6`, `Crossref 4`, `OpenAlex 4`, `S2 failed [429]`), merged into `13` unique initial papers (`100%` within `2020–2026`). Isolated from `20` Stage 5 counterevidence papers (`33` total DB rows).

---

## 3. Stage D Verification of Screening Fix (`LIVE-DEF-01`)

Re-evaluating Stage C's persisted `13` real papers (`D0`) with the patched `ScreeningCriteriaEvaluator`:
- **Off-domain *"Artificial Intelligence in Finance..."* (`doi_5115eb566c4f982e3bc31dac`):** Changed from `included (0.825)` -> **`excluded (0.85)`** (*"Insufficient domain alignment: paper lacks core topic qualifiers (clinical, federat) and matches only generic methodology terms."*).
- Non-domain generic XAI/physics/imputation papers similarly rejected cleanly, while genuine clinical medical XAI studies (*Pancreatic Cancer*, *Reproductive Medicine*) remained `included`.
- In live Collaborative (`D2`) and Guided (`D3`) runs against live OpenAlex + arXiv results, `12` initial papers produced `1` strictly included study with zero off-domain gap contamination.
