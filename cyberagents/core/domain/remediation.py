"""Remediation planning and patch generation models."""

from typing import Dict, List, Optional, Any
from pydantic import Field

from .base import BaseModel, RiskLevel


class CodeChange(BaseModel):
    """A specific code change in a file."""

    file_path: str = Field(..., description="Path to file being modified")
    line_start: int = Field(..., description="Starting line number (1-indexed)")
    line_end: int = Field(..., description="Ending line number (1-indexed)")
    old_content: str = Field(..., description="Original content")
    new_content: str = Field(..., description="New content")
    change_type: str = Field(
        default="replace",
        description="Type of change (replace, insert, delete)"
    )


class PatchFile(BaseModel):
    """A unified diff patch file."""

    filename: str = Field(..., description="Target filename")
    patch_content: str = Field(..., description="Unified diff content")
    is_binary: bool = Field(default=False, description="Whether this is a binary patch")
    checksum_before: Optional[str] = Field(
        None,
        description="File checksum before patch"
    )
    checksum_after: Optional[str] = Field(
        None,
        description="File checksum after patch"
    )


class RemediationItem(BaseModel):
    """A remediation action for a specific finding."""

    finding_id: str = Field(..., description="ID of the finding this addresses")
    title: str = Field(..., description="Human-readable remediation title")
    description: str = Field(..., description="Detailed remediation description")

    # Fix strategy
    fix_type: str = Field(
        ...,
        description="Type of fix (upgrade_dependency, code_change, config_update, etc.)"
    )
    complexity: str = Field(
        default="unknown",
        description="Implementation complexity (low/medium/high)"
    )

    # Changes
    files_affected: List[str] = Field(
        default_factory=list,
        description="Files that will be modified"
    )
    changes: List[CodeChange] = Field(
        default_factory=list,
        description="Specific code changes"
    )
    patches: List[PatchFile] = Field(
        default_factory=list,
        description="Generated patch files"
    )

    # Risk assessment
    risk_of_change: RiskLevel = Field(
        default=RiskLevel.MEDIUM,
        description="Risk level of implementing this change"
    )
    breaking_change: bool = Field(
        default=False,
        description="Whether this is a breaking change"
    )
    requires_testing: bool = Field(
        default=True,
        description="Whether testing is required before deployment"
    )

    # Dependencies and prerequisites
    prerequisites: List[str] = Field(
        default_factory=list,
        description="Prerequisites for implementing this fix"
    )
    dependent_fixes: List[str] = Field(
        default_factory=list,
        description="Other fixes that must be applied first"
    )

    # Rollback
    rollback_instructions: str = Field(
        default="",
        description="How to rollback this change if needed"
    )


class RemediationSummary(BaseModel):
    """Summary of the overall remediation plan."""

    total_fixes: int = Field(default=0, description="Total number of remediation items")
    critical_fixes: int = Field(default=0, description="Number of critical fixes")
    high_fixes: int = Field(default=0, description="Number of high-priority fixes")
    medium_fixes: int = Field(default=0, description="Number of medium-priority fixes")
    low_fixes: int = Field(default=0, description="Number of low-priority fixes")

    # Timeline estimates
    estimated_effort_days: float = Field(
        default=0.0,
        description="Estimated effort in person-days"
    )
    quick_wins_count: int = Field(
        default=0,
        description="Number of quick wins (< 1 day each)"
    )

    # Risk assessment
    overall_risk: RiskLevel = Field(
        default=RiskLevel.MEDIUM,
        description="Overall risk of implementing all fixes"
    )
    breaking_changes_count: int = Field(
        default=0,
        description="Number of breaking changes"
    )

    # Categories
    by_category: Dict[str, int] = Field(
        default_factory=dict,
        description="Fixes grouped by category"
    )


class MigrationGuide(BaseModel):
    """Guide for implementing remediation changes."""

    overview: str = Field(..., description="High-level migration overview")
    phases: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Migration phases with steps"
    )
    dependencies: List[str] = Field(
        default_factory=list,
        description="Dependency update instructions"
    )
    configuration_changes: List[str] = Field(
        default_factory=list,
        description="Configuration changes required"
    )
    testing_requirements: List[str] = Field(
        default_factory=list,
        description="Testing requirements"
    )
    rollback_plan: str = Field(
        default="",
        description="Complete rollback plan"
    )


class ChangeRiskAssessment(BaseModel):
    """Risk assessment for implementing changes."""

    overall_risk: RiskLevel = Field(..., description="Overall change risk")
    risk_factors: List[str] = Field(
        default_factory=list,
        description="Factors contributing to risk"
    )
    mitigation_steps: List[str] = Field(
        default_factory=list,
        description="Steps to mitigate risks"
    )
    monitoring_recommendations: List[str] = Field(
        default_factory=list,
        description="Monitoring recommendations during deployment"
    )


class VerificationStep(BaseModel):
    """Step to verify a remediation was successful."""

    description: str = Field(..., description="Step description")
    command: Optional[str] = Field(
        None,
        description="Command to run for verification"
    )
    expected_output: Optional[str] = Field(
        None,
        description="Expected output or pattern"
    )
    manual_check: Optional[str] = Field(
        None,
        description="Manual verification instructions"
    )
    timeout_seconds: int = Field(
        default=30,
        description="Timeout for automated checks"
    )


class RemediationPlan(BaseModel):
    """Complete remediation plan for all findings."""

    # Overview
    summary: RemediationSummary = Field(..., description="Plan summary")

    # Detailed items
    items: List[RemediationItem] = Field(
        default_factory=list,
        description="Individual remediation items"
    )

    # Generated artifacts
    patches: List[PatchFile] = Field(
        default_factory=list,
        description="All generated patches"
    )

    # Guides and documentation
    migration_guide: MigrationGuide = Field(
        default_factory=MigrationGuide,
        description="Migration implementation guide"
    )

    # Verification and testing
    verification_steps: List[VerificationStep] = Field(
        default_factory=list,
        description="Steps to verify fixes work"
    )

    # Risk management
    risk_assessment: ChangeRiskAssessment = Field(
        default_factory=ChangeRiskAssessment,
        description="Overall risk assessment"
    )

    # Metadata
    generated_at: str = Field(
        default_factory=lambda: __import__('datetime').datetime.utcnow().isoformat(),
        description="When this plan was generated"
    )
    version: str = Field(default="1.0", description="Plan format version")

    def get_critical_fixes(self) -> List[RemediationItem]:
        """Get all critical-priority fixes."""
        return [item for item in self.items if item.risk_of_change == RiskLevel.CRITICAL]

    def get_quick_wins(self) -> List[RemediationItem]:
        """Get fixes that can be implemented quickly."""
        return [
            item for item in self.items
            if item.complexity == "low" and not item.breaking_change
        ]

    def get_breaking_changes(self) -> List[RemediationItem]:
        """Get fixes that introduce breaking changes."""
        return [item for item in self.items if item.breaking_change]