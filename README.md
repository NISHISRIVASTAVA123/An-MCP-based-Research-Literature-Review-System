# MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review & Research Gap Assessment

**An end-to-end, evidence-grounded scientific literature review, knowledge-graph verification, and research-gap assessment platform orchestrated over the Model Context Protocol (MCP).**

Rather than relying on single-pass Large Language Model (LLM) summaries—which frequently confuse unverified abstract limitations with genuine research opportunities—this framework grounds every extracted scientific finding in verbatim passage coordinates, constructs a typed Evidence Knowledge Graph, executes adversarial **counterevidence searches**, performs **claim-level graph verification**, and applies **non-compensatory literature coverage gates** before classifying or reporting a research gap.

---

## Key Capabilities & Why It Matters

| Challenge in Conventional LLM Reviews | How This Framework Solves It |
|---|---|
| **False Research-Gap Identification:** Abstract limitations are often mistaken for open problems already solved elsewhere. | **Phase 5 Adversarial Counterevidence Search** actively searches for refuting/qualifying studies across four academic providers using a strict 3-level evidence hierarchy (`full-text passage` > `abstract` > `metadata-only`). |
| **Hallucinated Claims & Broken Citations:** Free-form prose drops provenance or invents paper titles/metrics. | **Phase 2 & 6 Strict Grounding** links every extracted finding, metric, and claim to immutable `EvidencePassage` text spans, page numbers, sections, and SHA-256 verified source PDFs. |
| **Blindness to Missing Literature Coverage:** Partial search failures or small samples look artificially authoritative. | **Phase 7 Non-Compensatory Gates** compute an **8-dimension coverage audit** and block `strong_research_opportunity` classifications whenever evidence or verification coverage is inadequate. |
| **Unformatted Data-Dump Exports:** Raw database dumps mix excluded/audit papers, duplicate gaps, and overflowing tables. | **Phase 8 Canonical Snapshot Engine** isolates initial corpus studies from Phase 5 counterevidence logs, deduplicates canonical gaps, validates 12+ quality dimensions, and exports structured PDF/DOCX/MD/HTML manuscripts alongside separate **Supplementary Evidence Audits**. |
| **Vendor Lock-In & Mandatory API Costs:** Pipelines often fail without paid API keys. | **100% Offline Deterministic Execution by Default** (`LLM_ENABLED=false`), with optional opt-in Live LLM baseline benchmarking (Gemini, Groq, OpenRouter, OpenAI, or local Ollama). |

---

## End-to-End 9-Phase Architecture

```text
Phase 1: Research Planning & Multi-Provider Search (OpenAlex, Semantic Scholar, Crossref, arXiv)
   ▼
Phase 2: 7-Dimension PRISMA Screening, PDF Download & PyMuPDF Layout/Table Evidence Extraction
   ▼
Phase 3: Evidence Knowledge Graph (14 Node Types, 14 Edge Relations, Entity Normalization)
   ▼
Phase 4: Literature Synthesis, Cross-Paper Comparison Matrix & Candidate Research-Gap Generation
   ▼
Phase 5: Adversarial Counterevidence Retrieval & 3-Level Relevance Classification
   ▼
Phase 6: Atomic Claim Decomposition, Graph Traversal & Contradiction Analysis
   ▼
Phase 7: 8-Dim Coverage Audit, 7-Dim Gap Assessment & Non-Compensatory Classification Gates
   ▼
Phase 8: Canonical Report Snapshot, Citation Engine (APA/IEEE/Harvard/Vancouver) & Publication/Audit Exports
   ▼
Phase 9: Isolated Benchmarking, Baselines (B–D + Opt-In Live LLM E–F), Ablations & Statistical Tests
```

### Phase Breakdown

