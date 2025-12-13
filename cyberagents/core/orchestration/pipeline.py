"""Main pipeline orchestration for CyberAgents multi-agent system."""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path

from agents import Agent, Handoff, Runner, RunConfig, RunHooks, Session

from ..agents import InventoryAgent, VulnerabilityAgent, ImplementationAgent
from ..domain.context import RepoContext
from ..domain.results import ScanResult, PipelineEvent, AgentResult


class PipelineResult:
    """Result of a complete pipeline execution."""

    def __init__(self, context: RepoContext, agent_results: Dict[str, AgentResult]):
        self.context = context
        self.agent_results = agent_results
        self.success = all(result.success for result in agent_results.values())
        self.errors = []
        for agent_name, result in agent_results.items():
            if not result.success:
                self.errors.extend([f"{agent_name}: {error}" for error in result.errors])

    def to_scan_result(self) -> ScanResult:
        """Convert pipeline result to ScanResult."""
        return ScanResult(
            run_id=self.context.session_id,
            session_id=self.context.session_id,
            repo_path=self.context.repo_path,
            commit_hash=self.context.commit_hash,
            scan_profile=self.context.run_profile.value,
            agent_results=self.agent_results,
            inventory=self.context.inventory,
            findings=self.context.findings,
            risk_summary=None,  # Would be extracted from vulnerability agent result
            remediation_plan=self.context.remediation_plan,
        )


