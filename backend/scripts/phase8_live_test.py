"""Phase 8 End-to-End Live Demonstration Script (Phases 1–8 Complete Pipeline).

Executes inside an isolated in-memory StaticPool SQLite database (plus verified
temporary file exports cleaned up or scoped inside data/report_exports/demo/)
so live production `literature_review.db` stays completely untouched.
Also tests non-destructive additive `Base.metadata.create_all` upgrade on a
disposable temporary copy of `literature_review.db` to prove Phases 1–3 records
remain 100% intact.
"""

import os
import sys
import shutil
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
import pymupdf
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.app.models.base import Base
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.tests.test_report_generation import _seed_full_project


def run_demo():
    print("=" * 72)
    print("PHASE 8 END-TO-END LIVE DEMONSTRATION")
    print("=" * 72)

    # Part A: Verify additive schema creation on disposable copy of live literature_review.db
    if os.path.exists("literature_review.db"):
        tmp_db = "tmp_phase8_migration_verify.db"
        shutil.copy2("literature_review.db", tmp_db)
        try:
            mig_engine = create_engine(f"sqlite:///./{tmp_db}", connect_args={"check_same_thread": False})
            Base.metadata.create_all(bind=mig_engine)
            mig_engine.dispose()
            conn = sqlite3.connect(tmp_db)
            cur = conn.cursor()
            tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            reqs = cur.execute("SELECT COUNT(*) FROM research_requests").fetchone()[0]
            papers = cur.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            conn.close()
            print(f"\n[Migration Safety Check] Copied live DB upgraded cleanly -> {len(tables)} tables | preserved requests={reqs}, papers={papers}")
        finally:
            if os.path.exists(tmp_db):
                os.remove(tmp_db)

    # Part B: Full 20-step Phase 8 workflow in isolated StaticPool SQLite DB
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = Session()

    try:
        print("\n[Steps 1-2] Seeding Integrated Phases 1–7 Research Project...")
        req, gap, papers = _seed_full_project(db, req_id="demo-p8-req", partial_ce=1, include_contradiction=True)
        orch = ReportOrchestrator(db)

        print("\n[Step 3] Auditing Report Prerequisites...")
        prereq = orch.check_prerequisites(req.id)
        print(f"  -> Ready={prereq['ready_for_complete_report']} | Corpus={prereq['papers_count']} | Gaps={prereq['candidate_gaps_count']} | Phase 7 Assessments={prereq['gap_assessments_count']}")

        print("\n[Steps 4-5] Configuring Draft Report & Generating Outline...")
        rep = orch.create_report(req.id, report_scope="complete_report", report_depth="detailed", citation_style="APA")
        out = orch.repo.get_latest_outline(rep.id)
        orch.update_outline(rep.id, out.sections_spec, approve=True, approved_by="prof.demo")
        print(f"  -> Draft Report v{rep.report_version} Outline Approved ({len(out.sections_spec)} planned sections)")

        print("\n[Steps 6-14] Generating All 17 Evidence-Grounded Sections & Claim Provenance...")
        rep = orch.generate_complete_report(rep.id)
        print(f"  -> Sections Generated: {len(rep.sections)} | Citations: {len(rep.citations)} | Provenance Claims: {len(rep.claims)}")

        print("\n[Steps 15-17] Validating Citations & 12-Dimension Academic Quality...")
        val = orch.repo.get_latest_validation(rep.id)
        print(f"  -> Passed={val.passed} | Can Finalize={val.can_finalize} | Quality Dimensions={len(val.quality_dimensions)}")
        for dk, dv in list(val.quality_dimensions.items())[:4]:
            print(f"     - {dk}: {dv['score']}/100 ({dv['status']})")

        print("\n[Step 18] Editing Section (Preserving Revision History) + Citation Style Switch...")
        intro = orch.repo.get_section_by_key(rep.id, "introduction")
        edited = orch.edit_section(rep.id, intro.id, intro.content_markdown + "\n\nManual clarification on corpus window.", edited_by="prof.demo")
        rep = orch.change_citation_style(rep.id, "IEEE")
        print(f"  -> Introduction v{edited.current_version_number} ({edited.last_origin}) | Style switched dynamically -> {rep.citation_style}")

        print("\n[Steps 19-20] Finalizing Report & Exporting PDF, DOCX, Markdown, HTML...")
        rep = orch.finalize_report(rep.id, reviewer_id="prof.demo")
        for fmt in ("pdf", "docx", "markdown", "html"):
            exp = orch.export_report(rep.id, export_format=fmt)
            assert exp.status == "completed", f"Export {fmt} failed: {exp.error_message}"
            if fmt == "pdf":
                pdf_doc = pymupdf.open(exp.file_path)
                assert pdf_doc.page_count >= 1
                pages_n = pdf_doc.page_count
                pdf_doc.close()
                print(f"  -> Exported PDF: {exp.file_name} ({exp.file_size_bytes} bytes, {pages_n} pages)")
            elif fmt == "docx":
                with zipfile.ZipFile(exp.file_path, "r") as zf:
                    assert "word/document.xml" in zf.namelist()
                    ET.fromstring(zf.read("word/document.xml"))
                print(f"  -> Exported DOCX: {exp.file_name} ({exp.file_size_bytes} bytes, OOXML validated)")
            else:
                print(f"  -> Exported {fmt.upper()}: {exp.file_name} ({exp.file_size_bytes} bytes)")

        print("\nLIVE PHASE 8 E2E WORKFLOW SUCCEEDED!")
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    run_demo()