1. **Phase 1 — Planning & Literature Retrieval:** Expands research topics, objectives, and questions into provider-specific queries across **OpenAlex**, **Semantic Scholar**, **Crossref**, and **arXiv**, applying DOI + fuzzy title/year deduplication, timeframe tagging, and non-research paratext filtering.
2. **Phase 2 — Screening & Evidence Extraction:** Evaluates records across 7 screening dimensions (`included`, `excluded`, `needs_human_review`) with non-destructive human override logging. Downloads open-access/user-uploaded PDFs with SHA-256 hashing and extracts structured algorithms/models, datasets with validated modalities (`ehr_tabular`, `medical_imaging`, `physiological_signal`, `text`, `vision`), table-aware numerical metrics, findings, and limitations anchored to page and section passages.
3. **Phase 3 — Evidence Knowledge Graph:** Persists normalized entities (`PAPER`, `METHOD`, `MODEL`, `DATASET`, `METRIC`, `FINDING`, `CLAIM`, `LIMITATION`, `FUTURE_DIRECTION`, `EVIDENCE_PASSAGE`, etc.) inside indexed SQLite tables (`graph_nodes`, `graph_edges`) for deterministic multi-hop provenance traversal.
4. **Phase 4 — Literature Synthesis & Candidate Gaps:** Builds cross-paper comparison matrices, clusters themes/trends, deduplicates repeated synthesis gap rows via canonical IDs, and sanitizes boilerplate future-work statements into well-formed candidate research gaps.
5. **Phase 5 — Explicit Counterevidence Retrieval:** Decomposes each canonical gap into refutable claims, executes inverted multi-perspective queries (`paper_origin="counterevidence"`), and classifies relevance with domain alignment while capping metadata-only hits.
6. **Phase 6 — Claim Verification & Contradiction Analysis:** Maps atomic claims across 9 categories, traverses graph + counterevidence relationships to count unique supporting, contradicting, and qualifying papers, and distinguishes direct contradictions from contextual differences.
7. **Phase 7 — Coverage-Aware Gap Assessment & Opportunity Ranking:** Evaluates 8 coverage dimensions (`0–100` score + separate confidence), scores 7 gap dimensions, assigns one of **6 final classifications** (`strong_research_opportunity`, `promising_requires_further_investigation`, `partially_addressed_research_gap`, `already_addressed_or_substantially_resolved`, `insufficiently_supported_research_gap`, `inconclusive_due_to_insufficient_coverage`), and separates numeric priority rankings from classification-based recommendation eligibility.
8. **Phase 8 — Publication-Grade Report & Audit Generation:** Builds an immutable `ReportDataSnapshot` isolating initial vs. counterevidence populations, assesses readiness and evidence adequacy (`single_study_only`, `preliminary_assessment`, etc.), renders programmatic vector-to-PNG figures via PyMuPDF, validates 12+ quality and cross-section consistency rules, and exports **PDF** (with bookmarks, TOC, booktabs tables), **DOCX**, **Markdown**, and **HTML**, plus standalone **Supplementary Evidence Audits** (`audit_pdf`, `audit_markdown`, `audit_json`).
9. **Phase 9 — Experimental Evaluation & Benchmarking:** Runs isolated `StaticPool` experiments comparing `full_framework` against deterministic baselines (`baseline_b_single_pass`, `baseline_c_sequential`, `baseline_d_summary`), 6 controlled ablations, and opt-in Live LLM baselines (`live_llm_single_pass`, `live_llm_structured`) with exact binomial McNemar tests, permutation tests, Cohen's *d*, Brier Score, 5-bin ECE, and MCP dispatch telemetry.

---

## Tech Stack

- **Backend & API:** Python 3.11+ (verified on 3.14), FastAPI `>=0.115.0`, Uvicorn `>=0.30.0`, Pydantic `>=2.10.0`, HTTPX `>=0.27.0`
- **Database & PDF Processing:** SQLAlchemy `>=2.0.30`, Alembic `>=1.13.0`, SQLite (`65` relational tables), PyMuPDF (`pymupdf>=1.24.0`)
- **Agent Orchestration:** FastMCP (`mcp>=1.0.0`, **`103` registered MCP tools**)
- **Frontend:** React `^19.0.0`, TypeScript `^5.7.0`, Vite `^6.2.0`, Lucide React
- **Testing:** Pytest `>=8.0.0`, `pytest-asyncio>=0.24.0`

