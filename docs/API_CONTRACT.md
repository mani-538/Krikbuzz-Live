# Krikbuzz Live — API & WebSocket Contract

This document defines the authoritative REST API and WebSocket contract for **Krikbuzz Live**.
All endpoints, paths, payload shapes, authentication rules, and error codes below are binding for both frontend and backend implementation.

---

## 1. Conventions

- **Base URL (REST)**: `/api` (served over `HTTPS` in production).
- **Base URL (WebSocket)**: `/ws` (served over `WSS` in production).
- **Content-Type**: `application/json` for all REST request and response bodies.
- **Authentication**: JWT Bearer token in the `Authorization` header:
  ```http
  Authorization: Bearer <jwt_token>
  ```
- **Roles**:
  - `fan`: Standard authenticated user (created via public signup).
  - `admin`: Privileged match operator (provisioned via controlled offline/CLI process only).
- **Standard Error Shape**:
  ```json
  {
    "detail": "Human-readable error description"
  }
  ```

---

## 2. Health

### `GET /api/health`
Liveness check for the backend service.

- **Auth**: Public (none required)
- **Authorization**: Any
- **Status Codes**:
  - `200 OK`: Service is healthy.

**Response (`200 OK`)**:
```json
{
  "status": "ok"
}
```

---

## 3. Authentication

### `POST /api/auth/signup`
Registers a new fan account.

- **Auth**: Public
- **Authorization**: Public signup **always** creates a user with `role: "fan"`. Clients must never be allowed to select or escalate their role; any `role` field in the request is rejected (`422`) or ignored by strict schema validation.
- **Validation Rules**:
  - `email`: Valid email format, normalized to lowercase, unique.
  - `password`: Minimum 8 characters (hashed with Argon2id; never stored or logged in plaintext).
  - `name`: Non-empty string, trimmed (1–100 chars).
- **Status Codes**:
  - `201 Created`: Account created.
  - `409 Conflict`: Email already registered.
  - `422 Unprocessable Entity`: Invalid input payload.
  - `429 Too Many Requests`: Auth rate limit exceeded.

**Request**:
```json
{
  "email": "fan@example.com",
  "password": "StrongPassword123!",
  "name": "Aarav Sharma"
}
```

**Response (`201 Created`)**:
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "fan@example.com",
    "name": "Aarav Sharma",
    "role": "fan"
  }
}
```

---

### `POST /api/auth/login`
Authenticates an existing `fan` or `admin` user and issues a JWT Bearer token.

- **Auth**: Public
- **Authorization**: `fan` or `admin` (admin accounts must be provisioned through a controlled process, never public signup).
- **Status Codes**:
  - `200 OK`: Authentication succeeded.
  - `401 Unauthorized`: Invalid email or password.
  - `422 Unprocessable Entity`: Missing or malformed fields.
  - `429 Too Many Requests`: Auth rate limit exceeded.

**Request**:
```json
{
  "email": "fan@example.com",
  "password": "StrongPassword123!"
}
```

**Response (`200 OK`)**:
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "fan@example.com",
    "name": "Aarav Sharma",
    "role": "fan"
  }
}
```

---

## 4. Matches & Ball History

### `GET /api/matches`
Lists available matches and their current summary state (including the always-live `demo` match).

- **Auth**: Public
- **Authorization**: Any
- **Status Codes**:
  - `200 OK`: List of matches returned.

**Response (`200 OK`)**:
```json
{
  "matches": [
    {
      "id": "demo",
      "title": "India vs Australia — Live Demo",
      "team_a": "India",
      "team_b": "Australia",
      "overs_limit": 20,
      "status": "live",
      "current_innings": {
        "innings_number": 1,
        "batting_team": "India",
        "bowling_team": "Australia",
        "total_runs": 74,
        "wickets": 2,
        "overs": "8.3",
        "run_rate": 8.71
      },
      "last_seq": 53
    }
  ]
}
```

