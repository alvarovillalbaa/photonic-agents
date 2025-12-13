# Tool Specifications & SDK Implementation

This document provides concrete implementations for all tools in the CyberAgents system using OpenAI Agents SDK patterns.

## 1. Core Repository Tools

### 1.1 File System Tools

```python
from agents import function_tool, RunContextWrapper
from pathlib import Path
from typing import List, Dict, Any
import os
import mimetypes

@function_tool
def list_repo_files(
    ctx: RunContextWrapper[RepoContext],
    root_path: str,
    include_patterns: List[str] = None,
    exclude_patterns: List[str] = ["*.git/**", "**/node_modules/**"],
    max_depth: int = 10,
    max_files: int = 10000
) -> RepoFileList:
    """
    Recursively list all files in a repository with security validation.

    Args:
        root_path: Repository root path
        include_patterns: Glob patterns to include (e.g., ["*.py", "*.js"])
        exclude_patterns: Glob patterns to exclude
        max_depth: Maximum directory depth to traverse
        max_files: Maximum number of files to return

    Returns:
        Structured list of files with metadata
    """
    # Security validation
    ctx.context.validate_path(root_path)

    root = Path(root_path)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Invalid repository path: {root_path}")

    files = []
    for path in root.rglob("*"):
        # Skip directories
        if not path.is_file():
            continue

        # Check depth limit
        try:
            depth = len(path.relative_to(root).parts)
            if depth > max_depth:
                continue
        except ValueError:
            continue  # Path outside root

        # Check exclude patterns
        relative_path = str(path.relative_to(root))
        if any(pathmatch(relative_path, pattern) for pattern in exclude_patterns):
            continue

        # Check include patterns
        if include_patterns and not any(pathmatch(relative_path, pattern) for pattern in include_patterns):
            continue

        # Get file metadata
        try:
            stat = path.stat()
            mime_type, _ = mimetypes.guess_type(str(path))

            files.append(FileInfo(
                path=relative_path,
                absolute_path=str(path),
                size=stat.st_size,
                modified_time=stat.st_mtime,
                mime_type=mime_type,
                is_text=self._is_text_file(path),
                encoding=self._detect_encoding(path)
            ))

            if len(files) >= max_files:
                break

        except (OSError, PermissionError):
            continue  # Skip inaccessible files

    return RepoFileList(
        root_path=root_path,
        files=files,
        total_count=len(files),
        truncated=len(files) >= max_files
    )

@function_tool
def read_file_content(
    ctx: RunContextWrapper[RepoContext],
    file_path: str,
    start_line: int = None,
    end_line: int = None,
    max_bytes: int = 1048576  # 1MB
) -> FileContent:
    """
    Read file content with line number preservation and security checks.

    Args:
        file_path: Path to file (relative to repo root)
        start_line: Starting line number (1-indexed)
        end_line: Ending line number (1-indexed)
        max_bytes: Maximum bytes to read

    Returns:
        File content with line numbers
    """
    # Security validation
    ctx.context.validate_path(file_path)
    abs_path = ctx.context.resolve_path(file_path)

    # Check file size
    stat = os.stat(abs_path)
    if stat.st_size > max_bytes:
        raise ValueError(f"File too large: {stat.st_size} bytes > {max_bytes} limit")

    # Detect encoding and read
    try:
        with open(abs_path, 'rb') as f:
            raw_content = f.read(max_bytes)

        # Detect encoding
        encoding = chardet.detect(raw_content)['encoding'] or 'utf-8'

        # Decode content
        content = raw_content.decode(encoding, errors='replace')

        # Split into lines
        lines = content.splitlines(keepends=True)

        # Apply line range filter
        if start_line is not None or end_line is not None:
            start_idx = (start_line - 1) if start_line else 0
            end_idx = end_line if end_line else len(lines)
            lines = lines[start_idx:end_idx]

        # Redact secrets
        redacted_lines = []
        for i, line in enumerate(lines, start=start_line or 1):
            redacted_line = ctx.context.secret_detector.redact(line)
            redacted_lines.append(f"{i:6}|{redacted_line}")

        return FileContent(
            path=file_path,
            content=''.join(redacted_lines),
            encoding=encoding,
            total_lines=len(lines),
            truncated=stat.st_size > max_bytes
        )

    except UnicodeDecodeError as e:
        raise ValueError(f"Cannot decode file {file_path}: {e}")
    except FileNotFoundError:
        raise ValueError(f"File not found: {file_path}")
```

