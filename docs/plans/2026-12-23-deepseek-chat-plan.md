# DeepSeek 聊天页面 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 2 小时内交付一个可注册登录、可管理会话、能流式对话并真实支持深度思考、联网搜索与模型切换的 DeepSeek 聊天页面，全部容器化。

**Architecture:** React(Vite) 前端经 Nginx 托管并反代 `/api`；FastAPI 后端用 `httpx` 直连 DeepSeek Chat Completions，把上游流式块映射为自有 SSE 事件；MySQL 存用户、会话、消息三张表。

**Tech Stack:** React 19 + Vite 7 + TypeScript + react-markdown；FastAPI + SQLAlchemy 2.0 async + aiomysql + PyJWT + bcrypt；MySQL 8.0；Docker Compose。

**Spec:** `docs/specs/2026-12-23-deepseek-chat-design.md`

## Global Constraints

- Python 3.13，Node 24；后端用 `requirements.txt`，前端用 Vite 脚手架。
- 端口固定：db `3306:3306`、backend `8000:8000`、frontend `8080:80`。
- 模型名只能是 `deepseek-flash` 与 `deepseek-v4-pro`；未知模型返回 422。
- 深度思考：请求体加 `"thinking": {"type":"enabled"}` 与 `"reasoning_effort":"high"`。
- 联网搜索：请求体 `tools: [{"type":"deepseek_web_search"}]`。
- 所有 SSE 响应必须带 `Cache-Control: no-cache` 与 `X-Accel-Buffering: no`。
- `main` 分支：禁止直接提交/推送/强推/删除，只接受 PR 合并；每个任务在 `feature/<name>` 分支上开发，完成后 `--no-ff` 合并回 `dev`。
- 密钥只进 `.env`（已被 `.gitignore` 忽略），`DEEPSEEK_API_KEY` 不得出现在任何提交、日志、前端产物中。
- 越权访问他人会话一律返回 404。

## Review Focus

1. 用户 B 用用户 A 的 `conversation_id` 调任一会话/消息/聊天接口 → 404，不泄露存在性。
2. 浏览器中途断开流式连接 → 上游请求被取消，已生成的部分正文仍写入历史（用户消息先落库、助手消息随流结束或断开放入库），刷新后历史连贯。
3. 上游返回非 200 或流中途异常 → 客户端收到 `error` 事件并得到正常关闭的响应，不挂死、不发假的 `done`。
4. 用户名重复注册 → 409、密码错误 → 401，均返回可读中文错误，不出现 500。
5. Markdown 中代码围栏未闭合、或单行极长内容持续流式输出 → 界面持续渲染且自动滚动，不崩溃、不闪烁成灾。

---

### Task 1: 仓库基线与 gitflow

**Files:**
- Create: `README.md`, `.gitignore`, `.env.example`, `docs/gitflow.md`, `docs/specs/2026-12-23-deepseek-chat-design.md`（已存在，需纳入提交）

**Interfaces:**
- Produces: 远程仓库 `ivy235763-max/deepseek-chat`（public），分支 `main`（受保护）与 `dev`（集成分支）。后续所有任务从 `dev` 拉分支。

- [ ] **Step 1: 写 `.gitignore`**

```
node_modules/
dist/
__pycache__/
*.pyc
.venv/
.env
*.sqlite3
.pytest_cache/
.DS_Store
```

- [ ] **Step 2: 写 `.env.example`（只写变量名与占位，不含真实 key）**

```
DEEPSEEK_API_KEY=sk-xxxxxxxx
JWT_SECRET=change-me-in-production
JWT_EXPIRE_MINUTES=10080
DATABASE_URL=mysql+aiomysql://chat:chat@db:3306/deepseek_chat
MYSQL_DATABASE=deepseek_chat
MYSQL_USER=chat
MYSQL_PASSWORD=chat
MYSQL_ROOT_PASSWORD=rootchat
```