---

### `GET /api/matches/:id/balls?since=<seq>`
Returns every ball event for match `:id` whose sequence number is strictly greater than `since`, ordered by `seq ASC`.

- **Auth**: Public
- **Authorization**: Any
- **Query Parameters**:
  - `since` (integer, optional, default `0`, must be `>= 0`): Return balls where `seq > since`.
- **Status Codes**:
  - `200 OK`: Ordered list of ball events.
  - `404 Not Found`: Match `:id` does not exist.
  - `422 Unprocessable Entity`: Invalid `since` parameter.

- **Ball Field Semantics**:
  - `over`: Zero-based over index (`0` = first over, `1` = second over, `8` = ninth over), matching `balls.over_number`.
  - `delivery_number`: Sequential delivery attempt within the over (`>= 1`), including wides and no-balls.
  - `legal_ball_number`: `1`–`6` for legal deliveries (`is_legal: true`); `null` for illegal deliveries (`is_legal: false`).
  - Run components (`batter_runs`, `wide_runs`, `no_ball_runs`, `bye_runs`, `leg_bye_runs`, `penalty_runs`) are returned individually alongside `total_runs` and `bowler_conceded_runs`.
  - `total_runs` equals the sum of all six run components. `wide_runs` includes the base wide penalty; `no_ball_runs` records the no-ball penalty separately from batter and bye/leg-bye runs. `bowler_conceded_runs` is `batter_runs + wide_runs + no_ball_runs`; byes, leg-byes, and penalty runs are excluded.

**Response (`200 OK`)**:
```json
{
  "match_id": "demo",
  "since": 51,
  "balls": [
    {
      "seq": 52,
      "innings": 1,
      "over": 8,
      "delivery_number": 2,
      "legal_ball_number": 2,
      "batter": "V. Kohli",
      "bowler": "M. Starc",
      "batter_runs": 4,
      "wide_runs": 0,
      "no_ball_runs": 0,
      "bye_runs": 0,
      "leg_bye_runs": 0,
      "penalty_runs": 0,
      "total_runs": 4,
      "bowler_conceded_runs": 4,
      "is_legal": true,
      "is_wicket": false,
      "wicket_type": null,
      "dismissed_batter": null,
      "innings_total_runs": 73,
      "innings_wickets": 2,
      "overs": "8.2",
      "run_rate": 8.76,
      "commentary": "Crisp drive through extra cover for four!",
      "created_at": "2026-12-21T15:30:00Z"
    },
    {
      "seq": 53,
      "innings": 1,
      "over": 8,
      "delivery_number": 3,
      "legal_ball_number": null,
      "batter": "V. Kohli",
      "bowler": "M. Starc",
      "batter_runs": 0,
      "wide_runs": 1,
      "no_ball_runs": 0,
      "bye_runs": 0,
      "leg_bye_runs": 0,
      "penalty_runs": 0,
      "total_runs": 1,
      "bowler_conceded_runs": 1,
      "is_legal": false,
      "is_wicket": false,
      "wicket_type": null,
      "dismissed_batter": null,
      "innings_total_runs": 74,
      "innings_wickets": 2,
      "overs": "8.2",
      "run_rate": 8.88,
      "commentary": null,
      "created_at": "2026-12-21T15:30:03Z"
    }
  ]
}
```

---

## 5. WebSockets

### `WS /ws?matchId=<id>&since=<seq>`
Real-time **read-only** match stream for ball deliveries, asynchronous AI commentary, and moderated fan chat.

- **Auth & Authorization**:
  - **Public / Anonymous Read-Only**: Anonymous read-only spectators are permitted; no JWT authentication is required for public match viewing.
  - **No JWT in Query Parameters**: JWTs must **never** be accepted in WebSocket query parameters.
  - **Read-Only Channel**: No WebSocket action may perform authenticated user operations; all user mutations (predictions, chat, Ask the Match, simulator control) must use authenticated REST endpoints.