### 1.2 Git Metadata Tools

```python
import subprocess
from datetime import datetime

@function_tool
def get_git_metadata(
    ctx: RunContextWrapper[RepoContext],
    repo_path: str
) -> GitMetadata:
    """
    Extract Git repository metadata and status.

    Args:
        repo_path: Path to Git repository

    Returns:
        Git repository metadata
    """
    ctx.context.validate_path(repo_path)

    def run_git_command(args: List[str]) -> str:
        """Run git command with error handling"""
        try:
            result = subprocess.run(
                ['git'] + args,
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode != 0:
                raise subprocess.CalledProcessError(result.returncode, result.args)
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            raise ValueError(f"Git command failed: {' '.join(args)} - {e}")

    # Get basic repo info
    try:
        commit_hash = run_git_command(['rev-parse', 'HEAD'])
        branch = run_git_command(['rev-parse', '--abbrev-ref', 'HEAD'])
        remote_url = run_git_command(['config', '--get', 'remote.origin.url'])
    except ValueError:
        # Not a git repo or no commits
        return GitMetadata(is_git_repo=False)

    # Check for uncommitted changes
    status_output = run_git_command(['status', '--porcelain'])
    has_changes = bool(status_output.strip())

    # Get recent commits
    log_output = run_git_command([
        'log', '--oneline', '-10',
        '--pretty=format:%H|%s|%an|%ae|%ad'
    ])

    commits = []
    for line in log_output.split('\n'):
        if line.strip():
            parts = line.split('|', 4)
            if len(parts) >= 5:
                commits.append(GitCommit(
                    hash=parts[0],
                    message=parts[1],
                    author_name=parts[2],
                    author_email=parts[3],
                    date=datetime.fromisoformat(parts[4].replace(' ', 'T'))
                ))

    return GitMetadata(
        is_git_repo=True,
        commit_hash=commit_hash,
        branch=branch,
        remote_url=remote_url,
        has_uncommitted_changes=has_changes,
        recent_commits=commits
    )
```

## 2. Dependency Analysis Tools

### 2.1 Universal Dependency Parser

```python
from abc import ABC, abstractmethod
from typing import Dict, List, Set
import json
import yaml
import toml

class DependencyParser(ABC):
    """Abstract base class for dependency parsers"""

    @property
    @abstractmethod
    def ecosystem(self) -> str:
        pass

    @abstractmethod
    def can_parse(self, file_path: str) -> bool:
        pass

    @abstractmethod
    def parse_dependencies(self, content: str) -> List[Dependency]:
        pass

class NPMDependencyParser(DependencyParser):
    ecosystem = "npm"

    def can_parse(self, file_path: str) -> bool:
        return Path(file_path).name in ['package.json', 'package-lock.json']

    def parse_dependencies(self, content: str) -> List[Dependency]:
        data = json.loads(content)
        dependencies = []

        # Parse dependencies and devDependencies
        for dep_type in ['dependencies', 'devDependencies']:
            if dep_type in data:
                for name, version in data[dep_type].items():
                    dependencies.append(Dependency(
                        name=name,
                        version=version,
                        ecosystem=self.ecosystem,
                        is_direct=True,
                        source_file=str(Path(file_path).name)
                    ))

        return dependencies

class PythonDependencyParser(DependencyParser):
    ecosystem = "pypi"

    def can_parse(self, file_path: str) -> bool:
        return Path(file_path).name in ['requirements.txt', 'pyproject.toml', 'Pipfile']

    def parse_dependencies(self, content: str) -> List[Dependency]:
        dependencies = []
        file_name = Path(file_path).name

        if file_name == 'requirements.txt':
            for line in content.split('\n'):
                line = line.strip()
                if line and not line.startswith('#'):
                    # Parse package==version or package>=version, etc.
                    # This is a simplified parser - real implementation would use pkg_resources
                    dependencies.append(Dependency(
                        name=line.split()[0],
                        version=line,
                        ecosystem=self.ecosystem,
                        is_direct=True,
                        source_file=file_name
                    ))
        elif file_name == 'pyproject.toml':
            data = toml.loads(content)
            if 'tool' in data and 'poetry' in data['tool']:
                poetry_deps = data['tool']['poetry'].get('dependencies', {})
                for name, version in poetry_deps.items():
                    dependencies.append(Dependency(
                        name=name,
                        version=str(version),
                        ecosystem=self.ecosystem,
                        is_direct=True,
                        source_file=file_name
                    ))

        return dependencies

@function_tool
def parse_dependency_files(
    ctx: RunContextWrapper[RepoContext],
    repo_path: str
) -> DependencyGraph:
    """
    Parse all dependency files in a repository.

    Args:
        repo_path: Repository root path

    Returns:
        Complete dependency graph
    """
    ctx.context.validate_path(repo_path)

    parsers = [
        NPMDependencyParser(),
        PythonDependencyParser(),
        # Add more parsers for other ecosystems
    ]

    all_dependencies = []
    dependency_files = []

    # Find and parse dependency files
    for file_info in list_repo_files(ctx, repo_path, max_files=1000).files:
        for parser in parsers:
            if parser.can_parse(file_info.path):
                try:
                    content = read_file_content(ctx, file_info.path).content
                    deps = parser.parse_dependencies(content)
                    all_dependencies.extend(deps)
                    dependency_files.append(DependencyFile(
                        path=file_info.path,
                        ecosystem=parser.ecosystem,
                        dependencies=deps
                    ))
                except Exception as e:
                    ctx.context.log_warning(f"Failed to parse {file_info.path}: {e}")

    return DependencyGraph(
        files=dependency_files,
        all_dependencies=all_dependencies,
        ecosystems=set(d.ecosystem for d in all_dependencies)
    )
```

