# DeepSeek Chat

独立的 DeepSeek 聊天页面，按考试要求一次性交付：注册登录、会话管理、SSE 流式对话、深度思考、联网搜索、Markdown 流式渲染、Flash / V4 Pro 模型切换，前后端与数据库三容器 Docker 编排。

## 一键启动

```bash
cp .env.example .env       # 填入真实的 DEEPSEEK_API_KEY
docker compose up -d --build
```

打开 <http://localhost:8080>。

| 服务 | 容器 | 端口 |
|---|---|---|
| 前端（Nginx 托管 + 反代 /api） | frontend | 8080 |
| 后端（FastAPI） | backend | 8000 |
| 数据库（MySQL 8.0） | db | 3306 |

数据库数据在命名卷 `mysql_data` 中，`docker compose down` 不丢数据；`down -v` 才会清空。

## 本地开发

```bash
# 后端
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
cd frontend
npm install
npm run dev
```

前端 dev server 把 `/api` 代理到 `localhost:8000`。

## 测试

```bash
cd backend && .venv/Scripts/python -m pytest -q      # 23 passed
cd frontend && npx vitest run                        # 11 passed
```

DeepSeek 协议映射（思考 / 正文 / 搜索来源）由 monkeypatch 的假数据流覆盖，不需要真实 API key。

## 功能与评分对照

| 考试项 | 实现 |
|---|---|
| 登录注册 | JWT + bcrypt，`/api/auth/*` |
| Markdown 流式渲染 | 每个 `content` 增量经 rAF 合并后由 react-markdown 渲染 |
| 深度思考 | `thinking` + `reasoning_effort`，`reasoning_content` 以 `reasoning` 事件流式展示并落库 |
| 联网搜索 | `tools: [deepseek_web_search]`，来源以 `search` 事件列出。上游不支持 V4 Pro 上的服务端工具，因此开启联网搜索时自动使用 `deepseek-flash` |
| 会话管理 | 列表 / 新建 / 删除 / 重命名 / 按用户隔离 |
| 模型切换 | `deepseek-flash` / `deepseek-v4-pro`，按会话保存 |
| 容器化 | 三份 Dockerfile + `docker-compose.yml` |

## 文档与流程

- 设计：`docs/specs/2026-12-23-deepseek-chat-design.md`
- 计划：`docs/plans/2026-12-23-deepseek-chat-plan.md`
- 分支规范：`docs/gitflow.md`（main 受保护，只接受 PR）
- Agent 约束：`CLAUDE.md`