- **Query Parameters**:
  - `matchId` (string, required): Target match ID (e.g., `demo`).
  - `since` (integer, optional, default `0`, `>= 0`): Last sequence number already processed by the client.
- **Connection & Replay Guarantees**:
  1. Server subscribes the connection to the live match broadcast queue **before** reading the database.
  2. Server replays every persisted ball with `seq > since` in ascending `seq` order.
  3. Server drains queued live events with `seq > last_replayed_seq`, preventing any gap or duplication between replay and live delivery.
  4. If `matchId` does not exist, server closes the socket with an error code (e.g., `1008` Policy Violation).
- **Client Duplicate Safety**:
  - Clients must track `lastSeq` per match and ignore any incoming `"type": "ball"` message where `msg.seq <= lastSeq`.
- **Heartbeat & Reconnect**:
  - Server sends periodic `"type": "heartbeat"` frames (or WebSocket ping frames) every `WS_HEARTBEAT_INTERVAL_SECONDS` (default 20s).
  - Clients may send `{"type": "pong"}` in response and must reconnect automatically with exponential backoff using `since=<lastSeq>`.

#### WebSocket Event Formats

**1. Ball Event (`"type": "ball"`)** — *Mandatory fields: `"type": "ball"` and increasing integer `"seq"` (zero-based `"over"`, `"delivery_number"`, `"legal_ball_number"`, separate run components, `"is_legal"`)*:
```json
{
  "type": "ball",
  "match_id": "demo",
  "seq": 54,
  "innings": 1,
  "over": 8,
  "delivery_number": 4,
  "legal_ball_number": 3,
  "batter": "V. Kohli",
  "bowler": "M. Starc",
  "batter_runs": 1,
  "wide_runs": 0,
  "no_ball_runs": 0,
  "bye_runs": 0,
  "leg_bye_runs": 0,
  "penalty_runs": 0,
  "total_runs": 1,
  "bowler_conceded_runs": 1,
  "is_legal": true,
  "is_wicket": false,
  "wicket_type": null,
  "dismissed_batter": null,
  "innings_total_runs": 75,
  "innings_wickets": 2,
  "overs": "8.3",
  "run_rate": 8.82,
  "created_at": "2026-12-21T15:30:06Z"
}
```

**2. Asynchronous AI Commentary Event (`"type": "commentary"`)**:
Delivered asynchronously after the ball is persisted and broadcast. AI failures never block `"type": "ball"` delivery.
```json
{
  "type": "commentary",
  "match_id": "demo",
  "seq": 54,
  "text": "Worked away into the leg side for a quick single."
}
```

**3. Live Moderated Chat Event (`"type": "chat"`)**:
Broadcast only after passing synchronous AI moderation.
```json
{
  "type": "chat",
  "match_id": "demo",
  "id": "a1b2c3d4-0000-0000-0000-000000000001",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Aarav Sharma"
  },
  "text": "What a shot!",
  "created_at": "2026-12-21T15:30:07Z"
}
```

**4. Heartbeat Event (`"type": "heartbeat"`)**:
```json
{
  "type": "heartbeat",
  "ts": "2026-12-21T15:30:20Z"
}
```

---

## 6. Predictions & Leaderboard

### `POST /api/matches/:id/predictions`
Submits a fan's run-bucket prediction for a specific over.

