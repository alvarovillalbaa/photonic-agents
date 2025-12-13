# CyberAgents Results

This folder contains persistent outputs from CyberAgents operations, organized by run.

## Folder Structure

```
results/
├── run_20251213_143052/     # Individual run folder (timestamped)
│   ├── cyberagents.log      # General platform logs
│   ├── test_run.log         # Test execution logs (if applicable)
│   └── scan_results.json    # Scan results and findings
├── run_20251213_152301/     # Another run
│   └── ...
└── README.md                # This documentation
```

## File Types

### Run Folders (`run_YYYYMMDD_HHMMSS/`)
- **Purpose**: Contains all outputs from a single CyberAgents execution
- **Naming**: Timestamp-based for chronological organization
- **Contents**: All logs and results from that specific run

### Log Files (`cyberagents.log`, `test_run.log`)
- **Purpose**: Detailed execution logs with timestamps
- **Format**: Structured logging with timestamps, log levels, and messages
- **Content**: All console output plus additional debugging information

### Scan Results (`scan_results.json`)
- **Purpose**: Detailed JSON results from security scans
- **Format**: Structured JSON with scan metadata, findings, and analysis
- **Content**:
  - Scan metadata (timestamp, run ID, repository info)
  - Security findings with severity levels
  - Error details and diagnostics
  - Performance metrics

## Usage

- **Review recent scans**: Check the latest `run_*/` folder for current results
- **Debug issues**: Examine log files in the relevant run folder
- **Compare runs**: Each run is isolated in its own folder
- **Track progress**: Use folder timestamps to correlate runs with changes
- **Archive important results**: Move entire run folders to permanent storage

## Automatic Cleanup

This folder is gitignored to prevent accidental commits of sensitive data.
Consider periodic cleanup of old run folders to manage disk space.

## Security Note

Result files may contain sensitive information from scanned repositories.
Handle these folders appropriately and avoid sharing them publicly.