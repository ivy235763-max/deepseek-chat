# DeepSeek 聊天页面 — 设计文档

- 日期：2026-12-23
- 状态：待批准
- 仓库：`DeepSeek chat`（独立仓库，不引用其他项目）

## 1. 意图与背景

这是一份 2 小时限时考试项目：用 vibe coding 方式独立完成一个 DeepSeek 聊天页面。
评分由两部分组成：**功能分 50**（登录注册、Markdown 流式渲染、深度思考、联网搜索、会话管理、模型切换）
与 **规范分 50**（前后端分离初始化、规格/计划文档、gitflow、远程分支保护、Docker 容器化）。

因此本设计同时服务两个目标：**功能跑通** 与 **规范可验收**。规范项不是附带产物，而是与功能并列的交付物。

## 2. 目标 / 非目标 / 反目标

### 目标
- 用户可注册、登录，JWT 鉴权，会话按用户隔离。
- 与 DeepSeek 对话时正文以 SSE 逐字流式输出，前端实时渲染 Markdown（含代码块）。
- 「深度思考」开启时，思考过程流式展示，与正文分开展示。
- 「联网搜索」开启时，可看到搜索状态与引用来源。
- 会话列表 / 新建 / 删除 / 重命名。
- 可切换 `deepseek-flash` 与 `deepseek-v4-pro`。
- 前端 React、后端 FastAPI、数据库 MySQL，三者各一个 Docker 容器，由 compose 编排。
- gitflow：main / dev / feature，main 只接受 PR 合并。

### 非目标
- 多用户设置页里存各自 API key（本考试只用一个服务端 key）。
- 消息编辑、重新生成、导出、多模态图片、语音。
- 生产级可观测性（监控、日志聚合、告警）。
- 移动端适配、国际化。

### 反目标（技术能跑但算失败）
- 深度思考或联网搜索只是 UI 开关、没有真正透传到 DeepSeek。
- Markdown 等整段回复结束才一次性渲染（不算「流式渲染」）。
- main 分支上出现任何直接提交。
- Docker 编排只写文件、从未实际跑起来。
- 只在本机用 SQLite 冒充 MySQL。

## 3. 约束

| 约束 | 来源 | 影响 |
|---|---|---|
| 2 小时内完成 | 考试 | 不引入迁移框架、不做单元测试全覆盖，用 `create_all` 建表 |
| 前端 React / 后端 FastAPI / DB MySQL | 考试硬性 | 技术栈不可替换 |
| DeepSeek key 由用户提供 | 用户 | key 只进 `.env`，绝不入库、不入 git |
| 不关联其他项目 | 用户 | 代码、依赖、配置全部在本目录内自洽 |
| Windows 11 + Docker Desktop | 环境 | 容器内为 Linux，路径与换行需注意 |

## 4. 方案选择

### 4.1 已选：Docker MySQL 作为开发库（方案 A）
开发期就用 compose 里的 MySQL 容器，交卷环境与开发环境一致，Docker 部分天然可验收。

- 放弃 方案 B（先 SQLite 再换 MySQL）：交卷前需重做连接层并回归，2 小时内风险最高。
- 放弃 方案 C（本机装 MySQL）：本机未安装，安装耗时且与 compose 重复。

### 4.2 已选：单一 Agent 顺序开发，每个任务一条 feature 分支
每完成一个任务就合并回 dev，再开下一条分支。相比多 Agent 并行，冲突和越权提交风险更低，gitflow 验收更干净。

### 4.3 已选：SSE 用 `fetch` + ReadableStream 解析
`EventSource` 无法携带 `Authorization` 头、也无法 POST 长入参。前端用 `fetch` POST，再手工解析 `text/event-stream` 分帧。

### 4.4 已选：DeepSeek 走 `httpx` 直连，不用官方 SDK
后端只需流式转发，`httpx` 的 `client.stream()` 即可，少一层依赖与版本耦合。

## 5. 架构

```
浏览器 (React + Vite, 容器内 Nginx 提供静态文件)
   │  REST: /api/auth, /api/conversations
   │  SSE : POST /api/conversations/{id}/chat   (fetch + ReadableStream)
   ▼
Nginx (frontend 容器)  ──proxy /api──▶  FastAPI (backend 容器, :8000)
                                          │  httpx 流式请求
                                          ▼
                                    api.deepseek.com
                                          │
                                          ▼
                                    MySQL 8.4 (db 容器, :3306)
```

容器职责：
- **db**：MySQL 8.4，数据卷持久化，healthcheck 就绪后再启动 backend。
- **backend**：FastAPI + uvicorn，启动时 `create_all` 建表。
- **frontend**：多阶段构建（node 编译 → nginx 托管），`/api` 反代到 backend。

## 6. 数据模型（MySQL）

```
users
  id            BIGINT PK AUTO_INCREMENT
  username      VARCHAR(50)  UNIQUE NOT NULL
  password_hash VARCHAR(255) NOT NULL      # bcrypt
  created_at    DATETIME  DEFAULT now

conversations
  id            BIGINT PK AUTO_INCREMENT
  user_id       BIGINT FK -> users.id  (ON DELETE CASCADE)
  title         VARCHAR(255) NOT NULL DEFAULT '新会话'
  model         VARCHAR(50)  NOT NULL DEFAULT 'deepseek-flash'
  created_at    DATETIME
  updated_at    DATETIME   # 列表排序依据

messages
  id              BIGINT PK AUTO_INCREMENT
  conversation_id BIGINT FK -> conversations.id (ON DELETE CASCADE)
  role            VARCHAR(10)   # user / assistant
  content         LONGTEXT      # 正文（Markdown）
  reasoning       LONGTEXT NULL # 深度思考原文，供回看
  created_at      DATETIME
```

