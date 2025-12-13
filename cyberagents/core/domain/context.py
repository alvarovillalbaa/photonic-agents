"""Repository context and shared state management."""

from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import Field, computed_field

from .base import BaseModel, SecurityProfile, TimestampedModel


class RepoContext(BaseModel):
    """Central context object shared across all agents in a scan run."""

    # Repository identification
    repo_path: str = Field(..., description="Absolute path to the repository root")
    commit_hash: Optional[str] = Field(None, description="Specific commit hash to analyze")
    subdir: Optional[str] = Field(None, description="Subdirectory to analyze within repo")

    # Scan configuration
    run_profile: SecurityProfile = Field(
        default=SecurityProfile.STANDARD,
        description="Security scanning profile"
    )
    session_id: str = Field(..., description="Unique session identifier for this run")

    # Agent state (updated as pipeline progresses)
    inventory: Optional["RepoInventory"] = Field(
        default=None,
        description="Repository inventory from inventory_agent"
    )
    findings: List["SecurityFinding"] = Field(
        default_factory=list,
        description="Security findings from vulnerability_agent"
    )
    remediation_plan: Optional["RemediationPlan"] = Field(
        default=None,
        description="Remediation plan from implementation_agent"
    )

    # Runtime state
    start_time: datetime = Field(default_factory=datetime.utcnow)
    agent_states: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="State tracking for each agent"
    )

    # Security and validation
    allowed_paths: List[str] = Field(
        default_factory=list,
        description="Validated paths that agents can access"
    )

    @computed_field
    @property
    def repo_name(self) -> str:
        """Extract repository name from path."""
        return Path(self.repo_path).name

    @computed_field
    @property
    def is_valid_repo(self) -> bool:
        """Check if the repository path is valid and accessible."""
        try:
            path = Path(self.repo_path)
            return path.exists() and path.is_dir()
        except (OSError, ValueError):
            return False

    def validate_path(self, path: str) -> None:
        """Validate that a path is within allowed repository bounds.

        Args:
            path: Path to validate

        Raises:
            ValueError: If path is not allowed
        """
        if not path.startswith(self.repo_path):
            raise ValueError(f"Path {path} is outside repository root {self.repo_path}")

        # Additional validation can be added here
        abs_path = Path(path).resolve()
        repo_path = Path(self.repo_path).resolve()

        if not abs_path.is_relative_to(repo_path):
            raise ValueError(f"Path {path} resolves outside repository root")

    def resolve_path(self, relative_path: str) -> str:
        """Resolve a relative path to absolute path within repo.

        Args:
            relative_path: Relative path within repository

        Returns:
            Absolute path
        """
        full_path = Path(self.repo_path) / relative_path
        return str(full_path.resolve())

    def log_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Log an event for audit trail.

        Args:
            event_type: Type of event (e.g., 'agent_start', 'finding_added')
            details: Event details
        """
        # This would integrate with the logging system
        # For now, we'll store in agent_states
        if "events" not in self.agent_states:
            self.agent_states["events"] = []

        event = {
            "timestamp": datetime.utcnow().isoformat(),
            "type": event_type,
            **details
        }
        self.agent_states["events"].append(event)

    def log_security_event(self, event_type: str, details: Dict[str, Any] = None) -> None:
        """Log a security-related event.

        Args:
            event_type: Security event type
            details: Additional event details
        """
        self.log_event(f"security_{event_type}", details or {})

    def update_agent_state(self, agent_name: str, state: Dict[str, Any]) -> None:
        """Update state for a specific agent.

        Args:
            agent_name: Name of the agent
            state: State dictionary to merge
        """
        if agent_name not in self.agent_states:
            self.agent_states[agent_name] = {}

        self.agent_states[agent_name].update(state)
        self.agent_states[agent_name]["last_updated"] = datetime.utcnow().isoformat()


# Forward references for type hints
from .inventory import RepoInventory
from .findings import SecurityFinding
from .remediation import RemediationPlan

RepoContext.model_rebuild()