# Krikbuzz Live — System Architecture

This document defines the technical architecture, data model, cricket scoring engine, reliability guarantees, and security boundaries for **Krikbuzz Live**.

---

## 1. System Architecture Diagram

```mermaid
flowchart LR
    subgraph Client["Browser Client (Static Hosting / HTTPS)"]
        UI["React + TypeScript + Tailwind + Framer Motion"]
        TQ["TanStack Query (REST Cache)"]
        ZS["Zustand Store (Live State & lastSeq)"]
        WSC["WebSocket Client (Heartbeat & Reconnect)"]
        UI --> TQ
        UI --> ZS
        WSC --> ZS
    end

    subgraph Backend["Always-On Backend (FastAPI + Uvicorn / HTTPS & WSS)"]
        API["REST API Router & Pydantic Validation"]
        AUTH["Auth & RBAC (JWT + Argon2id)"]
        RL["Rate Limiter (Chat, Auth, Ask)"]
        WSM["Native WebSocket Manager (50+ Clients)"]
        SCORE["Transactional Cricket Scoring Engine"]
        SIM["Match Simulator Task (Single-Instance Lock)"]
        AIW["Background AI Worker (PostgreSQL Outbox)"]
        AIA["Provider-Independent AI Adapter"]

        API --> AUTH
        API --> RL
        API --> SCORE
        SIM --> SCORE
        SCORE --> WSM
        SCORE --> AIW
        AIW --> AIA
        AIW --> WSM
        API --> AIA
    end

    subgraph Data["Managed PostgreSQL"]
        DB[("users, matches, innings, balls,\nmatch_state, predictions,\nchat_messages, commentaries")]
    end

    subgraph AI["AI Runtime (Zero-Cost / Local or Free Tier)"]
        LLM["Ollama / Free-Tier LLM Provider"]
    end

    TQ -->|"HTTPS REST"| API
    WSC <-->|"WSS /ws?matchId=...&since=..."| WSM
    API --> DB
    SCORE --> DB
    WSM -->|"Replay Query (seq > since)"| DB
    SIM -->|"Lease & Heartbeat"| DB
    AIW --> DB
    AIA -->|"Timeout + Retry"| LLM
```

---

## 2. Frontend & Backend Responsibilities

### Frontend (React, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand, Framer Motion)
- **TanStack Query**: Manages initial REST fetches (`GET /api/matches`, `GET /api/matches/:id/balls?since=...`, `GET /api/matches/:id/leaderboard`) and mutations (`signup`, `login`, `predictions`, `chat`, `ask`, `simulate`). Handles request caching, loading states, and error surfacing.
- **Zustand**: Holds real-time match state (current innings summary, ordered ball feed, live commentary, live chat messages, connection status, and `lastSeq` per match). Performs duplicate-safe insertion keyed by `(match_id, seq)`.
- **WebSocket Client**: Connects anonymously (read-only) to `/ws?matchId=<id>&since=<lastSeq>`, responds to heartbeats, and reconnects with exponential backoff + jitter on disconnect. JWTs are never sent in WebSocket query parameters.
- **Framer Motion**: Animates scoreboard transitions, wicket/boundary highlights, and live feed updates without blocking render performance.

### Backend (Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, Native WebSockets)
- **Single-Service Architecture**: Runs as a single always-on Uvicorn process (async `asyncio` event loop) serving both REST endpoints and native WebSockets, avoiding microservices, Kubernetes, or premature distributed complexity.
- **Pydantic**: Enforces strict input validation, type coercion, and response serialization at API boundaries.
- **SQLAlchemy + Alembic**: Async ORM/Core persistence with PostgreSQL and versioned schema migrations.
- **Native WebSocket Manager**: Maintains per-match subscriber sets in memory (capable of 50+ concurrent clients), handles gapless replay-to-live handoff, and fans out ball, commentary, and chat events.
- **Background AI Worker**: Polls/claims durable commentary jobs from PostgreSQL (`commentaries` outbox) inside the backend event loop so commentary generation survives restarts and never blocks scoring or WebSocket delivery.
- **Simulator Coordinator**: Runs as a background `asyncio` task owned by the backend process with a PostgreSQL-backed lease so only one simulator instance runs per match, independent of connected browser clients.

---

## 3. REST & WebSocket Communication

