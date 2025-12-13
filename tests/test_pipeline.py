"""Tests for pipeline orchestration."""

import pytest
import asyncio
from unittest.mock import Mock, patch
from pathlib import Path

from cyberagents.core.orchestration import CyberAgentsPipeline
from cyberagents.core.domain.context import RepoContext
from cyberagents.core.domain.results import AgentResult


class TestCyberAgentsPipeline:
    """Test pipeline orchestration."""

    @pytest.fixture
    def mock_repo(self, tmp_path):
        """Create a mock repository."""
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()

        # Create some test files
        (repo_path / "main.py").write_text("print('hello world')")
        (repo_path / "requirements.txt").write_text("requests==2.28.0")
        (repo_path / "README.md").write_text("# Test Project")

        return repo_path

    @pytest.fixture
    def pipeline(self, mock_repo):
        """Create pipeline instance."""
        return CyberAgentsPipeline(
            repo_path=str(mock_repo),
            profile="fast",
            session_id="test-session"
        )

    def test_pipeline_initialization(self, pipeline, mock_repo):
        """Test pipeline initialization."""
        assert pipeline.context.repo_path == str(mock_repo)
        assert pipeline.context.run_profile.value == "fast"
        assert pipeline.context.session_id == "test-session"

        # Check agents are initialized
        assert pipeline.inventory_agent is not None
        assert pipeline.vulnerability_agent is not None
        assert pipeline.implementation_agent is not None

    @pytest.mark.asyncio
    async def test_inventory_agent_run(self, pipeline):
        """Test inventory agent execution."""
        # Mock the agent run method
        with patch.object(pipeline.inventory_agent, 'run') as mock_run:
            mock_inventory = Mock()
            mock_run.return_value = mock_inventory

            result = await pipeline._run_inventory_agent()

            # Verify agent was called
            mock_run.assert_called_once()

            # Verify result was stored
            assert pipeline.context.inventory == mock_inventory

            # Verify agent result was recorded
            assert "inventory_agent" in pipeline.agent_results
            agent_result = pipeline.agent_results["inventory_agent"]
            assert agent_result.success == True

    @pytest.mark.asyncio
    async def test_vulnerability_agent_run(self, pipeline):
        """Test vulnerability agent execution."""
        # Set up mock inventory
        pipeline.context.inventory = Mock()

        # Mock the agent run method
        with patch.object(pipeline.vulnerability_agent, 'run') as mock_run:
            mock_result = Mock()
            mock_run.return_value = mock_result

            result = await pipeline._run_vulnerability_agent()

            # Verify agent was called
            mock_run.assert_called_once()

            # Verify findings were set (mock implementation)
            assert pipeline.context.findings is not None
            assert len(pipeline.context.findings) > 0  # Mock adds findings

            # Verify agent result was recorded
            assert "vulnerability_agent" in pipeline.agent_results

    @pytest.mark.asyncio
    async def test_implementation_agent_run(self, pipeline):
        """Test implementation agent execution."""
        # Set up mock findings
        from cyberagents.core.domain.findings import SecurityFinding, EvidenceRef
        from cyberagents.core.domain.base import SeverityLevel, FindingType

        pipeline.context.findings = [
            SecurityFinding(
                id="test-finding",
                type=FindingType.SAST,
                title="Test Finding",
                severity=SeverityLevel.MEDIUM,
                risk_score=5.0,
                evidence=[],
                recommended_fix="Fix it",
                scanner="test"
            )
        ]

        # Mock the agent run method
        with patch.object(pipeline.implementation_agent, 'run') as mock_run:
            mock_plan = Mock()
            mock_run.return_value = mock_plan

            result = await pipeline._run_implementation_agent()

            # Verify agent was called
            mock_run.assert_called_once()

            # Verify remediation plan was stored
            assert pipeline.context.remediation_plan == mock_plan

            # Verify agent result was recorded
            assert "implementation_agent" in pipeline.agent_results

    def test_pipeline_result_creation(self, pipeline):
        """Test pipeline result creation."""
        agent_results = {
            "inventory_agent": AgentResult(
                agent_name="inventory_agent",
                success=True,
                tools_used=["list_files"]
            ),
            "vulnerability_agent": AgentResult(
                agent_name="vulnerability_agent",
                success=True,
                tools_used=["run_scan"]
            )
        }

        result = pipeline.__class__.PipelineResult(pipeline.context, agent_results)

        assert result.context == pipeline.context
        assert result.agent_results == agent_results
        assert result.success == True
        assert result.errors == []

    def test_pipeline_result_with_errors(self, pipeline):
        """Test pipeline result with agent errors."""
        agent_results = {
            "inventory_agent": AgentResult(
                agent_name="inventory_agent",
                success=False,
                errors=["Agent failed"]
            )
        }

        result = pipeline.__class__.PipelineResult(pipeline.context, agent_results)

        assert result.success == False
        assert "inventory_agent: Agent failed" in result.errors

    def test_event_logging(self, pipeline):
        """Test event logging."""
        pipeline._log_event("test_event", {"key": "value"})

        assert len(pipeline.events) == 1
        event = pipeline.events[0]
        assert event.type == "test_event"
        assert event.details == {"key": "value"}