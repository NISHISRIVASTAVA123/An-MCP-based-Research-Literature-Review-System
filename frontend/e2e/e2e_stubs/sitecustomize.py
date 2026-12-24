"""Isolated E2E deterministic provider stubs loaded only when RESEARCHMIND_E2E_STUB=1."""

import os


def _install_e2e_stubs():
    if os.environ.get("RESEARCHMIND_E2E_STUB") != "1":
        return

    try:
        from backend.app.services.providers.base_provider import RawPaperRecord
        from backend.app.services.providers.openalex_provider import OpenAlexProvider
        from backend.app.services.providers.semantic_scholar_provider import SemanticScholarProvider
        from backend.app.services.providers.crossref_provider import CrossrefProvider
        from backend.app.services.providers.arxiv_provider import ArxivProvider
    except Exception:
        return

    def _build_papers(source_db: str, query: str):
        q = (query or "clinical AI").strip()
        if source_db == "openalex":
            return [
                RawPaperRecord(
                    source_database="openalex",
                    external_id=f"e2e-oa-1-{abs(hash(q)) % 10000}",
                    title="Federated Clinical XAI Evaluation Using SHAP Under Hospital Shift",
                    authors=["Dr. Maya Lin", "Prof. Rajesh Rao"],
                    abstract=(
                        "We evaluate SHAP and Integrated Gradients for federated sepsis prediction across "
                        "four ICU hospitals (n=18,400 patients). Methodology uses federated Cox regression and "
                        "XGBoost evaluated with AUROC (0.89) and Brier Score (0.12). Limitations include scarce "
                        "rural clinic validation and sensitivity to missing EHR vital signs. Future work should "
                        "investigate cross-site domain adaptation."
                    ),
                    publication_year=2024,
                    doi="10.1000/e2e-oa-1",
                    venue="Journal of Medical AI",
                    publication_type="journal",
                    citation_count=48,
                    keywords=["federated learning", "explainable AI", "SHAP", "clinical shift"],
                )
            ]
        if source_db == "arxiv":
            return [
                RawPaperRecord(
                    source_database="arxiv",
                    external_id=f"e2e-ax-1-{abs(hash(q)) % 10000}",
                    title="Calibrated Attributions in Federated Intensive Care Benchmarks",
                    authors=["Elena Novak", "Samir Verma"],
                    abstract=(
                        "Feature attribution benchmarks often assume i.i.d. ICU cohorts. Using MIMIC-IV and "
                        "eICU datasets, we measure calibration drift and F1-score (0.84). Limitations: synthetic "
                        "missingness assumptions restrict generalization. Future work: prospective validation."
                    ),
                    publication_year=2025,
                    doi="10.1000/e2e-ax-1",
                    venue="arXiv",
                    publication_type="preprint",
                    citation_count=19,
                    keywords=["calibration drift", "MIMIC-IV", "eICU", "explainability"],
                )
            ]
        return []

    async def _oa_search(self, query: str, start_year=None, end_year=None, limit: int = 25):
        return _build_papers("openalex", query)[:limit]

    async def _s2_search(self, query: str, start_year=None, end_year=None, limit: int = 25):
        return []

    async def _cr_search(self, query: str, start_year=None, end_year=None, limit: int = 25):
        return []

    async def _ax_search(self, query: str, start_year=None, end_year=None, limit: int = 25):
        return _build_papers("arxiv", query)[:limit]

    OpenAlexProvider.search = _oa_search
    SemanticScholarProvider.search = _s2_search
    CrossrefProvider.search = _cr_search
    ArxivProvider.search = _ax_search


_install_e2e_stubs()