| Channel | Purpose | Behavior |
| :--- | :--- | :--- |
| **REST (`HTTPS`)** | Authentication, match listing, historical ball catch-up, predictions, leaderboard, chat submission, Ask the Match, simulator control | Stateless request/response with JWT Bearer auth where required. |
| **WebSocket (`WSS`)** | Read-only real-time ball stream, live commentary updates, live moderated chat broadcasts, scoreboard/prediction state updates | Anonymous read-only persistent connection at `/ws?matchId=<id>&since=<seq>`. No JWT in query parameters; no authenticated mutations over WS. |

### Replay & Live Subscription Handoff (Gap Prevention)
To guarantee **zero missed balls** and **zero out-of-order deliveries** when a client connects or reconnects with `since=<seq>`:
1. **Subscribe First**: The WebSocket handler registers a per-connection bounded async queue with the in-memory `WebSocketManager` for `matchId` *before* querying the database. Any new live ball committed during step 2 is buffered in this queue.
2. **Database Replay**: Query `balls` where `match_id = :match_id AND seq > :since` ordered by `seq ASC`. Stream each replayed ball (`"type": "ball"`) to the client, tracking `last_replayed_seq`.
3. **Drain & Deduplicate**: Drain the connection's live queue, discarding any event with `seq <= last_replayed_seq` and forwarding events with `seq > last_replayed_seq` in order.
4. **Live Streaming**: Continue forwarding live events from the queue.
5. **Heartbeat & Reconnect**: Server sends periodic heartbeat pings; client detects stale connections and reconnects with `since=<last_received_seq>`. Client-side Zustand store also ignores any ball with `seq <= lastSeq` for duplicate safety.

---

## 4. Database Entities & Relationships

All persistent state lives in PostgreSQL across 8 core entities:

```mermaid
erDiagram
    users ||--o{ predictions : "submits"
    users ||--o{ chat_messages : "sends"
    matches ||--|| match_state : "tracks"
    matches ||--o{ innings : "has"
    matches ||--o{ balls : "records"
    matches ||--o{ predictions : "scopes"
    matches ||--o{ chat_messages : "hosts"
    matches ||--o{ commentaries : "contains"
    innings ||--o{ balls : "contains"
    balls ||--o| commentaries : "has"

    users {
        uuid id PK
        string email UK
        string password_hash
        string name
        string role
        timestamptz created_at
    }

    matches {
        string id PK
        string title
        string team_a
        string team_b
        int overs_limit
        string status
        timestamptz created_at
    }

    innings {
        uuid id PK
        string match_id FK
        int innings_number
        string batting_team
        string bowling_team
        int total_runs
        int wickets
        int legal_balls
        string overs_display
        numeric run_rate
        string status
    }

    balls {
        uuid id PK
        string match_id FK
        uuid innings_id FK
        bigint seq
        int over_number
        int delivery_number
        int legal_ball_number
        string batter_name
        string bowler_name
        int batter_runs
        int wide_runs
        int no_ball_runs
        int bye_runs
        int leg_bye_runs
        int penalty_runs
        int total_runs
        int bowler_conceded_runs
        boolean is_legal
        boolean is_wicket
        string wicket_type
        string dismissed_batter
        timestamptz created_at
    }

    match_state {
        string match_id PK
        uuid current_innings_id FK
        bigint last_seq
        int current_over_number
        int current_legal_balls_in_over
        boolean simulator_running
        string simulator_owner_id
        timestamptz simulator_heartbeat_at
        timestamptz updated_at
    }

    predictions {
        uuid id PK
        string match_id FK
        uuid user_id FK
        int innings_number
        int over_number
        string bucket
        int points_awarded
        timestamptz scored_at
        timestamptz created_at
    }

    chat_messages {
        uuid id PK
        string match_id FK
        uuid user_id FK
        text text
        string moderation_status
        timestamptz created_at
    }

    commentaries {
        uuid id PK
        string match_id FK
        uuid ball_id FK
        bigint seq
        text text
        string provider
        string status
        int attempts
        text last_error
        timestamptz locked_at
        timestamptz created_at
        timestamptz updated_at
    }
```

