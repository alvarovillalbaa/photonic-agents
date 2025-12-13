"""Base domain models and utilities."""

from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel as PydanticBaseModel, Field, ConfigDict
from enum import Enum


class BaseModel(PydanticBaseModel):
    """Base model with common configuration."""

    model_config = ConfigDict(
        validate_assignment=True,
        str_strip_whitespace=True,
        extra="forbid",  # Prevent extra fields
    )


class TimestampedModel(BaseModel):
    """Model with automatic timestamp fields."""

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SeverityLevel(str, Enum):
    """Security finding severity levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ExploitabilityLevel(str, Enum):
    """Exploitability assessment levels."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class FindingType(str, Enum):
    """Types of security findings."""

    DEPENDENCY = "dependency"
    SAST = "sast"  # Static Application Security Testing
    SECRET = "secret"
    IAC = "iac"  # Infrastructure as Code
    CONFIG = "config"


class Ecosystem(str, Enum):
    """Package ecosystems."""

    NPM = "npm"
    PYPI = "pypi"
    MAVEN = "maven"
    NUGET = "nuget"
    RUBYGEMS = "rubygems"
    CARGO = "cargo"
    GO = "go"
    COMPOSER = "composer"
    GEM = "gem"
    OTHER = "other"


class EvidenceType(str, Enum):
    """Types of evidence for findings."""

    FILE = "file"
    LINE_RANGE = "line_range"
    DEPENDENCY = "dependency"
    CONFIG = "config"
    OUTPUT = "output"


class RiskLevel(str, Enum):
    """Risk assessment levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SecurityProfile(str, Enum):
    """Security scanning profiles."""

    FAST = "fast"
    STANDARD = "standard"
    STRICT = "strict"