---

## Repository Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/routes/          # FastAPI REST routers across Phases 1–9
│   │   ├── core/                # App settings, env config, logging
│   │   ├── models/              # SQLAlchemy 2.0 ORM models (65 SQLite tables)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   └── services/
│   │       ├── assessment/      # Phase 7 coverage, residual gaps, ranking
│   │       ├── counterevidence/ # Phase 5 claim decomposition & CE retrieval
│   │       ├── evaluation/      # Phase 9 benchmarks, metrics, ablations, live_llm/
│   │       ├── extraction/      # Phase 2 PDF parser & structured evidence extractor
│   │       ├── graph/           # Phase 3 evidence graph & entity normalization
│   │       ├── literature/      # Phase 1 academic APIs, strategy & deduplication
│   │       ├── mcp/             # FastMCP server (server.py) & 103 tools (tools.py)
│   │       ├── persistence/     # SQLite engine, additive migrations & repositories
│   │       ├── reporting/       # Phase 8 snapshot, charts, writing, citation, export, QA
│   │       ├── screening/       # Phase 2 PRISMA-inspired automated screener
│   │       ├── synthesis/       # Phase 4 comparison matrix, themes & gap generator
│   │       └── verification/    # Phase 6 atomic claim & contradiction verification
│   ├── scripts/                 # Phase-by-phase live verification & demo scripts
│   ├── tests/                   # 25+ pytest modules (139 passing automated tests)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Phase 1–9 interactive workspace views & modals
│   │   ├── services/            # Typed REST API client (api.ts)
│   │   └── types/               # TypeScript interfaces
│   └── package.json
├── docs/                        # Phase-level architecture, API, MCP & setup docs
├── reports/                     # Implementation report & Phase 9 empirical outputs
├── .env.example                 # Safe configuration template (offline by default)
├── pytest.ini
└── README.md
```

---

## Quick Start & Local Setup

### Prerequisites
- **Python 3.11+** (tested on Python 3.14)
- **Node.js 18+** & npm (tested on Node v24)

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System.git
cd An-MCP-based-Research-Literature-Review-System
Copy-Item .env.example .env
```

By default, `.env.example` sets `LLM_ENABLED=false` so the entire platform runs **100% offline deterministically** (except live academic metadata fetches during Phase 1/5 searches).

### 2. Backend Setup

```powershell
python -m venv backend\env
backend\env\Scripts\pip install -r backend\requirements.txt
```

### 3. Frontend Build

```powershell
cd frontend
npm install
npm run build
cd ..
```

*(Optional hot-reload development server during UI development: `cd frontend; npm run dev` at `http://localhost:5173`, which proxies `/api` requests to port `8000`.)*

### 4. Start the Application Server

```powershell
backend\env\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000
```

Once running:
- **Full Web Application UI** (served from `frontend/dist`): `http://127.0.0.1:8000/`
- **Interactive Swagger API Docs:** `http://127.0.0.1:8000/docs`
- **ReDoc API Reference:** `http://127.0.0.1:8000/redoc`
- **MCP Tool Directory Endpoint:** `http://127.0.0.1:8000/api/mcp/tools`

---

## Environment Variables (`.env`)