### Key Constraints & Indexes
- `users`: `UNIQUE (email)`, `CHECK (role IN ('fan', 'admin'))`.
- `innings`: `UNIQUE (match_id, innings_number)`, `FOREIGN KEY (match_id) REFERENCES matches(id)`.
- `balls`: `UNIQUE (match_id, seq)`, `UNIQUE (innings_id, over_number, delivery_number)`, `CHECK (over_number >= 0)`, `CHECK (delivery_number >= 1)`, `CHECK (is_legal IS NOT NULL AND ((is_legal = true AND legal_ball_number IS NOT NULL AND legal_ball_number BETWEEN 1 AND 6 AND wide_runs = 0 AND no_ball_runs = 0) OR (is_legal = false AND legal_ball_number IS NULL AND ((wide_runs > 0 AND no_ball_runs = 0) OR (no_ball_runs > 0 AND wide_runs = 0))))`, and a partial unique index on `(innings_id, over_number, legal_ball_number) WHERE legal_ball_number IS NOT NULL` to prevent duplicate legal-ball positions. All six run components, `total_runs`, and `bowler_conceded_runs` must be `INTEGER NOT NULL DEFAULT 0` and non-negative. `CHECK (total_runs = batter_runs + wide_runs + no_ball_runs + bye_runs + leg_bye_runs + penalty_runs)`, `CHECK (bowler_conceded_runs = batter_runs + wide_runs + no_ball_runs)`, `CHECK (batter_runs >= 0 AND wide_runs >= 0 AND no_ball_runs >= 0 AND bye_runs >= 0 AND leg_bye_runs >= 0 AND penalty_runs >= 0 AND total_runs >= 0 AND bowler_conceded_runs >= 0)`. `CHECK (NOT (wide_runs > 0 AND no_ball_runs > 0))`, `CHECK (NOT (bye_runs > 0 AND leg_bye_runs > 0))`, and delivery-type consistency checks: legal deliveries have zero wide/no-ball runs; illegal deliveries have either wide or no-ball runs. `FOREIGN KEY (match_id) REFERENCES matches(id)`, `FOREIGN KEY (innings_id) REFERENCES innings(id)`. Composite index on `(match_id, seq)` for fast replay queries (`seq > since`), and index on `(match_id, innings_id, over_number)` for over-run aggregation.
- `match_state`: `PRIMARY KEY (match_id)`, `CHECK (current_over_number >= 0)`, `CHECK (current_legal_balls_in_over BETWEEN 0 AND 5)`, `FOREIGN KEY (match_id) REFERENCES matches(id)`, `FOREIGN KEY (current_innings_id) REFERENCES innings(id)`.
- `predictions`: `UNIQUE (match_id, user_id, innings_number, over_number)` (enforces one prediction per fan per zero-based over at the DB level), `CHECK (over_number >= 0)`, `CHECK (bucket IN ('0-5', '6-10', '11+'))`, `FOREIGN KEY (match_id) REFERENCES matches(id)`, `FOREIGN KEY (user_id) REFERENCES users(id)`.
- `chat_messages`: `FOREIGN KEY (match_id) REFERENCES matches(id)`, `FOREIGN KEY (user_id) REFERENCES users(id)`. Only `approved` messages are inserted.
- `commentaries`: `UNIQUE (ball_id)` (prevents duplicate commentary records for the same ball), `CHECK (status IN ('pending', 'processing', 'completed', 'failed'))`, `FOREIGN KEY (match_id) REFERENCES matches(id)`, `FOREIGN KEY (ball_id) REFERENCES balls(id)`. Index on `(status, locked_at)` for durable worker polling and stale-job recovery.

---

## 5. Proper Cricket Scoring Model

Krikbuzz Live implements a cricket-accurate scoring model rather than a simplistic runs-only counter.

### Over Numbering & Delivery Tracking
- **Zero-Based Over Numbering**: Over numbering is zero-based across the database (`over_number`, `current_over_number`), API (`over`), simulator, and prediction logic (`0` = first over, `1` = second over, `8` = ninth over).
- **Delivery vs. Legal Ball Numbering**:
  - `delivery_number`: Sequential delivery attempt within the over (`1, 2, 3, ...`), including wides and no-balls.
  - `legal_ball_number`: `1`–`6` for legal deliveries (`is_legal = true`); `NULL` for illegal deliveries (`is_legal = false`). Illegal deliveries do not increment the legal-ball count.

### Delivery Classification & Run Attribution

