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
src/explore_runai.py     prints aggregated current activity; --save writes samples/*.json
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

- **`RunaiConfig.from_env()`:** reads `RUNAI_BASE_URL`, `RUNAI_CLIENT_ID`, `RUNAI_CLIENT_SECRET`, `RUNAI_ENV`, `RUNAI_VERIFY_TLS`, and optional `RUNAI_CA_BUNDLE` from `.env`. TLS verification defaults to enabled. The explicit `RUNAI_VERIFY_TLS=false` opt-out is allowed only with `RUNAI_ENV=development`; the client warns that the server identity is not verified. This is a temporary local-development measure, not a risk-free setting; re-enable verification after Ryan confirms the certificate is fixed. A configured CA bundle must exist and cannot be combined with the opt-out.
- **Authentication:** the [Run:ai 2.26 docs](https://run-ai-docs.nvidia.com/api/2.26/getting-started/how-to-authenticate-to-the-api) describe `POST /api/v1/token` with client credentials and a bearer token. This worked in the saved-response test, but TLS verification was disabled; verified access remains outstanding.
- **`RunaiClient`:**
  - Only sends GET requests, plus `POST /api/v1/token`; anything else is refused.
  - The access token is kept in memory only, never written to disk. On HTTP 401 the client fetches a new token and retries the request once.
  - All failures raise `RunaiError`, whose message and traceback have hostnames, IP addresses, and the token removed. The original exception is not chained, so tracebacks are safe to share.

### `src/workloads.py`

- **`fetch_all_workloads(client, page_size=100, max_pages=100)`** returns a `WorkloadsResult`: the workloads, the number of pages fetched, and whether the final page could not be established.
- **Pagination:** uses `offset` and `limit` (1-500), sorted by `createdAt` ascending, and stops when `next` is absent or a page comes back empty.
  - The [Run:ai 2.26 docs](https://run-ai-docs.nvidia.com/api/2.26/getting-started/using-the-rest-api/pagination) say to use `next` as the next pointer, but describe `offset` as an item offset and show `next: 1`. Until a multi-page response confirms its meaning, the code uses `next` only as a "more pages" signal and advances `offset` by the number of records received.
  - Workloads are de-duplicated by `id` in case items shift between pages.
- **Safety limit:** `max_pages` caps the number of requests.
- An empty page with a `next` pointer also marks the result incomplete.
- A missing or malformed workloads list raises `RunaiError` rather than
  presenting an invalid response as zero workloads.

### `src/explore_runai.py`

Command-line API activity summary. Prints running and pending counts, running counts by supported workload type, and explicit missing/unknown status counts. Counts from a truncated fetch are marked incomplete. Complete pagination only describes pages returned by the API, not account visibility.

Options:

- `--page-size`: workloads per request (default 100)
- `--max-pages`: request limit (default 100)
- `--save`: write raw workloads to `samples/`

### `src/summarize_workloads.py`

Reads a workloads JSON file: the file named on the command line, or the newest one in `samples/`. Prints aggregate exploratory counts, never names. The live current-activity summary is printed by `explore_runai.py`.

- **Field mapping:** field paths are defined once in `FIELDS` at the top of the file. All were present in at least one saved Run:ai 2.26.50 response; GPU fields were absent from some records.
- **Missing data:** missing fields are reported as "(missing)" or "field not found" instead of crashing.

### Current activity summary

The public-prototype activity summary uses `phase` and `type` from returned
workload records. `Running` is counted as running and `Pending` as waiting;
other documented lifecycle phases are reported separately, while missing and
unrecognized phases are counted explicitly. Running type counts normalize the
observed `Workspace` and `Training` values and the fixture's `Inference`
value; missing and unrecognized types are grouped rather than printed raw.
No workload names, IDs, usernames, or other per-record details are included.

The saved response has `Running` and `Stopped` phases and `Workspace` and
`Training` types; the sanitized fixture also covers `Pending`, `Completed`,
`Failed`, and `Inference`. The API's complete set of workload type values is
not documented in the checked material. Pagination completeness is reported,
but API permissions/scope and whether the returned set is a complete picture
of current cluster activity still need live validation.

## Data sources

| Source | Status | Access |
|--------|--------|--------|
| NVIDIA Run:ai | Exploring (temporary TLS opt-out in local development; verified access pending) | REST API, `/api/v1/token` then `/api/v1/workloads` |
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
limits still need confirmation in issue #17. GPU units and memory-based requests
must be validated before comparing or normalizing figures; see issues #14,
#15, and #16.

### MIG and fractional GPU investigation

**Answer for Ryan:** the workloads response does not report server capacity, so
it does not establish whether the MIG server's Run:ai API reports 8 or 56.
[NVIDIA's MIG documentation](https://run-ai-docs.nvidia.com/self-hosted/platform-management/aiinitiatives/resources/mig-profiles)
says that with **single** MIG strategy Run:ai discovers each slice as a GPU
device. If this server uses single strategy with seven slices on each of eight
physical GPUs, the documented expectation is **56 logical devices**, not 56
physical GPUs. A request for 1 GPU then means **one MIG slice**. With **mixed**
strategy, Run:ai identifies physical GPUs, but MIG profiles are not visible in
its node APIs; third-party workloads request a specific profile instead. The
server's strategy and actual API count have not been verified.
For mixed-strategy third-party workloads, NVIDIA says a profile `Xg.Ygb` counts
as `X` GPUs against project quota; that quota count is not a physical-device
count.

The other server's sharing implementation is also unverified. Under
[Run:ai GPU fractions](https://run-ai-docs.nvidia.com/self-hosted/platform-management/runai-scheduler/resource-optimization/fractions),
a single-device `portion` request of `0.5` represents half of one GPU's
memory, not a guarantee of half its compute; `1` represents a whole GPU's
memory. For third-party Kubernetes workloads, NVIDIA documents pod annotations
`gpu-fraction` and `gpu-memory`, but their appearance in the workloads API is
not verified. This is
different from Kubernetes device-plugin time-slicing: there, a request for one
replica grants shared access, not necessarily a fixed fraction of memory or
compute. See [NVIDIA's time-slicing documentation](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/gpu-sharing.html).
Do not assume which mechanism the second server uses or that its `1` means a
full B200 until its configuration and actual requests are checked.

#### Workload fields and evidence

The [2.26 workloads schema](https://run-ai-docs.nvidia.com/api/2.26/workloads/workloads)
defines these fields, but does not define a universal MIG/fraction/full-GPU
discriminator:

| Field | What it tells us | Limitation |
|-------|------------------|------------|
| `workloadRequestedResources.gpuRequestType` | `portion` or `memory` request unit | Neither value identifies the sharing mechanism or a physical GPU |
| `workloadRequestedResources.gpu.request` | Requested GPU amount for a portion request | `1` can refer to a logical device; it is not proof of a physical B200 |
| `workloadRequestedResources.gpuMemory.request` | Requested memory for a memory request | No GPU count or MIG profile is implied |
| `allocatedResources.gpu` / `allocatedResources.gpuMemory` | Allocated amount and memory | `gpu` is documented for portion requests; do not treat absent values as zero |
| `workloadRequestedResources.extendedResources` | Names and quantities of extended resources, if present | May help identify an explicitly named profile; its presence and representation are not verified here |
| `currentNodePools`, `requestedNodePools`, `clusterId` | Placement or scheduling context | A requested pool is not proof of actual placement; use pod/node data for actual placement |

On December 11, 2026, the saved, one-page response had nine workloads: seven
`portion` requests (six for `1`, one for `2`) and two without GPU request
fields. Three running records each reported an allocated GPU value of `1`.
No request/allocated `extendedResources` field or memory-type request appeared.
The sample has no verified MIG strategy, physical-device mapping, or
fractional-server example. The response was obtained with TLS verification
disabled, so the server's identity was not verified.

Sanitized excerpt of the observed *shape* (not evidence of device type):

```json
{
  "workloadRequestedResources": {
    "gpuRequestType": "portion",
    "gpu": {"request": 1, "limit": 1}
  },
  "allocatedResources": {"gpu": 1}
}
```

For comparison, this is a **hypothetical**, schema-shaped portion request,
not an observed response or evidence that the second server uses Run:ai
fractions:

```json
{
  "workloadRequestedResources": {
    "gpuRequestType": "portion",
    "gpu": {"request": 0.5}
  }
}
```

#### Verification and dashboard implications

1. Restore verified TLS and rotate the client secret used in the unverified
   test as tracked in issue #2. A read-only `GET /api/v1/nodes` attempt on
   December 11 failed certificate verification before authentication; no
   inventory was obtained.
2. With authorized read-only access, inspect the [2.26 nodes API](https://run-ai-docs.nvidia.com/api/2.26/organizations/nodes):
   `GET /api/v1/nodes` returns `nodes[].gpuInfo.gpuCount` and `gpuType`;
   identify the MIG node internally and compare its count with the known eight
   physical devices and the configured profiles. Also compare
   `GET /api/v1/nodes/telemetry` using `telemetryType=TOTAL_GPUS` and
   `groupBy=Node`. Neither field's physical-versus-logical interpretation is
   established for this installation; node counts and telemetry may differ.
3. Ask infrastructure to confirm the MIG strategy, profile and physical
   inventory, plus the second server's sharing mechanism and enforcement.
   Compare known single-slice, fraction, full-device and memory requests with
   their workload and [pod](https://run-ai-docs.nvidia.com/api/2.26/workloads/pods)
   records. Pod `workloadId`, `nodeName`, `currentNodePool`,
   `requestedResources`, and `allocatedResources` can help correlate actual
   placement; keep identifiers and raw responses private. If needed, obtain
   authorized Kubernetes resource names, labels and sharing configuration.
   The documented `extendedResources` fields are candidates, not a proven
   encoding for these workloads.
4. Until verified, keep physical GPUs, MIG devices and fractional allocations
   separate; do not sum them as physical GPUs or calculate physical GPU-hours.
   The current summarizer's requested/allocated GPU totals are raw API
   values, not normalized hardware totals, and may omit memory-based
   allocations. Establish a reporting unit in #15 and handle memory requests
   in #16 before using those totals on the dashboard.

## Repository layout

- `src/`: Python data-access, fetching, and summary code
- `tests/`: pytest tests; `tests/fixtures/` holds clearly fake data only
- `docs/`: requirements, data dictionary, architecture notes, `progress/` updates
- `samples/`: local raw API responses (git-ignored, never committed)

## Testing

Run `python -m pytest` from the repo root. `pytest.ini` puts `src/` on the import path. The tests replace the HTTP layer with a fake, so they make no network requests and don't read `.env`.

## Deployment

- TBD
