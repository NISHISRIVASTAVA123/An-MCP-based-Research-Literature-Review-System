"""Phase 12R Stage E (P12-R05): Concurrent Initial Canonical Corpus Cap Control Tests."""

import asyncio
import json
from pathlib import Path
import subprocess
import sys
import threading
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_execution import SearchExecution
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.services.literature.search_service import LiteratureSearchService
from backend.app.services.persistence.database import init_db
from backend.app.services.providers.base_provider import RawPaperRecord


def _seed_corpus_db(db_path: Path, max_papers: int = 3):
    eng = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = Sess()
    req = ResearchRequest(
        id="req-conc-001",
        topic="Federated Learning Privacy",
        objective="Concurrent cap test",
        domain="AI",
        start_year=2020,
        end_year=2026,
        max_papers=max_papers,
        preferred_databases=["openalex"],
    )
    db.add(req)
    db.flush()
    strat = SearchStrategy(request_id=req.id, concepts=["fl"], keywords=["privacy"], synonyms={}, query_combinations=[])
    db.add(strat)
    db.flush()
    db.add(StrategyQuery(strategy_id=strat.id, target_database="openalex", query_text="fl privacy", is_enabled=True))
    # Pre-seed 2 initial_search papers (leaving 1 slot under max_papers=3) + 1 exempt manual paper
    db.add_all([
        Paper(
            id="init-1",
            request_id=req.id,
            title="Initial Study One",
            normalized_title="initial study one",
            paper_origin="initial_search",
            has_abstract=True,
        ),
        Paper(
            id="init-2",
            request_id=req.id,
            title="Initial Study Two",
            normalized_title="initial study two",
            paper_origin="initial_search",
            has_abstract=True,
        ),
        Paper(
            id="man-1",
            request_id=req.id,
            title="Manual Study Exempt",
            normalized_title="manual study exempt",
            paper_origin="manual",
            has_abstract=True,
        ),
    ])
    req_id = req.id
    db.commit()
    db.close()
    eng.dispose()
    return req_id


def test_p12_r05_concurrent_threads_and_uncapped_recording(tmp_path: Path, caplog):
    """Two concurrent sessions racing on the last remaining canonical slot serialize and obey max_papers."""
    db_path = tmp_path / "concurrent_corpus.db"
    req_id = _seed_corpus_db(db_path, max_papers=3)

    barrier = threading.Barrier(2)
    results = []
    errors = []

    def _run_worker(tag: str, doi_num: int):
        eng = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
        Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
        sess = Sess()
        try:
            req = sess.get(ResearchRequest, req_id)
            svc = LiteratureSearchService()
            rec1 = RawPaperRecord(
                source_database="openalex",
                external_id=f"oa-{tag}-1",
                title=f"Concurrent Candidate {tag} Alpha Study",
                doi=f"10.1000/conc-{doi_num}-a",
                abstract="Valid clinical research abstract.",
                publication_year=2024,
                citation_count=20 + doi_num,
            )
            rec2 = RawPaperRecord(
                source_database="openalex",
                external_id=f"oa-{tag}-2",
                title=f"Concurrent Candidate {tag} Beta Study",
                doi=f"10.1000/conc-{doi_num}-b",
                abstract="Second clinical research abstract.",
                publication_year=2024,
                citation_count=10 + doi_num,
            )

            async def _delayed_search(*_args, **_kwargs):
                barrier.wait(timeout=10)
                return [rec1, rec2]

            with patch.object(svc.providers["openalex"], "search", side_effect=_delayed_search):
                res = asyncio.run(svc.execute_search(sess, req, max_papers_per_provider=10))
                results.append(res)
        except Exception as exc:
            errors.append(repr(exc))
        finally:
            sess.close()
            eng.dispose()

    t1 = threading.Thread(target=_run_worker, args=("T1", 1))
    t2 = threading.Thread(target=_run_worker, args=("T2", 2))
    t1.start()
    t2.start()
    t1.join(timeout=15)
    t2.join(timeout=15)

    assert not errors
    assert len(results) == 2
    assert sum(r["new_papers_saved"] for r in results) == 1
    assert sum(r["capped_by_corpus_limit"] for r in results) == 3
    assert all(r["enforce_global_canonical_cap"] is True for r in results)

    check_eng = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    with sessionmaker(bind=check_eng)() as check_db:
        all_p = list(check_db.scalars(select(Paper).where(Paper.request_id == req_id)).all())
        init_p = [p for p in all_p if p.paper_origin == "initial_search"]
        assert len(init_p) == 3
        assert len(all_p) == 4  # +1 manual exempt
        execs = list(check_db.scalars(select(SearchExecution).where(SearchExecution.request_id == req_id)).all())
        assert len(execs) == 2
        assert all(ex.enforce_global_canonical_cap is True for ex in execs)

        # Explicitly disabling cap is permitted for standalone search AND explicitly recorded + warned
        req = check_db.get(ResearchRequest, req_id)
        svc2 = LiteratureSearchService()
        extra = [
            RawPaperRecord(
                source_database="openalex",
                external_id="oa-uncapped-1",
                title="Explicitly Uncapped Extra Study",
                doi="10.1000/uncapped-1",
                abstract="Valid extra study abstract.",
                publication_year=2025,
                citation_count=5,
            )
        ]
        with patch.object(svc2.providers["openalex"], "search", new_callable=AsyncMock, return_value=extra):
            res_uncap = asyncio.run(svc2.execute_search(check_db, req, enforce_global_canonical_cap=False))
        assert res_uncap["enforce_global_canonical_cap"] is False
        assert res_uncap["capped_by_corpus_limit"] == 0
        assert res_uncap["canonical_initial_papers_count"] == 4
        ex_latest = check_db.get(SearchExecution, res_uncap["execution_id"])
        assert ex_latest is not None and ex_latest.enforce_global_canonical_cap is False
        assert any("explicitly DISABLED" in rec.message for rec in caplog.records)
    check_eng.dispose()


