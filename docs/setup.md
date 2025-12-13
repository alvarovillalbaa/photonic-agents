- Spec
    
    ```python
    ## Project spec — Cybersecurity Multi-Agent Suite (OpenAI Agents Python SDK)
    
    ### 0) One-liner
    
    A deploy-anywhere (local / cloud / on-prem) multi-agent system that ingests a local code repository, builds a complete security inventory, identifies & prioritizes vulnerabilities, and ships actionable remediations (patches + PR-ready diffs), using **handoffs** and an **agent-as-tool** “attack” subagent.
    
    Built on the OpenAI **Agents SDK (Python)** primitives: **Agents, Handoffs, Guardrails, Sessions, Tracing**. ([OpenAI GitHub][1])
    
    ---
    
    ## 1) Goals and non-goals
    
    ### Goals
    
    1. **Analyze any repo on the local machine**
    
       * Language/framework detection, dependency resolution, SBOM generation, secrets/IaC/config discovery, CI/CD inventory.
    2. **Run anywhere**
    
       * Laptop CLI, self-hosted on-prem, or cloud SaaS.
       * Stateless execution option + stateful “project history” option.
    3. **Multi-agent workflow with strict routing**
    
       * `inventory_agent` → *(handoff)* `vulnerability_agent` → *(handoff)* `implementation_agent`
       * Inside `vulnerability_agent`: `attack_agent` is invoked **as a tool** (not a handoff), for exploitability/attack-path assessment. ([OpenAI Cookbook][2])
    4. **Auditability**
    
       * Every finding has evidence (file/line/rule), severity rationale, and traceable agent/tool steps using SDK tracing. ([OpenAI GitHub][1])
    
    ### Non-goals (important for safety + scope control)
    
    * No malware/exploit generation, no weaponized PoCs. The “attack” analysis is **defensive**: attack paths, preconditions, blast radius, detection ideas, validation steps—**without** providing actionable exploitation instructions.
    
    ---
    
    ## 2) Target users & use cases
    
    ### Primary users
    
    * Security engineers, AppSec, platform engineers, engineering leads.
    
    ### Core use cases
    
    1. **Security baseline** for a repo before shipping.
    2. **CI gate**: fail builds on new critical findings.
    3. **Quarterly posture review**: trends, recurring root causes.
    4. **M&A / vendor due diligence**: fast repo risk score.
    
    ---
    
    ## 3) System architecture
    
    ### Macro workflow (your requested graph)
    
    ```
    inventory_agent
      --> [handoff] vulnerability_agent
            -> [agent-as-tool] attack_agent
      --> [handoff] implementation_agent
    ```
    
    * **Handoffs** are first-class in the Agents SDK and are represented to the model as tool calls (e.g., `transfer_to_vulnerability_agent`). ([OpenAI GitHub][3])
    * “Agent-as-tool” is a supported pattern (central agent invokes specialists like tools, keeping control). ([OpenAI Cookbook][2])
    
    ### Runtime components
    
    1. **Orchestrator (Python)**
    
       * Owns sessions, routing, persistence, and execution policy.
       * Runs the SDK `Runner` loop, handles tool invocations, and stores traces. ([OpenAI GitHub][1])
    2. **Tooling layer (local + remote)**
    
       * Filesystem read, repo tree scan, dependency parsing, optional shell commands, OSV queries, static scanners, diff/patch generation.
    3. **Sandboxed execution**
    
       * Mandatory when running any repo commands/tests.
       * Options: Docker container sandbox, Firejail, gVisor, or Kubernetes job with seccomp/apparmor.
    4. **Artifact store**
    
       * Minimal mode: JSON outputs only.
       * Full mode: DB + object storage for reports, SBOMs, traces, patches.
    5. **Interfaces**
    
       * CLI (primary), optional REST API, optional UI.
    
    ---
    
    ## 4) Agent specs
    
    ### Shared conventions (all agents)
    
    * **Input contract**: always receives `RepoContext` (path, commit hash, selected subdir, run profile).
    * **Output contract**: returns typed JSON (Pydantic) artifacts.
    * **Guardrails**:
    
      * Validate paths are inside allowed root.
      * Redact secrets in outputs/logs.
      * Block disallowed actions (network exfiltration, running untrusted binaries unless sandboxed).
      * Validate final output schema. ([OpenAI GitHub][1])
    
    ---
    
    ### 4.1 `inventory_agent` (scope discovery + evidence packing)
    
    **Mission**: Build a complete map of “what exists” in the repo and what should be scanned.
    
    **Responsibilities**
    
    * Repo metadata: VCS, commit, default branch, monorepo structure.
    * Language & framework detection (polyglot support).
    * Dependency extraction:
    
      * Parse lockfiles/manifests across ecosystems.
    * Build & deployment inventory:
    
      * Dockerfiles, Helm, Terraform, GitHub Actions, GitLab CI, Azure DevOps, etc.
    * Security-relevant assets:
    
      * Auth flows, crypto usage, secrets hotspots, exposed ports, external integrations.
    * Generate:
    
      * **SBOM** (CycloneDX or SPDX),
      * File index + heuristics for “hot paths”.
    
    **Outputs**
    
    * `RepoInventory`
    
      * `project_map[]` (modules/services)
      * `dependencies[]` (name, version, ecosystem, direct/transitive, source file)
      * `sbom_ref` (path or blob id)
      * `scan_plan` (what scanners to run + why)
    
    ---
    
    ### 4.2 `vulnerability_agent` (finding + prioritization + validation)
    
    **Mission**: Identify vulnerabilities, misconfigurations, and exposures with evidence; prioritize by exploitability and impact; request “attack analysis” where ambiguity exists.
    
    **Finding sources**
    
    1. **Dependency vulns**
    
       * Query OSV by package+version or commit ranges (supports batched queries). ([Google GitHub][4])
    2. **Static analysis**
    
       * Language-specific SAST (e.g., Semgrep rulesets, Bandit for Python, ESLint security plugins, gosec, etc.).
    3. **Secrets scanning**
    
       * TruffleHog/Gitleaks (local).
    4. **IaC / container**
    
       * Trivy (IaC + container), Checkov, kube-score, etc.
    5. **Config review**
    
       * Auth/session settings, CORS, TLS, logging of secrets, SSRF patterns, deserialization, etc.
    
    **`attack_agent` as tool**
    
    * When a finding is uncertain or high-stakes, call `attack_agent` to produce:
    
      * Preconditions
      * Likely attack paths
      * Practicality score
      * Detection & monitoring ideas
      * Safe validation steps (non-weaponized)
    * This uses the “agent-as-tool” pattern: vulnerability agent remains the “conversation owner” and synthesizes results. ([OpenAI Cookbook][2])
    
    **Outputs**
    
    * `Finding[]` with:
    
      * `id`, `type` (dep/sast/iac/secret/config)
      * `severity` (CVSS if available, otherwise rubric)
      * `exploitability` (low/med/high) + rationale
      * `evidence` (file, line range, dependency path, OSV ids)
      * `recommended_fix_summary`
    * `RiskSummary`
    
      * top 10 risks
      * systemic root causes
      * “quick wins” vs “architecture changes”
    
    ---
    
    ### 4.3 `implementation_agent` (remediation + patches)
    
    **Mission**: Turn prioritized findings into a concrete remediation plan and optionally produce patch diffs.
    
    **Responsibilities**
    
    * Choose fix strategy:
    
      * Upgrade dependency (minimal breakage)
      * Refactor insecure pattern
      * Add validation/sanitization
      * Tighten config/IaC policies
    * Produce:
    
      * Patch diffs (git apply compatible)
      * Migration notes
      * Test plan
      * Rollback plan
    * Optional: run tests in sandbox and report pass/fail.
    
    **Outputs**
    
    * `RemediationPlan`
    
      * `items[]`: finding_id → fix steps → files changed → risk of change
      * `diffs[]`: unified diffs or file patches
      * `verification[]`: commands/checks to confirm fixed (sandboxed)
    
    ---
    
    ## 5) Tools & capabilities
    
    ### 5.1 Local filesystem tools (mandatory)
    
    * `list_repo_files(root, globs, max_bytes)`
    * `read_file(path, start_line, end_line)`
    * `search(pattern, file_globs)`
    * `get_git_metadata(path)` (commit hash, branch, dirty state)
    
    **Hard rules**
    
    * All paths must be under an allowlisted repo root.
    * Size limits + denylist for `.env`, key files unless explicitly needed—and if read, redact on output.
    
    ### 5.2 Scanner tools (pluggable)
    
    * Dependency:
    
      * `osv_query_batch(packages[])` via OSV API ([Google GitHub][4])
    * SAST:
    
      * `run_semgrep(config=..., targets=...)`
    * Secrets:
    
      * `run_gitleaks(...)`
    * IaC/container:
    
      * `run_trivy(mode=iac|fs|image, ...)`
    
    ### 5.3 “Safe exec” tool (optional but powerful)
    
    * `run_in_sandbox(cmd, timeout, cpu/mem limits, no-net by default)`
    
      * Used for: tests, linters, build steps, reproducing stack traces safely.
    
    ---
    
    ## 6) Data model (JSON-first, Pydantic-backed)
    
    ### Core objects
    
    * `RepoContext`
    * `RepoInventory`
    * `Dependency`
    * `Finding`
    * `EvidenceRef`
    * `RemediationPlan`
    * `Patch`
    * `RunTraceRef` (SDK tracing pointer)
    
    Why: Agents SDK function tools support automatic schema extraction/validation (Pydantic-powered) and full tracing. ([OpenAI GitHub][1])
    
    ---
    
    ## 7) Storage, privacy, and audit
    
    ### Modes
    
    1. **Ephemeral mode**
    
       * Output report JSON + optional HTML
       * No DB, no long-term retention
    2. **Persistent mode**
    
       * PostgreSQL: runs, findings, remediation status
       * Object storage: SBOMs, diffs, artifacts
       * Trace store: OpenAI Agents SDK traces (plus OTel export)
    
    ### Privacy defaults
    
    * No uploading repo contents externally unless explicitly enabled.
    * If using cloud LLM APIs: send only the minimum slices of code needed (evidence windows + hashes), not whole repos (configurable).
    
    ---
    
    ## 8) Deployment spec
    
    ### Local (developer laptop)
    
    * Python package: `cyberagents`
    * CLI entrypoint: `cyberagents scan /path/to/repo --profile strict --output out/`
    
    ### On-prem (recommended)
    
    * Docker compose or Kubernetes:
    
      * `orchestrator` service
      * `worker` pool (sandboxed jobs)
      * `postgres` + `minio` (optional)
    * Enterprise controls:
    
      * Air-gapped mode (no outbound network), OSV mirrored if required.
    
    ### Cloud
    
    * Same container images
    * Queue-based scaling (Redis/RQ or Celery; or Kubernetes Jobs)
    * Multi-tenancy (workspace/project isolation)
    
    ### Model provider flexibility
    
    * Agents SDK is **provider-agnostic** (OpenAI APIs + many other model providers), so you can support on-prem inference where needed. ([GitHub][5])
    
    ---
    
    ## 9) Observability & evaluation
    
    ### Observability
    
    * Built-in SDK tracing for every run, tool call, and handoff. ([OpenAI GitHub][1])
    * Export:
    
      * OpenTelemetry traces + metrics (latency per tool, findings per scanner, fix success rate)
    * Audit log:
    
      * Who scanned what, when, with which policy profile.
    
    ### Evaluation (you want this early)
    
    * Curate a benchmark set of repos:
    
      * intentionally vulnerable apps (OWASP Juice Shop-like), plus your real repos
    * Metrics:
    
      * Precision/recall on known findings
      * Time-to-first-critical
      * Fix acceptance rate (% patches merged)
      * Regression rate (reopened findings within 30 days)
    
    ---
    
    ## 10) CLI/API contracts
    
    ### CLI (v1)
    
    * `cyberagents scan <path> [--subdir] [--profile fast|standard|strict]`
    * `cyberagents report <run_id> --format json|html|sarif`
    * `cyberagents fix <run_id> --auto-patch` (creates diffs, never pushes by default)
    * `cyberagents ci-gate <path> --fail-on critical,high`
    
    ### API (v1, optional)
    
    * `POST /runs` → start scan
    * `GET /runs/{id}` → status + summary
    * `GET /runs/{id}/findings`
    * `POST /runs/{id}/patches` → generate remediation diffs
    
    ---
    
    ## 11) Security policy profiles (shipped defaults)
    
    1. **fast**
    
       * Inventory + dependency OSV scan only
    2. **standard**
    
       * * SAST + secrets scan
    3. **strict**
    
       * * IaC/container + sandboxed tests + deeper config review
    4. **paranoid/on-prem**
    
       * No network, local mirrored feeds only
    
    ---
    
    ## 12) Implementation plan (concrete milestones)
    
    ### Milestone A — “Inventory → Findings” (1–2 weeks)
    
    * Build repo ingestion tools + `inventory_agent`
    * Implement OSV batch query + dependency graph scan
    * Output JSON report + traces
    
    ### Milestone B — “Real AppSec value” (2–4 weeks)
    
    * Add Semgrep + secrets scanning + IaC scanning plugins
    * Add `attack_agent` (safe exploitability rubric + validation guidance)
    * Add SARIF output for GitHub/GitLab integration
    
    ### Milestone C — “Fix engine” (2–4 weeks)
    
    * `implementation_agent` patches for top categories:
    
      * dependency bump PRs
      * config hardening templates
      * common injection patterns
    * Sandboxed test execution + rollback plan generation
    
    ### Milestone D — “Productionization” (ongoing)
    
    * DB persistence, multi-tenancy, policy profiles, RBAC
    * OTel + dashboards + evaluation harness
    
    ---
    
    ## 13) Key design risks (so you don’t build a toy)
    
    1. **Hallucinated findings** → mitigate with evidence-only rule + scanner grounding.
    2. **Unbounded repo size** → strict limits + incremental indexing + sampling.
    3. **Running untrusted code** → mandatory sandbox, no-net default.
    4. **Fixes that break builds** → test gates + conservative patch strategy.
    5. **Noise overload** → prioritization rubric + dedup across scanners.
    6. **Secret leakage into logs/traces** → redaction + denylist + structured logging.
    
    ---
    
    **Reflection question:** do you want this optimized for **CI gating** (fast + deterministic + SARIF-first) or for **deep audits** (slower + richer attack-path reasoning + patch generation)?
    
    [1]: https://openai.github.io/openai-agents-python/ "OpenAI Agents SDK"
    [2]: https://cookbook.openai.com/examples/agents_sdk/multi-agent-portfolio-collaboration/multi_agent_portfolio_collaboration "Multi-Agent Portfolio Collaboration with OpenAI Agents SDK"
    [3]: https://openai.github.io/openai-agents-python/handoffs/ "Handoffs - OpenAI Agents SDK"
    [4]: https://google.github.io/osv.dev/api/ "API | OSV"
    [5]: https://github.com/openai/openai-agents-python "GitHub - openai/openai-agents-python: A lightweight, powerful framework for multi-agent workflows"
    
    ```
    
    ```tsx
    So the “software architecture” is your choice: typically **raw Python + a thin interface layer** (CLI/API) + plugin-like scanners + sandbox runner.
    
    ## What it usually looks like (clean/hexagonal architecture)
    
    ### Layers
    
    1. **Interfaces**
    
       * **CLI** (for local runs)
       * **HTTP API** (for cloud/on-prem service)
       * Optional: CI integration wrapper
    
    2. **Application / Orchestration**
    
       * The “runner” that enforces your pipeline:
         `inventory_agent -> handoff -> vulnerability_agent (attack_agent as tool) -> handoff -> implementation_agent`
       * Session management, policies (fast/strict), tracing, artifact assembly
    
    3. **Domain**
    
       * Pydantic models: `RepoInventory`, `Finding`, `RemediationPlan`, etc.
       * Rules: severity rubric, deduping, prioritization, evidence requirements
    
    4. **Adapters (Tools)**
    
       * Filesystem reader, git metadata, dependency parsers
       * Scanner adapters (Semgrep, Trivy, Gitleaks, OSV)
       * Patch/diff generator
       * Sandbox exec adapter (Docker/gVisor/K8s job)
    
    5. **Infrastructure**
    
       * Storage (filesystem / S3 / MinIO), DB (Postgres)
       * Queue/workers (optional)
       * Observability (OpenTelemetry, logs)
    
    ## Framework vs raw Python: what to pick
    
    ### If you only need “run on my machine”
    
    * **Raw Python** + a CLI framework:
    
      * `Typer` (clean UX) or `Click`
    * Single process is fine.
    
    ### If you need “cloud/on-prem service”
    
    * **FastAPI** (recommended) for:
    
      * `/runs`, `/runs/{id}`, `/findings`, `/patches`
    * Add a worker system if scans are heavy:
    
      * Celery / Dramatiq / RQ
    * Still “raw Python” for the agent logic; FastAPI is just the *edge*.
    
    ### If you want an “enterprise platform”
    
    * FastAPI + workers + Postgres + object store + auth/RBAC.
    * (You *can* use Django, but it’s heavier; FastAPI is usually a better fit for tool-execution services.)
    
    ## A concrete repo layout (production-friendly)
    
    ```
    cyberagents/
      apps/
        cli/                 # Typer commands
        api/                 # FastAPI routes (optional)
        worker/              # Celery/Dramatiq entrypoints (optional)
    
      core/
        domain/              # Pydantic models, enums, policies
        orchestration/       # pipeline, handoff rules, session mgmt
        agents/              # inventory_agent, vulnerability_agent, implementation_agent
        prompts/             # prompt templates + rubrics
    
      tools/
        fs/                  # safe file access, repo indexing
        git/                 # commit/branch, diff utils
        scanners/            # semgrep/trivy/gitleaks/osv adapters
        sandbox/             # run_in_sandbox abstraction
        patching/            # code mods, unified diffs
    
      infra/
        storage/             # local/s3/minio
        db/                  # postgres models/migrations (if persistent)
        tracing/             # otel exporters, trace config
    
      tests/
      pyproject.toml
    ```
    
    ## Bottom line
    
    * **Agents SDK ≠ framework**.
    * Build a **normal Python service** and use the SDK inside the orchestration layer.
    * Choose **Typer** (CLI) + **FastAPI** (service) + optional **Celery/Dramatiq** (workers) depending on deployment needs.
    ```