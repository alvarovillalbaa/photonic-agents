#!/usr/bin/env python3
"""
Quick test script to verify CyberAgents setup and run a basic scan.
This script creates a temporary test repository and scans it.
Outputs are written to both console and results/ folder.
"""

import os
import sys
import tempfile
import shutil
import json
from datetime import datetime
from pathlib import Path


def create_test_repo(repo_path: Path):
    """Create a simple test repository with some security issues."""
    repo_path.mkdir(exist_ok=True)

    # Create a Python file with potential issues
    (repo_path / "main.py").write_text("""
import os
import sqlite3

# Potential SQL injection (for testing)
def get_user(user_id):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    # This is vulnerable to SQL injection
    query = f"SELECT * FROM users WHERE id = {user_id}"
    cursor.execute(query)
    return cursor.fetchall()

# Hardcoded secret (for testing)
API_KEY = "sk-1234567890abcdef"

if __name__ == "__main__":
    print("Hello, World!")
""")

    # Create requirements.txt
    (repo_path / "requirements.txt").write_text("""
requests==2.28.0
flask==2.0.0
""")

    # Create README
    (repo_path / "README.md").write_text("""
# Test Repository

This is a test repository with intentional security issues for testing CyberAgents.
""")

    # Initialize git repo
    os.system(f"cd {repo_path} && git init --quiet")
    os.system(f"cd {repo_path} && git add .")
    os.system(f"cd {repo_path} && git -c user.name='Test' -c user.email='test@example.com' commit -m 'Initial commit' --quiet")


def setup_test_logging():
    """Set up logging specifically for test runs."""
    # Import centralized logging
    try:
        from cyberagents.core.logging_config import setup_logging
        logger, run_folder = setup_logging(
            log_level="INFO",
            log_filename="test_run.log",
            create_run_folder=True
        )
        return logger, run_folder
    except ImportError:
        # Fallback if centralized logging not available
        import logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger("test_run"), None


def log_and_print(message: str, level: str = "info"):
    """Log message to both console and file."""
    print(message)  # Console output

    # File logging using centralized logger
    from cyberagents.core.logging_config import logger
    if level == "error":
        logger.error(message)
    elif level == "warning":
        logger.warning(message)
    else:
        logger.info(message)


def main():
    """Main test function."""
    # Set up logging first
    logger, run_folder = setup_test_logging()

    log_and_print("🧪 CyberAgents Test Run")
    log_and_print("=" * 25)
    if run_folder:
        log_and_print(f"📁 Results folder: {run_folder}")

    # Check if we're in the right directory
    if not Path("pyproject.toml").exists():
        log_and_print("❌ Error: Please run this script from the cyberagents project root", "error")
        sys.exit(1)

    # Check OpenAI API key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        log_and_print("❌ Error: OPENAI_API_KEY environment variable not set", "error")
        log_and_print("   Please set your OpenAI API key:")
        log_and_print("   export OPENAI_API_KEY='your-key-here'")
        sys.exit(1)

    log_and_print(f"✅ OpenAI API key found (ends with: ...{api_key[-4:]})")

    # Check if cyberagents is installed
    try:
        import cyberagents
        log_and_print("✅ CyberAgents package imported successfully")
    except ImportError as e:
        log_and_print(f"❌ Error importing CyberAgents: {e}", "error")
        log_and_print("   Try running: pip install -e .")
        sys.exit(1)

    # Create temporary test repository
    with tempfile.TemporaryDirectory() as temp_dir:
        test_repo = Path(temp_dir) / "test_repo"
        log_and_print(f"📁 Creating test repository at {test_repo}")

        create_test_repo(test_repo)

        # Run CyberAgents scan
        log_and_print("🔍 Running CyberAgents scan...")
        log_and_print(f"   Command: cyberagents scan {test_repo} --profile fast")

        # Import and run directly (bypassing CLI for testing)
        try:
            from cyberagents.core.orchestration import CyberAgentsPipeline

            pipeline = CyberAgentsPipeline(
                repo_path=str(test_repo),
                profile="fast",
                session_id="test-run"
            )

            import asyncio
            result = asyncio.run(pipeline.run())

            log_and_print("✅ Scan completed successfully!")
            log_and_print(f"   Repository: {result.context.repo_path}")
            log_and_print(".2f")
            log_and_print(f"   Success: {result.success}")
            log_and_print(f"   Findings: {len(result.context.findings)}")

            # Save detailed results to JSON file
            if run_folder:
                results_file = run_folder / "scan_results.json"
            else:
                results_file = Path("results") / f"scan_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            scan_results = {
                "timestamp": datetime.now().isoformat(),
                "run_id": result.context.session_id,
                "repo_path": str(result.context.repo_path),
                "profile": "fast",
                "success": result.success,
                "duration_seconds": getattr(result.context.agent_states.get("pipeline", {}), "get", lambda x: None)("duration_seconds"),
                "findings_count": len(result.context.findings),
                "findings": [
                    {
                        "id": finding.id,
                        "type": finding.type.value,
                        "severity": finding.severity.value,
                        "title": finding.title,
                        "description": finding.description,
                        "file_path": finding.evidence[0].file_path if finding.evidence else None,
                        "recommended_fix": finding.recommended_fix
                    } for finding in result.context.findings
                ],
                "errors": result.errors,
                "inventory": {
                    "total_files": getattr(result.context.inventory, 'total_files', 0),
                    "languages": [lang.name for lang in getattr(result.context.inventory, 'languages', [])]
                } if result.context.inventory else None
            }

            with open(results_file, 'w') as f:
                json.dump(scan_results, f, indent=2)

            log_and_print(f"💾 Detailed results saved to: {results_file}")

            if result.context.findings:
                log_and_print("\n🔎 Findings:")
                for finding in result.context.findings[:3]:  # Show first 3
                    log_and_print(f"   • {finding.severity.value.upper()}: {finding.title}")

            if result.errors:
                log_and_print("\n⚠️  Errors:")
                for error in result.errors[:3]:
                    log_and_print(f"   • {error}")

            return True

        except Exception as e:
            log_and_print(f"❌ Scan failed: {e}", "error")
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    success = main()
    if success:
        log_and_print("\n🎉 Test run completed successfully!")
        log_and_print("\nYou can now scan your own repositories:")
        log_and_print("  cyberagents scan /path/to/your/repo")
        log_and_print("\n📂 Check the 'results/' folder for detailed logs and JSON outputs")
    else:
        log_and_print("\n❌ Test run failed. Please check the setup.", "error")
        log_and_print("📂 Check the 'results/' folder for detailed error logs")
        sys.exit(1)