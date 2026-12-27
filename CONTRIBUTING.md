# Contributing to Rowhouse

Thank you for your interest in contributing to Rowhouse.

## Local Setup

See [docs/local-development.md](docs/local-development.md) for complete setup instructions.

1. Fork and clone the repository.
2. Copy `.env.example` to `.env` and configure any optional values. Never commit `.env`.
3. Install backend dependencies in `backend/.venv` and frontend dependencies in `frontend/`.
4. Run backend and frontend test suites before submitting changes.

## Workflow

- Keep changes focused and well-scoped.
- Run linters, type checks, tests, and production builds prior to opening a pull request.
- Do not commit secrets, local databases, private datasets, or temporary build artifacts.
- Ensure all analytics calculations remain deterministic in the backend; AI outputs must be schema-validated before execution.
- Update relevant documentation when changing APIs, schemas, or user-facing workflows.
