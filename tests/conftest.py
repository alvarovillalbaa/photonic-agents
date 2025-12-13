"""Pytest configuration and fixtures."""

import pytest
import asyncio
from pathlib import Path
from typing import Generator


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def tmp_repo(tmp_path: Path) -> Path:
    """Create a temporary repository for testing."""
    repo_path = tmp_path / "test_repo"
    repo_path.mkdir()

    # Create basic files
    (repo_path / "main.py").write_text("print('hello world')")
    (repo_path / "requirements.txt").write_text("requests==2.28.0")
    (repo_path / "README.md").write_text("# Test Repo")

    return repo_path


@pytest.fixture
def mock_context(tmp_repo: Path):
    """Create a mock repository context."""
    from cyberagents.core.domain.context import RepoContext

    return RepoContext(
        repo_path=str(tmp_repo),
        session_id="test-session"
    )


@pytest.fixture(autouse=True)
def mock_openai():
    """Mock OpenAI API calls for testing."""
    # This would mock the OpenAI Agents SDK calls
    # For now, just ensure tests don't make real API calls
    pass