| Variable | Default / Example | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./literature_review.db` | Relational persistence path (`65` auto-migrated SQLite tables) |
| `POLITE_EMAIL` | `academic.researcher@example.edu` | Used in OpenAlex / Crossref polite-pool API headers |
| `SEMANTIC_SCHOLAR_API_KEY` | *(optional)* | Improves Semantic Scholar rate limits during Phases 1 & 5 |
| `PROVIDER_TIMEOUT_SECONDS` | `15.0` | HTTP timeout per academic search request |
| `LLM_ENABLED` | `false` | Enables opt-in Phase 9 Live LLM comparison or optional prose polish |
| `LLM_PROVIDER` | *(empty)* | `gemini`, `groq`, `openrouter`, `openai`, or `ollama` |
| `LLM_MODEL` | *(empty)* | Provider model ID (see [docs/phase9_live_llm_free_api_setup.md](docs/phase9_live_llm_free_api_setup.md)) |
| `LLM_API_KEY` | *(empty)* | Transient credential; never stored in SQLite, browser storage, or exports |
| `LLM_ALLOW_PAID_USAGE` | `false` | Blocks paid-only OpenAI runs unless explicitly enabled |
| `LLM_MAX_REQUESTS_PER_MINUTE` | `5` | Application-level RPM pacing safeguard |

---

## Model Context Protocol (MCP) Server (`103` Tools)

The FastMCP server ([`backend/app/services/mcp/server.py`](backend/app/services/mcp/server.py)) exposes **`103` JSON-RPC tools** covering every workflow stage for external AI assistants (Claude Desktop, Antigravity, Cursor, custom MCP clients):

```json
{
  "mcpServers": {
    "academic-literature-reviewer": {
      "command": "backend/env/Scripts/python.exe",
      "args": ["-m", "backend.app.services.mcp.server"],
      "env": {
        "PYTHONPATH": "."
      }
    }
  }
}
```

| Phase | Tool Count | Key Capabilities |
|---|---:|---|
| **Phase 1: Search & Strategy** | `6` | `search_openalex`, `search_semantic_scholar`, `search_crossref`, `search_arxiv`, `retrieve_paper_by_doi`, `generate_academic_search_strategy` |
| **Phase 2: Screening & Extraction** | `2` | `screen_research_paper`, `extract_paper_evidence` |
| **Phase 3: Evidence Graph** | `12` | `build_evidence_graph`, `synchronize_evidence_graph`, `query_papers_by_*`, `get_evidence_provenance`, `get_graph_validation_report` |
| **Phase 4: Literature Synthesis** | `12` | `generate_literature_synthesis`, `get_paper_comparison_matrix`, `identify_research_themes`, `generate_candidate_research_gaps`, `update_candidate_gap_review` |
| **Phase 5: Counterevidence** | `7` | `generate_counterevidence_queries`, `search_counterevidence`, `assess_counterevidence_relevance`, `extract_counterevidence_evidence`, `get_counterevidence_profile` |
| **Phase 6: Claim Verification** | `9` | `decompose_research_gap_into_claims`, `retrieve_claim_evidence_from_graph`, `classify_claim_evidence`, `identify_claim_contradictions`, `verify_research_claim` |
| **Phase 7: Gap Assessment** | `13` | `assess_literature_coverage`, `evaluate_*_coverage`, `assess_candidate_research_gap`, `rank_research_opportunities`, `generate_research_direction` |
| **Phase 8: Report & Audits** | `18` | `validate_report_prerequisites`, `get_canonical_report_snapshot`, `generate_research_report_outline`, `generate_complete_research_report`, `assess_report_quality`, `finalize_research_report`, `export_research_report` (`pdf`/`docx`/`markdown`/`html`/`audit_*`) |
| **Phase 9: Evaluation & Live LLM** | `24` | `create_benchmark_dataset`, `run_benchmark_experiment`, `run_ablation_study`, `perform_statistical_analysis`, `benchmark_mcp_orchestration`, plus `6` opt-in Live LLM benchmark/quota tools (`get_live_llm_status` .. `resume_live_llm_experiment`) |

---

## Testing & Verification

### Automated Test Suite

```powershell
# Run full test suite across Phases 1–9
backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line

# Run Phase 8 enhancement & PDF bounding-box tests only
backend\env\Scripts\pytest.exe backend/tests/test_phase8_enhancement.py -q --tb=line

