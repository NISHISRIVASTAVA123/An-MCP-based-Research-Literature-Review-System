# Claim Verification Methodology (Phase 6)

## 1. Atomic Claim Decomposition

Every Phase 4 `CandidateResearchGap` is broken down by `ClaimDecompositionAgent` into independently verifiable `ResearchClaim` rows rather than assigning a single coarse verdict to a broad gap.

### Supported Claim Categories (9 Categories)
1. `research_novelty`
2. `methodological_limitation`
3. `research_coverage`
4. `performance_limitation`
5. `dataset_limitation`
6. `application_domain_limitation`
7. `evaluation_limitation`
8. `unexplored_combination`
9. `research_problem`

When Phase 5 `CounterevidenceClaim` items exist for a gap, Phase 6 adapts and normalizes them into the 9-category schema while adding missing combination/assumption assertions.

---

## 2. Source Verification Hierarchy (5 Levels)

All retrieved evidence is tagged with an immutable source verification tier:

| Level | Label | Basis | Authority Cap |
|---|---|---|---|
| **Level 1** | `level_1_fulltext_verified` | Accessible full-text document + inspectable verbatim passage | Authoritative direct support/contradiction |
| **Level 2** | `level_2_fulltext_unverified` | Full-text document stored, passage anchor absent | Secondary / needs passage anchor |
| **Level 3** | `level_3_abstract_supported` | Abstract text only | Marked abstract-supported; cannot independently finalize direct refutation |
| **Level 4** | `level_4_metadata_only` | Title, year, or keywords only | **Capped at `insufficient`**; never classified as support or contradiction |
| **Level 5** | `level_5_model_inference` | Model-inferred similarity without text | Cannot verify or refute claims |

---

## 3. Claim Verification Outcomes (6 Outcomes)

Every atomic claim receives one explicit, explainable outcome:
1. **`supported`**: Verified Level 1–3 supporting items without credible contradiction. (Does *not* claim universal proof.)
2. **`contradicted`**: Credible Level 1–3 contradicting items directly challenge the specific assertion without credible counter-support.
3. **`conflicting_evidence`**: Credible supporting and contradicting items coexist; never silently resolved into supported or contradicted.
4. **`partially_supported`**: Sub-components supported while others lack evidence or have partial challenges.
5. **`qualified`**: Plausible within narrowed domain, dataset, or timeframe boundaries imposed by `qualifying` evidence or context differences.
6. **`insufficient_evidence`**: Metadata-only or neutral records cannot substantiate or refute the claim. (Does *not* prove the gap invalid.)
