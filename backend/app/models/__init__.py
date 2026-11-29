"""Models package initialization."""

from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.search_execution import SearchExecution
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.graph import (
    GraphNode,
    GraphEdge,
    EntityAlias,
    GraphBuildRun,
    GraphValidationRecord,
)
from backend.app.models.synthesis import (
    SynthesisRun,
    LiteratureTheme,
    LiteraturePattern,
    CandidateResearchGap,
    GapEvidenceLink,
    HumanReviewRecord,
)
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceClaim,
    CounterevidenceSearchQuery,
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceEvidence,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (
    ClaimVerificationRun,
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
    ClaimVerificationReview,
    ClaimVerificationReport,
)
from backend.app.models.gap_assessment import (
    LiteratureCoverageAssessment,
    CoverageDimension,
    ResearchGapAssessment,
    GapAssessmentDimension,
    ResidualResearchGap,
    ResearchOpportunityRanking,
    ResearchDirectionRecommendation,
    GapAssessmentReview,
)
from backend.app.models.report import (
    ResearchReport,
    ReportOutline,
    ReportSection,
    ReportSectionVersion,
    ReportClaim,
    ReportCitation,
    ReportValidationResult,
    ReportReview,
    ReportExport,
)
from backend.app.models.evaluation import (
    BenchmarkDataset,
    BenchmarkAnnotation,
    Experiment,
    ExperimentRun,
    EvaluationResult,
    HumanEvaluationRecord,
    Phase9ComparisonReport,
)

__all__ = [
    "Base",
    "ResearchRequest",
    "ResearchQuestion",
    "SearchStrategy",
    "StrategyQuery",
    "Paper",
    "PaperSource",
    "SearchExecution",
    "ScreeningRun",
    "ScreeningDecision",
    "FulltextDocument",
    "ExtractionRun",
    "EvidenceRecord",
    "EvidencePassage",
    "GraphNode",
    "GraphEdge",
    "EntityAlias",
    "GraphBuildRun",
    "GraphValidationRecord",
    "SynthesisRun",
    "LiteratureTheme",
    "LiteraturePattern",
    "CandidateResearchGap",
    "GapEvidenceLink",
    "HumanReviewRecord",
    "CounterevidenceSearchRun",
    "CounterevidenceClaim",
    "CounterevidenceSearchQuery",
    "CounterevidencePublication",
    "CounterevidenceAssessment",
    "CounterevidenceEvidence",
    "CounterevidenceProfile",
    "ClaimVerificationRun",
    "ResearchClaim",
    "ClaimEvidenceRelationship",
    "ClaimVerificationAssessment",
    "EvidenceContradiction",
    "ClaimVerificationReview",
    "ClaimVerificationReport",
    "LiteratureCoverageAssessment",
    "CoverageDimension",
    "ResearchGapAssessment",
    "GapAssessmentDimension",
    "ResidualResearchGap",
    "ResearchOpportunityRanking",
    "ResearchDirectionRecommendation",
    "GapAssessmentReview",
    "ResearchReport",
    "ReportOutline",
    "ReportSection",
    "ReportSectionVersion",
    "ReportClaim",
    "ReportCitation",
    "ReportValidationResult",
    "ReportReview",
    "ReportExport",
    "BenchmarkDataset",
    "BenchmarkAnnotation",
    "Experiment",
    "ExperimentRun",
    "EvaluationResult",
    "HumanEvaluationRecord",
    "Phase9ComparisonReport",
]
