# CyberAgents

<!-- project-family:start -->
> **Project family:** [Agent Infrastructure](https://github.com/alvarovillalbaa#agent-infrastructure) · **Area:** Security automation
<!-- project-family:end -->

Local assessment, 2026-11-16: this directory owns a CyberAgents software
prototype; its name does not establish a photonics research scope. Some paths
currently use mock findings and empty SDK guardrail lists, so report output is
not established scanner evidence. See the
[scope, provenance and recovery disposition](docs/research-workspace-disposition.md)
before interpreting the capability descriptions below as verified behavior.

A deploy-anywhere (local/cloud/on-prem) multi-agent system that ingests a local code repository, builds a complete security inventory, identifies & prioritizes vulnerabilities, and ships actionable remediations (patches + PR-ready diffs), using handoffs and an agent-as-tool "attack" subagent.

Built on the OpenAI **Agents SDK (Python)** primitives: **Agents, Handoffs, Sessions, Guardrails, Tracing**.

## Features

- **Universal Repository Analysis**: Analyze any local repository with support for polyglot codebases
- **Multi-Agent Architecture**: Linear pipeline with handoffs: `inventory_agent` → `vulnerability_agent` → `implementation_agent`
- **Agent-as-Tool Pattern**: Attack agent provides defensive exploitability analysis
- **Security-First Design**: Mandatory sandboxing, secret redaction, comprehensive guardrails
- **Deployment Flexibility**: CLI, Docker, Kubernetes, or cloud deployment
- **Evidence-Based Findings**: Every finding includes file/line references and traceable agent steps
- **Full Observability**: SDK tracing, OpenTelemetry integration, audit trails

## Quick Start

### Installation

```bash
# Install from source
pip install -e .

# Or with development dependencies
pip install -e ".[dev,security]"

# Or with all features
pip install -e ".[dev,security,web]"
```

### Basic Usage

```bash
# Scan a repository
cyberagents scan /path/to/repo

# Scan with specific profile
cyberagents scan /path/to/repo --profile strict

# Generate reports
cyberagents report <run_id> --format sarif

# Generate fixes
cyberagents fix <run_id> --auto-patch
```

### Docker Usage

```bash
# Build and run
docker build -t cyberagents .
docker run --rm -v /repo:/repo cyberagents scan /repo
```

## Architecture

### Agent Pipeline

```
inventory_agent
    → [handoff] vulnerability_agent
        → [agent-as-tool] attack_agent
    → [handoff] implementation_agent
```

### Core Components

- **inventory_agent**: Repository discovery, language detection, dependency analysis, SBOM generation
- **vulnerability_agent**: Security scanning (OSV, SAST, secrets), finding prioritization, exploitability assessment
- **attack_agent**: Defensive exploitability analysis (preconditions, attack paths, detection ideas)
- **implementation_agent**: Remediation planning, patch generation, migration guides

### Security Profiles

- **fast**: Dependency scanning only
- **standard**: Dependencies + SAST + secrets
- **strict**: All scanners + IaC + configuration analysis

## Development

### Quick Setup

**Automated Setup (Recommended):**
```bash
git clone <repo>
cd cyberagents
./setup.sh
```

**Manual Setup:**
```bash
# Clone and setup
git clone <repo>
cd cyberagents
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e ".[dev,security]"

# Install OpenAI Agents SDK
pip install openai-agents

# Configure API keys
cp env.example .env
# Edit .env and add your OPENAI_API_KEY

# Run tests
pytest

# Test the setup with a sample repository
python test_run.py

# Development CLI
python -m cyberagents.apps.cli.main --help
```

### Project Structure

```
cyberagents/
├── apps/                 # Application entry points
│   ├── cli/             # Typer CLI commands
│   ├── api/             # FastAPI REST service
│   └── worker/          # Celery/Dramatiq workers
├── core/                # Core business logic
│   ├── domain/          # Pydantic models and policies
│   ├── orchestration/   # Pipeline runners and handoffs
│   ├── agents/          # Agent implementations
│   └── prompts/         # Agent instructions and templates
├── tools/               # External tool integrations
│   ├── fs/              # File system operations
│   ├── git/             # Git metadata and operations
│   ├── scanners/        # Security scanners (Semgrep, Gitleaks, etc.)
│   ├── sandbox/         # Sandboxed execution
│   └── patching/        # Code modification tools
├── infra/               # Infrastructure and persistence
│   ├── storage/         # File/object storage abstractions
│   ├── db/              # Database models and migrations
│   └── tracing/         # Observability and tracing
└── tests/               # Test suites
```

## Security Considerations

- **Sandboxing**: All repo commands run in isolated Docker containers
- **Path Validation**: Strict allowlisting prevents directory traversal
- **Secret Redaction**: Automatic detection and masking of sensitive data
- **Guardrails**: Input/output validation at every agent interaction
- **Audit Trail**: Full tracing of all agent decisions and tool calls

## Configuration

### OpenAI API Setup

1. **Get your API key** from [OpenAI Platform](https://platform.openai.com/api-keys)
2. **Set environment variable**:
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```
3. **Or create a `.env` file**:
   ```bash
   cp env.example .env
   # Edit .env and add your OPENAI_API_KEY
   ```

### Application Configuration

Create a `cyberagents.yml` configuration file:

```yaml
version: "1.0"
scanning:
  profiles:
    fast:
      scanners: [dependencies]
      timeout: 300
    standard:
      scanners: [dependencies, sast, secrets]
      timeout: 1800
    strict:
      scanners: [dependencies, sast, secrets, iac, config]
      timeout: 3600

sandbox:
  default: docker
  docker:
    image: cyberagents/sandbox:latest
    memory_limit: 2g
    cpu_limit: 1.0

storage:
  mode: persistent
  database_url: postgresql://localhost/cyberagents
  object_store_url: s3://cyberagents-bucket

model:
  provider: openai
  model: gpt-4.1
  temperature: 0.1
```

## API Reference

### CLI Commands

- `cyberagents scan <path>`: Run security analysis
- `cyberagents report <run_id>`: Generate reports
- `cyberagents fix <run_id>`: Generate remediation patches
- `cyberagents ci-gate <path>`: CI/CD integration gate

### REST API (Optional)

```python
POST /api/v1/scans
GET  /api/v1/scans/{id}
GET  /api/v1/scans/{id}/findings
POST /api/v1/scans/{id}/fixes
```

## Testing on Your Repositories

### Quick Test Run

1. **Navigate to any local repository**:
   ```bash
   cd /path/to/your/repo
   ```

2. **Run CyberAgents scan**:
   ```bash
   # Basic scan with default settings
   cyberagents scan /path/to/your/repo

   # Fast scan (good for testing)
   cyberagents scan /path/to/your/repo --profile fast

   # Verbose output with detailed logging
   cyberagents scan /path/to/your/repo --verbose

   # Save results to JSON file
   cyberagents scan /path/to/your/repo --output scan_results.json --format json
   ```

### CI/CD Integration Testing

```bash
# Test CI gate functionality
cyberagents ci-gate /path/to/your/repo --fail-on high,critical

# Generate SARIF for GitHub/GitLab integration
cyberagents scan /path/to/your/repo --output results.sarif --format sarif
```

### Advanced Testing

```bash
# Scan with specific session ID for tracking
cyberagents scan /path/to/your/repo --session my-test-session

# Scan subdirectory only
cyberagents scan /path/to/your/repo --subdir src/

# Use strict security profile
cyberagents scan /path/to/your/repo --profile strict
```

### Example Output

```
CyberAgents Security Scan Results
╭─────────────────────────────────────╮
│ ✓ Completed                         │
├─────────────────────────────────────┼
│ Repository     │ /path/to/repo      │
│ Profile        │ standard           │
│ Duration       │ 45.2s              │
│ Findings       │ 3                  │
│ Critical       │ 0                  │
│ High           │ 1                  │
│ Medium         │ 2                  │
╰─────────────────────────────────────╯

Security Findings
┌────┬──────────────┬──────────┬─────────────────────────────────┬─────────┐
│ ID │ Type         │ Severity │ Title                           │ File    │
├────┼──────────────┼──────────┼─────────────────────────────────┼─────────┤
│ 1  │ dependency   │ high     │ Vulnerable package: lodash     │ package │
│ 2  │ sast         │ medium   │ Potential XSS vulnerability    │ app.js  │
│ 3  │ secret       │ critical │ Hardcoded API key detected     │ config  │
╰────┴──────────────┴──────────┴─────────────────────────────────┴─────────╯
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

### Development Guidelines

- Use `black` for code formatting
- Use `isort` for import sorting
- Use `mypy` for type checking
- Maintain >80% test coverage
- Follow semantic versioning

## License

MIT License - see LICENSE file for details.

## Support

- Issues: [GitHub Issues](https://github.com/your-org/cyberagents/issues)
- Documentation: [docs/](docs/)
- Security: security@example.com

---

**Built with ❤️ by Alvaro Pe**

[References](REFERENCES.md) · [Sources](SOURCES.md) · [Evidence limits](GAPS.md)
