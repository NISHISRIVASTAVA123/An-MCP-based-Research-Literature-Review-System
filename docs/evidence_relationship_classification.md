# Evidence Relationship Classification & Strength Assessment (Phase 6)

## 1. Seven-Tier Evidence Classification Taxonomy

`EvidenceClassificationAgent` evaluates every retrieved evidence candidate in relation to an atomic `ResearchClaim`:

| Classification | Semantic Definition | Mapped Graph Edge |
|---|---|---|
| `supporting` | Source text directly corroborates the limitation, coverage gap, or empirical assertion | `SUPPORTS` / `REPORTS_LIMITATION` |
| `contradicting` | Full-text empirical/implementation evidence directly challenges the claim assertion | `CONTRADICTS` |
| `qualifying` | Source bounds or narrows applicability via domain, synthetic dataset, or scope qualifiers | `QUALIFIES` |
| `partially_supporting` | Supports one sub-component or provides abstract-level partial support | `PARTIALLY_SUPPORTS` |
| `partially_contradicting` | Abstract or partial evaluation challenges part of a multi-part claim | `PARTIALLY_CONTRADICTS` |
| `neutral_or_related` | Shares topic vocabulary without substantiating or challenging the claim | `RELATED_TO` |
| `insufficient` | Metadata-only (`L4`) or model inference (`L5`) lacking inspectable textual evidence | `RELATED_TO` |

---

## 2. Transparent Evidence Strength vs Model Confidence

Model confidence scores are strictly kept secondary to transparent **Evidence Strength**:
- **`strong`**: Level 1 full-text verified passage + verbatim quote + high claim-term alignment ($\ge 45\%$) + direct empirical/limitation markers + independent paper.
- **`moderate`**: Level 1–3 source with clear alignment or empirical markers.
- **`weak`**: Low alignment, secondary passage from an already counted paper, or `neutral_or_related`.
- **`insufficient`**: Metadata-only (`level_4_metadata_only`), missing text, or unverified inference.

Every `ClaimEvidenceRelationship` stores `strength_explanation`, and keeps exact `source_quotation`, `evidence_summary`, and `model_interpretation` in strictly separate database columns.

---

## 3. LLM Reliability & Prompt-Injection Safeguards

When optional LLM classification is enabled (`use_llm=True` with `GROQ_API_KEY` or `OPENAI_API_KEY`):
- Untrusted paper content is fenced inside `<paper_content>...</paper_content>` tags with explicit prompt-injection ignore rules.
- Timeouts (15s), bounded retries (2 attempts), schema validation, and source-hierarchy guards prevent hallucinated classifications and seamlessly fall back to deterministic rule-based classification on any provider error.