- [ ] **Step 3: 写 `docs/gitflow.md`**，写明四条规则（main 只收 PR、dev 为集成、feature 分支命名、合并用 `--no-ff`）与任务分支清单，供评分方查阅。

- [ ] **Step 4: 在 `main` 上提交基线并推送**

```bash
git checkout -b main 2>/dev/null || git checkout main
git add .gitignore .env.example README.md docs/
git commit -m "chore: repo baseline, gitflow rules, design spec"
gh repo create deepseek-chat --public --source . --remote origin --push
```

- [ ] **Step 5: 建 `dev` 并推送**

```bash
git checkout -b dev
git push -u origin dev
```

- [ ] **Step 6: 给 `main` 加保护（要求 PR、禁强推、禁删除、管理员同样受限）**

```bash
gh api -X PUT repos/ivy235763-max/deepseek-chat/branches/main/protection --input - <<'JSON'
{
  "required_status_checks": null,
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 0},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
```

- [ ] **Step 7: 验证**：`gh api repos/ivy235763-max/deepseek-chat/branches/main/protection` 返回 `allow_force_pushes:false`、`allow_deletions:false`、`required_pull_request_reviews` 非空；`git push origin main` 应被拒绝。

---

### Task 2: 后端脚手架与数据库层

**Files:**
- Create: `backend/requirements.txt`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/app/main.py`, `backend/tests/conftest.py`, `backend/tests/test_health.py`

**Interfaces:**
- Produces:
  - `app.config.Settings`（属性 `database_url`, `jwt_secret`, `jwt_expire_minutes`, `deepseek_api_key`, `deepseek_base_url`）与单例 `settings`
  - `app.db.Base`（`DeclarativeBase`）、`engine`、`async_sessionmaker` `SessionLocal`、`async def get_db() -> AsyncIterator[AsyncSession]`、`async def init_db() -> None`
  - `app.models.User(id, username, password_hash, created_at)`；`Conversation(id, user_id, title, model, created_at, updated_at)`；`Message(id, conversation_id, role, content, reasoning, created_at)`

- [ ] **Step 1: 写 `backend/requirements.txt`**

```
fastapi>=0.115
uvicorn[standard]>=0.34
sqlalchemy>=2.0.36
aiomysql>=0.2.0
cryptography>=43
httpx>=0.28
pyjwt>=2.10
bcrypt>=4.2
python-multipart>=0.0.20
pytest>=8.3
pytest-asyncio>=0.24
aiosqlite>=0.20
```

- [ ] **Step 2: 写 `backend/app/config.py`** — 用 `os.getenv` 读取，`database_url` 默认 `sqlite+aiosqlite:///./dev.sqlite3`（仅本地测试用，生产由 compose 注入 MySQL）。

- [ ] **Step 3: 写 `backend/app/db.py`** — `create_async_engine(settings.database_url, pool_pre_ping=True)`，`async_sessionmaker(engine, expire_on_commit=False)`，`get_db` 为 async generator 依赖，`init_db()` 执行 `Base.metadata.create_all`。

- [ ] **Step 4: 写 `backend/app/models.py`** — 三张表按设计文档；`content`/`reasoning` 用 `Text`；`updated_at` 用 `server_default=func.now(), onupdate=func.now()`；外键 `ondelete="CASCADE"`。

- [ ] **Step 5: 写 `backend/app/main.py`** — lifespan 中 `await init_db()`；`GET /api/health` 返回 `{"status":"ok"}`；挂载 CORS（`allow_origins=["*"]`，允许 `Authorization` 头）。

- [ ] **Step 6: 写测试 `backend/tests/conftest.py`** — 每个测试用独立 `sqlite+aiosqlite:///:memory:` 引擎（`StaticPool`），`Base.metadata.create_all`，用 `app.dependency_overrides[get_db]` 注入；`httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")`。

- [ ] **Step 7: 写 `tests/test_health.py`** — 断言 `GET /api/health` 返回 200 且 `json()["status"] == "ok"`。

