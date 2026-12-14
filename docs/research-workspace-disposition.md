# Local scope and recovery disposition

Assessed 2026-11-16. This is a separate legacy software owner, not an additional
physical-science experiment. The package is `cyberagents` v0.1.0 in
[pyproject.toml](../pyproject.toml), and the [README](../README.md) describes
repository security agents. No photonics model or physical validation scope is
established by the directory name.

The source establishes a prototype boundary that the broad feature descriptions
do not establish on their own:

- [pipeline.py](../cyberagents/core/orchestration/pipeline.py), lines 203–251,
  runs the vulnerability agent but then places two hard-coded `mock_findings`
  into the context. Scanner names and file/line references in those fixtures
  are not measurements from the repository being inspected.
- [base.py](../cyberagents/core/agents/base.py), lines 78–86, returns empty SDK
  input/output guardrail lists with implementation TODOs. This observation
  concerns those methods; it is not an audit of every validation layer.
- [pipeline.py](../cyberagents/core/orchestration/pipeline.py), lines 76–105,
  leaves handoff setup commented out. [implementation_plan.md](implementation_plan.md)
  contains milestone checkmarks; these are not runtime verification receipts.
- [executor.py](../cyberagents/tools/sandbox/executor.py) defines a fallback that
  refuses command execution. Reading that implementation does not demonstrate
  that a particular run used isolation or validated its findings.

The smallest useful next verification boundary is an explicitly offline,
owned-fixture contract: distinguish simulated findings from scanner output and
check that a returned finding identifies real fixture bytes, source lines and
producer version. Record the intended SDK/dependency versions and mocked-provider
behavior first. Passing such a contract would establish that fixture path only;
real scanner integration, sandbox use and provider behavior would still need
their own evidence. No target scan, security-agent execution, provider call,
package installation or new security-readiness claim was performed here.

For recovered laptop work, retain this repository's Git identity and compare
branches, source hashes and fixture/result provenance before applying changes.
Keep unknown run folders private and separate; their timestamps and scanner
labels do not prove measured findings. Do not overlay recovered content or move
this owner into a photonics study based on its directory name. Ownership beyond
the present software source remains unresolved until original material is seen.

The [verification receipt](results/2026/11-16/legacy-disposition-verification.json)
records the inspected source hashes, initial Git state and the deliberately
limited checks. No runtime suite or production/security acceptance is claimed.
