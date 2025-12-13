"""Base agent class with common functionality."""

import asyncio
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, TypeVar, Generic
from datetime import datetime

from agents import Agent, RunContextWrapper, function_tool
from dataclasses import dataclass
from typing import Optional


@dataclass
class GuardrailResult:
    """Result of a guardrail validation."""
    passed: bool
    message: Optional[str] = None

from ..domain.context import RepoContext
from ..domain.results import AgentResult


TOutput = TypeVar('TOutput')


class BaseAgent(Generic[TOutput], ABC):
    """Base class for all CyberAgents with common functionality."""

    def __init__(self, name: str, model: str = "gpt-5.1-codex-max", max_turns: int = 50):
        self.name = name
        self.model = model
        self.max_turns = max_turns
        self._agent: Optional[Agent] = None
        self._instructions = self._build_instructions()
        # Tools are lazy-loaded to allow subclasses to initialize dependencies first
        self._tools: Optional[List[Any]] = None

    @property
    def _tools_list(self) -> List[Any]:
        """Get the tools list, lazy-loading if necessary."""
        if self._tools is None:
            self._tools = self._get_tools()
        return self._tools

    @property
    def agent(self) -> Agent:
        """Get the underlying OpenAI Agents SDK agent."""
        if self._agent is None:
            self._agent = self._create_agent()
        return self._agent

    @abstractmethod
    def _build_instructions(self) -> str:
        """Build the system instructions for this agent."""
        pass

    @abstractmethod
    def _get_tools(self) -> List[Any]:
        """Get the tools available to this agent."""
        pass

    def _create_agent(self) -> Agent:
        """Create the OpenAI Agents SDK agent."""
        return Agent(
            name=self.name,
            instructions=self._instructions,
            tools=self._tools_list,
            model=self.model,
            output_type=self._get_output_type(),
            input_guardrails=self._get_input_guardrails(),
            output_guardrails=self._get_output_guardrails(),
        )

    def _get_output_type(self) -> Any:
        """Get the output type for this agent (override in subclasses)."""
        return None

    def _get_input_guardrails(self) -> List[Any]:
        """Get input guardrails for this agent."""
        # TODO: Implement proper guardrails using OpenAI Agents SDK
        return []

    def _get_output_guardrails(self) -> List[Any]:
        """Get output guardrails for this agent."""
        # TODO: Implement proper guardrails using OpenAI Agents SDK
        return []

    async def run(self, ctx: RunContextWrapper[RepoContext]) -> TOutput:
        """Run the agent with the given context.

        Args:
            ctx: Run context wrapper containing RepoContext

        Returns:
            Agent output of type TOutput
        """
        start_time = datetime.utcnow()

        try:
            # Log agent start
            ctx.context.log_event("agent_start", {
                "agent": self.name,
                "timestamp": start_time.isoformat()
            })

            # Run the agent using Runner
            from agents import Runner
            result = await Runner.run(
                self.agent,
                input=self._build_input(ctx.context),
                context=ctx.context,
                max_turns=self.max_turns
            )

            # Log agent completion
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()

            ctx.context.log_event("agent_complete", {
                "agent": self.name,
                "success": True,
                "duration_seconds": duration,
                "timestamp": end_time.isoformat()
            })

            return result.final_output

        except Exception as e:
            # Log agent error
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()

            ctx.context.log_event("agent_error", {
                "agent": self.name,
                "error": str(e),
                "error_type": type(e).__name__,
                "duration_seconds": duration,
                "timestamp": end_time.isoformat()
            })

            raise

    def _build_input(self, context: RepoContext) -> str:
        """Build the input prompt for the agent.

        Args:
            context: Repository context

        Returns:
            Input string for the agent
        """
        return f"Analyze repository at {context.repo_path}"

    async def validate_context(self, context: RepoContext) -> None:
        """Validate that the context is suitable for this agent.

        Args:
            context: Repository context to validate

        Raises:
            ValueError: If context is invalid for this agent
        """
        if not context.is_valid_repo:
            raise ValueError(f"Invalid repository path: {context.repo_path}")

        # Agent-specific validation
        await self._validate_agent_context(context)

    async def _validate_agent_context(self, context: RepoContext) -> None:
        """Agent-specific context validation (override in subclasses)."""
        pass


# Guardrail implementations

class PathValidationGuardrail:
    """Guardrail that validates file paths are within allowed repository bounds."""

    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        agent_input: str
    ) -> GuardrailResult:
        """Validate paths in agent input."""
        # Check for any file paths in the input
        import re
        path_pattern = r'[./\\][\w./\\-]+'
        paths = re.findall(path_pattern, agent_input)

        for path in paths:
            try:
                ctx.context.validate_path(path)
            except ValueError as e:
                return GuardrailResult(
                    passed=False,
                    message=f"Invalid path in input: {e}"
                )

        return GuardrailResult(passed=True)


class SecretRedactionGuardrail:
    """Guardrail that redacts secrets from agent inputs."""

    SECRET_PATTERNS = [
        r'password\s*[:=]\s*[\w]+',  # password: value
        r'api_key\s*[:=]\s*[\w-]+',  # api_key: value
        r'token\s*[:=]\s*[\w-]+',    # token: value
        r'secret\s*[:=]\s*[\w-]+',   # secret: value
    ]

    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        agent_input: str
    ) -> GuardrailResult:
        """Redact secrets from agent input."""
        import re

        redacted_input = agent_input
        secrets_found = []

        for pattern in self.SECRET_PATTERNS:
            matches = re.findall(pattern, redacted_input, re.IGNORECASE)
            if matches:
                secrets_found.extend(matches)
                # Replace with redacted version
                redacted_input = re.sub(
                    pattern,
                    lambda m: m.group().replace(m.group().split('=')[-1].strip(), '[REDACTED]'),
                    redacted_input,
                    flags=re.IGNORECASE
                )

        if secrets_found:
            ctx.context.log_security_event("secrets_redacted", {
                "count": len(secrets_found),
                "patterns": list(set(secrets_found))
            })

        return GuardrailResult(passed=True, metadata={"redacted_input": redacted_input})


class SchemaValidationGuardrail:
    """Guardrail that validates agent output conforms to expected schema."""

    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        agent_output: Any
    ) -> GuardrailResult:
        """Validate agent output schema."""
        # This would be implemented with Pydantic validation
        # For now, just check that output is not None
        if agent_output is None:
            return GuardrailResult(
                passed=False,
                message="Agent output is None"
            )

        return GuardrailResult(passed=True)


class EvidenceRequirementGuardrail:
    """Guardrail that ensures security findings have evidence."""

    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        agent_output: Any
    ) -> GuardrailResult:
        """Ensure findings have evidence (for security agents only)."""
        # Only apply to security-related agents
        if not hasattr(agent_output, 'findings'):
            return GuardrailResult(passed=True)

        findings = getattr(agent_output, 'findings', [])
        for finding in findings:
            if not finding.evidence:
                return GuardrailResult(
                    passed=False,
                    message=f"Finding {finding.id} has no evidence"
                )

        return GuardrailResult(passed=True)