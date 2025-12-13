# Agent Architecture Design

## Overview

The CyberAgents system implements a sophisticated multi-agent architecture using OpenAI Agents SDK primitives. This document outlines the design patterns, communication flows, and SDK integration strategies.

## Core Architecture Patterns

### 1. Agent Pipeline with Handoffs

The system uses a linear pipeline with strict agent handoffs:

```
inventory_agent → vulnerability_agent → implementation_agent
```

**SDK Implementation**:
```python
from agents import Agent, Handoff

# Define handoffs as first-class objects
inventory_to_vulnerability = Handoff(
    to_agent=vulnerability_agent,
    description="Transfer to vulnerability analysis with complete repo inventory"
)

vulnerability_to_implementation = Handoff(
    to_agent=implementation_agent,
    description="Transfer to remediation planning with prioritized findings"
)

# Configure agents with handoffs
inventory_agent = Agent(
    name="inventory_agent",
    instructions=inventory_instructions,
    handoffs=[inventory_to_vulnerability],
    tools=[inventory_tools],
    # ... other config
)

vulnerability_agent = Agent(
    name="vulnerability_agent",
    instructions=vulnerability_instructions,
    handoffs=[vulnerability_to_implementation],
    tools=[vulnerability_tools + [attack_tool]],  # attack_agent as tool
    # ... other config
)
```

### 2. Agent-as-Tool Pattern (Attack Agent)

The vulnerability agent uses the attack_agent as a specialized tool for exploitability assessment:

```python
# Define attack agent
attack_agent = Agent(
    name="attack_agent",
    instructions="""Analyze attack vectors defensively.
    Focus on preconditions, detection, and safe validation steps.
    NEVER provide exploitation instructions.""",
    tools=[attack_analysis_tools],
    output_type=AttackAnalysis,  # Pydantic schema
)

# Convert to tool
attack_tool = attack_agent.as_tool(
    tool_name="analyze_attack_vector",
    tool_description="""Assess exploitability and attack paths.
    Returns defensive analysis: preconditions, detection ideas,
    safe validation steps, and practicality score.""",
    custom_output_extractor=extract_attack_summary
)

# Integrate into vulnerability agent
vulnerability_agent = Agent(
    name="vulnerability_agent",
    tools=[scanning_tools, attack_tool],
    # ... other config
)
```

### 3. Session-Based Memory Management

All agents share conversation memory through sessions:

```python
from agents import SQLiteSession, Runner

# Create persistent session
session = SQLiteSession(
    session_id=f"scan_{repo_path}_{timestamp}",
    db_path="cyberagents.db"
)

# Run pipeline with shared memory
result = await Runner.run(
    starting_agent=inventory_agent,
    input=f"Analyze security of repository at {repo_path}",
    session=session
)
```

## Agent Communication Flow

### 1. Context Passing

**Shared Context Object**:
```python
from pydantic import BaseModel
from typing import Optional

class RepoContext(BaseModel):
    repo_path: str
    commit_hash: Optional[str] = None
    subdir: Optional[str] = None
    run_profile: str = "standard"
    session_id: str

    # Mutable state updated by agents
    inventory: Optional[RepoInventory] = None
    findings: list[SecurityFinding] = []
    remediation_plan: Optional[RemediationPlan] = None

# Context is passed to all tools and agents
async def scan_with_context(ctx: RunContextWrapper[RepoContext]):
    context = ctx.context

    # Agents update context as they progress
    context.inventory = await inventory_agent.run(ctx)
    context.findings = await vulnerability_agent.run(ctx)
    context.remediation_plan = await implementation_agent.run(ctx)
```

### 2. Typed Agent Outputs

Each agent produces structured outputs using Pydantic:

```python
class AgentOutput(BaseModel):
    """Base class for all agent outputs"""
    agent_name: str
    timestamp: datetime
    success: bool
    errors: list[str] = []

class InventoryOutput(AgentOutput):
    inventory: RepoInventory
    scan_plan: ScanPlan
    next_agent_context: str

class VulnerabilityOutput(AgentOutput):
    findings: list[SecurityFinding]
    risk_summary: RiskSummary
    attack_analyses: list[AttackAnalysis]

class ImplementationOutput(AgentOutput):
    remediation_plan: RemediationPlan
    patches: list[PatchFile]
    verification_steps: list[VerificationStep]
```

