# Krikbuzz Live

**Krikbuzz Live** is a real-time, AI-powered cricket match centre built for the **AccioJob India AI Open** hackathon (submission deadline: **December 27, 2026**).

It delivers live ball-by-ball scoring over WebSockets, a proper cricket scoring engine, over-by-over fan predictions with a live leaderboard, AI-moderated fan chat, database-grounded **Ask the Match** Q&A, asynchronous AI ball commentary, and an always-live demo match simulator.

> [!NOTE]
> This repository is currently at the **Architecture & API Contract** stage. Application source code, package installations, and database migrations have not been created yet.

---

## Key Features

- **Real-Time Ball-by-Ball Match Centre (`/ws`)**: Native WebSocket streaming supporting 50+ concurrent clients with monotonic sequence numbers, gapless replay on reconnect (`since=<seq>`), heartbeat monitoring, and duplicate-safe client processing.
- **Proper Cricket Scoring Engine**: Tracks batter runs, wides, no-balls, byes, leg-byes, wickets, legal vs. illegal deliveries, bowler-conceded runs, overs, and run rate.
- **Over-by-Over Fan Predictions & Leaderboard**: Fans predict runs per over (`0-5`, `6-10`, `11+`) before the over starts (10 points for exact match, 3 points for adjacent bucket, enforced server-side and in PostgreSQL).
- **AI-Moderated Live Chat**: Real-time chat broadcast with per-user rate limiting (max 5 messages per 10 seconds) and synchronous AI moderation that rejects abusive content (`HTTP 422`) before persistence or broadcast.
- **DB-Grounded Ask the Match**: Natural-language match Q&A (`POST /api/matches/:id/ask`) strictly grounded in PostgreSQL match data, refusing unsupported questions rather than hallucinating.
- **Asynchronous AI Commentary**: Generates one commentary line per ball in the background so AI latency or failures never block scoring, persistence, or live delivery.
- **Always-Live Demo Simulator**: Admin-controlled match simulator (`demo` match ID) producing at least one ball every 3 seconds continuously, independent of active browser sessions, protected against duplicate instances.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand, Framer Motion |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, Native WebSockets |
| **Database** | PostgreSQL (managed in production) |
| **Security** | JWT Bearer auth, Argon2id password hashing, server-side RBAC (`fan`, `admin`), strict validation, rate limiting, CORS allowlisting, HTTPS/WSS |
| **AI** | Provider-independent AI adapter (compatible with local Ollama or verified free-tier LLM APIs) |
| **Deployment** | Static frontend hosting, always-on backend service, managed PostgreSQL (no microservices or Kubernetes) |

---

## Repository Documentation

- **[ARCHITECTURE.md](ARCHITECTURE.md)** — System architecture diagram, component responsibilities, database schema, cricket scoring model, concurrency/replay design, AI worker, simulator ownership, and security controls.
- **[docs/API_CONTRACT.md](docs/API_CONTRACT.md)** — Exact REST and WebSocket contract, request/response payloads, status codes, authentication/authorization rules, and event formats.
- **[.env.example](.env.example)** — Environment variable template with safe placeholders.

---

## Setup Overview (Planned)

Once implementation begins, local development will follow this workflow:

1. **Environment Configuration**:
   - Copy `.env.example` to `.env` and set local PostgreSQL credentials, a generated `JWT_SECRET_KEY`, and AI adapter settings (e.g., local Ollama).
2. **Backend (`backend/`)**:
   - Activate Python 3.12 virtual environment (`backend-venv`), install backend dependencies, run Alembic migrations against PostgreSQL, optionally seed an admin account via CLI, and start Uvicorn.
3. **Frontend (`frontend/`)**:
   - Install Node.js dependencies, configure `VITE_API_BASE_URL` and `VITE_WS_BASE_URL`, and start the Vite development server.

---

## Deployment Overview (Target Production)

The production target uses a simple, reliable, zero-cost-compatible topology:

1. **Frontend**: Built as static assets via Vite and deployed to a static hosting platform over **HTTPS**.
2. **Backend**: Deployed as a single always-on FastAPI + Uvicorn service over **HTTPS/WSS** so the match simulator and WebSocket connections remain active continuously.
3. **Database**: Managed **PostgreSQL** instance with least-privilege application credentials and TLS connections.
4. **Future Scaling**: If horizontal scaling beyond a single backend instance is ever needed later, Redis pub/sub can be added for cross-instance WebSocket fanout without changing the public API contract.
