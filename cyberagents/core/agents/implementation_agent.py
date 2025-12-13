"""Implementation agent for remediation planning and patch generation."""

from typing import List, Any
from pathlib import Path

from agents import RunContextWrapper, function_tool

from .base import BaseAgent
from ..domain.context import RepoContext
from ..domain.remediation import RemediationPlan, PatchFile, VerificationStep
from ..domain.findings import SecurityFinding


class ImplementationAgent(BaseAgent[RemediationPlan]):
    """Agent responsible for remediation planning and patch generation."""

    def __init__(self, name: str = "implementation_agent", model: str = "gpt-5.1-codex-max"):
        super().__init__(name, model)

    def _build_instructions(self) -> str:
        return """You are a senior security engineer specializing in vulnerability remediation. Your task is to create practical, safe remediation strategies for security findings.

For each finding:
1. Choose optimal fix strategy (upgrade/patch/refactor)
2. Generate implementation steps with code changes
3. Create unified diffs for patches
4. Provide testing and rollback procedures
5. Assess change risk and business impact

Prioritize fixes that reduce risk without breaking functionality.

Consider:
- Dependency upgrade vs code changes
- Backward compatibility requirements
- Testing complexity and coverage
- Rollback feasibility
- Change risk assessment"""

    def _get_tools(self) -> List[Any]:
        return [
            analyze_remediation_options,
            generate_dependency_patches,
            create_code_fixes,
            assess_change_risk,
            generate_verification_steps,
            create_patch_files,
        ]

    def _get_output_type(self) -> Any:
        from agents import AgentOutputSchema
        return AgentOutputSchema(RemediationPlan, strict_json_schema=False)

    def _build_input(self, context: RepoContext) -> str:
        if not context.findings:
            raise ValueError("Security findings required for remediation planning")

        finding_summary = f"{len(context.findings)} findings: "
        severity_counts = {}
        for finding in context.findings:
            severity_counts[finding.severity.value] = severity_counts.get(finding.severity.value, 0) + 1

        finding_summary += ", ".join([f"{count} {severity}" for severity, count in severity_counts.items()])

        return f"""Create a comprehensive remediation plan for repository at {context.repo_path}.

Findings Summary: {finding_summary}

Requirements:
1. Analyze each finding and determine optimal fix strategy
2. Generate actionable patches and code changes
3. Assess implementation complexity and risk
4. Create verification and testing procedures
5. Provide rollback plans for safety

Focus on fixes that can be safely implemented and thoroughly tested."""

    async def _validate_agent_context(self, context: RepoContext) -> None:
        """Validate context for remediation planning."""
        if not context.findings:
            raise ValueError("Security findings must be available for remediation planning")


# Tool implementations

@function_tool(strict_mode=False)
def analyze_remediation_options(
    finding: dict,
    codebase_context: str
) -> dict:
    """
    Analyze different remediation options for a security finding.

    Args:
        finding: Security finding details
        codebase_context: Context about the codebase

    Returns:
        Dictionary with remediation options analysis
    """
    # Mock remediation analysis
    options = []

    if finding.get("type") == "dependency":
        options = [
            {
                "strategy": "upgrade",
                "description": f"Upgrade {finding.get('package', 'package')} to latest secure version",
                "complexity": "low",
                "risk": "low",
                "effort_days": 0.5
            },
            {
                "strategy": "pin_version",
                "description": f"Pin to specific secure version of {finding.get('package', 'package')}",
                "complexity": "low",
                "risk": "low",
                "effort_days": 0.2
            }
        ]
    elif finding.get("type") == "sast":
        if "sql" in finding.get("title", "").lower():
            options = [
                {
                    "strategy": "parameterize",
                    "description": "Use parameterized queries or ORM",
                    "complexity": "medium",
                    "risk": "medium",
                    "effort_days": 2.0
                },
                {
                    "strategy": "sanitize",
                    "description": "Implement input sanitization and validation",
                    "complexity": "low",
                    "risk": "low",
                    "effort_days": 1.0
                }
            ]
        elif "xss" in finding.get("title", "").lower():
            options = [
                {
                    "strategy": "escape_output",
                    "description": "Use proper output escaping/encoding",
                    "complexity": "low",
                    "risk": "low",
                    "effort_days": 0.5
                },
                {
                    "strategy": "csp",
                    "description": "Implement Content Security Policy",
                    "complexity": "medium",
                    "risk": "low",
                    "effort_days": 1.5
                }
            ]

    return {
        "finding_id": finding.get("id"),
        "options": options,
        "recommended_option": options[0] if options else None
    }


@function_tool(strict_mode=False)
def generate_dependency_patches(
    ctx: RunContextWrapper[RepoContext],
    package_name: str,
    current_version: str,
    secure_version: str,
    dep_file_path: str
) -> dict:
    """
    Generate patches for dependency updates.

    Args:
        package_name: Name of the package to update
        current_version: Current version string
        secure_version: Secure version to update to
        dep_file_path: Path to dependency file

    Returns:
        Dictionary with patch information
    """
    # Security validation
    ctx.context.validate_path(dep_file_path)

    # Mock patch generation
    patches = []

    # Read current file content
    try:
        content = ""  # Would read actual file
        lines = content.split('\n')

        # Find and replace version
        for i, line in enumerate(lines):
            if package_name in line and current_version in line:
                old_line = line
                new_line = line.replace(current_version, secure_version)
                patches.append({
                    "file_path": dep_file_path,
                    "line_number": i + 1,
                    "old_content": old_line,
                    "new_content": new_line,
                    "change_type": "version_update"
                })
                break

    except Exception as e:
        return {"error": f"Failed to generate patch: {e}"}

    return {
        "patches": patches,
        "package": package_name,
        "version_change": f"{current_version} -> {secure_version}",
        "compatibility_notes": "Check for breaking changes in release notes"
    }


