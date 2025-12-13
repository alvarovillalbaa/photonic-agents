"""Inventory agent for repository analysis."""

from typing import List, Any
from pathlib import Path

from agents import RunContextWrapper, function_tool

from .base import BaseAgent
from ..domain.context import RepoContext
from ..domain.inventory import (
    RepoInventory, ProjectMetadata, LanguageInfo, DependencyInfo,
    BuildConfig, SecurityAssetInventory, CycloneDX_SBOM, ScanPlan
)


class InventoryAgent(BaseAgent[RepoInventory]):
    """Agent responsible for building comprehensive repository inventory."""

    def __init__(self, name: str = "inventory_agent", model: str = "gpt-5.1-codex-mini", max_turns: int = 100):
        super().__init__(name, model, max_turns)

    def _build_instructions(self) -> str:
        return """You are an expert security inventory specialist. Your task is to systematically catalog all security-relevant aspects of this codebase.

Follow this process:
1. Analyze repository structure and metadata
2. Identify all code languages and frameworks
3. Extract dependency information from all manifest files
4. Catalog build/deployment configurations
5. Identify security hotspots and data flows
6. Generate SBOM and scan planning

Be thorough but efficient. Focus on actionable security insights.

Always provide evidence for your findings and maintain accuracy."""

    def _get_tools(self) -> List[Any]:
        return [
            list_repo_files,
            read_file_content,
            get_git_metadata,
            detect_languages,
            parse_dependency_files,
            analyze_build_configs,
            identify_security_assets,
        ]

    def _get_output_type(self) -> Any:
        from agents import AgentOutputSchema
        return AgentOutputSchema(RepoInventory, strict_json_schema=False)

    def _build_input(self, context: RepoContext) -> str:
        return f"""Build a comprehensive security inventory for the repository at {context.repo_path}.

Requirements:
- Analyze repository structure, languages, and frameworks
- Extract all dependencies across ecosystems
- Identify build/deployment configurations
- Catalog security-relevant assets and hotspots
- Generate SBOM and scanning recommendations

Focus on security-relevant information that will guide vulnerability analysis."""

    async def _validate_agent_context(self, context: RepoContext) -> None:
        """Validate context for inventory analysis."""
        if context.inventory is not None:
            raise ValueError("Inventory has already been built for this context")


# Tool implementations

@function_tool
def list_repo_files(
    ctx: RunContextWrapper[RepoContext],
    root_path: str,
    include_patterns: List[str] = None,
    exclude_patterns: List[str] = [".git/**", "**/node_modules/**", "**/__pycache__/**"],
    max_files: int = 10000
) -> dict:
    """
    Recursively list all files in a repository with security validation.

    Args:
        root_path: Repository root path
        include_patterns: Glob patterns to include
        exclude_patterns: Glob patterns to exclude
        max_files: Maximum number of files to return

    Returns:
        Dictionary with files list and metadata
    """
    # Security validation
    ctx.context.validate_path(root_path)

    root = Path(root_path)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Invalid repository path: {root_path}")

    files = []
    total_size = 0

    # Use pathlib for cross-platform compatibility
    import fnmatch

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        # Check exclude patterns
        relative_path = str(path.relative_to(root))
        excluded = False
        for pattern in exclude_patterns:
            if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(str(path), pattern):
                excluded = True
                break
        if excluded:
            continue

        # Check include patterns
        if include_patterns:
            included = False
            for pattern in include_patterns:
                if fnmatch.fnmatch(relative_path, pattern):
                    included = True
                    break
            if not included:
                continue

        try:
            stat = path.stat()
            total_size += stat.st_size

            files.append({
                "path": relative_path,
                "absolute_path": str(path),
                "size": stat.st_size,
                "modified_time": stat.st_mtime,
                "is_text": _is_text_file(path),
            })

            if len(files) >= max_files:
                break

        except (OSError, PermissionError):
            continue

    return {
        "root_path": root_path,
        "files": files,
        "total_count": len(files),
        "total_size_bytes": total_size,
        "truncated": len(files) >= max_files
    }


