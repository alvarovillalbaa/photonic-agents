"""Evaluation and benchmarking framework for CyberAgents."""

from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime
import json

from .domain.base import BaseModel
from .orchestration import CyberAgentsPipeline


class BenchmarkResult(BaseModel):
    """Result from running a benchmark."""

    benchmark_name: str
    repo_path: str
    execution_time: float
    findings_count: int
    critical_findings: int
    false_positives: int = 0
    false_negatives: int = 0
    precision: Optional[float] = None
    recall: Optional[float] = None
    success: bool
    errors: List[str] = []
    metadata: Dict[str, Any] = {}


class EvaluationReport(BaseModel):
    """Comprehensive evaluation report."""

    timestamp: datetime = datetime.utcnow()
    benchmarks: List[BenchmarkResult]
    summary: Dict[str, Any]

    def calculate_summary(self) -> Dict[str, Any]:
        """Calculate summary statistics."""
        if not self.benchmarks:
            return {}

        total_benchmarks = len(self.benchmarks)
        successful = len([b for b in self.benchmarks if b.success])
        avg_execution_time = sum(b.execution_time for b in self.benchmarks) / total_benchmarks
        total_findings = sum(b.findings_count for b in self.benchmarks)
        total_critical = sum(b.critical_findings for b in self.benchmarks)

        return {
            "total_benchmarks": total_benchmarks,
            "successful_benchmarks": successful,
            "success_rate": successful / total_benchmarks,
            "average_execution_time": avg_execution_time,
            "total_findings": total_findings,
            "total_critical_findings": total_critical,
            "benchmarks_with_findings": len([b for b in self.benchmarks if b.findings_count > 0])
        }


class BenchmarkRunner:
    """Runner for security benchmarks."""

    def __init__(self, benchmark_dir: str = "benchmarks"):
        """Initialize benchmark runner.

        Args:
            benchmark_dir: Directory containing benchmark repositories
        """
        self.benchmark_dir = Path(benchmark_dir)
        self.benchmark_dir.mkdir(exist_ok=True)

    async def run_benchmark(
        self,
        repo_path: str,
        profile: str = "standard",
        expected_findings: Optional[Dict[str, int]] = None
    ) -> BenchmarkResult:
        """Run a single benchmark.

        Args:
            repo_path: Path to benchmark repository
            profile: Scanning profile to use
            expected_findings: Expected findings for accuracy calculation

        Returns:
            Benchmark result
        """
        start_time = datetime.utcnow()

        try:
            # Create pipeline
            pipeline = CyberAgentsPipeline(
                repo_path=repo_path,
                profile=profile,
                session_id=f"benchmark_{int(start_time.timestamp())}"
            )

            # Run pipeline
            result = await pipeline.run()

            execution_time = (datetime.utcnow() - start_time).total_seconds()

            # Calculate metrics
            findings_count = len(result.context.findings)
            critical_findings = len([f for f in result.context.findings if f.is_critical()])

            benchmark_result = BenchmarkResult(
                benchmark_name=Path(repo_path).name,
                repo_path=repo_path,
                execution_time=execution_time,
                findings_count=findings_count,
                critical_findings=critical_findings,
                success=result.success,
                errors=result.errors,
                metadata={
                    "profile": profile,
                    "agent_results": {
                        name: {
                            "success": agent_result.success,
                            "duration": agent_result.duration_seconds,
                            "tools_used": agent_result.tools_used
                        }
                        for name, agent_result in result.agent_results.items()
                    }
                }
            )

            # Calculate accuracy if expected findings provided
            if expected_findings:
                benchmark_result = self._calculate_accuracy(benchmark_result, expected_findings)

            return benchmark_result

        except Exception as e:
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            return BenchmarkResult(
                benchmark_name=Path(repo_path).name,
                repo_path=repo_path,
                execution_time=execution_time,
                findings_count=0,
                critical_findings=0,
                success=False,
                errors=[str(e)]
            )

    def _calculate_accuracy(
        self,
        result: BenchmarkResult,
        expected: Dict[str, int]
    ) -> BenchmarkResult:
        """Calculate precision and recall for benchmark.

        Args:
            result: Benchmark result
            expected: Expected findings by type

        Returns:
            Updated benchmark result with accuracy metrics
        """
        # This is a simplified accuracy calculation
        # In practice, this would compare actual vs expected findings

        # For now, just set basic metrics
        result.precision = 0.8  # Mock precision
        result.recall = 0.7     # Mock recall

        return result

    async def run_evaluation_suite(
        self,
        benchmark_repos: List[str],
        profiles: List[str] = None
    ) -> EvaluationReport:
        """Run complete evaluation suite.

        Args:
            benchmark_repos: List of repository paths to benchmark
            profiles: Scanning profiles to test

        Returns:
            Complete evaluation report
        """
        if profiles is None:
            profiles = ["fast", "standard", "strict"]

        results = []

        for repo_path in benchmark_repos:
            for profile in profiles:
                result = await self.run_benchmark(repo_path, profile)
                results.append(result)

        report = EvaluationReport(benchmarks=results, summary={})
        report.summary = report.calculate_summary()

        return report

    def save_report(self, report: EvaluationReport, output_path: str) -> None:
        """Save evaluation report to file.

        Args:
            report: Evaluation report to save
            output_path: Path to save report
        """
        with open(output_path, 'w') as f:
            json.dump(report.model_dump(), f, indent=2, default=str)

    def load_report(self, input_path: str) -> EvaluationReport:
        """Load evaluation report from file.

        Args:
            input_path: Path to load report from

        Returns:
            Loaded evaluation report
        """
        with open(input_path, 'r') as f:
            data = json.load(f)

        return EvaluationReport(**data)