### 3. Error Handling and Recovery

**Guardrails for Error Recovery**:
```python
from agents import GuardrailResult, GuardrailTripwireTriggered

class AgentErrorGuardrail:
    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        agent: Agent
    ) -> GuardrailResult:
        try:
            # Validate agent can proceed
            self.validate_context(ctx.context)
            return GuardrailResult(passed=True)
        except Exception as e:
            return GuardrailResult(
                passed=False,
                message=f"Agent {agent.name} cannot proceed: {e}",
                metadata={"error_type": type(e).__name__}
            )

# Circuit breaker pattern
class CircuitBreakerGuardrail:
    def __init__(self, failure_threshold: int = 3):
        self.failure_count = 0
        self.failure_threshold = failure_threshold

    async def run(self, ctx, agent) -> GuardrailResult:
        if self.failure_count >= self.failure_threshold:
            return GuardrailResult(
                passed=False,
                message="Circuit breaker triggered - too many failures"
            )
        return GuardrailResult(passed=True)
```

## Tool Integration Patterns

### 1. Function Tools with Automatic Schema

```python
from agents import function_tool

@function_tool
def analyze_file_dependencies(
    ctx: RunContextWrapper[RepoContext],
    file_path: str
) -> DependencyAnalysis:
    """
    Analyze dependencies declared in a specific file.

    Args:
        file_path: Path to the dependency file (package.json, requirements.txt, etc.)
    """
    # Validate path security
    ctx.context.validate_path(file_path)

    # Perform analysis
    parser = get_parser_for_file(file_path)
    dependencies = parser.parse(file_path)

    return DependencyAnalysis(
        file_path=file_path,
        dependencies=dependencies,
        ecosystem=parser.ecosystem
    )
```

### 2. MCP Tool Integration

**Local MCP Servers**:
```python
from agents.mcp import MCPServerStdio, MCPServerStreamableHttp

# File system operations
filesystem_server = MCPServerStdio(
    name="filesystem",
    params={
        "command": "npx",
        "args": ["@modelcontextprotocol/server-filesystem", repo_path]
    },
    tool_filter=create_secure_tool_filter()  # Only safe operations
)

# Git operations
git_server = MCPServerStreamableHttp(
    name="git_tools",
    params={
        "url": "http://localhost:8000/mcp/git",
        "headers": {"Authorization": f"Bearer {token}"}
    }
)

# Attach to agents
agent = Agent(
    name="inventory_agent",
    mcp_servers=[filesystem_server, git_server],
    # ... other config
)
```

**Hosted MCP Tools**:
```python
from agents import HostedMCPTool

# Web search for vulnerability research
web_search_tool = HostedMCPTool(
    tool_config={
        "type": "mcp",
        "server_label": "web_search",
        "server_url": "https://mcp.openai.com/web-search",
        "require_approval": "never"
    }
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
```

### 3. Tool Guardrails

```python
from agents import ToolInputGuardrail, ToolOutputGuardrail

class PathValidationGuardrail(ToolInputGuardrail):
    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        tool_input: dict
    ) -> GuardrailResult:
        if "file_path" in tool_input:
            path = tool_input["file_path"]
            if not ctx.context.is_path_allowed(path):
                return GuardrailResult(
                    passed=False,
                    message=f"Access denied to path: {path}"
                )
        return GuardrailResult(passed=True)

class SecretRedactionGuardrail(ToolOutputGuardrail):
    async def run(
        self,
        ctx: RunContextWrapper[RepoContext],
        tool_output: Any
    ) -> GuardrailResult:
        if isinstance(tool_output, str):
            redacted = self.secret_detector.redact(tool_output)
            if redacted != tool_output:
                # Log that redaction occurred
                ctx.context.log_security_event("secret_redacted")
        return GuardrailResult(passed=True)
```

## Pipeline Orchestration