- [ ] **Step 8: 建虚拟环境、装依赖、跑测试**

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
```

Expected: 1 passed。

- [ ] **Step 9: 分支、提交、合并**

```bash
git checkout dev
git checkout -b feature/scaffold
git add backend
git commit -m "feat(backend): project scaffold with FastAPI, async SQLAlchemy and models"
git checkout dev && git merge --no-ff feature/scaffold -m "merge: backend scaffold"
```

---

### Task 3: 注册、登录与鉴权

**Files:**
- Create: `backend/app/security.py`, `backend/app/schemas.py`, `backend/app/deps.py`, `backend/app/routers/__init__.py`, `backend/app/routers/auth.py`, `backend/tests/test_auth.py`
- Modify: `backend/app/main.py`（挂载 `auth` router）

**Interfaces:**
- Produces:
  - `security.hash_password(p: str) -> str`、`security.verify_password(p: str, h: str) -> bool`、`security.create_token(user_id: int) -> str`、`security.decode_token(token: str) -> int`
  - `deps.get_current_user(cred=Depends(HTTPBearer), db=Depends(get_db)) -> User`（失败抛 401）
  - `routers.auth.router`：`POST /api/auth/register`、`POST /api/auth/login` 返回 `{"token": str, "user": {"id": int, "username": str}}`；`GET /api/auth/me` 返回 `{"id", "username"}`

- [ ] **Step 1: 写失败测试 `tests/test_auth.py`** — 三个用例：注册成功返回 200 且 `token` 非空；同名再次注册 → 409 且 `detail` 含「用户名已存在」；错误密码登录 → 401；`GET /api/auth/me` 带 token 返回注册的用户名，不带 token → 403/401。**另加**：超长密码（100 字符）注册不应 500（bcrypt 72 字节限制需截断）。

- [ ] **Step 2: 跑测试确认失败**（路由不存在 → 404）。

- [ ] **Step 3: 实现 `security.py`** — bcrypt 用 `bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt())`；JWT 用 `jwt.encode({"sub": str(user_id), "exp": ...}, settings.jwt_secret, algorithm="HS256")`；`decode_token` 校验后返回 `int(sub)`，异常抛 `HTTPException(401)`。

- [ ] **Step 4: 实现 `schemas.py`** — `RegisterIn(username: str = Field(min_length=2, max_length=50), password: str = Field(min_length=6, max_length=200))`、`LoginIn`、`TokenOut(token, user)`、`ConversationOut`、`MessageOut` 等 Pydantic 模型。

- [ ] **Step 5: 实现 `deps.py` 与 `routers/auth.py`** — 注册时 `select(User).where(User.username == username)` 判重；登录用 `verify_password`；用户名不存在与密码错误统一返回 401「用户名或密码错误」。

- [ ] **Step 6: 跑测试通过**；重启后端手工验证 `curl -X POST localhost:8000/api/auth/register`。

- [ ] **Step 7: 提交合并**（分支 `feature/auth`，`git merge --no-ff` 回 `dev`）。

---

### Task 4: 会话与消息的增删改查

**Files:**
- Create: `backend/app/routers/conversations.py`, `backend/tests/test_conversations.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Consumes: `deps.get_current_user`、`db.get_db`、`models`
- Produces: `GET /api/conversations -> list[ConversationOut]`（按 `updated_at` 倒序）；`POST /api/conversations`（body 可选 `title`，默认「新会话」）→ `ConversationOut`；`PATCH /api/conversations/{id}`（body `{title?: str, model?: str}`）→ `ConversationOut`；`DELETE /api/conversations/{id}` → 204；`GET /api/conversations/{id}/messages -> list[MessageOut]`

- [ ] **Step 1: 写失败测试 `tests/test_conversations.py`** — 用例：新建会话后列表含它；重命名生效；删除后列表不含、且消息被级联删除；**用户 B 访问用户 A 的会话（GET 消息 / PATCH / DELETE）均返回 404**；`PATCH model="gpt-4"` 返回 422。

