"""Security findings and evidence models."""

from typing import Dict, List, Optional, Any
from pydantic import Field

from .base import (
    BaseModel, TimestampedModel, SeverityLevel, ExploitabilityLevel,
    FindingType, EvidenceType
)


class EvidenceRef(BaseModel):
    """Reference to evidence supporting a security finding."""

    type: EvidenceType = Field(..., description="Type of evidence")
    file_path: Optional[str] = Field(None, description="File containing evidence")
    line_start: Optional[int] = Field(None, description="Starting line number")
    line_end: Optional[int] = Field(None, description="Ending line number")
    content: Optional[str] = Field(None, description="Evidence content (redacted if sensitive)")
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional evidence metadata"
    )

    def __str__(self) -> str:
        """String representation of evidence reference."""
        if self.file_path:
            location = self.file_path
            if self.line_start:
                location += f":{self.line_start}"
                if self.line_end and self.line_end != self.line_start:
                    location += f"-{self.line_end}"
            return location
        return f"{self.type.value}"


class AttackAnalysis(BaseModel):
    """Defensive analysis of attack vectors and exploitability."""

    preconditions: List[str] = Field(
        default_factory=list,
        description="Conditions required for exploitation"
    )
    attack_paths: List[str] = Field(
        default_factory=list,
        description="Possible attack vectors (defensive analysis only)"
    )
    practicality_score: float = Field(
        ..., ge=0.0, le=10.0,
        description="How practical is exploitation (0-10, higher = more practical)"
    )
    detection_methods: List[str] = Field(
        default_factory=list,
        description="How to detect this type of attack"
    )
    mitigation_suggestions: List[str] = Field(
        default_factory=list,
        description="Immediate mitigation steps"
    )
    blast_radius: str = Field(
        default="unknown",
        description="Potential impact scope (local, service, system, network)"
    )
    confidence_level: str = Field(
        default="medium",
        description="Confidence in this analysis (low/medium/high)"
    )

    def get_risk_score(self) -> float:
        """Calculate risk score based on practicality and impact."""
        # Simple risk scoring: practicality * impact factor
        impact_factors = {
            "local": 1.0,
            "service": 2.0,
            "system": 3.0,
            "network": 4.0,
            "unknown": 2.5
        }
        impact_factor = impact_factors.get(self.blast_radius, 2.5)
        return min(10.0, self.practicality_score * impact_factor)


class SecurityFinding(BaseModel):
    """A security finding with evidence and analysis."""

    # Identification
    id: str = Field(..., description="Unique finding identifier")
    type: FindingType = Field(..., description="Type of security finding")

    # Description
    title: str = Field(..., description="Human-readable finding title")
    description: str = Field(..., description="Detailed description")
    cwe_id: Optional[str] = Field(None, description="Common Weakness Enumeration ID")
    osv_id: Optional[str] = Field(None, description="OSV vulnerability ID")

    # Severity and risk
    severity: SeverityLevel = Field(..., description="Severity level")
    cvss_score: Optional[float] = Field(
        None, ge=0.0, le=10.0,
        description="CVSS score if available"
    )
    exploitability: ExploitabilityLevel = Field(
        default=ExploitabilityLevel.UNKNOWN,
        description="How easily exploitable"
    )
    risk_score: float = Field(
        ..., ge=0.0, le=10.0,
        description="Calculated risk score"
    )

    # Evidence
    evidence: List[EvidenceRef] = Field(
        default_factory=list,
        description="Evidence supporting this finding"
    )

    # Analysis
    attack_analysis: Optional[AttackAnalysis] = Field(
        None,
        description="Detailed attack vector analysis from attack_agent"
    )

    # Remediation
    recommended_fix: str = Field(
        ...,
        description="Recommended fix or mitigation"
    )
    fix_complexity: str = Field(
        default="unknown",
        description="Complexity of implementing the fix"
    )

    # Metadata
    scanner: str = Field(..., description="Scanner that detected this finding")
    tags: List[str] = Field(
        default_factory=list,
        description="Categorization tags"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional scanner-specific metadata"
    )

    # Timestamps
    detected_at: str = Field(
        default_factory=lambda: TimestampedModel().created_at.isoformat(),
        description="When this finding was detected"
    )

    def get_primary_evidence_location(self) -> Optional[str]:
        """Get the primary file location for this finding."""
        if self.evidence:
            return str(self.evidence[0])
        return None

    def is_critical(self) -> bool:
        """Check if this is a critical finding."""
        return self.severity == SeverityLevel.CRITICAL

    def requires_attack_analysis(self) -> bool:
        """Check if this finding should be analyzed by attack_agent."""
        return (
            self.severity in [SeverityLevel.CRITICAL, SeverityLevel.HIGH] or
            self.exploitability in [ExploitabilityLevel.HIGH, ExploitabilityLevel.UNKNOWN]
        )


class SystemicIssue(BaseModel):
    """Analysis of systemic security issues across findings."""

    category: str = Field(..., description="Category of systemic issue")
    description: str = Field(..., description="Description of the systemic problem")
    affected_findings: List[str] = Field(
        default_factory=list,
        description="Finding IDs affected by this issue"
    )
    root_cause: str = Field(..., description="Root cause analysis")
    prevalence: str = Field(
        default="unknown",
        description="How widespread this issue is"
    )
    impact: str = Field(
        default="unknown",
        description="Overall impact assessment"
    )
    recommendations: List[str] = Field(
        default_factory=list,
        description="Recommendations to address systemically"
    )


class RiskSummary(BaseModel):
    """Summary of risks across all findings."""

    total_findings: int = Field(default=0, description="Total number of findings")
    critical_count: int = Field(default=0, description="Number of critical findings")
    high_count: int = Field(default=0, description="Number of high-severity findings")
    medium_count: int = Field(default=0, description="Number of medium-severity findings")
    low_count: int = Field(default=0, description="Number of low-severity findings")

    top_risks: List[SecurityFinding] = Field(
        default_factory=list,
        description="Top 10 highest-risk findings"
    )
    systemic_issues: List[SystemicIssue] = Field(
        default_factory=list,
        description="Systemic security issues identified"
    )

    quick_wins: List[str] = Field(
        default_factory=list,
        description="Low-effort, high-impact fixes"
    )
    architecture_changes: List[str] = Field(
        default_factory=list,
        description="Changes requiring architectural modifications"
    )

    overall_risk_level: str = Field(
        default="unknown",
        description="Overall risk assessment (low/medium/high/critical)"
    )

    def calculate_overall_risk(self) -> str:
        """Calculate overall risk level based on findings."""
        if self.critical_count > 0:
            return "critical"
        elif self.high_count > 5 or self.critical_count > 0:
            return "high"
        elif self.medium_count > 10 or self.high_count > 0:
            return "medium"
        elif self.total_findings > 0:
            return "low"
        else:
            return "minimal"