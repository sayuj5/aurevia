# Contributing to Aurevia

Thank you for contributing to **Aurevia** (Team **Neural.Nexus**, Team ID **123223**).

## Prerequisites

- **Node.js** 20+ and `npm`
- **Python** 3.12 (`aurevia-backend/` and optional `ai-service/`)
- **Git**

## Repository & Branching Strategy

- `main` — Baseline / stable reference
- `develop` — Active integration and release branch (target all Pull Requests here)
- `feature/<name>`, `bugfix/<name>`, `docs/<name>` — Short-lived working branches off `develop`

## Local Setup

1. Clone `https://github.com/sayuj5/aurevia.git` and check out `develop`.
2. **Frontend (root):**
   ```powershell
   npm install
   Copy-Item .env.example .env
   npm run dev
   ```
3. **Backend (`aurevia-backend/`):**
   ```powershell
   cd aurevia-backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   Copy-Item .env.example .env
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```

## Coding Conventions

- **Frontend (`src/`):** TypeScript strict mode, React 19 functional components, Tailwind CSS, Zustand (`useStore.ts`), and TanStack React Query. Never hardcode backend URLs; use `apiFetch` in `src/api/client.ts`. Run `npm run lint` (`oxlint`) and `npm run build` (`tsc -b && vite build`).
- **Backend (`aurevia-backend/`):** FastAPI routers, Pydantic v2 schemas, SQLAlchemy 2.0 ORM models, and centralized JWT/RBAC dependencies (`app/api/deps.py`). Never trust client-supplied `user_id`, `role`, or `author_id`.

## Testing Requirements

- Run the full backend test suite before opening a PR:
  ```powershell
  cd aurevia-backend
  .\.venv\Scripts\python.exe -m pytest -q
  ```
- Tests must use isolated in-memory SQLite fixtures (`conftest.py`) and mock external providers. Never run tests against production Supabase.
- Add regression tests for any new endpoint, authorization rule, or bug fix.

## Database Migration Rules

- All schema changes must go through Alembic (`aurevia-backend/alembic/versions/`).
- Verify both `alembic upgrade head` and `alembic downgrade -1` against a disposable local database before submitting a PR.
- Never modify already-applied production migrations.

## Pull Request & Commit Conventions

- Target `develop` with focused, single-purpose PRs.
- Use Conventional Commits where practical (e.g., `feat(backend): ...`, `fix(frontend): ...`, `docs: ...`).
- Update `README.md` or `Architecture.md` when changing routes, models, or environment variables.

## Security & Privacy Requirements

- Never commit `.env`, credentials, API keys, JWTs, `.db` files, `.dump` backups, or audio recordings.
- Never log clinical note content, assessment answers, or passwords; use `audit_service.py` for sanitized audit events.
- Never present automated triage scores or fallback chat guidance as a clinical diagnosis.