- [ ] **Step 2: 跑测试确认失败。**

- [ ] **Step 3: 实现 `routers/conversations.py`** — 统一辅助 `async def _get_owned(db, conv_id, user_id) -> Conversation`（查不到即 `HTTPException(404)`）；`DELETE` 依赖外键级联，或显式 `delete(Message).where(...)` 后删会话（SQLite 测试需显式删除，故选显式）。

- [ ] **Step 4: 跑测试通过。**

- [ ] **Step 5: 提交合并**（分支 `feature/conversations`）。

---

### Task 5: DeepSeek 客户端与正文流式对话

**Files:**
- Create: `backend/app/sse.py`, `backend/app/deepseek.py`, `backend/app/routers/chat.py`, `backend/tests/test_deepseek_stream.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Produces:
  - `sse.sse_event(event: str, data: dict) -> str`，返回 `f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"`
  - `deepseek.build_payload(messages: list[dict], model: str, thinking: bool, web_search: bool) -> dict`
  - `deepseek.stream_upstream(payload: dict) -> AsyncIterator[dict]` — **测试缝**：测试用 monkeypatch 替换它，实现内部用 `httpx.AsyncClient.stream("POST", f"{base}/chat/completions", ...)`，逐行解析 `data: {...}`，遇到 `[DONE]` 结束
  - `deepseek.map_events(chunks: AsyncIterator[dict]) -> AsyncIterator[tuple[str, dict]]`
  - `routers.chat.router`：`POST /api/conversations/{id}/chat`，body `ChatIn(content: str, thinking: bool = False, web_search: bool = False, model: str | None = None)`

- [ ] **Step 1: 写失败测试 `tests/test_deepseek_stream.py`** — 不联网：
  - `build_payload`：`thinking=True` → 含 `"thinking":{"type":"enabled"}` 与 `"reasoning_effort":"high"`；`web_search=True` → `tools` 含 `deepseek_web_search`；`model` 原样透传。
  - `map_events`：伪造 chunk 序列 `[{"choices":[{"delta":{"reasoning_content":"想"}}]}, {"choices":[{"delta":{"content":"你"}}]}, {"choices":[{"delta":{"content":"好"},"finish_reason":"stop"}]}]` → 依次产出 `("reasoning", {"delta":"想"})`、`("content", {"delta":"你"})`、`("content", {"delta":"好"})`。
  - 端点测试：monkeypatch `stream_upstream` 返回上述 chunk，POST chat 后响应 `content-type` 含 `text/event-stream`、正文含 `event: content` 且不含 `event: done` 之前的用户消息回灌；错误场景：`stream_upstream` 抛 `httpx.ConnectError` → 正文含 `event: error`。

- [ ] **Step 2: 跑测试确认失败。**

- [ ] **Step 3: 实现 `sse.py`、`deepseek.py`** — `stream_upstream` 用 `async with client.stream(...)`，`response.raise_for_status()`；解析时跳过空行与 `data: [DONE]`。

- [ ] **Step 4: 实现 `routers/chat.py`** — 顺序：校验会话归属 → 先存用户消息 → 组装历史消息（`role`/`content`，不含 reasoning）→ 返回 `StreamingResponse`，headers 含 `Cache-Control: no-cache`、`X-Accel-Buffering: no`。生成器中累计 `content`，结束后写入助手消息、更新 `conversations.updated_at`、发 `done`；捕获异常发 `error`。**用独立 session**（`async with SessionLocal() as s`），不复用请求期依赖 session，避免流生命周期与请求 session 冲突。

- [ ] **Step 5: 跑全部后端测试通过。**

- [ ] **Step 6: 手工验证真实流式**：`.env` 填入 key，`curl -N -X POST .../chat -H "Authorization: Bearer $TOKEN" -d '{"content":"你好"}'` 能看到逐字输出。

- [ ] **Step 7: 提交合并**（分支 `feature/chat-sse`）。

---

### Task 6: 深度思考与联网搜索