# Run Phase 9 benchmark & ablation regression tests only
backend\env\Scripts\pytest.exe backend/tests/test_phase9_evaluation.py -q --tb=line
```

- **Current Observed Suite Status:** **`139 passed, 0 failed, 0 skipped`** (`108.77s`), including unit tests, API integration tests, mocked Live LLM provider/quota tests, Phase 8 PDF layout & regression tests, and Phase 9 evaluation tests (`7 passed`).
- **Frontend Production Build:** `cd frontend; npm run build` passes cleanly (`0` TypeScript/Vite errors).

### End-to-End Verification Scripts (`backend/scripts/`)

```powershell
backend\env\Scripts\python.exe backend/scripts/phase3_live_test.py
backend\env\Scripts\python.exe backend/scripts/phase6_live_test.py
backend\env\Scripts\python.exe backend/scripts/phase7_live_test.py
backend\env\Scripts\python.exe backend/scripts/phase8_live_test.py
backend\env\Scripts\python.exe backend/scripts/phase9_live_test.py
```

---

## Observed Experimental Results & Report Quality Metrics

### Phase 9 Multi-Domain Benchmarking (`4` Frozen Domains, `N=12` Offline Runs, `seed=42`)

From [reports/comprehensive_implementation_report.md](reports/comprehensive_implementation_report.md) & [reports/phase9_observed_results.json](reports/phase9_observed_results.json):

| Configuration | Gap Accuracy | Macro-F1 | False Research-Gap Rate (Lower = Better) | Evidence Grounding | Citation Precision |
|---|---:|---:|---:|---:|---:|
| **`full_framework`** | **`0.7917`** | **`0.7917`** | **`0.0000`** | **`1.0000`** | **`1.0000`** |
| `baseline_d_summary` | `0.2083` | `0.1250` | `1.0000` | `0.2500` | `0.6500` |
| `baseline_c_sequential` | `0.2083` | `0.1800` | `1.0000` | `0.7200` | `0.9000` |
| `baseline_b_single_pass` | `0.2083` | `0.1250` | `1.0000` | `0.4500` | `0.8000` |
| `ablation_no_counterevidence` | `0.4583` | `0.4583` | `0.7500` | `1.0000` | `1.0000` |
| `ablation_no_coverage_gates` | `0.5417` | `0.5140` | `0.2500` | `1.0000` | `1.0000` |

*In an opt-in Live LLM pilot (`Groq openai/gpt-oss-120b`, Profile B, `N=8` unique gaps), `live_llm_single_pass` and `live_llm_structured` both achieved `1.0000` citation/passage validity yet showed `0.2222` counterevidence recall and `0.2500` False Research-Gap Rate compared with `full_framework` (`0.7917` accuracy, `0.0000` FGR).*

### Phase 8 Report Reliability Improvements (`147`-Record / `1`-Included-Study Diagnostic Case)

- **Main Report vs. Audit Separation:** Reduced the conflated `97`-page database dump to a focused **`18`-page** academic review PDF plus a standalone **`12`-page** Supplementary Evidence Audit PDF (and `.audit.md` / `.audit.json`).
- **Zero Structural / Scientific Leaks:** Eliminated `16` wrong-domain (`Computer Science / AI`) leaks, `13` snake-case enum leaks, duplicate candidate gaps (`6` DB rows reconciled to `3` canonical gaps), and clipped PDF table columns (`0` overflow blocks across all pages), achieving a `96.8` Phase 8 quality score (`critical_failures=[]`).

### Known Limitations
- Multi-domain benchmark datasets contain `8` annotated gap items across `4` domains (`low_power_warning = True` on small-sample exact McNemar tests).
- Paywalled papers without accessible open-access PDFs remain capped at abstract-level or metadata-only counterevidence tiers.
- Blinded Phase 9 human evaluation scoring is implemented in schema/API, with live reviewer ratings currently at `pending_human_annotation` (`0` synthetic ratings).

---

## Documentation

- **Full Technical & Empirical Report:** [reports/comprehensive_implementation_report.md](reports/comprehensive_implementation_report.md)
- **Phase 9 Experimental Analysis:** [reports/phase9_experimental_evaluation_report.md](reports/phase9_experimental_evaluation_report.md)
- **System Architecture & Guides:** Browse the [`docs/`](docs/) directory for per-phase API contracts, MCP tool specifications, graph schemas, counterevidence rules, and Live LLM setup (`docs/phase9_live_llm_free_api_setup.md`).