### 2.2 OSV Vulnerability Scanner

```python
import aiohttp
from typing import List, Dict
import asyncio

@function_tool
def query_osv_batch(
    ctx: RunContextWrapper[RepoContext],
    packages: List[PackageQuery]
) -> OSVResults:
    """
    Query OSV database for vulnerabilities in batch.

    Args:
        packages: List of package name/version/ecosystem triples

    Returns:
        Vulnerability findings from OSV
    """
    async with aiohttp.ClientSession() as session:
        findings = []

        # Batch queries to avoid rate limits
        batch_size = 100
        for i in range(0, len(packages), batch_size):
            batch = packages[i:i + batch_size]

            # Query OSV API
            osv_url = "https://api.osv.dev/v1/querybatch"
            payload = {
                "queries": [
                    {
                        "package": {
                            "name": pkg.name,
                            "ecosystem": pkg.ecosystem
                        },
                        "version": pkg.version
                    }
                    for pkg in batch
                ]
            }

            try:
                async with session.post(osv_url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        for result in data.get('results', []):
                            if result.get('vulns'):
                                for vuln in result['vulns']:
                                    findings.append(OSVFinding(
                                        package=pkg.name,
                                        ecosystem=pkg.ecosystem,
                                        version=pkg.version,
                                        vulnerability_id=vuln['id'],
                                        summary=vuln.get('summary', ''),
                                        details=vuln.get('details', ''),
                                        severity=vuln.get('database_specific', {}).get('severity'),
                                        references=vuln.get('references', [])
                                    ))
            except Exception as e:
                ctx.context.log_error(f"OSV query failed for batch {i//batch_size}: {e}")

            # Rate limiting
            await asyncio.sleep(0.1)

        return OSVResults(findings=findings)
```

## 3. Security Scanning Tools

### 3.1 Semgrep SAST Integration

