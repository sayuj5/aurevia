# Aurevia

**Role-based mental health check-in, risk triage, and clinical case-management platform for vulnerable populations.**

Built by **Team Neural.Nexus** (Team ID: **123223**) for **Smart India Hackathon (SIH) — Problem Statement 26094** (Ministry of Social Justice and Empowerment, Software / HealthTech).

> **Clinical & Safety Disclaimer:** Automated triage and supportive chat guidance are decision-support aids and are **not** a clinical diagnosis or a substitute for qualified mental-health professionals or emergency services. A low automated triage score never guarantees that an individual is safe.

---

## 1. Project Introduction

Aurevia addresses mental health monitoring, structured distress triage, and coordinated case follow-up for vulnerable individuals—including survivors of violence and atrocities, witnesses facing intimidation, affected families, and beneficiaries receiving protection and rehabilitation under the Scheduled Castes and Scheduled Tribes (Prevention of Atrocities) Act, 1989.

### What Aurevia Provides
- **For Citizens / Patients:** A private, multilingual (`English`, `Hindi`, `Bengali`) check-in flow, personal assessment history, private mood journaling, and a supportive chat companion.
- **For Clinical & Support Staff (`counselor`, `doctor`, `police`):** Assignment-scoped case queues, patient assessment history, alert management (`new` → `acknowledged` → `resolved`), follow-up scheduling, and role-restricted clinical interaction notes.
- **For Administrators (`admin`):** Operational overview metrics, secure staff account provisioning with forced first-login password rotation, account activation/deactivation with immediate JWT/WebSocket revocation, case assignment, and an immutable administrative audit log.

---

## 2. Project Highlights

### Implemented Capabilities
- **Patient Assessment & History:** Structured multi-step check-in (`POST /assessment`), personal history (`GET /patient/assessments`), and individual assessment detail views (`/patient/assessments/:id`).
- **Rule-Based Risk Triage:** Weighted keyword and heuristic triage (`scoring_engine.py`) with crisis-language detection and a mandatory crisis override (`score >= 85`, `tier = "critical"`).
- **Patient Dashboard & Private Journal:** Dedicated `/patient/dashboard` with latest triage summary, history list, crisis resources (`14416` / `112`), and private CRUD journaling (`/journal`).
- **Clinical Staff Dashboard & Case Management:** Assignment-scoped triage queue (`/dashboard`), case status updates (`open`, `in_review`, `closed`), and full case triage reports (`/cases/:id/report`).
- **Alerts & Follow-ups:** Automatic deduplicated `Alert` generation on `high`/`critical` assessments, alert lifecycle transitions (`/alerts`), and follow-up scheduling/tracking (`/followups`).
- **Clinical Interaction Notes:** Case-linked clinical notes (`/cases/{id}/notes`, `/notes/{id}`) accessible strictly to assigned `counselor`, `doctor`, and `admin` roles (`police` and `citizen` excluded with `403`).
- **Admin Overview & Staff Lifecycle:** Live DB operational metrics (`/admin/overview`), staff provisioning (`POST /admin/staff`) with one-time temporary passwords, forced rotation (`/auth/change-password`), and activation/deactivation (`/admin/staff/{id}/status`) with last-admin protection.
- **Support Chat & Fallback Architecture:** Authenticated `ChatSession` persistence (`/chat`) integrating Anthropic Messages API when `AI_API_KEY` is configured, paired with a deterministic supportive fallback when unconfigured or unreachable.
- **Audit Logging:** Append-only `AuditLog` (`GET /admin/audit-logs`) with recursive sanitization of passwords, tokens, API keys, raw assessment answers, and clinical note content.
- **Optional / Local AI Service (`ai-service/`):** Separate local FastAPI service for Hugging Face DistilBERT sentiment, Sentence Transformers embeddings, and Whisper Tiny transcription (kept local/optional and not deployed on the Render Free tier).

