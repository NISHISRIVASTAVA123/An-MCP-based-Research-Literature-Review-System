"""Run four bounded Groq samples against the completed campaign's local corpus."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

LIVE = Path(__file__).resolve().parent
ROOT = LIVE.parents[1]
DB = LIVE / "live_validation.db"
STATE = LIVE / "live_guard_state.json"
REPORT = LIVE / "usage-ledgers" / "track_l3_results.json"
MODEL = "openai/gpt-oss-120b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
# The original Stage D start through Guided finalization was ~290 seconds,
# including earlier execution and intervening pauses. Charge 300 seconds.
PRIOR_STAGE_D_SECONDS = 300

sys.path.insert(0, str(ROOT))
if os.environ.get("RESEARCHMIND_LIVE_GUARD_FILE"):
    raise SystemExit("Run without automatic live workflow hooks; L3 installs its scoped wire guard.")
os.chdir(ROOT)
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["LLM_QUOTA_STATE_PATH"] = str(LIVE / "quota_state.json")

import httpx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models import paper, report, synthesis, claim_verification, gap_assessment
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.extraction.llm_extractor import LLMEvidenceExtractor
from backend.app.services.reporting.writing_agent import AcademicWritingAgent, CITE_PATTERN
from backend.app.services.verification.evidence_classifier import EvidenceClassificationAgent
from backend.app.services.workflow.budget_manager import BudgetExceededError
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway
from harness_hooks import sitecustomize as guard

guard.GUARD_FILE = str(STATE)


def reconcile(state):
    """Check both ledgers before enabling this process's one bounded session."""
    historical = json.loads((LIVE / "stage_d_summary.json").read_text(encoding="utf-8"))["guard_state"]
    for prefix, audit in (
        ("", "provider-results/http_audit.jsonl"),
        ("stage_d_", "provider-results/http_audit_stage_d.jsonl"),
    ):
        for metric in ("academic_http", "fulltext_downloads", "ce_queries"):
            key = f"{prefix}used_{metric}"
            if state[key] != historical[key]:
                raise SystemExit(f"Live counter changed since handover: {key}")
        count = len((LIVE / audit).read_text(encoding="utf-8").splitlines())
        if count != state[f"{prefix}used_academic_http"]:
            raise SystemExit(f"HTTP audit count mismatch: {audit}")
    if (state["max_llm_http"], state["max_llm_tokens"], state["max_llm_rpm"]) != (5, 25000, 3):
        raise SystemExit("Campaign hosted caps differ from the authorization.")
    if not state["hosted_llm_paused"] or state.get("l3_started_at_epoch") is not None:
        raise SystemExit("L3 has already been started or the shared workflow guard is open. Review the ledger.")
    for key in ("used_llm_http", "used_llm_tokens", "llm_call_timestamps"):
        if state[key] != historical[key]:
            raise SystemExit(f"Hosted consumption differs from the completed Stage D checkpoint: {key}")
    for ledger in ("llm_http_ledger.jsonl", "track_l3_http.jsonl"):
        path = LIVE / "usage-ledgers" / ledger
        if path.exists() and path.read_text(encoding="utf-8").strip():
            raise SystemExit(f"Prior hosted activity requires reconciliation: {ledger}")
    if (LIVE / "quota_state.json").exists():
        raise SystemExit("A separate isolated quota ledger exists; reconcile it before starting L3.")
    if state["stage_d_max_runtime_seconds"] != 600:
        raise SystemExit("Stage D runtime cap differs from the authorization.")