```python
import tempfile
import subprocess
from pathlib import Path

@function_tool
def run_semgrep_scan(
    ctx: RunContextWrapper[RepoContext],
    repo_path: str,
    config: str = "auto",
    rules: List[str] = None,
    exclude_patterns: List[str] = None
) -> SemgrepResults:
    """
    Run Semgrep static analysis on repository.

    Args:
        repo_path: Repository path to scan
        config: Semgrep config (auto, p/python, etc.)
        rules: Specific rules to run
        exclude_patterns: Patterns to exclude

    Returns:
        Security findings from Semgrep
    """
    ctx.context.validate_path(repo_path)

    with tempfile.TemporaryDirectory() as temp_dir:
        # Prepare semgrep command
        cmd = ['semgrep', 'scan', '--json']

        if config != "auto":
            cmd.extend(['--config', config])
        elif rules:
            # Write rules to temp file
            rules_file = Path(temp_dir) / 'rules.yml'
            rules_file.write_text('\n'.join(rules))
            cmd.extend(['--config', str(rules_file)])

        # Add exclusions
        if exclude_patterns:
            for pattern in exclude_patterns:
                cmd.extend(['--exclude', pattern])

        cmd.append(repo_path)

        try:
            # Run semgrep in sandbox
            result = await ctx.context.sandbox.run_command(
                cmd,
                cwd=temp_dir,
                timeout=300  # 5 minutes
            )

            if result.returncode == 0:
                data = json.loads(result.stdout)
                findings = []

                for result_item in data.get('results', []):
                    for finding in result_item.get('extra', {}).get('findings', []):
                        findings.append(SemgrepFinding(
                            rule_id=finding.get('check_id', ''),
                            message=finding.get('extra', {}).get('message', ''),
                            file_path=finding.get('path', ''),
                            line_start=finding.get('start', {}).get('line', 0),
                            line_end=finding.get('end', {}).get('line', 0),
                            severity=self._map_severity(finding.get('extra', {}).get('severity', 'INFO')),
                            code_snippet=finding.get('extra', {}).get('lines', ''),
                            metadata=finding.get('extra', {})
                        ))

                return SemgrepResults(findings=findings)

            else:
                raise ValueError(f"Semgrep failed: {result.stderr}")

        except subprocess.TimeoutExpired:
            raise ValueError("Semgrep scan timed out")
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse Semgrep output: {e}")
```

### 3.2 Gitleaks Secrets Scanner

```python
@function_tool
def run_gitleaks_scan(
    ctx: RunContextWrapper[RepoContext],
    repo_path: str,
    config_path: str = None,
    report_format: str = "json"
) -> GitleaksResults:
    """
    Run Gitleaks secrets scanning on repository.

    Args:
        repo_path: Repository path to scan
        config_path: Path to gitleaks config file
        report_format: Output format

    Returns:
        Secrets findings from Gitleaks
    """
    ctx.context.validate_path(repo_path)

    cmd = ['gitleaks', 'detect', '--report-format', report_format]

    if config_path:
        ctx.context.validate_path(config_path)
        cmd.extend(['--config', config_path])

    # Output to temp file
    with tempfile.NamedTemporaryFile(mode='w+', suffix=f'.{report_format}') as temp_file:
        cmd.extend(['--report-path', temp_file.name])
        cmd.append(repo_path)

        try:
            result = await ctx.context.sandbox.run_command(
                cmd,
                timeout=600  # 10 minutes for large repos
            )

            if result.returncode == 0 or result.returncode == 1:  # 1 = findings found
                if report_format == 'json':
                    data = json.loads(temp_file.read())
                    findings = []

                    for finding in data:
                        findings.append(SecretFinding(
                            rule_id=finding.get('RuleID', ''),
                            description=finding.get('Description', ''),
                            file_path=finding.get('File', ''),
                            line_number=finding.get('StartLine', 0),
                            secret_value=self._redact_secret(finding.get('Secret', '')),
                            commit_hash=finding.get('Commit', ''),
                            author=finding.get('Author', ''),
                            date=finding.get('Date', ''),
                            tags=finding.get('Tags', [])
                        ))

                    return GitleaksResults(findings=findings)
                else:
                    raise ValueError(f"Unsupported report format: {report_format}")

            else:
                raise ValueError(f"Gitleaks failed: {result.stderr}")

        except subprocess.TimeoutExpired:
            raise ValueError("Gitleaks scan timed out")
```

## 4. Sandboxed Execution Tools

### 4.1 Docker Sandbox Executor

