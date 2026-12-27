# Rowhouse

**Your data, in perspective.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-rowhouse--web.onrender.com-405D70?style=flat-square&logo=render&logoColor=white)](https://rowhouse-web.onrender.com/)
[![CI](https://img.shields.io/github/actions/workflow/status/v3ravani/rowhouse/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/v3ravani/rowhouse/actions)
[![Powered by Adaption](https://img.shields.io/badge/Powered%20by-Adaption-273B4B?style=flat-square)](https://adaptionlabs.ai)
[![Python](https://img.shields.io/badge/Python-3.12%2B-405D70?style=flat-square&logo=python&logoColor=white)](backend/)
[![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-6F92A6?style=flat-square&logo=react&logoColor=white)](frontend/)
[![License: MIT](https://img.shields.io/badge/License-MIT-9DB598?style=flat-square)](LICENSE)

**Live App:** [https://rowhouse-web.onrender.com/](https://rowhouse-web.onrender.com/)

Rowhouse is an AI-powered data analytics workspace for uploading CSV and Excel datasets, understanding their structure and quality, exploring rows interactively, building charts, cleaning data with recoverable version history, asking natural-language questions powered by **Adaption**, and exporting results.

## Problem Statement

People routinely receive CSV and Excel spreadsheets containing hundreds or thousands of rows, yet extracting reliable insights often requires juggling formulas, scripts, and disconnected tools. Rowhouse combines dataset ingestion, deterministic profiling, interactive exploration, visualization, safe data cleaning, version history, and Adaption-powered natural-language analytics inside one calm, consistent workspace.

## Key Features

- **Project Management**: Persistent SQLite projects with search, sorting, rename/description editing, and cascade deletion.
- **CSV & Excel Ingestion**: Drag-and-drop upload, file/size validation, delimiter sniffing, UTF-8/BOM handling, duplicate header deduplication, Excel sheet listing and switching, empty-sheet handling, and preview before import.
- **Bundled Sample Dataset**: Reproducible synthetic retail sales dataset (`samples/retail_sales.csv`, 3,228 rows, seed `42`) with one-click project creation and CSV download.
- **Interactive Data Explorer**: Server-side pagination, global search, column sorting, column visibility picker, typed AND-combined multi-filter builder, and filtered CSV export.
- **Data Profiling**: Dataset quality score, missing and duplicate counts, column-level statistics, histograms, category breakdowns, date distributions, text lengths, IQR outlier detection, and Pearson correlation matrix.
- **Schema-Aware Dashboard**: Automatic KPIs and visualizations tailored to each dataset's columns, updated dynamically with shared filters, plus saved charts from Chart Builder or Ask Data.
- **Chart Builder**: Bar, horizontal bar, line, area, donut, scatter, and histogram charts with aggregation, date grouping, sorting, limits, filters, styling, PNG/SVG/CSV export, edit, duplicate, and delete.
- **Adaption AI Integration**:
  - **Ask Data**: Natural-language questions translated into Pydantic-validated query plans and executed deterministically by the backend.
  - **Contextual Follow-ups**: Persistent conversation history scoped by dataset version.
  - **Natural-Language Charts**: Plain-language requests compiled into validated `ChartSpecification` objects rendered by the shared Recharts engine.
  - **Grounded Dataset Insights**: Evidence-first insights computed statistically before Adaption explains them, cached per dataset version (with deterministic fallback when AI is unavailable).
  - **Recommendations & Suggested Questions**: Contextual chart ideas and starter prompts tailored to real dataset columns.
- **Data Cleaning & Versioning**: 17 cleaning operations with non-mutating previews, destructive confirmations, immutable original uploads, version history timeline, undo, restore, and reset to original.
- **Safe Exports**: Original, current, filtered, and versioned CSV exports with formula-injection protection, profile JSON exports, chart underlying CSV, and PNG/SVG chart downloads.

## Screenshots

### Overview Dashboard
![Rowhouse Overview Dashboard](docs/screenshots/overview.png)

### Ask Data (Powered by Adaption)
![Rowhouse Ask Data](docs/screenshots/ask-data.png)

### Grounded Insights
![Rowhouse Insights](docs/screenshots/insights.png)

### Data Explorer & Data Profile
![Rowhouse Data Explorer](docs/screenshots/explorer.png)
![Rowhouse Data Profile](docs/screenshots/profile.png)

### Data Cleaning & Versioning
![Rowhouse Data Cleaning](docs/screenshots/cleaning.png)

## Architecture

```
React + TypeScript (Vite, Tailwind CSS, TanStack Query, Recharts)
        |
        v  /api/v1
FastAPI REST API
        |
        +---- Projects & Datasets API
        +---- Shared Deterministic Analytics Engine
        +---- Profiling & Dashboard Engine
        +---- Cleaning & Versioning Engine
        +---- Formula-Safe Export Service
        +---- Adaption Service ----> Adaption API (qwen4-35b-a3b)
        +---- SQLAlchemy / Alembic -> SQLite
        +---- Local Storage --------> originals/, versions/, temporary/
```

See [docs/architecture.md](docs/architecture.md) for details.

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, React Router, TanStack Query, Recharts, Lucide React, Vitest, React Testing Library
- **Backend**: Python, FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, SQLite, Pandas, NumPy, OpenPyXL, Official `adaption` SDK, Pytest, Ruff
- **CI**: GitHub Actions (`.github/workflows/ci.yml`) running backend lint/migrations/tests and frontend lint/typecheck/tests/build

## Quick Start

### 1. Configure environment

```bash
cp .env.example .env
```

Add `ADAPTION_API_KEY` (and optionally `ADAPTION_MODEL=qwen4-35b-a3b`) to `.env`. Manual analytics work even without an API key.

### 2. Start the backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI documentation: `http://127.0.0.1:8000/docs`

### 3. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and click **Try sample dataset** to explore immediately.

## Testing

```bash
# Backend
cd backend
ruff check app tests
pytest -v

# Optional live Adaption integration test (requires ADAPTION_API_KEY)
RUN_LIVE_ADAPTION_TESTS=1 pytest tests/test_adaption_live.py -v -s

# Frontend
cd frontend
npm run lint
npx tsc --noEmit
npm test
npm run build
```

## Environment Variables

| Variable | Description | Default |
| --- | --- | --- |
| `APP_ENV` | Environment name | `development` |
| `APP_NAME` | Display name | `Rowhouse` |
| `DATABASE_URL` | SQLite connection string | `sqlite:///./rowhouse.db` |
| `STORAGE_DIR` | Local storage root for uploads & versions | `./storage` |
| `MAX_UPLOAD_MB` | Maximum upload file size (MB) | `50` |
| `MAX_DATASET_ROWS` | Maximum rows accepted on import | `100000` |
| `ADAPTION_API_KEY` | Backend-only Adaption API key | *(empty)* |
| `ADAPTION_MODEL` | Hosted Adaption model ID (auto-detected if empty) | *(auto)* |
| `ADAPTION_TIMEOUT_SECONDS` | Request timeout for Adaption calls | `60` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `VITE_API_BASE_URL` | Public API base URL for frontend | `http://localhost:8000/api/v1` |

## Documentation

- [Architecture](docs/architecture.md)
- [REST API Reference](docs/api.md)
- [Adaption Integration](docs/adaption-integration.md)
- [Data Processing & Cleaning](docs/data-processing.md)
- [Local Development](docs/local-development.md)
- [Sample Dataset](docs/sample-dataset.md)

## Known Limitations

- Single-user local workspace: multi-tenant authentication, user accounts, and team permissions are out of scope for this version.
- Designed for datasets up to the configured row/file limits (`MAX_DATASET_ROWS=100000`, `MAX_UPLOAD_MB=50`); version snapshots are stored as UTF-8 CSV files.
- Public deployment requires a persistent disk attached to the backend service for SQLite and `STORAGE_DIR`.
- Adaption features send bounded schema metadata, redacted sample rows, and computed query results to the external Adaption API.

## Deployment

Live frontend: [https://rowhouse-web.onrender.com/](https://rowhouse-web.onrender.com/)

Deployed using the Render Blueprint in [render.yaml](render.yaml). See [docs/deployment.md](docs/deployment.md) for setup details and persistent storage notes (on the Render Free tier, SQLite and uploaded files use ephemeral storage and reset on restart or redeploy).

## Contributing & License

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