**Files:**
- Modify: `backend/app/deepseek.py`, `backend/app/routers/chat.py`
- Test: `backend/tests/test_deepseek_stream.py`（追加用例）

**Interfaces:**
- Consumes: Task 5 的 `map_events` 契约
- Produces: `map_events` 额外产出 `("search", {"status": "searching"})` 与 `("search", {"sources": [{"url": str, "title": str}]})`；`chat.py` 把助手消息的 `reasoning` 落库。

- [ ] **Step 1: 追加失败测试** — chunk 带 `server_tool_event`：`{"type":"call_started", "call": {...}}` → 产出 `("search", {"status":"searching"})`；末块 `annotations: [{"url":"https://x","title":"t"}]` → 产出 `("search", {"sources":[{"url":"https://x","title":"t"}]})`。

- [ ] **Step 2: 跑测试确认失败。**

- [ ] **Step 3: 实现映射** — `delta.reasoning_content` → `reasoning`；`server_tool_event` 仅 `call_started`/`call_completed` 映射为状态与来源；末块 `annotations` 兜底来源；去重 URL。

- [ ] **Step 4: 落库 `reasoning`**，`done` 事件里带上 `{"message_id","conversation_id"}`。

- [ ] **Step 5: 手工验证**：`thinking=true` 时 curl 可见 `event: reasoning`；`web_search=true` 问「今天上海天气」可见 `event: search` 与来源。

- [ ] **Step 6: 提交合并**（分支 `feature/thinking-search`）。

---

### Task 7: 前端脚手架与登录注册页

**Files:**
- Create: `frontend/`（Vite 脚手架）、`frontend/src/types.ts`、`frontend/src/api/client.ts`、`frontend/src/pages/AuthPage.tsx`、`frontend/src/styles.css`
- Modify: `frontend/vite.config.ts`（`server.proxy['/api'] = 'http://localhost:8000'`）、`frontend/index.html`（标题 DeepSeek Chat）

**Interfaces:**
- Produces:
  - `types.ts`：`User`、`Conversation`、`Message`、`ChatEvent = {event:'reasoning'|'content', delta:string} | {event:'search', status?:string, sources?:Source[]} | {event:'done', message_id:number, conversation_id:number} | {event:'error', message:string}`
  - `api/client.ts`：`setToken(t?)`、`getToken()`（localStorage key `ds_token`）、`api<T>(path, init?)` 自动带 `Authorization`，401 时清 token 并跳登录
  - `AuthPage`：注册/登录切换、错误文案展示

- [ ] **Step 1: 脚手架**：`npm create vite@latest frontend -- --template react-ts`，`cd frontend && npm i`，额外装 `react-markdown remark-gfm`（渲染用）。不引入 Tailwind，样式全在 `styles.css`。

- [ ] **Step 2: 写 `types.ts` 与 `client.ts`**（上述签名）。

- [ ] **Step 3: 写 `AuthPage.tsx`** — 调 `POST /api/auth/register|login`，成功 `setToken` 并回调进入聊天页；错误显示 `detail`。

- [ ] **Step 4: 手工验证**：`npm run dev`，注册后跳转聊天页且 `localStorage.ds_token` 有值。

- [ ] **Step 5: 提交合并**（分支 `feature/frontend-auth`）。

---

### Task 8: 聊天界面、SSE 解析与会话管理

**Files:**
- Create: `frontend/src/api/sse.ts`、`frontend/src/pages/ChatPage.tsx`、`frontend/src/components/Sidebar.tsx`、`frontend/src/components/MessageList.tsx`、`frontend/src/components/Composer.tsx`
- Modify: `frontend/src/App.tsx`（按 token 决定渲染 AuthPage 或 ChatPage）、`frontend/src/styles.css`

