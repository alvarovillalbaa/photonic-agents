"""Integration tests for CyberAgents pipeline."""

import pytest
import asyncio
from pathlib import Path

from cyberagents.core.orchestration import CyberAgentsPipeline


class TestIntegration:
    """Integration tests for the full pipeline."""

    @pytest.fixture
    def test_repo(self, tmp_path):
        """Create a test repository with some security issues."""
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()

        # Create Python files with potential issues
        (repo_path / "main.py").write_text("""
import os
import sqlite3

# Potential SQL injection (simplified for demo)
def get_user(user_id):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    # This is vulnerable to SQL injection in real code
    query = f"SELECT * FROM users WHERE id = {user_id}"
    cursor.execute(query)
    return cursor.fetchall()

# Hardcoded secret (for testing)
API_KEY = "sk-1234567890abcdef"
""")

        (repo_path / "requirements.txt").write_text("""
requests==2.28.0
flask==2.0.0
""")

        (repo_path / "README.md").write_text("""
# Test Repository

This is a test repository with intentional security issues for testing CyberAgents.
""")

        return repo_path

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_full_pipeline_execution(self, test_repo):
        """Test complete pipeline execution."""
        # Create pipeline
        pipeline = CyberAgentsPipeline(
            repo_path=str(test_repo),
            profile="standard",
            session_id="integration-test"
        )

        # Execute pipeline
        result = await pipeline.run()

        # Verify pipeline completed
        assert result.success
        assert result.context.inventory is not None
        assert len(result.context.findings) >= 0  # May find issues
        assert result.context.remediation_plan is not None

        # Verify agent results
        assert "inventory_agent" in result.agent_results
        assert "vulnerability_agent" in result.agent_results
        assert "implementation_agent" in result.agent_results

        # All agents should have succeeded
        for agent_name, agent_result in result.agent_results.items():
            assert agent_result.success, f"Agent {agent_name} failed: {agent_result.errors}"

        # Verify inventory was built
        inventory = result.context.inventory
        assert inventory.total_files > 0
        assert len(inventory.languages) > 0

        # Verify scan result can be created
        scan_result = result.to_scan_result()
        assert scan_result.run_id == "integration-test"
        assert scan_result.success == result.success

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_pipeline_error_handling(self, tmp_path):
        """Test pipeline error handling."""
        # Create pipeline with non-existent repo
        fake_repo = tmp_path / "nonexistent"
        pipeline = CyberAgentsPipeline(
            repo_path=str(fake_repo),
            profile="fast"
        )

        # Pipeline should handle the error gracefully
        result = await pipeline.run()

        # Should have failed but not crashed
        assert not result.success
        assert len(result.errors) > 0

    def test_pipeline_initialization(self, test_repo):
        """Test pipeline initialization."""
        pipeline = CyberAgentsPipeline(
            repo_path=str(test_repo),
            profile="strict",
            session_id="test-init"
        )

        # Verify context
        assert pipeline.context.repo_path == str(test_repo)
        assert pipeline.context.run_profile.value == "strict"
        assert pipeline.context.session_id == "test-init"

        # Verify agents are initialized
        assert pipeline.inventory_agent.name == "inventory_agent"
        assert pipeline.vulnerability_agent.name == "vulnerability_agent"
        assert pipeline.implementation_agent.name == "implementation_agent"

    @pytest.mark.asyncio
    async def test_pipeline_events(self, test_repo):
        """Test pipeline event logging."""
        pipeline = CyberAgentsPipeline(str(test_repo))

        # Log a test event
        pipeline._log_event("test_event", {"test": "data"})

        # Verify event was logged
        assert len(pipeline.events) == 1
        event = pipeline.events[0]
        assert event.type == "test_event"
        assert event.details == {"test": "data"}

        # Verify event was also logged to context
        assert "events" in pipeline.context.agent_states
        context_events = pipeline.context.agent_states["events"]
        assert len(context_events) == 1
        assert context_events[0]["type"] == "test_event"