### 1. Runner Configuration

```python
from agents import Runner, RunConfig, RunHooks

class CyberAgentsRunner:
    def __init__(self, repo_context: RepoContext):
        self.context = repo_context
        self.session = self.create_session()

    def create_session(self) -> Session:
        if self.context.run_profile == "ephemeral":
            return None  # In-memory only
        else:
            return SQLiteSession(
                session_id=self.context.session_id,
                db_path="cyberagents.db"
            )

    async def run_pipeline(self) -> PipelineResult:
        # Configure run
        run_config = RunConfig(
            max_turns=100,  # Allow complex multi-step analysis
            tracing_enabled=True,
            trace_export_config=self.get_trace_config()
        )

        # Set up hooks
        hooks = RunHooks(
            on_agent_start=self.log_agent_start,
            on_agent_end=self.log_agent_end,
            on_tool_start=self.log_tool_start,
            on_tool_end=self.log_tool_end,
            on_handoff=self.log_handoff
        )

        # Run the pipeline
        result = await Runner.run(
            starting_agent=self.inventory_agent,
            input=self.build_initial_prompt(),
            context=self.context,
            session=self.session,
            run_config=run_config,
            hooks=hooks
        )

        return self.process_result(result)

    def build_initial_prompt(self) -> str:
        return f"""
        Perform comprehensive security analysis of the repository at {self.context.repo_path}.

        Requirements:
        - Build complete inventory of security-relevant assets
        - Identify vulnerabilities with evidence
        - Generate actionable remediation plans

        Start with the inventory agent and hand off through the pipeline as needed.
        """
```

### 2. Async Streaming Support

```python
async def run_streaming_pipeline(self) -> AsyncIterator[PipelineEvent]:
    """Run pipeline with streaming results for real-time feedback"""

    result = Runner.run_streamed(
        starting_agent=self.inventory_agent,
        input=self.build_initial_prompt(),
        context=self.context,
        session=self.session
    )

    async for event in result.stream_events():
        if event.type == "run_item_stream_event":
            if event.item.type == "agent_response":
                yield PipelineEvent(
                    type="agent_message",
                    agent=event.item.agent.name,
                    message=event.item.content
                )
            elif event.item.type == "tool_call":
                yield PipelineEvent(
                    type="tool_execution",
                    tool=event.item.tool_name,
                    parameters=event.item.parameters
                )
            elif event.item.type == "handoff":
                yield PipelineEvent(
                    type="agent_handoff",
                    from_agent=event.item.from_agent.name,
                    to_agent=event.item.to_agent.name
                )

    # Final result
    yield PipelineEvent(
        type="pipeline_complete",
        result=result.final_output
    )
```

## Error Handling and Resilience

### 1. Agent Failure Recovery

```python
class AgentFailureHandler:
    async def handle_agent_failure(
        self,
        agent: Agent,
        error: Exception,
        context: RepoContext
    ) -> RecoveryAction:
        """Determine how to recover from agent failures"""

        if isinstance(error, ModelBehaviorError):
            # LLM produced invalid output
            return RecoveryAction.RETRY_WITH_DIFFERENT_MODEL

        elif isinstance(error, ToolExecutionError):
            # Tool failed (network, permissions, etc.)
            if self.is_recoverable_tool_error(error):
                return RecoveryAction.RETRY_WITH_BACKOFF
            else:
                return RecoveryAction.SKIP_AND_CONTINUE

        elif isinstance(error, GuardrailTripwireTriggered):
            # Security guardrail triggered
            return RecoveryAction.ABORT_PIPELINE

        else:
            # Unknown error
            return RecoveryAction.LOG_AND_RETRY

    async def execute_recovery(
        self,
        action: RecoveryAction,
        agent: Agent,
        context: RepoContext
    ) -> Optional[AgentResult]:
        """Execute the recovery strategy"""

        if action == RecoveryAction.RETRY_WITH_DIFFERENT_MODEL:
            # Switch to more reliable model
            agent.model = self.get_fallback_model(agent.model)
            return await self.retry_agent(agent, context)

        elif action == RecoveryAction.RETRY_WITH_BACKOFF:
            await asyncio.sleep(self.calculate_backoff_delay())
            return await self.retry_agent(agent, context)

        # ... other recovery strategies
```