Rather than a single `extra_type`/`extra_runs` pair, `balls` stores separate non-negative run components (`batter_runs`, `wide_runs`, `no_ball_runs`, `bye_runs`, `leg_bye_runs`, `penalty_runs`) so combined events (such as a no-ball with byes or leg-byes) are represented unambiguously:

| Delivery Scenario | `is_legal` | `legal_ball_number` | Counts to Over (`legal_balls`)? | Component Runs | `total_runs` | `bowler_conceded_runs` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Fair Delivery** | `true` | `1`–`6` | Yes (+1) | `batter_runs >= 0`, all extras `0` | `batter_runs` | `batter_runs` |
| **Wide** | `false` | `NULL` | No (+0) | `wide_runs >= 1` (`1` + additional wide runs), `batter_runs = 0` | `wide_runs + penalty_runs` | `wide_runs` |
| **No-Ball (with optional bat/bye/leg-bye)** | `false` | `NULL` | No (+0) | `no_ball_runs = 1`, `batter_runs >= 0`, `bye_runs >= 0`, `leg_bye_runs >= 0` | `no_ball_runs + batter_runs + bye_runs + leg_bye_runs + penalty_runs` | `no_ball_runs + batter_runs` (no-ball penalty + bat runs; byes/leg-byes excluded) |
| **Bye** | `true` | `1`–`6` | Yes (+1) | `bye_runs >= 1`, `batter_runs = 0` | `bye_runs + penalty_runs` | `0` (team extras, not bowler) |
| **Leg-Bye** | `true` | `1`–`6` | Yes (+1) | `leg_bye_runs >= 1`, `batter_runs = 0` | `leg_bye_runs + penalty_runs` | `0` (team extras, not bowler) |

**Run Component and Validation Rules**:
- All six run components are non-null integers defaulting to `0`. `total_runs` must equal the sum of all six components.
- `wide_runs` includes the base one-run wide penalty and any additional wide runs. `no_ball_runs` records the no-ball penalty separately from batter and bye/leg-bye runs.
- A delivery cannot be both a wide and a no-ball. A delivery cannot record both byes and leg-byes. A legal delivery must have zero wide/no-ball runs; an illegal delivery must be classified as a wide or no-ball.
- `bowler_conceded_runs = batter_runs + wide_runs + no_ball_runs`. Byes, leg-byes, and penalty runs are excluded from bowler-conceded runs under this scoring model.
- `is_legal` must agree with `legal_ball_number`: legal deliveries have a number from `1` to `6`; illegal deliveries have `NULL`.

### Wickets, Overs & Run Rate
- **Wickets**: `is_wicket` increments `innings.wickets` (up to 10). Wickets can occur on legal deliveries (bowled, caught, LBW, stumped, run out) or illegal deliveries (e.g., stumped on a wide, run out on a wide/no-ball).
- **Overs Calculation**: Only legal deliveries (`is_legal = true`) increment `innings.legal_balls` and `match_state.current_legal_balls_in_over` (`0`–`5`).
  - `completed_overs = legal_balls // 6`
  - `balls_in_current_over = legal_balls % 6`
  - `overs_display = f"{completed_overs}.{balls_in_current_over}"` (e.g., 14 legal balls = `2.2` overs, meaning `current_over_number = 2` and `current_legal_balls_in_over = 2`).
- **Over Transition**: When the 6th legal delivery of an over is recorded (`legal_ball_number == 6`), the over is complete: `current_over_number` increments by 1 and `current_legal_balls_in_over` resets to `0`.
- **Run Rate**:
  - When `legal_balls == 0`: `run_rate = 0.00`.
  - When `legal_balls > 0`: `run_rate = round(total_runs / (legal_balls / 6.0), 2)`.

### Prediction Locking & Settlement
- **Locking**: `over_number` is zero-based (`0` = first over). A prediction for `(innings_number, over_number)` is accepted only if `innings_number == current_innings_number` and `over_number > current_over_number` (or `over_number == current_over_number` AND `current_legal_balls_in_over == 0`, i.e., before the first ball of that over is bowled). Once the over starts, submissions for that over are rejected.
- **Settlement Timing & Scoring**: Actual runs for an over are determined **only after the over is completed** (on the 6th legal delivery of `over_number`, i.e., `is_legal = true` and `legal_ball_number == 6`). Inside the same ACID DB transaction that records that 6th legal delivery, the engine sums `balls.total_runs` for `(match_id, innings_id, over_number)`, maps the sum to its actual bucket (`0-5`, `6-10`, `11+`), and awards points:
  - **Exact match**: `10` points.
  - **Adjacent bucket** (`0-5` <-> `6-10`, or `6-10` <-> `11+`): `3` points.
  - **Non-adjacent** (`0-5` vs `11+`): `0` points.