- **Auth**: Required (`Authorization: Bearer <token>`)
- **Authorization**: `fan` or `admin` (authenticated user).
- **Business Rules (Enforced Server-Side & via DB Constraints)**:
  - **Zero-Based Over Field**: Request/response field `over` is zero-based (`0` = first over, `1` = second over, `8` = ninth over, `9` = tenth over) and maps to `predictions.over_number`.
  - Valid `bucket` values: `"0-5"`, `"6-10"`, `"11+"`.
  - **One prediction per fan per over**: Enforced by `UNIQUE (match_id, user_id, innings_number, over_number)` in PostgreSQL.
  - **Over Lock**: Predictions are locked as soon as the target over starts (i.e., rejected if `over < current_over_number` or `over == current_over_number` with `current_legal_balls_in_over > 0`, or if `innings != current_innings`).
  - **Settlement Timing & Scoring**: Actual runs for an over are determined **only after the over is completed** (on the 6th legal delivery of `over`, i.e., `is_legal = true` and `legal_ball_number == 6`). Settlement runs transactionally inside the same DB transaction as that 6th legal delivery:
    - `10` points for exact bucket match.
    - `3` points for adjacent bucket (`0-5` <-> `6-10`, or `6-10` <-> `11+`).
    - `0` points otherwise.
  - **Idempotent Settlement**: Settlement is guarded by row-level locking and a `scored_at IS NULL` DB predicate so interrupted or retried transactions never award duplicate points.
- **Status Codes**:
  - `201 Created`: Prediction recorded.
  - `401 Unauthorized`: Missing or invalid JWT.
  - `404 Not Found`: Match `:id` not found.
  - `409 Conflict`: Over already started (locked) or user already submitted a prediction for this over.
  - `422 Unprocessable Entity`: Invalid `bucket`, `innings`, or `over`.

**Request**:
```json
{
  "innings": 1,
  "over": 9,
  "bucket": "6-10"
}
```

**Response (`201 Created`)**:
```json
{
  "id": "b2c3d4e5-0000-0000-0000-000000000002",
  "match_id": "demo",
  "innings": 1,
  "over": 9,
  "bucket": "6-10",
  "points_awarded": null,
  "created_at": "2026-12-21T15:30:10Z"
}
```

---

### `GET /api/matches/:id/leaderboard`
Returns the top prediction points leaderboard entries for match `:id`.

- **Auth**: Public
- **Authorization**: Any
- **Query Parameters**: None (`limit` and `offset` pagination parameters are not supported).
- **Result Limit & Deterministic Ordering**:
  - Returns **at most 100 entries**.
  - Ordered deterministically by `total_points DESC`, then `predictions_count ASC` (fewer predictions for the same score ranks higher), then `user_id ASC` as the final tie-breaker.
- **Status Codes**:
  - `200 OK`: Leaderboard returned.
  - `404 Not Found`: Match `:id` not found.

**Response (`200 OK`)**:
```json
{
  "match_id": "demo",
  "leaderboard": [
    {
      "rank": 1,
      "user_id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "Aarav Sharma",
      "total_points": 23,
      "predictions_count": 4
    }
  ]
}
```

---

## 7. Live Fan Chat

### `POST /api/matches/:id/chat`
Submits a live chat message for match `:id`.

- **Auth**: Required (`Authorization: Bearer <token>`)
- **Authorization**: `fan` or `admin`
- **Rate Limit**: Maximum **5 messages per user per 10 seconds**. Exceeding this returns `429 Too Many Requests`.
- **AI Moderation**:
  - Messages are evaluated by the AI moderation adapter **before** storage or broadcast.
  - Abusive, hateful, or policy-violating content is rejected with **HTTP `422 Unprocessable Entity`**.
  - Unmoderated messages (including when moderation fails or times out) are **never** stored in PostgreSQL or broadcast over WebSockets.
- **Status Codes**:
  - `201 Created`: Message approved, persisted, and broadcast over `/ws`.
  - `401 Unauthorized`: Missing or invalid JWT.
  - `404 Not Found`: Match `:id` not found.
  - `422 Unprocessable Entity`: Empty/invalid text or rejected by AI moderation.
  - `429 Too Many Requests`: Exceeded 5 messages per 10 seconds.
  - `503 Service Unavailable`: Moderation service unavailable (fail-closed; message not stored or broadcast).

