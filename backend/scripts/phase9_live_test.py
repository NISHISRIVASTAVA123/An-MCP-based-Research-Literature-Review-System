"""Phase 9 End-to-End Experimental Benchmark Runner & Live Validation Script.

Executes inside an isolated in-memory StaticPool SQLite database (plus verified
additive schema check on a temporary clone of live `literature_review.db`) and
saves exact observed quantitative results to `reports/phase9_observed_results.json`.
"""

import os
import sys
import json
import shutil
import sqlite3
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.app.models.base import Base
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator


def main():
    print("=" * 72)
    print("PHASE 9 EXPERIMENTAL BENCHMARK, ABLATION & SYSTEM VALIDATION RUNNER")
    print("=" * 72)

    # 1. Verify safe additive upgrade on disposable clone of live literature_review.db
    migration_info = {}
    if os.path.exists("literature_review.db"):
        tmp_db = "tmp_phase9_migration_verify.db"
        shutil.copy2("literature_review.db", tmp_db)
        try:
            mig_eng = create_engine(f"sqlite:///./{tmp_db}", connect_args={"check_same_thread": False})
            Base.metadata.create_all(bind=mig_eng)
            mig_eng.dispose()
            conn = sqlite3.connect(tmp_db)
            cur = conn.cursor()
            t_cnt = len(cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall())
            reqs = cur.execute("SELECT COUNT(*) FROM research_requests").fetchone()[0]
            papers = cur.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            conn.close()
            migration_info = {"total_tables": t_cnt, "preserved_requests": reqs, "preserved_papers": papers}
            print(f"[Migration Check] Cloned live DB upgraded -> {t_cnt} tables (requests={reqs}, papers={papers})")
        finally:
            if os.path.exists(tmp_db):
                os.remove(tmp_db)

    # 2. Run Full 4-Domain Comparative Benchmark & Ablations
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = Session()
    try:
        runner = ExperimentRunner(db)
        exp_main = runner.create_experiment(
            name="Full 4-Domain Comparative Benchmark & Ablations",
            experiment_type="comparative_benchmark",
            research_question="RQ1-RQ8",
            repetitions=3,
            random_seed=42,
        )
        exp_main = runner.run_experiment(exp_main.id)
        summary_main = exp_main.comparison_reports[-1].statistical_summary

        # Separate MCP vs Direct Orchestration experiment
        exp_mcp = runner.create_experiment(
            name="MCP vs Direct Service Orchestration Benchmark",
            experiment_type="mcp_benchmark",
            research_question="RQ6",
            repetitions=1,
            random_seed=42,
        )
        exp_mcp = runner.run_experiment(exp_mcp.id)
        summary_mcp = exp_mcp.comparison_reports[-1].statistical_summary

        hum_status = runner.compute_human_evaluation_summary(exp_main.id)

        os.makedirs("reports", exist_ok=True)
        payload = {
            "migration_check": migration_info,
            "main_benchmark_summary": summary_main,
            "mcp_vs_direct_summary": summary_mcp,
            "human_evaluation_status": hum_status,
        }
        with open("reports/phase9_observed_results.json", "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        print("\n[Configuration Summary across 4 Domains x 3 Reps]")
        for cfg, st in summary_main["configurations"].items():
            print(
                f"  - {cfg:32s} | Acc={st['gap_accuracy']['mean']:.3f} | MacroF1={st['gap_macro_f1']['mean']:.3f} "
                f"| FalseGap={st['false_gap_rate']['mean']:.3f} | Ground={st['evidence_grounding_rate']['mean']:.3f} "
                f"| Time={st['runtime_stats']['mean']:.1f}ms | MemDelta={st['mean_memory_mb']:.2f}MB"
            )
        print("\n[MCP Orchestration Telemetry]:", summary_main.get("mcp_evaluation"))
        print("[Robustness Stress Suite]:", summary_main.get("robustness_evaluation"))
        print("[Human Eval Status]:", hum_status["status"])
        print("\nSaved exact observed results -> reports/phase9_observed_results.json")
        print("PHASE 9 BENCHMARK SUITE COMPLETED SUCCESSFULLY!")
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    main()