@function_tool
def read_file_content(
    ctx: RunContextWrapper[RepoContext],
    file_path: str,
    start_line: int = None,
    end_line: int = None,
    max_bytes: int = 1048576  # 1MB
) -> dict:
    """
    Read file content with line number preservation and security checks.

    Args:
        file_path: Path to file
        start_line: Starting line number (1-indexed)
        end_line: Ending line number (1-indexed)
        max_bytes: Maximum bytes to read

    Returns:
        Dictionary with file content and metadata
    """
    # Security validation
    ctx.context.validate_path(file_path)
    abs_path = ctx.context.resolve_path(file_path)

    # Check file size
    stat = Path(abs_path).stat()
    if stat.st_size > max_bytes:
        raise ValueError(f"File too large: {stat.st_size} bytes > {max_bytes} limit")

    try:
        import chardet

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

        # Format with line numbers
        numbered_lines = []
        for i, line in enumerate(lines, start=start_line or 1):
            numbered_lines.append(f"{i:6}|{line.rstrip()}")

        return {
            "path": file_path,
            "content": ''.join(numbered_lines),
            "encoding": encoding,
            "total_lines": len(lines),
            "truncated": stat.st_size > max_bytes
        }

    except UnicodeDecodeError as e:
        raise ValueError(f"Cannot decode file {file_path}: {e}")
    except FileNotFoundError:
        raise ValueError(f"File not found: {file_path}")


@function_tool
def get_git_metadata(ctx: RunContextWrapper[RepoContext], repo_path: str) -> dict:
    """
    Extract Git repository metadata and status.

    Args:
        repo_path: Path to Git repository

    Returns:
        Dictionary with Git metadata
    """
    ctx.context.validate_path(repo_path)

    import subprocess
    from datetime import datetime

    def run_git_command(args: List[str]) -> str:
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
        except subprocess.CalledProcessError:
            return ""

    # Basic repo info
    commit_hash = run_git_command(['rev-parse', 'HEAD'])
    if not commit_hash:
        return {"is_git_repo": False}

    branch = run_git_command(['rev-parse', '--abbrev-ref', 'HEAD'])
    remote_url = run_git_command(['config', '--get', 'remote.origin.url'])

    # Check for uncommitted changes
    status = run_git_command(['status', '--porcelain'])
    has_changes = bool(status.strip())

    # Recent commits
    log_output = run_git_command([
        'log', '--oneline', '-5',
        '--pretty=format:%H|%s|%an|%ae|%ad'
    ])

    commits = []
    for line in log_output.split('\n'):
        if line.strip():
            parts = line.split('|', 4)
            if len(parts) >= 5:
                commits.append({
                    "hash": parts[0][:8],
                    "message": parts[1],
                    "author": parts[2],
                    "email": parts[3],
                    "date": parts[4]
                })

    return {
        "is_git_repo": True,
        "commit_hash": commit_hash,
        "branch": branch,
        "remote_url": remote_url,
        "has_uncommitted_changes": has_changes,
        "recent_commits": commits
    }