**Request**:
```json
{
  "text": "What a shot!"
}
```

**Response (`201 Created`)**:
```json
{
  "id": "a1b2c3d4-0000-0000-0000-000000000001",
  "match_id": "demo",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Aarav Sharma"
  },
  "text": "What a shot!",
  "created_at": "2026-12-21T15:30:07Z"
}
```

---

## 8. Ask the Match

### `POST /api/matches/:id/ask`
Answers a natural-language question about match `:id` using **only** facts persisted in PostgreSQL.

- **Auth**: Required (`Authorization: Bearer <token>`)
- **Authorization**: `fan` or `admin`
- **Grounding Rule**:
  - Backend retrieves structured match state, innings totals, recent balls, and aggregate stats from PostgreSQL as context for the AI adapter.
  - If the question cannot be answered from match database records (e.g., off-topic, future predictions, unrecorded player trivia), the endpoint **refuses** rather than inventing facts, returning a clear refusal in `{"answer": "..."}`.
- **Status Codes**:
  - `200 OK`: Grounded answer (or explicit refusal for unsupported questions).
  - `401 Unauthorized`: Missing or invalid JWT.
  - `404 Not Found`: Match `:id` not found.
  - `422 Unprocessable Entity`: Empty or invalid question.
  - `429 Too Many Requests`: Ask rate limit exceeded.
  - `503 Service Unavailable`: AI provider timed out or unavailable.

**Request**:
```json
{
  "question": "How many runs has India scored so far and what is the current run rate?"
}
```

**Response (`200 OK`)**:
```json
{
  "answer": "India has scored 75 runs for 2 wickets in 8.3 overs, at a current run rate of 8.82."
}
```

**Unsupported Question Response (`200 OK`)**:
```json
{
  "answer": "I cannot answer that because the match database does not contain information to support it."
}
```

---

## 9. Simulator & AI Commentary

### `POST /api/matches/:id/simulate`
Starts the continuous live match simulator for match `:id` (always-live demo match ID: `demo`).

- **Auth**: Required (`Authorization: Bearer <token>`)
- **Authorization**: **`admin` only**. Returns `403 Forbidden` for `fan` users.
- **Behavior**:
  - Generates at least **1 ball every 3 seconds**.
  - Runs continuously in the backend until **backend service shutdown**, independent of whether any user has the website open.
  - Enforces a single-instance lock/lease in PostgreSQL (`match_state`) so duplicate simulator instances are never started.
  - Repeated `POST /api/matches/:id/simulate` requests while the simulator is already running are idempotent and return **HTTP `200 OK`** with the current running state.
- **Status Codes**:
  - `200 OK`: Simulator started or already running (returns current running state).
  - `401 Unauthorized`: Missing or invalid JWT.
  - `403 Forbidden`: Authenticated user does not have `admin` role.
  - `404 Not Found`: Match `:id` not found.

**Request**:
```json
{}
```

**Response (`200 OK`)**:
```json
{
  "match_id": "demo",
  "status": "running",
  "interval_seconds": 3
}
```

### Asynchronous AI Commentary Behavior
- There is no separate REST endpoint for triggering commentary; commentary jobs are persisted durably in PostgreSQL (`commentaries` outbox, `status = 'pending'`) in the **same transaction** as each ball event and processed asynchronously by the background AI worker.
- Generates **one commentary line per ball** (`UNIQUE (ball_id)` prevents duplicates) with bounded retries (maximum **1 retry**) and startup recovery for unfinished jobs after restart.
- AI latency, timeouts, or terminal failures (`status = 'failed'`) are isolated to the outbox worker and **never** block scoring, ball persistence, or live WebSocket delivery (`"type": "ball"`).
- When commentary succeeds, `commentaries` is updated to `status = 'completed'` and pushed to connected clients as a `"type": "commentary"` WebSocket event (and included in `GET /api/matches/:id/balls` responses).
