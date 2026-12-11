# Architecture Notes

> Record decisions here as they are made.

## Data flow (v0)

```text
Run:ai control plane
        |  read-only REST API (client-credentials token)
        v
src/runai_client.py      login, GET requests, safe error messages
        |
src/workloads.py         fetch_all_workloads(): paginated /api/v1/workloads
        |
src/explore_runai.py     prints a field overview; --save writes samples/*.json
        |
        v
samples/*.json           raw responses, local only (git-ignored)
        |
src/summarize_workloads.py   aggregated counts only
        |
        v
Dashboard / public display (TBD)
```

## Components

### `src/runai_client.py`

- **`RunaiConfig.from_env()`:** reads `RUNAI_BASE_URL`, `RUNAI_CLIENT_ID`, `RUNAI_CLIENT_SECRET`, `RUNAI_VERIFY_TLS`, and `RUNAI_CA_BUNDLE` from `.env`. Fails early if the CA bundle file is missing, or if it's set while `RUNAI_VERIFY_TLS=false`.
- **Authentication:** the [Run:ai 2.26 docs](https://run-ai-docs.nvidia.com/api/2.26/getting-started/how-to-authenticate-to-the-api) describe `POST /api/v1/token` with client credentials and a bearer token. This worked in the saved-response test, but TLS verification was disabled; verified access remains outstanding.
- **`RunaiClient`:**
  - Only sends GET requests, plus `POST /api/v1/token`; anything else is refused.
  - The access token is kept in memory only, never written to disk. On HTTP 401 the client fetches a new token and retries the request once.
  - All failures raise `RunaiError`, whose message and traceback have hostnames, IP addresses, and the token removed. The original exception is not chained, so tracebacks are safe to share.

### `src/workloads.py`

- **`fetch_all_workloads(client, page_size=100, max_pages=100)`** returns a `WorkloadsResult`: the workloads, the number of pages fetched, and whether it stopped early.
- **Pagination:** uses `offset` and `limit` (1-500), sorted by `createdAt` ascending, and stops when `next` is absent or a page comes back empty.
  - The [Run:ai 2.26 docs](https://run-ai-docs.nvidia.com/api/2.26/getting-started/using-the-rest-api/pagination) say to use `next` as the next pointer, but describe `offset` as an item offset and show `next: 1`. Until a multi-page response confirms its meaning, the code uses `next` only as a "more pages" signal and advances `offset` by the number of records received.
  - Workloads are de-duplicated by `id` in case items shift between pages.
- **Safety limit:** `max_pages` caps the number of requests.

### `src/explore_runai.py`

Command-line exploration tool. Options:

- `--page-size`: workloads per request (default 100)
- `--max-pages`: request limit (default 100)
- `--save`: write raw workloads to `samples/`

### `src/summarize_workloads.py`

Reads a workloads JSON file: the file named on the command line, or the newest one in `samples/`. Prints counts only, never names.

- **Field mapping:** field paths are defined once in `FIELDS` at the top of the file. All were present in at least one saved Run:ai 2.26.50 response; GPU fields were absent from some records.
- **Missing data:** missing fields are reported as "(missing)" or "field not found" instead of crashing.

## Data sources

| Source | Status | Access |
|--------|--------|--------|
| NVIDIA Run:ai | Exploring (blocked on TLS CA) | REST API, `/api/v1/token` then `/api/v1/workloads` |
| Run:ai cluster metrics | Approved for GPU utilization; access and limits unverified | Cluster metrics API; investigate in issue #17 |
| Run:ai workload metrics | Possible per-workload detail | `/api/v1/workloads/{id}/metrics` (one request per workload) |
| GPU telemetry (Prometheus/DCGM) | Future; not needed for current utilization reporting | TBD |
| VAST storage | Future | TBD |
| Power distribution units | Future | TBD |

See `docs/data-dictionary.md` for allocated vs. utilized GPUs.

### GPU utilization decision

On November 12, 2026, Ryan selected Run:ai cluster metrics as the source for
GPU utilization because they provide the most accurate numbers with the most
context. Prometheus/DCGM is not needed for now. Until utilization metrics are
available and in use, label GPU allocation figures **allocated**, not
**utilization**.

The cluster metrics endpoint, account permissions, request volume, and refresh
limits still need confirmation in issue #17. MIG slices, fractional GPUs, and
memory-based requests also need investigation before comparing or normalizing
GPU figures; see issues #14, #15, and #16.

## Repository layout

- `src/`: Python data-access, fetching, and summary code
- `tests/`: pytest tests; `tests/fixtures/` holds clearly fake data only
- `docs/`: requirements, data dictionary, architecture notes, `progress/` updates
- `samples/`: local raw API responses (git-ignored, never committed)

## Testing

Run `python -m pytest` from the repo root. `pytest.ini` puts `src/` on the import path. The tests replace the HTTP layer with a fake, so they make no network requests and don't read `.env`.

## Deployment

- TBD
