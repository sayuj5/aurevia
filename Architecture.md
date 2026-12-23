# Aurevia System Architecture

> **Disclaimer:** Automated triage is a support aid and not a clinical diagnosis.

---

## 1. High-Level Architecture

```mermaid
flowchart LR
    User["User Browser\n(Citizen / Staff / Admin)"] -->|"HTTPS / WSS"| Vercel["Vercel Hobby\nReact 19 + Vite SPA"]
    Vercel -->|"HTTPS REST + WSS\n(VITE_API_BASE_URL)"| Render["Render Free\nFastAPI (aurevia-backend)"]
    Render -->|"SQLAlchemy 2.0 + SSL"| Supabase[("Supabase PostgreSQL 17\nAlembic head 9e4b1c2d3a5f")]
    Render -.->|"Optional POST + X-API-Key\n(Fallback: Rule-Based)"| AIService["Local/Optional AI Service\n(Hugging Face / Whisper)"]
    Render -.->|"Optional Anthropic API\n(Fallback: ₹0 Supportive Guidance)"| Anthropic["External LLM API"]
    Render -.->|"Optional Pub/Sub\n(Default: In-Memory)"| Redis[("Redis")]
```

---

## 2. Frontend Architecture (`src/`)

- **Router & Guards (`src/App.tsx`, `src/components/ProtectedRoute.tsx`):**
  - Public: `/`, `/login` (`PatientLogin.tsx`), `/register` (`PatientRegister.tsx`).
  - Forced password rotation: `/change-password` (`ChangePassword.tsx`).
  - Shared authenticated: `/assessment` (`Assessment.tsx`), `/chat` (`Chat.tsx`).
  - Citizen-only: `/patient/dashboard` (`PatientDashboard.tsx`), `/patient/assessments/:id` (`PatientAssessmentDetail.tsx`), `/journal` (`Journal.tsx`).
  - Staff & Admin (`counselor`, `doctor`, `police`, `admin`): `/dashboard` (`Dashboard.tsx`), `/cases` (`CaseManagement.tsx`), `/cases/:id/report` (`ReportView.tsx`), `/analytics` (`Analytics.tsx`), `/map` (`MapView.tsx`), `/notifications` (`Notifications.tsx`).
  - Admin-only (`admin`): `/admin` (`Admin.tsx`), `/admin/audit-logs` (`AuditLogs.tsx`).
- **State & Networking:** `src/api/client.ts` injects Bearer JWTs from `localStorage` and derives `wss://` WebSocket URLs. `src/store/useStore.ts` (Zustand) hydrates `GET /users/me` and handles `mustChangePassword` redirects; TanStack React Query manages server state.

---

## 3. Backend Architecture (`aurevia-backend/app/`)

- **Entrypoint (`main.py`):** Configures CORS (`CORS_ORIGINS`, `CORS_ORIGIN_REGEX`), `RequestLoggingMiddleware`, `register_exception_handlers`, `/health`, `/ready`, and mounts routers:
  - `auth.py` (`/auth/register`, `/auth/login`, `/auth/change-password`)
  - `users.py` (`/users/me`, `/users`, `/users/staff`, `/users/{id}/role`, `/users/admin-check`)
  - `patient.py` (`/patient/assessments`, `/patient/assessments/{id}`)
  - `assessment.py` (`POST /assessment`)
  - `cases.py` (`/cases`, `/cases/{id}`, `/cases/{id}/assessments`)
  - `alerts.py` (`/alerts`, `/alerts/{id}`)
  - `followups.py` (`/followups`, `/followups/{id}`)
  - `notes.py` (`/cases/{id}/notes`, `/notes/{id}`)
  - `journal.py` (`/journal`, `/journal/{id}`)
  - `chat.py` (`/chat`)
  - `admin.py` (`/admin/overview`, `/admin/staff`, `/admin/staff/{id}`, `/admin/staff/{id}/status`, `/admin/audit-logs`)
  - `websocket.py` (`/api/v1/ws`, `/api/v1/ws/{path_user_id}`)

---

## 4. Authentication, Lifecycle & RBAC (`deps.py`, `auth_service.py`, `security.py`)

