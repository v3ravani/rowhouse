# Local Development

## Prerequisites

- Python 3.12+ (tested on Python 3.14)
- Node.js 20+ and npm

## Environment Setup

Copy `.env.example` to `.env` in the repository root:

```bash
cp .env.example .env
```

Set `ADAPTION_API_KEY` (and optionally `ADAPTION_MODEL=qwen4-35b-a3b`) to enable Adaption-powered features. Manual analytics work without an API key.

## Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API docs: `http://127.0.0.1:8000/docs`

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

App URL: `http://localhost:5173` (Vite proxies `/api` requests to `http://127.0.0.1:8000`).

## Running Tests & Checks

### Backend
```bash
cd backend
ruff check app tests
pytest -v
```

Optional live Adaption verification:
```bash
RUN_LIVE_ADAPTION_TESTS=1 pytest tests/test_adaption_live.py -v -s
```

### Frontend
```bash
cd frontend
npm run lint
npx tsc --noEmit
npm test
npm run build
```

## Troubleshooting

- **Backend unreachable**: Ensure Uvicorn is running on `127.0.0.1:8000` and matches `VITE_API_BASE_URL` / Vite proxy.
- **Adaption shows not configured**: Confirm `ADAPTION_API_KEY` is set in the root `.env` and restart the backend server.
- **SQLite schema mismatch**: Run `alembic upgrade head` inside `backend/`.
