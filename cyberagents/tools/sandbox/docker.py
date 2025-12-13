"""Docker-based sandbox for secure execution."""

import asyncio
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
import tempfile
import os

try:
    import docker
    from docker.types import Mount
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False


from ...core.domain.base import BaseModel


class ExecutionResult(BaseModel):
    """Result of sandbox execution."""

    command: List[str]
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    execution_time: float
    container_id: Optional[str] = None

    @property
    def success(self) -> bool:
        """Check if execution was successful."""
        return self.exit_code == 0 and not self.timed_out


class DockerSandbox:
    """Docker-based sandbox for secure command execution."""

    def __init__(
        self,
        image: str = "cyberagents/sandbox:latest",
        memory_limit: str = "1g",
        cpu_quota: int = 50000,  # 0.5 CPU cores
        timeout: int = 300
    ):
        """Initialize Docker sandbox.

        Args:
            image: Docker image to use for sandbox
            memory_limit: Memory limit for containers
            cpu_quota: CPU quota (100000 = 1 core)
            timeout: Default execution timeout
        """
        if not DOCKER_AVAILABLE:
            raise ImportError("Docker SDK not available. Install with: pip install docker")

        self.image = image
        self.memory_limit = memory_limit
        self.cpu_quota = cpu_quota
        self.timeout = timeout

        try:
            self.client = docker.from_env()
        except Exception as e:
            raise RuntimeError(f"Failed to connect to Docker: {e}")

    async def run_command(
        self,
        command: List[str],
        repo_path: str,
        cwd: str = "/repo",
        env: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        network_disabled: bool = True,
        read_only: bool = True
    ) -> ExecutionResult:
        """Execute command in isolated Docker container.

        Args:
            command: Command to execute
            repo_path: Host path to mount as /repo
            cwd: Working directory inside container
            env: Environment variables
            timeout: Execution timeout in seconds
            network_disabled: Whether to disable network access
            read_only: Whether root filesystem should be read-only

        Returns:
            ExecutionResult with command output
        """
        timeout = timeout or self.timeout

        # Generate unique container name
        container_name = f"cyberagents_sandbox_{uuid.uuid4().hex[:8]}"

        # Prepare mounts - read-only access to repo
        mounts = [
            Mount(
                source=repo_path,
                target="/repo",
                type="bind",
                read_only=True
            )
        ]

        # Add temp directory for writable operations
        with tempfile.TemporaryDirectory() as temp_dir:
            mounts.append(
                Mount(
                    source=temp_dir,
                    target="/tmp",
                    type="bind",
                    read_only=False
                )
            )

            # Container configuration
            container_config = {
                "image": self.image,
                "command": command,
                "name": container_name,
                "working_dir": cwd,
                "environment": env or {},
                "mounts": mounts,
                "detach": False,
                "stdout": True,
                "stderr": True,
                "mem_limit": self.memory_limit,
                "cpu_quota": self.cpu_quota,
                "cpu_period": 100000,
                "network_disabled": network_disabled,
                "read_only": read_only,
                "tmpfs": {
                    "/var/tmp": "",
                    "/var/log": ""
                },
                # Security options
                "security_opt": ["no-new-privileges:true"],
                "cap_drop": ["ALL"],
                "cap_add": [],  # No capabilities needed
            }

            try:
                # Create and start container
                container = self.client.containers.create(**container_config)

                # Run with timeout
                import time
                start_time = time.time()

                try:
                    result = await asyncio.wait_for(
                        asyncio.get_event_loop().run_in_executor(
                            None, container.wait
                        ),
                        timeout=timeout
                    )
                except asyncio.TimeoutError:
                    # Timeout occurred
                    container.stop(timeout=5)
                    execution_time = time.time() - start_time
                    return ExecutionResult(
                        command=command,
                        exit_code=-1,
                        stdout="",
                        stderr="Command timed out",
                        timed_out=True,
                        execution_time=execution_time,
                        container_id=container_name
                    )

                execution_time = time.time() - start_time

                # Get logs
                stdout = container.logs(stdout=True, stderr=False).decode('utf-8', errors='replace')
                stderr = container.logs(stdout=False, stderr=True).decode('utf-8', errors='replace')

                exit_code = result.get('StatusCode', -1)

                return ExecutionResult(
                    command=command,
                    exit_code=exit_code,
                    stdout=stdout,
                    stderr=stderr,
                    timed_out=False,
                    execution_time=execution_time,
                    container_id=container_name
                )

            except Exception as e:
                return ExecutionResult(
                    command=command,
                    exit_code=-1,
                    stdout="",
                    stderr=f"Sandbox execution failed: {e}",
                    timed_out=False,
                    execution_time=0.0,
                    container_id=container_name
                )

            finally:
                # Cleanup container
                try:
                    container = self.client.containers.get(container_name)
                    container.remove(force=True)
                except:
                    pass  # Container may already be gone

    async def run_tests(
        self,
        test_command: List[str],
        repo_path: str,
        test_results_path: Optional[str] = None
    ) -> ExecutionResult:
        """Run tests in sandbox environment.

        Args:
            test_command: Test command to execute
            repo_path: Repository path
            test_results_path: Optional path to store test results

        Returns:
            Test execution result
        """
        env = {"CI": "true", "TESTING": "true"}

        # Mount test results directory if specified
        if test_results_path:
            # Create results directory
            results_dir = Path(test_results_path)
            results_dir.mkdir(parents=True, exist_ok=True)

        return await self.run_command(
            test_command,
            repo_path=repo_path,
            env=env,
            timeout=600  # 10 minutes for tests
        )

    async def run_linter(
        self,
        linter_command: List[str],
        repo_path: str,
        config_file: Optional[str] = None
    ) -> ExecutionResult:
        """Run linter in sandbox environment.

        Args:
            linter_command: Linter command to execute
            repo_path: Repository path
            config_file: Optional linter configuration file

        Returns:
            Linter execution result
        """
        # If config file specified, ensure it's in the repo
        if config_file:
            config_path = Path(repo_path) / config_file
            if not config_path.exists():
                raise ValueError(f"Linter config file not found: {config_file}")

        return await self.run_command(
            linter_command,
            repo_path=repo_path,
            timeout=300  # 5 minutes for linting
        )

    def check_docker_availability(self) -> bool:
        """Check if Docker is available and accessible."""
        try:
            self.client.ping()
            return True
        except Exception:
            return False

    def pull_image(self) -> None:
        """Pull the sandbox image."""
        try:
            self.client.images.pull(self.image)
        except Exception as e:
            raise RuntimeError(f"Failed to pull sandbox image {self.image}: {e}")