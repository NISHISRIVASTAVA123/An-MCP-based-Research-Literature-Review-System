# Live Academic Database Retrieval Verification Report

**Test Cases Covered:** `LIVE-RET-01`, `LIVE-RET-02`, `LIVE-RET-03`  
**Execution Artifacts:** `test-artifacts/phase10/test-results/track_cd_live_verification.json`, `phase9_and_crossdomain_live_results.json`

---

## 1. Primary Scenario L1 (`LIVE-RET-01`, `LIVE-RET-02`, `LIVE-RET-03`)

**Topic:** *Explainable Artificial Intelligence in Clinical Decision Support Systems* (`2020–2026`, `max_papers=4` per query, real `stdio` MCP execution)

- **Initial Provider Retrieval (`LIVE-RET-01`):**
  - OpenAlex: `4` records (HTTP 200)
  - Crossref: `4` records (HTTP 200)
  - arXiv: `7` records (HTTP 200)
  - Semantic Scholar: Initial `HTTP 429` rate limit triggered bounded backoff retries (`0.05s`, `0.10s`) and isolated provider error logging without crashing the workflow (`Retrieval summary: Raw=15, Unique=15`). Subsequent counterevidence queries brought cumulative canonical records in the isolated L1 workspace to **`70` unique papers** (`openalex=44`, `semantic_scholar=15`, `arxiv=7`, `crossref=4`).
- **Open-Access Full-Text Document Acquisition (`LIVE-RET-02`):**
  - Screened **`10` included**, `0` excluded, `5` needs review.
  - Downloaded & parsed **`9` real full-text PDFs** via arXiv (`arxiv.org/pdf/...`) and MDPI (`mdpi-res.com/...pdf`).
  - Paywalled publisher link (`sciencedirect.com/.../pdf` -> `HTTP 403`) was respected without bypass and cleanly fell back to `abstract_only`.
  - Evidence distribution in `ClaimEvidenceRelationship` (`360` total links): `115` `level_1_fulltext_verified`, `8` `level_2_fulltext_unverified`, `237` `level_3_abstract_supported`, `0` invalid promotions.
- **Live Counterevidence Retrieval (`LIVE-RET-03`):**
  - Generated **`3` candidate gaps** and evaluated **`55` real counterevidence assessments** grounded in retrieved studies; report readiness classified honestly as `ready_with_limitations` (`moderate` evidence adequacy) and exported both `.md` and `.audit.json`.

---

## 2. Bounded Cross-Domain Smoke Retrieval (`Scenarios L2, L3, L4`)

Executed in `run_remaining_live_checks.py` (`max_papers=2` per provider query, `0` LLM calls):

| Scenario | Domain | Topic | Providers Queried | Unique Papers Retrieved | Failures / Notes |
|---|---|---|---|---|---|
| **L2** | Cybersecurity | Federated Learning for Privacy-Preserving Intrusion Detection Systems | OpenAlex (`2`), arXiv (`0`) | **`2`** | Zero failures |
| **L3** | Environmental AI | Deep Learning for Satellite-Based Flood Detection and Mapping | OpenAlex (`2`), arXiv (`0`) | **`2`** | Zero failures |
| **L4** | Education Technology | Large Language Models for Automated Educational Feedback | OpenAlex (`2`), arXiv (`4`) | **`6`** | Zero failures |