@function_tool
def detect_languages(ctx: RunContextWrapper[RepoContext], repo_path: str) -> dict:
    """
    Detect programming languages and frameworks in the repository.

    Args:
        repo_path: Repository path to analyze

    Returns:
        Dictionary with language analysis
    """
    ctx.context.validate_path(repo_path)

    # Simple language detection based on file extensions
    # In a real implementation, this would use linguist or similar
    extensions = {
        '.py': 'Python',
        '.js': 'JavaScript',
        '.ts': 'TypeScript',
        '.java': 'Java',
        '.go': 'Go',
        '.rs': 'Rust',
        '.cpp': 'C++',
        '.c': 'C',
        '.rb': 'Ruby',
        '.php': 'PHP',
    }

    frameworks = {
        'package.json': 'Node.js',
        'requirements.txt': 'Python',
        'pyproject.toml': 'Python',
        'Cargo.toml': 'Rust',
        'go.mod': 'Go',
        'Gemfile': 'Ruby',
    }

    languages = {}
    detected_frameworks = set()

    # Analyze files
    file_list = list_repo_files(ctx, repo_path, max_files=5000)
    for file_info in file_list['files']:
        ext = Path(file_info['path']).suffix.lower()

        if ext in extensions:
            lang = extensions[ext]
            if lang not in languages:
                languages[lang] = {'files': 0, 'total_lines': 0}
            languages[lang]['files'] += 1

        # Check for framework files
        filename = Path(file_info['path']).name
        if filename in frameworks:
            detected_frameworks.add(frameworks[filename])

    return {
        'languages': [
            {
                'name': lang,
                'files': info['files'],
                'framework': lang in detected_frameworks
            }
            for lang, info in languages.items()
        ],
        'frameworks': list(detected_frameworks)
    }


@function_tool
def parse_dependency_files(ctx: RunContextWrapper[RepoContext], repo_path: str) -> dict:
    """
    Parse dependency files and extract dependency information.

    Args:
        repo_path: Repository path

    Returns:
        Dictionary with dependency analysis
    """
    ctx.context.validate_path(repo_path)

    dependencies = []
    ecosystems = set()

    # Check for common dependency files
    dep_files = [
        'package.json',
        'requirements.txt',
        'pyproject.toml',
        'Cargo.toml',
        'go.mod',
        'Gemfile',
    ]

    for dep_file in dep_files:
        try:
            content = read_file_content(ctx, dep_file)
            lines = content['content'].split('\n')

            if dep_file == 'package.json':
                # Simple package.json parsing
                ecosystems.add('npm')
                # This would be more sophisticated in practice

            elif dep_file in ['requirements.txt', 'pyproject.toml']:
                ecosystems.add('pypi')
                # Parse Python dependencies

            elif dep_file == 'Cargo.toml':
                ecosystems.add('cargo')
                # Parse Rust dependencies

            # Add more parsers as needed

        except Exception:
            continue

    return {
        'dependencies': dependencies,
        'ecosystems': list(ecosystems)
    }


@function_tool
def analyze_build_configs(ctx: RunContextWrapper[RepoContext], repo_path: str) -> dict:
    """
    Analyze build and deployment configurations.

    Args:
        repo_path: Repository path

    Returns:
        Dictionary with build configuration analysis
    """
    ctx.context.validate_path(repo_path)

    configs = []

    # Look for common config files
    config_files = [
        'Dockerfile',
        'docker-compose.yml',
        'helm',
        'kubernetes',
        'Makefile',
        'package.json',  # scripts
        'pyproject.toml',  # build-system
    ]

    for config in config_files:
        try:
            # Check if file/directory exists
            if Path(ctx.context.resolve_path(config)).exists():
                configs.append({
                    'type': config,
                    'path': config,
                    'exists': True
                })
        except Exception:
            continue

    return {'build_configs': configs}


@function_tool
def identify_security_assets(ctx: RunContextWrapper[RepoContext], repo_path: str) -> dict:
    """
    Identify security-relevant assets and configurations.

    Args:
        repo_path: Repository path

    Returns:
        Dictionary with security asset analysis
    """
    ctx.context.validate_path(repo_path)

    assets = {
        'auth_configs': [],
        'crypto_usage': [],
        'secret_references': [],
        'exposed_ports': []
    }

    # This would analyze files for security-relevant patterns
    # For now, return empty structure

    return assets


def _is_text_file(path: Path) -> bool:
    """Check if a file is likely to be a text file."""
    try:
        with open(path, 'rb') as f:
            chunk = f.read(1024)
            # Simple heuristic: check if most bytes are printable ASCII
            text_chars = bytes(range(32, 127)) + b'\n\r\t'
            return len(chunk) > 0 and len([c for c in chunk if c in text_chars]) / len(chunk) > 0.8
    except Exception:
        return False