### Planned or Incomplete Features
- Voice assessment currently submits placeholder text (`Voice response recorded`) rather than uploading live audio for transcription in the deployed web workflow.
- `Analytics.tsx` uses a static `monthlyTrend` dataset, and `MapView.tsx` has no persisted geospatial coordinates (`lat`/`lng`).
- `Notifications.tsx` refreshes alerts via REST (`GET /alerts`) rather than live WebSocket alert pushes.
- Automated headless browser end-to-end tests and offline local LLM chat inference are planned for future iterations.

---

## 3. Technology Stack

| Layer | Technologies Used in Repository |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS 4, Zustand, TanStack React Query, React Router 7, Recharts, Leaflet, Lucide Icons |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, HTTPX, Pytest |
| **Database & Migrations** | SQLAlchemy 2.0, Alembic (`5` migrations through `9e4b1c2d3a5f`), PostgreSQL 17 (`psycopg2-binary`), SQLite (local dev & isolated test fixtures) |
| **Auth & Security** | `python-jose` (HS256 JWT), `passlib` + `bcrypt`, centralized DB-backed `is_active` & `must_change_password` checks, recursive audit sanitization |
| **Optional AI Service (`ai-service/`)** | FastAPI, PyTorch CPU, Hugging Face Transformers (`distilbert-base-uncased-finetuned-sst-2-english`, `openai/whisper-tiny`), Sentence Transformers (`all-MiniLM-L6-v2`), SoundFile, optional S3/MinIO storage |
| **Deployment & Hosting** | Vercel Hobby (Frontend SPA), Render Free (Main FastAPI Backend), Supabase Free (PostgreSQL 17, Mumbai `ap-south-1`), Optional Redis Pub/Sub |

---

## 4. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Users["Users"]
        Citizen["Patient / Citizen"]
        Staff["Clinical Staff (Counselor, Doctor, Police)"]
        Admin["Administrator"]
    end

    subgraph Frontend["Frontend — Vercel Hobby"]
        ReactApp["React 19 + TypeScript SPA\n(Vite + Zustand + React Query)"]
    end

    subgraph Backend["Main Backend — Render Free (FastAPI)"]
        APIGateway["FastAPI Routers & CORS Middleware"]
        AuthRBAC["JWT Auth, DB Active Check & RBAC\n(deps.py / websocket.py)"]
        AssessmentSvc["Assessment & Rule-Based Risk Triage\n(assessment.py / scoring_engine.py)"]
        ClinicalSvc["Cases, Alerts, Follow-ups & Clinical Notes\n(cases.py / alerts.py / followups.py / notes.py)"]
        ChatSvc["Chat Service & Supportive Fallback\n(chat_service.py / ai_service.py)"]
        AdminSvc["Staff Lifecycle, Overview & Audit Logger\n(admin.py / audit_service.py)"]
    end

    subgraph Data["Managed Data Layer — Supabase"]
        Postgres[("Supabase PostgreSQL 17\nManaged via Alembic")]
    end

    subgraph OptionalExternal["Optional / Not Part of Standard Free Production"]
        LocalAI["Optional Local AI Service (ai-service)\nHF DistilBERT, MiniLM, Whisper Tiny"]
        Anthropic["Optional External LLM\nAnthropic Messages API (AI_API_KEY)"]
        Redis[("Optional Redis\n(Default: In-Memory WebSocket)")]
    end

    Citizen -->|"HTTPS / WSS"| ReactApp
    Staff -->|"HTTPS / WSS"| ReactApp
    Admin -->|"HTTPS / WSS"| ReactApp

    ReactApp -->|"HTTPS REST + WSS"| APIGateway
    APIGateway --> AuthRBAC
    AuthRBAC --> AssessmentSvc
    AuthRBAC --> ClinicalSvc
    AuthRBAC --> ChatSvc
    AuthRBAC --> AdminSvc

    AssessmentSvc --> Postgres
    ClinicalSvc --> Postgres
    ChatSvc --> Postgres
    AdminSvc --> Postgres

    AssessmentSvc -.->|"Optional POST + X-API-Key\n(Default: Rule-Based Triage)"| LocalAI
    ChatSvc -.->|"Optional HTTPS\n(Fallback: Deterministic Guidance)"| Anthropic
    APIGateway -.->|"Optional Pub/Sub"| Redis