**Interfaces:**
- Produces:
  - `sse.ts`：`async function* streamChat(opts: {conversationId:number, body:{content:string, thinking:boolean, web_search:boolean, model:string}, signal?: AbortSignal}): AsyncGenerator<ChatEvent>`
  - `ChatPage` 状态：`conversations`、`activeId`、`messages`、`streaming`、`thinking`、`webSearch`、`model`

- [ ] **Step 1: 写 `sse.ts`** — `fetch(POST, headers: Authorization + Content-Type, body: JSON.stringify, signal)`；`res.body.getReader()`；按空行分帧，解析 `event:` 与 `data:` 行；`done`/`error` 事件后 `return`。

- [ ] **Step 2: 写 `Sidebar.tsx`** — 列表、新建按钮、删除（`confirm()`）、重命名（双击进入输入框，`PATCH`）、当前项高亮。

- [ ] **Step 3: 写 `MessageList.tsx` + `Composer.tsx`** — 消息气泡（用户右、助手左）；Composer 含多行输入、Enter 发送（Shift+Enter 换行）、深度思考开关、联网搜索开关、模型下拉（`deepseek-flash` / `deepseek-v4-pro`）、停止按钮（AbortController）。

- [ ] **Step 4: 写 `ChatPage.tsx`** — 发送时先把用户消息 push 到本地列表并调用 `streamChat`；`content` 增量累加到 `streamBuffer`；`done` 后重新拉消息；`error` 显示提示条。切换模型时 `PATCH` 会话。

- [ ] **Step 5: 手工验证**（后端 dev 模式 + 前端 dev）：新建会话、发消息看到逐字出现、重命名、删除、刷新后历史仍在。

- [ ] **Step 6: 提交合并**（分支 `feature/chat-ui`）。

---

### Task 9: Markdown 流式渲染、思考面板与来源展示

**Files:**
- Create: `frontend/src/components/Markdown.tsx`、`frontend/src/components/ThinkingPanel.tsx`、`frontend/src/components/Sources.tsx`
- Modify: `frontend/src/components/MessageList.tsx`、`frontend/src/pages/ChatPage.tsx`、`frontend/src/styles.css`

**Interfaces:**
- Produces: `Markdown({text}: {text:string})` 用 `react-markdown` + `remark-gfm`，代码块带等宽样式；`ThinkingPanel({text, streaming})` 可折叠；`Sources({sources})` 渲染链接列表。

- [ ] **Step 1: 写 `Markdown.tsx`** — 流式更新时用 `requestAnimationFrame` 节流（在 ChatPage 中合并 setState，避免每 chunk 一次重渲染）。

- [ ] **Step 2: 写 `ThinkingPanel.tsx`** — 折叠态显示「深度思考中…（N 字）」；展开显示灰色等宽文本。

- [ ] **Step 3: 写 `Sources.tsx`** 并接入 `MessageList`：助手消息里显示思考区、正文、来源。

- [ ] **Step 4: 自动滚动** — 内容增长时若用户停留在底部则滚到底，向上翻阅时不打断。

- [ ] **Step 5: 手工验证**：让模型输出含标题、列表、代码块、表格的 Markdown，确认流式过程中围栏关闭后正确渲染为代码块；未闭合时不崩溃。

- [ ] **Step 6: 提交合并**（分支 `feature/markdown-stream`）。

---

### Task 10: Docker 化与三容器编排

**Files:**
- Create: `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `.dockerignore`（前后端各一）

**Interfaces:**
- Consumes: 后端 `uvicorn app.main:app --host 0.0.0.0 --port 8000`；前端构建产物 `dist/`
- Produces: `docker compose up -d --build` 后 `http://localhost:8080` 可用，`/api/health` 经 Nginx 反代返回 ok。

- [ ] **Step 1: `backend/Dockerfile`** — `python:3.13-slim`；装 `requirements.txt`（先 COPY requirements 再装，利用层缓存）；`CMD uvicorn app.main:app --host 0.0.0.0 --port 8000`。

- [ ] **Step 2: `frontend/Dockerfile`** — 阶段一 `node:22-alpine` 构建 `npm ci && npm run build`；阶段二 `nginx:alpine` 拷贝 `dist` 与 `nginx.conf`。

