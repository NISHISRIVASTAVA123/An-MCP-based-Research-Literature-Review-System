# Claim Verification REST API & MCP Tool Documentation (Phase 6)

## 1. REST API Endpoints (`/api`)

All 16 Phase 6 endpoints are implemented in `backend/app/api/routes/claim_verification_routes.py`:

| Method | Path | Summary |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/gaps/{gap_id}/claims/generate` | Decompose a candidate gap into atomic claims |
| `GET` | `/api/gaps/{gap_id}/claims` | Paginated list of decomposed claims & assessments (`limit`, `offset`) |
| `GET` | `/api/claims/{claim_id}` | Full claim details, evidence links, contradictions & history |
| `POST` | `/api/research-requests/{request_id}/claim-verification/start` | Execute verification across all candidate gaps in request |
| `POST` | `/api/gaps/{gap_id}/claim-verification/start` | Execute verification for a single candidate gap |
| `GET` | `/api/research-requests/{request_id}/claim-verification/runs` | Paginated verification runs list (`limit`, `offset`) |
| `GET` | `/api/claim-verification/runs/{run_id}` | Status & summary counters for a run |
| `GET` | `/api/claims/{claim_id}/evidence` | Evidence relationships & source passages (`classification`, `limit`, `offset`) |
| `GET` | `/api/claims/{claim_id}/evidence-graph` | Claim-centric evidence subgraph from Phase 3 graph |
| `GET` | `/api/claims/{claim_id}/contradictions` | Pairwise cross-paper contradictions & context diffs |
| `GET` | `/api/claims/{claim_id}/verification` | Current verification verdict & explanation |
| `POST` | `/api/claims/{claim_id}/verification/reassess` | Reassess claim preserving historical assessment records |
| `PUT` | `/api/claim-verification/assessments/{assessment_id}/review` | Human review confirmation/override preserving machine original |
| `PUT` | `/api/claim-verification/relationships/{relationship_id}/review` | Reject or restore an individual evidence relationship |
| `GET` | `/api/gaps/{gap_id}/claim-verification/report` | Gap-level pre-Phase-7 `ClaimVerificationReport` |
| `GET` | `/api/research-requests/{request_id}/claim-verification/report` | Request-wide verification summary & reports |

---

## 2. Phase 6 MCP Tools (9 Registered Tools — Total System Tools: 48)

Registered on `mcp_server` (`backend/app/services/mcp/server.py`):
1. `decompose_research_gap_into_claims(gap_id)`
2. `retrieve_claim_evidence_from_graph(claim_id, max_depth=2)`
3. `get_claim_evidence_relationships(claim_id, classification=None)`
4. `classify_claim_evidence(claim_id, max_depth=2)`
5. `identify_claim_contradictions(claim_id)`
6. `compare_cross_paper_findings(claim_id)`
7. `verify_research_claim(claim_id, max_depth=2)`
8. `get_claim_verification_status(claim_id)`
9. `get_claim_verification_report(gap_id)`