- **Transactional Idempotency**: Settlement is strictly idempotent and protected by the `match_state` row lock (`SELECT ... FOR UPDATE`) plus a database guard (`WHERE scored_at IS NULL`) when updating `predictions.points_awarded` and `predictions.scored_at`. If settlement is interrupted or retried after a transaction rollback, `scored_at` remains `NULL` so the retry settles cleanly; once `scored_at` is set, any duplicate or replayed settlement attempt is a no-op and never awards duplicate points.

---

## 6. Ball Persistence, Transactional Scoring & Concurrency

### Monotonic Sequence Generation & Transactional Scoring
Every ball event is processed atomically inside a single PostgreSQL transaction:
1. Acquire a row-level lock on `match_state` (`SELECT ... FOR UPDATE WHERE match_id = :id`).
2. Compute `next_seq = match_state.last_seq + 1` and validate/apply cricket scoring rules for `over_number` (zero-based), `delivery_number`, and `legal_ball_number` (`1`–`6` if `is_legal = true`, else `NULL`).
3. Insert the new row into `balls` with `seq = next_seq`, and insert a durable commentary outbox row into `commentaries` (`status = 'pending'`, `attempts = 0`, `ON CONFLICT (ball_id) DO NOTHING`) in the **same transaction**.
4. Update `innings` (`total_runs`, `wickets`, `legal_balls`, `overs_display`, `run_rate`) and `match_state` (`last_seq`, `current_over_number`, `current_legal_balls_in_over` in `0`–`5`).
5. If the ball completes an over (6th legal delivery), settle all unsettled `predictions` for that over (`WHERE scored_at IS NULL`) idempotently within the same transaction.
6. Commit the transaction.
7. Immediately after commit, publish the ball event to `WebSocketManager` and notify the `Background AI Worker` (via an in-memory wakeup signal; PostgreSQL remains the durable source of truth).

### Durable Background AI Worker (PostgreSQL Outbox)
- **Durable Job Store**: Uses the `commentaries` table in PostgreSQL as a durable outbox/job store rather than an in-memory-only queue. Job intent (`status = 'pending'`) is committed atomically with the ball event, and `UNIQUE (ball_id)` guarantees no duplicate commentary records for the same ball.
- **Safe Job Claiming**: The worker claims pending jobs using `SELECT ... FOR UPDATE SKIP LOCKED`, transitioning `status` to `'processing'`, setting `locked_at = NOW()`, and incrementing `attempts`.
- **Restart Recovery**: On backend startup and periodic sweeps, the worker recovers any unfinished `'pending'` jobs as well as stale `'processing'` jobs whose `locked_at` exceeds the worker lease/timeout, ensuring interrupted jobs are completed after a restart.
- **Bounded Retries & Terminal Failures**: Calls the provider-independent `AIAdapter` with a strict timeout (`AI_TIMEOUT_SECONDS`) and bounded retries (`AI_MAX_RETRIES`, maximum **1 retry**, i.e., up to 2 total attempts). On success, updates `commentaries` to `status = 'completed'` with the generated `text` and broadcasts a `"type": "commentary"` WebSocket event referencing `ball_id` and `seq`. After exhausting retries, records `status = 'failed'` with a sanitized `last_error`.
- **Non-Blocking Guarantee**: AI latency, timeouts, or terminal failures are completely isolated to the outbox worker and **never** block or roll back ball persistence or live WebSocket delivery.

### Simulator Ownership
- `POST /api/matches/:id/simulate` (Admin only) starts the simulator for match `:id` (e.g., `demo`).
- Single-instance protection is enforced via `match_state` lease columns (`simulator_running`, `simulator_owner_id`, `simulator_heartbeat_at`) updated atomically in PostgreSQL (and/or a PostgreSQL advisory lock).
- If a simulator is already active with a fresh heartbeat, repeated `POST /api/matches/:id/simulate` calls return **HTTP `200 OK`** with the current running state and **never** spawn a duplicate simulator instance.
- Once started, the simulator runs continuously as a background `asyncio` task on the always-on backend until backend service shutdown, generating at least one ball every 3 seconds regardless of whether any browser client is connected.

