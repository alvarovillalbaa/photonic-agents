"""Tests for domain models."""

import pytest
from pathlib import Path

from cyberagents.core.domain.context import RepoContext
from cyberagents.core.domain.inventory import RepoInventory, ProjectMetadata, LanguageInfo
from cyberagents.core.domain.findings import SecurityFinding, EvidenceRef
from cyberagents.core.domain.base import SeverityLevel, FindingType


class TestRepoContext:
    """Test RepoContext functionality."""

    def test_context_creation(self):
        """Test basic context creation."""
        context = RepoContext(
            repo_path="/test/repo",
            session_id="test-session"
        )

        assert context.repo_path == "/test/repo"
        assert context.session_id == "test-session"
        assert context.run_profile.value == "standard"
        assert context.findings == []

    def test_path_validation(self, tmp_path):
        """Test path validation."""
        repo_path = str(tmp_path)
        context = RepoContext(repo_path=repo_path, session_id="test")

        # Valid path should pass
        context.validate_path(repo_path)

        # Invalid path should raise
        with pytest.raises(ValueError):
            context.validate_path("/outside/path")

    def test_path_resolution(self, tmp_path):
        """Test path resolution."""
        context = RepoContext(repo_path=str(tmp_path), session_id="test")

        # Test relative path resolution
        full_path = context.resolve_path("test.txt")
        expected = tmp_path / "test.txt"
        assert full_path == str(expected)


class TestSecurityFinding:
    """Test SecurityFinding model."""

    def test_finding_creation(self):
        """Test basic finding creation."""
        evidence = EvidenceRef(
            type="file",
            file_path="src/main.py",
            line_start=10,
            content="query = f\"SELECT * FROM users WHERE id = {user_id}\""
        )

        finding = SecurityFinding(
            id="test-finding-1",
            type=FindingType.SAST,
            title="SQL Injection Vulnerability",
            description="User input is used directly in SQL query",
            severity=SeverityLevel.HIGH,
            risk_score=7.0,
            evidence=[evidence],
            recommended_fix="Use parameterized queries",
            scanner="semgrep"
        )

        assert finding.id == "test-finding-1"
        assert finding.type == FindingType.SAST
        assert finding.severity == SeverityLevel.HIGH
        assert finding.is_critical() == False  # HIGH is not critical
        assert finding.get_primary_evidence_location() == "src/main.py:10"

    def test_critical_finding(self):
        """Test critical finding detection."""
        finding = SecurityFinding(
            id="critical-1",
            type=FindingType.SECRET,
            title="Hardcoded API Key",
            severity=SeverityLevel.CRITICAL,
            risk_score=9.0,
            evidence=[],
            recommended_fix="Remove hardcoded key",
            scanner="gitleaks"
        )

        assert finding.is_critical() == True


class TestRepoInventory:
    """Test RepoInventory model."""

    def test_inventory_creation(self):
        """Test inventory creation."""
        metadata = ProjectMetadata(
            name="test-project",
            description="Test project description"
        )

        languages = [
            LanguageInfo(
                name="Python",
                files=["main.py", "utils.py"],
                file_count=2
            )
        ]

        inventory = RepoInventory(
            project_metadata=metadata,
            languages=languages,
            total_files=2,
            total_size_bytes=1024
        )

        assert inventory.project_metadata.name == "test-project"
        assert len(inventory.languages) == 1
        assert inventory.total_files == 2


class TestDataModelValidation:
    """Test data model validation."""

    def test_invalid_severity(self):
        """Test invalid severity handling."""
        with pytest.raises(ValueError):
            SecurityFinding(
                id="test",
                type=FindingType.SAST,
                title="Test",
                severity="invalid",  # Invalid enum value
                risk_score=5.0,
                evidence=[],
                recommended_fix="Fix it",
                scanner="test"
            )

    def test_missing_required_fields(self):
        """Test missing required fields."""
        with pytest.raises(ValueError):
            SecurityFinding(
                # Missing required fields
                type=FindingType.SAST,
                title="Test",
                severity=SeverityLevel.MEDIUM,
                risk_score=4.0,
                evidence=[],
                recommended_fix="Fix it",
                scanner="test"
            )