@function_tool(strict_mode=False)
def create_code_fixes(
    finding: dict,
    code_context: str
) -> dict:
    """
    Create code fixes for security vulnerabilities.

    Args:
        finding: Security finding details
        code_context: Relevant code context

    Returns:
        Dictionary with code fix suggestions
    """
    fixes = []

    if "sql" in finding.get("title", "").lower():
        # SQL injection fixes
        fixes = [
            {
                "description": "Replace string formatting with parameterized query",
                "code_changes": [
                    {
                        "file_path": finding.get("file_path", "unknown"),
                        "line_start": finding.get("line_start", 1),
                        "old_content": "query = f\"SELECT * FROM users WHERE id = {user_id}\"",
                        "new_content": "query = \"SELECT * FROM users WHERE id = %s\"",
                        "parameters": ["user_id"]
                    }
                ],
                "testing_required": True,
                "complexity": "medium"
            }
        ]
    elif "xss" in finding.get("title", "").lower():
        # XSS fixes
        fixes = [
            {
                "description": "Use proper HTML escaping",
                "code_changes": [
                    {
                        "file_path": finding.get("file_path", "unknown"),
                        "line_start": finding.get("line_start", 1),
                        "old_content": "<div>{{ user_input | safe }}</div>",
                        "new_content": "<div>{{ user_input | escape }}</div>"
                    }
                ],
                "testing_required": True,
                "complexity": "low"
            }
        ]

    return {
        "finding_id": finding.get("id"),
        "fixes": fixes,
        "selected_fix": fixes[0] if fixes else None
    }


@function_tool(strict_mode=False)
def assess_change_risk(
    changes: List[dict],
    codebase_context: str
) -> dict:
    """
    Assess the risk of implementing proposed changes.

    Args:
        changes: List of proposed code changes
        codebase_context: Context about the codebase

    Returns:
        Dictionary with risk assessment
    """
    # Mock risk assessment
    risk_factors = []
    risk_score = 0

    for change in changes:
        if change.get("change_type") == "version_update":
            risk_score += 2  # Low risk
            risk_factors.append("Dependency version change may introduce incompatibilities")
        elif "query" in change.get("old_content", "").lower():
            risk_score += 5  # Medium risk
            risk_factors.append("Database query changes may affect data integrity")
        elif "auth" in change.get("old_content", "").lower():
            risk_score += 8  # High risk
            risk_factors.append("Authentication changes may lock out users")

    risk_level = "low"
    if risk_score > 10:
        risk_level = "high"
    elif risk_score > 5:
        risk_level = "medium"

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "risk_factors": risk_factors,
        "mitigation_steps": [
            "Implement comprehensive testing",
            "Have rollback plan ready",
            "Monitor system behavior after deployment"
        ],
        "recommended_testing": ["unit_tests", "integration_tests", "regression_tests"]
    }


@function_tool(strict_mode=False)
def generate_verification_steps(fixes: List[dict]) -> dict:
    """
    Generate verification steps to confirm fixes work correctly.

    Args:
        fixes: List of applied fixes

    Returns:
        Dictionary with verification steps
    """
    steps = []

    for fix in fixes:
        if "sql" in str(fix).lower():
            steps.extend([
                {
                    "description": "Test SQL injection payloads",
                    "command": "python -m pytest tests/test_sql_injection.py -v",
                    "expected_outcome": "All tests pass",
                    "type": "automated"
                },
                {
                    "description": "Verify database queries are parameterized",
                    "command": "grep -r 'SELECT.*%s' src/",
                    "expected_outcome": "Parameterized queries found",
                    "type": "manual"
                }
            ])
        elif "xss" in str(fix).lower():
            steps.extend([
                {
                    "description": "Test XSS payloads in UI",
                    "command": "python test_xss.py",
                    "expected_outcome": "No script execution in browser",
                    "type": "manual"
                }
            ])

    return {
        "verification_steps": steps,
        "automated_steps": len([s for s in steps if s["type"] == "automated"]),
        "manual_steps": len([s for s in steps if s["type"] == "manual"]),
        "estimated_time_minutes": len(steps) * 15
    }


@function_tool(strict_mode=False)
def create_patch_files(
    ctx: RunContextWrapper[RepoContext],
    changes: List[dict],
    patch_name: str
) -> dict:
    """
    Create unified diff patch files from code changes.

    Args:
        changes: List of code changes
        patch_name: Name for the patch file

    Returns:
        Dictionary with patch file information
    """
    import difflib
    from datetime import datetime

    patches = []

    for change in changes:
        file_path = change.get("file_path")
        if not file_path:
            continue

        # Mock patch creation - would read actual files
        old_content = change.get("old_content", "")
        new_content = change.get("new_content", "")

        # Create unified diff
        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)

        diff = list(difflib.unified_diff(
            old_lines, new_lines,
            fromfile=file_path,
            tofile=file_path,
            lineterm=''
        ))

        if diff:
            patch_content = ''.join(diff)
            patches.append({
                "filename": f"{patch_name}_{Path(file_path).name}.patch",
                "patch_content": patch_content,
                "file_path": file_path,
                "hunk_count": len([l for l in diff if l.startswith('@@')]),
                "lines_changed": len([l for l in diff if l.startswith('+') or l.startswith('-')])
            })

    return {
        "patches": patches,
        "total_files": len(set(change.get("file_path") for change in changes)),
        "total_changes": len(changes),
        "created_at": datetime.utcnow().isoformat()
    }