### 2. Circuit Breaker Pattern

```python
class AgentCircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 300):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.last_failure_time = None
        self.recovery_timeout = recovery_timeout

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()

    def record_success(self):
        self.failure_count = 0

    def is_open(self) -> bool:
        if self.failure_count >= self.failure_threshold:
            if time.time() - self.last_failure_time < self.recovery_timeout:
                return True  # Circuit is open
            else:
                # Recovery timeout passed, try again
                self.failure_count = 0
                return False
        return False
```

## Performance Optimization

### 1. Parallel Tool Execution

```python
from agents import ParallelToolExecutor

class OptimizedVulnerabilityAgent(Agent):
    def __init__(self):
        super().__init__(
            name="vulnerability_agent",
            tools=self.get_tools(),
            tool_use_behavior=self.get_parallel_behavior()
        )

    def get_parallel_behavior(self):
        """Configure parallel scanning where safe"""
        return ParallelToolExecutor(
            max_parallel=3,  # Run up to 3 scans simultaneously
            safe_tools=["osv_scan", "semgrep_scan"],  # These can run in parallel
            sequential_tools=["attack_analysis"]  # This needs full context
        )
```

### 2. Caching and Memoization

```python
from functools import lru_cache
import asyncio

class ToolCache:
    def __init__(self, ttl_seconds: int = 3600):
        self.cache = {}
        self.ttl = ttl_seconds

    async def get_or_compute(self, key: str, compute_func: Callable) -> Any:
        if key in self.cache:
            cached_result, timestamp = self.cache[key]
            if time.time() - timestamp < self.ttl:
                return cached_result

        result = await compute_func()
        self.cache[key] = (result, time.time())
        return result

# Usage in tools
@function_tool
async def cached_osv_query(
    ctx: RunContextWrapper[RepoContext],
    packages: list[str]
) -> OSVResults:
    """Query OSV with caching"""
    cache_key = f"osv_{hash(tuple(sorted(packages)))}"

    return await ctx.context.tool_cache.get_or_compute(
        cache_key,
        lambda: osv_api.batch_query(packages)
    )
```

## Testing and Validation

### 1. Agent Unit Testing

```python
import pytest
from agents import Agent, Runner

class TestInventoryAgent:
    @pytest.fixture
    def agent(self):
        return InventoryAgent()

    @pytest.fixture
    def mock_context(self):
        return RepoContext(
            repo_path="/test/repo",
            session_id="test_session"
        )

    async def test_basic_inventory(self, agent, mock_context):
        # Mock filesystem tools
        with patch('inventory_tools.list_files') as mock_list:
            mock_list.return_value = [
                'package.json',
                'requirements.txt',
                'src/main.py'
            ]

            result = await Runner.run(
                agent=agent,
                input="Build inventory for test repo",
                context=mock_context
            )

            assert result.final_output.success
            assert len(result.final_output.inventory.languages) > 0
```

### 2. Integration Testing

```python
class TestAgentPipeline:
    async def test_full_pipeline_execution(self):
        # Set up test repository
        repo_path = self.create_test_repo_with_vulnerabilities()

        # Create pipeline
        pipeline = CyberAgentsPipeline(
            repo_path=repo_path,
            profile="standard"
        )

        # Run pipeline
        result = await pipeline.run()

        # Validate results
        assert len(result.findings) > 0
        assert result.remediation_plan is not None
        assert all(finding.evidence for finding in result.findings)

    async def test_error_recovery(self):
        # Test pipeline resilience
        pipeline = CyberAgentsPipeline(
            repo_path="/nonexistent/repo"
        )

        # Should handle gracefully
        result = await pipeline.run()
        assert result.errors is not None
        assert len(result.errors) > 0
```

This architecture provides a robust, scalable foundation for the CyberAgents system, leveraging OpenAI Agents SDK patterns for reliable multi-agent coordination, tool integration, and error handling.
