"""Tests for CLI interface."""

import pytest
from click.testing import CliRunner
from pathlib import Path

from cyberagents.apps.cli.main import app


class TestCLI:
    """Test CLI commands."""

    @pytest.fixture
    def runner(self):
        """CLI test runner."""
        return CliRunner()

    @pytest.fixture
    def mock_repo(self, tmp_path):
        """Create mock repository."""
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()
        (repo_path / "main.py").write_text("print('hello')")
        return repo_path

    def test_scan_command_help(self, runner):
        """Test scan command help."""
        result = runner.invoke(app, ["scan", "--help"])
        assert result.exit_code == 0
        assert "Run security analysis" in result.output

    def test_scan_invalid_repo(self, runner):
        """Test scan with invalid repository."""
        result = runner.invoke(app, ["scan", "/nonexistent/repo"])
        assert result.exit_code == 1
        assert "does not exist" in result.output

    def test_scan_file_not_directory(self, runner, tmp_path):
        """Test scan with file instead of directory."""
        test_file = tmp_path / "not_a_repo.txt"
        test_file.write_text("test")

        result = runner.invoke(app, ["scan", str(test_file)])
        assert result.exit_code == 1
        assert "not a directory" in result.output

    def test_invalid_profile(self, runner, mock_repo):
        """Test scan with invalid profile."""
        result = runner.invoke(app, [
            "scan", str(mock_repo),
            "--profile", "invalid"
        ])
        assert result.exit_code == 1
        assert "Invalid profile" in result.output

    def test_version_command(self, runner):
        """Test version command."""
        result = runner.invoke(app, ["version"])
        assert result.exit_code == 0
        assert "CyberAgents v" in result.output

    def test_sessions_list_command(self, runner):
        """Test sessions list command."""
        result = runner.invoke(app, ["sessions", "list"])
        assert result.exit_code == 0
        # Should work even with no sessions

    def test_ci_gate_help(self, runner):
        """Test CI gate command help."""
        result = runner.invoke(app, ["ci-gate", "--help"])
        assert result.exit_code == 0
        assert "CI/CD gate" in result.output

    def test_ci_gate_invalid_repo(self, runner):
        """Test CI gate with invalid repository."""
        result = runner.invoke(app, ["ci-gate", "/nonexistent/repo"])
        assert result.exit_code == 1
        assert "does not exist" in result.output