```python
import docker
from docker.types import Mount
import uuid

class DockerSandbox:
    """Docker-based sandbox for safe command execution"""

    def __init__(self, image: str = "cyberagents/sandbox:latest"):
        self.client = docker.from_env()
        self.image = image

    async def run_command(
        self,
        command: List[str],
        repo_path: str,
        cwd: str = "/repo",
        env: Dict[str, str] = None,
        timeout: int = 300,
        memory_limit: str = "1g",
        cpu_quota: int = 50000  # 0.5 CPU cores
    ) -> ExecutionResult:
        """
        Execute command in isolated Docker container.

        Args:
            command: Command to execute
            repo_path: Host path to mount as /repo
            cwd: Working directory inside container
            env: Environment variables
            timeout: Execution timeout in seconds
            memory_limit: Memory limit for container
            cpu_quota: CPU quota (100000 = 1 core)

        Returns:
            Execution result with stdout/stderr/exit code
        """
        # Generate unique container name
        container_name = f"cyberagents_sandbox_{uuid.uuid4().hex[:8]}"

        # Prepare mounts
        mounts = [
            Mount(
                source=repo_path,
                target="/repo",
                type="bind",
                read_only=True
            )
        ]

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
            "mem_limit": memory_limit,
            "cpu_quota": cpu_quota,
            "cpu_period": 100000,
            "network_disabled": True,  # No network access
            "read_only": True,  # Read-only root filesystem
            "tmpfs": {"/tmp": ""},  # Temporary writable space
        }

        try:
            # Create and start container
            container = self.client.containers.create(**container_config)

            # Run with timeout
            result = container.wait(timeout=timeout)

            # Get logs
            stdout = container.logs(stdout=True, stderr=False).decode('utf-8', errors='replace')
            stderr = container.logs(stdout=False, stderr=True).decode('utf-8', errors='replace')

            return ExecutionResult(
                command=command,
                exit_code=result.get('StatusCode', -1),
                stdout=stdout,
                stderr=stderr,
                timed_out=result.get('Error') == 'timeout',
                execution_time=result.get('execution_time', timeout)
            )

        except docker.errors.ContainerError as e:
            return ExecutionResult(
                command=command,
                exit_code=e.exit_status,
                stdout="",
                stderr=str(e),
                timed_out=False,
                execution_time=0
            )

        except Exception as e:
            raise ValueError(f"Sandbox execution failed: {e}")

        finally:
            # Cleanup container
            try:
                container = self.client.containers.get(container_name)
                container.remove(force=True)
            except:
                pass  # Container may already be gone

@function_tool
def run_in_sandbox(
    ctx: RunContextWrapper[RepoContext],
    command: str,
    repo_path: str,
    timeout: int = 300,
    env: Dict[str, str] = None
) -> ExecutionResult:
    """
    Execute command in sandboxed environment.

    Args:
        command: Shell command to execute
        repo_path: Repository path for context
        timeout: Execution timeout in seconds
        env: Environment variables

    Returns:
        Command execution result
    """
    ctx.context.validate_path(repo_path)

    # Parse command string
    import shlex
    cmd_args = shlex.split(command)

    # Execute in sandbox
    sandbox = ctx.context.sandbox
    return await sandbox.run_command(
        cmd_args,
        repo_path=repo_path,
        timeout=timeout,
        env=env
    )
```

## 5. Patch Generation Tools

### 5.1 Unified Diff Generator

```python
import difflib
from typing import List

@function_tool
def generate_unified_diff(
    ctx: RunContextWrapper[RepoContext],
    original_content: str,
    modified_content: str,
    filename: str,
    context_lines: int = 3
) -> UnifiedDiff:
    """
    Generate unified diff between original and modified content.

    Args:
        original_content: Original file content
        modified_content: Modified file content
        filename: Filename for diff header
        context_lines: Lines of context around changes

    Returns:
        Unified diff string
    """
    original_lines = original_content.splitlines(keepends=True)
    modified_lines = modified_content.splitlines(keepends=True)

    diff = difflib.unified_diff(
        original_lines,
        modified_lines,
        fromfile=filename,
        tofile=filename,
        lineterm='',
        n=context_lines
    )

    return UnifiedDiff(
        filename=filename,
        diff=''.join(diff),
        has_changes=len(list(diff)) > 0
    )
```

### 5.2 Code Change Application

```python
@function_tool
def apply_code_changes(
    ctx: RunContextWrapper[RepoContext],
    file_path: str,
    changes: List[CodeChange]
) -> PatchResult:
    """
    Apply code changes to create modified file content.

    Args:
        file_path: Path to file to modify
        changes: List of changes to apply

    Returns:
        Modified content and diff
    """
    ctx.context.validate_path(file_path)

    # Read original content
    original_content = read_file_content(ctx, file_path).content
    lines = original_content.splitlines(keepends=True)

    # Sort changes by line number (reverse order to avoid offset issues)
    sorted_changes = sorted(changes, key=lambda c: c.line_start, reverse=True)

    # Apply changes
    modified_lines = lines[:]
    for change in sorted_changes:
        start_idx = change.line_start - 1  # Convert to 0-indexed
        end_idx = change.line_end  # Exclusive end

        # Replace lines
        modified_lines[start_idx:end_idx] = [change.new_content + '\n']

    modified_content = ''.join(modified_lines)

    # Generate diff
    diff = generate_unified_diff(
        ctx,
        original_content,
        modified_content,
        file_path
    )

    return PatchResult(
        original_content=original_content,
        modified_content=modified_content,
        diff=diff.diff,
        changes_applied=len(changes)
    )
```