- [ ] **Step 3: `frontend/nginx.conf`** — `location /api/ { proxy_pass http://backend:8000; proxy_buffering off; proxy_cache off; proxy_read_timeout 600s; proxy_http_version 1.1; proxy_set_header Connection ""; }`；`location / { try_files $uri $uri/ /index.html; }`。

- [ ] **Step 4: `docker-compose.yml`** — 三服务：`db`（`mysql:8.0`，`MYSQL_DATABASE/USER/PASSWORD/ROOT_PASSWORD` 取自 env，`3306:3306`，命名卷 `mysql_data`，healthcheck `mysqladmin ping -h localhost -p$MYSQL_ROOT_PASSWORD`）；`backend`（`depends_on: db: condition: service_healthy`，env 注入 `DATABASE_URL` 指向 `db:3306`，`DEEPSEEK_API_KEY`、`JWT_SECRET`，`8000:8000`）；`frontend`（`depends_on: backend`，`8080:80`）。`restart: unless-stopped` 三处。

- [ ] **Step 5: 启动并验证**

```bash
docker compose up -d --build
docker compose ps
curl http://localhost:8080/api/health
```

Expected: 三个容器 `running`/`healthy`，health 返回 `{"status":"ok"}`。

- [ ] **Step 6: 端到端手工验收**：注册 → 新建会话 → 开深度思考+联网搜索提问 → 看到思考流、正文流、来源；切换 `deepseek-v4-pro` 再问一次；重命名、删除会话；`docker compose down && up` 后数据仍在（卷持久化）。

- [ ] **Step 7: 提交合并**（分支 `feature/dockerize`）。

---

### Task 11: 最终交付与 PR

**Files:**
- Modify: `README.md`（启动步骤、架构图、评分项对照表）、`CLAUDE.md`（本仓库给未来 Agent 的约束）

**Interfaces:**
- Consumes: 全部前序任务。
- Produces: 推送到远程的干净 `dev`，已合并的 `main`，可验收的 README。

- [ ] **Step 1: 写 `README.md`** — 一键启动、`.env` 填写、端口、功能清单与评分项逐条对应。

- [ ] **Step 2: 写 `CLAUDE.md`** — 项目结构、命令、gitflow 铁律、SSE 协议、模型名常量。

- [ ] **Step 3: 推送 dev**

```bash
git add README.md CLAUDE.md
git commit -m "docs: README and CLAUDE.md"
git push origin dev
```

- [ ] **Step 4: 开 PR（dev → main）并合并**

```bash
gh pr create --base main --head dev --title "DeepSeek Chat: 全功能交付" --body "见 docs/specs 与 docs/plans"
gh pr merge --merge --delete-branch=false
```

- [ ] **Step 5: 验收清单**（逐条确认）：注册登录 ✓；会话列表/新建/删除/重命名 ✓；SSE 正文流 ✓；深度思考流 ✓；联网搜索来源 ✓；Markdown 流式渲染 ✓；模型切换 ✓；compose 三容器 healthy ✓；main 仅经 PR 合并 ✓。

---

## 时间预算（2 小时）

| 阶段 | 任务 | 分钟 |
|---|---|---|
| 文档与 gitflow | Task 1 | 12 |
| 后端骨架 | Task 2 | 12 |
| 鉴权 | Task 3 | 15 |
| 会话 CRUD | Task 4 | 12 |
| 聊天流 | Task 5 | 18 |
| 思考/搜索 | Task 6 | 12 |
| 前端脚手架+登录 | Task 7 | 12 |
| 聊天 UI | Task 8 | 15 |
| Markdown 渲染 | Task 9 | 8 |
| Docker + 交付 | Task 10–11 | 14 |

若中段超时：优先保证 Task 3/4/5/7/8 链路，Task 9 的思考面板可退化为纯文本展示，Task 10 必须在最后 15 分钟内开始。
