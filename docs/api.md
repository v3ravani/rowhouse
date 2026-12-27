# Rowhouse REST API

All endpoints are served under `/api/v1`. Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs` when the backend is running.

## Error Format

Every domain, validation, and unexpected error returns a consistent structure without internal stack traces:

```json
{
  "error": {
    "code": "INVALID_COLUMN",
    "message": "Column not found in dataset: foo.",
    "details": {}
  }
}
```

## Endpoints

### Health & AI Status
- `GET /api/v1/health` — Database and API health check.
- `GET /api/v1/ai/status` — Reports whether `ADAPTION_API_KEY` is configured and which model is active.

### Projects
- `GET /api/v1/projects?search=&sort=updated_at&order=desc` — List, search, and sort projects.
- `POST /api/v1/projects` — Create a project (`{ "name", "description" }`).
- `POST /api/v1/projects/sample` — Create a project preloaded with `samples/retail_sales.csv`.
- `GET /api/v1/projects/{project_id}` — Fetch project metadata.
- `PATCH /api/v1/projects/{project_id}` — Rename or update description.
- `DELETE /api/v1/projects/{project_id}` — Delete project and cascade datasets/files.

### Datasets & Ingestion
- `GET /api/v1/samples/retail_sales` — Download bundled synthetic retail CSV.
- `GET /api/v1/samples/retail_sales/preview` — Preview sample dataset metadata and rows.
- `GET /api/v1/projects/{project_id}/datasets` — List datasets in a project.
- `POST /api/v1/datasets/preview` — Multipart upload preview (`.csv` or `.xlsx`).
- `POST /api/v1/datasets/excel/sheets` — Upload `.xlsx` temporarily and return sheet names.
- `POST /api/v1/datasets/excel/preview-sheet` — Preview another sheet from a staged `.xlsx`.
- `POST /api/v1/datasets/import` — Commit previewed upload into a project (`v1`).
- `POST /api/v1/projects/{project_id}/datasets/upload` — Single-step upload and import.
- `GET /api/v1/datasets/{dataset_id}` — Dataset metadata and inferred column schema.
- `PATCH /api/v1/datasets/{dataset_id}` — Rename dataset.
- `DELETE /api/v1/datasets/{dataset_id}` — Delete dataset and stored files.

### Explorer, Profile, Dashboard & Charts
- `POST /api/v1/datasets/{dataset_id}/rows/query` — Server-side pagination, search, sorting, and filters.
- `POST /api/v1/datasets/{dataset_id}/query` — Alias for `/rows/query`.
- `POST /api/v1/datasets/{dataset_id}/aggregate` — Grouped or ungrouped deterministic aggregation.
- `GET /api/v1/datasets/{dataset_id}/profile` — Cached dataset & column profile.
- `POST /api/v1/datasets/{dataset_id}/profile/refresh` — Recompute and update profile cache.
- `GET /api/v1/datasets/{dataset_id}/columns/{column}/profile` — Single column profile.
- `GET /api/v1/datasets/{dataset_id}/dashboard` — Auto KPIs, auto charts, and saved charts.
- `POST /api/v1/datasets/{dataset_id}/dashboard/generate` — Compute dashboard for ad-hoc filters.
- `PUT /api/v1/datasets/{dataset_id}/dashboard` — Persist dashboard configuration.
- `POST /api/v1/datasets/{dataset_id}/charts/preview` — Compute chart data from a `ChartSpecification`.
- `GET /api/v1/datasets/{dataset_id}/charts` — List saved charts.
- `POST /api/v1/datasets/{dataset_id}/charts` — Save validated chart specification.
- `GET /api/v1/charts/{chart_id}` — Fetch saved chart with computed data.
- `PATCH /api/v1/charts/{chart_id}` — Update saved chart.
- `DELETE /api/v1/charts/{chart_id}` — Delete saved chart.
- `POST /api/v1/charts/{chart_id}/duplicate` — Duplicate saved chart.

### Data Cleaning & Versioning
- `GET /api/v1/cleaning/operations` — List supported cleaning operations.
- `POST /api/v1/datasets/{dataset_id}/clean/preview` — Non-mutating cleaning preview.
- `POST /api/v1/datasets/{dataset_id}/clean/apply` — Apply cleaning and create a new version.
- `GET /api/v1/datasets/{dataset_id}/clean/history` — Cleaning operation audit log.
- `GET /api/v1/datasets/{dataset_id}/versions` — List all dataset versions.
- `POST /api/v1/datasets/{dataset_id}/versions/{version_id}/restore` — Activate a previous version.
- `POST /api/v1/datasets/{dataset_id}/undo` — Restore parent version of the active version.
- `POST /api/v1/datasets/{dataset_id}/reset` — Reset active dataset to `v1`.

### Adaption AI & Conversations
- `POST /api/v1/datasets/{dataset_id}/ask` — Natural-language question with optional `conversation_id`.
- `POST /api/v1/datasets/{dataset_id}/ai/chart` — Natural-language `ChartSpecification` generation.
- `POST /api/v1/datasets/{dataset_id}/ai/insights?refresh=false` — Evidence-backed insights (cached per version).
- `POST /api/v1/datasets/{dataset_id}/ai/recommendations?use_ai=true` — Visualization recommendations.
- `POST /api/v1/datasets/{dataset_id}/ai/suggestions?use_ai=false` — Contextual suggested questions.
- `GET /api/v1/datasets/{dataset_id}/conversations` — List conversations for a dataset.
- `POST /api/v1/datasets/{dataset_id}/conversations` — Create an empty conversation.
- `GET /api/v1/conversations/{conversation_id}` — Fetch conversation messages with stale-version flags.
- `DELETE /api/v1/conversations/{conversation_id}` — Delete conversation and messages.

### Exports
- `POST /api/v1/datasets/{dataset_id}/export` — Export `original`, `current`, `filtered`, `version` CSV, or `profile` JSON.
- `GET /api/v1/charts/{chart_id}/export/data` — Export underlying computed chart rows as CSV.