def test_p12_r05_cross_process_corpus_race(tmp_path: Path):
    """Real multi-process OS barrier race against the same SQLite DB obeys global max_papers=3."""
    db_path = tmp_path / "proc_corpus.db"
    req_id = _seed_corpus_db(db_path, max_papers=3)
    ready_dir = tmp_path / "ready"
    ready_dir.mkdir()
    go_flag = tmp_path / "go.flag"

    child_code = (
        "import asyncio, json, sys, time\n"
        "from pathlib import Path\n"
        "from unittest.mock import patch\n"
        "from sqlalchemy import create_engine\n"
        "from sqlalchemy.orm import sessionmaker\n"
        "from backend.app.models.research_request import ResearchRequest\n"
        "from backend.app.services.literature.search_service import LiteratureSearchService\n"
        "from backend.app.services.providers.base_provider import RawPaperRecord\n"
        "tag, db_str, req_id, ready_dir, go_flag = sys.argv[1:6]\n"
        "eng = create_engine(f'sqlite:///{Path(db_str).as_posix()}', connect_args={'check_same_thread': False})\n"
        "db = sessionmaker(bind=eng, autocommit=False, autoflush=False)()\n"
        "req = db.get(ResearchRequest, req_id)\n"
        "svc = LiteratureSearchService()\n"
        "recs = [RawPaperRecord(source_database='openalex', external_id=f'p-{tag}', title=f'Proc Study {tag} Unique', doi=f'10.1000/proc-{tag}', abstract='Research abstract.', publication_year=2024, citation_count=10)]\n"
        "async def _fake(*_a, **_kw):\n"
        "    Path(ready_dir, f'{tag}.ready').write_text('1')\n"
        "    while not Path(go_flag).exists():\n"
        "        time.sleep(0.01)\n"
        "    return recs\n"
        "with patch.object(svc.providers['openalex'], 'search', side_effect=_fake):\n"
        "    out = asyncio.run(svc.execute_search(db, req))\n"
        "print(json.dumps({'saved': out['new_papers_saved'], 'capped': out['capped_by_corpus_limit']}))\n"
    )
    repo_root = str(Path(__file__).resolve().parents[2])
    p1 = subprocess.Popen([sys.executable, "-c", child_code, "P1", str(db_path), req_id, str(ready_dir), str(go_flag)], cwd=repo_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    p2 = subprocess.Popen([sys.executable, "-c", child_code, "P2", str(db_path), req_id, str(ready_dir), str(go_flag)], cwd=repo_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    import time
    deadline = time.monotonic() + 15.0
    while len(list(ready_dir.glob("*.ready"))) < 2 and time.monotonic() < deadline:
        time.sleep(0.02)
    go_flag.write_text("go")
    out1, err1 = p1.communicate(timeout=20)
    out2, err2 = p2.communicate(timeout=20)
    assert p1.returncode == 0, err1
    assert p2.returncode == 0, err2

    r1 = json.loads(out1.strip().splitlines()[-1])
    r2 = json.loads(out2.strip().splitlines()[-1])
    assert r1["saved"] + r2["saved"] == 1
    assert r1["capped"] + r2["capped"] == 1

    check_eng = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    with sessionmaker(bind=check_eng)() as check_db:
        init_count = len([p for p in check_db.scalars(select(Paper).where(Paper.request_id == req_id)).all() if p.paper_origin == "initial_search"])
        assert init_count == 3
    check_eng.dispose()