class CompletionWire:
    """Reserve at the wire boundary; account HTTP 200 usage before gateway parsing."""

    def __init__(self, post):
        self.post = post
        self.phase = ""
        self.cache_only = False
        self.stop = False

    def __call__(self, url, *, headers, json, timeout):
        if self.cache_only or self.stop or url != ENDPOINT or json["model"] != MODEL:
            raise BudgetExceededError("l3_wire_not_authorized", 0, 1)
        # GPT-OSS uses byte-level tokenization. One token per UTF-8 byte
        # plus headroom for the server's message framing, plus the full output cap.
        reserved = sum(len(m["content"].encode("utf-8")) for m in json["messages"]) + 512 + json["max_tokens"]
        while True:
            with guard._locked_state() as state:
                now = time.time()
                remaining = state["l3_deadline_epoch"] - now
                if state["used_llm_http"] >= state["max_llm_http"]:
                    raise BudgetExceededError("llm_calls", state["max_llm_http"], state["used_llm_http"] + 1)
                total = state["used_llm_tokens"] + reserved
                if total > state["max_llm_tokens"]:
                    raise BudgetExceededError("llm_tokens", state["max_llm_tokens"], total)
                recent = [ts for ts in state["llm_call_timestamps"] if now - ts < 61]
                wait = max(0, 61 - (now - min(recent))) if len(recent) >= state["max_llm_rpm"] else 0
                if remaining <= wait + timeout + 1:
                    raise BudgetExceededError("l3_runtime", state["stage_d_max_runtime_seconds"], 600)
                if not wait:
                    state["used_llm_http"] += 1
                    state["used_llm_tokens"] = total
                    state["llm_call_timestamps"].append(now)
                    row = {
                        "attempt": state["used_llm_http"], "phase": self.phase,
                        "sent_at_epoch": now, "model": MODEL, "reserved_tokens": reserved,
                        "status": "reserved",
                    }
                    state["l3_attempts"].append(row)
                    break
            time.sleep(wait)

        started = time.perf_counter()
        actual = None
        try:
            response = self.post(url, headers=headers, json=json, timeout=timeout, follow_redirects=False)
            row["http_status"] = response.status_code
            row["status"] = "received"
            if response.is_success:
                payload = response.json()
                usage = payload.get("usage") or {}
                counts = [usage.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")]
                if all(type(n) is int and n >= 0 for n in counts) and sum(counts[:2]) == counts[2]:
                    row["input_tokens"], row["output_tokens"], actual = counts
                    row["total_tokens"] = actual
                choices = payload.get("choices") or [{}]
                row["finish_reason"] = choices[0].get("finish_reason")
                row["returned_model"] = payload.get("model")
                self.stop = actual is None or actual > reserved or row["returned_model"] != MODEL
            elif response.status_code in (401, 403) or response.is_redirect or response.status_code >= 500:
                self.stop = True
            return response
        except Exception as exc:
            row.update(status="transport_or_usage_error", error_type=type(exc).__name__)
            self.stop = True
            raise
        finally:
            row["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
            row["charged_tokens"] = reserved if actual is None else actual
            with guard._locked_state() as state:
                state["used_llm_tokens"] += row["charged_tokens"] - reserved
                state["l3_attempts"][row["attempt"] - 1] = row
                guard._append_jsonl("usage-ledgers/track_l3_http.jsonl", row)


def evidence_samples(db):
    source = db.get(paper.Paper, "doi_180986504d4ccf4b088ea6d7")
    claim_source = db.get(paper.Paper, "doi_92bc0a47bb8908792adadeb4")
    claim = db.get(claim_verification.ResearchClaim, "af095804-28ab-418d-a355-a82ee02731de")
    gap = db.get(synthesis.CandidateResearchGap, "6202eb8b-d92d-4676-983a-f7577079cbb9")
    direction = db.scalars(select(gap_assessment.ResearchDirectionRecommendation).filter_by(
        candidate_gap_id=gap.id, is_current=True,
    )).one()
    section = db.scalars(select(report.ReportSection).filter_by(
        report_id="dbccd129-5cbd-42f2-a958-edf7ecd95a31", section_key="introduction",
    )).one()
    paragraph = next(b["text"] for b in section.content_blocks if b["type"] == "paragraph"
                     and CITE_PATTERN.search(b["text"]))
    assert source.abstract and claim_source.abstract and gap.is_current
    return source, claim_source, claim, gap, direction, paragraph


def run_samples(db, wire, samples, results):
    source, claim_source, claim, gap, direction, paragraph = samples
    extractor = LLMEvidenceExtractor(provider="groq", model_name=MODEL, authorize_llm=True)

    def extract(authorized=True):
        output = asyncio.run(extractor.extract_evidence(
            source.id, source.title, source.abstract, [], "abstract_only", authorize_llm=authorized, db=db,
        ))
        data = output.model_dump()
        records = [data["research_objective"], *(
            item for key in ("methodologies", "datasets", "evaluation_metrics", "findings", "limitations", "future_work")
            for item in data[key]
        )]
        def normalize(text):
            return " ".join(text.split())

        quotes = [item["supporting_passage"] for item in records if item and item.get("supporting_passage")]
        return {
            "attribution": extractor.last_execution_meta["execution_source"], "paper_id": source.id,
            "source_scope": data["source_scope"], "quotes_checked": len(quotes),
            "unmatched_quotes": sum(normalize(q) not in normalize(source.abstract) for q in quotes),
            "unexpected_page_numbers": sum(item.get("page_number") is not None for item in records if item),
        }

    def verify_claim():
        result = EvidenceClassificationAgent(db)._classify_single_item(
            claim, {"paper": claim_source, "evidence_level": "level_3_abstract_supported"}, use_llm=True,
        )
        return {
            "attribution": result.get("execution_source", "deterministic_rule_based"),
            "paper_id": claim_source.id, "claim_id": claim.id, "classification": result["classification"],
            "strength": result["strength"],
        }

    def enrich_direction():
        payload, attribution = GapAssessmentOrchestrator(db)._try_llm_direction_enrichment(
            {key: getattr(direction, key) for key in ("research_problem", "potential_datasets", "potential_techniques")},
            gap,
        )
        return {
            "attribution": attribution, "gap_id": gap.id,
            "suggestions": payload.get("model_generated_suggestions", []),
        }

    def polish():
        blocks, attribution = AcademicWritingAgent(db)._try_llm_academic_polish(
            "Introduction", [{"type": "paragraph", "text": paragraph}],
        )
        text = blocks[0]["text"]
        number_pattern = r"\b\d+(?:\.\d+)?\b"
        return {
            "attribution": attribution, "section": "introduction",
            "citations_preserved": CITE_PATTERN.findall(text) == CITE_PATTERN.findall(paragraph),
            "numbers_preserved": re.findall(number_pattern, text) == re.findall(number_pattern, paragraph),
        }

    for phase, task in (("phase2", extract), ("phase6", verify_claim), ("phase7", enrich_direction), ("phase8", polish)):
        if wire.stop:
            break
        wire.phase = phase
        results[phase] = task()
        print(phase, results[phase]["attribution"], flush=True)

    wire.cache_only = True
    if results.get("phase2", {}).get("attribution", "").startswith("llm_live"):
        results["cache_replay"] = extract()
    results["unauthorized_control"] = extract(authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-free-plan", action="store_true", help="Enable live requests after user attestation.")
    args = parser.parse_args()
    resolved = ScientificLLMGateway.resolve_provider_config()
    if not resolved or resolved[:2] != ("groq", MODEL) or not resolved[2]:
        raise SystemExit("The authorized Groq model and credential must be configured.")
    if not settings.LLM_ENABLED or settings.LLM_ALLOW_PAID_USAGE or settings.LLM_BASE_URL.strip() not in ("", ENDPOINT):
        raise SystemExit("LLM must be enabled, paid usage disabled, and the official endpoint configured.")
    if not DB.is_file() or not STATE.is_file():
        raise SystemExit("The isolated campaign database and ledger must already exist.")
    engine = create_engine(f"sqlite:///{DB.as_posix()}")
    with Session(engine) as db:
        samples = evidence_samples(db)
        if not args.confirm_free_plan:
            reconcile(json.loads(STATE.read_text(encoding="utf-8")))
            print("Preflight passed; four local samples available. No requests sent.")
            return
        with guard._locked_state() as state:
            reconcile(state)
            state["l3_started_at_epoch"] = time.time()
            state["l3_deadline_epoch"] = state["l3_started_at_epoch"] + 600 - PRIOR_STAGE_D_SECONDS
            state["l3_prior_stage_d_seconds_charged"] = PRIOR_STAGE_D_SECONDS
            state["l3_billing_attestation"] = "User confirmed Groq Free Plan with paid usage disabled in latest_prompt."
            state["l3_attempts"] = []

        results = {}
        # Use the ordinary gateway and phase validation but permit only this
        # endpoint, no redirects, no retries, and no academic HTTP in this runner.
        wire = CompletionWire(httpx.post)
        try:
            with patch.object(httpx, "post", wire), patch.object(logger, "warning"):
                run_samples(db, wire, samples, results)
        finally:
            with guard._locked_state() as state:
                state["l3_elapsed_seconds"] = round(time.time() - state["l3_started_at_epoch"], 2)
                summary = {
                    "samples": results, "attempts": state["l3_attempts"],
                    "combined_tokens_charged": state["used_llm_tokens"],
                    "l3_elapsed_seconds": state["l3_elapsed_seconds"],
                    "prior_stage_d_seconds_charged": PRIOR_STAGE_D_SECONDS,
                }
            REPORT.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
