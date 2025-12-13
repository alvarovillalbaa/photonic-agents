"""Repository inventory and metadata models."""

from typing import Any, Dict, List, Optional, Set
from pathlib import Path
from pydantic import Field

from .base import BaseModel, Ecosystem, TimestampedModel


class ProjectMetadata(BaseModel):
    """Metadata about the repository project."""

    name: str = Field(..., description="Project name")
    version: Optional[str] = Field(None, description="Project version if detectable")
    description: Optional[str] = Field(None, description="Project description")

    # VCS information
    vcs_type: str = Field(default="git", description="Version control system")
    commit_hash: Optional[str] = Field(None, description="Current commit hash")
    branch: Optional[str] = Field(None, description="Current branch")
    remote_url: Optional[str] = Field(None, description="Remote repository URL")
    has_uncommitted_changes: bool = Field(default=False, description="Uncommitted changes present")

    # Repository structure
    is_monorepo: bool = Field(default=False, description="Whether this is a monorepo")
    subprojects: List[str] = Field(default_factory=list, description="Detected subprojects")

    # Timestamps
    last_commit_date: Optional[str] = Field(None, description="Last commit date")


class LanguageInfo(BaseModel):
    """Information about a programming language in the repository."""

    name: str = Field(..., description="Language name")
    files: List[str] = Field(default_factory=list, description="Files for this language")
    file_count: int = Field(default=0, description="Number of files")
    total_lines: int = Field(default=0, description="Total lines of code")
    framework: Optional[str] = Field(None, description="Detected framework")
    version: Optional[str] = Field(None, description="Language/framework version")


class DependencyInfo(BaseModel):
    """Information about a dependency."""

    name: str = Field(..., description="Dependency name")
    version: str = Field(..., description="Version constraint or exact version")
    ecosystem: Ecosystem = Field(..., description="Package ecosystem")
    source_file: str = Field(..., description="File where dependency is declared")
    is_direct: bool = Field(default=True, description="Whether this is a direct dependency")
    transitive_deps: List[str] = Field(
        default_factory=list,
        description="Transitive dependencies (for dependency graphs)"
    )
    license: Optional[str] = Field(None, description="Dependency license")
    vulnerabilities: List[str] = Field(
        default_factory=list,
        description="Known vulnerability IDs"
    )


class BuildConfig(BaseModel):
    """Build and deployment configuration."""

    type: str = Field(..., description="Configuration type (docker, helm, etc.)")
    file_path: str = Field(..., description="Path to configuration file")
    language: Optional[str] = Field(None, description="Associated language if applicable")
    services: List[str] = Field(default_factory=list, description="Detected services")
    ports: List[int] = Field(default_factory=list, description="Exposed ports")
    environment_vars: List[str] = Field(
        default_factory=list,
        description="Referenced environment variables"
    )


class SecurityAsset(BaseModel):
    """Security-relevant asset or configuration."""

    type: str = Field(..., description="Asset type (auth_config, crypto, secrets, etc.)")
    file_path: str = Field(..., description="Path to asset")
    line_start: Optional[int] = Field(None, description="Starting line number")
    line_end: Optional[int] = Field(None, description="Ending line number")
    content: Optional[str] = Field(None, description="Asset content (redacted if sensitive)")
    metadata: Dict[str, str] = Field(
        default_factory=dict,
        description="Additional metadata"
    )


class SecurityAssetInventory(BaseModel):
    """Inventory of security-relevant assets."""

    auth_configs: List[SecurityAsset] = Field(
        default_factory=list,
        description="Authentication configurations"
    )
    crypto_usage: List[SecurityAsset] = Field(
        default_factory=list,
        description="Cryptographic operations"
    )
    secret_references: List[SecurityAsset] = Field(
        default_factory=list,
        description="Secret/API key references"
    )
    external_integrations: List[SecurityAsset] = Field(
        default_factory=list,
        description="External service integrations"
    )
    exposed_ports: List[int] = Field(
        default_factory=list,
        description="Network ports exposed in configs"
    )


class CycloneDX_SBOM(BaseModel):
    """CycloneDX Software Bill of Materials."""

    version: str = Field(default="1.4", description="SBOM specification version")
    components: List[Dict] = Field(
        default_factory=list,
        description="SBOM components in CycloneDX format"
    )
    metadata: Dict = Field(
        default_factory=dict,
        description="SBOM metadata"
    )


class ScanPlan(BaseModel):
    """Plan for security scanning based on inventory."""

    scanners_to_run: List[str] = Field(
        default_factory=list,
        description="Scanners that should be executed"
    )
    scan_targets: List[str] = Field(
        default_factory=list,
        description="Files/directories to scan"
    )
    scan_reasons: Dict[str, str] = Field(
        default_factory=dict,
        description="Reasons for running specific scanners"
    )
    estimated_scan_time: int = Field(
        default=0,
        description="Estimated scan time in seconds"
    )
    resource_requirements: Dict[str, Any] = Field(
        default_factory=dict,
        description="Resource requirements for scanning"
    )


class RepoInventory(BaseModel):
    """Complete inventory of repository security-relevant assets."""

    # Core metadata
    project_metadata: ProjectMetadata = Field(..., description="Project metadata")

    # Language and framework analysis
    languages: List[LanguageInfo] = Field(
        default_factory=list,
        description="Programming languages and frameworks"
    )

    # Dependency analysis
    dependencies: List[DependencyInfo] = Field(
        default_factory=list,
        description="All dependencies across ecosystems"
    )
    ecosystems: Set[Ecosystem] = Field(
        default_factory=set,
        description="Package ecosystems present"
    )

    # Build and deployment
    build_configs: List[BuildConfig] = Field(
        default_factory=list,
        description="Build and deployment configurations"
    )

    # Security assets
    security_assets: SecurityAssetInventory = Field(
        default_factory=SecurityAssetInventory,
        description="Security-relevant assets inventory"
    )

    # SBOM and scan planning
    sbom: CycloneDX_SBOM = Field(
        default_factory=CycloneDX_SBOM,
        description="Software Bill of Materials"
    )
    scan_plan: ScanPlan = Field(
        default_factory=ScanPlan,
        description="Recommended scanning plan"
    )

    # File index
    file_index: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Index of all files with metadata"
    )
    total_files: int = Field(default=0, description="Total number of files")
    total_size_bytes: int = Field(default=0, description="Total repository size in bytes")

    # Hot paths for security scanning
    hot_paths: List[str] = Field(
        default_factory=list,
        description="High-priority paths for security scanning"
    )