```

---

## 5. Application Request & Data-Flow Diagram

```mermaid
sequenceDiagram
    actor U as Authenticated User
    participant FE as React SPA (Vercel)
    participant API as FastAPI Route & Deps (Render)
    participant DB as PostgreSQL (Supabase)

    U->>FE: Perform action in UI
    FE->>API: HTTPS request with Authorization Bearer JWT
    API->>API: Verify JWT signature and expiration
    API->>DB: Load User by sub (verify exists, is_active, must_change_password)
    alt Token invalid or user inactive
        API-->>FE: 401 Unauthorized
        FE-->>U: Clear session and redirect to /login
    else must_change_password is true
        API-->>FE: 403 Forbidden (Password change required)
        FE-->>U: Redirect to /change-password
    else Role or case ownership check fails
        API-->>FE: 403 Forbidden
        FE-->>U: Show safe permission error
    else Authorized
        API->>DB: Execute domain query or atomic transaction + AuditLog
        DB-->>API: Committed record(s)
        API-->>FE: 200 / 201 JSON response
        FE-->>U: Update React Query cache and UI
    end
```

---

## 6. Assessment and Risk-Triage Workflow

> **Important:** The currently deployed assessment workflow uses **rule-based keyword and heuristic triage** (`AI_INFERENCE_REQUIRED=false`). It is a decision-support triage mechanism, **not** an ML clinical diagnosis.

```mermaid
flowchart TD
    Start(["Patient opens /assessment"]) --> Consent["Accept privacy notice and choose mode (en, hi, bn)"]
    Consent --> Answers["Answer 3 check-in questions + optional urgent note"]
    Answers --> Submit["POST /assessment (authenticated)"]
    Submit --> ModeCheck{"AI_SERVICE_URL configured?"}

    ModeCheck -->|"No (Standard Render Free)"| RuleScore["Rule-based keyword & heuristic scoring\n(analysis_mode = rule_based, ai_available = false)"]
    ModeCheck -->|"Yes (Optional local AI)"| AICall["Call ai-service /api/v1/nlp/analyze"]
    AICall -->|"Success"| Fusion["Weighted score calculation"]
    AICall -->|"Unavailable & AI_INFERENCE_REQUIRED=false"| RuleScore

    RuleScore --> Fusion
    Fusion --> CrisisCheck{"Crisis keywords detected?"}
    CrisisCheck -->|"Yes"| Override["Crisis Override: score >= 85, tier = critical, is_crisis = true"]
    CrisisCheck -->|"No"| TierMap["Assign tier: low (<40), moderate (<65), high (<85), critical (>=85)"]

    Override --> Persist["Persist Case, Assessment, RiskAssessment (+ Alert if high/critical)"]
    TierMap --> Persist

    Persist --> PatientResult["Return score, tier, scoring_note & non-diagnostic disclaimer to Patient"]
    Persist --> StaffReview["Visible to Admin & Assigned Clinical Staff via /dashboard and /cases/:id/report"]
