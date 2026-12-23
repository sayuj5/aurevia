# Aurevia

Role-based mental health check-in, distress triage, and clinical case-management platform built for vulnerable populations.

**Team:** Neural.Nexus (Team ID: **123223**) · **Branch:** `develop`

> **Safety & Clinical Disclaimer:** Automated triage is a support aid and not a clinical diagnosis. Aurevia is not a replacement for qualified mental-health professionals or emergency services. A low automated score never guarantees that a person is safe.

---

## 1. Problem Statement & Objectives

- **Problem Statement ID:** 26094 — Ministry of Social Justice and Empowerment (MoSJE), Department of Social Justice and Empowerment (Software / HealthTech)
- **Target Beneficiaries:** Victims of violence/atrocities, witnesses facing intimidation, affected families, and beneficiaries receiving protection and rehabilitation under the Scheduled Castes and Scheduled Tribes (Prevention of Atrocities) Act, 1989.

**Objectives:**
1. Provide a private, multilingual (`en`, `hi`, `bn`) check-in, journaling, and supportive chat portal for citizens/patients.
2. Persist structured risk assessments and flag high/critical distress for rapid human review.
3. Enforce strict role-based isolation across `citizen`, `counselor`, `doctor`, `police`, and `admin` workflows.
4. Maintain an immutable administrative audit trail without logging sensitive clinical content or credentials.

---

## 2. Core Features & Role Workflows

### Patient / Citizen Workflow (`/patient/dashboard`)
- Secure registration and JWT login (`citizen` role only on self-registration).
- Multilingual Check-in (`/assessment` in English, Hindi, Bengali) with immediate display of backend triage score, risk tier, `scoring_note`, crisis guidance, and non-diagnostic disclaimer.
- Assessment History & Detail (`/patient/dashboard`, `/patient/assessments/:id`) scoped strictly to the authenticated patient.
- Private Journal (`/journal`) with mood tracking (`1–10`) and entry management.
- Support Chat (`/chat`) with persisted `ChatSession` history and a ₹0/month deterministic supportive fallback when external AI is unconfigured/unavailable.

### Clinical & Support Staff Workflow (`/dashboard`, `/cases`, `/notifications`)
- **Triage Queue (`/dashboard`):** Assigned case counts, risk-tier breakdowns, crisis indicators, scheduled/overdue follow-ups, and WebSocket live status.
- **Case Management (`/cases`):** Status updates (`open`, `in_review`, `closed`) and case reports.
- **Case Report (`/cases/:id/report`):** Patient assessment history, feature attribution, case alerts, follow-up scheduling/status, and **Clinical Interaction Notes** (restricted to assigned `counselor`, `doctor`, and `admin`; `police` and `citizen` are excluded).
- **Alerts & Escalations (`/notifications`):** View, filter, acknowledge, and resolve `high`/`critical` alerts for authorized cases.

### Administrator Workflow (`/admin`, `/admin/audit-logs`)
- **Operational Overview:** Live counts for total users, active/inactive staff, total/unassigned cases, cases assigned to inactive staff, new alerts, and overdue follow-ups.
- **Staff Lifecycle:** Provision `counselor`, `doctor`, and `police` accounts with one-time cryptographically random temporary passwords and forced password rotation on first login (`/change-password`). Activate/deactivate staff (immediately revoking existing JWTs and WebSockets) with last-admin protection.
- **Case Assignment:** Assign, reassign, and unassign cases to active staff, with clear visibility when a case is held by an inactive staff member.
- **Audit Logs (`/admin/audit-logs`):** Filterable, paginated, append-only audit trail with recursive sanitization of sensitive fields.

---

## 3. System Architecture & Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Zustand, TanStack React Query, Lucide Icons, Recharts.
- **Core Backend (`aurevia-backend/`):** Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Passlib/bcrypt, `python-jose` JWT, `httpx`.
- **Database:** PostgreSQL 17 (Supabase Mumbai, production) / SQLite (local development & isolated tests).
- **Optional AI Inference (`ai-service/`):** Separate local FastAPI service (Hugging Face DistilBERT, Sentence Transformers, Whisper Tiny) — not deployed on Render Free.

See [Architecture.md](Architecture.md) for full diagrams, routes, models, and security boundaries.

---

## 4. AI & Assessment Methodology

Aurevia clearly separates three modes:
1. **Rule-Based Assessment (Active Default when `AI_INFERENCE_REQUIRED=false`):** `POST /assessment` applies weighted keyword/heuristic triage (`scoring_engine.py`) with a crisis-keyword override (`score >= 85`, `tier = critical`) and labels responses as `analysis_mode: "rule_based"`, `ai_available: false`.
2. **Optional External / Local AI Providers:**
   - `/assessment` can call a self-hosted `ai-service` (`AI_SERVICE_URL` + `X-API-Key`).
   - `/chat` optionally calls Anthropic Messages API (`AI_API_KEY`); if unconfigured or returning an error (`401`, timeout, `5xx`), `/chat` transparently falls back to deterministic supportive guidance (`[Automated Supportive Guidance — External AI unavailable]`) while preserving crisis detection (`14416` / `112`).
3. **Future Offline LLM Integration:** Planned as a future enhancement behind `ai_service.py`.

---

## 5. Privacy, Security & Multilingual Support

- **Database-Backed Auth:** Every HTTP and WebSocket request validates `is_active` and `must_change_password` from the database.
- **Strict Data Isolation:** Citizens access only their own assessments/journals/chat sessions; `counselor`/`doctor`/`police` access only assigned cases; `police` cannot access clinical notes.
- **Multilingual UI:** Check-in interface supports English (`en`), Hindi (`hi`), and Bengali (`bn`); crisis keyword detection covers English, Hindi, Hinglish, and Bengali.

