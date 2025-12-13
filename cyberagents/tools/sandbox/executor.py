"""Unified sandbox executor interface."""

from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod

from .docker import DockerSandbox, ExecutionResult


class SandboxExecutor(ABC):
    """Abstract base class for sandbox executors."""

    @abstractmethod
    async def run_command(
        self,
        command: List[str],
        repo_path: str,
        **kwargs
    ) -> ExecutionResult:
        """Execute command in sandbox."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if sandbox is available."""
        pass


class DockerSandboxExecutor(SandboxExecutor):
    """Docker-based sandbox executor."""

    def __init__(self, **kwargs):
        self.sandbox = DockerSandbox(**kwargs)

    async def run_command(
        self,
        command: List[str],
        repo_path: str,
        **kwargs
    ) -> ExecutionResult:
        return await self.sandbox.run_command(command, repo_path, **kwargs)

    def is_available(self) -> bool:
        return self.sandbox.check_docker_availability()


class FallbackSandboxExecutor(SandboxExecutor):
    """Fallback executor that refuses execution for security."""

    async def run_command(
        self,
        command: List[str],
        repo_path: str,
        **kwargs
    ) -> ExecutionResult:
        return ExecutionResult(
            command=command,
            exit_code=-1,
            stdout="",
            stderr="Sandbox execution not available. Install Docker for safe command execution.",
            timed_out=False,
            execution_time=0.0
        )

    def is_available(self) -> bool:
        return False


def create_sandbox_executor(sandbox_type: str = "docker", **kwargs) -> SandboxExecutor:
    """Factory function to create appropriate sandbox executor.

    Args:
        sandbox_type: Type of sandbox ("docker", "fallback")
        **kwargs: Sandbox-specific configuration

    Returns:
        Configured sandbox executor
    """
    if sandbox_type == "docker":
        executor = DockerSandboxExecutor(**kwargs)
        if executor.is_available():
            return executor

    # Fallback to safe executor that refuses execution
    return FallbackSandboxExecutor()