每个会话保存 `model`，切换模型即更新该字段；下一轮对话使用当前模型。

## 7. API 设计

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | 注册，返回 token |
| POST | `/api/auth/login` | 登录，返回 token |
| GET  | `/api/auth/me` | 当前用户 |
| GET  | `/api/conversations` | 会话列表（按 updated_at 倒序） |
| POST | `/api/conversations` | 新建会话 |
| PATCH| `/api/conversations/{id}` | 重命名 / 切换模型 |
| DELETE| `/api/conversations/{id}` | 删除会话（级联删消息） |
| GET  | `/api/conversations/{id}/messages` | 历史消息 |
| POST | `/api/conversations/{id}/chat` | **SSE** 发消息并流式回复 |

所有非 auth 接口要求 `Authorization: Bearer <jwt>`，且只能访问自己的会话（越权返回 404）。

## 8. SSE 协议（后端 → 前端）

`POST /api/conversations/{id}/chat`
入参：`{ content: string, thinking: bool, web_search: bool, model: string }`

响应头：`Content-Type: text/event-stream`、`Cache-Control: no-cache`、`X-Accel-Buffering: no`（让 Nginx 不缓冲）。

事件表：

| event | data | 说明 |
|---|---|---|
| `reasoning` | `{"delta":"..."}` | 深度思考增量 |
| `content` | `{"delta":"..."}` | 正文增量（Markdown） |
| `search` | `{"status":"searching"}` / `{"sources":[{url,title}]}` | 联网搜索状态与来源 |
| `done` | `{"message_id":n,"conversation_id":n}` | 正常结束 |
| `error` | `{"message":"..."}` | 上游或内部错误 |

上游映射（DeepSeek Chat Completions 流式）：
- `delta.reasoning_content` → `reasoning`
- `delta.content` → `content`
- `server_tool_event`（`call_started` 等）→ `search` 状态
- 末块的 `annotations` / `server_tool_calls` → `search` 来源
- `finish_reason` 后 → 落库 → `done`

请求体映射：
- `thinking: true` → `thinking: {"type":"enabled"}`，`reasoning_effort: "high"`
- `web_search: true` → `tools: [{"type":"deepseek_web_search"}]`
- `model` → `deepseek-flash` / `deepseek-v4-pro`

落库时机：流结束后把完整 `content` 与 `reasoning` 写入 `messages`，并更新 `conversations.updated_at`。

## 9. 前端渲染

- **Markdown 流式渲染**：每收到一个 `content` 增量就累加到 `streamBuffer`，用 `requestAnimationFrame` 合并重绘，`react-markdown` + `remark-gfm` 渲染。未闭合的代码围栏由 react-markdown 容忍为普通文本，下一帧自动修正。
- **深度思考区**：折叠面板，灰色小字，与正文同步流式增长。
- **联网搜索**：搜索中显示「正在联网搜索…」，结束后在回答下方列出引用来源链接。
- **模型切换**：顶部下拉，`deepseek-flash` / `deepseek-v4-pro`；切换即 PATCH 会话。
- **会话管理**：左侧列表，支持新建、删除（二次确认）、双击/菜单重命名。

## 10. Gitflow（评分项，严格执行）

```
main ──●──────────────●  (只接受 PR 合并，受保护)
        \            /
dev  ────●──●──●──●──    (集成分支)
          \  \  \
feature/…  ●  ●  ●       (每个任务一条，完成后合回 dev)
```

规则（写进 `docs/gitflow.md` 并作为 CLAUDE.md 的核心约束）：
1. 禁止在 `main` 上直接 commit / push；`main` 仅通过 PR 合入。
2. 所有开发从 `dev` 拉 `feature/<task>`，完成合回 `dev`。
3. 远程 `main` 开启分支保护：禁删除、禁强推、合并必须走 PR。
4. 功能全部完成后：push `dev` → 开 PR（dev → main）→ 合并。

任务分支划分：
- `feature/scaffold`（前后端初始化 + compose 骨架）
- `feature/auth`
- `feature/conversations`
- `feature/chat-sse`
- `feature/thinking-search`
- `feature/model-switch`
- `feature/markdown-stream`
- `feature/dockerize`
- `docs/spec-and-plan`（规格与计划文档，可直接在 dev 上提交一次）

## 11. 交付物清单

- 前端 React 应用（Vite）
- 后端 FastAPI 应用
- `docker-compose.yml`（frontend / backend / db）
- 两份 Dockerfile + `nginx.conf`
- `docs/specs/*-design.md`（本文件）、`docs/plans/*-plan.md`、`docs/gitflow.md`
- `.env.example`（说明 `DEEPSEEK_API_KEY`、`JWT_SECRET`、`DATABASE_URL`）
- 远程仓库 main 分支保护截图/配置
- dev → main 的 PR

## 12. 风险与应对

| 风险 | 应对 |
|---|---|
| DeepSeek 上游超时/限流 | 后端捕获异常，发 `error` 事件；前端提示可重试 |
| Nginx 缓冲导致「不流式」 | `X-Accel-Buffering: no` + `proxy_buffering off` |
| 2 小时不够 | 先做核心链路（auth → 会话 → SSE 正文），再加思考/联网/Markdown |
| Docker 镜像拉取慢 | 尽早 `docker compose build`，与写代码并行 |
| 越权访问他人会话 | 每次查询强制 `user_id == 当前用户` |

## 13. 留给实现者的判断

- 表名、字段命名可微调，但语义不变。
- 若上游返回 `server_tool_event` 缺失，联网搜索仍以 `annotations` 兜底展示来源。
- 前端样式以清晰可用为准，不做过度设计。