- Passwords hashed with `passlib` (`bcrypt`).
- `get_current_user_allow_password_change` decodes JWT (`sub`), loads `User` from DB, and rejects missing or `is_active=False` accounts (`401`).
- `get_current_user` additionally blocks `must_change_password=True` users (`403`) from all routes except `/auth/change-password`.
- `require_role(*allowed_roles)` enforces role boundaries (`citizen`, `counselor`, `doctor`, `police`, `admin`).
- Last-admin demotion/deactivation uses `.with_for_update()` row locking.

---

## 5. Database Entities & Relationships (`models/`)

- **`User`** (`users`): `id`, `email`, `hashed_password`, `role`, `display_name`, `is_active`, `must_change_password`, `created_at`, `updated_at`.
- **`Case`** (`cases`): `user_id` → `users.id`, `assigned_to` → `users.id`, `code`, `district`, `status` (`open | in_review | closed`).
- **`Assessment`** (`assessments`): `case_id` → `cases.id`, `language`, `responses` (JSON), `audio_path`.
- **`RiskAssessment`** (`risk_assessments`): `case_id` → `cases.id`, `assessment_id` → `assessments.id`, `score`, `tier`, `is_crisis`, `attribution` (JSON), `summary`.
- **`Alert`** (`alerts`): `case_id` → `cases.id`, `assessment_id` (unique) → `assessments.id`, `tier`, `status` (`new | acknowledged | resolved`), `acknowledged_by/at`, `resolved_by/at`.
- **`FollowUp`** (`follow_ups`): `case_id` → `cases.id`, `created_by` → `users.id`, `scheduled_for`, `status` (`scheduled | completed | cancelled | missed`), `notes`.
- **`ClinicalNote`** (`clinical_notes`): `case_id` → `cases.id`, `author_id` → `users.id`, `content`.
- **`AuditLog`** (`audit_logs`): `actor_id` → `users.id`, `action`, `target_type`, `target_id`, `details` (sanitized JSON).
- **`JournalEntry`**, **`ChatSession`**, **`ChatMessage`**: Owned strictly by `user_id`.

---

## 6. Assessment, Risk Triage & Chat Fallback

1. **Assessment Lifecycle (`assessment.py`, `scoring_engine.py`):**
   - Calls `AI_SERVICE_URL` if configured (`X-API-Key`); otherwise uses rule-based scoring (`analysis_mode="rule_based"`, `ai_available=False`).
   - Applies crisis-keyword override (`score >= 85`, `tier="critical"`), commits `Case`, `Assessment`, `RiskAssessment`, and deduplicated `Alert` (if `high`/`critical`), and broadcasts `RISK_ESCALATION` to authorized WebSocket recipients.
2. **Chat Provider & ₹0 Fallback (`chat_service.py`, `ai_service.py`):**
   - If `AI_API_KEY` is empty or Anthropic returns `401`/timeout/`5xx`, `get_ai_reply()` returns deterministic supportive guidance labeled `[Automated Supportive Guidance — External AI unavailable]` while preserving `_contains_crisis_language()` (`CRISIS_RESOURCE_MESSAGE`) and persisting `ChatMessage` rows.
   - `get_ai_reply()` keeps a clean interface for future offline local LLM integration.

---

## 7. WebSocket & Security Boundaries (`websocket.py`, `audit_service.py`)

- `verify_token_and_get_user_id` validates JWT, `user.is_active`, and `not user.must_change_password`.
- `RISK_ESCALATION` and private messages are filtered against DB case/session ownership/assignment (`admin`, assigned staff, or owning citizen); defaults to deny on missing IDs or DB errors.
- `audit_service.record_audit_event()` recursively strips sensitive keys (`password`, `token`, `secret`, `api_key`, `content`, `responses`, `audio_path`) and commits atomically with the audited operation.

---

## 8. Deployment Topology & Limitations

- **Topology:** Vercel Hobby (`https://aurevia-ruddy.vercel.app`) → Render Free (`https://aurevia-backend-cpmo.onrender.com`) → Supabase PostgreSQL 17 (Mumbai).
- **Limitations:** Render Free cold starts (~30–60s), single-instance in-memory WebSockets without Redis, placeholder voice text in `Assessment.tsx`, static `monthlyTrend` in `Analytics.tsx`, and missing coordinates in `MapView.tsx`.
