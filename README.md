# Cal Poly AI Factory Dashboard

A data-visualization project for Cal Poly's AI Factory. Its local dashboard
prototype translates Run:ai workload activity into aggregate information for
students, faculty, visitors, and Noyce School leadership.

## Project goals

The AI Factory includes NVIDIA DGX B200 GPU systems, high-speed storage, networking, and workload-management software. This project focuses first on answering human questions about how the Factory is being used:

- What kinds of workloads are running?
- How active is the AI Factory right now?
- How many people and projects are using it over time?
- Which resources have the highest demand?
- How can students and faculty learn to use the AI Factory?

The long-term platform may also incorporate lower-level storage, GPU, and power telemetry. The first version will use high-level workload data from NVIDIA Run:ai.

## Audiences

### Public display

For students, faculty, visitors, donors, and prospective collaborators. It should explain what an AI Factory enables and show approved, aggregated activity in an approachable format.

### Internal reporting

For Noyce School leadership and technical infrastructure staff. It may support capacity planning, resource governance, and future investment decisions.

## Initial scope

The initial version uses NVIDIA Run:ai's read-only REST API and a simple pipeline:

1. Authenticate with a personal Run:ai access key.
2. Retrieve approved workload or summary data.
3. Document the fields, meaning, and availability of the data.
4. Produce a small prototype visualization using aggregated, non-sensitive metrics.

Initial metrics to investigate:

- Running and pending workloads
- Workload type or category, such as Jupyter, training, or inference
- Requested and allocated GPU resources
- Workload duration
- Unique active users over an approved period
- Project-level activity, when appropriate for the audience

## Architecture

```text
Run:ai control plane
        |
        | Read-only REST API
        v
Python client and workload retrieval
        |
        | Aggregate activity summary
        v
Local dashboard prototype
```

The client authenticates and retrieves workload pages, and the summary counts
running and Pending workloads and groups running workloads by type. The local
dashboard renders those aggregates without displaying individual records.
Additional data sources, such as VAST storage, GPU metrics, and power-distribution
units, may be added after the Run:ai data flow is understood.

## Tech stack

- Python for API access, data transformation, and analysis
- NVIDIA Run:ai REST API for initial workload data
- Python's standard-library HTTP server for the local dashboard prototype
- GitHub for source control, documentation, and project history

## Local setup

### Prerequisites

- Python 3.11+
- Access to the Cal Poly network or VPN when required
- A read-only NVIDIA Run:ai account and personal access key

### Environment variables

Create a local `.env` file. Never commit it.

```text
RUNAI_BASE_URL=https://<your-runai-instance>
RUNAI_CLIENT_ID=<your-client-id>
RUNAI_CLIENT_SECRET=<your-client-secret>
RUNAI_ENV=development
RUNAI_VERIFY_TLS=true
RUNAI_CA_BUNDLE=C:/path/outside/repo/calpoly-ai-cluster-ca.pem   # optional, Cal Poly-issued CA
```

TLS certificate verification is enabled by default. If the certificate is issued by a CA not trusted by your Python environment, set `RUNAI_CA_BUNDLE` to the CA certificate in PEM format. Ryan approved a temporary local-development opt-out while the certificate issue is being resolved: only in your local `.env`, set `RUNAI_ENV=development` and `RUNAI_VERIFY_TLS=false`; leave `RUNAI_CA_BUNDLE` empty while doing so. The client emits a warning because disabling verification means the server's identity is not checked and the connection may be vulnerable to interception. Do not use this setting outside local development. Re-enable verification (`RUNAI_VERIFY_TLS=true`, or remove the opt-out) after Ryan confirms the certificate is fixed. Never commit `.env`, credentials, bearer tokens, internal addresses, or sensitive screenshots.

### Install

```text
python -m venv .venv
.venv\Scripts\activate            # Windows; use source .venv/bin/activate on macOS/Linux
pip install -r requirements-dev.txt
```

`requirements.txt` has the runtime dependencies; `requirements-dev.txt` adds pytest.

## Usage

Run from the repository root.

### Local dashboard prototype

```text
.venv\Scripts\python.exe src\dashboard.py
```

Open `http://127.0.0.1:8000/` on the same computer. The dashboard fetches
aggregate activity when the page loads; use **Reload data** to fetch again.
There is no automatic refresh. The Cal Poly-inspired page shows:

- **Running:** workloads currently in the `Running` phase.
- **Waiting:** workloads currently in the `Pending` phase.
- **What's happening:** counts of running workloads by type.
- **People:** unavailable until the data needed for a unique-person count over
  the last 24 hours is validated.
- **GPU capacity reserved:** unavailable until allocated and total capacity can
  be compared accurately across GPU configurations.

An API error or incomplete pagination makes activity counts unavailable.
Even when all returned pages are fetched, the API account's visibility and
scope are not independently verified. GPU utilization, which measures how
busy hardware is rather than how much capacity is reserved, is not displayed.
The prototype listens only on localhost and is not a production deployment.
Stop it with Ctrl+C in the terminal. If port 8000 is in use, pass `--port`
with another local port.

### Fetch workloads

```text
python src/explore_runai.py [--page-size N] [--max-pages N] [--save]
```

Logs in, fetches `/api/v1/workloads`, and prints aggregated running and pending counts, running counts by known workload type, missing/unknown status counts, and whether API pagination was incomplete. It does not print workload or user identifiers. Complete pagination means every page returned by the endpoint was fetched; it does not independently verify which workloads the account can see.

- `--page-size`: workloads per request, 1-500 (default 100)
- `--max-pages`: safety limit on the number of requests (default 100). The script warns if it stops early
- `--save`: also write the raw workloads to `samples/workloads_<timestamp>.json`. `samples/` is git-ignored because raw responses contain usernames and project names; never commit or share these files

### Summarize a saved file

```text
python src/summarize_workloads.py [path/to/workloads.json]
```

Prints aggregated counts only: total workloads, counts by phase and type, the number of unique submitters (never their names), and total requested and allocated GPUs. Without a path, it reads the newest file in `samples/`. The field names it looks up are in the `FIELDS` mapping at the top of the script; adjust them there once real data has been checked.

### Run the tests

```text
python -m pytest
```

The tests use only fake data (`tests/fixtures/workloads_fake.json`) and a fake HTTP layer. They make no network requests and need no `.env`.

## Project documentation

- [Software Requirements Document](docs/SRD.md) - project requirements, audiences, and open decisions
- [Data Dictionary](docs/data-dictionary.md) - definitions for retrieved metrics and fields
- [Architecture Notes](docs/architecture.md) - data sources, API access, and deployment decisions
- [Progress updates](docs/progress/) - dated status notes

## Status

The local dashboard connects to Run:ai and displays aggregate activity. A manual
workspace start-and-stop test showed the running count change from 1 to 2 and
back to 1. Next steps include validating historical data for the people count,
validating a comparable GPU capacity measure, and deciding what information is
appropriate for a public display.