```

---

## 7. Role-Based Workflow Diagram

```mermaid
flowchart LR
    subgraph CitizenRole["Citizen / Patient"]
        C1["/patient/dashboard (History & Latest Risk)"]
        C2["/assessment (New Check-in)"]
        C3["/patient/assessments/:id (Own Details)"]
        C4["/journal (Private Entries)"]
        C5["/chat (Support Chat)"]
    end

    subgraph StaffRole["Clinical Staff (Counselor, Doctor, Police)"]
        S1["/dashboard (Assigned Case Queue)"]
        S2["/cases (Status Updates)"]
        S3["/cases/:id/report (Assessment History, Alerts & Follow-ups)"]
        S4["/notifications (Acknowledge & Resolve Alerts)"]
        S5["Clinical Notes (Counselor & Doctor ONLY; Police blocked 403)"]
    end

    subgraph AdminRole["Administrator"]
        A1["/admin (Operational Overview & Staff Lifecycle)"]
        A2["/admin/audit-logs (Sanitized Audit Trail)"]
        A3["/cases (Assign / Reassign / Unassign Active Staff)"]
        A4["Global Case, Alert, Follow-up & Note Oversight"]
    end

    CitizenRole -.->|"403 Blocked on Staff/Admin APIs"| StaffRole
    StaffRole -.->|"403 Blocked on Admin APIs"| AdminRole