## 6. MCP Tool Integrations

### 6.1 Hosted MCP Tools

```python
from agents import HostedMCPTool

# Web search for vulnerability research
web_search_tool = HostedMCPTool(
    tool_config={
        "type": "mcp",
        "server_label": "web_search",
        "server_url": "https://mcp.openai.com/web-search",
        "require_approval": "never",
        "max_results": 10
    },
    on_approval_request=web_search_approval_handler
)

# Code search for similar vulnerabilities
code_search_tool = HostedMCPTool(
    tool_config={
        "type": "mcp",
        "server_label": "code_search",
        "server_url": "https://mcp.openai.com/code-search",
        "require_approval": "never"
    }
)

# Vulnerability database search
vuln_db_tool = HostedMCPTool(
    tool_config={
        "type": "mcp",
        "server_label": "vulnerability_db",
        "server_url": "https://mcp.openai.com/vuln-db",
        "require_approval": "never"
    }
)
```

### 6.2 Local MCP Servers

```python
from agents.mcp import MCPServerStdio, MCPServerStreamableHttp

# Local filesystem server
filesystem_server = MCPServerStdio(
    name="filesystem",
    params={
        "command": "npx",
        "args": ["@modelcontextprotocol/server-filesystem", "/repo"]
    },
    tool_filter=create_secure_tool_filter([
        "read_file",
        "list_directory",
        "get_file_info"
    ])
)

# Git operations server
git_server = MCPServerStreamableHttp(
    name="git_tools",
    params={
        "url": "http://localhost:8000/mcp/git",
        "headers": {"Authorization": f"Bearer {token}"},
        "timeout": 30
    },
    cache_tools_list=True,
    max_retry_attempts=3
)

# Security analysis server
security_server = MCPServerStreamableHttp(
    name="security_tools",
    params={
        "url": "http://localhost:8001/mcp/security",
        "headers": {"Authorization": f"Bearer {token}"}
    }
)
```

## 7. Tool Error Handling & Recovery

### 7.1 Tool Error Functions

```python
def default_tool_error_function(
    ctx: RunContextWrapper[RepoContext],
    error: Exception
) -> str:
    """Default error handler for tool failures"""
    error_msg = f"Tool execution failed: {type(error).__name__}: {str(error)}"

    # Log error for debugging
    ctx.context.log_error(error_msg)

    # Return sanitized error message to LLM
    if isinstance(error, (FileNotFoundError, PermissionError)):
        return "File access error: The requested file could not be accessed."
    elif isinstance(error, subprocess.TimeoutExpired):
        return "Operation timed out: The tool took too long to execute."
    elif isinstance(error, ValueError):
        return f"Invalid input: {str(error)}"
    else:
        return "An unexpected error occurred during tool execution."

def osv_error_handler(
    ctx: RunContextWrapper[RepoContext],
    error: Exception
) -> str:
    """Specific error handler for OSV queries"""
    if isinstance(error, aiohttp.ClientError):
        return "Network error: Could not connect to vulnerability database. Please check your internet connection."
    elif isinstance(error, json.JSONDecodeError):
        return "Data parsing error: Received invalid response from vulnerability database."
    else:
        return default_tool_error_function(ctx, error)
```

### 7.2 Tool Retry Logic

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type((aiohttp.ClientError, subprocess.TimeoutExpired))
)
async def resilient_osv_query(packages: List[PackageQuery]) -> OSVResults:
    """OSV query with automatic retries"""
    return await query_osv_batch(None, packages)  # ctx would be passed in real usage

@retry(
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=2, min=5, max=30),
    retry=retry_if_exception_type(subprocess.TimeoutExpired)
)
async def resilient_semgrep_scan(repo_path: str) -> SemgrepResults:
    """Semgrep scan with retries for timeouts"""
    return await run_semgrep_scan(None, repo_path)  # ctx would be passed in real usage
```

This comprehensive tool specification provides concrete implementations for all security scanning, analysis, and remediation capabilities in the CyberAgents system, built on OpenAI Agents SDK patterns.