---

## 6. Screenshots & Assets

- Application brand mark: `public/aurevia-logo.png` *(no captured UI screenshot PNGs are stored in the repository)*.

---

## 7. Project Directory Structure

```text
aurevia/
├── src/                        # React 19 + TypeScript frontend
│   ├── api/                    # Typed API clients (client, patient, cases, staffWorkflow, admin)
│   ├── components/             # AppShell, ProtectedRoute, TideLine, VoiceRecorder, UI primitives
│   ├── hooks/                  # useTriageWebSocket
│   ├── pages/                  # Patient, Staff, Clinical, and Admin views
│   └── store/                  # Zustand auth/session/case store
├── aurevia-backend/            # FastAPI core backend
│   ├── alembic/versions/       # 5 Alembic migrations through 9e4b1c2d3a5f (head)
│   └── app/                    # api/, core/, db/, middleware/, models/, schemas/, services/, tests/
├── ai-service/                 # Optional local HF/Whisper inference service (not deployed on Free tier)
├── docs/                       # Deployment, model setup, and safety guides
├── render.yaml                 # Render Free backend blueprint
├── vercel.json                 # Vercel SPA rewrite configuration
├── README.md
├── Architecture.md
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
└── LICENSE.md
```

---

## 8. Prerequisites & Local Installation

**Prerequisites:** Node.js 20+, Python 3.12, Git.

### Backend Setup (`aurevia-backend/`)
```powershell
cd aurevia-backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend Setup (Repository Root)
```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

---

## 9. Environment Variable Reference (Placeholders Only)

### Frontend (`.env` / Vercel)
| Variable | Purpose | Example / Production |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Core FastAPI backend URL (no trailing slash) | `http://localhost:8000` / `https://aurevia-backend-cpmo.onrender.com` |
| `VITE_WS_BASE_URL` | Optional WebSocket URL (derived automatically if omitted) | `wss://aurevia-backend-cpmo.onrender.com` |
| `VITE_DEMO_MODE` | Enables static demo data (`false` in production) | `false` |

### Backend (`aurevia-backend/.env` / Render)
| Variable | Purpose |
| :--- | :--- |
| `ENVIRONMENT` | `development` or `production` |
| `DEBUG` | `true` (dev) or `false` (prod) |
| `DATABASE_URL` | SQLite (`sqlite:///./aurevia.db`) or PostgreSQL (`postgresql://...`) |
| `SECRET_KEY` | JWT signing key (`>= 32` random characters in production) |
| `CORS_ORIGINS` | Comma-separated allowed origins (no `*` in production) |
| `CORS_ORIGIN_REGEX` | Optional regex for preview origins |
| `AI_INFERENCE_REQUIRED` | `false` for rule-based triage fallback |
| `AI_SERVICE_URL` / `AI_SERVICE_API_KEY` | Optional external/local AI triage service |
| `AI_API_KEY` | Optional Anthropic key for `/chat` (uses ₹0 fallback if unset) |
| `REDIS_URL` | Optional Redis pub/sub URL (single-instance in-memory if blank) |

---

## 10. Testing & Development Commands

```powershell
# Backend tests (isolated in-memory SQLite)
cd aurevia-backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend checks
npm run lint
npm run build
```

---

## 11. Deployment Architecture

| Layer | Platform | URL / Notes |
| :--- | :--- | :--- |
| **Frontend** | Vercel Hobby | `https://aurevia-ruddy.vercel.app` (track `develop`) |
| **Backend** | Render Free | `https://aurevia-backend-cpmo.onrender.com` (`aurevia-backend/`, `/ready`) |
| **Database** | Supabase Free | PostgreSQL 17 (Mumbai `ap-south-1`, Alembic head `9e4b1c2d3a5f`) |
| **AI Service** | Local / Optional | Not deployed on Render Free |

---

## 12. Known Limitations & Future Roadmap

- Voice mode in `Assessment.tsx` currently submits placeholder text rather than live transcribed audio.
- `Analytics.tsx` `monthlyTrend` is static and `MapView.tsx` lacks geospatial coordinates.
- `Notifications.tsx` refreshes via REST (`GET /alerts`) rather than live WebSocket alert pushes.
- Render Free has ~30–60s cold starts; Redis is disabled (in-memory WebSocket only).
- **Future Roadmap:** Live browser E2E suite, audio transcription upload to private object storage, offline local LLM chat integration, and real-time alert push. See [ROADMAP.md](ROADMAP.md).

---

## 13. Team Members & Responsibilities — Neural.Nexus (Team ID: 123223)

- **Sayuj — Project Lead / AI & ML / Database:** Overall project coordination, AI/ML architecture, database design and management, audio AI integration, object storage, and notifications.
- **Swastika — Backend & Authentication Security:** Backend development, authentication, and security implementation.
- **Bhumika — Backend & Frontend Development:** Backend development, authentication/security collaboration, and frontend implementation and integration.
- **Shinjini — Frontend Development:** Frontend implementation and user interface/workflow development.
- **Ranak — Messaging, Cache & Notifications:** Messaging infrastructure, caching, and notification systems.
- **Raina — Quality Assurance & Release Engineering:** Functional testing, regression testing, test documentation, cross-role workflow verification, release readiness validation, and documentation quality assurance.

---

## 14. Contributing & License

- See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Licensed under the **MIT License**. See [LICENSE.md](LICENSE.md).
