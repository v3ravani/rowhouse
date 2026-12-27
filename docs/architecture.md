# Rowhouse Architecture

## Overview

Rowhouse separates natural-language interpretation from deterministic data computation. All analytics, filtering, profiling, cleaning, charting, and exporting run on the Python backend using Pandas and NumPy. Adaption interprets user intent into validated Pydantic schemas and explains computed results without executing model-generated code or SQL.

```
React + TypeScript (Vite, Tailwind CSS, TanStack Query, Recharts)
        |
        v  /api/v1 (JSON & file downloads)
FastAPI REST API
        |
        +---- Projects API           (CRUD, search, sort, one-click sample)
        +---- Datasets API           (CSV/XLSX upload, sheet selection, preview, import)
        +---- Analytics Engine       (shared filter, search, sort, pagination, aggregation, chart computation)
        +---- Profiling Engine       (summary stats, distributions, IQR outliers, Pearson correlation)
        +---- Dashboard Generator    (schema-aware KPIs & automatic visualizations)
        +---- Cleaning Engine        (17 operations, non-mutating preview, versioned apply)
        +---- Export Service         (formula-safe CSV & profile JSON)
        +---- Adaption Service ----> Adaption API (responses.create, models.list)
        +---- SQLAlchemy ORM ------> SQLite (WAL mode, foreign keys enforced)
        +---- Local Storage -------> originals/, versions/, temporary/
```

## Storage Design

Large tabular datasets are stored as immutable files rather than row-by-row SQLite records:

- `backend/storage/originals/` — Immutable copy of the originally uploaded CSV or XLSX file.
- `backend/storage/versions/<dataset_id>/v<n>.csv` — Versioned CSV snapshots created on import and after each applied cleaning operation.
- `backend/storage/temporary/` — UUID-named staging files used during upload preview and Excel sheet switching.
- SQLite stores metadata, schemas, relationships, saved chart specifications, dashboard preferences, cleaning history, conversation history, cached profiles, and cached insights.

## Design Decisions

- **Single shared analytics engine**: Data Explorer, Dashboard, Chart Builder, Ask Data, and Exports all share `app/services/analytics/engine.py` so filter semantics and aggregations stay consistent everywhere.
- **Version-aware caching**: Profiles and insights are cached per `(dataset_id, dataset_version_id)` and invalidated automatically on cleaning apply, undo, restore, or reset.
- **No AI lock-in for manual workflows**: When `ADAPTION_API_KEY` is omitted, Projects, Import, Explorer, Profile, Dashboard, Chart Builder, Cleaning, Exports, and baseline statistical insights continue to work normally.
- **Single-user workspace scope**: Rowhouse does not include multi-tenant authentication in this initial version. Review access control and data isolation before exposing private datasets on a public host.
