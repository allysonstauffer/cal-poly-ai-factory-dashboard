# Data Dictionary

Fields of the Workload object returned by `GET /api/v1/workloads`; see the
[NVIDIA Run:ai API docs, version 2.26](https://run-ai-docs.nvidia.com/api/2.26/workloads/workloads).
Field descriptions were originally based on older documentation and have not all been
independently rechecked against the 2.26 schema.

On 2026-12-11, paths were checked against a saved response from Run:ai 2.26.50.
`Verified` means the path occurred in the sample, not that its meaning or every
possible value was verified. `Not present` only describes this sample; it does
not mean the field is unavailable. The response was obtained
with TLS verification disabled, so the server's identity was not verified.

Most fields have no description in the API schema. Meanings marked *(inferred)* are our reading
of the field name, not documented behavior.

**Public-safe?** asks whether the field (or a value derived from it) may appear on the public display.
- `yes`: fine to show in aggregate (counts, totals, distributions). Not per-workload rows.
- `no`: never shown publicly. It may still be used internally for counting (e.g. unique submitters).
- `unsure`: needs a decision from Noyce leadership or infrastructure staff before any public use.

Even `yes` fields can identify someone when combined at fine granularity (e.g. one 8-GPU job
created at 2:14 am in a small department). Public views should aggregate over time and group size.
Unless a dated approval is noted, public-safe ratings are provisional and require review
before publication.

## Workload fields

### Used by `src/summarize_workloads.py`

| Field | Type | Meaning | Public-safe? | Status | Notes |
|-------|------|---------|--------------|--------|-------|
| `phase` | string (enum) | Current lifecycle state. Values: Creating, Initializing, Resuming, Pending, Deleting, Running, Updating, Stopped, Stopping, Degraded, Failed, Completed, Terminating, Unknown | yes | Verified | Main source for "running vs. pending" counts |
| `type` | string | Workload type *(inferred: e.g. workspace, training, inference)* | yes | Verified | Allowed values not listed in docs |
| `submittedBy` | string | User who submitted the workload *(inferred)* | **no** | Verified | Likely a username or email. Count unique values only; never display, log, or commit |
| `workloadRequestedResources.gpu.request` | number (double), nullable | GPUs requested for the workload | yes | Verified | Meaning depends on `gpuRequestType`; may be a fraction (e.g. 0.5). Absent on some stopped workloads in this sample |
| `allocatedResources.gpu` | number (double), nullable | "States the number of GPUs allocated for the created workload." Present "if and only if `gpuRequestType` is portion" | yes | Verified | Present on running workloads and absent on stopped workloads in this sample; memory-based requests also need investigation |

### Time

| Field | Type | Meaning | Public-safe? | Status | Notes |
|-------|------|---------|--------------|--------|-------|
| `createdAt` | string (date-time) | When the workload was created/submitted *(inferred)* | yes | Verified | Use for "workloads per day/week"; round to day or hour publicly |
| `phaseUpdatedAt` | string (date-time) | Time of the most recent phase change | yes | Verified | For a Running workload this may approximate start time, but resets on any phase change |
| `completedAt` | string (date-time), nullable | When the workload completed *(inferred)* | yes | Not present | Not observed in this sample |
| `updatedAt` | string (date-time) | Last time the record changed *(inferred)* | yes | Verified | Probably not useful for display |
| `deletedAt` | string (date-time), nullable | When the workload was deleted | unsure | Verified (all null) | Default list returns active workloads only; deleted ones need `?deleted=true` |
| `totalRunningTimeSeconds` | integer, nullable | "The total cumulative time, in seconds, that the workload has spent in the Running phase since submission." | yes | Verified | Candidate for duration and GPU-hours (× allocated GPUs), subject to GPU unit validation |
| `totalPendingTimeSeconds` | integer, nullable | "The total cumulative time, in seconds, that the workload has spent in the Pending phase since submission." | yes | Verified | Queue wait time; a useful demand signal |

**Start time:** the docs list no `startedAt`/`runningAt` field. Options:
- `phaseUpdatedAt` when `phase` is `Running` (approximate).
- `createdAt + totalPendingTimeSeconds` (approximate; assumes one pending period).
- The workload events/history endpoints (not yet explored).

### Ownership and organization

| Field | Type | Meaning | Public-safe? | Status | Notes |
|-------|------|---------|--------------|--------|-------|
| `projectName` | string | Run:ai project the workload belongs to | yes | Verified | Ryan approved project names as public on 2026-11-12; data within a project is not necessarily public |
| `projectId` | string | Project identifier | no | Verified | Internal ID; use only for grouping |
| `departmentName` | string | Run:ai department that owns the project | unsure | Verified | Likely fine after approval; small departments may identify people |
| `departmentId` | string | Department identifier | no | Verified | Internal ID |
| `namespace` | string | Kubernetes namespace | no | Verified | Often embeds project or user names |
| `clusterId` | string (uuid) | "The id of the cluster." | no | Verified | Internal ID |
| `id` | string (uuid) | Workload identifier | no | Verified | Use for de-duplication only |
| `name` | string | User-chosen workload name | no | Verified | Free text; may contain names or project details |

### Workload characteristics

| Field | Type | Meaning | Public-safe? | Status | Notes |
|-------|------|---------|--------------|--------|-------|
| `category` | string | Workload category *(inferred: e.g. Build, Train, Deploy)* | yes | Verified | Docs description is a placeholder |
| `images` | array of string | Container image(s) the workload runs | no | Verified | May reveal internal registry hostnames. A derived label (e.g. "PyTorch", "Jupyter") could be public |
| `distributedFramework` | string | Distributed training framework *(inferred: e.g. PyTorch, MPI)* | yes | Not present | |
| `priority` | integer (int32), nullable | Scheduling priority | unsure | Verified | Internal policy detail |
| `preemptible` | boolean, nullable | Whether the scheduler may preempt the workload | unsure | Verified | |
| `requestedNodePools` / `currentNodePools` | array of string | Node pools requested / currently used | unsure | Verified / Verified | Pool names may reveal hardware layout |

### Requested and allocated resources

| Field | Type | Meaning | Public-safe? | Status | Notes |
|-------|------|---------|--------------|--------|-------|
| `workloadRequestedResources.gpuRequestType` | string (enum: `portion`, `memory`), nullable | "Sets the unit type for GPU resources requests. Stated in terms of portion or memory." | yes | Verified | Determines how to read the GPU request fields |
| `workloadRequestedResources.gpu.limit` | number (double), nullable | GPU limit for the workload | yes | Verified | |
| `workloadRequestedResources.gpuMemory.request` | string, nullable | GPU memory requested (e.g. `"20Gi"`) *(inferred format)* | yes | Not present | Used when `gpuRequestType` is `memory` |
| `workloadRequestedResources.cpu.request` | number (double), nullable | CPU cores requested | yes | Verified | |
| `workloadRequestedResources.cpuMemory.request` | string, nullable | CPU memory requested *(inferred format: e.g. `"64Gi"`)* | yes | Verified | |
| `podsRequestedResources.gpu.request` | number (double), nullable | GPUs requested, per pod *(inferred)* | yes | Verified | Not used by the summarizer. If it's per pod, totals need × pod count |
| `allocatedResources.gpuMemory` | string, nullable | GPU memory allocated | yes | Verified | |
| `allocatedResources.cpu` | number (double), nullable | "States the amount of CPU cores used by the workload running." | yes | Verified | |
| `allocatedResources.cpuMemory` | string, nullable | CPU memory allocated | yes | Verified | |
| `requestedPods.number` | integer | Number of pods requested | yes | Verified | Also has `min`, `max`, `parallelism`, `completions` |
| `runningPods` | integer (int32) | Pods currently running | yes | Verified | |
| `idleAllocatedGpus` | number, nullable | "sum of idle allocated gpus in the workload" | unsure | Verified | Fine aggregated; per-workload values could single out users |

## Allocated vs. utilized GPUs

GPU counts in this response are not necessarily physical GPUs: `1` may refer
to a logical MIG device, and portion and memory requests need different
interpretation. The current summarizer's totals are raw, potentially incomplete
API values, not normalized physical GPU totals. See the MIG and fractional GPU
investigation in [architecture.md](architecture.md) before comparing them.

**Allocated** GPUs (`allocatedResources.gpu`) are what the scheduler has *reserved* for a
workload. They can't be given to anyone else while the workload holds them, whether or not
any computation is happening. A Jupyter notebook that holds 1 GPU overnight with no code running
counts as 1 allocated GPU.

**Utilized** GPUs describe how busy those GPUs actually are (compute and memory activity),
usually as a percentage over time.

They answer different questions:
- **Allocated:** "How much of the Factory is reserved?" This is a demand and capacity-planning
  signal, and it is what users actually wait on.
- **Utilized:** "How much useful work is happening?" This is an efficiency signal.

High allocation with low utilization usually means idle reservations, not a busy cluster.
`idleAllocatedGpus` is a partial hint (allocated but idle), but it is a point-in-time value
without a documented definition of "idle."

**Utilization likely needs a separate metrics source.** The workloads list does not include
utilization. The docs describe `GET /api/v1/workloads/{workloadId}/metrics` ("Retrieves workloads
data metrics from the metrics database"), with metric types including `GPU_UTILIZATION` and
`GPU_MEMORY_USAGE_BYTES` and required `start`/`end` times. That means one request per workload
per time window, which is too many for a frequently refreshed dashboard. Alternatives to discuss
with infrastructure staff:
- cluster- or node-pool-level metrics endpoints in Run:ai
- direct access to the underlying Prometheus/DCGM GPU telemetry, which fits the "GPU telemetry"
  future data source in `architecture.md`

Ryan selected Run:ai cluster metrics as the utilization source on November 12, 2026.
Until utilization data is available and in use, the dashboard should label allocation
figures as **allocated**, not "usage" or "utilization." Access and refresh limits
remain to be confirmed in issue #17.

## Candidate metrics

- Running and pending workloads (`phase`)
- Workload type (`type`, `category`)
- Requested vs. allocated GPUs (`workloadRequestedResources.gpu.request`, `allocatedResources.gpu`)
- Workload duration and GPU-hours (`totalRunningTimeSeconds` × `allocatedResources.gpu`)
- Queue wait time (`totalPendingTimeSeconds`)
- Workloads submitted per day/week (`createdAt`)
- Unique active users over an approved period (count of `submittedBy`, never names)
- Department- or project-level activity, if approved (`departmentName`, `projectName`)