```

---

## 8. Database Architecture

Aurevia uses PostgreSQL 17 in production (Supabase) and SQLite for local development/tests, managed by Alembic (`ad438a8f089d` → `5bad7814ab33` → `29eebd836de8` → `7c3a9f1b2e4d` → `9e4b1c2d3a5f`). The `alembic_version` table tracks the active schema revision.

```mermaid
erDiagram
    users ||--o{ cases : "owns (user_id)"
    users ||--o{ cases : "assigned_to"
    users ||--o{ journal_entries : "writes"
    users ||--o{ chat_sessions : "owns"
    users ||--o{ clinical_notes : "authors"
    users ||--o{ follow_ups : "creates (created_by)"
    users ||--o{ audit_logs : "performs (actor_id)"

    cases ||--o{ assessments : "contains"
    cases ||--o{ risk_assessments : "tracks"
    cases ||--o{ alerts : "triggers"
    cases ||--o{ follow_ups : "schedules"
    cases ||--o{ clinical_notes : "records"

    assessments ||--o| risk_assessments : "evaluated_by"
    assessments ||--o| alerts : "generates"
    chat_sessions ||--o{ chat_messages : "contains"
```

| Table | Purpose |
| :--- | :--- |
| `users` | Accounts, roles (`citizen`, `counselor`, `doctor`, `police`, `admin`), `is_active`, `must_change_password` |
| `cases` | Anonymized case code (`AV-xxxx`), status (`open`, `in_review`, `closed`), owner (`user_id`), and `assigned_to` |
| `assessments` | Submitted check-in `responses` JSON and language per case |
| `risk_assessments` | Triage `score`, `tier`, `is_crisis`, `attribution` JSON, and `summary` (`scoring_note`) |
| `alerts` | High/critical risk alerts with `new` → `acknowledged` → `resolved` lifecycle and unique `assessment_id` |
| `follow_ups` | Scheduled follow-ups (`scheduled`, `completed`, `cancelled`, `missed`) and creator tracking |
| `clinical_notes` | Internal clinical notes restricted to `counselor`, `doctor`, and `admin` |
| `chat_sessions` / `chat_messages` | Authenticated support chat sessions and turn-by-turn messages |
| `journal_entries` | Private citizen journal entries with optional mood score (`1–10`) |
| `audit_logs` | Append-only, privacy-sanitized administrative and clinical event log |
| `alembic_version` | Schema migration version tracking (`9e4b1c2d3a5f` head) |

---

## 9. Security Architecture

- **JWT & Database-Backed Session Enforcement:** Every protected HTTP and WebSocket request verifies the Bearer JWT (`HS256`) and loads the `User` row from the database to enforce `is_active=True` and `must_change_password=False`. Deactivating a staff user immediately invalidates existing JWTs and WebSocket connections.
- **Role-Based & Ownership Authorization:** `require_role(...)` and `_assert_case_access(...)` enforce strict boundaries: citizens access only their own data; `counselor`/`doctor`/`police` access only assigned cases; `police` and `citizen` are blocked (`403`) from clinical notes; only `admin` can provision staff, assign cases, or read audit logs.
- **Last-Admin Concurrency Protection:** `PATCH /users/{id}/role` and `PATCH /admin/staff/{id}/status` use `.with_for_update()` row locking to prevent concurrent deactivation or demotion of the last active administrator.
- **Password Security & Forced Rotation:** Passwords use `passlib` (`bcrypt`). Staff provisioning generates a 16-character `secrets` temporary password shown once and forces rotation via `POST /auth/change-password`.
- **Audit Logging & Sanitization:** `audit_service.py` recursively strips forbidden keys (`password`, `hashed_password`, `temporary_password`, `token`, `secret`, `api_key`, `content`, `responses`, `audio_path`) before writing atomic `AuditLog` entries.
- **CORS & Production Guards:** `config.py` rejects SQLite URLs, short/default `SECRET_KEY`, empty `CORS_ORIGINS`, and wildcard `*` when `ENVIRONMENT=production`.

**Honest Security Limitations:**
- Rotating a password via `/auth/change-password` invalidates the old password immediately, but previously issued non-expired JWTs remain valid until their `exp` window (default 60 minutes) because no `token_version` claim is implemented.
- FastAPI `/docs`, `/redoc`, and `/openapi.json` remain accessible in production (`app/main.py`).

---

## 10. Deployment Architecture

| Component | Platform | Role & Free-Tier Constraints |
| :--- | :--- | :--- |
| **Frontend** | Vercel Hobby | Hosts the React SPA (`dist/`) with `vercel.json` SPA rewrites |
| **Backend** | Render Free | Hosts FastAPI (`aurevia-backend/`); subject to ~30–60s cold starts and 512 MB RAM; Redis disabled (in-memory WebSockets on a single instance) |
| **Database** | Supabase Free | Managed PostgreSQL 17 (Mumbai `ap-south-1`, Session Pooler + SSL); free tier lacks automated PITR and may pause after inactivity |
| **AI Service** | Local / Optional | `ai-service/` runs locally when needed; not deployed on Render Free |

---

## 11. Repository Structure

```text
aurevia/
├── src/                        # React 19 + TypeScript frontend
│   ├── api/                    # Typed API clients (client, patient, cases, staffWorkflow, admin)
│   ├── components/             # AppShell, ProtectedRoute, TideLine, VoiceRecorder, UI components
│   ├── data/                   # Demo-mode fixtures and CaseRecord types
│   ├── hooks/                  # WebSocket hook (useTriageWebSocket)
│   ├── pages/                  # Patient, Clinical Staff, and Admin views
│   └── store/                  # Zustand auth & case state
├── aurevia-backend/            # Core FastAPI backend
│   ├── alembic/versions/       # Alembic migrations through 9e4b1c2d3a5f (head)
│   └── app/                    # api/, cache/, core/, db/, middleware/, models/, schemas/, services/, tests/
├── ai-service/                 # Optional local Hugging Face / Whisper inference microservice
├── docs/                       # Deployment, model setup, rubric, and safety documentation
├── render.yaml                 # Render Free backend blueprint
├── vercel.json                 # Vercel SPA rewrite rules
├── Architecture.md             # Detailed technical architecture reference
├── CONTRIBUTING.md             # Contributor workflow and standards
├── CODE_OF_CONDUCT.md          # Community & privacy code of conduct
└── LICENSE.md                  # MIT License
```

---

## 12. Local Setup and Development

### Prerequisites
- **Node.js** 20+ and `npm`
- **Python** 3.12
- **Git**

### 1. Backend Setup (`aurevia-backend/`)
```powershell
cd aurevia-backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend Setup (Repository Root)
```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

### 3. Running Tests & Quality Checks
```powershell
# Backend test suite (isolated in-memory SQLite)
cd aurevia-backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend TypeScript, production build, and lint
npm run build
npm run lint
```

### 4. Optional Local AI Service (`ai-service/`)
Only needed if running local Hugging Face DistilBERT, Sentence Transformers, and Whisper Tiny inference (see [MODEL_SETUP.md](MODEL_SETUP.md) and [docs/AI_MODEL_SETUP.md](docs/AI_MODEL_SETUP.md)):
```powershell
cd ai-service
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
```

---

## 13. Environment Variables

### Frontend (`.env` / Vercel)
| Variable | Purpose | Example Placeholder |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Base URL of the FastAPI backend (no trailing slash) | `http://localhost:8000` |
| `VITE_WS_BASE_URL` | Optional explicit WebSocket URL (derived from `VITE_API_BASE_URL` if omitted) | `wss://your-backend.onrender.com` |
| `VITE_DEMO_MODE` | Enables static demo fixtures (`false` in production) | `false` |

### Backend (`aurevia-backend/.env` / Render)
| Variable | Purpose | Example Placeholder |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Runtime environment (`development` or `production`) | `development` |
| `DEBUG` | Enables debug logging (`false` in production) | `true` |
| `DATABASE_URL` | SQLAlchemy database URL (PostgreSQL required in production) | `postgresql://user:pass@host:5432/dbname` |
| `SECRET_KEY` | JWT signing secret (`>= 32` characters in production) | `replace-with-32-char-random-secret` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173` |
| `CORS_ORIGIN_REGEX` | Optional regex for preview deployment origins | *(empty)* |
| `AI_INFERENCE_REQUIRED` | If `false`, `/assessment` uses rule-based triage when AI is unavailable | `false` |
| `AI_SERVICE_URL` | Optional URL for self-hosted `ai-service` | `http://localhost:8001` |
| `AI_SERVICE_API_KEY` | Shared `X-API-Key` for `ai-service` authentication | *(empty)* |
| `AI_API_KEY` | Optional Anthropic API key for `/chat` | *(empty)* |
| `REDIS_URL` | Optional Redis pub/sub URL for multi-worker WebSockets | *(empty)* |

---

## 14. Current Limitations and Roadmap

### Current Limitations
- Assessment triage in standard Free-tier deployment is **rule-based**, not ML-based clinical diagnosis.
- Voice mode in `Assessment.tsx` submits placeholder text rather than live transcribed audio.
- `Notifications.tsx` uses REST polling/refetch (`GET /alerts`) rather than live WebSocket alert pushes.
- `Analytics.tsx` `monthlyTrend` is static, and `MapView.tsx` has no persisted `lat`/`lng` coordinates.
- Render Free introduces cold starts (~30–60s) and single-instance in-memory WebSockets without Redis.

### Future Roadmap
- Deployable audio upload & Whisper transcription pipeline backed by private S3-compatible object storage.
- Live WebSocket alert streaming to `Notifications.tsx` and real monthly analytics aggregation.
- Optional offline local LLM integration behind `ai_service.py`.
- Automated browser end-to-end test suite (Playwright) and token-versioned JWT revocation.

See [ROADMAP.md](ROADMAP.md) for additional milestones.

---

## 15. Team — Neural.Nexus (Team ID: 123223)

| Member | Responsibility |
| :--- | :--- |
| Sayuj | Project Lead, AI/ML and Database |
| Swastika | Backend and Authentication Security |
| Bhumika | Backend and Frontend Development |
| Shinjini | Frontend Development |
| Ranak | Messaging, Cache and Notifications |
| Raina | Quality Assurance and Release Engineering |

---

## 16. License and Acknowledgements

- **License:** MIT License (`Copyright (c) 2026 Aurevia`). See [LICENSE.md](LICENSE.md).
- **Acknowledgements:** Built for Smart India Hackathon (SIH) Problem Statement 26094 (Ministry of Social Justice and Empowerment), utilizing FastAPI, React, SQLAlchemy, Alembic, Supabase, Render, Vercel, and Hugging Face open-source tooling.