### Error Handling, Timeouts & Safe Retries
- **AI Calls**: Bounded timeouts (e.g., 5s) and max 1 retry for transient network errors. Commentary failures degrade gracefully; `Ask the Match` returns a safe fallback/503 if the AI provider is unreachable; `Chat` fails closed (does not store or broadcast unmoderated messages).
- **Database**: Connection pooling with `pool_pre_ping=True` and explicit transaction rollback on exceptions.
- **WebSockets**: Per-client send timeouts so one slow client cannot stall broadcast to the other 49+ clients; slow/dead sockets are disconnected cleanly.

---

## 7. Security Architecture

1. **Password Hashing**: Passwords are hashed using **Argon2id** (`ARGON2_TIME_COST`, `ARGON2_MEMORY_COST`, `ARGON2_PARALLELISM`) before storage. Plaintext passwords are never stored or logged.
2. **JWT Validation & WebSocket Boundary**: Stateless Bearer tokens signed with `JWT_SECRET_KEY` (`HS256`) and bounded expiration (`JWT_EXPIRE_MINUTES`). Tokens include `sub` (user ID), `role`, and `exp`. WebSocket connections (`/ws`) permit anonymous read-only spectators, **never** accept JWTs in query parameters, and perform no authenticated user operations.
3. **Signup Role Restrictions**: `POST /api/auth/signup` always assigns `role = "fan"`. Any role field sent by a client is ignored or rejected by Pydantic validation.
4. **Admin-Only Authorization**: `admin` accounts are provisioned only through controlled offline/CLI bootstrap scripts, never public signup. Protected admin endpoints (such as `POST /api/matches/:id/simulate`) enforce `role == "admin"` server-side, returning `403 Forbidden` otherwise.
5. **Input Validation & SQL Injection Prevention**: All REST and WebSocket inputs are validated with strict Pydantic schemas (lengths, enums, integer bounds). All database queries use SQLAlchemy parameterized statements—no raw string interpolation.
6. **CORS Allowlisting**: Explicit `CORS_ORIGINS` allowlist configured from environment variables; wildcard `*` is never used with authenticated requests.
7. **HTTPS / WSS & Secure HTTP Headers**: Production traffic is served exclusively over HTTPS and WSS. Responses include `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and a restrictive `Content-Security-Policy`.
8. **Rate Limiting**:
   - Chat: Strictly capped at **5 messages per user per 10 seconds** (`429 Too Many Requests`).
   - Auth & Ask endpoints: Per-IP / per-user rate limits to mitigate brute-force and AI abuse.
9. **Secret Management & Git Hygiene**: Secrets live only in `.env` (local, git-ignored) or hosting platform environment variables. `.env.example` contains only safe placeholders.
10. **Safe Logging**: Structured logs redact `Authorization` headers, JWTs, passwords, and `AI_API_KEY`.
11. **Database Least Privilege**: The application runtime connects with a PostgreSQL role granted only `SELECT`, `INSERT`, `UPDATE`, `DELETE` on application tables (`DDL` reserved for migration execution).

---

## 8. Production Configuration & Deployment

- **Frontend**: Static build (`vite build`) deployed to a static hosting CDN over HTTPS, configured with `VITE_API_BASE_URL` and `VITE_WS_BASE_URL`.
- **Backend**: Single always-on FastAPI + Uvicorn instance over HTTPS/WSS. Running a single worker process keeps in-memory `WebSocketManager`, `Background AI Worker`, and `Simulator` state unified without requiring Redis.
- **Database**: Managed PostgreSQL with TLS enabled.
- **Future Scaling Path**: If horizontal scaling across multiple backend instances is required later, Redis Pub/Sub can be introduced for cross-instance WebSocket fanout and distributed rate limiting without altering the REST/WS contract.

---

## 9. Open Decisions

The following design details are intentionally left open for confirmation before implementation:

1. **AI Provider Selection**: Which zero-cost AI runtime will be used in production deployment (e.g., free-tier Gemini API vs. hosted/local Ollama)? The `AIAdapter` interface abstracts this choice.
2. **Hosting Providers**: Specific free-tier platforms for static frontend, always-on backend, and managed PostgreSQL are to be finalized prior to deployment.
