"""Scan results and overall output models."""

from typing import Dict, List, Optional, Any, ClassVar
from datetime import datetime
from pydantic import Field

from .base import BaseModel, TimestampedModel
from .inventory import RepoInventory
from .findings import SecurityFinding, RiskSummary
from .remediation import RemediationPlan


class AgentResult(BaseModel):
    """Result from a single agent execution."""

    agent_name: str = Field(..., description="Name of the agent")
    success: bool = Field(default=True, description="Whether the agent completed successfully")
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    duration_seconds: float = Field(default=0.0, description="Execution duration")

    # Output data
    output: Any = Field(None, description="Agent-specific output data")
    errors: List[str] = Field(default_factory=list, description="Errors encountered")

    # Metadata
    tools_used: List[str] = Field(
        default_factory=list,
        description="Tools/functions called by this agent"
    )
    trace_reference: Optional[str] = Field(
        None,
        description="Reference to SDK trace for this agent run"
    )

    def mark_completed(self, success: bool = True, errors: List[str] = None) -> None:
        """Mark the agent execution as completed."""
        self.completed_at = datetime.utcnow()
        self.duration_seconds = (self.completed_at - self.started_at).total_seconds()
        self.success = success
        if errors:
            self.errors.extend(errors)


class ScanResult(BaseModel):
    """Complete result from a security scan run."""

    # Identification
    run_id: str = Field(..., description="Unique scan run identifier")
    session_id: str = Field(..., description="SDK session identifier")

    # Repository context
    repo_path: str = Field(..., description="Repository path that was scanned")
    commit_hash: Optional[str] = Field(None, description="Commit that was analyzed")
    scan_profile: str = Field(..., description="Security profile used")

    # Timing
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    total_duration_seconds: float = Field(default=0.0)

    # Agent results
    agent_results: Dict[str, AgentResult] = Field(
        default_factory=dict,
        description="Results from each agent in the pipeline"
    )

    # Final outputs
    inventory: Optional[RepoInventory] = Field(None, description="Repository inventory")
    findings: List[SecurityFinding] = Field(default_factory=list, description="Security findings")
    risk_summary: Optional[RiskSummary] = Field(None, description="Risk assessment summary")
    remediation_plan: Optional[RemediationPlan] = Field(None, description="Remediation plan")

    # Status
    status: str = Field(
        default="running",
        description="Scan status (running, completed, failed, cancelled)"
    )
    success: bool = Field(default=True, description="Overall scan success")
    errors: List[str] = Field(default_factory=list, description="Scan-level errors")

    # Metadata
    tools_executed: List[str] = Field(
        default_factory=list,
        description="All tools that were executed"
    )
    files_analyzed: int = Field(default=0, description="Number of files analyzed")
    scan_version: str = Field(default="1.0", description="Scanner version used")

    # Tracing and audit
    trace_references: List[str] = Field(
        default_factory=list,
        description="SDK trace references for audit"
    )
    audit_events: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Security and audit events"
    )

    def mark_completed(self, success: bool = True) -> None:
        """Mark the scan as completed."""
        self.completed_at = datetime.utcnow()
        self.total_duration_seconds = (self.completed_at - self.started_at).total_seconds()
        self.status = "completed" if success else "failed"
        self.success = success

    def add_agent_result(self, agent_name: str, result: AgentResult) -> None:
        """Add result from an agent execution."""
        self.agent_results[agent_name] = result

        # Update scan-level metrics
        self.tools_executed.extend(result.tools_used)
        self.tools_executed = list(set(self.tools_executed))  # Deduplicate

        if not result.success:
            self.errors.extend(result.errors)

    def add_audit_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Add an audit event."""
        event = {
            "timestamp": datetime.utcnow().isoformat(),
            "type": event_type,
            **details
        }
        self.audit_events.append(event)

    def get_critical_findings(self) -> List[SecurityFinding]:
        """Get all critical findings."""
        return [f for f in self.findings if f.severity.name == "CRITICAL"]

    def get_findings_by_type(self, finding_type: str) -> List[SecurityFinding]:
        """Get findings filtered by type."""
        return [f for f in self.findings if f.type.value == finding_type]

    def get_scan_summary(self) -> Dict[str, Any]:
        """Get a summary of the scan results."""
        return {
            "run_id": self.run_id,
            "repo_path": self.repo_path,
            "status": self.status,
            "success": self.success,
            "total_findings": len(self.findings),
            "critical_findings": len(self.get_critical_findings()),
            "scan_duration": self.total_duration_seconds,
            "agents_run": list(self.agent_results.keys()),
            "tools_used": self.tools_executed,
            "files_analyzed": self.files_analyzed,
        }


class PipelineEvent(BaseModel):
    """Event emitted during pipeline execution."""

    type: str = Field(..., description="Event type")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent_name: Optional[str] = Field(None, description="Agent that emitted the event")
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Event-specific details"
    )

    # Common event types
    PIPELINE_START: ClassVar[str] = "pipeline_start"
    PIPELINE_COMPLETE: ClassVar[str] = "pipeline_complete"
    AGENT_START: ClassVar[str] = "agent_start"
    AGENT_COMPLETE: ClassVar[str] = "agent_complete"
    AGENT_ERROR: ClassVar[str] = "agent_error"
    HANDOFF: ClassVar[str] = "handoff"
    TOOL_CALL: ClassVar[str] = "tool_call"
    FINDING_ADDED: ClassVar[str] = "finding_added"
    SCAN_PROGRESS: ClassVar[str] = "scan_progress"