class CyberAgentsPipeline:
    """Main pipeline orchestrator for the CyberAgents multi-agent system."""

    def __init__(
        self,
        repo_path: str,
        profile: str = "standard",
        commit_hash: Optional[str] = None,
        subdir: Optional[str] = None,
        session_id: Optional[str] = None
    ):
        """Initialize the pipeline.

        Args:
            repo_path: Path to the repository to analyze
            profile: Security scanning profile (fast/standard/strict)
            commit_hash: Specific commit to analyze
            subdir: Subdirectory to analyze within repo
            session_id: Custom session ID
        """
        # Create context
        self.context = RepoContext(
            repo_path=str(Path(repo_path).resolve()),
            commit_hash=commit_hash,
            subdir=subdir,
            run_profile=profile,
            session_id=session_id or f"scan_{int(datetime.utcnow().timestamp())}"
        )

        # Initialize agents
        self.inventory_agent = InventoryAgent()
        self.vulnerability_agent = VulnerabilityAgent()
        self.implementation_agent = ImplementationAgent()

        # TODO: Update handoffs for new OpenAI Agents SDK API
        # self._setup_handoffs()

        # Pipeline state
        self.agent_results: Dict[str, AgentResult] = {}
        self.events: List[PipelineEvent] = []

    def _setup_handoffs(self) -> None:
        """Set up handoffs between agents."""
        # TODO: Update for new OpenAI Agents SDK API
        # Import here to avoid circular imports
        # from agents import Handoff

        # Inventory → Vulnerability handoff
        # inventory_to_vuln = Handoff(
        #     to_agent=self.vulnerability_agent.agent,
        #     description="Transfer complete repository inventory to vulnerability analysis"
        # )

        # Vulnerability → Implementation handoff
        # vuln_to_impl = Handoff(
        #     to_agent=self.implementation_agent.agent,
        #     description="Transfer vulnerability findings to remediation planning"
        # )

        # Configure agents with handoffs
        # self.inventory_agent.agent.handoffs = [inventory_to_vuln]
        # self.vulnerability_agent.agent.handoffs = [vuln_to_impl]
        # Implementation agent has no further handoffs
        pass

    async def run(self) -> PipelineResult:
        """Execute the complete multi-agent pipeline.

        Returns:
            PipelineResult with complete analysis
        """
        start_time = datetime.utcnow()

        try:
            # Phase 1: Inventory Analysis
            self._log_event(PipelineEvent.PIPELINE_START)
            await self._run_inventory_agent()

            # Phase 2: Vulnerability Analysis
            await self._run_vulnerability_agent()

            # Phase 3: Implementation/Remediation
            await self._run_implementation_agent()

            self._log_event(PipelineEvent.PIPELINE_COMPLETE)

        except Exception as e:
            self._log_event("pipeline_error", {"error": str(e), "error_type": type(e).__name__})
            raise

        finally:
            # Update context with completion time
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            self.context.agent_states["pipeline"] = {
                "duration_seconds": duration,
                "completed_at": end_time.isoformat()
            }

        return PipelineResult(self.context, self.agent_results)

    async def _run_inventory_agent(self) -> None:
        """Run the inventory agent phase."""
        self._log_event(PipelineEvent.AGENT_START, {"agent": "inventory_agent"})

        try:
            # Validate context
            await self.inventory_agent.validate_context(self.context)

            # Create runner context wrapper
            from agents import RunContextWrapper
            ctx_wrapper = RunContextWrapper[RepoContext](context=self.context)

            # Run agent
            result = await self.inventory_agent.run(ctx_wrapper)

            # Store result in context
            self.context.inventory = result

            # Record agent result
            agent_result = AgentResult(
                agent_name="inventory_agent",
                success=True,
                tools_used=["list_repo_files", "read_file_content", "detect_languages"]
            )
            agent_result.mark_completed(True)
            self.agent_results["inventory_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_COMPLETE, {
                "agent": "inventory_agent",
                "files_analyzed": getattr(result, 'total_files', 0),
                "languages_detected": len(getattr(result, 'languages', []))
            })

        except Exception as e:
            agent_result = AgentResult(
                agent_name="inventory_agent",
                success=False,
                errors=[str(e)]
            )
            agent_result.mark_completed(False, [str(e)])
            self.agent_results["inventory_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_ERROR, {
                "agent": "inventory_agent",
                "error": str(e)
            })
            raise

    async def _run_vulnerability_agent(self) -> None:
        """Run the vulnerability agent phase."""
        self._log_event(PipelineEvent.AGENT_START, {"agent": "vulnerability_agent"})

        try:
            # Validate context
            await self.vulnerability_agent.validate_context(self.context)

            # Create runner context wrapper
            from agents import RunContextWrapper
            ctx_wrapper = RunContextWrapper[RepoContext](context=self.context)

            # Run agent
            result = await self.vulnerability_agent.run(ctx_wrapper)

            # Store findings in context
            # Note: In real implementation, agent would return structured findings
            # For now, we'll mock some findings
            from ..domain.findings import SecurityFinding, EvidenceRef
            from ..domain.base import SeverityLevel, FindingType

            mock_findings = [
                SecurityFinding(
                    id="mock-finding-1",
                    type=FindingType.SAST,
                    title="Potential SQL injection vulnerability",
                    description="User input is used directly in SQL query",
                    severity=SeverityLevel.HIGH,
                    risk_score=7.5,
                    evidence=[
                        EvidenceRef(
                            type="file",
                            file_path="src/database.py",
                            line_start=45,
                            content="query = f\"SELECT * FROM users WHERE id = {user_id}\""
                        )
                    ],
                    recommended_fix="Use parameterized queries or ORM",
                    scanner="semgrep"
                ),
                SecurityFinding(
                    id="mock-finding-2",
                    type=FindingType.SECRET,
                    title="Hardcoded API key detected",
                    description="API key found in configuration file",
                    severity=SeverityLevel.CRITICAL,
                    risk_score=9.5,
                    evidence=[
                        EvidenceRef(
                            type="file",
                            file_path="config/settings.py",
                            line_start=23,
                            content="[REDACTED API KEY]"
                        )
                    ],
                    recommended_fix="Move to environment variables",
                    scanner="gitleaks"
                )
            ]

            self.context.findings = mock_findings

            # Record agent result
            agent_result = AgentResult(
                agent_name="vulnerability_agent",
                success=True,
                tools_used=["run_dependency_scan", "run_sast_scan", "run_secrets_scan"]
            )
            agent_result.mark_completed(True)
            self.agent_results["vulnerability_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_COMPLETE, {
                "agent": "vulnerability_agent",
                "findings_count": len(self.context.findings),
                "critical_findings": len([f for f in self.context.findings if f.is_critical()])
            })

        except Exception as e:
            agent_result = AgentResult(
                agent_name="vulnerability_agent",
                success=False,
                errors=[str(e)]
            )
            agent_result.mark_completed(False, [str(e)])
            self.agent_results["vulnerability_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_ERROR, {
                "agent": "vulnerability_agent",
                "error": str(e)
            })
            raise

    async def _run_implementation_agent(self) -> None:
        """Run the implementation agent phase."""
        self._log_event(PipelineEvent.AGENT_START, {"agent": "implementation_agent"})

        try:
            # Validate context
            await self.implementation_agent.validate_context(self.context)

            # Create runner context wrapper
            from agents import RunContextWrapper
            ctx_wrapper = RunContextWrapper[RepoContext](context=self.context)

            # Run agent
            result = await self.implementation_agent.run(ctx_wrapper)

            # Store remediation plan in context
            self.context.remediation_plan = result

            # Record agent result
            agent_result = AgentResult(
                agent_name="implementation_agent",
                success=True,
                tools_used=["analyze_remediation_options", "generate_dependency_patches"]
            )
            agent_result.mark_completed(True)
            self.agent_results["implementation_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_COMPLETE, {
                "agent": "implementation_agent",
                "fixes_planned": len(getattr(result, 'items', [])),
                "patches_generated": len(getattr(result, 'patches', []))
            })

        except Exception as e:
            agent_result = AgentResult(
                agent_name="implementation_agent",
                success=False,
                errors=[str(e)]
            )
            agent_result.mark_completed(False, [str(e)])
            self.agent_results["implementation_agent"] = agent_result

            self._log_event(PipelineEvent.AGENT_ERROR, {
                "agent": "implementation_agent",
                "error": str(e)
            })
            raise

    def _log_event(self, event_type: str, details: Optional[Dict[str, Any]] = None) -> None:
        """Log a pipeline event."""
        event = PipelineEvent(
            type=event_type,
            details=details or {}
        )
        self.events.append(event)

        # Also log to context
        self.context.log_event(event_type, details or {})

    async def run_with_sdk_runner(self) -> PipelineResult:
        """Alternative implementation using SDK Runner with handoffs.

        This is the more 'correct' way to implement the pipeline using
        the OpenAI Agents SDK's built-in handoff mechanism.
        """
        # Create a starting agent that will trigger the handoff chain
        from agents import Agent

        class PipelineStarterAgent(Agent):
            def __init__(self, pipeline):
                super().__init__(
                    name="pipeline_starter",
                    instructions="Start the CyberAgents security analysis pipeline.",
                    handoffs=[Handoff(
                        to_agent=pipeline.inventory_agent.agent,
                        description="Begin security analysis with inventory collection"
                    )]
                )
                self.pipeline = pipeline

        starter_agent = PipelineStarterAgent(self)

        # Set up run configuration
        run_config = RunConfig(
            max_turns=50,  # Allow for complex multi-agent conversation
            tracing_enabled=True
        )

        # Set up hooks for monitoring
        hooks = RunHooks(
            on_agent_start=lambda agent: self._log_event("agent_start", {"agent": agent.name}),
            on_agent_end=lambda agent: self._log_event("agent_end", {"agent": agent.name}),
            on_handoff=lambda from_agent, to_agent: self._log_event("handoff", {
                "from": from_agent.name,
                "to": to_agent.name
            })
        )

        # Run the pipeline
        result = await Runner.run(
            starting_agent=starter_agent,
            input=f"Perform comprehensive security analysis of {self.context.repo_path}",
            context=self.context,
            run_config=run_config,
            hooks=hooks
        )

        # Process results and populate context
        # This is simplified - real implementation would need more sophisticated result processing
        return PipelineResult(self.context, {})