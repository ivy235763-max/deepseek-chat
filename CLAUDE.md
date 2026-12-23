# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project shape

DeepSeek chat page. Three containers: `frontend` (React + Vite, served by Nginx), `backend` (FastAPI + uvicorn), `db` (MySQL 8.0). Nginx proxies `/api/*` to the backend; the browser never talks to FastAPI directly.

```
frontend/          React 19 + Vite 7 + TS, vitest
  src/api/         client.ts (REST + token), sse.ts (SSE parser), draft.ts (stream reducer)
  src/components/  Sidebar, MessageList, Composer, Markdown, ThinkingPanel, Sources
  src/pages/       AuthPage, ChatPage
backend/
  app/routers/     auth.py, conversations.py, chat.py
  app/deepseek.py  build_payload / stream_upstream (test seam) / map_events
  app/sse.py       sse_event(name, data)
  app/models.py    User, Conversation, Message
  tests/           pytest, in-memory SQLite
```

## Commands

```bash
# backend (from backend/)
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q                 # full suite
.venv/Scripts/python -m pytest tests/test_auth.py -q
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# frontend (from frontend/)
npm install
npm run dev        # proxies /api to localhost:8000
npx vitest run     # full suite
npm run build      # tsc -b + vite build

# whole stack
cp .env.example .env   # then paste the real DEEPSEEK_API_KEY
docker compose up -d --build
```

## Invariants

- **Models are `deepseek-flash` and `deepseek-v4-pro` only.** Validation lives in `schemas.ALLOWED_MODELS`; both the PATCH and chat paths reject anything else with 422.
- **Thinking** → request `thinking: {"type":"enabled"}` + `reasoning_effort: "high"`, streamed from `delta.reasoning_content` as an `reasoning` SSE event, persisted in `messages.reasoning`.
- **Web search** → request `tools: [{"type":"deepseek_web_search"}]`; sources come from `annotations` / `server_tool_event` and are emitted once as a trailing `search {sources}` event.
- **SSE event names**: `reasoning`, `content`, `search`, `done`, `error`. Every SSE response sets `Cache-Control: no-cache` and `X-Accel-Buffering: no`, and `nginx.conf` sets `proxy_buffering off` — removing either breaks streaming.
- **SSE persistence uses its own session factory** (`db.get_session_factory()`), not the request-scoped `get_db`. Tests override both.
- **Ownership**: every conversation/message route filters by `user_id` and returns 404 (not 403) for another user's rows.
- **Unknown model, short password, duplicate username** return 422 / 422 / 409 respectively, with Chinese detail strings.

## Gitflow (hard rule)

`main` is protected: no direct commits, no force pushes, PR-only. All work branches from `dev` as `feature/<task>` and merges back with `git merge --no-ff`. See `docs/gitflow.md`.

## Test seams

`deepseek.stream_upstream` is the network boundary — tests monkeypatch it with fake chunk sequences, so protocol mapping is tested without a live API key. Do not move parsing logic into the router; it belongs in `map_events` where it is testable.
